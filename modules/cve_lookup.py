"""Search known flaws (CVEs) by software name.

NVD, the public database of the United States, needs no key. With a Vulners
key in `.env` (VULNERS_API_KEY) the search uses Vulners instead.
"""

import asyncio
import os
import re
from dataclasses import dataclass, field
from urllib.parse import quote

import aiohttp
from colorama import Fore, Style, init
from dotenv import dotenv_values
from tqdm.asyncio import tqdm
from yarl import URL

from modules import banners
from modules.report import ROOT, Link, Section, Tag, save_report
from modules.text import clean_text
from modules.utils import run

init(autoreset=True)

NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
VULNERS_URL = "https://vulners.com/api/v3/search/lucene/"
SHOWN = 20            # for each name
SHOWN_UNSCORED = 5    # of those, the newest that nobody has scored yet
_SCORES = ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2")


@dataclass(frozen=True)
class Cve:
    id: str
    text: str
    score: float | None       # None: nobody has scored it yet, which is not the same as harmless
    published: str
    exploited: bool = False   # on the CISA list of flaws that attackers use

    @property
    def score_text(self) -> str:
        return "not scored" if self.score is None else f"{self.score:.1f}"

    @property
    def severity(self) -> tuple[str, str]:
        """(word, colour)"""
        if self.score is None:
            return "UNKNOWN", "grey"
        for lowest, word, colour in ((9, "CRITICAL", "red"), (7, "HIGH", "red"), (4, "MEDIUM", "yellow")):
            if self.score >= lowest:
                return word, colour
        return "LOW", "green"


@dataclass
class Lookup:
    query: str
    source: str
    cves: list[Cve] = field(default_factory=list)
    total: int = 0
    problem: str = ""


def pause_for(key: str) -> float:
    """NVD allows 5 searches in 30 seconds, or 50 with a free key."""
    return 0.7 if key else 6.0


def _key(name: str) -> str:
    return (os.environ.get(name) or dotenv_values(ROOT / ".env").get(name) or "").strip()


def read_nvd(body) -> list[Cve]:
    cves = []
    for item in (body.get("vulnerabilities") or []) if isinstance(body, dict) else []:
        entry = item.get("cve") if isinstance(item, dict) else None
        if not entry or not entry.get("id") or entry.get("vulnStatus") == "Rejected":
            continue
        texts = {text.get("lang"): text.get("value", "") for text in entry.get("descriptions") or []}
        cves.append(Cve(clean_text(entry["id"], 40), clean_text(texts.get("en") or "No description yet", 300),
                        _nvd_score(entry.get("metrics") or {}), str(entry.get("published", ""))[:10], bool(entry.get("cisaExploitAdd"))))
    return cves


def _nvd_score(metrics) -> float | None:
    """The newest kind of score, and NVD's own before that of others."""
    for kind in _SCORES:
        for score in sorted(metrics.get(kind) or [], key=lambda score: score.get("type") != "Primary"):
            value = (score.get("cvssData") or {}).get("baseScore")
            if isinstance(value, (int, float)):
                return float(value)
    return None


def read_vulners(body) -> list[Cve]:
    cves = []
    data = body.get("data") if isinstance(body, dict) else None
    for item in (data.get("search") or []) if isinstance(data, dict) else []:
        entry = item.get("_source", item) if isinstance(item, dict) else {}
        if entry.get("id"):
            score = (entry.get("cvss") or {}).get("score")
            cves.append(Cve(clean_text(entry["id"], 40), clean_text(entry.get("description") or entry.get("title") or "No description", 300),
                            float(score) if score else None, str(entry.get("published", ""))[:10]))  # Vulners writes 0 for "no score"
    return cves


def choose(cves: list[Cve]) -> list[Cve]:
    """What to show: used by attackers first, then the highest scores, and always the newest unscored ones."""
    scored = sorted((cve for cve in cves if cve.score is not None), key=lambda cve: (cve.exploited, cve.score, cve.published), reverse=True)
    unscored = sorted((cve for cve in cves if cve.score is None), key=lambda cve: (cve.exploited, cve.published), reverse=True)
    unscored = unscored[:max(SHOWN_UNSCORED, SHOWN - len(scored))]
    return scored[:SHOWN - len(unscored)] + unscored


