# Outpost: Project brief (read at the start of every AI session)

I'm building "Outpost", a text-based colony simulation in Python, one small module at a time. I'm not reading the code line by line. I paste what you give me into files, run the tests, and paste back the results, so correctness has to be proven by tests, not by your confidence. (From session 23, sessions run in Claude Code, which writes the files and runs the tests itself; CLAUDE.md in the repo root says how these rules apply there, D36.)

## How we work

1. I'll paste this brief, ARCHITECTURE.md, the `models.py` and `tests/helpers.py` sections of CONTRACTS.md, and the section for ONE module (plus the sections of any module it imports).
2. Write only that module and its tests. Don't touch other files, except where this session's contract change forces it: import lines and references to names this session moves, test data folders and fixtures, or the end-to-end saved result (see "Changing a contract" in ARCHITECTURE.md). Never change another module's behaviour or its tests' expectations, and list every other file you touched. If a contract is unclear, wrong or missing something, stop and tell me what to change in CONTRACTS.md. Don't guess silently.
3. Before the code, list in a few bullets any assumptions you made where the contract was silent.
4. Give complete files, not fragments. One code block per file, with the file path as a comment on the first line. JSON files can't hold comments, so for those put the path in the heading above the block instead. Use LF line endings, and don't match the old file's endings: Git normalises them.
5. Python 3.10+, standard library only (plus pytest), type hints, frozen dataclasses, no `print` or `input` outside `ui.py`, files under about 300 lines.
6. The tests must cover everything listed under "Tests must cover" for that module, plus the standard checks in ARCHITECTURE.md.
7. Tell me the exact command to run and what a passing result looks like.
8. If I paste back a failure, explain the cause first, then fix the code. Only change a test if the contract itself was wrong, and say so.
9. When the tests pass, give me a one-line summary for LOG.md and anything neighbouring modules need to know. For each point the contract was silent on, give me the text to put into this module's CONTRACTS.md section, saying which existing text it replaces, rather than a separate block to add at the end.
10. Before handing over, check that the tests catch deliberately broken versions of the code. Each broken version must fail on a test, not on import or a syntax error, and run with `python -B` (or with `__pycache__` cleared) so stale bytecode can't hide the change.

## This session

My setup: Python version 3.15.2, operating system Windows.

Build: `<module>.py` and `tests/test_<module>.py`

Contract: (pasted below)

## Checklist for me (the human)

Each session, in Claude Code (from session 23):
- [ ] In the project folder: `.venv\Scripts\Activate.ps1`, then `claude`
- [ ] Typed `Do notes/NN.txt`
- [ ] `git status` shows only the report and the files it lists, and nothing in `docs/` or `notes/`
- [ ] `python -m pytest` passes for the whole suite
- [ ] `git add -A`, then `git commit -m "session NN: <module>"`
- [ ] The report says yes: `/clear`, then the next note. It says no, or something looked wrong: take the report to the control chat

At the end of an item, in the control chat:
- [ ] Sent the reports from `reports/`
- [ ] Saved the docs and notes it sends back, and committed them

## When stuck

If Claude Code goes round in circles (the same failure after about three fixes), type `/exit` and take its last output, and the report if there is one, to the control chat. Long sessions drift, and a fresh session with the facts usually beats another patch.
