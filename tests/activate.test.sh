#!/bin/sh
# Checks the SessionStart hook: it prints the ruleset with real paths, quietly.
# Run: sh tests/activate.test.sh
set -eu

root=$(cd "$(dirname "$0")/.." && pwd)
fail() { echo "FAIL: $1" >&2; exit 1; }
run() { CLAUDE_PLUGIN_ROOT="$root" sh "$root/hooks/prism-activate.sh"; }

out=$(run)
[ -n "$out" ] || fail "hook printed nothing"
[ -z "$(run 2>&1 >/dev/null)" ] || fail "hook wrote to stderr"
echo "$out" | grep -q "{{ROOT}}" && fail "placeholder left unreplaced"
for f in templates/daylight-report.html templates/midnight-report.html templates/decision-page.html scripts/reports-index.py scripts/check-report.mjs; do
  echo "$out" | grep -q "$root/$f" || [ "$f" = templates/midnight-report.html ] || [ "$f" = scripts/check-report.mjs ] || fail "ruleset does not point at $f"
  [ -f "$root/$f" ] || fail "missing $f"
done
grep -q "latest is always on top" "$root/hooks/always.md" || fail "iteration rule missing"
grep -q "index of indexes" "$root/hooks/always.md" || fail "hub rule missing"
grep -q "Files are links" "$root/hooks/always.md" || fail "file link rule missing"
grep -q "Copy results" "$root/hooks/always.md" || fail "copy results rule missing"
grep -q "diagram-design" "$root/hooks/always.md" || fail "diagram rule missing"
grep -q '"name": "diagram-design"' "$root/.claude-plugin/marketplace.json" || fail "diagram-design dependency missing"
[ -f "$root/skills/fix-report/SKILL.md" ] || fail "fix-report skill missing"
grep -q "fix-report/SKILL.md" "$root/skills/prune/SKILL.md" || fail "prune command missing or not wired to fix-report"
for t in daylight-report midnight-report decision-page; do grep -q 'a.target = "_blank"' "$root/templates/$t.html" || fail "$t links do not open in a new tab"; done
for t in daylight-report midnight-report decision-page; do grep -q "data-tip" "$root/templates/$t.html" || fail "$t has no hover help"; done
grep -q "copy-all" "$root/templates/decision-page.html" || fail "decision page has no Copy results button"
grep -q "close-tab" "$root/templates/decision-page.html" || fail "decision page has no Close tab button"
grep -q "done-toast" "$root/templates/decision-page.html" && fail "decision page still has the old Close tab toast"
grep -q "One thing" "$root/hooks/always.md" || fail "one thing rule missing"
for t in daylight-report midnight-report decision-page; do grep -q '<p class="one">' "$root/templates/$t.html" && grep -q '<mark>' "$root/templates/$t.html" || fail "$t has no One thing"; done
grep -q "next-q" "$root/templates/decision-page.html" || fail "decision page has no Next question button"
grep -q "collect-answers.py" "$root/hooks/always.md" || fail "send results rule missing"
grep -q "python3 -m webbrowser" "$root/hooks/always.md" || fail "open-in-browser rule missing"
grep -q "/__prism" "$root/templates/decision-page.html" || fail "decision page cannot send results"
grep -q "copy-one" "$root/templates/decision-page.html" || fail "decision page has no Copy next to Send results"
grep -q "data-rows" "$root/templates/decision-page.html" || fail "decision page has no row picks"
grep -q "zoom-box" "$root/templates/decision-page.html" || fail "decision page images have no full size button"
grep -q '".preview > \[data-w\]"' "$root/templates/decision-page.html" || fail "decision page previews do not fit their card"
grep -q "row picks" "$root/hooks/always.md" || fail "row picks rule missing"
python3 "$root/scripts/collect-answers.py" -h >/dev/null || fail "collect-answers.py broken"
for t in daylight-report midnight-report decision-page; do grep -q "history.replaceState" "$root/templates/$t.html" || fail "$t in-page jumps add history (blocks Close tab)"; done
for t in daylight-report midnight-report decision-page; do awk '/<div class="wrap">/{getline n; if (n !~ /report-back/) exit 1; exit 0}' "$root/templates/$t.html" || fail "$t back link is outside the content column"; done
grep -q "budget:" "$root/scripts/check-report.mjs" || fail "check-report has no word budget"
grep -q "split:" "$root/scripts/check-report.mjs" || fail "check-report does not catch previews split from their options"
for t in daylight-report midnight-report decision-page; do grep -q "Facelift motion" "$root/templates/$t.html" || fail "$t has no facelift motion script"; done

