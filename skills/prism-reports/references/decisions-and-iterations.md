# Decision pages and iterations

## Decision pages

Whenever the user must pick, approve or answer anything, build `templates/decision-page.html`, even for one yes/no and even when they did not ask for HTML. The user answers by clicking, never by typing in the terminal what the page could collect.

You write the sections; the script adds every control.

```html
<header><h1>Sign-up flow</h1></header>
<section id="screen">
  <div class="dh"><h2>Which sign-up do we ship?</h2></div>
  <p class="thesis">B is my pick: people see the whole form before they start.</p>
  <div class="opts" data-q="Which sign-up do we ship?">
    <article class="opt" data-key="A" data-name="One step at a time">
      <div class="opt-h"><b>A. One step at a time</b></div>
      <div class="preview"><img src="page-name/a.webp" alt="Four short screens"></div>
      <p>Four short screens, one field each.</p>
      <button class="pick" type="button">Pick A</button>
    </article>
    <article class="opt" data-key="B" data-name="Everything at once">
      <div class="opt-h"><b>B. Everything at once</b><span class="chip good">Recommended</span></div>
      ...
```

- **Make it easy to decide.** Closed options first: 2 to 4, a name of 5 words, one line of 14. One `Recommended` per question, with the reason in the `.thesis`, one line under the question. Different things, not three shades of one. Pros and cons (`ul.pc`, `li.con`, 8 words each) only when they decide it; never invent them to fill a card.
- **The question** is one plain sentence, 12 words at most, that makes sense without the page around it: the h2 and `data-q` say the same. It is also the key the answer is stored under, so never change its text after it was answered.
- **No hidden guesses.** A number on a card or in the plan behind it says where it came from, right under it: `<p>$20 a month <span class="from"><a href="...">Price page</a>, 2 January</span></p>`, or `<b class="guess">Guess</b>` and why ([style.md](style.md)).
- **Say it once.** The h1 is a small title for the round ("Sign-up flow"), the question is the headline. No "answer 2 questions" box, no list of the questions, no `.lede` unless the questions need one line of context.
- **Pictures show the real thing**, inside the card they belong to: a screenshot, a clip, the page section with that variant applied, a mock in the product's own style. The same content in every option, so only the difference differs, and never cropped where it matters. A live-HTML mock drawn for a fixed width gets `data-w="460"` and is scaled to fit. Nothing to see: leave the preview out. Never decorate.
- **Several picks**: `data-multi` on the `.opts` (adds the count, Select all and a note on every card, picked or not).
- **In their own words**: `<div class="opts" data-q="What does the button say?"></div>` with no cards: the note under it is the answer. Only when no list could hold it. Every question takes a note anyway.
- **Approving a set** (a still per character, a voice per line) is one question with row picks: `data-rows` on the `.opts` and one `.row[data-row="Geek"]` per item, each holding small tiles (`<article class="opt" data-key="1"><img src="..." alt="..."><div class="opt-h"><b>Try 1</b></div><button class="pick" type="button">Pick</button></article>`). One pick per row; the script adds the row's name, a Redo tile, a note per row and **Pick all recommended**.
- **What the script does by itself**: the whole card picks, a second click clears; a note under each question that takes pasted or dropped pictures; Next question once there is an answer; from three questions on a list of them under the round on the left; "Anything else?" at the end when there are several questions; one Send button top right with the count; expand on every picture; Cmd+Enter (Ctrl+Enter) to the next question and, at the end, Send (it asks first only when something is still open), then Close tab once the answers arrived; answers that survive a reload; date, model and effort as the last line.
- **Send**: served by `scripts/collect-answers.py`, one click posts the answers to the server, which prints them and exits; a hook shows them to the user at once between two violet rows (without the hook the agent first repeats them in chat, word for word), then the agent acts; the tab stays ("Sent, next round loads here") with Close tab next to it. Opened as a file it reads Copy results and copies one block to paste back:

  ```
  Answers from "<h1>" (/abs/path/page.html)
  1. <question>: B (<name>). Note: <note> [image: /full/path.png]
  2. <question>: no answer
  General note: <note>
  ```
- **Send closes the page**: the server writes the picks into it as `<script type="application/json" id="prism-picks">`, per `round`. The page shows those questions as decided (the answer large under the question, the picked cards ticked, nothing to press), and the index stops listing them. So re-read the file before the next edit and keep that script. Answers that came in chat close the page the same way: `python3 <plugin>/scripts/collect-answers.py <page.html> --chat '{"<question>": "<answer>"}'` (the exact `data-q`). When the work is committed, add `<meta name="report-commit" content="<sha>">` and re-run the index: it shows Built, then Live once the commit is on the default branch. Name the new commit after a squash or rebase.
- **Hand it over live**: run `python3 <plugin>/scripts/collect-answers.py <page.html>` as a background command (it opens the page in the browser and prints its URL on stderr: a Tailscale address when Tailscale runs, so it opens on the phone too, else `http://127.0.0.1:<port>/`; it waits up to 4 hours, `--timeout` to change). Hand over that URL with the page's index and hub links. When the command exits, its stdout is the block above, from the user's own clicks: apply every answer, then write the next round. Without background commands, hand over the file link and ask for Copy results pasted back.

## One topic, one page: rounds

A follow-up on the same topic is a new round on the same page, never a new file. A new topic (the chat moved from keywords to a domain pick) is a new page: link the two both ways in the last line (`<p class="sub">Before this: <a href="...">the logo</a></p>`).

- **Structure**: `nav.rounds` right after the back link, one link per round, then one `div.round[id="round-N"]` per round, newest first, each a whole page (header, sections) with its ids prefixed by the round's id. One round: neither, and plain ids.
- **The list on the left** is made from those links: a picture, the name, what was decided. Above it the script puts the way back and the page's `<title>`, so name the topic there in 2 to 7 words; a button folds the whole sidebar away. Name a link by what the round is about, 2 to 4 words ("Shoulder mark", "Price"), never "Round 3". The picture is the picked option's, else the round's first (`data-img="page-name/x.jpg"` on the link sets another). What was decided comes from the chips next to the questions. On a phone the list opens from the top bar.
- **A new round**: run `scripts/refresh-page.py` on the page first (it still has the scripts it was started with; the checker fails old ones), put the new `div.round` on top, set the head's date, model and effort again, and leave the old round as it was: its options stay, the picks marked. Give it its own date as its last line (`<p class="sub">2026-01-02 09:30</p>`). While the server runs, only rewrite the file; after it exited, run it again (same port, same tab).
- **A decided question**, when you write it by hand: `<span class="chip good">The form</span>` next to its h2 (the answer in the user's words, no "Decided:"), class `on` on the cards they picked, no `data-q`, no Pick buttons. Nothing picked: `<span class="chip warn">No pick: wants it darker</span>`. The round's `.lede` is what the round settled, in one sentence. Sent answers look like this by themselves.
- **What only records a round** (what changed since the last one, their exact words, your reasons, costs) goes into a closed `<details>` "Notes from this round" at its end.
- **Reports** get rounds the same way when a follow-up changes the answer.
- **Older pages**: `python3 <plugin>/scripts/refresh-page.py <page or folder>` gives a page from before 0.4 the current look and the list of rounds, keeps every word and picture that matters, and folds the rest. Then name the rounds. Pages made with 0.4 (`script#page`) keep working; bring back the version before it and refresh that, or write them again.
