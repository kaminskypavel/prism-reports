#!/usr/bin/env python3
"""Give prism pages the current look: the template's style and scripts are replaced, the content, the sent answers and the page's own rules stay.

A page from an older format is also tidied once, so it says each fact once: "Decided:" labels, Picked chips and a One thing that repeats the
answer go, and what only records a round (its date, notes, captions, numbers) folds into "Notes from this round" at its end.
Pages made with 0.4.x keep their words in script#page: those are skipped, restore the version before it or rewrite them.
Usage: python3 refresh-page.py <page.html | folder> ...
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent.parent / "templates"
ASK, READ = ((HERE / f"{n}.html").read_text(encoding="utf-8") for n in ("decision-page", "daylight-report"))
STYLE = re.compile(r"<style>\n(?:@import[^\n]*\n)?(?:/\*.*?\*/\n)?:root\s*\{.*?</style>", re.S)
SCRIPT = re.compile(r"^<script>\n/\* (?:Tables: every|Answers: every|Decision page: Pick|Answers already sent|Rounds as a list|Previews fit|Video player|The sidebar's head|Facelift motion).*?^</script>\n?", re.S | re.M)
END = "/* end of the template."  # in the style: a page's own rules follow it
TAG = '<meta name="report-prism" content="{}">'
NOW = re.search(r'name="report-prism" content="([^"]*)"', ASK).group(1)


def own_rules(style: str) -> str:
    """The page's own rules in the template's style block: whatever follows its last line."""
    lines = style.removesuffix("</style>").rstrip().split("\n")
    last = next((i for i in range(len(lines) - 1, -1, -1) if lines[i].startswith((END, "nav.toc .pill{"))), len(lines))
    return "\n".join(lines[last + 1 :])


def once(part: str) -> str:
    """One round (or a whole decision page) of an older format, each fact said once."""
    notes: list[str] = []
    asks = bool(re.search(r"\sdata-q=", part))

    def fold(m: re.Match) -> str:
        notes.append(m[m.lastindex or 0].strip())
        return m[1] if (m.lastindex or 0) > 1 else ""

    def cta(m: re.Match) -> str:
        one = re.search(r'<p class="one">(.*?)</p>', m[0], re.S)
        said = re.sub(r"<[^>]+>", "", one[1] if one else "").strip()
        if not asks and not re.match(r"decided|approved|no pick|no answer|sent", said, re.I):
            return m[0]
        notes.extend(re.findall(r'<ol class="next">.*?</ol>', m[0], re.S) if not asks else [])
        words = lambda x: set(re.findall(r"\w{4,}", re.sub(r"<[^>]+>", " ", x).lower()))
        if not asks and words(said) - words(part.replace(m[0], "")) - {"decided", "approved"}:  # it says something the round does not
            notes.append(f'<p class="note">{re.sub(r"</?mark>", "", one[1])}</p>')
        link = re.search(r"<a\b.*?</a>", one[1], re.S) if one and not asks else None
        return f'\n  <p class="go-next">Next: {link[0]}</p>' if link else ""

    part = re.sub(r'\s*<div class="cta">(?:(?!</?div).)*(?:<ol class="next">.*?</ol>)?\s*</div>', cta, part, flags=re.S)
    head, sec, rest = part.partition("<section")
    head = re.sub(r'\s*<p class="(?:sub|note)">.*?</p>', fold, head, flags=re.S)
    if not asks:
        head = re.sub(r'\s*<div class="stats">(?:\s*<(?:div|a) class="stat\b(?:(?!</?div\b|</a>).)*</(?:div|a)>)*\s*</div>', fold, head, flags=re.S)
        up = lambda m: m[1] + m[2].upper()
        head = re.sub(r'(<p class="lede">\s*)(?:Decided|Approved):\s*(?:[A-Z], )?(\w)', up, head)
        rest = re.sub(r'(</h2>\s*<span class="chip[^"]*">\s*)Decided:\s*(?:[A-Z], )?(\w)', up, rest)
        rest = re.sub(r'\s*<span class="chip[^"]*">Picked</span>', "", rest)
        rest = re.sub(r'(<p class="thesis">(?:(?!</p>).)*</p>)\s*(<p class="cap"[^>]*>.*?</p>)', fold, rest, flags=re.S)
    rest = re.sub(r'\s*<p class="round-meta">.*?</p>', fold, rest, flags=re.S)
    part = head + sec + rest
    if notes:
        d = '\n    <details><summary>Notes from this round</summary>\n      {}\n    </details>'.format("\n      ".join(notes))
        app = re.search(r'<section id="[^"]*appendix"[^>]*>\s*<div class="dh">.*?</div>', part, re.S)
        at = app.end() if app else part.rfind("</section>") + len("</section>") if "</section>" in part else part.rfind("</header>") + len("</header>")
        part = part[:at] + d + part[at:]
    return part


def poster(body: str) -> str:
    """A report made with 0.4: its header.poster goes back into the column, the move under it."""
    m = re.search(r'<header class="poster">(.*?)</header>\s*<div class="wrap">', body, re.S)
    if not m:
        return body
    head = re.sub(r"<!--.*?-->\s*", "", m[1], flags=re.S)
    back = re.search(r'<a class="report-back".*?</a>', head, re.S)
    head = head.replace(back[0], "", 1) if back else head
    head, cta, move = head.partition('<div class="cta">')
    return body[: m.start()] + f'<div class="wrap">\n  {back[0] if back else ""}\n  <header>\n  {head.strip()}\n  </header>\n  {cta}{move.strip()}' + body[m.end() :]


def tidy(body: str) -> str:
    body = poster(body)
    # the wall of 0.3.36: the list of rounds says what each one decided now
    body = re.sub(r'\s*<div class="round wall" id="decided">.*?(?=\n</div>\n*$|\s*<div class="round")', "", body, flags=re.S)
    body = re.sub(r'\s*<a href="#decided"[^>]*>.*?</a>', "", body, count=1, flags=re.S)
    at = [m.start() for m in re.finditer(r'<div class="round" id="', body)]
    if at:
        return body[: at[0]] + "".join(once(body[a:b]) for a, b in zip(at, at[1:] + [None]))
    if re.search(r'class="opts?\b', body):
        return once(body)
    sub = re.search(r'\s*(<p class="sub">.*?</p>)', body, re.S)  # a report: its meta line goes last
    if sub and "</section>" in body:
        body = body.replace(sub[0], "", 1)
        at = body.rfind("</section>") + len("</section>")
        body = f"{body[:at]}\n  {sub[1]}{body[at:]}"
    return body


def refresh(src: str) -> str | None:
    """The page with today's template around it, or None when it is not a page this can read."""
    old = STYLE.search(src)
    if not old or 'id="page"' in src or "data-dots=" in re.sub(r"<!--.*?-->|<(script|style).*?</\1>", "", src, flags=re.S) or "--accent-tint" not in old[0] or "<body" not in src:
        return None
    ver = re.search(r'<meta name="report-prism" content="([^"]*)">', src)
    start, stop = src.index("<body"), min((m.start() for m in SCRIPT.finditer(src)), default=src.rfind("</body>"))
    body, tail = src[start:stop], SCRIPT.sub("", src[stop:])
    if not ver or ver[1] != NOW:
        body = tidy(body)
    t = ASK if re.search(r'class="opts?\b', body) else READ
    metas = src[: old.start()].replace(ver[0], TAG.format(NOW), 1) if ver else src[: old.start()] + TAG.format(NOW) + "\n"
    metas = re.sub(r"(<!doctype html>\n)<!--(?:(?!-->).)*template(?:(?!-->).)*-->\n", r"\1", metas, count=1, flags=re.S | re.I)  # an old template's how-to
    own = own_rules(old[0])
    head = metas + STYLE.search(t)[0].removesuffix("</style>") + (own + "\n" if own.strip() else "") + "</style>" + src[old.end() : start]
    if re.search(r"color-scheme:\s*dark", old[0].split("}")[0]):
        head = re.sub(r"(?m)^<html(?![^>]*class=)", '<html class="dark"', head, count=1)
    if not body.endswith("\n"):  # a block is only found again at the start of a line
        body += "\n"
    return head + body + "".join(m[0] for m in SCRIPT.finditer(t)) + tail


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for a in map(pathlib.Path, sys.argv[1:]):
        for f in sorted(p for p in a.rglob("*.html") if p.name != "index.html") if a.is_dir() else [a]:
            src = f.read_text(encoding="utf-8", errors="ignore")
            new = refresh(src)
            if new is None:
                if not a.is_dir() or 'id="page"' in src:
                    print(f"skipped, {'made with 0.4: restore or rewrite it' if 'id=' + chr(34) + 'page' in src else 'not a prism page'}: {f}")
            elif new != src:
                f.write_text(new, encoding="utf-8")
                print(f"refreshed: {f}")
