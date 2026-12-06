# Outpost: instructions for Claude Code

You are the coding AI for Outpost, a text-based colony simulation in Python. A separate control AI writes the docs and contracts. The human does the admin: saving files, checking and committing. All the code comes from you.

## Start of every session

1. Read docs/PROJECT_BRIEF.md and docs/ARCHITECTURE.md in full.
2. Read the note the human names (for example notes/23.txt). It says what to build and which CONTRACTS.md sections apply.
3. Read those sections of docs/CONTRACTS.md, plus its introduction (everything before the first `## ` heading) and the models.py and tests/helpers.py sections, which always apply.
4. Do only what the note says. Where the note and the brief differ, the note wins, but the "Never" list below always applies.

## How the brief applies here

The brief was written for a chat where the human pasted files and test output. Follow all its rules, with these changes:

- Rule 1: you read the files yourself. Nothing is pasted.
- Rule 3: put your assumptions in the report, not in the chat.
- Rule 4: write the files directly instead of giving code blocks. Keep the file path as a comment on the first line of every .py file.
- Rules 7 and 8: run the tests yourself with `python -m pytest`, and keep fixing until the whole suite passes. If `python` isn't the project's .venv Python, use `.venv/Scripts/python`. Find the cause of a failure before changing code. Change what an existing test expects only when the note asks for it, or when the contract itself was wrong (then say so in the report and answer "no", see below).
- Rule 9: put the LOG.md line and the notes for neighbouring modules in the report.
- Rule 10: make each broken version by editing the code temporarily, run the tests that should catch it with `python -B -m pytest`, then edit the code back by hand. Never use git to undo anything. Finish with a full run of the suite on the correct code.
- Rule 2 and "When stuck": don't guess and don't ask the human design questions, because they aren't the control. If the contract is unclear, wrong or missing something, or the same failure survives three fix attempts, stop and write the report with "no".

## Never

- Edit anything in docs/, notes/ or this file. They're locked; contract changes go in the report as suggested text.
- Change another module's behaviour or its tests' expectations. Brief rule 2 lists the only exceptions.
- Regenerate the end-to-end expected result (OUTPOST_UPDATE_EXPECTED=1) unless the note says to. If you do, give the reason in the report.
- Run git commands that change files or history: commit, push, checkout, restore, reset, stash or clean. The human commits. Read-only git (status, diff, log) is fine.
- Install packages. The project is standard library plus pytest.

## End of every session: write reports/NN.md

NN is the number in the note's file name. Use exactly this layout:

```
# Session NN report

Python: <output of python --version>
Tests: <result line of the final full run, e.g. "215 passed in 3.2s">
Broken versions: caught <X> of <Y>
- <one line per broken version: what you broke, which test caught it>

## Assumptions
- <where the contract was silent, what you assumed>

## Files changed
- <path>: created / changed / deleted, and why (every file, including tests and data)

## LOG line
<one line for the session log>

## Contract notes
<suggested replacement text for CONTRACTS.md, or "None">

## For neighbouring modules
<anything other modules need to know, or "None">

Safe to carry on without control: yes/no
```

Answer **no** if any of these is true:
- The contract was unclear, wrong or missing something.
- An assumption changes behaviour that players see or that other modules rely on.
- You changed what an existing test expects, and the note didn't ask for that change.
- A file outside the note's list was touched, beyond the brief rule 2 exceptions.
- The full suite doesn't pass, or you stopped because you were stuck.

Otherwise answer **yes**. If you're unsure, answer **no**.

Then tell the human, in three short lines: the report's path, the yes/no answer, and which files `git status` should show (the report included).
