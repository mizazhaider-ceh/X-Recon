"""Make text from strangers safe to print. Banners and pages can hold anything."""

import re

_TERMINAL_CODES = re.compile(
    r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?"     # window titles
    r"|\x1b\[[0-?]*[ -/]*[@-~]"               # colours, cursor moves
    r"|\x1b[@-Z\\^_]")
_CONTROL = re.compile(r"[\x00-\x08\x0e-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def clean_text(value, longest: int = 4000) -> str:
    """One line of plain text: no colours, cursor moves or control characters."""
    text = str(value)
    cut = len(text) > longest
    text = _CONTROL.sub("", _TERMINAL_CODES.sub("", text[:longest]))
    text = re.sub(r"[\r\n\x0b\x0c]+", " ", text).replace("\t", "    ").strip()
    return text + "…" if cut else text
