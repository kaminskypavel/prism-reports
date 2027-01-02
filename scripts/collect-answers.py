#!/usr/bin/env python3
"""Serve a prism page on localhost, open it in the browser (once per chat), and wait for its answers.

The page sees the server (GET /__prism) and turns Copy results into Send results: one click posts the answers here.
The answers print to stdout and the server exits, so an agent that runs this as a background command gets them the
moment the user sends, with no copy and paste. Served on 127.0.0.1: the docs folder, plus the files in
the repo that this page links to, never a folder listing. The address follows the repo (/docs/reports/x.html), so a link like ../../src/a.ts
opens that file, code as plain text. Only this machine's own addresses are answered, and only the page itself can post,
so another website open in the browser can neither read the files nor send answers.
One chat, one tab: each page gets its own fixed port, and the open tab polls GET /__prism/stamp and reloads itself when
the file changes or a new server starts. So a new round only rewrites the file; once the server has exited, run this
again and the same tab picks it up (no new tab opens while one is polling). A server already on the port gets
POST /__prism/quit and hands over.
Images pasted into the page's notes come as JSON; they are saved to a temp folder (they are input, not part of the page)
and each "[image: paste-1.png]" in the answers becomes its full path, so the agent can open it. A pasted TIFF or HEIC
is converted to PNG on paste (POST /__prism/png, macOS sips), so its thumbnail shows in any browser.
Tailscale running on this machine: the page is also shared on the tailnet while the server runs, and the printed URL is
the tailnet one, so the same link opens on the phone. Only this machine's own Tailscale user gets in. Without Tailscale
the URL is the 127.0.0.1 one.

Send closes the page: once the server has stopped, the answers are written into the page itself, as JSON in
<script id="prism-picks">, per round. The page shows those questions as decided and the index stops listing them as open.
So re-read the page before editing it again, and keep that script when you rewrite it.
Answered in chat instead: python3 collect-answers.py <page.html> --chat '{"<question>": "<answer>"}' closes the page the same way, without serving it.

Usage: python3 collect-answers.py <page.html> [--timeout SECONDS] [--no-open]
"""
import argparse
import base64
import http.server
import os
import json
import shutil
import subprocess
import pathlib
import re
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import zlib

ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
ap.add_argument("page")
ap.add_argument("--timeout", type=float, default=4 * 3600, help="give up after this many seconds (default 4 hours)")
ap.add_argument("--no-open", action="store_true", help="print the URL only, do not open a browser")
ap.add_argument("--chat", metavar="JSON", help='answers given in chat, {"question": "answer"}: write them into the page and exit')
args = ap.parse_args()
page = pathlib.Path(args.page).resolve()
if not page.is_file():
    sys.exit(f"Not a file: {page}")
root = next((p for p in page.parents if (p / ".git").exists()), None)  # a worktree has a .git file
docs = next((p for p in page.parents if p.name == "docs" and (not root or root in p.parents)), page.parent)
root = root or docs
home = "/" + urllib.parse.quote(page.relative_to(root).as_posix())
answers = []
sent = None  # the picks as data: {"round": ..., "answers": [{"q", "a", "keys", "note", "notes": {card key: note}}], "note": ...}
boot = f"{os.getpid()}-{time.time_ns()}"
polled = threading.Event()
names = {"127.0.0.1", "localhost"}  # the hosts this server answers to; its tailnet names join once the page is shared
owner = None  # this machine's Tailscale login, once the page is shared on the tailnet


