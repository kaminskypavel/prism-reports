// Uses the pages like a reader, in a real browser: picks, notes, a pasted picture, Cmd+Enter to Send, reopen, rounds, folds, sorting, hover help.
// Run from a folder where @playwright/test resolves: node <repo>/tests/pages.test.mjs
import { createRequire } from "node:module";
import { spawn, spawnSync } from "node:child_process";
import { copyFileSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import assert from "node:assert/strict";

const { chromium } = createRequire(resolve(process.cwd(), "noop.js"))("@playwright/test");
const root = resolve(dirname(fileURLToPath(import.meta.url)), ".."), dir = mkdtempSync(join(tmpdir(), "prism-"));
const b = await chromium.launch({ args: ["--use-mock-keychain"] }), template = (n) => readFileSync(join(root, `templates/${n}.html`), "utf8");
const open = async (url, w, h = 800) => {
  const p = await b.newPage({ viewport: { width: w, height: h } });
  p.errors = []; p.setDefaultTimeout(5000); p.on("pageerror", (e) => p.errors.push(e.message));
  await p.goto(url); return p;
};
const flat = async (p) => assert.equal(await p.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0, "scrolls sideways");
const serve = async (file) => {
  const srv = spawn("python3", [join(root, "scripts/collect-answers.py"), file, "--no-open", "--timeout", "50"]);
  let out = ""; srv.stdout.on("data", (d) => (out += d));
  const url = await new Promise((ok) => srv.stderr.on("data", (d) => { const m = String(d).match(/http:\S+/); if (m) ok(m[0].replace(/\/\/[^:/]+:/, "//127.0.0.1:")); }));
  return { url, kill: () => srv.kill(), end: async () => { await new Promise((ok) => (srv.exitCode === null ? srv.on("close", ok) : ok())); return out; } };
};
const enter = (p) => p.keyboard.press("Meta+Enter");

async function decide(w, h) {
  const file = join(dir, `d${w}.html`); copyFileSync(join(root, "templates/decision-page.html"), file);
  const { url, end } = await serve(file), host = await open("about:blank", w, h);
  const [p] = await Promise.all([host.waitForEvent("popup"), host.evaluate((u) => { window.open(u); }, url)]); // a fresh tab, as the server opens it: a page may close only such a tab
  p.errors = []; p.setDefaultTimeout(5000); p.on("pageerror", (e) => p.errors.push(e.message)); await p.waitForLoadState();
  const send = p.locator(".copy-all"), q = (n) => p.locator(".opts[data-q]").nth(n);
  await p.waitForFunction(() => /^Send results · 0\/3/.test(document.querySelector(".copy-all").textContent));
  assert.equal(await p.locator(".copy-all:visible").count(), 1); assert.equal(await p.locator(".next-q:visible").count(), 0); // one button until there is an answer
  const tops = await q(0).locator(".preview").evaluateAll((x) => x.map((e) => e.getBoundingClientRect().top)); if (w > 1000) assert.equal(tops[0], tops[1]); // pictures line up
  await q(0).locator(".opt p").nth(0).click(); await q(0).locator(".opt p").nth(0).click(); assert.equal(await p.locator(".opt.on:visible").count(), 0); // a second click clears
  await q(0).locator(".opt p").nth(1).click(); assert.match(await send.textContent(), /1\/3/); assert.match(await p.textContent(".next-q:visible"), /^Next question/);
  await p.locator(".qnote").nth(0).fill("closer to this");
  await p.locator(".qnote").nth(0).evaluate(async (t) => { // a picture from the clipboard lands on the note
    const c = document.createElement("canvas"); c.width = c.height = 40; const f = new DataTransfer();
    f.items.add(new File([await new Promise((r) => c.toBlob(r))], "x.png", { type: "image/png" }));
    t.dispatchEvent(new ClipboardEvent("paste", { clipboardData: f, bubbles: true }));
  });
  await p.waitForSelector(".pic img"); await enter(p); // on to the second question, its first card has the focus
  assert.equal(await p.evaluate(() => document.activeElement.closest(".opt")?.dataset.name), "Welcome");
  await p.keyboard.press("Space"); await q(1).locator(".opt").nth(1).locator("p").click(); assert.equal(await q(1).locator(".opt.on").count(), 2);
  const own = (n) => q(1).locator(".opt").nth(n).locator(".qnote"); assert.equal(await p.locator(".opt .qnote").count(), 3); // several picks: a note on every card, and writing it does not pick
  await own(0).click(); await own(0).fill("shorter text"); await own(2).fill("later"); assert.equal(await q(1).locator(".opt.on").count(), 2);
  await p.locator("#round-2-label .opts+.qnote").fill("Go now"); assert.equal((await send.textContent()).trim(), "Send results"); await flat(p); // words are an answer: nothing left to count
  if (w > 1000) assert.equal(await p.locator(".side .wiz li.done").count(), 3);
  await enter(p); await enter(p); // the general note, then Send, without a question in between
  await p.waitForFunction(() => /^Sent/.test(document.querySelector(".copy-all").textContent)); await p.locator(".close-tab").waitFor();
  await Promise.all([p.waitForEvent("close"), enter(p).catch(() => {})]); // sent: the next Cmd+Enter closes the tab
  const out = await end();
  assert.match(out, /1\. .*\n   ✅ B \(Everything at once\)\n   💬 closer to this \[image: (.+?)\]/); assert(existsSync(out.match(/\[image: (.+?)\]/)[1]));
  assert.match(out, /2\. .*\n   ✅ A \(Welcome\) \[note: shorter text\]\n   ✅ B \(First result\)\n   ⬜ C \(Tips\) \[not picked, note: later\]/); assert.match(out, /3\. .*\n   ✅ Go now$/m); assert.match(readFileSync(file, "utf8"), /id="prism-picks">\{"round-2"/);
  // reopened, the page shows what was decided: every option still there, the picked ones marked, nothing to press
  const r = await open(`file://${file}`, w, h);
  assert.deepEqual(await r.locator("#round-2 .dh .chip").allTextContents(), ["Everything at once", "Welcome, First result", "Go now"]);
  assert.deepEqual(await r.locator("#round-2 .opt>.note").allTextContents(), ["shorter text", "later"]); // each card keeps its note
  assert.equal(await r.locator("#round-2 .opt").count(), 5); assert.equal(await r.locator("#round-2 .opt.on").count(), 3); assert.equal(await r.locator(".pick:visible,.copy-all,.qnote").count(), 0);
  if (w < 1000) await r.click(".now"); // the list of rounds: a panel on phones
  assert.match(await r.locator(".side li").nth(0).textContent(), /Sign-up screen.*Everything at once/); assert.match(await r.locator(".side li").nth(1).textContent(), /Where to start.*The form/);
  assert.deepEqual(await r.locator(".side .no").allTextContents(), ["2", "1"]); // every round shows its number, beside its picture
  if (w > 1000) { // the way back and the title sit in the sidebar; folded, the page carries them, and a reload remembers it
    const seen = (...s) => Promise.all(s.map((x) => r.locator(x).isVisible()));
    assert.deepEqual(await seen(".side-h .report-back", ".wrap>.report-back"), [true, false]); assert.equal(await r.locator(".side-h b").textContent(), await r.title());
    const x = async (s) => (await r.locator(s).boundingBox()).x; assert(await x(".side-h .report-back") < await x(".fold")); // back on the left, fold on the right
    await r.dblclick(".fold"); await r.locator(".side").waitFor({ state: "hidden" }); await r.reload();
    assert.deepEqual(await seen(".side", ".wrap>.report-back", "#round-2 h1"), [false, true, true]); await flat(r); await r.click(".fold"); await r.locator(".side").waitFor();
  }
  await r.locator(".side .rd").nth(1).click(); await r.waitForFunction(() => location.hash === "#round-1"); assert(await r.locator("#round-1 .opt.on").isVisible()); assert(!(await r.locator("#round-2").isVisible())); await flat(r);
  assert.deepEqual([...p.errors, ...r.errors], []); await r.close();
}

async function gaps() { // one question: a note alone is sent at once, an empty page asks first
  const one = join(dir, "one.html");
  writeFileSync(one, template("decision-page").replace(/<nav class="rounds">.*?<\/nav>/s, "").replace(/<body>[^]*?\n<\/div>\n<script>/, '<body><div class="wrap"><header><h1>Ship</h1></header><section id="s"><div class="dh"><h2>Ship it?</h2></div><div class="opts" data-q="Ship it?"><article class="opt" data-key="Yes"><div class="opt-h"><b>Yes</b></div><button class="pick" type="button">Yes</button></article><article class="opt" data-key="No"><div class="opt-h"><b>No</b></div><button class="pick" type="button">No</button></article></div></section></div>\n<script>'));
  const { url, end } = await serve(one), p = await open(url, 1280, 600);
  await p.waitForFunction(() => document.querySelector(".copy-all").textContent === "Send results"); assert.equal(await p.locator(".side,.wiz:visible,.gnote:visible").count(), 0);
  await enter(p); assert(await p.locator("dialog.send-box").evaluate((d) => d.open)); await p.keyboard.press("Escape");
  await p.locator(".qnote").first().fill("not yet"); await enter(p); assert.match(await end(), /1\. Ship it\?\n   ✅ answered in the note\n   💬 not yet/); assert.deepEqual(p.errors, []); await p.close();
}

async function unsent() { // nothing was sent (opened as a file, or the server is gone): Cmd+Enter never closes the tab
  const file = join(dir, "unsent.html"); copyFileSync(join(root, "templates/decision-page.html"), file);
  for (const gone of [false, true]) {
    const s = gone && await serve(file), p = await open(gone ? s.url : `file://${file}`, 1280);
    if (gone) { await p.waitForFunction(() => /^Send/.test(document.querySelector(".copy-all").textContent)); await p.route("**/__prism", (r) => r.abort()); }
    await p.locator(".copy-all").click(); await p.waitForFunction(() => /^Copied/.test(document.querySelector(".copy-all").textContent));
    await enter(p); await p.waitForTimeout(400); assert(!p.isClosed()); await p.close(); if (s) s.kill();
  }
}

async function chat() { // an answer given in chat closes its question and ticks the card it names; the others stay open
  const file = join(dir, "chat.html"); copyFileSync(join(root, "templates/decision-page.html"), file);
  spawnSync("python3", [join(root, "scripts/collect-answers.py"), file, "--chat", '{"Which sign-up do we ship?": "Everything at once"}']);
  const p = await open(`file://${file}`, 1280);
  assert.deepEqual(await p.locator("#round-2 .opt.on").evaluateAll((x) => x.map((o) => o.dataset.name)), ["Everything at once"]); assert.equal(await p.locator("#round-2 .opts[data-q]").count(), 2);
  assert.deepEqual(p.errors, []); await p.close();
}

async function read(w, h) {
  const p = await open(`file://${join(root, "templates/daylight-report.html")}`, w, h);
  assert(await p.evaluate(() => parseFloat(getComputedStyle(document.querySelector(".lede")).fontSize) > 1.5 * parseFloat(getComputedStyle(document.querySelector("h1")).fontSize))); // the answer leads
  const tile = (n) => p.locator(".facts>details").nth(n), size = async (n) => (await tile(n).boundingBox()); // tiles side by side with the answer in sight; an open one takes the whole row
  const [t0, t1] = [await size(0), await size(1)]; assert(t0.y === t1.y && t1.x > t0.x + t0.width); assert(await p.locator(".facts summary b").first().isVisible());
  await p.click("summary >> nth=1"); assert((await size(1)).width > 1.9 * t1.width); await p.click("th:nth-child(3)"); await p.click("th:nth-child(3)"); assert.match(await p.textContent("tbody tr"), /Cy Dalton/);
  await p.click("summary >> nth=0"); await p.locator(".rb[data-tip]").scrollIntoViewIfNeeded(); await p.waitForTimeout(500);
  await p.locator(".rb[data-tip]").hover(); assert.match(await p.textContent(".tip:visible"), /What: /); await flat(p); assert.deepEqual(p.errors, []); await p.close();
}

const clip = "GkXfo59ChoEBQveBAULygQRC84EIQoKEd2VibUKHgQJChYECGFOAZwEAAAAAAASkEU2bdLpNu4tTq4QVSalmU6yBoU27i1OrhBZUrmtTrIHYTbuMU6uEElTDZ1OsggE0TbuMU6uEHFO7a1OsggQ07AEAAAAAAABZAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAVSalmsirXsYMPQkBNgI1MYXZmNjMuMTYuMTAwV0GNTGF2ZjYzLjE2LjEwMESJiEDHcAAAAAAAFlSua9euAQAAAAAAAE7XgQFzxYjfqY0wHf1GU5yBACK1nIN1bmSIgQCGhVZfVlA5g4EBI+ODhB3NZQDgkLCBELqBEJqBAlWwhFW5gQFV7oEA7AEAAAAAAAACAAASVMNnQIBzc6BjwIBnyJpFo4dFTkNPREVSRIeNTGF2ZjYzLjE2LjEwMHNz2mPAi2PFiN+pjTAd/UZTZ8ilRaOHRU5DT0RFUkSHmExhdmM2My4yNC4xMDAgbGlidnB4LXZwOWfIoUWjiERVUkFUSU9ORIeTMDA6MDA6MTIuMDAwMDAwMDAwAB9DtnVBHeeBAKOkgQAAgIJJg0IAAPAA9gA4JBwZcAAAMHAAAEqn9GA3//ABBR3go5OBAfQAhgBAkhwAX+AAAyAAAEJAo5OBA+gAhgBAkhwAXwAAAyAAAEJAo5OBBdwAhgBAkhwAX+AAAyAAAEJAo6SBB9CAgkmDQgAA8AD2ADgkHBlwAAAwcAAASqf0YDf/8AEFHeCjk4EJxACGAECSHABf4AADIAAAQkCjk4ELuACGAECSHABfAAADIAAAQkCjk4ENrACGAECSHABf4AADIAAAQkCjpIEPoICCSYNCAADwAPYAOCQcGXAAADBwAABKp/RgN//wAQUd4KOTgRGUAIYAQJIcAF/gAAMgAABCQKOTgROIAIYAQJIcAF8AAAMgAABCQB9DtnVBHueCFXyjk4EAAACGAECSHABf4AADIAAAQkCjpIEB9ICCSYNCAADwAPYAOCQcGXAAADBwAABKp/RgN//wAQUd4KOTgQPoAIYAQJIcAF/gAAMgAABCQKOTgQXcAIYAQJIcAF8AAAMgAABCQKOTgQfQAIYAQJIcAF/gAAMgAABCQKOkgQnEgIJJg0IAAPAA9gA4JBwZcAAAMHAAAEqn9GA3//ABBR3go5OBC7gAhgBAkhwAX+AAAyAAAEJAo5OBDawAhgBAkhwAXwAAAyAAAEJAo5OBD6AAhgBAkhwAX+AAAyAAAEJAo6SBEZSAgkmDQgAA8AD2ADgkHBlwAAAwcAAASqf0YDf/8AEFHeCjk4ETiACGAECSHABf4AADIAAAQkAfQ7Z1rueCKvijk4EAAACGAECSHABfAAADIAAAQkCjk4EB9ACGAECSHABf4AADIAAAQkAcU7tr67uPs4EAt4r3gQHxggG68IEDu5CzggfQt4r3gQHxggG68IFou5Czgg+gt4r3gQHxggG68IHNu5Czghdwt4r3gQHxggLd8IEZu5Czgh9At4r3gQHxggLd8IF+u5CzgicQt4r3gQHxggLd8IHj"; // 12 seconds of blue
async function video(w) { // the player: jumps inside the file, steps a frame, and using it on a card does not pick the card
  const d = join(dir, `v${w}`, "docs"), tag = '<video controls playsinline preload="metadata" style="max-height:82vh" src="clip.webm"></video>'; mkdirSync(d, { recursive: true }); writeFileSync(join(d, "clip.webm"), Buffer.from(clip, "base64"));
  writeFileSync(join(d, "v.html"), template("decision-page").replace("</header>", `</header>${tag}<video autoplay muted loop src="clip.webm"></video>`).replace(/(data-q="Which sign-up do we ship\?">[^]*?<div class="preview">)[^]*?<\/div>/, `$1${tag}</div>`));
  const { url, kill } = await serve(join(d, "v.html")), p = await open(url, w);
  const on = (t) => p.waitForFunction((x) => Math.abs(document.querySelector("video").currentTime - x) < 0.002, t);
  await p.locator(".plyr").nth(1).waitFor(); assert.equal(await p.locator(".plyr").count(), 2); // the silent loop has no player
  await p.waitForFunction(() => document.querySelector("video").readyState > 0);
  const top = p.locator(".plyr").first(); await top.locator("[data-plyr=fast-forward]").click(); await on(5);
  await p.keyboard.press("ArrowRight"); await on(10); await top.locator("[data-plyr=rewind]").click(); await on(5);
  await p.keyboard.press("."); await on(5 + 1 / 30); await p.keyboard.press(","); await on(5);
  await top.locator(".plyr__menu>button").click(); await top.locator(".plyr__menu [role=menuitem]:visible").first().click(); await top.locator("[role=menuitemradio]", { hasText: /^2/ }).click(); await p.waitForFunction(() => document.querySelector("video").playbackRate === 2);
  await top.locator("[data-plyr=fullscreen]").click(); await p.waitForFunction(() => document.fullscreenElement && Math.abs(document.querySelector("video").getBoundingClientRect().height - innerHeight) < 2); await p.keyboard.press("f"); await p.waitForFunction(() => !document.fullscreenElement);
  const twice = () => top.locator(".plyr__poster").dblclick({ position: { x: 40, y: 70 }, force: true }); await twice(); await p.waitForFunction(() => document.fullscreenElement); await twice(); await p.waitForFunction(() => !document.fullscreenElement);
  await p.evaluate(() => { document.execCommand = new Proxy(document.execCommand, { apply: () => { window.copied = document.activeElement.value; return true; } }); Object.defineProperty(navigator, "clipboard", { value: undefined }); }); // plain http, as on the tailnet
  await top.locator(".copy-path").click(); assert.equal(await p.evaluate(() => window.copied), join(realpathSync(d), "clip.webm")); assert.equal(await top.locator(".copy-path").textContent(), "Copied");
  const card = p.locator(".opt .plyr"); await card.locator("[data-plyr=fast-forward]").click(); await card.locator("video").dispatchEvent("click"); assert.equal(await p.locator(".opt.on:visible").count(), 0);
  await flat(p); assert.deepEqual(p.errors, []); await p.close(); kill();
  const f = await b.newPage({ viewport: { width: w, height: 800 } }); await f.addInitScript(() => { Element.prototype.requestFullscreen = () => Promise.reject(new TypeError("refused")); }); // an app that refuses full screen: the video fills its window
  await f.goto(`file://${join(d, "v.html")}`); await f.locator(".plyr").first().locator("[data-plyr=fullscreen]").click(); await f.waitForFunction(() => document.querySelector("video").getBoundingClientRect().height === innerHeight); await f.close();
}

const node = (f) => new Promise((ok) => { const c = spawn("node", [join(root, "scripts/check-report.mjs"), f, dir]); let out = ""; c.stdout.on("data", (d) => (out += d)); c.on("close", (code) => ok({ out, code })); });
async function check() { // the checker: placeholders, said twice, empty round names, dead links into a page
  const real = (s) => s.replace(/(Report|Decision) title/, "Hosting").replace('"Theme"', '"Money"').replace('"Topic"', '"Hosting"').replace('"What is true now"', '"Two terms left"').replace("YYYY-MM-DD HH:MM", "2026-01-02 10:00").replace('"Model name"', '"Opus"').replace('"effort"', '"high"');
  const docs = join(dir, "docs"); mkdirSync(docs); const put = (n, s) => { writeFileSync(join(docs, n), s); return join(docs, n); };
  const bad = real(template("decision-page")).replace(">Where to start</a>", ">Round 1</a>").replace("</header>", '</header><div class="cta"><p class="one">Decided: answer 3 questions, then <span class="verb">Send</span></p></div>');
  const bare = real(template("daylight-report")).replace('<div class="facts"><p>Good to know</p>', "<div>").replace("<b>One of two</b> Who", "Who"), mute = real(template("daylight-report")).replace("<b>One of two</b> Who", "Who");
  put("other.html", '<a href="good.html#round-1">a</a><a href="good.html#round-9">b</a>');
  const [t, good, twice, rep, folds, tile] = await Promise.all([node(join(root, "templates/daylight-report.html")), node(put("good.html", real(template("decision-page")).replace('<section id="round-1-start">', "<details><summary>How</summary>a</details><details><summary>Risks</summary>b</details>$&"))), node(put("bad.html", bad)), node(put("rep.html", real(template("daylight-report")))), node(put("bare.html", bare)), node(put("mute.html", mute))]);
  const rep0 = real(template("daylight-report")).replace("Who still works there?", "Would anyone pay $99?"), guess = '<p class="from">From the contract draft. <b class="guess">One term is a guess.</b></p>'; // numbers without a source, a hidden guess, and what is no finding
  const opt = (x) => real(template("decision-page")).replace("<p>Four short screens, one field each.</p>", `<p>${x}</p>`);
  const [bareNum, hidden, card, okCard] = await Promise.all([node(put("num.html", rep0.replace(/ <span class="from"><a[^]*?<\/span>/g, ""))), node(put("hid.html", rep0.replace(guess, ""))), node(put("card.html", opt("$20 a month, 1,400 users"))), node(put("okcard.html", opt("Since 2024, v1.20.3, 30 days on 24 December").replace("</header>", '</header><table><tr><th>Price</th><th>Source</th></tr><tr><td>$20</td><td>Price page</td></tr></table>')))]);
  assert.match(bareNum.out, /source: "The price stays at \$40[^]*source: "Option A, \$40/); assert.match(hidden.out, /answer rests on a guess/); assert.doesNotMatch(hidden.out, /\$99/); assert.match(card.out, /source: "\$20 a month/); assert.doesNotMatch(okCard.out + good.out + rep.out, /source:/);
  const old = await node(put("old.html", real(template("decision-page")).replace(/^<script>\n\/\* Video player:[^]*?^<\/script>\n/m, ""))); // a round added to a page from before the player
  assert.equal(old.code, 1); assert.match(old.out, /old scripts: Video player; run python3 .*refresh-page\.py .*old\.html/); assert.doesNotMatch(good.out + rep.out, /old scripts/);
  assert.match(folds.out, /folds: 3 plain folds/); assert.match(tile.out, /tile: "Who still works there\?" needs its answer/);
  assert.match(t.out, /report-theme[^]*report-date[^]*report-model[^]*report-effort/); assert.equal(rep.code, 0, rep.out);
  assert.match(good.out, /#round-9 here/); assert.doesNotMatch(good.out, /#round-1 here|folds:|budget|twice|rounds:|question:/); assert.match(twice.out, /says nothing/); assert.match(twice.out, /answer and send[^]*repeats the decision/);
}
await Promise.all([decide(1440, 900), decide(390, 844), gaps(), chat(), unsent(), read(1440, 900), read(390, 844), video(1440), video(390), check()]);
await b.close();
console.log("ok");
