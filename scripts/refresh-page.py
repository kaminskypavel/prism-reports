#!/usr/bin/env python3
"""Give decision pages the current template: their head, data, answers and own extra styles stay, the engine is replaced.

Only pages that have a data block (script#page); older ones need /prism-reports:fix-report first.
Usage: python3 refresh-page.py <page.html | folder> ...
"""
import pathlib
import re
import sys

T = (pathlib.Path(__file__).resolve().parent.parent / "templates/decision-page.html").read_text(encoding="utf-8")
DATA = r'<script type="application/json" id="page">.*?</script>'
METAS = r'(?m)(?:^<meta name="report-(?!prism)[^>]*>\s*)+'  # at a line start: the template's comments name a meta too


def refresh(src: str) -> str:
    keep = lambda pat, s: next(iter(re.findall(pat, s, re.S)), "")
    bare = re.sub(r"<!--.*?-->", "", re.sub(DATA, "", src, flags=re.S), flags=re.S)
    head = bare[: bare.find("</head>")]
    out = re.sub(r"(?m)^<html[^>]*>", lambda _: keep(r"<html[^>]*>", bare), T, count=1)
    out = re.sub(r"<title>.*?</title>", lambda _: keep(r"<title>.*?</title>", head), out, count=1, flags=re.S)
    metas = re.findall(r'<meta name="report-(?!prism)[^>]*>', head)
    out = re.sub(METAS, lambda _: "\n".join(metas) + "\n", out, count=1)
    out = re.sub(DATA, lambda _: keep(DATA, src), out, count=1, flags=re.S)
    out = re.sub(r'<a class="report-back".*?</a>', lambda _: keep(r'<a[^>]*class="report-back".*?</a>', bare), out, count=1, flags=re.S)
    extra = re.findall(r"<style[^>]*>.*?</style>", head, re.S)[1:] + re.findall(r'<script type="application/json" id="prism-picks">.*?</script>', src, re.S)[:1]
    return out.replace("</head>", "".join(x + "\n" for x in extra) + "</head>", 1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for a in map(pathlib.Path, sys.argv[1:]):
        for f in sorted(a.rglob("*.html")) if a.is_dir() else [a]:
            src = f.read_text(encoding="utf-8", errors="ignore")
            if not re.search(DATA, src, re.S):
                if not a.is_dir():
                    print(f"skipped, no data block: {f}")
                continue
            new = refresh(src)
            if new != src:
                f.write_text(new, encoding="utf-8")
                print(f"refreshed: {f}")
