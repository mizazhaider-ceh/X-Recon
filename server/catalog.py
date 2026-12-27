"""The scan modules that the web dashboard may start. Nothing else can run."""

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from modules.targets import Target

MODULES_DIR = Path(__file__).resolve().parent.parent / "modules"

_SOFTWARE = re.compile(r"[A-Za-z0-9][\w .+:/()-]{0,79}")
_MAX_SOFTWARE = 10


@dataclass(frozen=True)
class Module:
    id: str
    icon: str
    name: str
    description: str
    input: str = "host"          # "host", "url" or "software"
    program: str | None = None   # an outside program it cannot work without
    install: str = ""
    selected: bool = False       # ticked when the page opens


MODULES = {module.id: module for module in (
    Module("port_scanner", "🚀", "Fast port scan", "Checks the 100 most common TCP ports", selected=True),
    Module("service_detector", "🔍", "Service detect", "Reads the greeting text of common services", selected=True),
    Module("subdomain_scanner", "🌐", "Subdomain finder", "Tries 5,000 common names, and spots domains that answer to everything"),
    Module("dir_bruteforcer", "📂", "Directory finder", "Looks for common web paths at a gentle speed", input="url"),
    Module("email_harvester", "📧", "Email finder", "Finds public email addresses through web search"),
    Module("cve_lookup", "🛡️", "CVE lookup", "Searches known flaws by software name", input="software"),
    Module("dns_scanner", "🧠", "WHOIS and DNS", "Domain records and registration details"),
    Module("nmap_scanner", "🕸️", "Fast nmap scan", "nmap's quick mode: its 100 most common ports",
           program="nmap", install="sudo apt install nmap, or see nmap.org/download"),
)}


def public_list() -> list[dict]:
    """What the page needs to draw the module cards."""
    cards = []
    for module in MODULES.values():
        available = module.program is None or shutil.which(module.program) is not None
        cards.append({
            "id": module.id, "icon": module.icon, "name": module.name, "description": module.description,
            "input": module.input, "selected": module.selected, "available": available,
            "missing": "" if available else f"{module.program} is not installed: {module.install}",
        })
    return cards


def arguments(module: Module, target: Target | None, software: list[str]) -> list[str]:
    """The command-line arguments for one module."""
    if module.input == "software":
        return list(software)
    assert target is not None
    return [str(target) if module.input == "url" else target.host]


def parse_software(text: str) -> list[str]:
    """Split `openssh 7.2, nginx` into names, refusing anything odd."""
    names = [name.strip() for name in text.split(",") if name.strip()]
    if len(names) > _MAX_SOFTWARE:
        raise ValueError(f"Search for at most {_MAX_SOFTWARE} software names at once")
    for name in names:
        if not _SOFTWARE.fullmatch(name):
            raise ValueError("Write software names like: openssh 7.2, nginx 1.18")
    return names
