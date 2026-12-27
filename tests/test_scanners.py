import asyncio
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path

import dns.asyncresolver
import pytest

from modules import dir_bruteforcer, dns_scanner, email_harvester, nmap_scanner, port_scanner, ports, service_detector, subdomain_scanner
from tests.lab import DnsLab, WebLab

ROOT = Path(__file__).resolve().parent.parent


def run_module(name, *arguments, results, env=None):
    return subprocess.run([sys.executable, "-m", f"modules.{name}", *arguments], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL,
                          env={**os.environ, "XRECON_RESULTS_DIR": str(results), "PYTHONUTF8": "1", **(env or {})})


# --- Ports ---

def test_the_top_100_is_100_ports():
    assert len(ports.TOP_100) == len(set(ports.TOP_100)) == 100
    assert {22, 80, 443, 3306, 8080} <= set(ports.TOP_100)


@pytest.fixture
def greeting_port():
    """A service that greets with a hostile banner."""
    listener = socket.create_server(("127.0.0.1", 0))

    def serve():
        while True:
            try:
                connection, _ = listener.accept()
            except OSError:
                return
            connection.sendall(b"SSH-2.0-Test [/red] \x1b[31m<b>hi</b>\r\n")
            connection.close()
    threading.Thread(target=serve, daemon=True).start()
    yield listener.getsockname()[1]
    listener.close()


def test_port_scan_finds_an_open_port_and_reads_its_banner(greeting_port):
    closed = 1
    found = asyncio.run(port_scanner.run_scan("127.0.0.1", [greeting_port, closed], 10))
    assert found == [(greeting_port, "SSH-2.0-Test [/red] <b>hi</b>")]