def linked(f):
    """Outside docs, only what this page links to is served: never the rest of the repo (.env, .git)."""
    rel = os.path.relpath(f, page.parent)
    return re.search(rf"""["'(](?:{re.escape(rel)}|{re.escape(urllib.parse.quote(rel))})["'#?)]""", page.read_text(encoding="utf-8", errors="ignore"))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(root), **kw)

    def send_head(self):
        f = pathlib.Path(self.translate_path(self.path))
        if f != docs and docs not in f.parents and not linked(f):
            return self.send_error(404)
        self.left = None
        size = f.stat().st_size if f.is_file() else 0
        span = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if not size or not span or not any(span.groups()):
            return super().send_head()
        changed = self.date_time_string(f.stat().st_mtime)
        if self.headers.get("If-Range", changed) != changed:  # the file is newer than the part the browser has: all of it again
            return super().send_head()
        a, z = span.groups()
        first, last = (int(a), min(int(z or size), size - 1)) if a else (max(size - int(z), 0), size - 1)
        if first > last:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        self.left = last - first + 1
        src = f.open("rb")
        src.seek(first)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(str(f)))
        self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Content-Length", str(self.left))
        self.send_header("Last-Modified", changed)
        self.end_headers()
        return src

    def copyfile(self, src, out):  # a video asks for parts of its file, or it cannot jump; it also hangs up in the middle of one
        try:
            if self.left is None:
                return super().copyfile(src, out)
            while self.left and (data := src.read(min(self.left, 1 << 16))):
                out.write(data)
                self.left -= len(data)
        except ConnectionError:
            self.close_connection = True

    def list_directory(self, path):
        return self.send_error(404)

    def guess_type(self, path):  # a browser takes a .ts for a video and downloads a .py: text it cannot draw opens as text
        kind, f = super().guess_type(path), pathlib.Path(path)
        if f.is_file() and f.suffix.lower() not in (".html", ".htm", ".css", ".js", ".mjs", ".json", ".svg", ".pdf"):
            with f.open("rb") as src:
                if b"\0" not in src.read(4096):
                    return "text/plain; charset=utf-8"
        return kind

    def log_message(self, *a):
        pass

    def parse_request(self):  # another website, or another person on the tailnet, gets neither the page nor its answers
        if not super().parse_request():
            return False
        host, origin = self.headers.get("Host", ""), self.headers.get("Origin")
        stranger = host.rsplit(":", 1)[0].lower() not in names or (origin and urllib.parse.urlsplit(origin).netloc != host)
        if stranger or ("X-Forwarded-For" in self.headers and self.headers.get("Tailscale-User-Login") != owner):
            self.send_error(403)
            return False
        return True

    def reply(self, code):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.send_header("X-Prism-Root", urllib.parse.quote(str(root)))  # the video player's Copy path needs the place on the disk
        self.end_headers()

    def do_GET(self):
        if self.path == "/__prism":
            return self.reply(204)
        if self.path == "/__prism/stamp":  # the open tab polls this and reloads when it changes
            polled.set()
            data = f"{boot}:{page.stat().st_mtime_ns if page.exists() else 0}".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return self.wfile.write(data)
        old = "/" + urllib.parse.quote(page.name)
        if home != old and self.path.split("?")[0] in ("/", old):  # the address before 0.5.6: unsent answers move along, they are kept per address
            data = f"""<!doctype html><script>const a = {json.dumps("answers:" + old)}, b = {json.dumps("answers:" + home)};
try {{ for (const k of Object.keys(localStorage)) if (k.startsWith(a) && !localStorage.getItem(b + k.slice(a.length))) localStorage.setItem(b + k.slice(a.length), localStorage.getItem(k)); }} catch {{}}
location.replace({json.dumps(home)} + location.hash);</script>""".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return self.wfile.write(data)
        super().do_GET()

    def do_POST(self):
        global sent
        if self.path == "/__prism/quit":  # a newer server for this page takes the port; its tab reloads onto it
            answers.append(None)
            self.reply(204)
            return threading.Thread(target=server.shutdown).start()
        if self.path not in ("/__prism", "/__prism/png"):
            return self.reply(404)
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/__prism/png":  # a pasted TIFF or HEIC that Chrome cannot draw comes back as PNG (macOS sips), for its thumbnail
            with tempfile.TemporaryDirectory() as d:
                src, dst = pathlib.Path(d, "in"), pathlib.Path(d, "out.png")
                src.write_bytes(body)
                ok = bool(shutil.which("sips")) and subprocess.run(["sips", "-s", "format", "png", str(src), "--out", str(dst)], capture_output=True).returncode == 0 and dst.is_file()
                data = dst.read_bytes() if ok else b""
            self.send_response(200 if ok else 415)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return self.wfile.write(data)
        if not self.headers.get("Content-Type", "").startswith("application/json"):
            answers.append(body.decode("utf-8"))  # older pages post plain text
        else:
            d = json.loads(body)
            text, images = d["text"], d.get("images") or []
            sent = d if isinstance(d.get("answers"), list) else None  # older pages send only the text
            if images:
                out = pathlib.Path(tempfile.gettempdir()) / "prism-notes" / f"{page.stem}-{time.strftime('%Y%m%d-%H%M%S')}"
                out.mkdir(parents=True, exist_ok=True)
                for im in images:
                    f = out / pathlib.Path(im["name"]).name  # a bare file name, never a path from the page
                    f.write_bytes(base64.b64decode(im["data"]))
                    text = text.replace(f"[image: {im['name']}]", f"[image: {f}]")
            answers.append(text)
        self.reply(204)
        threading.Thread(target=server.shutdown).start()


def framed(text, qs):
    """The answers as a block that stands out in a terminal: each pick and note on its own line, between two violet rules."""
    out = []
    for line in text.split("\n"):
        q = next((q for q in qs if re.match(rf"\d+\. {re.escape(q)}: ", line)), None)
        if q:
            n, said = line.split(f"{q}: ", 1)
            a, _, note = said.partition(". Note: ")
            out += ["", n + q, *(f"   {'⬜' if x == 'no answer' or '[not picked' in x else '✅'} {x}" for x in re.split(r", (?=\w{1,3} \()", a))] + ([f"   💬 {note}"] if note else [])
        else:
            out += ["", f"💬 {line}"] if line.startswith("General note: ") else [line]
    return "\n".join(["🟪" * 4 + " YOUR ANSWERS " + "🟪" * 13, "", *out, "", "🟪" * 24])


