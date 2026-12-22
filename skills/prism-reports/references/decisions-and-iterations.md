# Decision pages and iterations

## Decision pages

Whenever the user must pick, approve or answer anything, render `templates/decision-page.html`, even for one yes/no and even when they did not ask for HTML. The user answers by clicking, never by typing in the terminal what the page could collect.

- **Header**: the main question as h1 ("Which X should we ship?"), the recommendation in one sentence with the reason, a meta line with only the round and date (`Round 2 of 2 · 2026-11-11 14:05`). What changed goes in the round's `.round-meta`; what happens after the picks, in the One thing.
- **One thing** (the CTA block): `p.one` says how many questions to answer and to send them ("Answer 2 questions, then <span class="verb">Send results</span> (top right)."; the script renames `.verb` to Copy results when the page is opened as a file). No list of the questions under it: the sidebar and the step bar carry them. **One question**: the One thing is the question itself ("Ship it Friday? Pick, then <span class="verb">Send results</span>."). `check-report.mjs` flags a one-step list that only repeats the lone question.
- **Questions**: every `.opts[data-q="<question>"]` is one question; the page can hold several (pick a design, approve a plan, choose a name). Add `data-multi` when several picks are allowed (which screens to keep). **Approving a set item by item** (a still per character, a background per scene, a voice per line) is one question with **row picks**, never "Yes, all my picks" vs "Change some": add `data-rows` and put one `.row[data-row="Geek"]` per item, each holding small tiles (`<article class="opt" data-key="1"><img src="..." alt="..."><div class="opt-h"><b>Try 1</b><span class="chip good">Recommended</span></div><button class="pick" type="button">Pick</button></article>`, no link on the image: a tap anywhere picks). One pick per row; the script adds the row name, a Redo tile, a note per row that shows once the row has a pick (Redo focuses it; Add note opens it early), and a bar with the count and **Pick all recommended**. Results read `Geek: Try 1; Athlete: Redo (note: ...)`. Yes/no and approvals use the same cards without previews (`data-key="Yes" data-name="ship Friday"`). The template script adds a note box under each question (it grows as you type; paste or drop images on any note, several at a time, and they show as thumbnails under it; Send results uploads them, the answer server saves them to a temp folder, `$TMPDIR/prism-notes/`, and the answers read `[image: /full/path.png]` for the agent to open; Copy results leaves them out), a **Select all / Deselect all** bar with the count above every `data-multi` question, and a **step bar** (Back, "2 of 4", Next question) that stays at the bottom of the window however tall the question is. **One question per screen**: with two or more questions only the current one shows; the header and the One thing show with the first, and the last one also has the general note, **Anything else? (optional)**, skippable, with the button that sends (or copies) the results in its step bar. Sections without a question stay visible under every question, so keep them few. A link or URL to a question (`page.html#round-2-ship`) opens on it, and printing shows them all. **Cmd+Enter** (Ctrl+Enter) walks it from the keyboard: next question (focus on its first Pick), then the general note, then a confirmation that lists every answer; Cmd+Enter or Enter there sends, Esc goes back. The Next buttons show the shortcut. On screens 1180px and wider a **question sidebar** (`nav.wiz`) is docked down the left edge from the start, the page beside it: every question as a step with its answer, the one on screen in bold, click to jump. The cards not picked in an answered question dim. A card whose chip reads `Recommended` gets a green frame and a solid chip, and the results button is green (tinted until every question is answered, then solid, with a send icon when served). Nothing to write for any of these. The button fills once its question has an answer.
- **Options** (`article.opt[data-key][data-name]` inside `.opts`): 2-4 side by side (one column on phones). Design options have a letter and a short name, a one-line description, a preview (the option's own mock, screenshot or video, inside its card's `.preview`: never in a gallery above or beside the cards, so what you pick and its Pick button stay together; `check-report.mjs` fails a figure captioned with an option's name outside its card; a live-HTML mock drawn for a fixed width gets `data-w="460"` and is scaled to fit the card like a thumbnail, never clipped; every image in a card gets a small expand button that opens it full size, nothing to write), 1-3 pros and cons of 10 words max (`.pc` with `li` / `li.con`), and a Pick button. When there is a recommendation, that option carries a `Recommended` chip. Pros and cons only when known; never invent them to fill a card.
- **Send results** (`button.copy-all`, last item in `nav.toc`): pinned right in the sticky top bar (on a page with round tabs, the tabs are that bar and the script moves the button there), shows `answered/total`. Served by `scripts/collect-answers.py`, one click posts the answers to the server; the server prints them and exits, and the tab stays ("Sent, next round loads here") and reloads itself when the next round lands. A **Copy** button sits right before it, for a copy of the same block. Opened as a file it reads **Copy results** and copies one block to paste back in the chat. Answers and notes are remembered per page.
- **Send closes the page**: the server writes the picks into the page as `<script type="application/json" id="prism-picks">`, per round. The template shows those questions as "Decided: ..." with the picked cards framed and no Pick buttons, the One thing turns into the decision, and the index stops listing them. So re-read the file before the next edit and keep that script in it. Answers that came in chat close the page the same way: `python3 <plugin>/scripts/collect-answers.py <page.html> --chat '{"<question>": "<answer>"}'` (the exact `data-q` text). When the work is committed, add `<meta name="report-commit" content="<sha>">` and re-run the index: it shows Built, then Live once the commit is on the default branch. Name the new commit after a squash or rebase.
- **After sending**:  After a copy, a **Close tab** button springs in right next to it in the top bar (Motion from the pinned CDN, loaded on the first pick; plain when offline or with reduced motion): it closes the tab when the browser allows it (a page opened from the terminal is allowed) and otherwise names the shortcut. Keep the script as it is.

  ```
  Answers from "<h1>" (/abs/path/page.html)
  1. <question>: B (<name>). Note: <note>
  2. <question>: Yes (ship Friday)
  3. <question>: no answer
  General note: <note>
  ```
- **Previews show the real thing**: the actual page section with each variant's CSS applied, a screenshot, or a mockup in the product's own style. Same content in every option so only the variable differs.
- **Compare**: a short sortable table of only the criteria that decide it, with SVG icons.
- Hand it over live: run `python3 <plugin>/scripts/collect-answers.py <page.html>` as a background command (it opens the page in the browser and prints its URL on stderr: a Tailscale address when Tailscale runs, so it opens on the phone too, else `http://127.0.0.1:<port>/`; it waits up to 4 hours, `--timeout` to change). The port is fixed per page and the open tab polls it, so a rerun for the next round reloads that tab instead of opening a new one, and a server already holding the port hands over to the new one. Hand over that URL with the page's index and hub links, and say: click your answers, then Send results. When the command exits, its stdout is the block above, from the user's own clicks: apply every answer, then update the page: the next round on top, or a "Decided" state. Without background commands, hand over the file link and ask for Copy results pasted back.

## One topic, one page: rounds are tabs

A follow-up on the same topic is a new round on the same page, never a new file. A new topic (the chat moved from keywords to a domain pick) is a new page, never a tab: link the two pages both ways, a link in each meta line.

- **One round**: a plain page, no tabs, plain ids.
- **From round 2 on**, each round is a tab, newest first. Markup, right after the back link:

  ```html
  <nav class="rounds"><a href="#round-3">Round 3</a><a href="#round-2">Round 2</a><a href="#round-1">Round 1</a></nav>
  <div class="round" id="round-3"> header, .cta, nav.toc, sections </div>
  <div class="round" id="round-2"> ... </div>
  ```

  Each `div.round` is a whole page: its own h1, lede, One thing, `nav.toc` and sections; its meta line or first section says what changed since the previous round (`.round-meta`). Every id inside starts with the round id (`round-2-compare`, `round-2-opt-B`) so rounds never clash; when round 2 lands, wrap round 1 in its `div.round` and prefix its ids. The newest round comes first and shows by default (its tab reads "latest"). A tab is named by what its round decided, 8 words max, with the number last: `<a href="#round-3"><b>Three logos kept</b><small>3</small></a>`; a rejected round says so ("Rejected: too dark"), the open one names its question.
- **The wall** (about 4 rounds on): one more `div.round.wall` with `id="decided"`, last in the file, first in `nav.rounds`. It answers "what did we decide?" without opening a round:

  ```html
  <nav class="rounds"><a href="#decided">Decided</a><a href="#round-9"><img src="logo/fox.jpg" alt=""><b>The fox kept</b><small>9</small></a> ... </nav>
  ... all rounds ...
  <div class="round wall" id="decided">
    <header><h1>Logo</h1></header>
    <h2>Marks <small>3 kept</small></h2>
    <div class="tiles"><a class="tile" href="#round-9"><img src="logo/fox.jpg" alt=""><span><b>The fox</b><small>Round 9</small></span></a> ... </div>
    <h2>Dropped</h2>
    <div class="tiles"><a class="tile drop" href="#round-7"><img src="logo/owl.jpg" alt=""><span><b>The owl</b></span></a></div>
  </div>
  ```

  One group per kind of thing, a tile per decision (`.big` for the main one, no picture is fine), each opening the round that decided it. The page opens on the wall, or on the newest round while it has a question waiting; the wall then shows that question on top by itself. On wide screens the rounds become a side list with their pictures. Update the wall with every round.
- **One bar**: the round tabs are the sticky top bar, Send results at its right; the rounds' `nav.toc` section links hide. Write each round as usual (its `nav.toc` with the button); the template CSS and script do the rest.
- **Only the newest round can be picked.** Questions (`.opts[data-q]`) and the Send results button sit only in the first round. When a new round lands, the previous one becomes a record. Its sent answers already show as Decided, so leave its cards as they are; only its tab name and One thing change to the decision. Earlier options keep their previews (screenshots are fine).
- **Links**: `page.html#round-2` opens that round, and so does any id inside it (`page.html#round-2-compare`). The index lists each round under the page's row. The `<title>` names the topic.
- **Checks**: `check-report.mjs` wants one One thing per round, one tab link per round, no questions outside the first round, and no tabs for a single round.
- **Template**: the tabs and the reload are in every template; `decision-page.html` shows two rounds. A report-only page that gets its first question takes that template's style and script blocks.
- **One browser tab**: serve the page once with `collect-answers.py`. While the server runs, a new round only rewrites the file and the tab reloads itself onto the newest round, at the top. After it exits (answers sent), rerun it for the next round: same port, same browser tab.
- **Versions** of a report updated after feedback, and decided pages, follow the same rule: the decided page shows what shipped as the newest round. The index sorts pages oldest first; inside a page, newest first.
- **Older pages** may still list rounds in `nav.toc` (`.latest`) with earlier rounds in `<details>` under "Earlier rounds". `fix-report` turns them into tabs.