# without CLAUDE_PLUGIN_ROOT it resolves its own install folder
out2=$(sh "$root/hooks/prism-activate.sh")
echo "$out2" | grep -q "$root/templates/daylight-report.html" || fail "fallback root not resolved"

# Antigravity (--agy) mode emits valid SessionStart injectSteps JSON with PLUGIN_ROOT
python3 - "$root" <<'PY' || fail "antigravity --agy hook contract broken"
import json, os, pathlib, subprocess, sys, tempfile
root = sys.argv[1]
env = {**os.environ, "PLUGIN_ROOT": root}
env.pop("CLAUDE_PLUGIN_ROOT", None)
res = subprocess.run(["sh", f"{root}/hooks/prism-activate.sh", "--agy"], env=env, capture_output=True, text=True, check=True)
assert res.stderr == "", f"unexpected stderr: {res.stderr}"
data = json.loads(res.stdout)
msg = data["injectSteps"][0]["systemMessage"]["systemMessage"]
assert "{{ROOT}}" not in msg, "placeholder left unreplaced"
assert f"{root}/templates/decision-page.html" in msg, "missing template path"
assert f"{root}/scripts/collect-answers.py" in msg, "missing script path"

# Antigravity manifest and Claude manifest stay at the same version
cv = json.loads(pathlib.Path(root, ".claude-plugin/plugin.json").read_text())["version"]
av = json.loads(pathlib.Path(root, ".antigravity-plugin/plugin.json").read_text())["version"]
assert cv == av, f"manifest version mismatch: claude={cv} antigravity={av}"

# Missing ruleset emits empty JSON object in --agy mode
with tempfile.TemporaryDirectory() as tmp:
    os.makedirs(f"{tmp}/hooks")
    p = pathlib.Path(tmp, "hooks/prism-activate.sh")
    p.write_text(pathlib.Path(root, "hooks/prism-activate.sh").read_text())
    r2 = subprocess.run(["sh", str(p), "--agy"], env={**env, "PLUGIN_ROOT": tmp}, capture_output=True, text=True, check=True)
    assert json.loads(r2.stdout) == {}, f"expected empty object, got: {r2.stdout!r}"
PY

# a missing ruleset exits quietly instead of failing the session
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/hooks"; cp "$root/hooks/prism-activate.sh" "$tmp/hooks/"
[ -z "$(CLAUDE_PLUGIN_ROOT="$tmp" sh "$tmp/hooks/prism-activate.sh" 2>&1)" ] || fail "missing ruleset should print nothing"

# the server tests never touch a real Tailscale: this one is "not working", so the URL stays on 127.0.0.1
mkdir -p "$tmp/bin"; printf '#!/bin/sh\nexit 1\n' > "$tmp/bin/tailscale"; chmod +x "$tmp/bin/tailscale"
PATH="$tmp/bin:$PATH"; export PATH

