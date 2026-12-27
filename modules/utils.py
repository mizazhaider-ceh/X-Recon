"""Shared by all scan modules: colours, checks, saving and ending."""

import html as _html
import json
import os
import re
import sys

from dotenv import dotenv_values
from rich.console import Console
from rich.panel import Panel
from rich.theme import Theme

from modules.report import ROOT, Section, new_file, render, results_folder
from modules.targets import TargetError, parse_target

_BROWSER = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"


def _esc(text) -> str:
    """Escape untrusted strings for safe HTML embedding."""
    if text is None:
        return ""
    return _html.escape(str(text), quote=True)


def _safe_filename(value: str) -> str:
    """Strip characters that are unsafe in a filename."""
    return re.sub(r"[^\w.\-]", "_", str(value))

# --- Centralized UI ---
class RichConsole:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            custom_theme = Theme({
                "info": "cyan",
                "warning": "yellow",
                "error": "bold red",
                "success": "bold green",
                "header": "bold magenta",
                "highlight": "bold white"
            })
            cls._instance.console = Console(theme=custom_theme)
        return cls._instance

    @classmethod
    def get_console(cls):
        return cls().console

    @classmethod
    def print_banner(cls, title):
        console = cls.get_console()
        console.print(Panel(f"[header]{title}[/header]", expand=False, border_style="cyan"))

# --- Input Validation ---
class InputValidator:
    @staticmethod
    def validate_ip(ip_str):
        pattern = r"^(?:(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\.){3}(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)$"
        return bool(re.match(pattern, ip_str))

    @staticmethod
    def validate_domain(domain_str):
        pattern = r"^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}$"
        return bool(re.match(pattern, domain_str))

    @staticmethod
    def validate_port_range(port_str):
        try:
            if '-' in port_str:
                start, end = map(int, port_str.split('-'))
                return 0 < start <= end <= 65535, (start, end)
            else:
                port = int(port_str)
                return 0 < port <= 65535, (port, port)
        except ValueError:
            return False, None

# --- Result Saving ---
class ResultSaver:
    def __init__(self, module_name):
        self.module_name = module_name
        self.results_dir = str(results_folder())

    def save_text(self, identifier, content_lines):
        """Save lines of text as an HTML report."""
        path = new_file(self.module_name, identifier, "html", self.results_dir)
        path.write_text(self._generate_html_report(identifier, content_lines), encoding="utf-8")
        return str(path)

    def _generate_html_report(self, identifier, content_lines):
        """The report page. Every line is escaped."""
        lines = content_lines if isinstance(content_lines, list) else str(content_lines).splitlines()
        title = self.module_name.replace("_", " ").title()
        return render(title, "🔍", identifier, [Section("Results", ["Line"], [[line] for line in lines])])

    def save_json(self, identifier, data_dict):
        path = new_file(self.module_name, identifier, "json", self.results_dir)
        path.write_text(json.dumps(data_dict, indent=4, ensure_ascii=False), encoding="utf-8")
        return str(path)

# --- Web requests ---
def user_agent() -> str:
    """Many bug bounty programmes ask for a user agent of their own."""
    return (os.environ.get("XRECON_USER_AGENT") or dotenv_values(ROOT / ".env").get("XRECON_USER_AGENT") or _BROWSER).strip()


async def read_up_to(content, limit: int) -> bytes:
    """The start of a web page. `content.read(limit)` alone stops at the first piece that arrives."""
    parts, size = [], 0
    while size < limit and (part := await content.read(limit - size)):
        parts.append(part)
        size += len(part)
    return b"".join(parts)


# --- Running a module ---
def run(main) -> None:
    """Run a module's `main(arguments)` and end with its exit code.

    The web dashboard only sees the exit code: 0 is done, 1 is failed.
    """
    try:
        code = main(sys.argv[1:])
    except TargetError as error:
        print(f"[!] {error}")
        code = 1
    except (KeyboardInterrupt, EOFError):
        print("\n[!] Stopped")
        code = 1
    sys.exit(code)


def domain_of(text: str) -> str:
    """The domain name in what the user typed, without `www.`."""
    target = parse_target(text)
    if ":" in target.host or target.host.replace(".", "").isdigit():
        raise TargetError("This module needs a domain name, not an IP address")
    return target.host.removeprefix("www.")
