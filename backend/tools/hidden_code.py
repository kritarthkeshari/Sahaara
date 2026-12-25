"""Finds code that was put where nobody reads it.

    python backend/tools/hidden_code.py [folder]      exit code 1 if there is any

Config files and package scripts run on every developer's computer and in every build, and
hardly anyone reads their changes, so that is where someone would hide code. This looks for
the usual ways of hiding it, in every file of the repo that can run. CI does it on each push.
It needs nothing but Python.
"""

import json
import os
import re
import sys
from collections.abc import Iterator
from pathlib import Path

# "" is for files without an ending: Dockerfile, .gitignore, .npmrc.
CAN_RUN = {".py", ".mako", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".html", ".svg", ".css",
           ".json", ".yml", ".yaml", ".toml", ".ini", ".sh", ""}
# Installed or built by tools, or data that no program runs.
SKIP_FOLDERS = {".git", ".venv", ".vite", ".ruff_cache", ".pytest_cache", "__pycache__",
                "node_modules", "dist", "static", "datasets", "results", "uploads", "backups"}
SKIP_FILES = {"package-lock.json", ".env"}

LONGEST_LINE = 500  # the longest one we wrote has fewer than 300 characters

SIGNS = [
    ("code far off to the right, where an editor doesn't show it",
     re.compile(r"[ \t]{100,}\S")),
    ("characters that make a line look different from what it does",
     re.compile("[\u202a-\u202e\u2066-\u2069\u200b]")),
    ("text that is run as code", re.compile(r"(?<![.\w])(?:eval|exec|Function)\s*\(")),
    # "[_]" is an underscore, written so that this file doesn't find itself.
    ("another program started, or text unpacked",
     re.compile(r"child[_]process|\batob\s*\(|\bb64decode\s*\(")),
]
# npm runs scripts with these names by itself, as soon as someone installs the packages.
RUNS_ON_INSTALL = {"preinstall", "install", "postinstall", "prepare", "prepublish"}


def signs_in(text: str) -> Iterator[tuple[int, str]]:
    """The line number and what is odd about it."""
    for number, line in enumerate(text.splitlines(), 1):
        if len(line) > LONGEST_LINE:
            yield number, f"a line of {len(line)} characters"
        for what, pattern in SIGNS:
            if pattern.search(line):
                yield number, what


def files(folder: Path) -> Iterator[Path]:
    for here, folders, names in os.walk(folder):
        folders[:] = sorted(set(folders) - SKIP_FOLDERS)
        for name in sorted(set(names) - SKIP_FILES):
            if Path(name).suffix in CAN_RUN:
                yield Path(here, name)


def check(folder: Path) -> list[str]:
    """Everything odd in this repo, one line each. It names the place, not the code."""
    found = []
    for path in files(folder):
        text = path.read_text(encoding="utf-8", errors="replace")
        name = path.relative_to(folder).as_posix()
        found += [f"{name}:{number}: {what}" for number, what in signs_in(text)]
        if path.name == "package.json":
            scripts = RUNS_ON_INSTALL & json.loads(text).get("scripts", {}).keys()
            found += [f"{name}: the script '{script}' runs on every install"
                      for script in sorted(scripts)]

    ignored = folder / ".gitignore"
    if not ignored.exists() or ".env" not in ignored.read_text(encoding="utf-8").splitlines():
        found.append(".gitignore: .env, the file with the secrets, is no longer ignored")
    return found


def main() -> int:
    found = check(Path(sys.argv[1] if len(sys.argv) > 1 else "."))
    print("\n".join(found) or "no hidden code found")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