# Send results with two pasted images: the server saves them to a temp folder and prints their paths
echo "<p>x</p>" > "$tmp/p.html"
python3 - "$root/scripts/collect-answers.py" "$tmp/p.html" <<'PY' || fail "pasted images are not saved"
import json, os, subprocess, sys, urllib.request
p = subprocess.Popen([sys.executable, sys.argv[1], sys.argv[2], "--no-open", "--timeout", "20"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
url = p.stderr.readline().split(": ", 1)[1].strip().rsplit("/", 1)[0] + "/__prism"
png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=="
import base64, shutil, tempfile
if shutil.which("sips"):  # a TIFF pasted from a clipboard manager comes back as PNG for its thumbnail (macOS)
    d = tempfile.mkdtemp(); open(f"{d}/a.png", "wb").write(base64.b64decode(png))
    subprocess.run(["sips", "-s", "format", "tiff", f"{d}/a.png", "--out", f"{d}/a.tiff"], capture_output=True)
    r = urllib.request.urlopen(urllib.request.Request(url + "/png", open(f"{d}/a.tiff", "rb").read()))
    assert r.status == 200 and r.read(8) == b"\x89PNG\r\n\x1a\n"; shutil.rmtree(d)
body = {"text": "1. Q: A. Note: look [image: paste-1.png] [image: ../up.png]", "images": [{"name": "paste-1.png", "data": png}, {"name": "../up.png", "data": png}]}
urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}))
out = p.communicate(timeout=10)[0]
paths = [x.split("]")[0] for x in out.split("[image: ")[1:]]
assert len(paths) == 2 and all(os.path.isfile(f) for f in paths), out
assert len({os.path.dirname(f) for f in paths}) == 1 and "prism-notes" in paths[0], out  # ../ stays inside the temp folder
for f in paths: os.remove(f)
PY

# one topic, one page: rounds are tabs, a new topic is a new page; a tab that reloads itself, Send keeps the tab
grep -q "One topic, one page" "$root/hooks/always.md" || fail "one page per topic rule missing"
grep -q "A new topic is a new page" "$root/hooks/always.md" || fail "new topic rule missing"
grep -hi "theme" "$root/hooks/always.md" "$root/skills/prism-reports/references/decisions-and-iterations.md" | grep -vq "report-theme" && fail "topic tabs (themes) are back"
for t in daylight-report midnight-report decision-page; do grep -q "nav.rounds" "$root/templates/$t.html" && grep -q "/__prism/stamp" "$root/templates/$t.html" || fail "$t has no round tabs or live reload"; done
grep -q 'class="round" id="round-1"' "$root/templates/decision-page.html" || fail "decision page demo does not show round tabs"
for t in daylight-report midnight-report decision-page; do grep -q ".round nav.toc{display:none}" "$root/templates/$t.html" || fail "$t round tabs are not the one bar"; done
grep -q 'document.querySelector("nav.rounds")' "$root/templates/decision-page.html" || fail "Send results does not move into the round tabs bar"
grep -q 'const round = ' "$root/templates/decision-page.html" || fail "saved answers are not per round (old notes carry over)"
grep -q "one question needs no step list" "$root/scripts/check-report.mjs" || fail "check-report does not flag a step that repeats the lone question"
grep -q "next round loads here" "$root/templates/decision-page.html" || fail "Send results still closes the tab"
grep -q "tabs:" "$root/scripts/check-report.mjs" || fail "check-report does not check chat tabs"
grep -q 'class="tabs"' "$root/scripts/reports-index.py" || fail "index does not link chat tabs"
for t in daylight-report midnight-report decision-page; do grep -q 'body:has(#decided) nav.rounds' "$root/templates/$t.html" && grep -q 'report-theme' "$root/templates/$t.html" || fail "$t has no wall or theme"; done
grep -q 'id="decided"' "$root/hooks/always.md" || fail "wall rule missing"
grep -q "prism-picks" "$root/hooks/always.md" || fail "picks-in-the-page rule missing"
grep -q "prism-picks" "$root/templates/decision-page.html" || fail "decision page does not show sent answers as decided"
grep -q "One question per screen" "$root/templates/decision-page.html" || fail "decision page shows every question at once"
grep -q '.opt img{max-width:100%' "$root/templates/decision-page.html" || fail "an option picture outside .preview can overflow its card"
for x in 'id="q2"' 'id="by"' 'id="ft"' 'id="fs"' 'data-c='; do grep -q "$x" "$root/scripts/reports-index.py" || fail "index table lost its search, group, filter or sort ($x)"; done
grep -q "cap 150" "$root/scripts/check-report.mjs" || fail "check-report has no budget for the open part of a report"

