"""
Check the relative links and anchors in the repository's Markdown files.

For every link that is not an external URL, the target file or folder must exist.
A link with a fragment (#...) to a Markdown file must name a heading or an explicit
anchor in that file; heading anchors follow GitHub's rules. Code blocks and inline
code are ignored. Run from anywhere:

    python docs/scripts/check_links.py

Exits with status 1 and lists the problems if there are any. Uses only the standard
library.
"""
import re
import subprocess
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]

FENCE = re.compile(r"^\s{0,3}(```|~~~)")
INLINE_CODE = re.compile(r"(`+)(.+?)\1")
# [text](target) and ![alt](target); the target may be wrapped in <...>
INLINE_LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*(<[^>]*>|[^)\s]+)(?:\s+\"[^\"]*\")?\s*\)")
REFERENCE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*(<[^>]*>|\S+)")
HTML_LINK = re.compile(r"<(?:a|img)\b[^>]*?\b(?:href|src)=\"([^\"]+)\"", re.IGNORECASE)
HTML_ANCHOR = re.compile(r"<[a-z][^>]*?\b(?:name|id)=\"([^\"]+)\"", re.IGNORECASE)
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
EXTERNAL = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


def markdown_files() -> list:
    """Tracked Markdown files, so that build output and dependencies are left out."""
    result = subprocess.run(
        ["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return [ROOT / line for line in result.stdout.splitlines() if line]


def prose_lines(path: Path):
    """Yield (line number, text) for lines outside fenced code blocks."""
    fence = None
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        match = FENCE.match(line)
        if match:
            if fence is None:
                fence = match.group(1)
            elif line.strip().startswith(fence):
                fence = None
            continue
        if fence is None:
            yield number, line


def slug(heading: str) -> str:
    """The anchor GitHub generates for a heading text."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", heading)  # links and images: keep the text
    text = re.sub(r"<[^>]+>", "", text)  # inline HTML
    text = text.replace("`", "").replace("*", "")
    kept = []
    for char in text.lower():
        if char.isalnum() or char in " -_" or unicodedata.category(char).startswith("M"):
            kept.append(char)
    return "".join(kept).replace(" ", "-")


@lru_cache(maxsize=None)
def anchors(path: Path) -> frozenset:
    """Heading anchors (with GitHub's -1, -2 suffixes for repeats) and explicit anchors."""
    found = set()
    seen = {}
    for _, line in prose_lines(path):
        for name in HTML_ANCHOR.findall(line):
            found.add(name)
        match = HEADING.match(line)
        if match:
            base = slug(match.group(2))
            count = seen.get(base, 0)
            seen[base] = count + 1
            found.add(base if count == 0 else f"{base}-{count}")
    return frozenset(found)


def targets(line: str):
    """Link targets in one line of prose."""
    line = INLINE_CODE.sub("", line)
    for match in INLINE_LINK.finditer(line):
        yield match.group(1)
    match = REFERENCE.match(line)
    if match:
        yield match.group(1)
    yield from HTML_LINK.findall(line)


def check(path: Path) -> list:
    problems = []
    relative = path.relative_to(ROOT)
    for number, line in prose_lines(path):
        for raw in targets(line):
            target = raw[1:-1] if raw.startswith("<") and raw.endswith(">") else raw
            if not target or EXTERNAL.match(target):
                continue
            file_part, _, fragment = target.partition("#")
            file_part = unquote(file_part)
            destination = path if not file_part else (path.parent / file_part).resolve()
            if not destination.exists():
                problems.append(f"{relative}:{number}: missing target {target}")
                continue
            if fragment and destination.suffix.lower() == ".md":
                if unquote(fragment) not in anchors(destination):
                    problems.append(f"{relative}:{number}: no anchor #{fragment} in {file_part or relative}")
    return problems


def main() -> int:
    files = markdown_files()
    problems = [problem for path in files for problem in check(path)]
    for problem in problems:
        print(problem)
    print(f"{len(files)} Markdown files checked, {len(problems)} problems.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
