#!/bin/sh
# prism-reports: SessionStart activation.
# Prints the always-on ruleset with this install's absolute paths. The full
# playbook stays in skills/prism-reports/SKILL.md and loads on demand.
# Pass --agy for Antigravity's SessionStart JSON contract (injectSteps).
# No dependencies beyond POSIX sh (and python3 for --agy JSON encoding).
set -u

mode="raw"
if [ "${1:-}" = "--agy" ]; then
  mode="agy"
fi

root="${PLUGIN_ROOT:-${CLAUDE_PLUGIN_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}}"
rules="$root/hooks/always.md"

if [ ! -f "$rules" ]; then
  [ "$mode" = "agy" ] && printf '{}\n'
  exit 0
fi

# Pages of this repo made by an earlier version: templates define --accent-tint, current pages carry the current report-prism tag.
now=$(sed -n 's/.*name="report-prism" content="\([^"]*\)".*/\1/p' "$root/templates/decision-page.html" 2>/dev/null | head -1)
docs="${CLAUDE_PROJECT_DIR:-$PWD}/docs" offer=""
if [ -n "$now" ] && [ -d "$docs" ] && [ ! -e "$docs/.prism-keep-old" ]; then
  old=$(find "$docs" -maxdepth 4 -name '*.html' ! -name index.html -exec grep -L "name=\"report-prism\" content=\"$now\"" {} + 2>/dev/null | tr '\n' '\0' | xargs -0 grep -lE -e '--accent-tint|name="report-prism"' /dev/null 2>/dev/null | wc -l | tr -d ' ')
  [ "$old" -gt 0 ] && offer="**This repo has $old pages in an older prism format.** The first time you work on a page here, offer the user in one question to rewrite them (all, the newest ones, or none). Yes: \`/prism-reports:fix-report\` on those pages. None: create \`docs/.prism-keep-old\`, so nobody asks again. Never rewrite them unasked."
fi

if [ "$mode" = "agy" ]; then
  python3 - "$root" "$rules" "$offer" <<'PY' 2>/dev/null || printf '{}\n'
import json, pathlib, sys
root, rules = sys.argv[1], pathlib.Path(sys.argv[2])
text = rules.read_text(encoding="utf-8").replace("{{ROOT}}", root) + (f"\n{sys.argv[3]}\n" if sys.argv[3] else "")
print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": text}}]}, ensure_ascii=False))
PY
  exit 0
fi

# The only substitution is the install root, so paths in the ruleset are real.
sed "s|{{ROOT}}|$root|g" "$rules"
[ -z "$offer" ] || printf '\n%s\n' "$offer"