def test_hostile_banners_do_not_break_the_output(greeting_port, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XRECON_RESULTS_DIR", str(tmp_path))
    port_scanner.print_and_save("127.0.0.1", "127.0.0.1", [(greeting_port, "x [/red] <b>hi</b>")])
    assert "[/red] <b>hi</b>" in capsys.readouterr().out
    assert "<b>hi</b>" not in next(tmp_path.iterdir()).read_text(encoding="utf-8")


def test_service_detector(greeting_port):
    found = asyncio.run(service_detector.scan("127.0.0.1", [greeting_port, 1], 10))
    assert found == [(greeting_port, "SSH-2.0-Test [/red] <b>hi</b>")]


# --- Subdomains ---

@pytest.fixture
def names():
    lab = DnsLab()
    resolver = dns.asyncresolver.Resolver(configure=False)
    resolver.nameservers, resolver.port, resolver.lifetime = ["127.0.0.1"], lab.port, 3
    yield lambda domain, words: asyncio.run(subdomain_scanner.scan(domain, words, resolver))
    lab.close()


def test_normal_domain(names):
    result = names("normal.example", ["www", "mail", "nothing", "v6"])
    assert [(found.name, found.addresses, found.confirmed) for found in result.found] == [
        ("mail.normal.example", ("10.0.0.2",), True), ("v6.normal.example", ("2001:db8::1",), True),
        ("www.normal.example", ("10.0.0.1",), True)]
    assert not result.catch_all and result.failed == 0


@pytest.mark.parametrize("domain", ["catchall.example", "rotating.example"])
def test_a_domain_that_answers_to_everything(names, domain):
    result = names(domain, ["api", "made-up", "other"])
    assert result.catch_all
    confirmed = [found.name for found in result.found if found.confirmed]
    assert confirmed == (["api.catchall.example"] if domain == "catchall.example" else [])
    assert len(result.found) == 3


def test_a_broken_name_server_is_not_an_empty_result(names):
    result = names("broken.example", ["www", "mail"])
    assert result.found == [] and result.failed == 2


def test_the_shipped_word_list():
    words = subdomain_scanner.load_wordlist()
    assert len(words) > 4900 and "www" in words and all(" " not in word for word in words)


# --- Directories ---

@pytest.fixture
def website():
    lab = WebLab().start()
    yield lab
    lab.close()


def look(website, site, paths, rate=1000):
    result = asyncio.run(dir_bruteforcer.scan(f"http://127.0.0.1:{website.port}/{site}", paths, rate))
    return result, {found.path: (found.status, found.location) for found in result.found}


def test_closed_doors_are_kept_and_redirects_are_not_followed(website):
    result, found = look(website, "normal", ["admin", "private", "login", "post-only", "old", "missing"])
    assert found == {"admin": (200, ""), "private": (403, ""), "login": (401, ""), "post-only": (405, ""),
                     "old": (302, "https://elsewhere.example/new")}
    assert result.hidden == 0


def test_a_server_that_refuses_short_requests(website):
    _, found = look(website, "nohead", ["admin", "missing", "post-only"])
    assert found == {"admin": (200, ""), "post-only": (405, "")}


def test_pages_that_only_look_found_are_hidden(website):
    result, found = look(website, "fake", ["admin", "a", "some/much/longer/path/than/the/others", "backup"])
    assert found == {"admin": (200, "")} and result.hidden == 3


def test_pages_that_arrive_in_pieces_are_read_whole(website):
    result, found = look(website, "pieces", ["admin", "missing"])
    assert list(found) == ["admin"] and result.hidden == 1


def test_emails_in_a_page_that_arrives_in_pieces(website):
    async def go():
        async with dir_bruteforcer.new_session() as session:
            return await email_harvester.fetch(session, f"http://127.0.0.1:{website.port}/pieces/contact")
    assert email_harvester.find_emails(asyncio.run(go()), "example.com") == {"info@example.com"}


def test_a_site_that_sends_everything_to_the_login_page(website):
    result, found = look(website, "sendlogin", ["admin", "a", "backup"])
    assert list(found) == ["admin"] and result.hidden == 2


def test_the_speed_limit_holds(website):
    look(website, "normal", [f"p{number}" for number in range(12)], rate=20)
    times = [moment for moment, _, _ in website.asked]
    assert len(times) >= 15 and (times[-1] - times[0]) >= (len(times) - 1) / 20 * 0.9


def test_a_site_that_asks_to_slow_down_is_left_alone(website):
    result, _ = look(website, "busy", [f"p{number}" for number in range(100)])
    assert "slow down" in result.stopped and len(website.asked) < 20


def test_a_dead_site_stops_early():
    result = asyncio.run(dir_bruteforcer.scan("http://127.0.0.1:1", [f"p{n}" for n in range(500)], 1000))
    assert result.stopped and not result.found


def test_https_is_used_when_http_only_points_to_it(monkeypatch):
    asked = []

    async def first_page(session, url):
        asked.append(url)
        return {"http://shop.example": (301, "https://shop.example/"), "http://moved.example": (301, "https://www.moved.example/"),
                "http://plain.example": (200, "")}.get(url)
    monkeypatch.setattr(dir_bruteforcer, "first_page", first_page)

    def base(text):
        return asyncio.run(dir_bruteforcer.choose_base(None, dir_bruteforcer.parse_target(text)))
    assert base("shop.example") == ("https://shop.example", "")
    assert base("plain.example") == ("http://plain.example", "")
    assert base("onlytls.example") == ("https://onlytls.example", "")
    address, note = base("moved.example")
    assert address == "http://moved.example" and "www.moved.example" in note
    assert base("https://given.example") == ("https://given.example", "")


# --- Email ---

@pytest.mark.parametrize("email, expected", [
    ("info@example.com", True), ("INFO@Example.COM", True), ("a@mail.example.com", True),
    ("info@notexample.com", False), ("info@example.com.evil.net", False), ("info@example.org", False),
])
def test_which_addresses_belong_to_the_domain(email, expected):
    assert email_harvester.belongs(email, "example.com") is expected


def test_search_result_links_are_unpacked():
    page = """<a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fcontact&amp;rut=abc">x</a>
              <a class="result__a" href="https://direct.example/page">y</a>
              <a class="result__a" href="javascript:alert(1)">z</a> <a href="https://ad.example/">ad</a>"""
    assert email_harvester.result_links(page) == {"https://example.com/contact", "https://direct.example/page"}


def test_addresses_in_a_page():
    text = "Mail info@example.com. Or <a href='mailto:Sales@Example.com?subject=x'>us</a>, not logo@2x.png"
    assert email_harvester.find_emails(text, "example.com") == {"info@example.com", "sales@example.com"}


# --- WHOIS and DNS ---

def test_whois_report_uses_the_real_fields(monkeypatch):
    from whois.parser import WhoisEntry
    entry = WhoisEntry("example.com", "Domain Name: EXAMPLE.COM\nRegistrar: Test Registrar\nName Server: A.EXAMPLE\nName Server: B.EXAMPLE\n")
    monkeypatch.setattr(dns_scanner.whois, "whois", lambda domain: entry)
    fields = dns_scanner.get_whois_info("example.com")
    assert fields["Registrar"] == ["Test Registrar"]
    assert "Text" not in fields and "Regex" not in fields


# --- How modules end ---

@pytest.mark.parametrize("name, arguments", [
    ("port_scanner", ["does-not-exist.invalid"]), ("service_detector", ["does-not-exist.invalid"]),
    ("port_scanner", ["-F"]), ("nmap_scanner", ["--script=x"]), ("dir_bruteforcer", ["-x"]),
    ("dns_scanner", ["127.0.0.1"]), ("subdomain_scanner", ["127.0.0.1"]), ("email_harvester", ["127.0.0.1"]),
    ("dir_bruteforcer", ["http://127.0.0.1:1"]), ("cve_lookup", ["--help me"]),
])
def test_failure_is_reported_in_the_exit_code(name, arguments, tmp_path):
    result = run_module(name, *arguments, results=tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "Traceback" not in result.stderr
    assert not list(tmp_path.iterdir())


def test_a_missing_nmap_is_a_failure(tmp_path):
    result = run_module("nmap_scanner", "127.0.0.1", results=tmp_path, env={"PATH": str(tmp_path)})
    assert result.returncode == 1 and "not installed" in result.stdout


def test_modules_never_wait_for_typing_when_they_have_a_target(tmp_path):
    result = run_module("service_detector", "127.0.0.1", results=tmp_path)
    assert result.returncode == 0


def test_a_real_run_saves_one_report(website, tmp_path):
    result = run_module("dir_bruteforcer", f"127.0.0.1:{website.port}", results=tmp_path, env={"XRECON_DIRECTORY_RATE": "100"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "Nothing found" in result.stdout


def test_all_reports_of_one_host_carry_its_plain_name(tmp_path, monkeypatch):
    monkeypatch.setenv("XRECON_RESULTS_DIR", str(tmp_path))
    dir_bruteforcer.print_and_save("https://shop.example:8443", dir_bruteforcer.ScanResult([dir_bruteforcer.Page("admin", 200, 5)]))
    port_scanner.print_and_save("shop.example", "10.0.0.1", [(80, "")])
    names = sorted(path.name.split("_2")[0] for path in tmp_path.iterdir())
    assert names == ["dirscan_shop.example", "portscan_shop.example"]


def test_nmap_arguments():
    assert nmap_scanner.MODES["fast"].arguments == "-F"
    assert set(nmap_scanner.MODES) == {"fast", "intense", "udp", "vuln"}
