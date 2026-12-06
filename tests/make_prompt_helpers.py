# tests/make_prompt_helpers.py
"""Shared code for the tools/make_prompt.py tests, tests/test_make_prompt_*.py (D29).

Not collected by pytest. Every run uses --root with a small fake repo in tmp_path, so
no test writes into the real repo. tools/ is not a package, so the tool is loaded from
its path, once, and every test file shares that module. Test files import the `repo`
fixture from here.
"""

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools" / "make_prompt.py"
SEP = "\n\n---\n\n"  # between the parts of prompt.md


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("make_prompt", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


make_prompt = load_tool()

# The parts of the fake CONTRACTS.md, as they should appear in prompt.md.
INTRO = "# Contracts\nIntro.\n\n---\n\nLabels."  # a --- inside the introduction stays
MODELS = "## models.py: shared types\nMODELS-BODY\n### Time"
HELPERS = "## tests/helpers.py: shared test builders\nHELPERS-BODY"
# None of these lines ends a section: only exactly "---" or a line starting "## " does.
CONTENT = "## content.py: loading data\nCONTENT-BODY\n----\n ---\n ## indented\n##tight\nCONTENT-END"
MAIN = "## `__main__.py`: wiring\nMAIN-BODY"
CLOCK = "## clock.py: dates\nCLOCK-BODY"

# Most sections are closed like the real ones (blank, ---, blank), but MAIN has no
# closing --- and runs into the next heading, and CLOCK runs to the end of the file.
CONTRACTS = (
    INTRO + SEP + MODELS + SEP + HELPERS + SEP + CONTENT + SEP + MAIN + "\n\n" + CLOCK + "\n\n\n"
)
HEADINGS = ["models.py: shared types", "tests/helpers.py: shared test builders",
            "content.py: loading data", "`__main__.py`: wiring", "clock.py: dates"]


def write(root: Path, rel: str, text: str) -> None:
    """Write UTF-8 text with CRLF line endings, as a Windows checkout has them."""
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.replace("\n", "\r\n").encode("utf-8"))


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A fake repo in tmp_path/repo, with tmp_path/outside.py just outside it."""
    root = tmp_path / "repo"
    write(root, "docs/PROJECT_BRIEF.md", "# Brief\nBRIEF-BODY\n")
    write(root, "docs/ARCHITECTURE.md", "# Architecture\nARCH-BODY\n")
    write(root, "docs/CONTRACTS.md", CONTRACTS)
    write(root, "outpost/__init__.py", "")
    write(root, "outpost/content.py", 'print("content")\n')
    (root / "data").mkdir()
    (root / "data" / "legacy.txt").write_bytes(b"caf\xe9\n")  # cp1252, not UTF-8
    write(tmp_path, "outside.py", "x = 1\n")
    return root


def run_ok(root: Path, *args: str) -> str:
    """Run the tool on a fake repo, check it worked, and return prompt.md as written."""
    assert make_prompt.main(["--root", str(root), *args]) == 0
    return (root / "prompt.md").read_bytes().decode("utf-8")


def run_error(root: Path, capsys: pytest.CaptureFixture[str], *args: str) -> str:
    """Run the tool expecting status 1 and an old prompt.md left as it was; return stderr."""
    write(root, "prompt.md", "OLD\n")
    capsys.readouterr()  # drop anything printed earlier in the test
    assert make_prompt.main(["--root", str(root), *args]) == 1
    assert (root / "prompt.md").read_bytes() == b"OLD\r\n"
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("error: ")
    return captured.err


def file_headings(text: str) -> list[str]:
    return re.findall(r"^### File: (.*)$", text, flags=re.MULTILINE)
