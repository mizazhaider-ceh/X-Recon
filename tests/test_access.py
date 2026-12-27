"""Only the person who started X-Recon may use the dashboard."""
import aiohttp
import pytest

EVIL = "https://evil.example"


def hello(ws):
    return ws.receive_json(timeout=5)


@pytest.mark.parametrize("path", ["/", "/api/status", "/api/stats", "/api/reports", "/api/modules", "/api/settings",
                                  "/static/js/main.js", "/reports/x.html", "/docs", "/openapi.json"])
def test_nothing_is_answered_without_a_session(dashboard, path):
    status, _, body = dashboard.request("GET", path, signed_in=False)
    assert status == 403
    assert "terminal" in body  # tells the person what to do


def test_the_owner_is_let_in(dashboard):
    assert dashboard.request("GET", "/")[0] == 200
    assert dashboard.request("GET", "/api/status")[0] == 200


def test_a_wrong_session_is_refused(dashboard):
    dashboard.cookies = {name: "x" * 43 for name in dashboard.cookies}
    assert dashboard.request("GET", "/api/status")[0] == 403


@pytest.mark.parametrize("host", ["evil.example", "evil.example:8000", "127.0.0.1.evil.example", "localhost.evil.example",
                                  "0.0.0.0", "", "127.0.0.1:8000@evil.example"])
def test_a_foreign_host_name_is_refused(dashboard, host):
    status, _, _ = dashboard.request("GET", "/api/reports", host=host or " ")
    assert status == 400


def test_localhost_works_as_a_name(dashboard):
    assert dashboard.request("GET", "/api/status", host=f"localhost:{dashboard.port}")[0] == 200


def test_no_other_website_is_approved(dashboard):
    _, headers, _ = dashboard.request("GET", "/api/reports", origin=EVIL)
    assert "Access-Control-Allow-Origin" not in headers
    status, headers, _ = dashboard.request("OPTIONS", "/api/reports/x.html", origin=EVIL,
                                           headers={"Access-Control-Request-Method": "DELETE"})
    assert status == 403 and "Access-Control-Allow-Origin" not in headers


@pytest.mark.parametrize("origin", [None, "null", EVIL, "http://127.0.0.1", "http://127.0.0.1:1", "https://127.0.0.1:{port}",
                                    "http://127.0.0.1:{port}.evil.example"])
def test_changes_need_the_exact_origin(dashboard, origin):
    (dashboard.data / "results" / "a.html").write_text("x")
    origin = origin and origin.format(port=dashboard.port)
    assert dashboard.request("DELETE", "/api/reports/a.html", origin=origin)[0] == 403
    assert (dashboard.data / "results" / "a.html").exists()


def test_changes_from_the_page_itself_work(dashboard):
    (dashboard.data / "results" / "a.html").write_text("x")
    assert dashboard.request("DELETE", "/api/reports/a.html", origin=dashboard.base)[0] == 200
    assert not (dashboard.data / "results" / "a.html").exists()


@pytest.mark.parametrize("path", ["/ws/scan", "/ws/ai"])
def test_sockets_need_session_origin_and_host(dashboard, path):
    assert dashboard.talk(path, hello)["type"] in ("hello", "history")
    for wrong in ({"signed_in": False}, {"origin": EVIL}, {"origin": None}, {"origin": "http://127.0.0.1:1"},
                  {"host": "evil.example", "origin": "http://evil.example"}):
        with pytest.raises(aiohttp.WSServerHandshakeError):
            dashboard.talk(path, hello, **wrong)


def test_a_launch_link_works_once_and_signs_in(dashboard):
    link = dashboard.app.state.access.new_launch_link()
    assert link.startswith(dashboard.base + "/open?key=")
    path = link.removeprefix(dashboard.base)
    status, headers, _ = dashboard.request("GET", path, signed_in=False)
    assert (status, headers["Location"]) == (303, "/")
    cookie = headers["Set-Cookie"]
    assert "HttpOnly" in cookie and "SameSite=strict" in cookie
    assert dashboard.request("GET", path, signed_in=False)[0] == 403


def test_a_used_link_still_opens_the_page_in_a_browser_that_is_signed_in(dashboard):
    """The browser opened by itself, and then the person clicks the printed link."""
    path = dashboard.app.state.access.new_launch_link().removeprefix(dashboard.base)
    dashboard.request("GET", path, signed_in=False)
    status, headers, _ = dashboard.request("GET", path)
    assert (status, headers["Location"]) == (303, "/")


def test_a_guessed_key_is_refused(dashboard):
    dashboard.app.state.access.new_launch_link()
    for query in ("", "?key=", "?key=guess", "?key=" + "a" * 5000):
        assert dashboard.request("GET", "/open" + query, signed_in=False)[0] == 403


def test_the_terminal_can_ask_for_a_new_link(dashboard):
    token = dashboard.app.state.access.control_token
    status, _, body = dashboard.request("POST", "/api/launch-link", signed_in=False, headers={"X-XRecon-Control": token})
    assert status == 200 and "/open?key=" in body


def test_a_web_page_cannot_ask_for_a_new_link(dashboard):
    token = dashboard.app.state.access.control_token
    assert dashboard.request("POST", "/api/launch-link", signed_in=False)[0] == 403
    assert dashboard.request("POST", "/api/launch-link", origin=dashboard.base)[0] == 403
    assert dashboard.request("POST", "/api/launch-link", origin=EVIL, headers={"X-XRecon-Control": token})[0] == 403


def test_a_link_can_no_longer_start_a_scan(dashboard):
    assert dashboard.request("GET", "/terminal.html?target=127.0.0.1&modules=echo")[0] == 404
    assert dashboard.app.state.runner.snapshot()["state"] == "idle"


def test_the_page_may_only_run_its_own_scripts(dashboard):
    _, headers, body = dashboard.request("GET", "/")
    policy = headers["Content-Security-Policy"]
    assert "script-src 'self'" in policy and "frame-ancestors 'none'" in policy
    assert "unsafe-eval" not in policy
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "https://" not in body and "//cdn" not in body


def test_strange_cookies_of_other_local_programs_do_not_lock_the_owner_out(dashboard):
    """All ports of 127.0.0.1 share their cookies."""
    (name, value), = dashboard.cookies.items()
    for cookie in (f'other={{"a": [1, 2]}}; {name}={value}', f"=; ;; b@d=x y; {name}={value}", f"{name}={value}; é=ü"):
        status, _, _ = dashboard.request("GET", "/api/status", signed_in=False, headers={"Cookie": cookie})
        assert status == 200, cookie
