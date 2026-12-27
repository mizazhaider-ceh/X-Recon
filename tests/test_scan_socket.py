import asyncio

import pytest


async def until(ws, test):
    seen = []
    while True:
        message = await ws.receive_json(timeout=20)
        seen.append(message)
        if test(message):
            return seen


def ended(message):
    return message["type"] == "state" and message["state"] in ("finished", "stopped")


def test_stop_works_while_a_scan_runs_and_the_page_can_come_back(dashboard):
    async def first_visit(ws):
        hello = await ws.receive_json(timeout=5)
        assert hello["type"] == "hello" and hello["state"]["state"] == "idle"
        await ws.send_json({"type": "catch_up", "run": None, "after": 0})
        await ws.send_json({"type": "start_scan", "target": "127.0.0.1", "modules": ["slow"], "confirmed": True})
        seen = await until(ws, lambda m: m["type"] == "output")
        return hello["run"], seen[-1]["n"]
    run, last = dashboard.talk("/ws/scan", first_visit)

    async def second_visit(ws):
        hello = await ws.receive_json(timeout=5)
        assert hello["run"] == run and hello["state"]["state"] == "running"  # closing the page did not stop it
        await ws.send_json({"type": "catch_up", "run": run, "after": last})
        await ws.send_json({"type": "stop_scan", "scan": hello["state"]["scan"]})
        seen = await until(ws, ended)
        assert all(message["n"] > last for message in seen if "n" in message)
        return seen[-1]["state"]
    assert dashboard.talk("/ws/scan", second_visit) == "stopped"


def test_a_refusal_reaches_only_the_page_that_asked(dashboard):
    async def go(ws):
        await ws.receive_json()
        await ws.send_json({"type": "catch_up", "run": None, "after": 0})
        await ws.send_json({"type": "start_scan", "target": "-F", "modules": ["echo"], "confirmed": True})
        return (await until(ws, lambda m: m["type"] == "refused"))[-1]
    message = dashboard.talk("/ws/scan", go)
    assert message["code"] == "bad_target" and message["reason"]
    assert not dashboard.app.state.runner.events


@pytest.mark.parametrize("text", ["not json", "[]", "{}", '{"type": 5}', '{"type": "start_scan"}',
                                  '{"type":"start_scan","target":5,"modules":"echo"}', '{"type":"stop_scan","scan":"x"}',
                                  '{"type":"catch_up","after":"x"}', '{"type":"start_scan","target":"a","modules":[{}]}'])
def test_nonsense_does_not_break_the_connection(dashboard, text):
    async def go(ws):
        await ws.receive_json()
        await ws.send_str(text)
        await ws.send_json({"type": "catch_up", "run": None, "after": 0})
        await ws.send_json({"type": "start_scan", "target": "127.0.0.1", "modules": ["echo"], "confirmed": True})
        return (await until(ws, ended))[-1]["state"]
    assert dashboard.talk("/ws/scan", go) == "finished"


def test_permission_must_really_be_true(dashboard):
    async def go(ws):
        await ws.receive_json()
        await ws.send_json({"type": "start_scan", "target": "127.0.0.1", "modules": ["echo"], "confirmed": "false"})
        return await ws.receive_json(timeout=5)
    assert dashboard.talk("/ws/scan", go)["code"] == "needs_permission"


def test_two_pages_see_the_same_scan(dashboard):
    async def go(ws):
        await ws.receive_json()
        await ws.send_json({"type": "catch_up", "run": None, "after": 0})
        import aiohttp
        async with aiohttp.ClientSession(cookies=dashboard.cookies, cookie_jar=aiohttp.CookieJar(unsafe=True)) as session:
            async with session.ws_connect(dashboard.base + "/ws/scan", origin=dashboard.base) as other:
                await other.receive_json()
                await other.send_json({"type": "catch_up", "run": None, "after": 0})
                await ws.send_json({"type": "start_scan", "target": "127.0.0.1", "modules": ["echo"], "confirmed": True})
                one, two = await asyncio.gather(until(ws, ended), until(other, ended))
        return one, two
    one, two = dashboard.talk("/ws/scan", go)
    assert one == two


def test_closing_the_server_ends_a_running_scan(dashboard):
    import psutil

    async def go(ws):
        await ws.receive_json()
        await ws.send_json({"type": "catch_up", "run": None, "after": 0})
        await ws.send_json({"type": "start_scan", "target": "127.0.0.1", "modules": ["slow"], "confirmed": True})
        return int((await until(ws, lambda m: m["type"] == "output"))[-1]["text"].split()[1])
    helper = dashboard.talk("/ws/scan", go)
    assert psutil.pid_exists(helper)
    dashboard.close()
    assert not psutil.pid_exists(helper) or psutil.Process(helper).status() == psutil.STATUS_ZOMBIE
