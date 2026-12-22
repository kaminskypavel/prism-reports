// Uses the pages like a reader, in a real browser: picks, side by side, a pasted picture, Send, reopen, folds, sorting, hover help.
// Run from a folder where @playwright/test resolves: node <repo>/tests/pages.test.mjs
import { createRequire } from "node:module";
import { spawn, spawnSync } from "node:child_process";
import { copyFileSync, mkdtempSync, readFileSync, writeFileSync, existsSync } from "node:fs";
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
  await p.goto(url); await p.waitForFunction(() => document.querySelector(".q.now"));
  await p.click(".top .side"); await p.click(".cd:nth-child(2)");
  assert.match(await p.textContent(".cmp .go"), /Choose B/);
  await p.keyboard.press("Escape"); assert.equal(await p.locator(".cmp").count(), 0);
  await p.evaluate(async () => { // a picture from the clipboard lands on the open question's note
    const c = document.createElement("canvas"); c.width = c.height = 40; const f = new DataTransfer();
    f.items.add(new File([await new Promise((r) => c.toBlob(r))], "x.png", { type: "image/png" }));
    dispatchEvent(new ClipboardEvent("paste", { clipboardData: f }));
  });
  await p.waitForSelector(".now .th img"); await p.fill(".now .box textarea", "closer to this");
  await p.click(".end .go"); await p.click(".end .go"); await p.fill(".now .fld", "Go now"); await p.click(".end .go");
  assert.match(await p.textContent(".end .go"), /^Send/);
  assert.equal(await p.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);
  await p.click(".end .go"); await p.waitForFunction(() => /Sent\. Close tab/.test(document.querySelector(".end .go").textContent));
  await new Promise((ok) => (srv.exitCode === null ? srv.on("close", ok) : ok()));
  assert.match(out, /1\. .*: B\. Everything at once\. Note: closer to this \[image: (.+?)\]/); assert(existsSync(out.match(/\[image: (.+?)\]/)[1]));
  assert.match(out, /2\. .*: A\. Welcome, B\. First result/); assert.match(out, /3\. .*: Go now/);
  assert.match(readFileSync(file, "utf8"), /id="prism-picks">\{"round-2"/);
  await p.goto(`file://${file}`); assert.match(await p.textContent(".end .go"), /Sent\. Close tab/);
  assert.match(await p.textContent(".q .hq small"), /B\. Everything at once/);
  await p.fill(".find input", "password"); await p.waitForTimeout(600); assert.equal(await p.locator(".rn:visible").count(), 1);
  await p.fill(".find input", "zebra"); assert(await p.locator(".none").isVisible());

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
console.log("ok");
