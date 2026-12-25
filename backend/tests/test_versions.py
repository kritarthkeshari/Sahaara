"""What is installed is what versions.txt says, so a build next month is the one we tested."""

import re
from importlib.metadata import distributions
from pathlib import Path

from packaging.utils import canonicalize_name

BACKEND = Path(__file__).resolve().parents[1]


def lines_of(name: str) -> list[str]:
    """The lines of a requirements file, without comments."""
    text = (BACKEND / name).read_text(encoding="utf-8")
    return [line for line in (re.sub(r"(^|\s)#.*", "", raw).strip() for raw in text.splitlines())
            if line]


def test_every_installed_package_has_the_version_in_the_list():
    # A new package in requirements.txt that isn't in versions.txt fails here too.
    listed = dict(line.split("==") for line in lines_of("versions.txt"))
    installed = {d.name: d.version for d in distributions() if d.name != "pip"}

    assert {canonicalize_name(name): version for name, version in installed.items()} == {
        canonicalize_name(name): version for name, version in listed.items()}


def test_both_lists_of_what_we_chose_use_the_exact_versions():
    assert "-c versions.txt" in lines_of("requirements.txt")
    assert "-r requirements.txt" in lines_of("requirements-dev.txt")  # and so these do as well
