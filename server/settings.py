"""The user's choices, and the API keys in `.env`.

Keys are read again each time, so a new key works without a restart. They
never leave the server: the page only learns whether a key is set.
"""

import json
import os
import re
import tempfile
from pathlib import Path

from dotenv import dotenv_values

from server.providers import PROVIDERS

ROOT = Path(__file__).resolve().parent.parent
_PLACEHOLDERS = {"your_api_key", "your_api_key_here", "your_key_here"}
_KEY_VALUE = re.compile(r"[^\s'\"#\\$]+")


def _choice(value):
    return isinstance(value, str) and (value == "" or value in PROVIDERS)


def _model(value):
    return isinstance(value, str) and len(value) <= 200 and value.isprintable()


def _number(low, high):
    return lambda value: type(value) is int and low <= value <= high


# name -> (default, test, what to tell the user)
_FIELDS = {
    "provider": ("", _choice, "Choose a provider from the list"),
    "model": ("", _model, "This is not a model name"),
    "module_minutes": (30, _number(1, 240), "The time limit must be from 1 to 240 minutes"),
    "directory_rate": (10, _number(1, 100), "The speed must be from 1 to 100 requests a second"),
}


class Settings:
    provider: str
    model: str
    module_minutes: int
    directory_rate: int

    def __init__(self, data_dir: Path = ROOT / "data", env_file: Path = ROOT / ".env"):
        self.file = Path(data_dir) / "settings.json"
        self.env_file = Path(env_file)
        saved = self._read()
        for name, (default, test, _) in _FIELDS.items():
            value = saved.get(name, default)
            setattr(self, name, value if test(value) else default)
        _owner_only(self.env_file)

    def _read(self) -> dict:
        try:
            saved = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return saved if isinstance(saved, dict) else {}

    def change(self, **changes) -> None:
        """Check everything first, then save. Raises ValueError."""
        for name, value in changes.items():
            if name not in _FIELDS:
                raise ValueError(f"There is no setting called {name}")
            _, test, message = _FIELDS[name]
            if not test(value):
                raise ValueError(message)
        if changes.get("provider", self.provider) != self.provider:
            changes.setdefault("model", "")  # model names differ between providers
        for name, value in changes.items():
            setattr(self, name, value)
        write_file(self.file, json.dumps({name: getattr(self, name) for name in _FIELDS}, indent=2) + "\n")

    def key(self, name: str) -> str:
        """A value from the environment or `.env`; empty when it is not set."""
        value = os.environ.get(name)
        if value is None:
            value = dotenv_values(self.env_file).get(name)
        value = (value or "").strip()
        return "" if value.lower() in _PLACEHOLDERS else value

    def public(self) -> dict:
        """What the page may know."""
        return {
            **{name: getattr(self, name) for name in _FIELDS},
            "providers": [{
                "id": provider.id, "name": provider.name, "note": provider.note, "local": provider.local,
                "key_name": provider.key_name, "key_set": bool(provider.key_name and self.key(provider.key_name)),
                "ready": provider.ready(self),
            } for provider in PROVIDERS.values()],
        }


def write_env_value(path: Path, name: str, value: str) -> None:
    """Set one line of `.env` and leave the others as they are."""
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name) or not _KEY_VALUE.fullmatch(value):
        raise ValueError("This does not look like a key: it contains spaces or special characters")
    path = Path(path)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    line = f"{name}={value}"
    places = [n for n, old in enumerate(lines) if re.match(rf"\s*(?:export\s+)?{name}\s*=", old)]
    if places:
        lines[places[0]] = line
        lines = [old for n, old in enumerate(lines) if n not in places[1:]]
    else:
        lines.append(line)
    write_file(path, "\n".join(lines) + "\n")


def write_file(path: Path, text: str) -> None:
    """Replace a file in one step. Only its owner can read the new one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as file:
            file.write(text)
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def _owner_only(path: Path) -> None:
    if os.name == "nt":
        return
    try:
        if path.stat().st_mode & 0o077:
            path.chmod(0o600)
    except OSError:
        pass  # no file yet, or a disk without file rights
