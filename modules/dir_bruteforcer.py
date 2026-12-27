"""Find common web paths, at a speed the site can bear.

Many sites answer "found" to everything, or send every unknown page to a login
page. So the scan first asks for paths that cannot exist, and hides answers
that look the same.
"""

import asyncio
import os
import secrets
from dataclasses import dataclass, field, replace
from urllib.parse import quote, unquote, urlsplit

import aiohttp
from colorama import Fore, Style, init
from tqdm.asyncio import tqdm
from yarl import URL

from modules import banners
from modules.report import ROOT, Link, Section, Tag, save_report
from modules.targets import Target, parse_target
from modules.text import clean_text
from modules.utils import read_up_to, run, user_agent

init(autoreset=True)

WORDLIST = ROOT / "data" / "wordlists" / "common_directories.txt"
DEFAULT_RATE = 10
SPEEDS = {"1": 5, "2": 10, "3": 50}
_CLOSED_DOORS = {401, 403, 405}       # the page is there, but not for you
_MOST_AT_ONCE = 20
_BODY_READ = 262_144
_FAILURES_IN_A_ROW = 15
_SLOW_DOWN_LIMIT = 3

COMMON_PATHS = """
admin administrator login wp-admin wp-login.php dashboard panel cpanel phpmyadmin api backup backups config uploads upload images img
css js javascript assets static media files docs documents downloads robots.txt sitemap.xml .git/HEAD .env .htaccess wp-content
wp-includes includes inc lib libs src source test tests dev development staging beta debug server-status server-info info.php
phpinfo.php info temp tmp cache log logs error errors cgi-bin bin scripts script shell console terminal exec data database db sql
mysql postgres mongodb user users member members account accounts profile register signup signin auth authenticate oauth api/v1 api/v2
api/v3 rest graphql swagger docs/api admin.php login.php index.php config.php setup.php install installation setup readme readme.txt
readme.md changelog license license.txt version version.txt .well-known/security.txt
""".split()


