---
name: fix-report
description: Bring an existing prism page up to the current rules in place - refresh its template style and scripts, then fix what the rules now require (the new look, files as links, diagram-design diagrams with hover help, picks with Send) and re-run the checks. Also merges pages that are rounds of one topic into one page, and prunes a page with many rounds down to its current answers. Use when the user says fix, upgrade, tighten, clean up, merge or prune a report, dashboard or decision page, or points at an older page.
argument-hint: "[page.html | folder | all] [force | merge | prune] [extra fixes]"
---

# fix-report

Fix one page in place, or every page in a folder. Same file, same URL, same facts. Change only what breaks the current rules.

**Input:** `$ARGUMENTS`

- **Target**, the first word:
  - a page path or `file://` URL: that page.
  - a folder: every page in it.
  - `all` (or `--all`): every page under the repo's `docs/`, every section. Indexes and the hub are rebuilt by the index script, not fixed by hand.
  - `old`: every page under `docs/` in an older format (no `report-prism` tag, or an earlier one than the template's), newest first. Every page gets the current tag once it is rewritten.
  - none: the page this conversation is about; else the newest page under `docs/`. Never every page. Say which page you picked before editing it.
- **`force`** (or `--force`), anywhere: redo the whole page on the current template, not only what breaks a rule. Re-lay out every section decision first, rebuild every diagram with diagram-design, tighten every line. Facts, numbers and links still stay.
- **`merge`**, anywhere, with two or more pages that are rounds of one topic: join them into one page (see Merge below), then fix that page. Pages on different topics never merge; link them both ways instead.
- **`prune`**, anywhere: shorten a page with many rounds to its current answers (see Prune below), then fix it.
- **Anything else**: extra fixes the user wants on top of the rules ("make the Gantt bigger"), applied in step 4.
- **Several pages**: list them first, one line each, then fix them one at a time.
- **Safety**: before the first edit, copy every file this run will write that git does not track or that has uncommitted changes (the page, its generator, and the `index.html` and hub the index script rewrites) to a temp folder, and say where.

1. **Load the rules from this plugin version.** Read `../prism-reports/SKILL.md` (relative to this skill's directory, i.e. `${PLUGIN_ROOT}` or `${CLAUDE_PLUGIN_ROOT}` at `../../`) and the references it links (not an older cached copy), then the page. Templates are in `../../templates/`, scripts in `../../scripts/`.
2. **Pick the template.** Decision page when the page asks the user to pick, approve or answer anything, or holds rounds of options. Else the report. Dark pages stay dark (`<html class="dark">`). A report that also asks something becomes two pages: the report, with a button to its new decision page.
3. **Generated page? Fix the generator.** If a script next to the page writes it (`gen.py`, `build.mjs`...), make every change in the script and re-run it; never hand-edit output the next run overwrites. Make it read the newest installed template, not a pinned version (`.../prism-reports/0.3.4/templates/...`). Anchor on `<style>\n:root` and the first line-start `<script>`, never on a template demo section. Switching templates changes the back-link label and placeholders: set them again (step 4).
4. **Refresh the template parts.** `python3 ../../scripts/refresh-page.py <page or folder>` puts the current style and scripts around the page's own content, whatever 0.x version it came from. A page from an older format is also tidied once: labels like "Decided:" and "Picked" and a One thing that repeats the answer go, and dates, notes, captions and stat cards of a decided round fold into "Notes from this round". No word or picture that says something is dropped. Then by hand, on a page with rounds: name each link in `nav.rounds` by what its round is about, 2 to 4 words; put the answer next to each decided question (`<span class="chip good">`) and `on` on the picked cards when the page or git says what was picked, never by guessing. Skip the script when a generator already reads the newest template. A page made with 0.4 (`script#page`) is skipped: bring back the version before it (git, or the backup its rewrite named) and refresh that; without one, write its questions and decided rounds into a fresh copy of `decision-page.html`, keeping every question's exact text, each round's id and the `script#prism-picks` block. `check-report.mjs` lists links from other pages that would break.
5. **Fix against the musts**, only where the page breaks them, then apply the user's extra fixes:
   - Goldfish short: the question small, the answer in 15 words max, on a report the One thing (one `p.one` of 15 words max: `a.go` when the move is a link, else `p.one-h` + `<mark>`, 0-3 steps of 14 words max), then what the move needs, everything else folded. Each fact once. Stat cards that do not change the move go into the folded part. Trim words until `check-report.mjs` passes the budget; never drop a fact the reader needs to act, move it lower.
   - Metadata: `<title>`, `report-theme`, `report-topic` and `report-date` are real values, never the template's `Theme`, `Topic` or `YYYY-MM-DD HH:MM`; `report-now` says what is true now (9 words max) or goes. `report-model` and `report-effort` name who wrote this round: leave them out on an old page when nobody knows. Questions answered long ago close with `collect-answers.py --chat`. The back link points at its index (`../index.html` when the page is a folder's `index.html`) and is labelled with that index's name.
   - Files: raw paths, path boxes and Copy buttons become `a.file-link` on the label, including a generator named in the meta line.
   - Diagrams: step pills, ad-hoc SVG shapes, ASCII art, and bar lists whose bars follow each other in time or add up to a total (range bars used as a timeline or a projection) become a diagram-design diagram (Gantt, waterfall, swimlane...), inline, in the page's CSS variables. A generated SVG that follows a diagram-design type reference passes. Measured data stays: never drop real bars or rows to fit a type's size limits; keep the type's styling instead. One dataset, one view: when a diagram shows the same data as an older chart, bar list or table, delete the old one and move any detail only it had into the diagram's tips.
   - Hover help: every step, node, bar and row gets `data-tip` ("What: ..." and "Why: ..."); `?` popovers become `data-tip`. Axis lines, moment markers and legends need none.
   - Choices: every pending pick, approval or open question becomes a question on a decision page (or on the newest round of this one). `Recommended`, pros and cons only when the page already states them; never invent them.
   - Links: every link that leaves the page opens in a new tab (comes with the current template script).
   - Numbers: each one in sight gets its `.from` line, from what the page, the repo or its history says. Nobody noted where it came from: `<b class="guess">Source not noted</b>`. Never invent a source, and never turn a guess into a fact.
   - Folds with bare titles ("How it works", "Risks") become tiles in `.facts`: the answer that is already inside goes on the tile in bold, over the question it answers. What could change the move or the pick comes out of the fold, in a line or two.
   - Technical tables at the end (runs, logs, raw data) share the one plain closed `<details>` after the tiles, with method and sources.
   - Order: rounds, versions and change-log tables newest first. Libraries from a pinned CDN, no em dashes.
6. **Keep the rest** (skipped with `force`). Don't reword, reorder or restyle what already passes, and never change a number or a fact unless it was wrong. Flag stale or contradictory data to the user instead of fixing it.
7. **Check and hand over.** Run every check in the prism-reports `references/checks.md` (render at 1440px and 390px, use every interactive part: hover and tap a diagram step, answer every question on a copy and Send, sort a table; one fact one value; the impeccable detector; copy; size). Re-run the index script, then serve the page: `python3 <prism root>/scripts/collect-answers.py <page.html>` as a background command (it opens one tab that reloads itself on every change; Send results ends it and its output holds the answers, pasted images as paths), and link the URL it prints first (a Tailscale address when Tailscale runs). With several pages, open their index once instead (`python3 -m webbrowser -t "file://<abs path>"`). Then hand over the index and the hub as links (the served page needs no file link of its own), with one line per fix and one per thing left unfixed.

## Merge: rounds of one topic that landed as separate pages

Only pages on the same topic (round 1 of a domain pick in one file, round 2 in another). Different topics stay separate pages; if asked to merge them, say so and link them both ways instead.

1. **Plan it.** The merged page keeps the oldest page's file name and folder, so its links stay. Only the newest page's open questions stay open. Two pages with open questions: stop and ask which is current.
2. **Build it** on the current template: the back link, `nav.rounds` with one named link per round, and one `div.round` (`id="round-N"`) per page, newest first, holding everything inside that page's `.wrap` but the back link. Each page's own CSS (rules its template does not have) moves to one extra `<style>` after the template's. Prefix every id inside a round with the round id and rewrite what points at it (`href="#x"`, `url(#x)`, `for`, `aria-*`).
3. **Retire the old files.** Remove them (Safety above backs up any that git does not hold as they are), point every link to them in the repo at the merged page, re-root relative picture paths, and re-run the indexes.
4. **Check it**: open `page.html#round-N` for every round at 1440px and 390px; every picture loads, no `#` link without a target. Flag facts a newer round overruled; prune fixes those.

## Prune: a page with many rounds down to its current answers

Asked for, prune may change facts; nothing else in this skill does.

- **Keep the newest round whole**, and every round whose decision still stands. A round that a later one overruled goes, with its link; what it decided and why it changed becomes one line in a closed `<details>` "Where we came from" at the end of the newest round, newest first. Git keeps the rest.
- **One truth.** A lede, One thing or stat that a newer round overruled is rewritten to the current answer.
- **Answered questions** show as decided: the answer next to the question in the user's words, the picked cards `on`, no `data-q`, no Pick buttons.
