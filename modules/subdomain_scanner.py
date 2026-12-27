"""Find subdomains by trying common names.

Some domains answer to every name (a "wildcard" or catch-all). There, names
nobody made up would look found. So the scan first asks for random names, and
marks every answer that looks the same as unconfirmed.
"""

import asyncio
import secrets
from dataclasses import dataclass, field

import dns.asyncresolver
import dns.exception
import dns.resolver
from colorama import Fore, Style, init
from tqdm.asyncio import tqdm

from modules import banners
from modules.report import ROOT, Link, Section, Tag, save_report
from modules.utils import domain_of, run

init(autoreset=True)

WORDLIST = ROOT / "data" / "wordlists" / "common_subdomains.txt"
SPEEDS = {"1": 50, "2": 100, "3": 300}
_RANDOM_NAMES = 3


@dataclass(frozen=True, order=True)
class Found:
    name: str
    addresses: tuple[str, ...]
    confirmed: bool


@dataclass
class ScanResult:
    found: list[Found] = field(default_factory=list)
    catch_all: bool = False
    failed: int = 0        # names the name server gave no usable answer for


class _NoAnswer(Exception):
    """The name server failed, which says nothing about the name."""


def load_wordlist():
    lines = WORDLIST.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


async def look_up(resolver, name) -> tuple[str, ...]:
    """The addresses of a name; empty when it does not exist."""
    for kind in ("A", "AAAA"):
        try:
            answer = await resolver.resolve(name, kind, search=False)
            return tuple(sorted(record.to_text() for record in answer))
        except dns.resolver.NXDOMAIN:
            return ()
        except dns.resolver.NoAnswer:
            continue  # the name exists, so try the other kind of address
        except (dns.resolver.NoNameservers, dns.exception.Timeout, dns.exception.DNSException, OSError) as error:
            raise _NoAnswer from error
    return ()


async def _random_answers(resolver, domain) -> set[str]:
    """The addresses that this domain gives to names that cannot exist."""
    addresses = set()
    for _ in range(_RANDOM_NAMES):
        try:
            addresses.update(await look_up(resolver, f"{secrets.token_hex(8)}.{domain}"))
        except _NoAnswer:
            pass
    return addresses


async def scan(domain, words, resolver, limit=100) -> ScanResult:
    result = ScanResult()
    everything = await _random_answers(resolver, domain)
    semaphore = asyncio.Semaphore(limit)
    answers = {}

    async def check(name):
        async with semaphore:
            try:
                return name, await look_up(resolver, name)
            except _NoAnswer:
                return name, None

    tasks = [check(f"{word}.{domain}") for word in dict.fromkeys(words)]
    for task in tqdm(asyncio.as_completed(tasks), total=len(tasks), desc=f"{Fore.CYAN}Scanning", unit="name"):
        name, addresses = await task
        if addresses is None:
            result.failed += 1
        elif addresses:
            answers[name] = addresses
    # Again at the end: a catch-all may rotate through several addresses
    everything |= await _random_answers(resolver, domain)

    result.catch_all = bool(everything)
    result.found = sorted(Found(name, addresses, not everything.issuperset(addresses)) for name, addresses in answers.items())
    return result


def print_and_save(domain, result):
    confirmed = [found for found in result.found if found.confirmed]
    unconfirmed = [found for found in result.found if not found.confirmed]
    if result.catch_all:
        print(f"\n{Fore.YELLOW}[!] {domain} answers to every name. {len(unconfirmed)} name(s) that got this same answer "
              "are not counted as found.")
    if result.failed:
        print(f"{Fore.YELLOW}[!] {result.failed} name(s) could not be checked, because the name server did not answer.")
    print(f"\n{Fore.GREEN}{Style.BRIGHT}✅ Found {len(confirmed)} subdomain(s) of {domain}.\n")
    for found in confirmed:
        print(f"{Fore.GREEN}{found.name:<40} {Fore.YELLOW}{', '.join(found.addresses)}")
    if not result.found:
        return

    def rows(items, tag):
        return [[Link(found.name, f"http://{found.name}"), list(found.addresses), tag] for found in items]
    sections = [Section(f"Found ({len(confirmed)})", ["Subdomain", "Address", "Status"], rows(confirmed, Tag("FOUND", "green")))]
    if unconfirmed:
        sections.append(Section(
            f"Unconfirmed ({len(unconfirmed)})", ["Name", "Address", "Status"], rows(unconfirmed, Tag("UNCONFIRMED", "yellow")),
            note="This domain gives the same answer to names that cannot exist, so these may not be real."))
    path = save_report("subdomains", domain, "Subdomain Scan Report", "🌐", sections,
                       facts=[f"Found: {len(confirmed)}", f"Not checked: {result.failed}"], accent="blue")
    print(f"\n{Fore.CYAN}[+] Report saved to: {path}")


def scan_domain(domain, limit=100) -> int:
    """Scan with the shipped word list, print and save. Returns the exit code."""
    words = load_wordlist()
    try:
        resolver = dns.asyncresolver.Resolver()
    except dns.exception.DNSException:
        print(f"{Fore.RED}[!] This computer has no name server set up.")
        return 1
    resolver.lifetime = 5
    print(f"{Fore.CYAN}[*] Trying {len(words)} names on {domain}, {limit} at once")
    result = asyncio.run(scan(domain, words, resolver, limit))
    if result.failed == len(words):
        print(f"{Fore.RED}[!] The name server did not answer. Check your connection.")
        return 1
    print_and_save(domain, result)
    return 0


def main(arguments):
    banners.show("subdomain_scanner")
    limit = SPEEDS["2"]
    domain = domain_of(arguments[0] if arguments else input(f"{Fore.CYAN}Enter the target domain: {Style.RESET_ALL}"))
    if not arguments:
        print("\n[1] Normal (50 at once)\n[2] Fast (100 at once)\n[3] Insane (300 at once)")
        limit = SPEEDS.get(input(f"{Fore.CYAN}Select an option [2]: {Style.RESET_ALL}").strip(), 100)
    return scan_domain(domain, limit)


if __name__ == "__main__":
    run(main)
