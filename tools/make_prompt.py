# tools/make_prompt.py
"""Build one session's prompt as prompt.md, so the human pastes one file.

Implements the CONTRACTS.md section "tools/make_prompt.py". It is a tool for the
human, not part of the game: it uses only the standard library, and nothing in
outpost/ imports it. Run it with -h to see the options.
"""

import argparse
import re
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT = "prompt.md"
CONTRACTS = "docs/CONTRACTS.md"
WHOLE_DOCS = ("docs/PROJECT_BRIEF.md", "docs/ARCHITECTURE.md")
ALWAYS_SECTIONS = ("models.py", "tests/helpers.py")
SEPARATOR = "\n\n---\n\n"


class PromptError(Exception):
    """A problem with the command or a file it names, reported without a traceback."""


@dataclass(frozen=True)
class Part:
    """One piece of the prompt."""

    label: str  # how the printed summary names it
    text: str  # as written to prompt.md, without a trailing newline


def read_text(root: Path, rel: str) -> str:
    """Read root/rel as UTF-8, dropping a leading BOM and turning CRLF and CR into LF."""
    path = root / rel
    try:
        if not path.is_file():
            raise PromptError(f"{rel}: no such file in {root}")
        return path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise PromptError(f"{rel}: not UTF-8 text") from None
    except OSError as error:  # no permission, locked by another program, ...
        raise PromptError(f"{rel}: can't be read ({error.strerror or error})") from None


def is_heading(line: str) -> bool:
    """A CONTRACTS.md section heading: a line starting with '## '."""
    return line.startswith("## ")


def split_contracts(contracts: str) -> tuple[str, list[tuple[str, str]]]:
    """Return CONTRACTS.md's introduction, then (heading text, section text) per heading.

    The introduction is "" when nothing but blank and '---' lines comes before the
    first heading.
    """
    lines = contracts.split("\n")
    starts = [i for i, line in enumerate(lines) if is_heading(line)]
    intro = lines[: starts[0] if starts else len(lines)]
    while intro and (intro[-1] == "---" or not intro[-1].strip()):
        intro.pop()  # the separator between parts stands in for the closing ---
    sections = []
    for start in starts:
        end = next(
            (i for i in range(start + 1, len(lines))
             if lines[i] == "---" or is_heading(lines[i])),
            len(lines),
        )
        sections.append((lines[start][3:].strip(), "\n".join(lines[start:end]).rstrip()))
    return "\n".join(intro).rstrip(), sections


def find_section(sections: Sequence[tuple[str, str]], name: str) -> tuple[str, str]:
    """Return the one section whose heading, backticks removed, starts with name in any case."""
    wanted = name.casefold()
    matches = [s for s in sections if s[0].replace("`", "").casefold().startswith(wanted)]
    if len(matches) == 1:
        return matches[0]
    if matches:
        problem, listed = f'{len(matches)} CONTRACTS.md headings start with "{name}":', matches
    else:
        problem = f'no CONTRACTS.md heading starts with "{name}". The headings are:'
        listed = list(sections)
    raise PromptError(problem + "".join(f"\n  {heading}" for heading, _ in listed))


def expand_files(root: Path, args: Sequence[str]) -> list[str]:
    """Return the root-relative paths (with /) that the -f arguments name, in order, each once."""
    found: list[str] = []
    for arg in args:
        pattern = arg.replace("\\", "/")
        if PureWindowsPath(pattern).anchor or ".." in PurePosixPath(pattern).parts:
            raise PromptError(f"-f {arg}: give a path inside the repo root, relative to it")
        if "*" in pattern:
            matches = sorted(
                p.relative_to(root).as_posix() for p in root.glob(pattern) if p.is_file()
            )
        elif (root / pattern).is_file():
            matches = [PurePosixPath(pattern).as_posix()]
        else:
            matches = []
        if not matches:
            raise PromptError(f"-f {arg}: matches no file in {root}")
        for rel in matches:
            if rel not in found:
                found.append(rel)
    return found


def fenced(rel: str, content: str) -> str:
    """Show a file under its heading, in a fence longer than any run of backticks in it."""
    longest = max((len(run) for run in re.findall("`+", content)), default=0)
    fence = "`" * max(3, longest + 1)
    body = content if content.endswith("\n") or not content else content + "\n"
    return f"### File: {rel}\n\n{fence}\n{body}{fence}"


def build_parts(
    root: Path, names: Sequence[str], file_args: Sequence[str], note: str
) -> list[Part]:
    """Read and check everything the prompt needs, in output order. Writes nothing."""
    parts = [Part(label=rel, text=read_text(root, rel).rstrip()) for rel in WHOLE_DOCS]
    intro, sections = split_contracts(read_text(root, CONTRACTS))
    if intro:
        parts.append(Part(label=f"{CONTRACTS} (introduction)", text=intro))
    chosen: list[tuple[str, str]] = []
    for name in (*ALWAYS_SECTIONS, *names):
        section = find_section(sections, name)
        if section not in chosen:
            chosen.append(section)
    parts += [Part(label=f"section: {heading}", text=text) for heading, text in chosen]
    for rel in expand_files(root, file_args):
        parts.append(Part(label=f"file: {rel}", text=fenced(rel, read_text(root, rel))))
    if note.strip():
        parts.append(Part(label="note", text=note.strip()))
    return parts


def build_parser() -> argparse.ArgumentParser:
    """The command line described in the contract."""
    parser = argparse.ArgumentParser(
        prog="make_prompt.py",
        description="Write prompt.md: the brief, the architecture, the CONTRACTS.md "
        "introduction, the models.py and tests/helpers.py sections, then the sections, "
        "files and note asked for.",
    )
    parser.add_argument(
        "-s", dest="sections", action="append", default=[], metavar="NAME",
        help="a CONTRACTS.md section: the one '## ' heading that starts with NAME, "
        "ignoring case and backticks (repeatable)",
    )
    parser.add_argument(
        "-f", dest="files", action="append", default=[], metavar="PATH",
        help="a file to include whole, relative to the root; a pattern with * is "
        "expanded (repeatable)",
    )
    note = parser.add_mutually_exclusive_group()
    note.add_argument("-n", dest="note", default="", metavar="TEXT",
                      help="the session's closing instruction")
    note.add_argument("--note-file", metavar="PATH",
                      help="a file holding the closing instruction, relative to the root")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT,
                        help="the repo root (default: the folder above tools/)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the tool. Returns 0 when prompt.md is written, 1 on an error (nothing written)."""
    args = build_parser().parse_args(argv)
    root = args.root.resolve()
    try:
        note = args.note if args.note_file is None else read_text(root, args.note_file)
        parts = build_parts(root, args.sections, args.files, note)
    except PromptError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    text = SEPARATOR.join(part.text for part in parts) + "\n"
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    output = root / OUTPUT
    output.write_bytes(text.encode("utf-8"))
    line_count = text.count("\n")
    print("Included:")
    for part in parts:
        print(f"  {part.label}")
    print(f"Wrote {output}: {line_count} lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
