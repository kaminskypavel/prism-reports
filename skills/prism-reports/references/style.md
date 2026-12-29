# Style: layout, look, components

## Layout: goldfish

What the reader needs to move, and nothing that only shows work was done. It reads from top to bottom, and each fact is there once.

1. **Header**: the question small (`h1`), then the answer huge, the way you would say it out loud (`.lede`, 15 words max): "Yes, once Dana confirms two terms."
2. **One thing** (`.cta` > `p.one`): the single move, 15 words max, one per report. A link is a button: `<p class="one"><a class="go" href="...">Send Dana the contract</a></p>`. Anything else is the framed block: `p.one-h` "One thing", then the words in `<mark>`, and 0-3 steps (`ol.next`, 14 words max each) only when the move has steps. Pick it by what changes the reader's next move: a pending question beats a status, a blocker beats a win. A pick is a button to the decision page. It never says the answer again; when nothing is left to do, leave it out of a decided round.
3. **What the move needs**: one to three short sections with a plain h2 and a `ul.list`, one plain line per item. One picture or chart may stay open when it is the answer (`figure` with a caption that says what it shows).
4. **Everything else, at a glance** (`.facts`): one tile per fact, its answer in bold (5 words max) over the small question it answers. The user reads the tiles in seconds and opens none of them, so the finding is on the tile and the proof (lines, table, chart) inside. Six tiles or so, what matters most first; more means some are not worth a tile. What could change the move or the pick is not a tile: it stays open above, in a line or two.

   ```html
   <div class="facts"><p>Good to know</p>
     <details><summary><b>Never tested</b> Would anyone pay $99?</summary><ul class="list">...</ul></details>
     <details><summary><b>Slower or pricier</b> Other ways to find shops?</summary><table>...</table></details>
   </div>
   <details><summary>Method and sources</summary>...</details>
   ```

   Method, sources, runs and notes share the one plain `<details>` after the tiles. Never `open`, never a list of bare titles ("How it works", "Risks").
5. **Where a number comes from** (`.from`): a small line right under every number and every claim the answer rests on, 14 words max, always in sight. It does not count in the 150 words.

   ```html
   <p class="lede">Yes. Sundays should leave about $1,750 a month.</p>
   <p class="from">Worked out from the four numbers below. <b class="guess">One is a guess.</b></p>
   <ul class="list">
     <li><b>90 customers</b> each Sunday <span class="from"><b class="guess">Guess</b>, between Monday's 60 and Saturday's 120</span></li>
     <li><b>$380</b> for staff <span class="from"><b>Worked out</b>, two people, 8 hours, last month's pay slips</span></li>
     <li><b>$14</b> from each customer <span class="from"><a href="till.csv">Till export</a>, October to December</span></li>
   </ul>
   ```

   Three kinds: a named source with its date or range (looked up), `Worked out` (calculated from looked-up numbers), `Guess` (assumed, in orange). A calculation that uses a guess says so. Not sure which one it is: a guess. Guesses first in their list. On a tile it goes inside the `summary`; in a table under the value in its cell, never in a last column that a phone scrolls away; one source for a whole table or chart is one line under it. How a source was read (query, files, limits) stays in "Method and sources".
6. **The last line** (`.sub`): links to related pages. The script adds date, model and effort from the head.

A report shows 150 words at most before anything is unfolded (charts, tables and panels do not count); `body.short` keeps it in one narrow column. A page whose answer is a table or a diagram drops `short` and shows that one thing wide.

A decision page has its own order: [decisions-and-iterations.md](decisions-and-iterations.md).

**Voice**: plain and short, like telling a colleague. Cut drama, slogans, praise, recaps, and any sentence the reader could not act on. A number stays only when it changes the move ("2 terms to confirm"), so no counts of files read, tests run, pages scanned or hours saved.

## Look

- White page and surfaces, ink `#0D0E10`, muted `#5D6068`, hairlines `#E3E3E6`, soft fills `#F6F6F7`. One highlight, violet `#6A48F2` with its tints (`--accent`, `--accent-tint`, `--good`, `--good-tint`, `--mark`): what is picked, decided, recommended or first. Nothing else is violet.
- Type leads the eye: the answer 42px, a decided answer or an open question 32px, a section title 26px, option names 20 to 21px, all weight 600 with tight tracking; the question above an answer 18 to 19px and grey; text 16px, captions and meta 13 to 14px grey. Instrument Sans from the pinned CDN. Nothing below 13px.
- Amber (`--warn`) and pink (`--bad`) with their tints only for care and risk; a guess is amber. Chart series `--c1` to `--c7`, dark enough for white labels.
- Space and type make the structure: no card around a section, no box in a box. Radius 10 to 16. No shadows.
- Dark (opt-in only): `<html class="dark">` swaps the same variables.
- Photos are downscaled and saved once in a folder next to the page (`<page-name>/<photo>.webp`), referenced by relative path; never embed the same photo as a data URI in several places.
- Never: gradient tiles, rainbow rows, white text on light or mid-tone fills, colored left borders, decorative shadows, emoji or Unicode ✓ ✕ as icons, labels above headings.

## Components (all in the report template)

