<p align="center"><img src="assets/banner.jpg" alt="prism-reports: colored noise goes into a glass prism and comes out as one clear white beam" width="100%"></p>

<h1 align="center">prism-reports</h1>

A Claude Code and Antigravity (`agy`) plugin. Everything an agent shows you becomes one minimal HTML page: the answer first, the next step second, the evidence below.

## Install

### Claude Code

```sh
claude plugin marketplace add cathrynlavery/diagram-design   # dependency: every diagram is drawn with it
claude plugin marketplace add kaminskypavel/prism-reports
claude plugin install prism-reports@prism-reports
```

### Antigravity (`agy`)

```sh
agy plugin install https://github.com/kaminskypavel/prism-reports
```

Or from a local checkout:

```sh
agy plugin install ./prism-reports
```

## What changes

A `SessionStart` hook loads these rules into every session:

- Anything you read to understand, compare, decide or approve is an HTML page. Files agents read stay markdown.
- Each page opens on its answer, large, with the question small above it and the one move the reader makes under it. White, one violet highlight, each fact once; the extra facts are small tiles, answer first, that open with a click. Under every number a small line says where it came from, and a guess is orange. A number stays only when it changes the move.
- Pages live in the repo's `docs/reports/`, `docs/design/` or `docs/decisions/`. Each folder gets an index and `docs/` gets an index of indexes: one coloured cover per theme with what is true now, the questions that wait for you as buttons, search, and one table of every page to sort, group and filter. `docs/covers.json` sets the order, line and picture of each cover.
- When you have to choose, approve or answer, you get a decision page: the question, the options side by side with their pictures, one click on a card. Add a note, paste a picture into it, go to the next question, Send (or Cmd+Enter all the way): the agent gets your answers, nothing to copy, the terminal shows them between two violet lines, and the same tab reloads with the next round (opened as a file: Copy results, paste back). The rounds stay in a list on the left with a picture, a name and what you decided; open one and you see what was asked, every option, and the one you picked. Your answers are written into the page, so it closes itself; once the work is committed the index shows Built, then Live. A new topic is a new page.
- Open a repo with pages from an older version and the agent offers, once, to rewrite them in the current format.
- Videos play on the page in a real player: jump back and forward, change speed, step one frame, full screen, copy the file's path.
- Every page says when it was made, by which model and at what effort.
- With Tailscale running, a served page's link opens on your phone too: it is shared on your tailnet while the page waits, for your own Tailscale user only. Without Tailscale it stays on 127.0.0.1. The files the page links to, the index and the hub open there too; nothing else in the repo is served, and no other website can read the page or answer for you.
- Every flow, timeline or architecture is drawn with [diagram-design](https://github.com/cathrynlavery/diagram-design) in the page's colors. Hover or tap any step for what it does and why.
- Every page is rendered at desktop and phone width and checked before you see it.

## Files

| Path | What |
|---|---|
| `hooks/always.md` | The rules loaded every session |
| `skills/prism-reports/` | The full playbook, loaded when a page is built |
| `skills/fix-report/` | `/prism-reports:fix-report`: brings an older page up to the current rules in place |
| `skills/prune/` | `/prism-reports:prune`: review, refresh and squash a page with many rounds down to its current answers (fix-report with `prune`) |
| `templates/` | `daylight-report.html`, `midnight-report.html`, `decision-page.html` |
| `scripts/reports-index.py` | Builds the indexes |
| `scripts/check-report.mjs` | Renders a page at 1440px and 390px |
| `scripts/refresh-page.py` | Gives older pages the current look, content untouched |

MIT
