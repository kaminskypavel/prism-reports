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
          or its One thing starts with "Decided". <meta name="report-commit" content="sha"> moves it on: Built once git has
          the commit, Live once it is on the default branch.
A report with <meta name="report-index" content="skip"> is left out.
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
:root{--ink:#141414;--mute:#5c5c56;--line:#e2e2dc}*{box-sizing:border-box}
body{margin:0;background:#fff;color:var(--ink);font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
::selection{background:var(--ink);color:#fff}:focus-visible{outline:3px solid var(--ink);outline-offset:2px}a{color:inherit}h1,h2,p{margin:0}ul{list-style:none;margin:0;padding:0}
.wrap{max-width:1240px;margin:0 auto;padding-inline:24px}
header{display:flex;gap:20px;align-items:center;padding-block:18px}h1{font-size:26px;letter-spacing:-.025em;line-height:1.2}h1 a{text-decoration:none}
input{flex:1;max-width:460px;margin-left:auto;font:inherit;color:inherit;background:#fff;border:1.5px solid #85857f;border-radius:10px;padding:10px 14px}input::placeholder{color:var(--mute)}
h2{letter-spacing:-.022em;line-height:1.1;text-wrap:balance}
/* covers: colour names the theme, a white button waits for the reader */
.g{display:grid;grid-template-columns:repeat(6,1fr);gap:12px;padding-bottom:40px}
.c{position:relative;background:var(--b);color:var(--f);border-radius:16px;overflow:hidden;padding:22px 24px;min-height:190px}.c.has{min-height:262px}.c.w3.has{min-height:290px}
.c h2{font-size:27px;margin-bottom:4px}.c h2 a{text-decoration:none}.c h2 a::after{content:"";position:absolute;inset:0}
.c p{font-size:15.5px;line-height:1.4;max-width:30ch;margin-bottom:14px;text-wrap:pretty}
.ask{display:flex;flex-direction:column;align-items:flex-start;gap:6px;position:relative;z-index:1}
.ask a{background:#fff;color:var(--ink);text-decoration:none;font-weight:650;font-size:14.5px;line-height:1.25;border-radius:9px;padding:8px 12px}.ask span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.ask a:hover{background:var(--ink);color:#fff}.ask a.more{background:none;color:inherit;padding:2px 0;text-decoration:underline;text-underline-offset:3px}
.c .pic{position:absolute;left:24px;right:24px;bottom:-6px;height:138px;transition:transform .45s cubic-bezier(.16,1,.3,1)}.c:hover .pic{transform:translateY(-6px)}
.pic img{display:block;width:100%;height:100%;object-fit:cover;object-position:top;border-radius:10px 10px 0 0}.pic.cut img{object-fit:contain;object-position:bottom right;border-radius:0}
.w3.has>*:not(.pic),.w6.has>*:not(.pic){max-width:54%}.w3 .pic,.w6 .pic{left:auto;right:-30px;bottom:-8px;width:44%;height:210px}.w3 .pic.cut,.w6 .pic.cut{right:16px;bottom:0;height:236px;width:42%}.w3 h2,.w6 h2{max-width:none!important}
/* one theme */
.hero{background:var(--b);color:var(--f);overflow:hidden}.hero .wrap{display:grid;grid-template-columns:1fr 1fr;gap:32px;min-height:250px}.hero .tx{padding-block:26px 30px;align-self:center}
.hero h2{font-size:46px;margin:2px 0 6px}.hero p{font-size:18px;margin-bottom:18px;text-wrap:pretty}.back{font-size:15px;text-underline-offset:3px}.hero .pic{align-self:end;justify-self:end;width:min(460px,100%);height:226px}
.true{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:12px;margin-top:22px}
.true a{display:grid;grid-template-columns:104px 1fr;min-height:84px;align-items:center;gap:14px;text-decoration:none;font-weight:600;line-height:1.3;border-radius:12px;overflow:hidden;background:color-mix(in oklab,var(--b) 13%,#fff);padding-right:14px}
.true a:hover{background:color-mix(in oklab,var(--b) 26%,#fff)}.true a.no{grid-template-columns:1fr;padding-left:18px}.true img{width:104px;height:100%;min-height:84px;max-height:110px;object-fit:cover;object-position:top}
.true small{display:block;font-weight:500;font-size:13px;color:#4b4b47}
.pg li{border-top:1px solid var(--line);padding:9px 0}.pg li>a{display:flex;justify-content:space-between;gap:16px;text-decoration:none}.pg li>a:hover{text-decoration:underline;text-underline-offset:3px}.pg small{color:var(--mute);font-size:13px;white-space:nowrap}
.tabs{display:flex;flex-wrap:wrap;gap:2px 12px;font-size:13px;color:var(--mute)}.tabs a{text-decoration:none}.tabs a:hover{color:var(--ink);text-decoration:underline}
details{margin-top:18px}summary{cursor:pointer;color:#4b4b47;padding:8px 0}
/* every page: one table, grouped by theme until the reader picks another way */
.bar{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin:18px 0 8px}.bar h2{font-size:22px;margin-right:auto}.bar input{flex:0 1 240px;margin:0;padding:8px 12px}#n{color:var(--mute);font-size:14px}
select{font:inherit;font-size:15px;color:inherit;background:#fff;border:1.5px solid #85857f;border-radius:10px;padding:8px 10px;max-width:200px}
table{width:100%;border-collapse:collapse;font-size:15px}td,.hd th{text-align:left;padding:9px 14px 9px 0;border-top:1px solid var(--line);vertical-align:top}td:last-child,.hd th:last-child{padding-right:0;text-align:right;white-space:nowrap}
.hd th{border:0;padding-block:4px}th button{font:inherit;color:inherit;background:none;border:0;padding:4px 0;cursor:pointer}.hd button{font-size:13px;font-weight:600;color:var(--mute)}.hd button:hover,.hd [aria-sort] button{color:var(--ink)}
.hd [aria-sort] button::after{content:"";display:inline-block;width:6px;height:6px;margin:0 2px 2px 7px;border:solid;border-width:0 1.5px 1.5px 0;transform:rotate(45deg)}.hd [aria-sort=ascending] button::after{transform:rotate(225deg);margin-bottom:-1px}
.gr th{text-align:left;padding:20px 0 8px}.gr button{font-size:15px;font-weight:650}.gr b{display:inline-block;border-radius:7px;padding:5px 10px;background:var(--b,#ecece8);color:var(--f,var(--ink))}.gr i{font-style:normal;font-weight:500;color:var(--mute);margin-left:8px}
td a{text-decoration:none}td>a:first-child{font-weight:550}td a:hover{text-decoration:underline;text-underline-offset:3px}td.m{color:var(--mute);font-size:14px}td.open{color:var(--ink);font-weight:650}.no-n .n,.no-k .k,.no-s .s{display:none}
.foot{font-size:14px;color:var(--mute);padding-block:28px 40px}
@media(max-width:1000px){.g{grid-template-columns:1fr 1fr}.c{grid-column:auto!important}.w3.has>*:not(.pic),.w6.has>*:not(.pic){max-width:none}.c.has{padding-bottom:160px}.c .pic,.w3 .pic,.w6 .pic,.w3 .pic.cut,.w6 .pic.cut{left:24px;right:24px;bottom:-6px;width:auto;height:138px}}
@media(max-width:600px){.wrap{padding-inline:14px}header{padding-block:12px;gap:14px;flex-wrap:wrap}.g{grid-template-columns:minmax(0,1fr);gap:10px}.c,.c.has,.c.w3.has{min-height:0}.c{padding:18px}.hero .wrap{grid-template-columns:minmax(0,1fr);gap:0}.hero h2{font-size:34px}.hero .tx{padding-block:20px 16px}.hero .pic{height:160px;justify-self:center}.ask a{font-size:15px;padding:10px 13px}.bar h2,.bar input{flex:1 1 100%;max-width:none}select{flex:1 1 30%;min-width:0;font-size:16px}table .k,table .n{display:none}}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style></head><body>
<header class="wrap">{{UP}}<h1><a href="#">{{TITLE}}</a></h1><input id="q" type="search" aria-label="Search the pages" placeholder="Search"></header>
<main><div id="v"></div>
<section class="wrap" id="all"><div class="bar"><h2>All pages</h2><span id="n" role="status"></span><input id="q2" type="search" aria-label="Search this table" placeholder="Search this table">
<select id="by" aria-label="Group by"><option value="n">By theme</option><option value="k">By topic</option><option value="s">By state</option><option value="d">By month</option><option value="">No groups</option></select>
<select id="ft" aria-label="Filter by theme"><option value="">All themes</option></select><select id="fs" aria-label="Filter by state"><option value="">All states</option></select></div>
<table id="t"></table></section></main>{{FOOT}}
<script>
const T={{DATA}},SPAN={{SPANS}},[q,v,q2,by,ft,fs,tb,n]=["q","v","q2","by","ft","fs","t","n"].map(x=>document.getElementById(x));
const e=s=>s.replace(/[&<>"]/g,c=>"&#"+c.charCodeAt()+";"),V=t=>`style="--b:${t.bg};--f:${t.fg}"`;
const age=d=>(Date.now()-new Date(d.replace(" ","T")))/864e5,day=d=>{const x=new Date(d.replace(" ","T"));return isNaN(x)?"":x.toLocaleDateString("en-GB",{day:"numeric",month:"short"})};
const src=p=>e(p.split("/").map(encodeURIComponent).join("/")),ln=p=>`href="${src(p.u)}" target="_blank" rel="noopener" dir="auto"`;
const label=p=>p.q.length==1?p.q[0]:p.t; // a page with one question is that question
for(const t of T){
  t.wait=t.p.filter(p=>p.q.length&&!(age(p.d)>7));t.old=t.p.filter(p=>p.q.length&&age(p.d)>7);
  const seen=new Set;t.now=t.p.filter(p=>{const k=p.topic=="Unsorted"?p.u:p.topic;if(p.q.length||seen.has(k))return false;seen.add(k);return true}).slice(0,6); // the newest page of each topic speaks for it
  const c=t.p.find(p=>p.cut)||t.p.find(p=>p.c);t.im=c&&c.c;t.cut=c&&c.cut;const n=t.p.find(p=>p.now);t.line=n?n.now:""}
T.sort((a,b)=>!!b.wait.length-!!a.wait.length);
const pic=t=>t.im?`<div class="pic ${t.cut?"cut":""}"><img src="${src(t.im)}" alt="" loading="lazy"></div>`:"";
const ask=(t,max)=>t.wait.length?`<div class="ask">${t.wait.slice(0,max).map(p=>`<a ${ln(p)}><span>${e(label(p))}</span></a>`).join("")}${t.wait.length>max?`<a class="more" href="#${t.k}">${t.wait.length-max} more</a>`:""}</div>`:"";
const pages=x=>`<ul class="pg">${x.map(p=>`<li><a ${ln(p)}><span>${e(p.t)}</span><small>${[p.s,day(p.d)].filter(Boolean).join(" · ")}</small></a>${p.tabs.length?`<span class="tabs">${p.tabs.map(([h,x])=>`<a href="${src(p.u)+e(h)}" target="_blank" rel="noopener">${e(x)}</a>`).join("")}</span>`:""}</li>`).join("")}</ul>`;
const home=()=>`<div class="wrap g">${T.map((t,i)=>{const w=SPAN[i],im=t.im&&!(w==2&&t.wait.length);return`<section class="c w${w} ${im?"has":""}" style="--b:${t.bg};--f:${t.fg};grid-column:span ${w}"><h2><a href="#${t.k}">${e(t.n)}</a></h2>${t.line?`<p dir="auto">${e(t.line)}</p>`:""}${ask(t,w==2?3:4)}${im?pic(t):""}</section>`}).join("")}</div>`;
const theme=t=>`<div ${V(t)}><section class="hero"><div class="wrap"><div class="tx"><a class="back" href="#">All themes</a><h2>${e(t.n)}</h2>${t.line?`<p dir="auto">${e(t.line)}</p>`:""}${ask(t,99)}</div>${pic(t)}</div></section><div class="wrap">${t.now.length?`<div class="true">${t.now.map(p=>`<a class="${p.c?"":"no"}" ${ln(p)}>${p.c?`<img src="${src(p.c)}" alt="" loading="lazy">`:""}<span>${e(p.now||p.t)}${p.s?`<small>${p.s}</small>`:""}</span></a>`).join("")}</div>`:""}${t.old.length?`<details><summary>Old questions, maybe answered (${t.old.length})</summary>${pages(t.old)}</details>`:""}</div></div>`;
// the table: P = every page; COL = what each column sorts by; NAME = the group a page falls in; ORD = the order of the groups
const P=T.flatMap(t=>t.p.map(p=>({...p,th:t}))),ST=["Open","Answered","Decided","Built","Live",""],shut=new Set;let sort="d",dir=-1;
const COL={t:p=>p.t.toLowerCase(),n:p=>p.th.n,k:p=>p.topic.toLowerCase(),s:p=>ST.indexOf(p.s),d:p=>p.d},HEAD={t:"Page",n:"Theme",k:"Topic",s:"State",d:"Date"};
const month=d=>{const x=new Date(d.slice(0,7)+"-01T00:00");return isNaN(x)?"No date":x.toLocaleDateString("en-GB",{month:"long",year:"numeric"})};
const NAME={n:p=>p.th.n,k:p=>p.topic,s:p=>p.s||"No state",d:p=>month(p.d),"":()=>""},ORD={n:p=>T.indexOf(p.th),k:COL.k,s:COL.s,d:p=>-p.d.slice(0,7).replace("-",""),"":()=>0};
const cmp=(f,m=1)=>(a,b)=>{const x=f(a),y=f(b);return((x>y)-(x<y))*m};
const row=p=>`<tr><td><a ${ln(p)}>${e(p.t)}</a>${p.tabs.length?`<span class="tabs">${p.tabs.map(([h,x])=>`<a href="${src(p.u)+e(h)}" target="_blank" rel="noopener">${e(x)}</a>`).join("")}</span>`:""}</td><td class="n m">${e(p.th.n)}</td><td class="k m">${p.topic=="Unsorted"?"":e(p.topic)}</td><td class="s m ${p.s=="Open"?"open":""}">${p.s}</td><td class="m">${day(p.d)}</td></tr>`;
function table(){const s=q2.value.trim().toLowerCase(),g=by.value,G=new Map;
const R=P.filter(p=>(!ft.value||p.th.k==ft.value)&&(!fs.value||(p.s||"-")==fs.value)&&(!s||[p.t,p.a,p.now,p.topic,p.th.n,...p.q].join(" ").toLowerCase().includes(s))).sort(cmp(COL[sort],dir));
for(const p of [...R].sort(cmp(ORD[g]))){const k=NAME[g](p);G.has(k)||G.set(k,[]);G.get(k).push(p)}
n.textContent=R.length<P.length?`${R.length} of ${P.length}`:"";
tb.className=(g=="n"||ft.value?"no-n ":"")+(g=="k"?"no-k ":"")+(g=="s"||fs.value?"no-s":"");
tb.innerHTML=`<thead><tr class="hd">${Object.keys(HEAD).map(c=>`<th class="${c}" ${c==sort?`aria-sort="${dir>0?"ascending":"descending"}"`:""}><button data-c="${c}">${HEAD[c]}</button></th>`).join("")}</tr></thead>`+([...G].map(([k,x])=>`<tbody>${g?`<tr class="gr"><th colspan="5" scope="rowgroup"><button data-g="${e(k)}" aria-expanded="${!shut.has(k)}"><b ${g=="n"?V(x[0].th):""}>${e(k)}</b><i>${x.length}</i></button></th></tr>`:""}${g&&shut.has(k)?"":x.map(row).join("")}</tbody>`).join("")||`<tbody><tr><td colspan="5">Nothing found</td></tr></tbody>`)}
tb.onclick=x=>{const b=x.target.closest("button");if(!b)return;const {c,g}=b.dataset;if(c){dir=c==sort?-dir:c=="d"?-1:1;sort=c}else shut.has(g)?shut.delete(g):shut.add(g);table();[...tb.querySelectorAll("button")].find(y=>c?y.dataset.c==c:y.dataset.g==g)?.focus()};
ft.innerHTML+=T.map(t=>`<option value="${t.k}">${e(t.n)}</option>`).join("");fs.innerHTML+=ST.filter(x=>P.some(p=>p.s==x)).map(x=>`<option value="${x||"-"}">${x||"No state"}</option>`).join("");
// the search on top looks everywhere and takes the covers away; the one on the table narrows what the table shows
function go(){const t=T.find(x=>"#"+x.k==decodeURIComponent(location.hash));v.hidden=false;v.innerHTML=t?theme(t):home();ft.value=t?t.k:"";by.value=t?"":"n";table()}
q.oninput=()=>{q2.value=q.value;if(!q.value.trim())return go();v.hidden=true;ft.value=fs.value="";by.value="n";table()};
q2.oninput=()=>{if(v.hidden)q.value=q2.value;table()};by.onchange=ft.onchange=fs.onchange=table;
addEventListener("hashchange",()=>{q.value=q2.value=fs.value="";go();scrollTo(0,0)});go();
</script></body></html>"""


def newest_round(src: str) -> tuple[str, str]:
    """(round id, its HTML): the first div.round, or ("page", everything) on a page without rounds. No scripts or styles."""
    body = re.sub(r"<(script|style)\b.*?</\1>|<!--.*?-->", "", src, flags=re.S | re.I)
    at = [(m.start(), m.group(1)) for m in re.finditer(r'<div class="round" id="([^"]+)"', body)]
    return (at[0][1], body[at[0][0] : at[1][0] if len(at) > 1 else None]) if at else ("page", body)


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
        lede, one = (re.search(rf'<p class="{c}"[^>]*>(.*?)</p>', body, re.S) for c in ("lede", "one"))
        picks = re.search(r'<script type="application/json" id="prism-picks">(.*?)</script>', src, re.S)
        try:
            sent = {a["q"]: a.get("a") for a in json.loads(picks.group(1)).get(rid, {}).get("answers", [])} if picks else {}
        except (ValueError, KeyError, TypeError, AttributeError):
            sent = {}
        decided = bool(one and re.match(r"(decided|approved)\b", text(one.group(1)), re.I))
        asked = [html.unescape(q) for q in re.findall(r'<\w+\b[^>]*?\sdata-q="([^"]+)"', body)]
        ask = [] if decided else [q for q in asked if q not in sent]
        img, cut = cover_of(src, body, f)
        here = Path(rel).parent
        rows.append({
            "u": rel, "t": text(t.group(1)) if t else f.stem, "d": meta(src, "report-date") or "", "a": text(lede.group(1)) if lede else "",
            "topic": said(src, "report-topic") or "Unsorted", "theme": said(src, "report-theme"), "now": said(src, "report-now"),
            "c": (here / img).as_posix() if img else "", "cut": cut, "q": ask,
            "s": "Open" if ask else commit_state(root, meta(src, "report-commit") or "") or ("Decided" if decided or any(sent.values()) else "Answered" if sent else ""),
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


def by_theme(rows: list[dict]) -> dict[str, list[dict]]:
    """Theme -> its pages, oldest first; themes in order of their first page."""
    few = not any(r["theme"] for r in rows) and len({r["topic"] for r in rows}) <= len(COLORS)
    themes: dict[str, list[dict]] = {}
    for r in sorted(rows, key=lambda r: (r["d"], r["t"])):
        themes.setdefault(r["theme"] or (r["topic"] if few else REST), []).append(r)
    return themes


def render(root: Path, rows: list[dict], title: str, up: str = "", hub: bool = False, foot: str = "", every: list[dict] | None = None) -> None:
    """<root>/index.html: one cover per theme. every: the hub's pages, so a theme has one colour in all its indexes."""
    themes, order = by_theme(rows), list(by_theme(every or rows))
    color = lambda n: COLORS[(order.index(n) if n in order else 0) % len(COLORS)]
    data = [{"n": n, "k": re.sub(r"\W+", "-", n.lower()).strip("-") or "theme", "bg": color(n)[0], "fg": color(n)[1], "p": p[::-1]} for n, p in themes.items()]
    data.sort(key=lambda t: t["p"][0]["d"], reverse=True)  # newest first; the page itself lifts the themes that wait for an answer
    data.sort(key=lambda t: t["n"] == REST)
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
        wrap = re.search(r'<div\s+class="wrap"[^>]*>', src) if 'class="cta"' in src else None
        if wrap:
            # A prism page: the link sits first in the content column, so it lines up with the page like the index's own link.
            # An existing link keeps its look (Midnight's is white) and only moves.
            link = (old.group(0) if old and f'href="{href}"' in old.group(0) else BACK.format(href=href, place=COLUMN, label=html.escape(index_title.lower())))
            link = link.replace(FLOW, COLUMN).replace(FIXED, COLUMN)
            if not re.search(r'<div\s+class="wrap"[^>]*>\s*' + re.escape(link), src):
                if old:
                    src = src[: old.start()] + src[old.end() :].removeprefix("\n")
                wrap = re.search(r'<div\s+class="wrap"[^>]*>', src)
                src = src[: wrap.end()] + "\n  " + link + src[wrap.end() :]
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
    up = BACK.format(href=os.path.relpath(hub / "index.html", root), place="", label=html.escape(hub.name.lower())) if hub else ""
    render(root, rows, index_title, up=up, every=hub_rows(hub)[0] if hub else None)
    print(f"{root / 'index.html'}: {len(rows)} reports, {len({r['theme'] or r['topic'] for r in rows})} themes")
    bare = [r["u"] for r in rows if not r["theme"]]
    if bare:
        used = sorted({r["theme"] for r in rows if r["theme"]})
        print(f'{len(bare)} without report-theme ({", ".join(bare[:3])}{"..." if len(bare) > 3 else ""}). Themes in use: {", ".join(used) or "none yet, pick 4 to 8 for the project"}')
    if hub:
        build_hub(hub)


if __name__ == "__main__":
    main()
