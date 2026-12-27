import re

import pytest
from bs4 import BeautifulSoup

from modules.report import Link, Section, Tag, save_report
from modules.text import clean_text

EVIL = '"><script>alert(1)</script><img src=x onerror=alert(1)>'


def test_everything_strange_stays_text(tmp_path):
    path = save_report("portscan", EVIL, EVIL, "🔍", [
        Section(EVIL, [EVIL], [[EVIL], [Tag(EVIL, "green")], [Link(EVIL, "https://a.example/" + EVIL)], [[EVIL, EVIL]]], note=EVIL),
    ], facts=[EVIL], folder=tmp_path)
    page = BeautifulSoup(open(path, encoding="utf-8").read(), "html.parser")   # reads it as a browser does
    assert not page.find_all(["script", "img"])
    assert not [name for tag in page.find_all(True) for name in tag.attrs if name.startswith("on")]
    assert page.find("td").text == EVIL and EVIL in page.title.text


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,x", " javascript:alert(1)", "//evil.example", "file:///etc/passwd"])
def test_only_web_links_become_links(tmp_path, url):
    path = save_report("x", "t", "T", "x", [Section("h", ["a"], [[Link("click", url)]])], folder=tmp_path)
    text = open(path, encoding="utf-8").read()
    assert "<a " not in text and "click" in text


def test_two_reports_in_one_second_are_both_kept(tmp_path):
    names = {save_report("portscan", "a.example", "T", "x", [], folder=tmp_path) for _ in range(50)}
    assert len(names) == 50 and len(list(tmp_path.iterdir())) == 50


def test_a_report_loads_nothing_from_outside(tmp_path):
    text = open(save_report("x", "a.example", "T", "x", [Section("h", ["a"], [["b"]])], folder=tmp_path), encoding="utf-8").read()
    assert not re.search(r"(?:src|@import|<link|url\()", text)


def test_the_file_name_is_safe_and_short(tmp_path):
    path = save_report("dirscan", "../../etc/" + "a" * 400, "T", "x", [], folder=tmp_path)
    assert (tmp_path / path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]).is_file()


def test_the_dashboard_can_open_what_modules_save(tmp_path):
    from pathlib import Path

    from server.reports import ReportStore
    store = ReportStore(tmp_path)
    name = Path(save_report("subdomains", "Tesla.example", "T", "x", [], folder=tmp_path)).name
    save_report("dirscan", "https://tesla.example", "T", "x", [], folder=tmp_path)
    save_report("cve", "openssh", "T", "x", [], folder=tmp_path)
    assert store.path(name) and store.counts() == {"reports": 3, "targets": 2}


def test_terminal_codes_from_strangers_are_removed():
    assert clean_text("a\x1b[2Jb\x1b]0;title\x07c\x00d\re\nf") == "abcd e f"
    assert clean_text("x" * 50, longest=10) == "x" * 10 + "…"