async def _ask(session, query, nvd_url, nvd_key, vulners_key) -> Lookup:
    if vulners_key:
        lookup = Lookup(query, "Vulners")
        words = " AND ".join(f'"{word}"' for word in re.findall(r"[^\s\"\\]+", query))
        request = session.post(VULNERS_URL, headers={"X-Api-Key": vulners_key}, allow_redirects=False,
                               json={"query": f"type:cve AND {words}", "size": 100, "fields": ["id", "title", "description", "cvss", "published"]})
    else:
        lookup = Lookup(query, "NVD")
        request = session.get(URL(f"{nvd_url}?keywordSearch={quote(query)}", encoded=True), headers={"apiKey": nvd_key} if nvd_key else {})
    try:
        async with request as answer:
            if answer.status in (403, 429):
                lookup.problem = f"{lookup.source} asks to slow down. Wait a minute and try again."
            elif answer.status == 401:
                lookup.problem = f"{lookup.source} refused the key in your .env file."
            elif answer.status != 200:
                lookup.problem = f"{lookup.source} answered with error {answer.status}."
            else:
                body = await answer.json(content_type=None)
                lookup.cves = (read_vulners if vulners_key else read_nvd)(body)
                counted = body.get("totalResults") if isinstance(body, dict) else None
                lookup.total = counted if isinstance(counted, int) else len(lookup.cves)
    except (aiohttp.ClientError, TimeoutError, OSError):
        lookup.problem = f"X-Recon cannot reach {lookup.source}."
    except ValueError:
        lookup.problem = f"{lookup.source} sent an answer that X-Recon cannot read."
    return lookup


async def look_up(names, *, nvd_url=NVD_URL, nvd_key="", vulners_key="", pause=None) -> list[Lookup]:
    """Search for each name, one after the other."""
    pause = pause_for(nvd_key or vulners_key) if pause is None else pause
    results = []
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=90), trust_env=True) as session:
        for name in tqdm(names, desc=f"{Fore.CYAN}Searching", unit="name"):
            if results:
                await asyncio.sleep(pause)
            results.append(await _ask(session, name, nvd_url, nvd_key, vulners_key))
    return results


def print_and_save(lookups):
    sections = []
    for lookup in lookups:
        print(f"\n{Style.BRIGHT}{Fore.CYAN}{lookup.query} ({lookup.source})")
        if lookup.problem:
            print(f"{Fore.RED}  [!] {lookup.problem}")
            sections.append(Section(lookup.query, [], [], note=f"Not searched: {lookup.problem}"))
            continue
        if not lookup.cves:
            print(f"{Fore.YELLOW}  [-] No CVEs mention all of these words. Try the name without the version.")
            sections.append(Section(lookup.query, [], [], note="No CVEs mention all of these words. That does not prove it is safe."))
            continue
        rows = []
        shown = choose(lookup.cves)
        for cve in shown:
            word, colour = cve.severity
            mark = "  USED BY ATTACKERS" if cve.exploited else ""
            print(f"  {cve.id:<18}{cve.score_text:<12}{word:<10}{cve.published}{Fore.RED}{mark}")
            print(f"      {cve.text}")
            rows.append([Link(cve.id, f"https://nvd.nist.gov/vuln/detail/{cve.id}"), Tag(cve.score_text, colour), Tag(word, colour),
                         Tag("Yes", "red") if cve.exploited else "", cve.published, cve.text])
        note = f"Showing {len(shown)} of {lookup.total}. A CVE that mentions the name does not prove that your version has the flaw."
        print(f"  {note}")
        sections.append(Section(lookup.query, ["CVE", "CVSS", "Severity", "Used by attackers", "Published", "Description"], rows, note=note))
    name = "_".join(lookup.query for lookup in lookups)
    path = save_report("cve", name, "CVE Report", "🛡️", sections, facts=[f"Source: {lookups[0].source}"], accent="red")
    print(f"\n{Fore.CYAN}[+] Report saved to: {path}")


def main(arguments):
    banners.show("cve_lookup")
    names = arguments
    if not names:
        text = input(f"{Fore.CYAN}Software to search, separated by commas (for example openssh 7.2, nginx): {Style.RESET_ALL}")
        names = [name.strip() for name in text.split(",") if name.strip()]
    if not names or any(name.startswith("-") for name in names):
        print(f"{Fore.RED}[!] Enter software names, for example: openssh 7.2")
        return 1
    nvd_key, vulners_key = _key("NVD_API_KEY"), _key("VULNERS_API_KEY")
    if len(names) > 1 and not (nvd_key or vulners_key):
        print(f"{Fore.YELLOW}[i] NVD allows one search every six seconds without a key.")
    lookups = asyncio.run(look_up(names, nvd_key=nvd_key, vulners_key=vulners_key))
    print_and_save(lookups) if any(not lookup.problem for lookup in lookups) else print(f"{Fore.RED}[!] {lookups[0].problem}")
    return 1 if any(lookup.problem for lookup in lookups) else 0


if __name__ == "__main__":
    run(main)
