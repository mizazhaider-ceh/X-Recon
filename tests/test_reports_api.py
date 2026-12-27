import json
import os

import pytest


@pytest.fixture
def folder(dashboard):
    return dashboard.data / "results"


def names(dashboard):
    return [report["name"] for report in json.loads(dashboard.request("GET", "/api/reports")[2])]


def test_newest_report_comes_first(dashboard, folder):
    """Dates used to be sorted as words, so Wednesday came before a newer Thursday."""
    for name, when in [("mon.html", 1796000000), ("tue.html", 1796100000), ("wed.html", 1796200000), ("thu.html", 1796300000)]:
        (folder / name).write_text("x")
        os.utime(folder / name, (when, when))
    assert names(dashboard) == ["thu.html", "wed.html", "tue.html", "mon.html"]
    first = json.loads(dashboard.request("GET", "/api/reports")[2])[0]
    assert first == {"name": "thu.html", "size": 1, "modified": 1796300000}


def test_only_report_files_are_listed(dashboard, folder):
    for name in ("a.html", "b.json", "c.txt", ".hidden.html", "d.py"):
        (folder / name).write_text("x")
    assert sorted(names(dashboard)) == ["a.html", "b.json", "c.txt"]


@pytest.mark.parametrize("name", ["..%2f..%2fsecret.txt", "%2e%2e%2fsecret.txt", "..%5csecret.txt", ".hidden.html", "missing.html", "link.html"])
def test_nothing_outside_the_folder_is_reachable(dashboard, folder, name):
    secret = dashboard.data / "secret.txt"
    secret.write_text("SECRET")
    (folder / ".hidden.html").write_text("SECRET")
    try:
        (folder / "link.html").symlink_to(secret)
    except OSError:
        pass  # Windows without the right to make links
    status, _, body = dashboard.request("GET", f"/reports/{name}")
    assert status == 404 and "SECRET" not in body
    assert dashboard.request("DELETE", f"/api/reports/{name}", origin=dashboard.base)[0] == 404
    assert secret.exists()


def test_a_report_cannot_run_scripts_or_be_framed(dashboard, folder):
    (folder / "old.html").write_text("<script>alert(1)</script>")
    status, headers, _ = dashboard.request("GET", "/reports/old.html")
    policy = headers["Content-Security-Policy"]
    assert status == 200
    assert policy.startswith("sandbox") and "allow-scripts" not in policy and "allow-same-origin" not in policy
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy


def test_counts_are_real(dashboard, folder):
    for name in ("subdomains_tesla.example_20260204_003726.html", "portscan_tesla.example_20260204_003727_ab12cd.html",
                 "dirscan_http_shop.example_20260204_003728.html", "cve_report_20260204_003729.html", "notes.txt",
                 "dirscan_https___shop.example_8443_20260204_003728_ab12cd.html"):
        (folder / name).write_text("x")
    stats = json.loads(dashboard.request("GET", "/api/stats")[2])
    assert stats["reports"] == 6 and stats["targets"] == 2
    assert "vulns" not in stats
    assert stats["ai"]["state"] == "no_provider"
