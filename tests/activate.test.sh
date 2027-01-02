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
grep -q "Every number shows where it came from" "$root/hooks/always.md" || fail "number source rule missing"
grep -q "One thing" "$root/hooks/always.md" || fail "one thing rule missing"
grep -q "collect-answers.py" "$root/hooks/always.md" || fail "send results rule missing"
grep -q "python3 -m webbrowser" "$root/hooks/always.md" || fail "open-in-browser rule missing"
grep -q "each fact once" "$root/hooks/always.md" && grep -q "Older rounds keep every option they offered" "$root/hooks/always.md" || fail "decision page rule missing"
grep -q "report-model" "$root/hooks/always.md" || fail "made-by rule missing"
for t in daylight-report midnight-report decision-page; do for x in 'report-theme' 'report-model' 'report-effort' '_blank' 'data-tip' '/__prism/stamp' 'nav.rounds' 'plyr@' 'end of the template'; do grep -q -- "$x" "$root/templates/$t.html" || fail "$t lost $x"; done; done
sed 's/<html lang="en" class="dark"/<html lang="en"/' "$root/templates/midnight-report.html" | cmp -s - "$root/templates/daylight-report.html" || fail "midnight is not daylight with class=dark"
for x in 'data-q="' 'data-multi' 'Close tab' 'Next question' 'Copy results' 'prism-picks' 'Anything else?' 'opt on"'; do grep -q "$x" "$root/templates/decision-page.html" || fail "decision page lost $x"; done
python3 "$root/scripts/collect-answers.py" -h >/dev/null || fail "collect-answers.py broken"

# a repo with pages in an older format gets one offer to rewrite them; current pages, mockups and a "no" do not
rp=$(mktemp -d); mkdir -p "$rp/docs/reports"; cp "$root/templates/daylight-report.html" "$rp/docs/reports/new.html"; echo '<p class="cta">mockup</p>' > "$rp/docs/reports/mock.html"
offer() { CLAUDE_PROJECT_DIR="$rp" run | grep -o "has [0-9]* pages in an older" || true; }
[ -z "$(offer)" ] || fail "offers a rewrite of current pages"
echo '<style>:root{--accent-tint:#eee}</style>' > "$rp/docs/reports/old page.html"
[ "$(offer)" = "has 1 pages in an older" ] || fail "does not offer to rewrite older pages"
CLAUDE_PROJECT_DIR="$rp" PLUGIN_ROOT="$root" sh "$root/hooks/prism-activate.sh" --agy | grep -q "older prism format" || fail "agy mode has no rewrite offer"
python3 "$root/scripts/reports-index.py" "$rp/docs/reports" | grep -q "1 of 3 pages are in an older" || fail "index does not count older pages"
touch "$rp/docs/.prism-keep-old"; [ -z "$(offer)" ] || fail "asks again after a no"
rm -rf "$rp"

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
url = "/".join(p.stderr.readline().split(": ", 1)[1].split("/")[:3]) + "/__prism"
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

