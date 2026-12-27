import asyncio
import json
import time

import pytest

from tests.fake_provider import FakeProvider


@pytest.fixture
def provider(dashboard, monkeypatch):
    monkeypatch.delenv("XRECON_AI_BASE_URL", raising=False)
    fake = FakeProvider().start()
    dashboard.env_file.write_text(f"XRECON_AI_BASE_URL={fake.url}\nXRECON_AI_API_KEY={fake.key}\n")
    dashboard.app.state.settings.change(provider="custom", model="alpha")
    yield fake
    fake.stop()


async def until_done(ws):
    text = ""
    while True:
        message = await ws.receive_json(timeout=15)
        if message["type"] == "delta":
            text += message["text"]
        if message["type"] == "done":
            return text, message


def ask(dashboard, question="hi"):
    async def go(ws):
        await ws.receive_json(timeout=5)
        await ws.send_json({"type": "ask", "text": question})
        return await until_done(ws)
    return dashboard.talk("/ws/ai", go)


def test_an_answer_with_the_chosen_model(dashboard, provider):
    text, done = ask(dashboard, "what is a port?")
    assert text == "Hello café" and done["result"] == "complete"
    sent = provider.requests[-1]
    assert sent["model"] == "alpha" and sent["stream"] is True
    assert sent["messages"][0]["role"] == "system" and sent["messages"][-1]["content"] == "what is a port?"


def test_the_model_is_told_that_it_cannot_see_scans(dashboard, provider):
    ask(dashboard)
    assert "cannot see" in provider.requests[-1]["messages"][0]["content"]


def test_the_conversation_is_remembered_and_can_be_cleared(dashboard, provider):
    ask(dashboard, "one")

    async def go(ws):
        history = await ws.receive_json(timeout=5)
        assert [m["text"] for m in history["messages"]] == ["one", "Hello café"]
        await ws.send_json({"type": "clear"})
        return await ws.receive_json(timeout=5)
    assert dashboard.talk("/ws/ai", go)["messages"] == []
    ask(dashboard, "two")
    assert [m["content"] for m in provider.requests[-1]["messages"][1:]] == ["two"]


def test_the_dashboard_stays_quick_during_a_slow_answer(dashboard, provider):
    provider.mode = "slow"

    async def go(ws):
        await ws.receive_json(timeout=5)
        await ws.send_json({"type": "ask", "text": "hi"})
        while (await ws.receive_json(timeout=5))["type"] != "delta":
            pass
        started = time.monotonic()
        status, _, _ = await asyncio.to_thread(dashboard.request, "GET", "/api/status")
        took = time.monotonic() - started
        provider.release.set()
        _, done = await until_done(ws)
        return status, took, done["result"]
    status, took, result = dashboard.talk("/ws/ai", go)
    assert status == 200 and took < 0.2 and result == "complete"


def test_an_answer_can_be_cancelled(dashboard, provider):
    provider.mode = "slow"

    async def go(ws):
        await ws.receive_json(timeout=5)
        await ws.send_json({"type": "ask", "text": "hi"})
        while (await ws.receive_json(timeout=5))["type"] != "delta":
            pass
        await ws.send_json({"type": "cancel"})
        _, done = await until_done(ws)
        return done["result"]
    assert dashboard.talk("/ws/ai", go) == "cancelled"


@pytest.mark.parametrize("mode, words", [
    ("wrong_key", "key"), ("gemini_key", "key"), ("limit", "limit"), ("no_model", "model"), ("broken", "500"),
    ("error_inside", "Provider disconnected"), ("drops", "broke off"), ("empty", ""), ("redirect", ""), ("ok_but_error", "Model is loading"),
])
def test_each_problem_has_its_own_words_and_the_chat_stays_usable(dashboard, provider, mode, words):
    provider.mode = mode
    _, done = ask(dashboard)
    if mode == "empty":
        assert done["result"] in ("complete", "error")
    else:
        assert done["result"] == "error" and words.lower() in done["message"].lower()
        assert provider.key not in done["message"]
    provider.mode = "ok"
    text, done = ask(dashboard, "again")
    assert done["result"] == "complete" and text == "Hello café"