@dataclass(frozen=True)
class Page:
    path: str
    status: int
    size: int | None     # length of the text, without the path itself
    location: str = ""

    def looks_like(self, fake: "Page") -> bool:
        """Whether this is the same answer as for a path that cannot exist."""
        if self.status != fake.status:
            return False
        if self.location or fake.location:
            return self._place() == fake._place()
        if self.size is None or fake.size is None:
            return self.size == fake.size
        return abs(self.size - fake.size) <= max(20, fake.size // 100)

    def _place(self) -> str:
        return unquote(self.location).replace(self.path, "*").rstrip("/")


@dataclass
class ScanResult:
    found: list[Page] = field(default_factory=list)
    hidden: int = 0
    stopped: str = ""     # why the scan ended early


class Pace:
    """Spread requests evenly over time."""

    def __init__(self, rate: float):
        self._gap = 1 / rate
        self._next = 0.0

    async def turn(self) -> None:
        now = asyncio.get_running_loop().time()
        self._next = max(now, self._next + self._gap)
        await asyncio.sleep(self._next - now)


def load_wordlist():
    if not WORDLIST.exists():
        return COMMON_PATHS
    lines = WORDLIST.read_text(encoding="utf-8", errors="ignore").splitlines()
    return [line.strip().lstrip("/") for line in lines if line.strip() and not line.startswith("#")]


def new_session():
    # Test sites often have certificates of their own making
    return aiohttp.ClientSession(headers={"User-Agent": user_agent()}, connector=aiohttp.TCPConnector(ssl=False, limit=_MOST_AT_ONCE),
                                 timeout=aiohttp.ClientTimeout(total=15, sock_connect=8), cookie_jar=aiohttp.DummyCookieJar())


async def ask(session, base, path, method) -> Page:
    url = URL(f"{base}/{quote(path, safe='/%:@!$&()*+,;=~-._')}", encoded=True)
    async with session.request(method, url, allow_redirects=False) as answer:
        location = answer.headers.get("Location", "") if 300 <= answer.status < 400 else ""
        size = None
        if method == "GET":
            body = await read_up_to(answer.content, _BODY_READ)
            size = len(body.replace(path.encode(), b""))
        return Page(path, answer.status, size, clean_text(location, 300))


def interesting(status: int) -> bool:
    return 200 <= status < 400 or status in _CLOSED_DOORS


async def scan(base, paths, rate=DEFAULT_RATE) -> ScanResult:
    result = ScanResult()
    pace = Pace(rate)
    async with new_session() as session:
        fakes = []
        for name in (secrets.token_hex(6), secrets.token_hex(12), f"{secrets.token_hex(4)}/{secrets.token_hex(4)}"):
            await pace.turn()
            try:
                page = await ask(session, base, name, "GET")
            except (aiohttp.ClientError, TimeoutError, OSError):
                continue
            if page.status == 429:
                result.stopped = "The site asked to slow down before the scan began"
                return result
            fakes.append(page)
        if not fakes:
            result.stopped = "The site did not answer"
            return result
        fakes = [fake for fake in fakes if interesting(fake.status)]
        # The size of a page is only known from a full request
        method = "GET" if fakes else "HEAD"

        failures = told_to_wait = 0
        waiting = iter(dict.fromkeys(paths))
        bar = tqdm(total=len(set(paths)), desc=f"{Fore.CYAN}Scanning", unit="path")

        async def worker():
            nonlocal failures, told_to_wait
            for path in waiting:
                if result.stopped:
                    return
                await pace.turn()
                try:
                    page = await ask(session, base, path, method)
                    if method == "HEAD" and page.status in (405, 501):
                        await pace.turn()
                        page = await ask(session, base, path, "GET")
                except (aiohttp.ClientError, TimeoutError, OSError):
                    failures += 1
                    if failures >= _FAILURES_IN_A_ROW:
                        result.stopped = "The site stopped answering"
                    continue
                finally:
                    bar.update(1)
                failures = 0
                if page.status == 429:
                    told_to_wait += 1
                    if told_to_wait >= _SLOW_DOWN_LIMIT:
                        result.stopped = "The site asked to slow down. Try again later, at a lower speed"
                elif interesting(page.status):
                    if any(page.looks_like(fake) for fake in fakes):
                        result.hidden += 1
                    else:
                        result.found.append(page)
                        tqdm.write(f"[+] {page.status} /{clean_text(path)}" + (f" -> {page.location}" if page.location else ""))

        await asyncio.gather(*(worker() for _ in range(max(1, min(_MOST_AT_ONCE, int(rate) * 2)))))
        bar.close()
    result.found.sort(key=lambda page: (page.status, page.path))
    return result


async def first_page(session, url):
    """(status, where it points to) of a site's first page, or None when it does not answer."""
    try:
        async with session.get(url, allow_redirects=False) as answer:
            return answer.status, answer.headers.get("Location", "")
    except (aiohttp.ClientError, TimeoutError, OSError):
        return None


async def choose_base(session, target: Target) -> tuple[str, str]:
    """The address to scan, and a note for the user.

    Most sites only send http visitors on to https. Scanning the http side
    would then find nothing, so switch to https on the same name.
    """
    if target.scheme:
        return str(target), ""
    secure, plain = str(replace(target, scheme="https")), str(replace(target, scheme="http"))
    if target.port in (443, 8443):
        return secure, ""
    answer = await first_page(session, plain)
    if answer is None:
        return secure, ""
    status, location = answer
    place = urlsplit(location)
    if 300 <= status < 400 and place.hostname:
        if place.hostname == target.host and place.scheme == "https":
            return f"https://{place.netloc}", ""
        if place.hostname != target.host:
            return plain, (f"{target.host} sends visitors to {clean_text(place.hostname)}. X-Recon stays on {target.host}. "
                           "Scan the other name separately if it is in scope.")
    return plain, ""


async def choose_and_scan(target, paths, rate):
    async with new_session() as session:
        base, note = await choose_base(session, target)
    if note:
        print(f"{Fore.YELLOW}[!] {note}")
    print(f"{Fore.CYAN}[*] Trying {len(paths)} paths on {base}, {rate} a second")
    return base, await scan(base, paths, rate)


def print_and_save(base, result):
    if result.hidden:
        print(f"\n{Fore.YELLOW}[i] {result.hidden} page(s) are hidden: they look the same as pages that cannot exist.")
    if not result.found:
        print(f"\n{Fore.YELLOW}[-] Nothing found.")
        return
    print(f"\n{Fore.GREEN}{Style.BRIGHT}✅ Found {len(result.found)} path(s) on {base}.\n")
    rows = []
    for page in result.found:
        colour = "green" if page.status < 300 else "cyan" if page.status < 400 else "yellow"
        print(f"{page.status:<8}{base}/{clean_text(page.path)}" + (f" -> {page.location}" if page.location else ""))
        rows.append([Tag(page.status, colour), Link(f"/{page.path}", f"{base}/{quote(page.path, safe='/%')}"), page.location])
    path = save_report("dirscan", base, "Directory Scan Report", "📁", [
        Section("Paths", ["Status", "Path", "Sends you to"], rows,
                note="401, 403 and 405 mean that something is there, but not open to you.")],
        facts=[f"Found: {len(result.found)}", f"Hidden: {result.hidden}"], accent="green", host=urlsplit(base).hostname or "")
    print(f"\n{Fore.CYAN}[+] Report saved to: {path}")


def main(arguments):
    banners.show("dir_bruteforcer")
    rate = DEFAULT_RATE
    try:
        rate = min(100, max(1, int(os.environ.get("XRECON_DIRECTORY_RATE", rate))))
    except ValueError:
        pass
    target = parse_target(arguments[0] if arguments else input(f"{Fore.CYAN}Enter the site (for example example.com): {Style.RESET_ALL}"))
    if not arguments:
        print("\n[1] Gentle (5 a second)\n[2] Normal (10 a second)\n[3] Fast (50 a second, only where that is allowed)")
        rate = SPEEDS.get(input(f"{Fore.CYAN}Select an option [2]: {Style.RESET_ALL}").strip(), rate)
    base, result = asyncio.run(choose_and_scan(target, load_wordlist(), rate))
    print_and_save(base, result)
    if result.stopped:
        print(f"{Fore.RED}[!] {result.stopped}.")
        return 1
    return 0


if __name__ == "__main__":
    run(main)
