# Where pages live, indexes, hub

## Location

Every page goes in the current repository's `docs/` folder, in the section that fits:

| Section | What goes there | Index title |
|---|---|---|
| `docs/reports/` | reports, research, dashboards, comparisons, status recaps | default |
| `docs/design/` | design reviews, mockups, prototypes, decision pages that pick a design | `--title Designs --fixed` |
| `docs/decisions/` | decision pages for anything else: names, vendors, plans, approaches | `--title Decisions --fixed` |

- Reuse a section the repo already has (`docs/wireframes/`, `docs/marketing/`, `docs/research/`) instead of inventing a new one; add a new section only when nothing fits.
- Name files `YYYY-MM-DD-topic.html` (the date the page was first made; later rounds update the same file, latest on top).
- Outside a git repo, ask once where to put it; never scatter pages on the Desktop or in temp folders.
- Assets a page needs (screenshots, photos) go next to it in a folder named after the page, or inline as small data URIs.

## Indexes

Every folder of HTML pages has an `index.html`: one coloured cover per theme, search on top. A cover shows what is true now in that theme, a real picture from its pages, and a white button for every question that still waits for the user (the last 7 days; older ones fold under "Old questions, maybe answered"). A cover opens its theme: the newest answer of each topic. Under the covers (and under a theme) sits one table of every page: search, sort by any column, group (theme by default, topic, state, month, none), filter by theme and state. Each group shows its newest five until the reader asks for more. The search on top looks everywhere and takes the covers away. Every page has a back link to it at the top. The handover always links the index too.

Each page says where it belongs in its head:

| Meta | What | Example |
|---|---|---|
| `report-theme` | the cover it sits under; 4 to 8 per project, reuse them | `Client wizard` |
| `report-topic` | one thread; its newest page speaks for it | `Upload button` |
| `report-now` | what is true now, 9 words at most; drop the tag when nothing is settled | `Every document has its own upload button` |
| `report-date` | `YYYY-MM-DD HH:MM`, when it was made | `2026-12-22 10:00` |
| `report-cover` | optional: its picture, a path from the page; add `data-cutout` for one without a background. Default: the page's first local picture | `page-name/shot.jpg` |
| `report-model`, `report-effort` | who wrote this round: the model's name and its effort level (`echo $CLAUDE_EFFORT`); shown at the end of the page with the date | `Opus 5.6`, `medium` |
| `report-prism` | the page format, already in the template; an older or missing one makes the index script and the session start offer a rewrite (`docs/.prism-keep-old` turns the offer off) | `0.5.0` |
| `report-commit` | the commit that built it, once there is one | `8157d21f` |

- `covers.json` in the docs folder (beside the hub, or beside a lone index) decides how the covers look: `{"Client wizard": {"line": "The first two steps are live", "cover": "covers/client-wizard.webp", "cutout": true}}`. Its order is the order and the colours; `line` is what is true now in the whole theme (9 words at most); `cover` is a path from that folder. Write it when a project has 3 or more themes, and update a theme's `line` when a round changes it. Without it a cover borrows the newest page's line and first picture, which is seldom the right one.
- Pick each cover picture by eye: one readable part of a real screen (crop it, about 2.3:1 or 1.2:1, 700px wide or more), or a character without a background (`cutout`). No blacked-out areas, no test banners, no text cut in half. A theme without a good picture stays plain.
- Without `report-date` the script takes the `YYYY-MM-DD-` name prefix plus the file creation time and writes it back. Without any theme in the folder, topics are the covers (up to 8); in a folder that has themes, a page without one lands under "Everything else". The script prints the themes in use and the pages that lack one.
- **State** comes from the page and from git, never from a sentence someone has to keep up to date: Open (the newest round has a question without an answer), Decided (the picks were sent, or a decision page has no question left), Built (git has the named commit), Live (that commit is on the default branch; it does not check the site). Never write "waiting for your push" in a page.
- An older folder gets its themes in one go: `--themes themes.json` with `{"<file>": "<theme>"}` (`--topics` works the same way).
- After writing or moving any page: `python3 <plugin>/scripts/reports-index.py <reports-dir>`. It rebuilds `index.html` and adds the back link to any page without one. Safe to rerun.
- Design folders (mockups, prototypes, design rounds, decision pages): `python3 <plugin>/scripts/reports-index.py <design-dir> --title Designs --fixed`. `--fixed` pins the back link to the bottom-left corner so a mockup's own header stays untouched. Pages built from a prism template ignore it: they have their own back arrow, and the script only sets where it goes.
- Never mark a page the user opens `report-index: skip`; every human-facing page (galleries, viewers, storyboards, listening pages) must be reachable from an index and the hub. Only fragments embedded in another page get `<meta name="report-index" content="skip">`.
- A page that has to live deeper than the index reaches (a tool's own output folder) gets a dated redirect stub in the section folder, so the index lists it.
- **Index of indexes**: a docs folder with two or more indexes (reports, designs, wireframes, marketing...) gets a hub: `python3 <plugin>/scripts/reports-index.py <docs-dir> --hub`. It writes `<docs-dir>/index.html` with the same covers over every page of every index up to 3 levels down (`--title "Project"` names it once; it keeps the name). A theme has one colour in the hub and in every index below it. From then on every normal run below the hub adds an "All docs" link and refreshes the hub, so a new index shows up on its own.
- Handover: the page, its index, and the hub when the project has one, each as `[🔗 Name](file:///absolute/path)` on its own line. A served page gets the URL the server prints, copied exactly (a Tailscale address when Tailscale runs, so it opens on the phone too, else `http://127.0.0.1:<port>/`), instead of the file link, never both.
