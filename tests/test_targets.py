"""What may be scanned, and what a tool could mistake for an option."""
import pytest

from modules.targets import TargetError, parse_target


@pytest.mark.parametrize("text", [
    "", "   ", "-F", "--script=x", "-", ".", "..", "a b", "a;b", "a|b", "$(id)", "`id`", "a\nb", "user@example.com",
    "example.com/admin", "https://example.com/admin", "https://example.com/?q=1", "ftp://example.com", "http://",
    "https://user:pw@example.com", "example.com:0", "example.com:70000", "example.com:abc", "example.com:", "10.0.0.0/8",
    "999.1.1.1", "1.2.3", "-example.com", "example-.com", "exa_mple..com", "a" * 64 + ".com", ".".join(["abcdefgh"] * 30),
    "[::1", "::zz", "fe80::1%eth0",
])
def test_refused(text):
    with pytest.raises(TargetError):
        parse_target(text)


@pytest.mark.parametrize("text, host, port, scheme", [
    ("example.com", "example.com", None, None),
    ("  EXAMPLE.com.  ", "example.com", None, None),
    ("localhost", "localhost", None, None),
    ("_dmarc.example.com", "_dmarc.example.com", None, None),
    ("10.0.0.1", "10.0.0.1", None, None),
    ("10.0.0.1:8080", "10.0.0.1", 8080, None),
    ("example.com:443", "example.com", 443, None),
    ("::1", "::1", None, None),
    ("[2001:db8::1]:8443", "2001:db8::1", 8443, None),
    ("https://example.com/", "example.com", None, "https"),
    ("HTTP://Example.com:8000", "example.com", 8000, "http"),
    ("bücher.example", "xn--bcher-kva.example", None, None),
])
def test_accepted(text, host, port, scheme):
    target = parse_target(text)
    assert (target.host, target.port, target.scheme) == (host, port, scheme)


def test_netloc_and_url_keep_ipv6_brackets():
    target = parse_target("[::1]:81")
    assert target.netloc == "[::1]:81"
    assert str(target) == "[::1]:81"
    assert str(parse_target("https://example.com/")) == "https://example.com"


def test_message_repeats_no_raw_input_with_control_characters():
    with pytest.raises(TargetError) as error:
        parse_target("a\x1b[2Jb")
    assert "\x1b" not in str(error.value)
