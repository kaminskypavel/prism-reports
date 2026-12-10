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

if [ "$mode" = "agy" ]; then
  python3 - "$root" "$rules" <<'PY' 2>/dev/null || printf '{}\n'
import json, pathlib, sys
root, rules = sys.argv[1], pathlib.Path(sys.argv[2])
text = rules.read_text(encoding="utf-8").replace("{{ROOT}}", root)
print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": text}}]}, ensure_ascii=False))
PY
  exit 0
fi

# The only substitution is the install root, so paths in the ruleset are real.
sed "s|{{ROOT}}|$root|g" "$rules"
