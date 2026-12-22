# Decision pages and iterations

## Decision pages

Whenever the user must pick, approve or answer anything, build `templates/decision-page.html`, even for one yes/no and even when they did not ask for HTML. The user answers by clicking, never by typing in the terminal what the page could collect.

You write two things, the head and the data block (`script#page`). The engine draws the page; leave it alone.

```json
{
  "round": "round-2",
  "links": [{"n": "Earlier: the logo", "u": "2026-01-02-logo.html"}],
  "questions": [
    {"q": "Which sign-up page do we ship?", "why": "I would take A: people finish it, and the name can wait.", "rec": 0, "shots": ["Laptop", "Phone"], "phone": 1, "opts": [
      {"n": "One field", "l": "Email first, the rest later.", "up": "Fastest to finish", "down": "We learn the name later", "img": ["page-name/a.webp", "page-name/a-phone.webp"], "link": "page-name/a.html"},
      {"n": "Everything at once", "l": "Name, email and team on one page.", "img": ["page-name/b.webp", "page-name/b-phone.webp"]}]},
    {"q": "Which emails do we send?", "many": true, "rec": [0, 1], "opts": [{"n": "Welcome"}, {"n": "Weekly summary"}]},
    {"q": "What do we call the button?", "input": "text", "ph": "Two words"},
    {"q": "What should the first screen say?", "long": true}
  ],
  "decided": [{"n": "Login", "now": "Email link, no password", "rounds": [{"d": "2 Jan", "q": "How do people log in?", "a": "Email link, no password", "img": [["page-name/login.webp", "Email link"]]}]}]
}
```

- **Make it easy to decide.** Closed options first: 2 to 4, a name of 5 words, one line of 14, what speaks for and against in 8 words each and only when known. One `rec` per question, with the reason in `why`: one line under the question, 20 words at most. Different things, not three shades of one. Ask for words (`input`, `long`) only when no list could hold the answer. Every question has a note box anyway.
- **The question** is one plain sentence, 12 words at most, that makes sense without the page around it. It is also the key the answer is stored under, so never change its text after it was answered.
- **Pictures show the real thing**: a screenshot, a clip, a live page (`page`), a mock in the product's own style (`html`), one dot per real thing (`dots`). The same content in every option, so only the difference differs. An option shows all its pictures under each other; `shots` only when the reader should switch views (laptop, phone). Nothing to see: leave pictures out, and the page becomes one calm column. Never decorate.
- **Approving a set** (a still per character, a voice per line) is one question per item, with "Redo" as the last option; "Take all recommended" approves the rest at once.
- **What the page does by itself**: every question on one page, every option in sight as a card with its pictures, Next question after a pick (a pick never sends), Send once all are answered or a quiet link to send what is there, letters and Enter on the keyboard, full size on click, decided subjects as picture tiles that open their rounds (so give every round that had a picture its picture; a tile is 16:10, and a third entry such as `"right top"` says which part it keeps, for a right-to-left or a tall screen), notes that take pasted, dropped or chosen pictures, "Anything else?" at the end, answers that survive a reload, date, model and effort at the end.
- **Send**: served by `scripts/collect-answers.py`, the button reads Send and posts the answers to the server, which prints them and exits; then it reads "Sent. Close tab" (a browser closes only a tab that a page or the terminal opened, else the button names the shortcut). Opened as a file it reads Copy results and copies one block to paste back:

  ```
  Answers from "<title>" (/abs/path/page.html)
  1. <question>: B. <name>. Note: <note> [image: /full/path.png]
  2. <question>: no answer
  General note: <note>
  ```
- **Send closes the page**: the server writes the picks into it as `<script type="application/json" id="prism-picks">`, per `round`. The page shows them as answered, and the index stops listing them. So re-read the file before the next edit and keep that script. Answers that came in chat close the page the same way: `python3 <plugin>/scripts/collect-answers.py <page.html> --chat '{"<question>": "<answer>"}'` (the exact `q`). When the work is committed, add `<meta name="report-commit" content="<sha>">` and re-run the index: it shows Built, then Live once the commit is on the default branch. Name the new commit after a squash or rebase.
- **Hand it over live**: run `python3 <plugin>/scripts/collect-answers.py <page.html>` as a background command (it opens the page in the browser and prints its URL on stderr: a Tailscale address when Tailscale runs, so it opens on the phone too, else `http://127.0.0.1:<port>/`; it waits up to 4 hours, `--timeout` to change). Hand over that URL with the page's index and hub links. When the command exits, its stdout is the block above, from the user's own clicks: apply every answer, then write the next round. Without background commands, hand over the file link and ask for Copy results pasted back.

## One topic, one page

A follow-up on the same topic is a new round on the same page, never a new file. A new topic (the chat moved from keywords to a domain pick) is a new page: link the two both ways with `links`.

- **A new round**: change `round` to a new id, put only what is open in `questions`, move what was settled into `decided`, set the date, model and effort again. The open browser tab reloads itself onto it: while the server runs, only rewrite the file; after it exited, run it again (same port, same tab).
- **`decided` is by subject, not by date**: one entry per thing the user might look for ("Logo", "Price"), `now` = today's answer in 5 words, `rounds` newest first with the question, the answer in the user's words and the pictures that were picked. A later round on a subject changes its `now`. A round that settled nothing gets `"no": true`; one whose evidence is a table keeps it as `"html"` in place of pictures. `a` is the answer in 20 words at most, the rest goes into `html`. A round other pages link to (`page.html#round-3`) keeps that name as its `"id"`, and the link opens it. The Find box searches questions, answers and picture captions, so caption the pictures.
- **Nothing open**: leave `questions` empty; the page shows what was decided, and `report-now` says it in one line.
- **Reports**: the new answer replaces the old one; what it replaced becomes a line in the fold "What did we think before?", newest first.
- **Older pages** (before 0.4) have round tabs (`nav.rounds`, `div.round`), a wall (`#decided`) and `.opts[data-q]` cards. They keep working in the index and the answer server; `fix-report` turns them into this form.