def test_the_key_does_not_follow_a_redirect(dashboard, provider):
    provider.mode = "redirect"
    ask(dashboard)
    assert provider.sent_elsewhere == []


def test_different_problems_do_not_share_words(dashboard, provider):
    messages = set()
    for provider.mode in ("wrong_key", "limit", "no_model"):
        messages.add(ask(dashboard)[1]["message"])
    assert len(messages) == 3


def test_a_provider_that_does_not_stream(dashboard, provider):
    provider.mode = "plain_json"
    assert ask(dashboard)[0] == "whole answer"


def test_a_provider_that_is_down(dashboard, provider):
    dashboard.env_file.write_text("XRECON_AI_BASE_URL=http://127.0.0.1:1/v1\nXRECON_AI_API_KEY=k\n")
    _, done = ask(dashboard)
    assert done["result"] == "error" and "reach" in done["message"]
    assert json.loads(dashboard.request("GET", "/api/stats")[2])["ai"]["state"] == "not_answering"


def test_without_a_provider_the_chat_says_what_to_do(dashboard):
    _, done = ask(dashboard)
    assert done["result"] == "error" and "Settings" in done["message"]


def test_model_list(dashboard, provider):
    status, _, body = dashboard.request("GET", "/api/ai/models?provider=custom")
    assert status == 200 and json.loads(body) == {"models": ["alpha", "zeta"], "problem": ""}


def test_model_list_with_a_wrong_key_does_not_show_the_key(dashboard, provider):
    dashboard.env_file.write_text(f"XRECON_AI_BASE_URL={provider.url}\nXRECON_AI_API_KEY=wrong-key-98765\n")
    status, _, body = dashboard.request("GET", "/api/ai/models?provider=custom")
    assert json.loads(body)["models"] == [] and "key" in json.loads(body)["problem"]
    assert "wrong-key-98765" not in body


def test_settings_through_the_page(dashboard, provider):
    status, _, body = dashboard.request("POST", "/api/settings", origin=dashboard.base, json={"model": "zeta", "directory_rate": 4})
    assert status == 200 and json.loads(body)["model"] == "zeta"
    status, _, body = dashboard.request("POST", "/api/settings", origin=dashboard.base, json={"directory_rate": 5000})
    assert status == 400 and json.loads(body)["detail"]
    assert dashboard.app.state.settings.directory_rate == 4
    assert provider.key not in dashboard.request("GET", "/api/settings")[2]
    ask(dashboard)
    assert provider.requests[-1]["model"] == "zeta"


@pytest.mark.parametrize("text", ["not json", "[]", '{"type":"ask"}', '{"type":"ask","text":5}', '{"type":"ask","text":"  "}'])
def test_nonsense_does_not_break_the_chat(dashboard, provider, text):
    async def go(ws):
        await ws.receive_json(timeout=5)
        await ws.send_str(text)
        await ws.send_json({"type": "ask", "text": "hi"})
        return await until_done(ws)
    assert dashboard.talk("/ws/ai", go)[1]["result"] == "complete"


def test_a_page_that_joins_during_an_answer_sees_each_word_once(dashboard, provider):
    provider.mode = "slow"

    async def go(ws):
        await ws.receive_json(timeout=5)
        await ws.send_json({"type": "ask", "text": "hi"})
        while (await ws.receive_json(timeout=5))["type"] != "delta":
            pass

        async def watch_from_the_middle():
            watcher = dashboard.app.state.chat.watch()   # nothing is sent yet
            provider.release.set()
            while dashboard.app.state.chat.busy:
                await asyncio.sleep(0.02)
            seen = await watcher.next()
            text = seen["messages"][-1]["text"]
            while (event := await watcher.next())["type"] != "done":
                text += event["text"]
            return text
        loop = dashboard.app.state.chat._task.get_loop()
        return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(watch_from_the_middle(), loop))
    assert dashboard.talk("/ws/ai", go) == "Hello café"


def test_a_missing_model_list_does_not_blame_the_model(dashboard, provider):
    dashboard.env_file.write_text(f"XRECON_AI_BASE_URL={provider.url}/wrong\nXRECON_AI_API_KEY={provider.key}\n")
    problem = json.loads(dashboard.request("GET", "/api/ai/models?provider=custom")[2])["problem"]
    assert "address" in problem
