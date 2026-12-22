#!/usr/bin/env python3
"""Build <reports_dir>/index.html (one coloured cover per theme, search, and a table of every page to sort, group and filter) and give every report a back link to it.

Usage:
  python3 ~/.claude/templates/reports-index.py <reports_dir> [--title Designs] [--fixed] [--topics topics.json] [--themes themes.json]
  python3 ~/.claude/templates/reports-index.py <docs_dir> --hub [--title "Project name"]

--title names the index and its back links (default "Reports": "All reports").
--hub builds <dir>/index.html over every index this script built below <dir> (up to 3 levels down): the same covers, all
folders together. It keeps its title across runs. Once a hub exists, every normal run below it adds an "All <hub folder>"
link to the index it builds and refreshes the hub.
--fixed pins the back link to a corner instead of placing it in the page flow
(bottom-left corner, so it clears the mockup's own header) for design mockups and prototypes
whose own layout must not shift. Pages built from a prism template (a .wrap column with a .cta)
always get the link first in their content column instead, so it lines up with the page.

Reports are <dir>/*.html and <dir>/*/index.html (one level down). For each report:
  title   <title>, else the first <h1>
  date    <meta name="report-date" content="YYYY-MM-DD HH:MM">, else the YYYY-MM-DD prefix of the file or
          folder name plus the time the file or folder was created (when that is the same day). The result
          is written back as the meta tag, so the order survives a git checkout.
  theme   <meta name="report-theme" content="...">: the cover it sits under, 4 to 8 per project. Without one, "Everything else";
          in a folder where no page has one, the topic is the cover (up to 8 topics).
  topic   <meta name="report-topic" content="...">, else "Unsorted": one thread; its newest page speaks for it
  now     <meta name="report-now" content="...">: what is true now, 9 words at most. The newest one is the cover's line.
  cover   <meta name="report-cover" content="path/from/page.jpg"> (add data-cutout for a picture without a background), else
          the page's first local picture
  state   Open: the newest round has a question without an answer. Decided: collect-answers.py wrote the picks into the page,
          or it asks nothing and has a picked card (class "on"), or its One thing starts with "Decided". <meta name="report-commit" content="sha"> moves it on: Built once git has
          the commit, Live once it is on the default branch.
A report with <meta name="report-index" content="skip"> is left out.
covers.json beside the hub (or beside a lone index) sets each cover: {"Theme": {"line": "what is true now", "cover": "covers/x.webp",
"cutout": true}}. Its order is the order and the colours of the covers. Without it a cover takes the newest page's line and picture.
--topics and --themes take {"<file path relative to reports_dir>": "<value>"} and write the meta tag into
reports that lack one (a one-time retrofit). Every report without a link of class
"report-back" gets one as the first element of <body>. Safe to rerun after every new report.
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

FLOW = "display:inline-block;margin:16px 0 0 16px;"
COLUMN = "display:inline-block;margin:0 0 18px;"
FIXED = "position:fixed;bottom:12px;left:12px;z-index:2147483647;opacity:.92;"
BACK = (
    '<a class="report-back" dir="ltr" href="{href}" target="_blank" rel="noopener" style="{place}'
    "padding:6px 14px;border-radius:999px;background:#141414;color:#fff;text-decoration:none;"
    'font:600 13px/1.4 -apple-system,BlinkMacSystemFont,&quot;Segoe UI&quot;,sans-serif">&larr; All {label}</a>'
)
HUB = "reports-hub"
MARK = "built by ~/.claude/templates/reports-index.py"
# (cover, text on it): text passes 4.5:1. Themes take them in order of their first page, so a colour stays with its theme.
COLORS = [("#2347d9", "#fff"), ("#ff8f6b", "#2b0f06"), ("#c9baff", "#1b1140"), ("#0b6650", "#fff"), ("#a6dbff", "#06263b"), ("#ffb9d0", "#3a0a1e"), ("#23262e", "#fff"), ("#b8ecd2", "#06281b")]
REST = "Everything else"


def meta(src: str, name: str) -> str | None:
    m = re.search(rf'<meta\s+name="{name}"\s+content="([^"]*)"', src, re.I) or re.search(
        rf'<meta\s+content="([^"]*)"\s+name="{name}"', src, re.I
    )
    return html.unescape(m.group(1)) if m else None


FORMAT = meta((Path(__file__).resolve().parent.parent / "templates/decision-page.html").read_text(), "report-prism")


def old_format(src: str) -> bool:
    """A page made from a prism template (they all define --accent-tint, or carry the tag) in an earlier format. Mockups do not count."""
    v = meta(src, "report-prism")
    return v != FORMAT and (v is not None or "--accent-tint" in src)


def set_head_meta(src: str, name: str, value: str) -> str:
    """Replace the meta tag's content, or add the tag to <head>."""
    pat = re.compile(rf'(<meta\s+name="{name}"\s+content=")[^"]*(")|(<meta\s+content=")[^"]*("\s+name="{name}")', re.I)
    m = pat.search(src)
    if not m:
        return add_head_meta(src, name, value)
    v = html.escape(value, quote=True)
    new = f"{m.group(1)}{v}{m.group(2)}" if m.group(1) else f"{m.group(3)}{v}{m.group(4)}"
    return src[: m.start()] + new + src[m.end() :]


def created(path: Path) -> datetime:
    st = path.stat()
    return datetime.fromtimestamp(getattr(st, "st_birthtime", st.st_mtime))


def report_date(src: str, rel: str, f: Path, root: Path) -> str:
    """YYYY-MM-DD HH:MM when known, else YYYY-MM-DD."""
    d = meta(src, "report-date") or ""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", d):
        return d
    day = d[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d[:10]) else (re.match(r"(\d{4}-\d{2}-\d{2})", rel) or [None, ""])[1]
    born = created(root / rel.split("/")[0] if "/" in rel else f)
    if not day:
        return born.strftime("%Y-%m-%d %H:%M")
    return born.strftime("%Y-%m-%d %H:%M") if born.strftime("%Y-%m-%d") == day else day


