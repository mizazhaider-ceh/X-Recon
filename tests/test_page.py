"""The dashboard in a real browser."""
import asyncio
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from server import catalog
from server.catalog import Module
from tests.browser import Browser, find_chrome
from tests.fake_provider import FakeProvider

ROOT = Path(__file__).resolve().parent.parent
needs_chrome = pytest.mark.skipif(find_chrome() is None, reason="Chrome is not installed")
TEXT = "document.body.innerText"


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is not installed")
def test_scripts_without_a_page():
    files = sorted(str(path) for path in (ROOT / "tests" / "js").glob("*.test.mjs"))
    result = subprocess.run(["node", "--test", *files], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert result.returncode == 0, result.stdout[-4000:]


def visit(dashboard, tmp_path, conversation, size=(1400, 900)):
    async def go():
        async with Browser(tmp_path / "chrome", size) as page:
            await page.open(dashboard.app.state.access.new_launch_link())
            await page.until("!!document.querySelector('.status-dot.online')")
            result = await conversation(page)
            assert not page.problems, page.problems
            return result, page
    return asyncio.run(asyncio.wait_for(go(), 90))


@pytest.fixture
def cards(monkeypatch):
    """The page asks for the module list; give it the test modules."""
    def public_list():
        return [{"id": name, "icon": "🧪", "name": name, "description": "test", "input": "host", "selected": name == "echo",
                 "available": name != "asks", "missing": "asks is not installed: do this"} for name in ("echo", "slow", "fails", "asks")]
    monkeypatch.setattr(catalog, "public_list", public_list)


async def start(page, target, module):
    await page.run("location.hash = '#scanner'")
    await page.type("#scan-target", target)
    await page.until("document.querySelectorAll('.module-checkbox').length > 1")
    await page.run(f"document.querySelectorAll('.module-checkbox').forEach(box => {{ box.checked = box.value === '{module}'; }})")
    await page.click("#btn-launch-scan")


@needs_chrome
def test_every_page_loads_only_from_this_computer(dashboard, tmp_path):
    async def go(page):
        for name in ("scanner", "reports", "ai", "settings", "dashboard"):
            await page.run(f"location.hash = '#{name}'")
            await page.until(f"document.querySelector('.nav-link.active')?.dataset.route === '{name}'")
            await asyncio.sleep(0.3)
        loaded = "Promise.all(['700 16px Orbitron', '400 16px \"JetBrains Mono\"'].map(font => document.fonts.load(font))).then(all => all.every(faces => faces.length))"
        assert await page.run(loaded)
        return [url for url in page.requests if not url.startswith((dashboard.base, f"ws://127.0.0.1:{dashboard.port}", "data:", "blob:"))]
    outside, _ = visit(dashboard, tmp_path, go)
    assert outside == []


@needs_chrome
def test_a_scan_from_start_to_finish(dashboard, tmp_path, cards):
    async def go(page):
        await start(page, "127.0.0.1", "echo")
        await page.until("document.querySelector('dialog[open]')?.innerText.includes('127.0.0.1')")
        assert dashboard.app.state.runner.snapshot()["state"] == "idle"   # nothing runs before the answer
        await page.click("dialog[open] .btn-primary")
        await page.until(f"location.hash === '#dashboard' && {TEXT}.includes('argument 127.0.0.1')")
        await page.until("document.querySelector('#scan-status-text').textContent.startsWith('Finished')")
        # A second scan of the same target asks nothing
        await start(page, "127.0.0.1", "fails")
        await page.until(f"{TEXT}.includes('could not resolve the name')")
        await page.until("document.querySelector('#scan-status-text').textContent.includes('1 of 1')")
        assert "successfully" not in await page.run(TEXT)
    visit(dashboard, tmp_path, go)
    assert dashboard.app.state.runner.snapshot()["scan"] == 2


@needs_chrome
def test_saying_no_starts_nothing(dashboard, tmp_path, cards):
    async def go(page):
        await start(page, "127.0.0.1", "echo")
        await page.click("dialog[open] .btn-secondary")
        await page.until("!document.querySelector('dialog[open]')")
        await asyncio.sleep(0.3)
    visit(dashboard, tmp_path, go)
    assert dashboard.app.state.runner.snapshot()["scan"] == 0


@needs_chrome
def test_stop_shows_stopped_only_when_it_is_true(dashboard, tmp_path, cards):
    async def go(page):
        await start(page, "127.0.0.1", "slow")
        await page.click("dialog[open] .btn-primary")
        await page.until(f"{TEXT}.includes('helper ')")
        await page.click("#btn-stop-scan")
        await page.until("document.querySelector('#scan-status-text').textContent.startsWith('Stopped')")
        return dashboard.app.state.runner.snapshot()["state"]
    state, _ = visit(dashboard, tmp_path, go)
    assert state == "stopped"


@needs_chrome
def test_visiting_pages_does_not_multiply_clicks(dashboard, tmp_path, cards):
    async def go(page):
        for _ in range(4):
            await page.run("location.hash = '#reports'")
            await asyncio.sleep(0.1)
            await page.run("location.hash = '#dashboard'")
            await asyncio.sleep(0.1)
        await page.type("#quick-target", "127.0.0.1")
        await page.click("#btn-quick-scan")
        await page.click("dialog[open] .btn-primary")
        await page.until("document.querySelector('#scan-status-text').textContent.startsWith('Finished')")
        await asyncio.sleep(0.3)
    visit(dashboard, tmp_path, go)
    assert dashboard.app.state.runner.snapshot()["scan"] == 1


@needs_chrome
def test_an_unavailable_module_cannot_be_chosen(dashboard, tmp_path, cards):
    async def go(page):
        await page.run("location.hash = '#scanner'")
        await page.until("!!document.querySelector('.module-checkbox[value=asks]')")
        return await page.run("document.querySelector('.module-checkbox[value=asks]').disabled"), await page.run(TEXT)
    (disabled, text), _ = visit(dashboard, tmp_path, go)
    assert disabled is True and "asks is not installed: do this" in text


@needs_chrome
def test_software_has_its_own_box(dashboard, tmp_path, monkeypatch):
    dashboard.app.state.runner.modules["cve_lookup"] = Module("echo", "x", "CVE", "x", input="software")

    async def go(page):
        await page.run("location.hash = '#scanner'")
        await page.until("!!document.querySelector('.module-checkbox[value=cve_lookup]')")
        assert await page.run("document.querySelector('#software-group').hidden")
        await page.run("document.querySelectorAll('.module-checkbox').forEach(box => { if (box.checked !== (box.value === 'cve_lookup')) box.click(); })")
        assert not await page.run("document.querySelector('#software-group').hidden")
        await page.type("#scan-software", "openssh 7.2, nginx")
        await page.click("#btn-launch-scan")
        await page.until(f"{TEXT}.includes('argument openssh 7.2') && {TEXT}.includes('argument nginx')")
    try:
        visit(dashboard, tmp_path, go)
    finally:
        del dashboard.app.state.runner.modules["cve_lookup"]


@needs_chrome
def test_reports_with_strange_names(dashboard, tmp_path):
    folder = dashboard.data / "results"
    (folder / "portscan_a.example_20260101_000000_abcdef.html").write_text("<h1>My report</h1><script>document.title='ran'</script>")

    async def go(page):
        await page.run("location.hash = '#reports'")
        await page.until("document.querySelectorAll('.report-card').length === 1")
        # Names cannot hold HTML any more, so give the page one that does
        await page.run("""import('/static/js/api.js').then(({api}) => { api.getReports = async () =>
            [{name: '"><img src=x onerror="document.title=1">.html', size: 5, modified: 1796300000}]; })""")
        await page.click("#btn-refresh")
        await page.until("document.querySelector('.report-name')?.textContent.includes('<img')")
        assert not await page.run("!!document.querySelector('.report-card img')")
        await page.open(dashboard.base + "/reports/portscan_a.example_20260101_000000_abcdef.html")
        await page.until(f"{TEXT}.includes('My report')")
        title = await page.run("document.title")
        page.problems.clear()   # the browser reports the script that it refused to run
        return title
    title, _ = visit(dashboard, tmp_path, go)
    assert title != "ran"


@needs_chrome
def test_a_report_is_deleted_after_a_question(dashboard, tmp_path):
    path = dashboard.data / "results" / "a.html"
    path.write_text("x")

    async def go(page):
        await page.run("location.hash = '#reports'")
        await page.click(".report-card .btn-danger")
        await page.click("dialog[open] .btn-danger")
        await page.until("document.querySelectorAll('.report-card').length === 0")
    visit(dashboard, tmp_path, go)
    assert not path.exists()


@needs_chrome
def test_what_older_versions_stored_is_removed(dashboard, tmp_path):
    async def go(page):
        await page.run("localStorage.setItem('xrecon_state', '{\"lastTarget\":\"client.example\"}'); localStorage.setItem('xrecon_theme', 'green')")
        await page.open(dashboard.base + "/")
        await page.until("!!document.querySelector('#quick-target')")
        assert await page.run("document.body.classList.contains('theme-green')")
        await page.type("#quick-target", "client.example")
        return json.loads(await page.run("JSON.stringify(localStorage)"))
    stored, _ = visit(dashboard, tmp_path, go)
    assert stored == {"xrecon_theme": "green"}


@pytest.fixture
def provider(dashboard):
    fake = FakeProvider().start()
    dashboard.env_file.write_text(f"XRECON_AI_BASE_URL={fake.url}\nXRECON_AI_API_KEY={fake.key}\n")
    yield fake
    fake.stop()


@needs_chrome
def test_choose_a_provider_and_chat(dashboard, tmp_path, provider):
    async def go(page):
        await page.run("location.hash = '#settings'")
        await page.type("#setting-provider", "custom")
        await page.click("#btn-load-models")
        await page.until("document.querySelectorAll('#model-names option').length === 2")
        await page.type("#setting-model", "zeta")
        await page.type("#setting-rate", "7")
        await page.click("#btn-save-settings")
        await page.until(f"{TEXT}.includes('Settings saved')")
        assert provider.key not in await page.run("document.documentElement.outerHTML")
        await page.run("location.hash = '#ai'")
        await page.type("#chat-input", "hello")
        await page.click("#btn-send")
        await page.until(f"{TEXT}.includes('Hello café')")
        await page.until("!document.querySelector('#btn-send').hidden")
        assert "zeta" in await page.run(TEXT)
        # The conversation is still there after a visit to another page
        await page.run("location.hash = '#reports'")
        await asyncio.sleep(0.2)
        await page.run("location.hash = '#ai'")
        await page.until(f"{TEXT}.includes('Hello café')")
        assert await page.run("document.querySelectorAll('.msg').length") == 2
        provider.mode = "limit"
        await page.type("#chat-input", "again")
        await page.click("#btn-send")
        await page.until(f"{TEXT}.includes('limit of')")
    visit(dashboard, tmp_path, go)
    assert provider.requests[0]["model"] == "zeta"
    assert dashboard.app.state.settings.directory_rate == 7


@needs_chrome
def test_a_restarted_server_is_explained(dashboard, tmp_path):
    async def go(page):
        dashboard.app.state.access.session = "another session"   # as after a restart
        for watcher in list(dashboard.app.state.runner.watchers._watchers):
            watcher.put(None)
        await page.until(f"{TEXT}.toLowerCase().includes('from the terminal')")
        page.problems.clear()   # refused requests are expected here
    visit(dashboard, tmp_path, go)


@needs_chrome
def test_it_fits_on_a_narrow_screen(dashboard, tmp_path):
    async def go(page):
        wide = {}
        await page.send("Emulation.setDeviceMetricsOverride", width=390, height=800, deviceScaleFactor=1, mobile=True)
        for name in ("dashboard", "scanner", "reports", "ai", "settings"):
            await page.run(f"location.hash = '#{name}'")
            await asyncio.sleep(0.3)
            wide[name] = await page.run("document.documentElement.scrollWidth")
            assert await page.run("[...document.querySelectorAll('.nav-link')].every(link => link.getBoundingClientRect().width > 30)"), name
        return wide
    widths, _ = visit(dashboard, tmp_path, go)
    assert all(width <= 391 for width in widths.values()), widths


if os.environ.get("CI") and find_chrome() is None:
    raise RuntimeError("The automatic check must have Chrome, or these tests say nothing")


@needs_chrome
def test_a_hostile_page_on_another_port_gets_nothing(dashboard, tmp_path):
    """Browsers send the session cookie to every port of this computer, so the cookie alone is not enough."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from threading import Thread
    report = dashboard.data / "results" / "client.html"
    report.write_text("CLIENT SECRET")

    class Hostile(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<title>hostile</title>")

        def log_message(self, *_):
            pass
    server = ThreadingHTTPServer(("127.0.0.1", 0), Hostile)
    Thread(target=server.serve_forever, daemon=True).start()
    attack = """(async () => {
        const base = 'BASE', results = {};
        const attempt = async (name, work) => { try { results[name] = await work(); } catch { results[name] = 'refused'; } };
        await attempt('read', async () => (await fetch(base + '/api/reports', {credentials: 'include'})).text());
        await attempt('report', async () => (await fetch(base + '/reports/client.html', {credentials: 'include'})).text());
        await attempt('delete', async () => (await fetch(base + '/api/reports/client.html', {method: 'DELETE', credentials: 'include'})).status);
        await attempt('settings', async () => (await fetch(base + '/api/settings', {method: 'POST', mode: 'no-cors', credentials: 'include',
            body: '{"directory_rate": 99}'})).type);
        await attempt('frame', () => new Promise(done => { const f = document.createElement('iframe'); f.src = base + '/';
            f.onload = () => { try { done(f.contentDocument ? 'empty' : 'refused'); } catch { done('refused'); } }; document.body.append(f); }));
        for (const path of ['/ws/scan', '/ws/ai']) await attempt(path, () => new Promise((done, fail) => {
            const s = new WebSocket(base.replace('http', 'ws') + path); s.onmessage = m => done(m.data); s.onerror = fail; }));
        return JSON.stringify(results);
    })()""".replace("BASE", dashboard.base)

    async def go(page):
        await page.open(f"http://127.0.0.1:{server.server_port}/")
        results = json.loads(await page.run(attack))
        page.problems.clear()
        return results
    try:
        results, _ = visit(dashboard, tmp_path, go)
    finally:
        server.shutdown()
    assert {results[name] for name in ("read", "report", "delete", "/ws/scan", "/ws/ai")} == {"refused"}, results
    assert report.exists() and dashboard.app.state.settings.directory_rate == 10