# one topic, one page: rounds are a list, a new topic is a new page; a tab that reloads itself, Send keeps the tab
grep -q "One topic, one page" "$root/hooks/always.md" || fail "one page per topic rule missing"
grep -q "A new topic is a new page" "$root/hooks/always.md" || fail "new topic rule missing"
grep -q 'class="tabs"' "$root/scripts/reports-index.py" || fail "index does not link chat tabs"
grep -q "the user sees them first" "$root/hooks/always.md" && grep -q "First show the user these answers" "$root/scripts/collect-answers.py" || fail "answers-in-chat rule missing"
grep -q "prism-picks" "$root/hooks/always.md" || fail "picks-in-the-page rule missing"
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
url = "/".join(p.stderr.readline().split(": ", 1)[1].split("/")[:3]) + "/__prism"
body = {"text": "Answers from \"Logo\" (/x.html)\n1. Which logo?: B (Round). Note: thinner / and [image: a/b.png]\n2. Ship 'it'?: no answer\nGeneral note: hurry", "answers": [{"q": "Which logo?", "a": "B </script><b>", "keys": ["B"], "note": ""}, {"q": "Ship 'it'?", "a": "", "keys": [], "note": ""}], "note": ""}
urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}))
out = p.communicate(timeout=10)[0]; assert "1. Which logo?: B (Round). Note: thinner" in out, out
log = repo / "task.output"; log.write_text(f"Waiting for answers: x\n{out}First show the user\nThe picks are now\n")  # the hook hands them to the user, framed, when the command ends
hook = lambda prompt: subprocess.run([sys.executable, f"{S}/../hooks/prism-answers.py"], input=json.dumps({"prompt": prompt}), check=True, capture_output=True, text=True).stdout
note = f"<task-notification>\n<output-file>{log}</output-file>\n</task-notification>"
told = json.loads(hook(note)); shown = told["systemMessage"].strip()
assert "1. Which logo?\n   ✅ B (Round)\n   💬 thinner\n      and [image: a/b.png]\n\n2. Ship 'it'?\n   ⬜ no answer\n\nGeneral note\n   💬 hurry\n\n🟪" in shown and shown.startswith("🟪") and "First show" not in shown, shown
assert "do not repeat" in told["hookSpecificOutput"]["additionalContext"], told
log.write_text(f"{shown}\nFirst show this block\n"); again = json.loads(hook(note))["systemMessage"]; assert again.count("YOUR ANSWERS") == 1 and "✅ B (Round)" in again, again  # 0.5.19 framed them itself
assert hook("hello") == "" == hook(f"<output-file>{page}</output-file> <output-file>/nowhere</output-file>"); log.unlink()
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
# the index, --chat and the refresh read a real page; a refresh swaps the look and keeps the page's own words, rules, metas and answers
mkdir -p "$tmp/d"; sed 's/content="Theme"/content="Brand"/' "$root/templates/decision-page.html" > "$tmp/d/2026-01-04-signup.html"; sed 's/content="Theme"/content="Money"/' "$root/templates/daylight-report.html" > "$tmp/d/2026-01-05-host.html"
python3 - "$root/scripts" "$tmp/d" <<'PY' || fail "the index, --chat or refresh-page.py misreads a page"
import json, pathlib, re, subprocess, sys
S, d = sys.argv[1], pathlib.Path(sys.argv[2]); page = d / "2026-01-04-signup.html"
def index():
    subprocess.run([sys.executable, f"{S}/reports-index.py", str(d), "--title", "Designs", "--fixed"], check=True, capture_output=True)
    t = json.loads(re.search(r"const T=(.*?),SPAN=", (d / "index.html").read_text()).group(1))
    return {x["n"]: x["p"][0] for x in t}
