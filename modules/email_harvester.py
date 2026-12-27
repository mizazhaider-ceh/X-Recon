"""Find public email addresses of a domain through web search."""

import asyncio
import re
from urllib.parse import parse_qs, quote_plus, urljoin, urlsplit

import aiohttp
from bs4 import BeautifulSoup
from colorama import Fore, Style, init
from tqdm.asyncio import tqdm

from modules import banners
from modules.report import Section, save_report
from modules.utils import domain_of, read_up_to, run, user_agent

init(autoreset=True)

SEARCH_PAGE = "https://duckduckgo.com/html/"
SPEEDS = {"1": 5, "2": 20, "3": 50}
_EMAIL = re.compile(r"[a-zA-Z0-9._%+-]{1,64}@[a-zA-Z0-9.-]{1,253}\.[a-zA-Z]{2,24}")
_LARGEST_PAGE = 2_000_000


def belongs(email: str, domain: str) -> bool:
    """info@example.com and a@mail.example.com belong to example.com."""
    host = email.rpartition("@")[2].lower()
    return host == domain or host.endswith("." + domain)


def find_emails(text: str, domain: str) -> set[str]:
    return {email.lower() for email in _EMAIL.findall(text) if belongs(email, domain)}


def result_links(page: str) -> set[str]:
    """The addresses in a page of search results. The search engine wraps them in its own links."""
    links = set()
    for link in BeautifulSoup(page, "html.parser").find_all("a", class_="result__a"):
        url = urljoin(SEARCH_PAGE, link.get("href", ""))
        wrapped = parse_qs(urlsplit(url).query).get("uddg")
        if wrapped and (urlsplit(url).hostname or "").endswith("duckduckgo.com"):
            url = wrapped[0]
        if urlsplit(url).scheme in ("http", "https"):
            links.add(url)
    return links


def queries(domain: str) -> list[str]:
    words = ["email", "contact", "about", "support", "team", "staff", "directory", "press"]
    return [f'"@{domain}"', *(f'"{word}" site:{domain}' for word in words),
            *(f'filetype:{kind} "email" site:{domain}' for kind in ("pdf", "txt")),
            *(f'site:{site}.com "{domain}"' for site in ("linkedin", "twitter"))]


async def fetch(session, url) -> str | None:
    """The text of a page, or None when it cannot be read."""
    try:
        async with session.get(url) as answer:
            if answer.status != 200:
                return None
            return (await read_up_to(answer.content, _LARGEST_PAGE)).decode("utf-8", "ignore")
    except (aiohttp.ClientError, TimeoutError, OSError, ValueError):
        return None


async def harvest(domain, limit):
    """Returns (emails, pages read), or None when the search engine does not cooperate."""
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(headers={"User-Agent": user_agent()}, timeout=timeout) as session:
        links, answered = set(), 0
        print(f"{Fore.CYAN}[*] Step 1: searching the web")
        for query in tqdm(queries(domain), desc=f"{Fore.CYAN}Searching", unit="query"):
            page = await fetch(session, f"{SEARCH_PAGE}?q={quote_plus(query)}")
            if page is not None:
                answered += 1
                links |= result_links(page)
            await asyncio.sleep(1)  # be polite, and get blocked less
        if not answered:
            return None

        print(f"{Fore.CYAN}[*] Step 2: reading {len(links)} page(s)")
        semaphore = asyncio.Semaphore(limit)

        async def read(url):
            async with semaphore:
                return find_emails(await fetch(session, url) or "", domain)
        emails = set()
        for task in tqdm(asyncio.as_completed([read(url) for url in links]), total=len(links), desc=f"{Fore.CYAN}Reading", unit="page"):
            emails |= await task
        return sorted(emails), len(links)


def print_and_save(domain, emails, pages):
    if not emails:
        print(f"\n{Fore.YELLOW}[-] No addresses of {domain} on the {pages} page(s) that were read.")
        return
    print(f"\n{Fore.GREEN}{Style.BRIGHT}✅ Found {len(emails)} address(es) of {domain}.\n")
    for email in emails:
        print(f"{Fore.CYAN}  [+] {email}")
    path = save_report("emails", domain, "Email Report", "📧", [
        Section("Addresses", ["Email", "Name", "Domain"], [[email, *email.split("@")] for email in emails])],
        facts=[f"Found: {len(emails)}", f"Pages read: {pages}"], accent="yellow")
    print(f"\n{Fore.CYAN}[+] Report saved to: {path}")


def main(arguments):
    banners.show("email_harvester")
    limit = SPEEDS["2"]
    domain = domain_of(arguments[0] if arguments else input(f"{Fore.CYAN}Enter the target domain: {Style.RESET_ALL}"))
    if not arguments:
        print("\n[1] Gentle (5 pages at once)\n[2] Normal (20 at once)\n[3] Fast (50 at once)")
        limit = SPEEDS.get(input(f"{Fore.CYAN}Select an option [2]: {Style.RESET_ALL}").strip(), 20)
    result = asyncio.run(harvest(domain, limit))
    if result is None:
        print(f"{Fore.RED}[!] The search engine did not answer. It may block automatic searches for a while.")
        return 1
    print_and_save(domain, *result)
    return 0


if __name__ == "__main__":
    run(main)
