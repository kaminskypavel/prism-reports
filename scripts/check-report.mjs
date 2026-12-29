#!/usr/bin/env node
// Render a report at 1440px and 390px: prints scrollWidth (must equal the viewport), page and console errors, word-budget misses,
// and writes full-page screenshots. Run from a folder where @playwright/test (or playwright) resolves.
// Usage: node check-report.mjs <page.html> [out-dir]
import { createRequire } from "node:module";
import { resolve, basename, dirname, join } from "node:path";
import { mkdirSync, readFileSync, readdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { fileURLToPath } from "node:url";

const [file, outArg] = process.argv.slice(2);
if (!file) { console.error("usage: node check-report.mjs <page.html> [out-dir]"); process.exit(2); }
const require = createRequire(resolve(process.cwd(), "noop.js"));
let chromium;
for (const mod of ["@playwright/test", "playwright"]) { try { ({ chromium } = require(mod)); break; } catch {} }
if (!chromium) { console.error("Playwright not found here. cd into a project that has @playwright/test, or npm i -g playwright."); process.exit(2); }

const out = outArg ? resolve(outArg) : resolve(tmpdir(), "daylight-check");
mkdirSync(out, { recursive: true });
const url = `file://${resolve(file)}`;
// --use-mock-keychain: Chrome for Testing otherwise asks for the macOS keychain on every launch.
const browser = await chromium.launch({ args: ["--use-mock-keychain"] });
let failed = false;
// Links from the other pages under docs/ into this one (page.html#round-3) must still land on something.
const lost = [], docs = resolve(file).match(/^.*?\/docs(?=\/)/)?.[0], html = readFileSync(file, "utf8");
if (docs) for (const f of readdirSync(docs, { recursive: true }).filter((f) => f.endsWith(".html") && !/(^|\/)(index\.html$|node_modules\/)/.test(f) && join(docs, f) !== resolve(file)))
  for (const [, to, id] of readFileSync(join(docs, f), "utf8").matchAll(/["']([^"'#\s]*\.html)#([\w-]+)["']/g))
    if (resolve(docs, dirname(f), to) === resolve(file) && !new RegExp(`\\bid"?\\s*[=:]\\s*"${id}"`).test(html)) lost.push(`links: ${f} links to #${id} here, which is gone; on a decision page give that round "id": "${id}"`);
// A page keeps the scripts it was started with, so a new round on an older page misses what the template learned since (the video player, say).
const plugin = dirname(dirname(fileURLToPath(import.meta.url))), format = (s) => s.match(/<meta name="report-prism" content="([^"]*)">/)?.[1];
const template = readFileSync(join(plugin, "templates", /class="opts?\b/.test(html) ? "decision-page.html" : "daylight-report.html"), "utf8");
if (format(html) === format(template) && !html.includes('id="page"')) {
  const old = [...template.matchAll(/^<script>\n\/\* ([^:.(]+).*?^<\/script>/gms)].filter(([block]) => !html.includes(block)).map(([, name]) => name.trim());
  if (old.length) lost.push(`old scripts: ${old.join(", ")}; run python3 ${join(plugin, "scripts/refresh-page.py")} ${resolve(file)} (your content stays)`);
}
for (const [w, h] of [[1440, 900], [390, 844]]) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, isMobile: w < 500, hasTouch: w < 500 });
  const errors = w > 500 ? [...lost] : [];
  page.on("pageerror", (e) => errors.push(String(e)));
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  await page.goto(url);
  await page.waitForTimeout(400);
  let sw = await page.evaluate(() => document.documentElement.scrollWidth);
  // Goldfish budget on prism pages (they have a .cta): exactly one One thing, and short lines above the fold.
  if (w > 500) errors.push(...await page.evaluate(() => {
    const D = document.getElementById("page") && JSON.parse(document.getElementById("page").textContent); // a decision page
    if (!D && !document.querySelector(".cta,.opts[data-q]")) return [];
    const bareText = (el) => { const c = el.cloneNode(true); for (const f of c.querySelectorAll(".from,.plyr")) f.remove(); return c.textContent; }; // without its source lines and a video's buttons
    const words = (el) => bareText(el).split(/\s+/).filter((x) => /[\p{L}\p{N}]/u.test(x)).length;
    const own = (sel, root = document) => [...root.querySelectorAll(sel)].filter((el) => !el.closest(".preview")); // previews show the product, not the page
    const out = [];
    const rounds = [...document.querySelectorAll(".round[id]")]; // rounds as tabs: one One thing per round
    const raw = (m) => document.querySelector(`meta[name="${m}"]`)?.content.trim();
    if (["Topic", ""].includes(raw("report-topic"))) out.push('meta: report-topic is still the template\'s "Topic"; reuse a topic of this folder, or name the thread');
    if (["Theme", ""].includes(raw("report-theme"))) out.push('meta: report-theme is still the template\'s "Theme"; reports-index.py prints the ones in use');
    if (["What is true now", ""].includes(raw("report-now"))) out.push("meta: report-now is still the template's; say what is true now, or drop the tag");
    if ((raw("report-now") || "").split(/\s+/).length > 9) out.push("meta: report-now is over 9 words");
    if (/^(report|decision) title$|\(title\)\s*$/i.test(document.title.trim())) out.push(`meta: the <title> "${document.title}" is the template's`);
    if (raw("report-prism")) {
      if (!/^\d{4}-\d\d-\d\d( \d\d:\d\d)?$/.test(raw("report-date") || "")) out.push("meta: report-date needs the real date and time, YYYY-MM-DD HH:MM");
      if (["Model name", ""].includes(raw("report-model"))) out.push("meta: report-model needs the model that wrote the page; drop the tag on an old page when nobody knows");
      if (["effort", ""].includes(raw("report-effort"))) out.push("meta: report-effort needs the effort level (echo $CLAUDE_EFFORT); drop the tag on an old page when nobody knows");
    }
    if (D) {
      const n = (t) => String(t ?? "").split(/\s+/).filter((x) => /[\p{L}\p{N}]/u.test(x)).length, over = (what, t, cap) => { if (n(t) > cap) out.push(`budget: ${what} has ${n(t)} words, cap ${cap}: "${String(t).slice(0, 70)}"`); };
      const names = new Set();
      if (!D.round) out.push('data: "round" is missing; sent answers are kept per round');
      for (const q of D.questions || []) {
        over("a question", q.q, 12); over("a why", q.why, 20);
        if (names.has(q.q)) out.push(`data: two questions read "${q.q}"`); names.add(q.q);
        if (!q.opts && !q.input && !q.long) out.push(`data: "${q.q}" has no opts, input or long`);
        if (q.opts && [q.rec ?? []].flat().some((k) => !q.opts[k])) out.push(`data: "${q.q}" recommends an option that is not there`);
        for (const o of q.opts || []) { over("an option name", o.n, 5); over("an option line", o.l, 14); for (const x of [o.up ?? [], o.down ?? []].flat()) over("a pro or con", x, 8); }
      }
      for (const g of D.decided || []) { over("a decided answer", g.now, 9); for (const r of g.rounds || []) over("a round's answer", r.a, 20); if (!g.rounds?.length) out.push(`data: "${g.n}" has no rounds`); }
      for (const i of document.images) if (i.getAttribute("src") && i.complete && !i.naturalWidth) out.push(`picture missing: ${i.getAttribute("src")}`);
      return out;
    }
    for (const root of rounds.length ? rounds : [document]) {
      if (root.id === "decided") continue; // the wall: tiles only
      const newest = root === (rounds[0] || document); // older rounds are a record: the rules on form do not reach them
      if (newest && own(".stat", root).length > 2) out.push(`numbers: ${own(".stat", root).length} stat cards; keep a number only when it changes the move (2 at most)`);
      if (newest && !document.querySelector(".opts")) { // a report: what shows before anything is unfolded. Pictures, charts and tables do not count as words
        const w = document.createTreeWalker(root === document ? document.body : root, NodeFilter.SHOW_TEXT, (t) => (t.parentElement.closest("details:not([open])>:not(summary),nav,svg,table,.mx,.panel,.preview,.plyr,.tip,.from,.report-back,script,style") ? 2 : 1));
        let open = 0;
        while (w.nextNode()) open += w.currentNode.textContent.split(/\s+/).filter((x) => /[\p{L}\p{N}]/u.test(x)).length;
        if (open > 150) out.push(`budget: ${open} words show before anything is unfolded, cap 150; fold what the move does not need, or cut it`);
      }
      // extra facts are read at a glance: each fold is a tile with its answer, and only one plain fold (method, sources, notes) comes after them
      const bare = own("details", root).filter((d) => !d.parentElement.closest(".facts,.opt,details")), said = (el) => el.textContent.trim().replace(/\s+/g, " ");
      if (newest && bare.length > 1) out.push(`folds: ${bare.length} plain folds (${bare.slice(0, 3).map((d) => `"${said(d.querySelector("summary") || d).slice(0, 40)}"`).join(", ")}); make each fact a tile in .facts with its answer in bold, and keep one fold for method and sources`);
      for (const s of newest ? own(".facts>details>summary", root) : []) {
        const b = s.querySelector("b");
        if (!b || said(b).endsWith("?") || said(b) === said(s)) out.push(`tile: "${said(s).slice(0, 60)}" needs its answer in <b> and then the question`);
        else if (said(b).split(" ").length > 5) out.push(`tile: the answer "${said(b).slice(0, 60)}" is over 5 words`);
      }
      const n = own(".cta .one", root).length;
      const where = root === document ? "the page" : `round #${root.id}`, options = root.querySelector(".opts"), one = own(".cta .one", root)[0]?.textContent.trim() || "";
      if (options ? n > 1 : n !== 1) out.push(`budget: ${where} needs ${options ? "at most" : "exactly"} one .cta p.one (the One thing), found ${n}`);
      if (options && root.querySelector(".cta .verb")) out.push(`twice: ${where} has a box that says to answer and send; the questions and the Send button say it already`);
      if (/^(decided|approved)\b/i.test(one)) out.push(`twice: the One thing of ${where} repeats the decision; say the next move, or leave it out`);
    }
    // Every number in sight says where it came from (.from in it or right after it), and a guess the answer rests on is told at the top. Older rounds stay as they were.
    // ponytail: a pattern, not a reader: it sees money, percent, K/M/B and counts of 10 and up, and skips dates, versions and lengths of time
    const now = rounds[0] || document, sourced = (el) => el && (el.matches(".from") || el.querySelector(".from") || [...el.querySelectorAll("th")].some((h) => /source|comes? from|how sure/i.test(h.textContent)));
    const number = (t) => /[$₪€£]\s?\d|\d\s?%|\d\s?[KMB]\b|(?<![\p{L}\d.,-])(?:\d{2,}|\d{1,3}(?:,\d{3})+)\+?\s+(?!(?:sec|second|min|minute|hour|day|week|month|year|px|pixel|word)s?\b|(?:שניות|דקות|שעות|ימים|יום|שבועות|חודשים|שנים|שנה)(?!\p{L}))\p{L}{2,}/u
      .test(t.replace(/\d{4}-\d\d-\d\d|\d{1,2}:\d\d|\bv?\d+\.\d+\.\d+\b|#\d+|(?<![$₪€£\d.,])(?:19|20)\d\d(?![\d%,])|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2}\b|\b(?:page|round|step|line|version)\s+\d+/gi, " "));
    const seen = (sel) => own(sel, now).filter((el) => !el.closest("details:not([open])>:not(summary)") && !el.matches(".from"));
    const naked = [...seen(".lede,.list>li,.opt>p:not(.note),.facts>details>summary"), ...seen("table,.panel,figure").filter((el) => !el.parentElement.closest("table,.panel,figure"))]
      .filter((el) => number(bareText(el.matches("summary") ? el.querySelector("b") || el : el)) && !sourced(el) && !sourced(el.nextElementSibling?.matches(".from") ? el.nextElementSibling : null) && !(el.closest(".tscroll,.cols")?.nextElementSibling?.matches(".from")));
    for (const el of naked.slice(0, 6)) out.push(`source: "${bareText(el).trim().replace(/\s+/g, " ").slice(0, 60)}" has a number and no .from line; say where it came from, "Worked out" from what, or "Guess" and why`);
    if (naked.length > 6) out.push(`source: ${naked.length - 6} more numbers without a source`);
    if (seen(".list .guess,table .guess,.panel .guess").length && now.querySelector(".lede") && !now.querySelector(".lede+.from .guess")) out.push('source: the answer rests on a guess; say so right under it: <p class="from">... <b class="guess">One is a guess.</b></p>');
    for (const f of own(".from", now)) if (f.textContent.trim().split(/\s+/).length > 14) out.push(`budget: .from is over 14 words: "${f.textContent.trim().slice(0, 70)}"`);
    if (rounds.length && document.querySelectorAll("nav.rounds>a").length !== rounds.length) out.push("rounds: nav.rounds needs one link per div.round");
    if (rounds.length === 1) out.push("rounds: one round needs no list, drop nav.rounds and its div.round wrapper");
    for (const a of document.querySelectorAll("nav.rounds>a")) if (/^round \d+$/i.test(a.textContent.trim())) out.push(`rounds: "${a.textContent.trim()}" says nothing; name it by what the round is about, 2 to 4 words`);
    for (const g of document.querySelectorAll(".opts[data-q]")) { const h = g.closest("section")?.querySelector("h2")?.textContent.trim(); if (h && g.closest("section").querySelectorAll(".opts[data-q]").length === 1 && h !== g.dataset.q) out.push(`question: the heading "${h}" and data-q "${g.dataset.q}" differ; the answer comes back under data-q`); }
    for (const i of document.images) if (i.getAttribute("src") && i.complete && !i.naturalWidth) out.push(`picture missing: ${i.getAttribute("src")}`);
    for (const t of rounds.slice(1)) if (t.querySelector(".opts[data-q]")) out.push(`rounds: questions live on the first (newest) round only, found some in #${t.id}`);
    for (const [sel, cap] of [[".one", 15], [".lede", 15], [".next li", 14], [".thesis", 20], [".opt>p:not(.note)", 20], [".pc li", 10], ["nav.rounds>a", 5], [".opts[data-q] .opt-h b", 9], ["section:has(.opts[data-q]) h2", 12]])
      for (const el of own(sel, sel.startsWith("nav") ? document : document.querySelector(".round") || document)) if (!el.matches(".from") && words(el) > cap) // older rounds are a record, they stay as they were
        out.push(`budget: ${sel} has ${words(el)} words, cap ${cap}: "${el.textContent.trim().slice(0, 70)}"`);
    // An option's visual sits in its own card: a figure captioned with an option's name, outside the cards, splits the pick from what it picks.
    for (const g of document.querySelectorAll(".opts[data-q]")) {
      const names = new Set([...g.querySelectorAll(".opt")].flatMap((o) => [o.dataset.key, o.dataset.name, o.querySelector(".opt-h b")?.textContent]).filter(Boolean).map((t) => t.trim().toLowerCase()));
      for (const f of (g.closest("section") || document).querySelectorAll("figure")) {
        const c = f.querySelector("figcaption")?.textContent.trim();
        if (c && !f.closest(".opt") && names.has(c.toLowerCase())) out.push(`split: "${c}" is shown outside its option card in "${g.dataset.q}"; move it into that card's .preview`);
      }
    }
    return out;
  }));
  const name = basename(file, ".html") === "index" ? basename(dirname(resolve(file))) : basename(file, ".html"); // folder pages: name after the folder
  const shot = resolve(out, `${name}-${w}.png`);
  await page.screenshot({ path: shot, fullPage: true });
  if (await page.locator(".off").count()) { // one question per screen: print shows them all, so measure and shoot that too
    await page.emulateMedia({ media: "print" });
    sw = Math.max(sw, await page.evaluate(() => document.documentElement.scrollWidth));
    await page.screenshot({ path: resolve(out, `${name}-${w}-all.png`), fullPage: true });
  }
  const ok = sw <= w && errors.length === 0;
  failed ||= !ok;
  console.log(`${ok ? "ok  " : "FAIL"} ${w}px scrollWidth=${sw} errors=${errors.length} ${shot}`);
  for (const e of errors) console.log(`     ${e}`);
  await page.close();
}
await browser.close();
process.exit(failed ? 1 : 0);
