#!/usr/bin/env python3
"""UserPromptSubmit: when a served page's answers come in (a background command finished), show the user the framed block at once, without waiting for the agent."""
import json
import pathlib
import re
import sys

for f in re.findall(r"<output-file>(.+?)</output-file>", json.load(sys.stdin).get("prompt", "")):
    try:
        block = re.search(r"^🟪.*^🟪+$", pathlib.Path(f).read_text(encoding="utf-8"), re.S | re.M)
    except (OSError, ValueError):
        continue
    if block:
        print(json.dumps({"systemMessage": f"\n\n{block[0]}\n", "hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
            "additionalContext": f"prism-reports already showed the user the framed answers from {f}: read them there, do not repeat them in chat."}}))
        break
