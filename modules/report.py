"""Build every HTML report in one place, so that nothing is ever left unescaped."""

import html
import os
import re
import secrets
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from modules.text import clean_text

ROOT = Path(__file__).resolve().parent.parent
_COLOURS = {"cyan": "#00f3ff", "green": "#00ff9d", "yellow": "#ffa502", "red": "#ff4757", "purple": "#bd00ff", "blue": "#3d9bff",
            "grey": "#9aa0b5"}


@dataclass(frozen=True)
class Tag:
    """A coloured word, such as OPEN."""
    text: object
    colour: str


@dataclass(frozen=True)
class Link:
    text: object
    url: str


@dataclass(frozen=True)
class Section:
    """A table. A cell is text, a number, a Tag, a Link or a list of texts."""
    heading: str
    columns: list
    rows: list
    note: str = ""


def results_folder() -> Path:
    """Where reports go. The web server chooses the folder for its scans."""
    return Path(os.environ.get("XRECON_RESULTS_DIR") or ROOT / "data" / "results")


def new_file(kind: str, target: str, extension: str, folder: Path | None = None) -> Path:
    """A file name that is safe, and unique even within one second."""
    folder = Path(folder or results_folder())
    folder.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w.-]", "_", str(target))[:80].strip(".") or "report"
    return folder / f"{kind}_{safe}_{datetime.now():%Y%m%d_%H%M%S}_{secrets.token_hex(3)}.{extension}"


def save_report(kind: str, target: str, title: str, icon: str, sections: list[Section], facts=(), accent: str = "cyan",
                folder: Path | None = None, host: str = "") -> str:
    """Write a report and return its path. The file is named after `host`, or else after the target."""
    path = new_file(kind, host or target, "html", folder)
    with open(path, "x", encoding="utf-8") as file:
        file.write(render(title, icon, target, sections, facts, accent))
    return str(path)


def render(title: str, icon: str, target: str, sections: list[Section], facts=(), accent: str = "cyan") -> str:
    badges = [f"🎯 Target: {clean_text(target)}", *facts, f"📅 {datetime.now():%Y-%m-%d %H:%M:%S}"]
    return _PAGE.format(
        title=_escape(title), target=_escape(target), icon=_escape(icon), accent=_COLOURS[accent],
        badges="".join(f'<div class="badge">{_escape(badge)}</div>' for badge in badges),
        sections="".join(map(_section, sections)))


def _escape(value) -> str:
    return html.escape(clean_text(value), quote=True)


def _section(section: Section) -> str:
    head = "".join(f"<th>{_escape(column)}</th>" for column in section.columns)
    rows = "".join("<tr>" + "".join(f"<td>{_cell(cell)}</td>" for cell in row) + "</tr>" for row in section.rows)
    note = f"<p>{_escape(section.note)}</p>" if section.note else ""
    table = f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>" if section.rows else ""
    return f"<section><h2>{_escape(section.heading)}</h2>{note}{table}</section>"


def _cell(cell) -> str:
    if isinstance(cell, Tag):
        return f'<span class="tag" style="color:{_COLOURS[cell.colour]}">{_escape(cell.text)}</span>'
    if isinstance(cell, Link):
        if re.match(r"https?://", cell.url):
            return f'<a href="{_escape(cell.url)}" target="_blank" rel="noopener noreferrer">{_escape(cell.text)}</a>'
        return _escape(cell.text)
    if isinstance(cell, (list, tuple)):
        return "<br>".join(map(_escape, cell))
    return _escape("" if cell is None else cell)


_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} - {target}</title>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background: linear-gradient(135deg, #0a0e27 0%, #1a1f3a 100%);
  color: #e0e0e0; padding: 2rem; min-height: 100vh; line-height: 1.5; }}
.container {{ max-width: 1100px; margin: 0 auto; background: rgba(255,255,255,.03); border: 1px solid {accent}4d; border-radius: 16px;
  padding: 2rem; box-shadow: 0 8px 32px rgba(0,0,0,.3); }}
header {{ display: flex; align-items: center; gap: 1rem; border-bottom: 2px solid {accent}; padding-bottom: 1.5rem; margin-bottom: 2rem; }}
.icon {{ font-size: 2.5rem; }}
h1 {{ color: {accent}; font-size: 1.75rem; }}
.badges {{ display: flex; gap: 1rem; margin-bottom: 2rem; flex-wrap: wrap; }}
.badge {{ padding: .5rem 1rem; background: {accent}1a; border: 1px solid {accent}4d; border-radius: 8px; font-size: .85rem;
  overflow-wrap: anywhere; }}
section {{ margin-bottom: 2rem; padding: 1.5rem; background: rgba(0,0,0,.2); border-radius: 12px;
  border: 1px solid rgba(255,255,255,.05); overflow-x: auto; }}
h2 {{ color: {accent}; font-size: 1.15rem; margin-bottom: 1rem; overflow-wrap: anywhere; }}
section p {{ color: #b9bfd3; margin-bottom: 1rem; }}
table {{ width: 100%; border-collapse: collapse; }}
th {{ text-align: left; padding: .75rem 1rem; background: {accent}1a; color: {accent}; text-transform: uppercase;
  font-size: .75rem; letter-spacing: .05em; }}
td {{ padding: .75rem 1rem; border-bottom: 1px solid rgba(255,255,255,.05); vertical-align: top; overflow-wrap: anywhere; }}
a {{ color: #00f3ff; }}
.tag {{ font-weight: bold; white-space: nowrap; }}
footer {{ padding-top: 1rem; border-top: 1px solid rgba(255,255,255,.1); text-align: center; color: #8a90a6; font-size: .85rem; }}
</style>
</head>
<body>
<div class="container">
<header><span class="icon">{icon}</span><h1>{title}</h1></header>
<div class="badges">{badges}</div>
{sections}
<footer>Generated by <strong>X-Recon</strong> | Created by Muhammad Izaz Haider</footer>
</div>
</body>
</html>
"""
