#!/usr/bin/env python3
"""UserPromptSubmit: when a served page's answers come in (a background command finished), show them to the user at once, without waiting for the agent.
They stand out in the terminal: each pick and note on its own line, between two violet rules. Reads the output of any version of collect-answers.py:
a session may keep serving with the one it started with."""
import json
import pathlib
import re
import sys


def framed(text):
    out = []
    for line in text.split("\n"):
        m = re.match(r"(\d+\. (?:.*?\?|.*?)): (.*)", line)
        if m:
            a, _, note = m[2].partition(". Note: ")
            out += ["", m[1], *(f"   {'⬜' if x == 'no answer' or '[not picked' in x else '✅'} {x}" for x in re.split(r", (?=\w{1,3} \()", a))]
        elif line.startswith("General note: "):
            note = line.removeprefix("General note: ")
            out += ["", "General note"]
        else:
            out.append(line)
            continue
        out += [f"   {' ' if i else '💬'}{' ' * (i > 0)} {x}" for i, x in enumerate(note.split(" / ")) if x]  # " / " was a new line in the note
    return "\n".join(["🟪" * 4 + " YOUR ANSWERS " + "🟪" * 13, "", *out, "", "🟪" * 24])


for f in re.findall(r"<output-file>(.+?)</output-file>", json.load(sys.stdin).get("prompt", "")):
    try:
        sent = re.search(r'^Answers from ".*?(?=\n*^(?:🟪|First show|The picks are now|Could not write)|\s*\Z)', pathlib.Path(f).read_text(encoding="utf-8"), re.S | re.M)
    except (OSError, ValueError):
        continue
    if sent:
        print(json.dumps({"systemMessage": f"\n\n{framed(sent[0])}\n", "hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
            "additionalContext": f"prism-reports already showed the user the answers from {f}: read them there, do not repeat them in chat."}}))
        break