r = index(); assert len(r["Brand"]["q"]) == 3 and r["Brand"]["s"] == "Open", r
assert r["Money"]["a"] == "Yes, once Dana confirms two terms." and not r["Money"]["q"], r
for f in d.glob("2026*"): assert f.read_text().count('class="report-back"') == 1 and "All designs</a>" in f.read_text(), f
before = page.read_text(); index(); assert page.read_text() == before, "a second run changes the page"
subprocess.run([sys.executable, f"{S}/collect-answers.py", str(page), "--chat", json.dumps({q: "A" for q in r["Brand"]["q"]})], check=True, capture_output=True)
assert '{"round-2":' in page.read_text()
run = lambda: subprocess.run([sys.executable, f"{S}/refresh-page.py", str(d)], check=True, capture_output=True, text=True).stdout
engine, end = "/* Tables: every", "/* end of the template. A page's own rules go below this line */"
full = page.read_text().replace('<html lang="en">', '<html lang="he" class="dark">').replace("</head>", "<style>.mine{}</style>\n</head>"); assert engine in full and end in full
page.write_text(full.replace("--accent:#6a48f2", "--accent:#123456").replace(end, end + "\n.own{}")); run(); got = page.read_text()
assert "#123456" not in got and all(x in got for x in ('<html lang="he" class="dark">', 'content="Brand"', ".mine{}", ".own{}", '{"round-2":')), "refresh lost something"
assert run() == "", "a second refresh changes the page"
r = index(); assert r["Brand"]["s"] == "Decided" and not r["Brand"]["q"], r
# a page from before 0.4: new look, every option and picture kept, its record folded, said-twice boxes gone
old = d / "2026-01-06-old.html"
old.write_text("""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Logo</title><style>
:root{--accent-tint:#eee}
nav.toc .pill{color:red}
.mine2{}
</style></head><body><nav class="rounds"><a href="#round-2"><b>Colour</b></a><a href="#round-1"><b>Logo</b></a></nav><div class="wrap">
<div class="round" id="round-2"><header><h1>Which colour?</h1></header><section id="round-2-c"><h2>Which colour?</h2><div class="opts" data-q="Which colour?"><article class="opt" data-key="A"><div class="opt-h"><b>A. Red</b></div><button class="pick" type="button">Pick A</button></article></div></section></div>
<div class="round" id="round-1"><header><h1>Which logo?</h1><p class="lede">The fox.</p><p class="sub">2 Jan, the fox was drawn twice</p></header><div class="cta"><p class="one-h">One thing</p><p class="one"><mark>Decided: the fox.</mark></p></div>
<section id="round-1-l"><div class="dh"><h2>Which logo?</h2><span class="chip good">Decided: the fox</span></div><div class="opts"><article class="opt on" data-key="A"><div class="opt-h"><b>A. The fox</b></div><img src="fox.webp" alt="A fox"></article><article class="opt" data-key="B"><div class="opt-h"><b>B. The owl</b></div><img src="owl.webp" alt="An owl"></article></div></section></div>
</div>
<script>
/* Decision page: Pick buttons inside .opt[data-key] */ old()
</script>
</body></html>""")
assert run().count("2026-01-06-old") == 1; got = old.read_text()
assert all(x in got for x in ("--accent:#6a48f2", ".mine2{}", "fox.webp", "owl.webp", "B. The owl", 'class="opt on"', 'data-q="Which colour?"', "the fox was drawn twice", "Notes from this round")), got[-3000:]
assert "old()" not in got, "an old pick script stays and clears the marks"
assert "Decided:" not in re.sub(r"<(script|style).*?</\1>", "", got, flags=re.S) and run() == "", "an old page is not tidied, or not once"
state = lambda: next(v["s"] for k, v in index().items() if k not in ("Brand", "Money"))
assert state() == "Open"; old.write_text(old.read_text().replace(' data-q="Which colour?"', "")); assert state() == "Decided", "a page with picked cards and no question is not Decided"
PY
echo "<p>x</p>" > "$tmp/c.html"
python3 - "$root/scripts/collect-answers.py" "$tmp/c.html" <<'PY' || fail "same port per page or handover broken"
import os, subprocess, sys, time, urllib.request
run = lambda: subprocess.Popen([sys.executable, sys.argv[1], sys.argv[2], "--no-open", "--timeout", "20"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
a = run(); ua = a.stderr.readline().split(": ", 1)[1].strip()
stamp = lambda: urllib.request.urlopen("/".join(ua.split("/")[:3]) + "/__prism/stamp").read()
s1 = stamp(); os.utime(sys.argv[2], (time.time() + 5,) * 2); assert stamp() != s1, "file change does not change the stamp"
b = run(); ub = b.stderr.readline().split(": ", 1)[1].strip()
assert ua == ub, (ua, ub)
assert "Handed over" in a.communicate(timeout=10)[1]
b.kill()
PY

# a served page's links open the repo's own files, and nothing that no page links to
mkdir -p "$tmp/repo/.git" "$tmp/repo/src" "$tmp/repo/docs/reports"
python3 - "$root/scripts/collect-answers.py" "$tmp/repo" <<'PY' || fail "local links are broken on a served page"
import pathlib, subprocess, sys, urllib.error, urllib.parse, urllib.request
S, r = sys.argv[1], pathlib.Path(sys.argv[2])
(r / "src/a b.ts").write_text("const שלום = 1;\n"); (r / "src/other.ts").write_text("x"); (r / ".env").write_text("KEY=1")
(r / "docs/index.html").write_text("hub"); (r / "docs/reports/p.html").write_text('<a href="../../src/a%20b.ts#L1">a</a><a href="../index.html">hub</a><a href="../../src">folder</a>'); (r / "docs/reports/q.html").write_text('<a href="../../src/other.ts">b</a>')
p = subprocess.Popen([sys.executable, S, str(r / "docs/reports/p.html"), "--no-open", "--timeout", "20"], stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
url = p.stderr.readline().split(": ", 1)[1].strip()
def get(link):
    try: a = urllib.request.urlopen(urllib.parse.urljoin(url, link)); return a.status, a.headers["Content-Type"], a.read().decode()
    except urllib.error.HTTPError as e: return e.code, "", ""
assert url.endswith("/docs/reports/p.html"), url
assert get("../../src/a%20b.ts") == (200, "text/plain; charset=utf-8", "const שלום = 1;\n"), get("../../src/a%20b.ts")
assert get("../index.html")[2] == "hub"
assert [get(u)[0] for u in ("../../src/other.ts", "../../.env", "/.git/", "/src/", "../../../x")] == [404] * 5
assert "/docs/reports/p.html" in get("/p.html")[2]  # the address before 0.5.6
def ask(path, body=None, **h):  # another website: a name pointed at this machine, or a post from its own page
    try: return urllib.request.urlopen(urllib.request.Request(urllib.parse.urljoin(url, path), body, h)).status
    except urllib.error.HTTPError as e: return e.code
assert ask("/docs/index.html", Host="evil.example") == ask("/__prism", b"do this", Origin="http://evil.example") == 403 and p.poll() is None
assert ask("/__prism", b"mine", Origin=url.split("/docs")[0]) == 204 and p.wait(5) == 0
p.kill()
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

# a browser jumps inside a video by asking for a part of the file
python3 - "$root/scripts/collect-answers.py" "$tmp/v" <<'PY' || fail "a part of a file is served wrong"
import pathlib, subprocess, sys, urllib.error, urllib.parse, urllib.request
d = pathlib.Path(sys.argv[2], "docs"); d.mkdir(parents=True); data = bytes(range(256)) * 1000
(d / "a.mp4").write_bytes(data); (d / "p.html").write_text("page")
p = subprocess.Popen([sys.executable, sys.argv[1], str(d / "p.html"), "--no-open", "--timeout", "20"], stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
url = urllib.parse.urljoin(p.stderr.readline().split(": ", 1)[1].strip(), "a.mp4")
def get(**h):
    try: r = urllib.request.urlopen(urllib.request.Request(url, headers={k.replace("_", "-"): v for k, v in h.items()})); return r.status, r.headers["Content-Range"], r.read()
    except urllib.error.HTTPError as e: return e.code, e.headers["Content-Range"], b""
n = len(data)
assert get() == (200, None, data)
assert get(Range="bytes=0-") == (206, f"bytes 0-{n - 1}/{n}", data)
assert get(Range="bytes=100000-200000") == (206, f"bytes 100000-200000/{n}", data[100000:200001])
assert get(Range="bytes=-5") == (206, f"bytes {n - 5}-{n - 1}/{n}", data[-5:])
assert get(Range=f"bytes={n - 2}-{n + 9}")[2] == data[-2:]
assert get(Range=f"bytes={n}-") == (416, f"bytes */{n}", b"")
assert get(Range="bytes=5-9", If_Range="Mon, 01 Jan 2024 00:00:00 GMT")[0] == 200
p.kill()
PY

# no em dashes in anything the agent reads
dash=$(printf "\342\200\224")
! grep -rl "$dash" "$root/hooks" "$root/skills" "$root/templates" "$root/AGENTS.md" >/dev/null 2>&1 || fail "em dash found"
echo "ok"