# Send closes the page, git moves it, the index says so
python3 - "$root/scripts" "$tmp" <<'PY' || fail "a sent page does not close, or the index does not show it"
import json, pathlib, re, subprocess, sys, urllib.request
S, repo = sys.argv[1], pathlib.Path(sys.argv[2], "repo"); docs = repo / "docs/decisions"; docs.mkdir(parents=True)
git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
git("init", "-q", "-b", "main"); git("commit", "-q", "--allow-empty", "-m", "a")
page = docs / "2026-01-02-logo.html"
page.write_text('<html><head><meta name="report-theme" content="Brand"><title>Logo?</title></head><body><div class="wrap"><p class="lede">B.</p>'
    '<div class="opts" data-q="Which logo?"></div><div class="opts" data-q="Ship \'it\'?"></div></div></body></html>')
def index():
    subprocess.run([sys.executable, f"{S}/reports-index.py", str(docs)], check=True, capture_output=True)
    t = json.loads(re.search(r"const T=(.*?),SPAN=", (docs / "index.html").read_text()).group(1))
    assert [x["n"] for x in t] == ["Brand"], t
    return t[0]["p"][0]
r = index(); assert r["s"] == "Open" and len(r["q"]) == 2, r
p = subprocess.Popen([sys.executable, f"{S}/collect-answers.py", str(page), "--no-open", "--timeout", "20"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
url = p.stderr.readline().split(": ", 1)[1].strip().rsplit("/", 1)[0] + "/__prism"
body = {"text": "1. Which logo?: B", "answers": [{"q": "Which logo?", "a": "B </script><b>", "keys": ["B"], "note": ""}, {"q": "Ship 'it'?", "a": "", "keys": [], "note": ""}], "note": ""}
urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}))
assert "Which logo?: B" in p.communicate(timeout=10)[0]
src = page.read_text(); assert src.count("prism-picks") == 1 and "B </script><b>" not in src, src
r = index(); assert r["q"] == ["Ship 'it'?"] and r["s"] == "Open", r  # a question without an answer still waits
subprocess.run([sys.executable, f"{S}/collect-answers.py", str(page), "--chat", '{"Ship \'it\'?": "Yes"}'], check=True, capture_output=True)
assert page.read_text().count("prism-picks") == 1 and '"keys": ["B"]' in page.read_text(), "the earlier answers are gone"
r = index(); assert r["s"] == "Decided" and not r["q"], r
git("checkout", "-q", "-b", "work"); git("commit", "-q", "--allow-empty", "-m", "b")
page.write_text(page.read_text().replace("<title>", f'<meta name="report-commit" content="{git("rev-parse", "HEAD")}"><title>'))
r = index(); assert r["s"] == "Built"; git("branch", "-f", "main", "work"); assert index()["s"] == "Live"
# work that is in git closes the page's questions, and covers.json decides order, line and picture
page.write_text(re.sub(r"<script type=.application/json. id=.prism-picks.*?</script>", "", page.read_text(), flags=re.S)); r = index(); assert r["s"] == "Live" and not r["q"], r
(docs / "2026-01-03-price.html").write_text('<html><head><meta name="report-theme" content="Money"><title>Price</title></head><body></body></html>')
(docs / "b.webp").write_bytes(b"x"); (docs / "covers.json").write_text('{"Brand": {"line": "One logo", "cover": "b.webp", "cutout": true}, "Money": {"cover": "gone.webp"}}')
out = subprocess.run([sys.executable, f"{S}/reports-index.py", str(docs)], check=True, capture_output=True, text=True).stdout
t = json.loads(re.search(r"const T=(.*?),SPAN=", (docs / "index.html").read_text()).group(1))
assert [x["n"] for x in t] == ["Brand", "Money"] and (t[0]["line"], t[0]["im"], t[0]["cut"]) == ("One logo", "b.webp", True) and "im" not in t[1] and "gone.webp" in out, (t, out)
PY
echo "<p>x</p>" > "$tmp/c.html"
python3 - "$root/scripts/collect-answers.py" "$tmp/c.html" <<'PY' || fail "same port per page or handover broken"
import os, subprocess, sys, time, urllib.request
run = lambda: subprocess.Popen([sys.executable, sys.argv[1], sys.argv[2], "--no-open", "--timeout", "20"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
a = run(); ua = a.stderr.readline().split(": ", 1)[1].strip()
stamp = lambda: urllib.request.urlopen(ua.rsplit("/", 1)[0] + "/__prism/stamp").read()
s1 = stamp(); os.utime(sys.argv[2], (time.time() + 5,) * 2); assert stamp() != s1, "file change does not change the stamp"
b = run(); ub = b.stderr.readline().split(": ", 1)[1].strip()
assert ua == ub, (ua, ub)
assert "Handed over" in a.communicate(timeout=10)[1]
b.kill()
PY

# Tailscale running: the printed URL is the shared one, only the owner gets in, and the share ends with the server
grep -q "Tailscale address" "$root/hooks/always.md" || fail "handover rule does not mention the Tailscale address"
python3 - "$root/scripts/collect-answers.py" "$tmp/c.html" "$tmp" <<'PY' || fail "Tailscale sharing broken"
import os, pathlib, subprocess, sys, time, urllib.error, urllib.request
script, page, tmp = sys.argv[1:]
run = lambda: subprocess.Popen([sys.executable, script, page, "--no-open", "--timeout", "20"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
line = lambda p: p.stderr.readline().split(": ", 1)[1].strip()
p = run(); assert line(p).startswith("http://127.0.0.1:"); p.kill()  # Tailscale not working
pathlib.Path(tmp, "bin/tailscale").write_text(f"""#!/bin/sh
if [ "$1" = status ]; then
  echo '{{"BackendState":"Running","Self":{{"DNSName":"localhost.","UserID":7}},"User":{{"7":{{"LoginName":"me@example.com"}}}}}}'
else
  echo "$@" > {tmp}/args; echo $$ > {tmp}/pid; exec sleep 60
fi
""")
def get(url, login=None):
    h = {"X-Forwarded-For": "100.64.0.2", **({"Tailscale-User-Login": login} if login else {})}
    try: return urllib.request.urlopen(urllib.request.Request(url, headers=h)).status
    except urllib.error.HTTPError as e: return e.code
def gone(pid):
    for _ in range(30):
        try: os.kill(pid, 0)
        except ProcessLookupError: return True
        time.sleep(0.1)
for stop in ("quit", "kill"):
    p = run(); url = line(p); port = url.split(":")[2].split("/")[0]
    assert url == f"http://localhost:{port}/c.html", url
    assert pathlib.Path(tmp, "args").read_text().split() == ["serve", f"--http={port}", port]
    assert [get(url, "me@example.com"), get(url, "other@example.com"), get(url)] == [200, 403, 403]
    pid = int(pathlib.Path(tmp, "pid").read_text())
    if stop == "kill": p.kill()
    else: urllib.request.urlopen(f"http://127.0.0.1:{port}/__prism/quit", b"")
    p.wait(10); assert gone(pid), f"the share is still up after {stop}"
PY

# no em dashes in anything the agent reads
dash=$(printf "\342\200\224")
! grep -rl "$dash" "$root/hooks" "$root/skills" "$root/templates" "$root/AGENTS.md" >/dev/null 2>&1 || fail "em dash found"
echo "ok"
