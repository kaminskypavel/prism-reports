# prism-reports

Minimal, decision-first HTML reports, dashboards and decision pages. Full playbook: [`skills/prism-reports/SKILL.md`](skills/prism-reports/SKILL.md). The always-on ruleset a session gets at start: [`hooks/always.md`](hooks/always.md).

Short version:

0. Everything human-facing is an HTML page, asked for or not; agent-facing files (plans agents execute, memory, CLAUDE.md, skills, READMEs) stay markdown.
1. Every page starts from a template in [`templates/`](templates/): `daylight-report.html` to read, `decision-page.html` whenever the user must pick, approve or answer. Dark only when asked: `<html class="dark">`; `midnight-report.html` is the report with it set, so change both together (the test compares them).
2. Goldfish, each fact once: the question small, the answer huge in 15 words max, the One thing under it (the single move, 15 words max, a button when it is a link), then what the move needs, every other fact as a tile read at a glance (`.facts`), method and sources folded. Under every number a small line says where it came from (`.from`): a source, worked out, or a guess in orange. A number stays only when it changes the move.
3. One topic, one page: a follow-up is a new round on top (`nav.rounds` + `div.round`), listed on the left with a picture, a 2 to 4 word name and what was decided. Older rounds keep every option they offered, the picked ones marked. A new topic is a new page, linked both ways. Send writes the picks into the page, so answered questions close themselves.
4. Pages live in the repo's `docs/` folder by section (`docs/reports/`, `docs/design/`, `docs/decisions/`). Every folder of pages gets an index with one coloured cover per `report-theme` (`scripts/reports-index.py`), and a docs folder with several indexes gets an index of indexes (`--hub`). The handover links the page, its index and the hub.
5. Check before handover: render at 1440px and 390px (`scripts/check-report.mjs`), click the interactive parts, make every view agree, no em dashes. Compact: libraries from a pinned CDN, never inlined.

Developing this repo: `sh tests/activate.test.sh`, and `node tests/pages.test.mjs` from a folder where Playwright resolves; enable the version guard once with `git config core.hooksPath .githooks`.

A change that older pages must be rewritten for bumps `report-prism` in all three templates; sessions in repos with older pages then offer the rewrite. Everything else reaches finished pages with `scripts/refresh-page.py` (style and scripts only, content untouched).

Release flow: commit, push to `main` (the pre-push hook bumps both `.claude-plugin/plugin.json` and `.antigravity-plugin/plugin.json` when plugin content changed and asks you to push again). Installs come from GitHub with auto-update; to load a change right away in Claude Code: `claude plugin marketplace update prism-reports && claude plugin update prism-reports@prism-reports`, or in Antigravity: `agy plugin install https://github.com/kaminskypavel/prism-reports` (or `agy plugin install .` locally), then start a new session. Never edit the installed copy under `~/.claude/plugins` or `~/.gemini/config/plugins`, or keep copies in `~/.claude`.
