"""Check that this computer has what X-Recon needs.

Standard library only: this has to work exactly when the packages are missing.
"""

import importlib.util
import shutil
import sys
from dataclasses import dataclass

OLDEST_PYTHON = (3, 11)
# Import name -> name on PyPI
PACKAGES = {
    "aiohttp": "aiohttp", "bs4": "beautifulsoup4", "colorama": "colorama", "dns": "dnspython", "fastapi": "fastapi",
    "idna": "idna", "psutil": "psutil", "dotenv": "python-dotenv", "nmap": "python-nmap", "whois": "python-whois",
    "rich": "rich", "tqdm": "tqdm", "uvicorn": "uvicorn", "websockets": "websockets",
}


@dataclass(frozen=True)
class Problem:
    name: str
    message: str
    fatal: bool


def running_python() -> tuple[int, int]:
    return sys.version_info[:2]


def check() -> list[Problem]:
    """Everything that is missing. Fatal problems stop X-Recon from starting."""
    problems = []
    if running_python() < OLDEST_PYTHON:
        wanted = ".".join(map(str, OLDEST_PYTHON))
        have = ".".join(map(str, running_python()))
        problems.append(Problem("Python", f"X-Recon needs Python {wanted} or newer. This is Python {have}.", True))
    for module, package in PACKAGES.items():
        if importlib.util.find_spec(module) is None:
            problems.append(Problem(
                package, f"The package {package} is missing. Run: pip install -r requirements.txt", True))
    if shutil.which("nmap") is None:
        problems.append(Problem(
            "nmap", "nmap is not installed, so the nmap scan is off. Get it with: sudo apt install nmap, "
                    "or from nmap.org/download", False))
    return problems


def report(problems: list[Problem]) -> None:
    for problem in problems:
        print(f"[{'x' if problem.fatal else '!'}] {problem.message}")
    if not problems:
        print("[ok] Everything X-Recon needs is installed.")