- `.lede`, `.cta` with `.one` and `a.go` (the move as a button) or `.one-h` + `<mark>` (the framed One thing), `ol.next`, `ul.list`, `figure`, `.facts` (tiles for the extra facts), `.from` with `b.guess` (where a number comes from), `details`, `nav.toc` (section links, only on a long report). `.stats` / `.stat`: number cards, rare.
- `.chip` with `.good` `.warn` `.bad` (`.plain` drops the dot): status in a table cell; next to an h2 it is the verdict, set large.
- `.who`: avatar (photo or initials) + name + role, for people in cards and table cells.
- `.cols` (2-up), `.panel`, `.ph` chart title, `.cap` caption, `.note` soft callout.
- Charts: `.rb` range/value bars, `.on` for the one that matters (independent values on one scale only; bars that follow each other in time or add up to a total are a diagram-design Gantt or waterfall), `.stack` stacked bar, `.tm` treemap, `.grid` verdict cards (`.good` `.warn` `.bad` `.dead`), `.path` + `.step` only for a 2 to 4 step people chain, `.nums` cards.
- `.mx` verdict matrix with `.ic` SVG icons (check, cross, question in the template demo). Before any matrix, one line saying what the columns mean; empty cells where "no" is not news.
- People to act on first: 3-5 cards. Everyone else: a table.
- Every link that leaves the page opens in a new tab so the reader keeps the report; the template script sets `target="_blank"` on every non-`#` link, so don't fight it. In-page jumps stay put.
- Motion is in the templates and only moves what is already on screen; never hide content waiting for an animation.
- Every repo, project, plugin or app named in a page is a link (GitHub URL, site, or file:// for a local repo), in body text, cards, tables and the appendix, not only in a sources list.
- **Video**: `<video controls playsinline preload="metadata" poster="clip.jpg" src="clip.mp4">`, on the page or inside its option card, never only a link to the file. The template script turns it into a player (Plyr from the pinned CDN): back and forward 5 seconds, speed 0.25 to 2, picture in picture, full screen (or a double click), and Copy path for the file's place on the disk; on the keyboard Space, arrows, comma and dot for one frame, L loop. Playing it never picks the card. Offline the browser's own controls stay. A short silent loop is `<video autoplay muted loop playsinline>`, no player. No width or height styles needed.
- Every local file a page names (a render, video, image, export, doc) is a plain `<a>` link: href relative to the page (`renders/promo.mp4`), and the link is the label the reader already sees ("Full quality", "Small file for sending"), not an extra line with the file name under it, so right-click > Copy Link works on the label itself. Size or format as muted text after it. Use the template's `a.file-link`. Example: `<a class="file-link" href="renders/promo.mp4">Full quality</a> <span class="cap">49 MB</span>`. Never a path in a code box, never Path/Link rows, never Copy buttons for files. Absolute paths appear nowhere on the page; the link already carries them.

## Diagrams

- Every flow, process, timeline, Gantt, sequence, state, tree or architecture is made with the `diagram-design` skill: pick the type there and follow its type reference and layout rules. Never hand-roll step pills or ad-hoc SVG.
- One dataset, one view: never show the same data as a diagram and again as bars, a list or a table. The diagram's `data-tip` carries the detail.
- One question, one chart: what happened (a measured run) and what would happen (a projection, a what-if) are separate charts, never merged into one to share an axis. When both are about time, draw both as Gantts on the same seconds scale (same start, same width per second) so they compare at a glance.
- Embed its SVG inline in a `.panel` of the page, not as a separate file. The page is the skin: do not run diagram-design's onboarding or edit its `style-guide.md`; map its roles to the page's CSS variables so the diagram follows light and dark alike.

  | diagram-design role | Page variable |
  |---|---|
  | `paper`, `paper-2` | `var(--surface)`, `var(--soft)` |
  | `ink`, `ink-strong` | `var(--ink)` |
  | `muted`, `soft` | `var(--mute)` |
  | `rule`, `rule-solid` | `var(--line)`, `var(--faint)` |
  | `accent`, `accent-tint`, `link` | `var(--accent)`, `var(--accent-tint)`, `var(--accent)` |
  | `series-1` to `series-5` | `var(--c1)` to `var(--c5)` |
  | font | `var(--font)` |

- **Hover help**: every step, node, bar and row worth explaining carries `data-tip`, two lines: `What: <what happens>` and `Why: <why it is there>` (newline as `&#10;`). The template script opens it on hover, keyboard focus or tap, inside SVG too. Put it on the node's `<g>`, not on its text.

## Tables

- Every `<table>` gets click-to-sort headers (keyboard too) and a horizontal scroller on narrow screens; tables with 4+ columns get a minimum width so they scroll instead of crushing cells.
- `data-filter` on a `<table>` adds a filter box, a Clear button and a row count; use it only when the table has about 15+ rows or the reader will slice it. `<th data-facet>` marks the columns worth a dropdown (low-cardinality clean values like status or tier, never free text). The dropdown keeps the column name in the selected value.
- `data-sort` on a cell gives the sort value when the text won't sort right ("2013-16", "now"). `<table data-plain>` opts out of sorting.
