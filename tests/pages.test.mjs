// Uses the pages like a reader, in a real browser: picks, next question, a pasted picture, Send, reopen, folds, sorting, hover help.
// Run from a folder where @playwright/test resolves: node <repo>/tests/pages.test.mjs
import { createRequire } from "node:module";
import { spawn, spawnSync } from "node:child_process";
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const { chromium } = createRequire(resolve(process.cwd(), "noop.js"))("@playwright/test");
const root = resolve(dirname(fileURLToPath(import.meta.url)), ".."), dir = mkdtempSync(join(tmpdir(), "prism-"));
const b = await chromium.launch({ args: ["--use-mock-keychain"] });
for (const [w, h] of [[1440, 900], [390, 844]]) {
  const file = join(dir, `d${w}.html`); copyFileSync(join(root, "templates/decision-page.html"), file);
  const srv = spawn("python3", [join(root, "scripts/collect-answers.py"), file, "--no-open", "--timeout", "60"]);
  let out = ""; srv.stdout.on("data", (d) => (out += d));
  const url = await new Promise((ok) => srv.stderr.on("data", (d) => { const m = String(d).match(/http:\S+/); if (m) ok(m[0].replace(/\/\/[^:/]+:/, "//127.0.0.1:")); }));
  const p = await b.newPage({ viewport: { width: w, height: h } }), errors = [];
  p.setDefaultTimeout(5000); p.on("pageerror", (e) => errors.push(e.message));
  await p.goto(url); await p.waitForFunction(() => document.querySelector(".cd") && /^Skip/.test(document.querySelector(".go").textContent));
  for (let k = 0; k < 3; k++) { await p.click(".go"); await p.waitForTimeout(150); } assert.match(await p.textContent(".go"), /^Back to the questions/); await p.click(".go"); await p.waitForTimeout(900); // skipping everything ends, it does not go in circles
  const tops = await p.locator('.q[data-n="0"] .ims').evaluateAll((x) => x.map((e) => e.getBoundingClientRect().top)); if (w > 1000) assert.equal(tops[0], tops[1]); // pictures line up
  await p.click('[data-c="0,1"]'); assert.match(await p.textContent(".go"), /^Next question/); assert.equal(await p.locator(".cd.on").count(), 1); // a pick never sends
  await p.evaluate(async () => { // a picture from the clipboard lands on the open question's note
    const c = document.createElement("canvas"); c.width = c.height = 40; const f = new DataTransfer();
    f.items.add(new File([await new Promise((r) => c.toBlob(r))], "x.png", { type: "image/png" }));
    dispatchEvent(new ClipboardEvent("paste", { clipboardData: f }));
  });
  await p.waitForSelector('.box[data-b="0"] .th img'); await p.fill('.box[data-b="0"] textarea', "closer to this");
  await p.click(".go"); await p.waitForTimeout(900); assert(await p.locator('.q[data-n="1"] h2').evaluate((e) => e.getBoundingClientRect().top < innerHeight / 2 && e.getBoundingClientRect().top > 0));
  await p.keyboard.press("a"); await p.focus('[data-c="1,1"] .nm'); await p.keyboard.press("Enter"); await p.keyboard.press("Enter"); assert.equal(await p.locator(".cd.on").count(), 3); await p.waitForTimeout(900); // Enter picks, Enter again goes on
  if (w > 1000) await p.keyboard.type("Go now"); else await p.fill(".fld", "Go now");
  assert.match(await p.textContent(".end .go"), /^Send/);
  assert.equal(await p.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);
  await p.click(".end .go"); await p.waitForFunction(() => /Sent\. Close tab/.test(document.querySelector(".end .go").textContent)); assert.equal(await p.locator(".box textarea:not([readonly])").count(), 0);
  await new Promise((ok) => (srv.exitCode === null ? srv.on("close", ok) : ok()));
  assert.match(out, /1\. .*: B\. Everything at once\. Note: closer to this \[image: (.+?)\]/); assert(existsSync(out.match(/\[image: (.+?)\]/)[1]));
  assert.match(out, /2\. .*: A\. Welcome, B\. First result/); assert.match(out, /3\. .*: Go now/);
  assert.match(readFileSync(file, "utf8"), /id="prism-picks">\{"round-2"/);
  await p.goto(`file://${file}`); assert.match(await p.textContent(".end .go"), /Sent\. Close tab/);
  assert.match(await p.textContent(".cd.on >> nth=0"), /Everything at once/); assert.equal(await p.locator(".cd.on").count(), 3);
  await p.click(".tl"); assert(await p.locator(".rs article").isVisible());

  await p.goto(`file://${join(root, "templates/daylight-report.html")}#earlier`); assert(await p.locator("#earlier").evaluate((d) => d.open));
  await p.click("summary >> nth=1"); await p.click("th:nth-child(3)"); await p.click("th:nth-child(3)");
  assert.match(await p.textContent("tbody tr"), /Cy Dalton/);
  await p.click("summary >> nth=0"); await p.waitForTimeout(600); await p.locator(".rb[data-tip]").scrollIntoViewIfNeeded(); await p.waitForTimeout(600);
  await p.locator(".rb[data-tip]").hover(); assert.match(await p.textContent(".tip:visible"), /What: /);
  assert.equal(await p.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0); assert.deepEqual(errors, []);
  await p.close();
}
await b.close();
// the checker: an old page may leave out model, effort and the time, a new one may not keep the placeholders
const old = join(dir, "old.html"), check = () => spawnSync("node", [join(root, "scripts/check-report.mjs"), old, dir], { encoding: "utf8" });
let src = readFileSync(join(root, "templates/daylight-report.html"), "utf8").replace("Report title", "Hosting").replace('"Theme"', '"Money"').replace('"Topic"', '"Hosting"').replace('"What is true now"', '"Two terms left"').replace("YYYY-MM-DD HH:MM", "2026-01-02");
writeFileSync(old, src); assert.match(check().stdout, /report-model[^]*report-effort/);
writeFileSync(old, src.replace(/<meta name="report-(model|effort)".*\n/g, "")); const r = check(); assert.equal(r.status, 0, r.stdout);
// a decided round: many pictures wrap and open full size, a table shows under them, Find reads tables, an old #round link opens its round, a dead one is reported
const docs = join(dir, "docs"); mkdirSync(docs); const long = join(docs, "long.html"), px = "data:image/svg+xml," + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="800" height="500"><rect width="800" height="500" fill="red"/></svg>');
const data = { round: "r", questions: [], decided: [{ n: "Army", now: "Five", rounds: [{ id: "round-3", q: "Which?", a: "Five of them", img: [[px, "x", "right top"], ...Array(4).fill([px, "x"]), ["clip.mp4", "x"]] }, { q: "Cost?", a: "Low", img: [[px, "y"]], html: "<table><tr><td>walrus</td></tr></table>" }, { q: "x", a: "y" }, { q: "z", a: "w" }] }, { n: "Name", now: "Other", rounds: [{ q: "n", a: "m" }] }] };
writeFileSync(long, readFileSync(join(root, "templates/decision-page.html"), "utf8").replace(/(id="page">)[^]*?(<\/script>)/, (_, a, z) => a + JSON.stringify(data).replaceAll("<", "\\u003c") + z));
writeFileSync(join(docs, "other.html"), '<a href="long.html#round-3">a</a><a href="long.html#round-9">b</a>');
const b2 = await chromium.launch({ args: ["--use-mock-keychain"] }), p2 = await b2.newPage({ viewport: { width: 1440, height: 900 } });
await p2.goto(`file://${long}#round-3`); await p2.waitForTimeout(700);
assert((await p2.locator("#round-3 .gal img").first().boundingBox()).width > 220);
await p2.locator("#round-3 .gal img").nth(4).click(); assert.equal(await p2.locator("dialog[open] img").count(), 1); await p2.keyboard.press("Escape");
assert.equal(await p2.locator(".tp img").first().evaluate((e) => getComputedStyle(e).objectPosition), "100% 0%"); // the tile keeps the part the page asks for
assert.equal(await p2.locator("#round-3 .gal video").count(), 1); assert.equal(await p2.locator(".end").count(), 0); // a clip plays; no question, no empty bar
await p2.fill(".find input", "walrus"); assert.equal(await p2.locator("article:visible").count(), 1); assert.match(await p2.locator("article:visible").textContent(), /Cost/); assert((await p2.locator("article:visible .gal img").boundingBox()).width > 700); // one picture is drawn large
 assert(await p2.locator("article:visible table").isVisible());
await p2.fill(".find input", "zebra"); assert(await p2.locator(".none").isVisible()); await b2.close();
const dead = spawnSync("node", [join(root, "scripts/check-report.mjs"), long, dir], { encoding: "utf8" }).stdout;
assert.match(dead, /#round-9 here/); assert.doesNotMatch(dead, /#round-3 here/);
console.log("ok");
