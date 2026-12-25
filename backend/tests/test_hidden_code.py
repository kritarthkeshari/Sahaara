"""The search for hidden code (tools/hidden_code.py), which CI runs on every push.

The samples are put together from pieces, or this file would be found itself.
"""

import json
import sys
from pathlib import Path

import pytest

from tools import hidden_code

RUN_TEXT = "new " + "Function" + "(code)()"


@pytest.fixture
def repo(tmp_path):
    (tmp_path / ".gitignore").write_text("# secrets\n.env\n", encoding="utf-8")
    (tmp_path / "vite.config.ts").write_text("export default {\n  port: 5173,\n};\n",
                                             encoding="utf-8")
    return tmp_path


def add(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_an_ordinary_repo_is_fine(repo):
    add(repo, "src/a.ts", "const found = /a/.exec(text);\n" + " " * 20 + "indented();\n")
    add(repo, "src/hindi.py", 'text = "दवाई ले ली"\n')

    assert hidden_code.check(repo) == []


@pytest.mark.parametrize("line, what", [
    ("};" + " " * 150 + "run()", "code far off to the right"),
    ("\t" * 120 + "run()", "code far off to the right"),
    ("x" * 501, "a line of 501 characters"),
    ("if (role) { /*\u202e } // admin only */", "look different from what it does"),
    (RUN_TEXT, "text that is run as code"),
    ("ev" + "al(payload)", "text that is run as code"),
    ("const run = require('child" + "_process')", "another program started"),
    ("const code = at" + "ob('YWxlcnQ=')", "text unpacked"),
])
def test_every_way_of_hiding_code_is_found_with_its_place(repo, line, what):
    add(repo, "config/tool.config.js", f"first line\n{line}\n")

    [found] = hidden_code.check(repo)

    assert found.startswith("config/tool.config.js:2: ") and what in found
    assert "payload" not in found  # the place, not the code


@pytest.mark.parametrize("name", ["Dockerfile", ".npmrc", ".github/workflows/ci.yml", "logo.svg"])
def test_files_that_can_run_are_all_read(repo, name):
    add(repo, name, " " * 200 + "run")

    assert len(hidden_code.check(repo)) == 1


@pytest.mark.parametrize("name", ["node_modules/x/index.js", "dist/app.js", "evals/results/a.json",
                                  "package-lock.json", "README.md", "photo.jpg"])
def test_what_others_wrote_and_what_cannot_run_is_skipped(repo, name):
    add(repo, name, RUN_TEXT)

    assert hidden_code.check(repo) == []


def test_a_script_that_runs_on_every_install_is_found(repo):
    scripts = {"dev": "vite", "test": "vitest run", "postinstall": "node setup.js"}
    add(repo, "frontend/package.json", json.dumps({"scripts": scripts}))

    assert hidden_code.check(repo) == [
        "frontend/package.json: the script 'postinstall' runs on every install"]


@pytest.mark.parametrize("gitignore", ["node_modules/\n", "!.env\n", None])
def test_the_file_with_the_secrets_must_stay_ignored(repo, gitignore):
    if gitignore is None:
        (repo / ".gitignore").unlink()
    else:
        (repo / ".gitignore").write_text(gitignore, encoding="utf-8")

    assert hidden_code.check(repo) == [
        ".gitignore: .env, the file with the secrets, is no longer ignored"]


def test_the_exit_code_tells_ci(repo, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["hidden_code.py", str(repo)])
    assert hidden_code.main() == 0
    assert capsys.readouterr().out == "no hidden code found\n"

    add(repo, "a.py", RUN_TEXT)
    assert hidden_code.main() == 1
    assert capsys.readouterr().out == "a.py:1: text that is run as code\n"
