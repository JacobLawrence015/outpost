# Outpost: Project brief (paste at the start of every AI session)

I'm building "Outpost", a text-based colony simulation in Python, one small module at a time. I'm not reading the code line by line. I paste what you give me into files, run the tests, and paste back the results, so correctness has to be proven by tests, not by your confidence.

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

- [ ] New chat for each module
- [ ] Pasted (or built with `tools/make_prompt.py`): this brief, ARCHITECTURE.md, the `models.py` and `tests/helpers.py` sections, the module's section and those of modules it uses
- [ ] Each pasted section runs all the way to its closing `---`
- [ ] Every file the session may change, or must run, pasted whole
- [ ] Saved each file at the path the AI gave
- [ ] `python -m pytest` passes for the whole suite, not just the new tests
- [ ] `git commit`
- [ ] LOG.md updated (session row, roadmap tick, anything that strained)

## When stuck

If three rounds of fixes haven't made the tests pass, stop. Start a fresh chat and paste this brief, the contract, the current version of the file, and the full failing output. Long chats drift, and a fresh start with the facts usually beats a fourth patch.
