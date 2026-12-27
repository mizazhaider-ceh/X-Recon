"""Read what the user typed as a target, and refuse anything that is not one.

A target is passed to other programs, so it must never look like an option
(`-F`), hold a path, or carry a user name.
"""

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import urlsplit

import idna

_LABEL = re.compile(r"[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?")
_UNSAFE = re.compile(r"[\s\x00-\x1f\x7f-\x9f;|&$`<>\\\"'(){}*!,]")


class TargetError(ValueError):
    """The text is not a target. The message is written for the user."""


@dataclass(frozen=True)
class Target:
    host: str
    port: int | None = None
    scheme: str | None = None

    @property
    def netloc(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return host if self.port is None else f"{host}:{self.port}"

    def __str__(self) -> str:
        return f"{self.scheme}://{self.netloc}" if self.scheme else self.netloc


def parse_target(text: str) -> Target:
    """Accept a name or an address, with an optional port and http(s)://."""
    text = text.strip()
    if not text:
        raise TargetError("Enter a target, for example example.com")
    if _UNSAFE.search(text):
        raise TargetError("A target cannot contain spaces or special characters")
    if text.startswith("-"):
        raise TargetError("A target must start with a letter or a digit")

    scheme = None
    if "://" in text:
        parts = urlsplit(text)
        scheme = parts.scheme.lower()
        if scheme not in ("http", "https"):
            raise TargetError("Only http:// and https:// links are understood")
        if parts.path not in ("", "/") or parts.query or parts.fragment:
            raise TargetError("Leave out the part after the name, for example https://example.com")
        text = parts.netloc
    if "/" in text:
        raise TargetError("Enter one name or address, without a path or a range")
    if "@" in text:
        raise TargetError("A target cannot contain a user name")

    host, port = _split_port(text)
    return Target(_check_host(host), port, scheme)


def _split_port(text: str) -> tuple[str, int | None]:
    if text.startswith("["):
        host, closed, rest = text[1:].partition("]")
        if not closed or (rest and not rest.startswith(":")):
            raise TargetError("Write an IPv6 address with a port as [address]:port")
        if ":" not in host:
            raise TargetError("Square brackets are only for IPv6 addresses")
        return host, _check_port(rest[1:]) if rest else None
    if text.count(":") == 1:
        host, _, port = text.partition(":")
        return host, _check_port(port)
    return text, None


def _check_port(text: str) -> int:
    if text.isascii() and text.isdigit() and 1 <= int(text[:6]) <= 65535:
        return int(text)
    raise TargetError("The port must be a number from 1 to 65535")


def _check_host(host: str) -> str:
    if ":" in host:
        try:
            if "%" in host:
                raise ValueError
            return str(ipaddress.IPv6Address(host))
        except ValueError:
            raise TargetError("This is not a valid IPv6 address") from None

    host = host.removesuffix(".").lower()
    if not host.isascii():
        try:
            host = idna.encode(host, uts46=True).decode("ascii")
        except idna.IDNAError:
            raise TargetError("This name contains letters that are not allowed in a domain") from None
    labels = host.split(".")
    if labels[-1].isdigit():
        try:
            return str(ipaddress.IPv4Address(host))
        except ValueError:
            raise TargetError("This is not a valid IP address") from None
    if len(host) > 253 or not all(_LABEL.fullmatch(label) for label in labels):
        raise TargetError("This is not a valid name, for example example.com")
    return host
