import asyncio

import pytest
from aiohttp import web

from modules import cve_lookup


def nvd_entry(number, *, score=None, metric="cvssMetricV31", published="2024-01-01T00:00:00.000", exploited=None, status="Analyzed", text="A flaw"):
    metrics = {}
    if score is not None:
        metrics[metric] = [{"type": "Secondary", "cvssData": {"baseScore": 1.0, "baseSeverity": "LOW"}},
                           {"type": "Primary", "cvssData": {"baseScore": score, "baseSeverity": "HIGH"}}]
    entry = {"id": f"CVE-2024-{number}", "vulnStatus": status, "published": published, "metrics": metrics,
             "descriptions": [{"lang": "es", "value": "Un fallo"}, {"lang": "en", "value": text}]}
    if exploited:
        entry["cisaExploitAdd"] = exploited
    return {"cve": entry}


def answer(entries):
    return {"totalResults": len(entries), "vulnerabilities": entries}


def test_highest_score_first_and_missing_is_not_zero():
    found = cve_lookup.read_nvd(answer([nvd_entry(1, score=5.0), nvd_entry(2), nvd_entry(3, score=9.8), nvd_entry(4, score=0.0)]))
    assert [(cve.id, cve.score_text) for cve in cve_lookup.choose(found)] == [
        ("CVE-2024-3", "9.8"), ("CVE-2024-1", "5.0"), ("CVE-2024-4", "0.0"), ("CVE-2024-2", "not scored")]


def test_known_exploited_flaws_come_first():
    found = cve_lookup.read_nvd(answer([nvd_entry(1, score=9.8), nvd_entry(2, score=7.0, exploited="2024-05-01")]))
    first = cve_lookup.choose(found)[0]
    assert first.id == "CVE-2024-2" and first.exploited


def test_new_flaws_without_a_score_stay_visible():
    entries = [nvd_entry(n, score=9.0) for n in range(100, 150)]
    entries += [nvd_entry(200 + n, published=f"2026-12-{n + 1:02d}T00:00:00.000") for n in range(8)]
    shown = cve_lookup.choose(cve_lookup.read_nvd(answer(entries)))
    assert len(shown) == 20
    assert [cve.id for cve in shown if cve.score is None] == [f"CVE-2024-{n}" for n in (207, 206, 205, 204, 203)]


def test_english_text_main_score_and_no_rejected_entries():
    found = cve_lookup.read_nvd(answer([nvd_entry(1, score=7.5, text="Buffer\x1b[2J overflow"), nvd_entry(2, status="Rejected")]))
    assert len(found) == 1 and found[0].score == 7.5 and found[0].text == "Buffer overflow"


@pytest.mark.parametrize("metric", ["cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2"])
def test_every_score_version_is_read(metric):
    assert cve_lookup.read_nvd(answer([nvd_entry(1, score=6.1, metric=metric)]))[0].score == 6.1


@pytest.mark.parametrize("body", [{}, {"vulnerabilities": None}, [], {"vulnerabilities": [{}, {"cve": {}}, 5]}])
def test_an_unexpected_answer_does_not_crash(body):
    assert cve_lookup.read_nvd(body) == []


def test_vulners_answer():
    body = {"result": "OK", "data": {"search": [{"_source": {"id": "CVE-2024-1", "description": "Text", "cvss": {"score": 8.1}, "published": "2024-02-02"}},
                                               {"id": "CVE-2024-2", "title": "T", "cvss": {"score": 0.0}}]}}
    found = cve_lookup.read_vulners(body)
    assert [(cve.id, cve.score_text) for cve in found] == [("CVE-2024-1", "8.1"), ("CVE-2024-2", "not scored")]


class Service:
    """NVD on this computer."""

    def __init__(self, status=200, body=None):
        self.status, self.body, self.asked = status, body if body is not None else answer([nvd_entry(1, score=9.8)]), []

    async def __aenter__(self):
        async def handle(request):
            self.asked.append((asyncio.get_running_loop().time(), request))
            return web.json_response(self.body, status=self.status)
        app = web.Application()
        app.router.add_get("/", handle)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        await web.TCPSite(self.runner, "127.0.0.1", 0).start()
        self.url = f"http://127.0.0.1:{self.runner.addresses[0][1]}/"
        return self

    async def __aexit__(self, *_):
        await self.runner.cleanup()


def look_up(service, names, **options):
    async def go():
        async with service:
            return await cve_lookup.look_up(names, nvd_url=service.url, **options)
    return asyncio.run(go())


def test_the_search_words_reach_nvd():
    service = Service()
    result, = look_up(service, ["openssh 7.2p2+x"], pause=0)
    assert result.cves[0].id == "CVE-2024-1" and not result.problem
    assert service.asked[0][1].query["keywordSearch"] == "openssh 7.2p2+x"


def test_waiting_between_searches_but_not_after_the_last():
    service = Service()
    started = asyncio.new_event_loop().time()
    look_up(service, ["a", "b", "c"], pause=0.2)
    times = [moment for moment, _ in service.asked]
    assert len(times) == 3 and all(later - earlier >= 0.19 for earlier, later in zip(times, times[1:]))
    assert asyncio.new_event_loop().time() - started < 1.5


def test_the_pause_depends_on_the_key():
    assert cve_lookup.pause_for("") == 6.0 and cve_lookup.pause_for("key") < 1


@pytest.mark.parametrize("status, word", [(403, "slow"), (429, "slow"), (503, "503")])
def test_an_error_is_not_the_same_as_no_flaws(status, word):
    result, = look_up(Service(status), ["openssh"], pause=0)
    assert result.problem and word in result.problem and result.cves == []


def test_nothing_reachable():
    result, = asyncio.run(cve_lookup.look_up(["openssh"], nvd_url="http://127.0.0.1:1/", pause=0))
    assert "reach" in result.problem


def test_the_report_escapes_text_from_the_database(tmp_path, monkeypatch):
    monkeypatch.setenv("XRECON_RESULTS_DIR", str(tmp_path))
    cves = cve_lookup.read_nvd(answer([nvd_entry(1, score=9.8, text="<script>alert(1)</script>")]))
    cve_lookup.print_and_save([cve_lookup.Lookup("<img src=x>", "NVD", cves, 1, "")])
    text = next(tmp_path.iterdir()).read_text(encoding="utf-8")
    assert "<script" not in text and "<img" not in text