def add_head_meta(src: str, name: str, value: str) -> str:
    tag = f'<meta name="{name}" content="{html.escape(value, quote=True)}">'
    m = re.search(r"<head[^>]*>", src, re.I)
    return src[: m.end()] + "\n" + tag + src[m.end() :] if m else tag + src


def find_hub(root: Path) -> Path | None:
    """Nearest folder above root, up to the git root, whose index.html is a hub built with --hub."""
    for d in root.parents:
        f = d / "index.html"
        if f.is_file() and meta(f.read_text(errors="ignore"), HUB):
            return d
        if (d / ".git").exists():
            return None
    return None


PAGE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{{HUB}}<title>{{TITLE}}</title><!-- built by ~/.claude/templates/reports-index.py --><style>
:root{--bg:#f5f5f2;--ink:#141414;--mute:#5c5c56;--line:#e8e8e3;--edge:#8f8f88;--ease:cubic-bezier(.16,1,.3,1)}*{box-sizing:border-box}
html{scrollbar-color:#c9c9c2 transparent}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased;caret-color:var(--ink)}
::selection{background:var(--ink);color:#fff}:focus-visible{outline:2px solid var(--ink);outline-offset:2px}a{color:inherit;text-decoration:none}h1,h2,p{margin:0}button{font:inherit;color:inherit;background:none;border:0;padding:0;cursor:pointer}[hidden]{display:none!important}
.wrap{max-width:1248px;margin:0 auto;padding-inline:28px}h2{letter-spacing:-.02em;line-height:1.15;text-wrap:balance}
header{display:flex;gap:16px;align-items:center;padding-block:22px 20px}h1{font-size:24px;letter-spacing:-.025em;line-height:1.2}.up{color:var(--mute);font-size:15px}.up::after{content:"/";margin-left:16px;color:#b9b9b2}.up:hover{color:var(--ink)}
/* controls: one height, one border, one radius */
input,select,.clear{height:40px;font:inherit;color:inherit;border-radius:10px}input,select{background:#fff;border:1px solid var(--edge);transition:border-color .15s,box-shadow .15s}input:hover,select:hover{border-color:var(--ink)}
input{padding:0 12px 0 36px;background:#fff url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' fill='none' stroke='%235c5c56' stroke-width='1.6' stroke-linecap='round'%3E%3Ccircle cx='7' cy='7' r='4.6'/%3E%3Cpath d='m10.5 10.5 3.6 3.6'/%3E%3C/svg%3E") 12px 50%/16px no-repeat}input::placeholder{color:var(--mute);opacity:1}input:focus{outline:0;border-color:var(--ink);box-shadow:0 0 0 1px var(--ink)}#q{width:min(380px,100%);margin-left:auto}
select{appearance:none;-webkit-appearance:none;padding:0 34px 0 13px;cursor:pointer;background:#fff url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' fill='none' stroke='%235c5c56' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m2.5 4.5 3.5 3.5 3.5-3.5'/%3E%3C/svg%3E") right 12px center no-repeat}
select.on{background-color:var(--ink);border-color:var(--ink);color:#fff;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' fill='none' stroke='%23fff' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m2.5 4.5 3.5 3.5 3.5-3.5'/%3E%3C/svg%3E")}select.on option{background:#fff;color:var(--ink)}
.clear{padding:0 4px;color:var(--mute);text-decoration:underline;text-underline-offset:3px}.clear:hover{color:var(--ink)}
/* covers: the colour names the theme, a white button waits for the reader */
.g{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:14px}
.c{position:relative;display:flex;flex-direction:column;background:var(--b);color:var(--f);border-radius:16px;overflow:hidden;padding:24px 26px;min-height:196px}.c.w2.has{min-height:276px}.c.w3.ask{min-height:300px}
.c h2{font-size:26px}.c h2 a::after{content:"";position:absolute;inset:0}.c h2 a:focus-visible{outline:0}.c:has(h2 a:focus-visible){outline:3px solid var(--ink);outline-offset:3px}
.c p{font-size:15.5px;line-height:1.4;margin-top:6px;max-width:32ch;text-wrap:pretty}
.q{display:flex;flex-direction:column;align-items:flex-start;gap:7px;margin-top:18px;position:relative;z-index:1;max-width:100%}
.q a{max-width:100%;background:#fff;color:var(--ink);font-weight:600;font-size:14.5px;line-height:20px;border-radius:9px;padding:8px 13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transition:background .15s,color .15s}.q a:hover{background:var(--ink);color:#fff}.dk .q a:hover{background:#dfe5ff;color:var(--ink)}
.q a.more,.q a.more:hover{background:none;color:inherit;padding:2px 0;text-decoration:underline;text-underline-offset:3px}
.pic{pointer-events:none}.pic img{display:block;width:100%;height:100%;object-fit:cover;object-position:top;border-radius:10px 10px 0 0;background:#fff;box-shadow:0 0 0 1px rgb(0 0 0/.07),0 10px 28px -6px rgb(0 0 0/.28)}.pic.cut img{object-fit:contain;object-position:bottom right;border-radius:0;background:none;box-shadow:none}
.c .pic{position:absolute;right:26px;bottom:-8px;transition:transform .45s var(--ease)}.c:hover .pic{transform:translateY(-6px)}
.w2 .pic{left:26px;height:150px}.w3 .pic{width:44%;height:216px}.w3 .pic.cut{height:252px;width:40%}.w3:not(.ask) .pic{height:158px}.w3:not(.ask) .pic.cut{height:178px}.w3.has>:not(.pic){max-width:50%}.w3.has>.q{max-width:56%}
/* one theme */
.hero{background:var(--b);color:var(--f);overflow:hidden}.hero .wrap{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:40px;min-height:264px}.hero .tx{padding-block:30px 34px;align-self:center}
.hero h2{font-size:46px;letter-spacing:-.03em;line-height:1.05;margin-top:10px}.hero p{font-size:18px;line-height:1.4;margin-top:8px;text-wrap:pretty}.back{font-size:15px;text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:4px}.back:hover{text-decoration-thickness:2px}.hero .pic{align-self:end;justify-self:end;width:min(480px,100%);height:232px}
.now{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:14px;margin-top:14px}.hero+.wrap .now:first-child{margin-top:24px}
.now a{display:flex;flex-direction:column;background:#fff;border:1px solid var(--line);border-radius:14px;overflow:hidden;transition:border-color .15s}.now a:hover{border-color:var(--ink)}.now i{display:block;height:176px;padding:20px 22px 0;overflow:hidden;background:color-mix(in oklab,var(--b) 26%,#fff)}.now img{display:block;width:100%;height:170px;margin:0 auto;object-fit:cover;object-position:top;border-radius:9px 9px 0 0;background:#fff;box-shadow:0 0 0 1px rgb(0 0 0/.07),0 8px 22px -6px rgb(0 0 0/.24);transition:transform .45s var(--ease)}.now img.tall{width:172px}.now a:hover img{transform:translateY(-4px)}
.now span{padding:14px 16px 15px;font-weight:600;font-size:16px;line-height:1.35;text-wrap:pretty}.now small{display:block;margin-top:4px;font-weight:400;font-size:13.5px;color:var(--mute)}
details{margin-top:22px}summary{display:flex;align-items:center;gap:9px;cursor:pointer;color:var(--mute);list-style:none;width:fit-content}summary::-webkit-details-marker{display:none}summary:hover{color:var(--ink)}
summary::before,.gr button::before{content:"";flex:none;width:7px;height:7px;border:solid;border-width:0 1.6px 1.6px 0;transform:rotate(-45deg);transition:transform .2s var(--ease)}details[open] summary::before,.gr [aria-expanded=true]::before{transform:translateY(-2px) rotate(45deg)}
.old{list-style:none;margin:12px 0 0;padding:0}
/* every page: one table, grouped by theme until the reader picks another way */
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:44px 0 14px}.bar h2{font-size:22px}#n{color:var(--mute);margin-right:auto}#q2{width:230px}
.panel,.old{background:#fff;border:1px solid var(--line);border-radius:14px;overflow:clip}table{width:100%;border-collapse:separate;border-spacing:0;table-layout:fixed}
th,td{text-align:left;padding:0 12px;height:44px;font-weight:400;border-top:1px solid var(--line)}th:first-child,td:first-child{padding-left:20px}th:last-child,td:last-child{padding-right:20px;text-align:right;white-space:nowrap}
.hd th{border:0;height:42px;font-size:13px;font-weight:500;color:var(--mute)}.hd button:hover,.hd [aria-sort] button{color:var(--ink)}.hd .n,.hd .k{width:19%}.hd .r{width:150px}.hd .s{width:112px}.hd .d{width:104px}
input::-webkit-search-cancel-button{appearance:none;-webkit-appearance:none;width:16px;height:16px;cursor:pointer;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='16' height='16' stroke='%235c5c56' stroke-width='1.6' stroke-linecap='round'%3E%3Cpath d='m4 4 8 8m0-8-8 8'/%3E%3C/svg%3E")}
.hd [aria-sort] button::after{content:"";display:inline-block;width:5px;height:5px;margin:0 1px 3px 7px;border:solid;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}.hd [aria-sort=ascending] button::after{transform:rotate(225deg);margin-bottom:0}
.gr th{position:sticky;top:0;z-index:1;padding:0;height:42px;background:color-mix(in oklab,var(--b,#8f8f88) 16%,#fff)}.gr button{display:flex;align-items:center;gap:10px;width:100%;height:42px;padding:0 20px;font-weight:650;text-align:left}.gr i{font-style:normal;font-weight:400;color:#4b4b47}.dot{flex:none;display:inline-block;width:12px;height:12px;border-radius:4px;background:var(--b)}
tr.p{cursor:pointer}tr.p:hover td,.old li:hover{background:#f8f8f5}td.t a{display:block;font-weight:500;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:left}tr.p:hover td.t a{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}
td.m{color:var(--mute);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}td.n .dot{width:9px;height:9px;border-radius:3px;margin-right:8px}
.tabs{display:flex;gap:2px;margin-left:-7px}.tabs a{min-width:22px;height:24px;line-height:24px;padding:0 5px;border-radius:6px;font-size:13px;text-align:center;color:var(--mute)}.tabs a:hover{background:var(--ink);color:#fff}
.st{display:flex;align-items:center;gap:7px;color:var(--mute)}.st::before{content:"";margin-top:1px;width:7px;height:7px;border-radius:50%;background:#a3a39c}.st.Open{color:var(--ink);font-weight:600}.st.Open::before{background:#e08600}.st.Built::before{background:#2440e8}.st.Live::before{background:#0f8a5f}
.mr td{padding-left:20px;text-align:left!important}.mr button{color:var(--mute);height:43px}.mr button:hover{color:var(--ink);text-decoration:underline;text-underline-offset:3px}.none td{height:148px;text-align:center!important;color:var(--mute)}
.old li{display:flex;justify-content:space-between;gap:16px;padding:10px 20px;border-top:1px solid var(--line)}.old li:first-child{border:0}.old a{font-weight:500}.old a:hover{text-decoration:underline;text-underline-offset:3px}.old small{font-size:14px;color:var(--mute);white-space:nowrap}
.no-n .n,.no-k .k,.no-s .s,.no-r .r{display:none}
.foot{font-size:14px;color:var(--mute);padding-block:26px 48px}.foot a{text-decoration:underline;text-decoration-color:#b9b9b2;text-underline-offset:3px}.foot a:hover{color:var(--ink);text-decoration-color:currentColor}#all:last-child{padding-bottom:48px}
@media(max-width:1000px){.g{grid-template-columns:repeat(2,minmax(0,1fr))}.c{grid-column:auto!important}.c.w3.ask{grid-column:1/-1!important}.w3:not(.ask).has{min-height:276px}.w3:not(.ask).has>:not(.pic){max-width:none}.w3:not(.ask) .pic,.w3:not(.ask) .pic.cut{left:26px;width:auto;height:150px}}
@media(max-width:700px){.wrap{padding-inline:16px}header{padding-block:14px;flex-wrap:wrap;gap:12px}h1{font-size:22px}#q,#q2{width:100%}input,select{font-size:16px;height:44px}.g{grid-template-columns:minmax(0,1fr);gap:12px}.c,.c.w3.ask,.c.w2.has,.w3:not(.ask).has{min-height:0;padding:20px}.w3.has>*:not(.pic){max-width:none}
.c .pic,.w3 .pic,.w3 .pic.cut,.w3:not(.ask) .pic,.w3:not(.ask) .pic.cut{position:relative;inset:auto;width:auto;height:148px;margin:18px 0 -28px}.q a{padding:11px 14px;font-size:15px}.hero .wrap{grid-template-columns:minmax(0,1fr);gap:0;min-height:0}.hero h2{font-size:34px}.hero .tx{padding-block:20px}.hero .pic{height:168px;justify-self:stretch;width:auto}
.now{grid-template-columns:minmax(0,1fr)}.bar{margin-top:34px}#by{flex:1 1 100%}#ft,#fs{flex:1 1 40%;min-width:0}
table,thead,tbody{display:block}.hd{display:flex;gap:22px;padding:0 16px}.hd th{width:auto!important;height:44px;padding:0!important;display:flex;align-items:center}.hd .n,tr.p td.n{display:none}.hd button{height:44px}
.gr,.gr th{display:block}.gr button{padding:0 16px;height:46px}.gr th{height:46px}tr.p{display:grid;grid-template-columns:auto 1fr;column-gap:14px;padding:11px 16px 12px;border-top:1px solid var(--line)}tr.p td{display:block;border:0;height:auto;padding:0;text-align:left;font-size:14px}tr.p td.t{grid-column:1/-1;font-size:15.5px;margin-bottom:2px}td.t a{white-space:normal}td.s:empty{display:none!important}tr.p:hover td{background:none}.mr,.mr td,.none,.none td{display:block;height:auto;padding:0 16px}.none td{padding:52px 0;border:0}.old li{padding:11px 16px}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style></head><body>
<header class="wrap">{{UP}}<h1><a href="#">{{TITLE}}</a></h1><input id="q" type="search" aria-label="Search the pages" placeholder="Search"></header>
<main><div id="v"></div>
<section class="wrap" id="all"><div class="bar"><h2 id="h">All pages</h2><span id="n" role="status"></span><button class="clear" id="x" hidden>Clear</button><input id="q2" type="search" aria-label="Search this table" placeholder="Search this table">
<select id="by" aria-label="Group by"><option value="n">Group by theme</option><option value="k">Group by topic</option><option value="s">Group by state</option><option value="d">Group by month</option><option value="">No groups</option></select>
<select id="ft" aria-label="Filter by theme"><option value="">All themes</option></select><select id="fs" aria-label="Filter by state"><option value="">All states</option></select></div>
<div class="panel"><table id="t"></table></div></section></main>{{FOOT}}
<script>
const T={{DATA}},SPAN={{SPANS}},[q,v,q2,by,ft,fs,tb,n,h,x]=["q","v","q2","by","ft","fs","t","n","h","x"].map(i=>document.getElementById(i));
const e=s=>s.replace(/[&<>"]/g,c=>"&#"+c.charCodeAt()+";"),V=t=>`style="--b:${t.bg};--f:${t.fg}"`,dk=t=>t.fg=="#fff"?"dk":"";
const at=d=>new Date(d.replace(" ","T")),age=d=>(Date.now()-at(d))/864e5,day=d=>{const x=at(d);return isNaN(x)?"":x.toLocaleDateString("en-GB",{day:"numeric",month:"short",year:x.getFullYear()==new Date().getFullYear()?undefined:"numeric"})};
const src=p=>e(p.split("/").map(encodeURIComponent).join("/")),ln=p=>`href="${src(p.u)}" target="_blank" rel="noopener" dir="auto"`;
const label=p=>{const s=p.q.length==1?p.q[0]:p.t;return s.length>40&&s.indexOf(": ")>8?s.split(": ")[0]:s}; // a page with one question is that question; a long title keeps its first part
for(const t of T){
  t.wait=t.p.filter(p=>p.q.length&&!(age(p.d)>7));t.old=t.p.filter(p=>p.q.length&&age(p.d)>7);
  const seen=new Set;t.now=t.p.filter(p=>{const k=p.topic=="Unsorted"?p.u:p.topic.toLowerCase();if(p.q.length||seen.has(k))return false;seen.add(k);return true}).slice(0,6); // the newest page of each topic speaks for it
  if(!t.im){const c=t.p.find(p=>p.cut)||t.p.find(p=>p.c);t.im=c&&c.c;t.cut=c&&c.cut}if(!t.line){const n=t.p.find(p=>p.now);t.line=n?n.now:""}}
T.sort((a,b)=>!!b.wait.length-!!a.wait.length);
const pic=t=>t.im?`<div class="pic ${t.cut?"cut":""}"><img src="${src(t.im)}" alt=""></div>`:"";
const ask=(t,max)=>t.wait.length?`<div class="q">${t.wait.slice(0,max).map(p=>`<a ${ln(p)} title="${e(p.t)}">${e(label(p))}</a>`).join("")}${t.wait.length>max?`<a class="more" href="#${t.k}">${t.wait.length-max} more</a>`:""}</div>`:"";
const home=()=>`<div class="wrap g">${T.map((t,i)=>{const w=SPAN[i],im=t.im&&!(w==2&&t.wait.length);return`<section class="c w${w} ${im?"has":""} ${t.wait.length?"ask":""} ${dk(t)}" style="--b:${t.bg};--f:${t.fg};grid-column:span ${w}"><h2><a href="#${t.k}">${e(t.n)}</a></h2>${t.line?`<p dir="auto">${e(t.line)}</p>`:""}${ask(t,w==2?3:4)}${im?pic(t):""}</section>`}).join("")}</div>`;
const cards=(x,im)=>x.length?`<div class="now" style="--n:${x.length}">${x.map(p=>`<a ${ln(p)}>${im?`<i><img src="${src(p.c)}" alt="" onload="this.className=naturalHeight>naturalWidth*.9?'tall':''"></i>`:""}<span>${e(p.now||p.t)}<small dir="ltr">${[p.s,day(p.d)].filter(Boolean).join(" · ")}</small></span></a>`).join("")}</div>`:"";
const theme=t=>{let im=t.now.filter(p=>p.c).slice(0,3);if(im.length<2)im=[];return`<section class="hero ${dk(t)}" ${V(t)}><div class="wrap"><div class="tx"><a class="back" href="#">All themes</a><h2>${e(t.n)}</h2>${t.line?`<p dir="auto">${e(t.line)}</p>`:""}${ask(t,99)}</div>${pic(t)}</div></section><div class="wrap" ${V(t)}>${cards(im,1)}${cards(t.now.filter(p=>!im.includes(p)).slice(0,3))}${t.old.length?`<details><summary>Old questions, maybe answered</summary><ul class="old">${t.old.map(p=>`<li><a ${ln(p)}>${e(p.t)}</a><small>${day(p.d)}</small></li>`).join("")}</ul></details>`:""}</div>`};
// the table: P = every page; COL = what each column sorts by; NAME = the group a page falls in; ORD = the order of the groups
const same={},P=T.flatMap(t=>t.p.map(p=>({...p,th:t,topic:same[p.topic.toLowerCase()]??=p.topic}))),ST=["Open","Answered","Decided","Built","Live",""],shut=new Set,full=new Set,slim=matchMedia("(max-width:1000px)");let sort="d",dir=-1,cols=6;
const COL={t:p=>p.t.toLowerCase(),n:p=>p.th.n,k:p=>p.topic.toLowerCase(),s:p=>ST.indexOf(p.s),d:p=>p.d},HEAD={t:"Page",n:"Theme",r:"Rounds",k:"Topic",s:"State",d:"Date"};
const month=d=>{const x=new Date(d.slice(0,7)+"-01T00:00");return isNaN(x)?"No date":x.toLocaleDateString("en-GB",{month:"long",year:"numeric"})};
const NAME={n:p=>p.th.n,k:p=>p.topic=="Unsorted"?"No topic":p.topic,s:p=>p.s||"No state",d:p=>month(p.d),"":()=>""},ORD={n:p=>T.indexOf(p.th),k:p=>p.topic=="Unsorted"?"\uffff":COL.k(p),s:COL.s,d:p=>-p.d.slice(0,7).replace("-",""),"":()=>0};
const cmp=(f,m=1)=>(a,b)=>{const x=f(a),y=f(b);return((x>y)-(x<y))*m};
const rounds=p=>p.tabs.map(([a,x])=>`<a href="${src(p.u)+e(a)}" target="_blank" rel="noopener" title="${e(x)}" aria-label="${e(x)}">${/^#round-\d+$/.test(a)?a.slice(7):"All"}</a>`).join("");
const row=p=>`<tr class="p"><td class="t"><a ${ln(p)} title="${e(p.t)}">${e(p.t)}</a></td><td class="n m"><span class="dot" ${V(p.th)}></span>${e(p.th.n)}</td><td class="r">${p.tabs.length?`<span class="tabs">${rounds(p)}</span>`:""}</td><td class="k m">${p.topic=="Unsorted"||p.topic.toLowerCase()==p.th.n.toLowerCase()?"":e(p.topic)}</td><td class="s">${p.s?`<span class="st ${p.s}">${p.s}</span>`:""}</td><td class="d m">${day(p.d)}</td></tr>`;
const body=(g,k,x,all)=>{const cut=!all&&g&&!full.has(k)&&x.length>6?5:x.length;return`<tbody ${g=="n"?V(x[0].th):""}>${g?`<tr class="gr"><th colspan="${cols}" scope="rowgroup"><button data-g="${e(k)}" aria-expanded="${!shut.has(k)}">${g=="n"?'<span class="dot"></span>':""}<span>${e(k)}</span><i>${x.length}</i></button></th></tr>`:""}${g&&shut.has(k)?"":x.slice(0,cut).map(row).join("")+(cut<x.length?`<tr class="mr"><td colspan="${cols}"><button data-m="${e(k)}">Show ${x.length-cut} more</button></td></tr>`:"")}</tbody>`};
function table(){const s=q2.value.trim().toLowerCase(),g=by.value,G=new Map,own=v.hidden||!location.hash.slice(1)?"":ft.dataset.own||"";
const R=P.filter(p=>(!ft.value||p.th.k==ft.value)&&(!fs.value||(p.s||"-")==fs.value)&&(!s||[p.t,p.a,p.now,p.topic,p.th.n,...p.q].join(" ").toLowerCase().includes(s))).sort(cmp(COL[sort],dir));
for(const p of [...R].sort(cmp(ORD[g]))){const k=NAME[g](p);G.has(k)||G.set(k,[]);G.get(k).push(p)}
const some=R.length<P.length;n.textContent=some?`${R.length} of ${P.length}`:"";h.textContent=v.hidden?"Results":"All pages";q2.hidden=v.hidden;x.hidden=!(s||fs.value||ft.value!=own);for(const f of [ft,fs])f.classList.toggle("on",!!f.value);
const off=Object.entries({n:g=="n"||ft.value,k:g=="k"||slim.matches,s:g=="s"||fs.value,r:slim.matches||!R.some(p=>p.tabs.length)}).filter(c=>c[1]).map(c=>"no-"+c[0]);cols=6-off.length;tb.className=off.join(" ");
tb.innerHTML=`<thead><tr class="hd">${Object.keys(HEAD).map(c=>`<th class="${c}" ${c==sort?`aria-sort="${dir>0?"ascending":"descending"}"`:""}>${COL[c]?`<button data-c="${c}">${HEAD[c]}</button>`:HEAD[c]}</th>`).join("")}</tr></thead>`+([...G].map(([k,x])=>body(g,k,x,s||some)).join("")||`<tbody><tr class="none"><td colspan="${cols}">Nothing found</td></tr></tbody>`)}
tb.onclick=x=>{const b=x.target.closest("button");if(!b){if(!x.target.closest("a")&&!getSelection().toString())x.target.closest("tr.p")?.querySelector("a").click();return}const {c,g,m}=b.dataset;if(c){dir=c==sort?-dir:c=="d"?-1:1;sort=c}else if(m){full.add(m)}else shut.has(g)?shut.delete(g):shut.add(g);table();[...tb.querySelectorAll("button")].find(y=>c?y.dataset.c==c:y.dataset.g==(g||m))?.focus({preventScroll:true})};
ft.innerHTML+=T.map(t=>`<option value="${t.k}">${e(t.n)}</option>`).join("");fs.innerHTML+=ST.filter(x=>P.some(p=>p.s==x)).map(x=>`<option value="${x||"-"}">${x||"No state"}</option>`).join("");
// the search on top looks everywhere and takes the covers away; the one on the table narrows what the table shows
function go(){const t=T.find(x=>"#"+x.k==decodeURIComponent(location.hash));v.hidden=false;v.innerHTML=t?theme(t):home();ft.value=ft.dataset.own=t?t.k:"";by.value=t?"":"n";table()}
q.oninput=()=>{q2.value=q.value;if(!q.value.trim())return go();v.hidden=true;ft.value=fs.value="";by.value="n";table()};
q2.oninput=table;by.onchange=ft.onchange=fs.onchange=slim.onchange=table;x.onclick=()=>{q.value=q2.value=fs.value="";const top=v.hidden;go();(top?q:q2).focus({preventScroll:true})};
addEventListener("hashchange",()=>{q.value=q2.value=fs.value="";go();scrollTo(0,0)});go();
</script></body></html>"""


def newest_round(src: str) -> tuple[str, str]:
    """(round id, its HTML): the first div.round, or ("page", everything) on a page without rounds. No scripts or styles."""
    body = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", "", src, flags=re.S | re.I)
    at = [(m.start(), m.group(1)) for m in re.finditer(r'<div class="round" id="([^"]+)"', body)]
    return (at[0][1], body[at[0][0] : at[1][0] if len(at) > 1 else None]) if at else ("page", body)


def page_data(src: str) -> dict:
    """The data block of a decision page made with 0.4 (script#page), {} on any other page."""
    m = re.search(r'<script type="application/json" id="page">(.*?)</script>', src, re.S)
    try:
        return json.loads(m.group(1)) if m else {}
    except ValueError:
        return {}


def git(root: Path, *a: str) -> str | None:
    r = subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def commit_state(root: Path, sha: str) -> str:
    # ponytail: a squash or rebase drops the named commit, so the page falls back to Decided until it names the new one
    if not re.fullmatch(r"[0-9a-f]{7,40}", sha) or git(root, "cat-file", "-e", f"{sha}^{{commit}}") is None:
        return ""
    main = git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD") or next((b for b in ("origin/main", "origin/master", "main", "master") if git(root, "rev-parse", "-q", "--verify", b)), "HEAD")
    return "Live" if git(root, "merge-base", "--is-ancestor", sha, main) is not None else "Built"


def cover_of(src: str, html_: str, f: Path) -> tuple[str, bool]:
    """(picture path relative to the page, has no background)."""
    m = re.search(r'<meta\s+name="report-cover"\s+content="([^"]+)"([^>]*)>', src, re.I)
    if m and (f.parent / html.unescape(m.group(1))).is_file():
        return html.unescape(m.group(1)), "data-cutout" in m.group(2)
    for i in re.findall(r'<img\b[^>]*?\ssrc="([^":?#]+\.(?:jpe?g|png|webp))"', html_, re.I):
        p = f.parent / html.unescape(i)
        if p.is_file() and p.stat().st_size > 8000:  # smaller ones are icons and avatars
            return html.unescape(i), False
    return "", False


def said(src: str, name: str) -> str:
    """A meta's value, "" while it still holds the template's placeholder."""
    v = meta(src, name) or ""
    return "" if v in ("Topic", "Theme", "What is true now") else v


def scan(root: Path) -> list[dict]:
    """Every report in a folder, read only."""
    rows = []
    for f in sorted(p for p in root.glob("*.html") if p.name != "index.html") + sorted(root.glob("*/index.html")):
        src = f.read_text(errors="ignore")
        if meta(src, "report-index") == "skip" or MARK in src:
            continue
        rel = f.relative_to(root).as_posix()
        text = lambda x: html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip()
        t = re.search(r"<title>(.*?)</title>", src, re.S | re.I) or re.search(r"<h1[^>]*>(.*?)</h1>", src, re.S | re.I)
        nav = re.search(r'<nav class="rounds"[^>]*>(.*?)</nav>', src, re.S)  # rounds as tabs: link each (page.html#round-2)
        rid, body = newest_round(src)
        data = page_data(src)  # made with 0.4: its questions and pictures are in one data block
        if data:
            rid, qs = data.get("round") or "page", data.get("questions") or []
            pics = [i for x in qs for o in x.get("opts") or [] for i in [o.get("img") or []]] + [[i[0] for i in r.get("img") or []] for g in data.get("decided") or [] for r in g["rounds"]]
            flat = [x for i in pics for x in ([i] if isinstance(i, str) else i)]
            body = "".join(f'<img src="{html.escape(x)}">' for x in flat) + "".join(f'<i data-q="{html.escape(x["q"])}"></i>' for x in qs)
        lede, one = (re.search(rf'<p class="{c}"[^>]*>(.*?)</p>', body, re.S) for c in ("lede", "one"))
        picks = re.search(r'<script type="application/json" id="prism-picks">(.*?)</script>', src, re.S)
        try:
            sent = {a["q"]: a.get("a") for a in json.loads(picks.group(1)).get(rid, {}).get("answers", [])} if picks else {}
        except (ValueError, KeyError, TypeError, AttributeError):
            sent = {}
        decided = bool(one and re.match(r"(decided|approved)\b", text(one.group(1)), re.I))
        asked = [html.unescape(q) for q in re.findall(r'<\w+\b[^>]*?\sdata-q="([^"]+)"', body)]
        built = commit_state(root, meta(src, "report-commit") or "")  # its work is in git, so nothing waits for an answer
        ask = [] if decided or built else [q for q in asked if q not in sent]
        img, cut = cover_of(src, body, f)
        here = Path(rel).parent
        rows.append({
            "u": rel, "t": text(t.group(1)) if t else f.stem, "d": meta(src, "report-date") or "", "a": text(lede.group(1)) if lede else said(src, "report-now") if data else "",
            "topic": said(src, "report-topic") or "Unsorted", "theme": said(src, "report-theme"), "now": said(src, "report-now"),
            "c": (here / img).as_posix() if img else "", "cut": cut, "q": ask,
            "s": "Open" if ask else built or ("Decided" if decided or any(sent.values()) or (not asked and (data or 'class="opt on' in src)) else "Answered" if sent else ""),
            "tabs": [[h, text(x)] for h, x in re.findall(r'<a[^>]*href="(#[^"]+)"[^>]*>(.*?)</a>', nav.group(1), re.S)][:6] if nav else [],  # the newest ones; the page lists the rest
        })
    return rows


def spans(n: int) -> list[int]:
    """Column spans (of 6) for n covers: rows of 2, 3, 2, 3... and never one alone."""
    out, want = [], 2
    while n:
        k = min(want, n)
        if n - k == 1:
            k = 3 if n == 3 else 2
        out += [6 // k] * k
        n, want = n - k, 5 - want
    return out


def looks(root: Path) -> tuple[Path, dict[str, dict]]:
    """(folder, covers.json): {"Theme": {"line": "...", "cover": "covers/x.webp", "cutout": true}} beside the hub, or beside a lone index."""
    d = root if (root / "covers.json").is_file() else find_hub(root) or root
    f = d / "covers.json"
    return d, json.loads(f.read_text()) if f.is_file() else {}


def by_theme(rows: list[dict]) -> dict[str, list[dict]]:
    """Theme -> its pages, oldest first; themes in order of their first page."""
    few = not any(r["theme"] for r in rows) and len({r["topic"] for r in rows}) <= len(COLORS)
    themes: dict[str, list[dict]] = {}
    for r in sorted(rows, key=lambda r: (r["d"], r["t"])):
        themes.setdefault(r["theme"] or (r["topic"] if few else REST), []).append(r)
    return themes


def render(root: Path, rows: list[dict], title: str, up: str = "", hub: bool = False, foot: str = "", every: list[dict] | None = None) -> None:
    """<root>/index.html: one cover per theme. every: the hub's pages, so a theme has one colour in all its indexes."""
    themes, (base, look) = by_theme(rows), looks(root)
    order = [*look, *(n for n in by_theme(every or rows) if n not in look)]  # covers.json decides order and colours, then the first page of each theme
    color = lambda n: COLORS[(order.index(n) if n in order else 0) % len(COLORS)]
    data = [{"n": n, "k": re.sub(r"\W+", "-", n.lower()).strip("-") or "theme", "bg": color(n)[0], "fg": color(n)[1], "p": p[::-1]} for n, p in themes.items()]
    data.sort(key=lambda t: t["p"][0]["d"], reverse=True)  # newest first; the page itself lifts the themes that wait for an answer
    data.sort(key=lambda t: (t["n"] == REST, order.index(t["n"]) if t["n"] in look else len(look)))
    for t in data:
        own = look.get(t["n"], {})
        t["line"] = own.get("line", "")
        if own.get("cover"):
            if (base / own["cover"]).is_file():
                t["im"], t["cut"] = Path(os.path.relpath(base / own["cover"], root)).as_posix(), bool(own.get("cutout"))
            else:
                print(f'covers.json: no picture at {base / own["cover"]}')
    E = html.escape
    page = PAGE.replace("{{HUB}}", f'<meta name="{HUB}" content="1">' if hub else "").replace("{{TITLE}}", E(title)).replace("{{UP}}", up).replace("{{FOOT}}", foot)
    page = page.replace("{{SPANS}}", json.dumps(spans(len(data)))).replace("{{DATA}}", json.dumps(data, ensure_ascii=False).replace("<", "\\u003c"))
    (root / "index.html").write_text(page)


def hub_rows(hub: Path) -> tuple[list[dict], list[str]]:
    """(every page, every folder) of the indexes this script built below hub, up to 3 levels down."""
    rows, folders = [], []
    for f in sorted(p for pat in ("*/index.html", "*/*/index.html", "*/*/*/index.html") for p in hub.glob(pat)):
        if MARK in f.read_text(errors="ignore"):
            rel = f.parent.relative_to(hub).as_posix()
            folders.append(rel)
            rows += [{**r, "u": f"{rel}/{r['u']}", "c": f"{rel}/{r['c']}" if r["c"] else ""} for r in scan(f.parent)]
    return rows, folders


def build_hub(hub: Path, title: str | None = None) -> None:
    """<hub>/index.html: the covers of every index below hub, all together."""
    old = hub / "index.html"
    if not title and old.is_file():  # a named hub keeps its name
        m = re.search(r"<h1><a[^>]*>(.*?)</a></h1>", old.read_text(errors="ignore"))
        title = html.unescape(m.group(1)) if m else None
    rows, folders = hub_rows(hub)
    E = html.escape
    foot = '<p class="wrap foot">By folder: ' + ", ".join(f'<a href="{E(d)}/index.html">{E(d.replace("/", " / "))}</a>' for d in folders) + "</p>"
    render(hub, rows, title or hub.name.capitalize(), hub=True, foot=foot)
    print(f"{hub / 'index.html'}: hub of {len(folders)} indexes")


def main() -> None:
    root = Path(sys.argv[1]).resolve()
    if "--hub" in sys.argv:
        build_hub(root, sys.argv[sys.argv.index("--title") + 1] if "--title" in sys.argv else None)
        return
    if (root / "index.html").is_file() and meta((root / "index.html").read_text(errors="ignore"), HUB):
        sys.exit(f"{root / 'index.html'} is a hub: rebuild it with --hub")
    index_title = sys.argv[sys.argv.index("--title") + 1] if "--title" in sys.argv else "Reports"
    place = FIXED if "--fixed" in sys.argv else FLOW
    given = {}  # meta name -> {file: value}
    for flag, name in (("--topics", "report-topic"), ("--themes", "report-theme")):
        if flag in sys.argv:
            given[name] = json.loads(Path(sys.argv[sys.argv.index(flag) + 1]).read_text())
    files = sorted(p for p in root.glob("*.html") if p.name != "index.html") + sorted(root.glob("*/index.html"))
    for f in files:
        rel = f.relative_to(root).as_posix()
        src = f.read_text(errors="ignore")
        if meta(src, "report-index") == "skip":
            continue
        changed = False
        for name, values in given.items():
            if rel in values and not meta(src, name):
                src = add_head_meta(src, name, values[rel])
                changed = True
        href = "../index.html" if "/" in rel else "index.html"
        link = BACK.format(href=href, place=place, label=html.escape(index_title.lower()))
        old = re.search(r'<a\s[^>]*class="report-back"[^>]*>.*?</a>', src, re.S)
        wrap = re.search(r'<div\s+class="wrap"[^>]*>', src) if ('class="cta"' in src or "--accent-tint" in src) and 'class="poster"' not in src else None
        if wrap:
            # A prism page: the link sits first in the content column, so it lines up with the page like the index's own link.
            # An existing link keeps its look (Midnight's is white) and only moves.
            link = (old.group(0) if old and f'href="{href}"' in old.group(0) else BACK.format(href=href, place=COLUMN, label=html.escape(index_title.lower())))
            link = re.sub(r"All [^<>]*</a>$", lambda _: f"All {html.escape(index_title.lower())}</a>", link.replace(FLOW, COLUMN).replace(FIXED, COLUMN))
            if not re.search(r'<div\s+class="wrap"[^>]*>\s*' + re.escape(link), src):
                if old:
                    src = src[: old.start()] + src[old.end() :].removeprefix("\n")
                wrap = re.search(r'<div\s+class="wrap"[^>]*>', src)
                src = src[: wrap.end()] + "\n  " + link + src[wrap.end() :]
                changed = True
        elif old and ('class="poster"' in src or page_data(src)):  # made with 0.4, it draws its own back arrow: only the target and the name change
            mine = f'<a class="report-back" href="{href}">All {html.escape(index_title.lower())}</a>'
            if old.group(0) != mine:
                src = src[: old.start()] + mine + src[old.end() :]
                changed = True
        elif old and f'href="{href}"' not in old.group(0):
            src = src[: old.start()] + link + src[old.end() :]
            changed = True
        elif not old:
            body = re.search(r"<body[^>]*>", src, re.I)
            if body:
                src = src[: body.end()] + link + src[body.end() :]
                changed = True
        d = report_date(src, rel, f, root)
        if meta(src, "report-date") != d:
            src = set_head_meta(src, "report-date", d)
            changed = True
        if changed:
            f.write_text(src)
    rows = scan(root)
    hub = find_hub(root)
    up = f'<a class="up" href="{html.escape(os.path.relpath(hub / "index.html", root))}" target="_blank" rel="noopener">All {html.escape(hub.name.lower())}</a>' if hub else ""
    render(root, rows, index_title, up=up, every=hub_rows(hub)[0] if hub else None)
    print(f"{root / 'index.html'}: {len(rows)} reports, {len({r['theme'] or r['topic'] for r in rows})} themes")
    bare = [r["u"] for r in rows if not r["theme"]]
    if bare:
        used = sorted({r["theme"] for r in rows if r["theme"]})
        print(f'{len(bare)} without report-theme ({", ".join(bare[:3])}{"..." if len(bare) > 3 else ""}). Themes in use: {", ".join(used) or "none yet, pick 4 to 8 for the project"}')
    old = [f.name for f in files if old_format(f.read_text(errors="ignore"))]
    if old and not (root / ".prism-keep-old").exists() and not (hub and (hub / ".prism-keep-old").exists()):
        print(f"{len(old)} of {len(files)} pages are in an older prism format ({', '.join(old[-3:])}{'...' if len(old) > 3 else ''}). Offer the user, once per session: rewrite them with /prism-reports:fix-report")
    if hub:
        build_hub(hub)


if __name__ == "__main__":
    main()
