import pytest

from modules.targets import parse_target
from server import catalog


def test_every_module_file_exists():
    for module in catalog.MODULES.values():
        assert (catalog.MODULES_DIR / f"{module.id}.py").is_file(), module.id


def test_only_listed_modules_can_be_started():
    assert set(catalog.MODULES) == {
        "port_scanner", "service_detector", "subdomain_scanner", "dir_bruteforcer",
        "email_harvester", "cve_lookup", "dns_scanner", "nmap_scanner",
    }


def test_nmap_card_is_unavailable_without_the_program(monkeypatch):
    monkeypatch.setattr(catalog.shutil, "which", lambda name: None)
    card = next(card for card in catalog.public_list() if card["id"] == "nmap_scanner")
    assert card["available"] is False and "nmap" in card["missing"]


def test_cards_do_not_promise_what_the_module_does_not_do():
    cards = {card["id"]: card for card in catalog.public_list()}
    assert "OS detection" not in cards["nmap_scanner"]["description"]
    assert "found services" not in cards["cve_lookup"]["description"].lower()
    assert "passive" not in cards["subdomain_scanner"]["description"].lower()


def test_arguments_give_each_module_only_what_it_can_use():
    target = parse_target("https://example.com:8443")
    assert catalog.arguments(catalog.MODULES["port_scanner"], target, []) == ["example.com"]
    assert catalog.arguments(catalog.MODULES["dir_bruteforcer"], target, []) == ["https://example.com:8443"]
    assert catalog.arguments(catalog.MODULES["cve_lookup"], None, ["openssh 7.2", "nginx"]) == ["openssh 7.2", "nginx"]


def test_software_list():
    assert catalog.parse_software(" openssh 7.2, nginx 1.18.0 ,,") == ["openssh 7.2", "nginx 1.18.0"]
    for bad in ["-x", "a\x00b", "x" * 81, ",".join(f"tool{n}" for n in range(11))]:
        with pytest.raises(ValueError):
            catalog.parse_software(bad)