def close_page(d):
    """Write the picks into the page, so it shows them as decided and the index knows. A round keeps its earlier answers."""
    src = page.read_text(encoding="utf-8")
    old = re.search(r'<script type="application/json" id="prism-picks">(.*?)</script>\n?', src, re.S)
    data = json.loads(old.group(1)) if old else {}
    mine = data.setdefault(d.get("round") or "page", {"answers": []})
    new = [{**{k: a.get(k) for k in ("q", "a", "keys", "note")}, **({"notes": a["notes"]} if a.get("notes") else {})} for a in d["answers"] if a.get("a") or a.get("note") or a.get("notes")]
    asked = {a["q"] for a in new}
    mine.update(at=time.strftime("%Y-%m-%d %H:%M"), answers=[a for a in mine["answers"] if a["q"] not in asked] + new, note=d.get("note") or "")
    if old:
        src = src[: old.start()] + src[old.end() :]
    at = src.find("</head>")
    at = at if at >= 0 else 0
    tag = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    page.write_text(f'{src[:at]}<script type="application/json" id="prism-picks">{tag}</script>\n{src[at:]}', encoding="utf-8")


if args.chat:
    src = page.read_text(encoding="utf-8")
    data = re.search(r'<script type="application/json" id="page">(.*?)</script>', src, re.S)
    first = re.search(r'<div class="round" id="([^"]+)"', re.sub(r"<!--.*?-->", "", src, flags=re.S))  # pages from before 0.4
    close_page({"round": json.loads(data.group(1)).get("round") if data else first and first.group(1), "answers": [{"q": q, "a": a} for q, a in json.loads(args.chat).items()]})
    sys.exit()


def bind():
    port = 41000 + zlib.crc32(str(page).encode()) % 2000  # the same port for the same page, so its open tab finds the next server
    for i in range(20):
        try:
            return http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except OSError:
            if i == 0:  # an older server for this page (or anything else) holds the port: ask it to hand over
                try:
                    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/__prism/quit", b""), timeout=2)
                except OSError:
                    break
            time.sleep(0.1)
    return http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)


def tailnet(port):
    """Share the port on the tailnet: (its base URL, the process that shares it), or None without a working Tailscale."""
    global owner
    if not (shutil.which("tailscale") and shutil.which("sh")):
        return None
    try:
        st = json.loads(subprocess.run(["tailscale", "status", "--json"], capture_output=True, text=True, timeout=3).stdout)
        if st["BackendState"] != "Running":
            return None
        name = st["Self"]["DNSName"].rstrip(".")
        base = f"http://{name}:{port}"
        owner = st["User"][str(st["Self"]["UserID"])]["LoginName"]
        names.update({name.lower(), name.lower().split(".")[0]})
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        return None
    # The shell ends the share when its stdin closes, so it goes away with this server even after a kill -9.
    sh = subprocess.Popen(["sh", "-c", 'tailscale serve --http="$0" "$0" >/dev/null 2>&1 & read _; kill 0', str(port)],
                          stdin=subprocess.PIPE, start_new_session=True)
    for _ in range(10):  # up in about half a second; the boot id proves it is this server that answers there
        time.sleep(0.3)
        try:
            if urllib.request.urlopen(f"{base}/__prism/stamp", timeout=1).read().decode().startswith(boot):
                return base, sh
        except OSError:
            pass
    unshare(sh)
    return None


def unshare(sh):
    sh.stdin.close()
    sh.wait()


server = bind()
serving = threading.Thread(target=server.serve_forever, daemon=True)
serving.start()
share = tailnet(server.server_port)
polled.clear()  # the check in tailnet() is not a tab
local = f"http://127.0.0.1:{server.server_port}"
print(f"Waiting for answers: {share[0] if share else local}{home}", file=sys.stderr, flush=True)
if not args.no_open:  # a tab already open on this page polls within a second or two: it reloads itself, so no new tab
    threading.Thread(target=lambda: polled.wait(3) or webbrowser.open(f"{local}{home}"), daemon=True).start()
timer = threading.Timer(args.timeout, server.shutdown)
timer.daemon = True
timer.start()
serving.join()
if share:
    unshare(share[1])  # before the port is free, so a newer server for this page can share it again
if not answers:
    sys.exit(f"No answers within {args.timeout:.0f}s.")
if answers[0] is None:
    sys.exit("Handed over to a newer server for this page; its output has the answers.")
print(framed(answers[0], [x["q"] for x in sent["answers"]] if sent else []), flush=True)
print("First show the user this block in chat, as it is, unless a prism-reports hook says they have it. Only then act on it.", file=sys.stderr, flush=True)
if sent:  # after the server is gone: the open tab must not reload onto a server that is shutting down
    try:
        close_page(sent)
        print("The picks are now in the page (script#prism-picks): re-read it before editing.", file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        print(f"Could not write the picks into the page: {e}", file=sys.stderr)
