---
name: prism-reports
description: Build HTML reports, dashboards, research pages, design reviews, mockup galleries and decision pages in one look - the answer huge, decisions one click away, from two templates, with sortable tables, Cytoscape networks, an index of every report, and render checks before handover. Use whenever the deliverable is an HTML page the user will open, or the user must pick or approve between options.
---

# prism-reports

One family of HTML pages for a reader with a short attention span: the answer first, the next step second, evidence below, nothing decorative. Minimal, easy to read, informative and structured.

Paths below are relative to this skill's base directory (the Skill tool prints it): the plugin root is two levels up, so templates are in `../../templates/` and scripts in `../../scripts/`. The SessionStart hook also prints them as absolute paths.

## When

- **Everything human-facing is a page**, asked for or not: anything the user reads to understand, compare, decide or approve (reports, dashboards, research, comparisons, status recaps, design reviews, mockup galleries).
- The user has to pick or approve between options (designs, names, plans, vendors, copy): build a decision page (`templates/decision-page.html`).
- Agent-facing files stay markdown so agents can grep them: plans and specs agents execute, agent-to-agent reports, CLAUDE.md, memory, skills, READMEs. When one needs the user's review or approval, also render an HTML view of it. Chat replies stay chat.

## Workflow

1. **Pick the page type.** Something to read: a report (`daylight-report.html`). Something to pick, approve or answer: a decision page (`decision-page.html`). Dark only when asked: `<html class="dark">` (`midnight-report.html` is the report with it set).
2. **Build one data object first.** Every number, verdict, path and label the page shows comes from it, so two views can never disagree. Each number carries its source there: looked up (where, when), worked out (from what) or a guess (why).
3. **Copy the template.** Keep its style and script blocks as they are, replace the demo content, delete what you don't use. A page's own rules go in a second `<style>`. An older page gets the current blocks with `scripts/refresh-page.py <page or folder>`.
4. **Lay it out goldfish** (see [references/style.md](references/style.md)): the question small, the answer huge as you would say it out loud, the move, what the move needs, every other fact as a tile read at a glance (`.facts`), method and sources folded. Each fact once, and under every number a small line that says where it came from (`.from`).
5. **Show, don't tell.** Every point that can be a chart becomes a chart: range bars, stacked bars, treemaps, ranked lists, verdict cards, matrices with SVG icons, step paths. Networks use Cytoscape ([references/networks.md](references/networks.md)). Every flow, process, timeline, Gantt, sequence, state or architecture is drawn with the `diagram-design` skill (a dependency of this plugin), never by hand ([references/style.md](references/style.md#diagrams)).
6. **Iterations and choices.** One page per topic: a follow-up is a new round on top, and the older rounds stay below it in the list on the left, with every option they offered and the one picked; a new topic is a new page, linked both ways; choices get a decision page ([references/decisions-and-iterations.md](references/decisions-and-iterations.md)).
7. **File and index it.** Save it in the repo's `docs/` section (`docs/reports/`, `docs/design/`, `docs/decisions/`, or a section the repo already has) as `YYYY-MM-DD-topic.html`; run the index script on that section and the hub on `docs/` ([references/index.md](references/index.md)).
8. **Check it** ([references/checks.md](references/checks.md)): render at 1440px and 390px, click the interactive parts, confirm every view agrees, run the impeccable detector, no em dashes.
9. **Hand over** with markdown links that have a 🔗 label: the page, its index, and the hub when there is one. Serve the page first with `scripts/collect-answers.py` as a background command, once per page, and link only the URL it prints, copied exactly (a Tailscale address when Tailscale runs, so it opens on the phone too, else `http://127.0.0.1:<port>/`), never its file:// link next to it; what is not served gets its full file:// URL. The server opens one tab that reloads itself on every new round (without background commands: `python3 -m webbrowser -t "file://<abs path>"`; when one run writes or fixes several pages, open their index once, not every page).

## Musts

- Decision first: the answer and the next step are visible without scrolling.
- Goldfish short: one thing per page, 15 words max; the answer 15; each step 14; each section thesis 20; a report shows 150 words at most before anything is unfolded. If it needs more words it is not one thing yet. `check-report.mjs` enforces the caps.
- No hidden guesses: every number says in sight if it was looked up, worked out or guessed, a guess is orange, and the line under the answer says how many it rests on. Never call a number the user's own unless you read it in their data. `check-report.mjs` fails a number without a source.
- No vanity: a number stays only when it changes the reader's move. No stat strip by default, no counts of your own work, no drama, no filler.
- Minimal: a white page, ink text, one violet for what is picked, decided, recommended or first; amber and pink only for care and risk. No boxes in boxes, no gradients, no colored left borders, no labels above headings, no emoji or Unicode glyphs as icons.
- Each fact once: the One thing never repeats the answer, a decided question is not announced again, captions and dates fold away. Every control only when it is needed.
- One call to action: the button of a report, or Send on a decision page. Everything else is quieter.
- Tables sort; filters only where the reader will slice; wide tables scroll inside their panel on phones.
- One topic, one page: rounds, newest first, named by what they are about; a new topic is a new page. Anything the user must pick, approve or answer is a decision page: closed options side by side, always room for a note, served by `scripts/collect-answers.py` so the answers come straight back and are written into the page, which closes those questions (opened as a file: Copy results).
- Compact: one HTML file; libraries from a pinned CDN (`cdn.jsdelivr.net/npm/<pkg>@<x.y.z>`), never inlined; images as small downscaled data URIs or files next to the page. The one font (Instrument Sans) and Motion come from the same CDN; offline the page falls back to the system font and stays usable.
- Every page is in an index under one of the project's 4 to 8 themes (`report-theme`), says when it was made, by which model and at what effort, and the handover links the index too.
- Text never below 13px; contrast 4.5:1 for text; no em dashes anywhere.
- A report never restyles the product it shows: mockups and screenshots keep the product's own look inside the report's panels.

## References

| File | What's in it |
|---|---|
| [references/style.md](references/style.md) | Layout order, look, components, diagrams, tables |
| [references/networks.md](references/networks.md) | Cytoscape intro/relationship networks: layout, click behavior, mobile |
| [references/decisions-and-iterations.md](references/decisions-and-iterations.md) | Decision pages: questions, options, Send, rounds |
| [references/index.md](references/index.md) | Report index, design index, hub of indexes, metadata |
| [references/checks.md](references/checks.md) | Render and interaction checks, detector, consistency, known gotchas |
