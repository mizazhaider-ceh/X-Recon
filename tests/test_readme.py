"""The README must stay true: links, pictures, commands and numbers."""
import re
from pathlib import Path

import pytest

from modules import subdomain_scanner
from modules.nmap_scanner import MODES
from modules.ports import TOP_100
from server import VERSION, catalog
from server.doctor import OLDEST_PYTHON
from server.providers import PROVIDERS

ROOT = Path(__file__).resolve().parent.parent
TEXT = (ROOT / "README.md").read_text(encoding="utf-8")


def anchor(heading):
    """The link that GitHub makes from a heading."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def test_every_link_inside_the_project_works():
    targets = re.findall(r"\]\(([^)\s]+)\)", TEXT) + re.findall(r'(?:src|href)="([^"]+)"', TEXT)
    headings = {anchor(heading) for heading in re.findall(r"^#{1,4} (.+)$", TEXT, re.M)}
    for target in targets:
        if target.startswith("#"):
            assert target[1:] in headings, target
        elif not re.match(r"https?://|mailto:", target):
            assert (ROOT / target.split("#")[0]).exists(), target


def test_every_picture_is_used_and_described():
    used = set(re.findall(r"(?:screenshots|docs/images)/[\w.-]+", TEXT))
    there = {path.relative_to(ROOT).as_posix() for folder in ("screenshots", "docs/images") for path in (ROOT / folder).iterdir()}
    assert there == used
    for picture in re.findall(r"<img [^>]+>", TEXT):
        assert re.search(r'alt="[^"]{5,}"', picture), picture


def test_every_module_and_command_is_real():
    assert set(re.findall(r"^\| .+ \| `(\w+)` \|$", TEXT, re.M)) == set(catalog.MODULES)
    assert set(re.findall(r"python -m modules\.(\w+)", TEXT)) <= set(catalog.MODULES)
    for mode in MODES:
        assert f"`{mode}`" in TEXT


@pytest.mark.parametrize("fact", [
    f"{len(TOP_100)} most common TCP ports", "5,000 common names", VERSION, "Python {}.{} or newer".format(*OLDEST_PYTHON)])
def test_numbers(fact):
    assert fact in TEXT
    assert 4900 < len(subdomain_scanner.load_wordlist()) < 5100


def test_every_provider_is_named():
    for provider in PROVIDERS.values():
        assert provider.id == "custom" or provider.name.split(" (")[0] in TEXT
