import asyncio
import os
import sys
import time

import psutil
import pytest

from server.runner import Limits, LineReader, Refused, ScanRunner
from tests.conftest import FAKES


def scan(modules, action=None, *, minutes=1.0, target="127.0.0.1", software="", grace=5.0, tmp=None):
    """Run a scan to its end. Returns (events, runner)."""
    async def go():
        runner = ScanRunner(FAKES, "tests.fake_modules", tmp or ".", lambda: Limits(module_minutes=minutes), grace=grace)
        watcher = runner.watch(None, 0)
        await runner.start(target, modules, software, confirmed=True)
        events = []
        while True:
            event = await asyncio.wait_for(watcher.next(), 40)
            events.append(event)
            if action and event.get("type") == "output":
                await action(runner, event)
            if event["type"] == "state" and event["state"] in ("finished", "stopped"):
                break
        await runner.close()
        return events, runner
    return asyncio.run(go())


def lines(events):
    return [event["text"] for event in events if event["type"] == "output"]


def results(events):
    return {event["module"]: event["result"] for event in events if event["type"] == "module" and event["result"] != "started"}


def running(pid):
    return psutil.pid_exists(pid) and psutil.Process(pid).status() != psutil.STATUS_ZOMBIE


async def stop(runner, event):
    await runner.stop(event["scan"])


def test_a_module_gets_its_target():
    events, _ = scan(["echo"], target="Example.com:8080")
    assert lines(events) == ["argument example.com"]
    assert results(events) == {"echo": "done"}


def test_stop_ends_the_module_and_its_helper():
    started = time.monotonic()
    events, _ = scan(["slow", "echo"], stop)
    assert time.monotonic() - started < 10
    helper = int(lines(events)[0].split()[1])
    assert not running(helper)
    assert results(events)["slow"] == "stopped"
    assert "echo" not in results(events)
    states = [event["state"] for event in events if event["type"] == "state"]
    assert states == ["running", "stopping", "stopped"]


@pytest.mark.skipif(os.name == "nt", reason="Windows has no polite stop to ignore")
def test_a_module_that_ignores_stop_is_forced():
    started = time.monotonic()
    events, _ = scan(["stubborn"], stop, grace=0.5)
    assert 0.4 < time.monotonic() - started < 6
    assert not running(int(lines(events)[0].split()[1]))
    assert results(events) == {"stubborn": "stopped"}


@pytest.mark.skipif(os.name == "nt", reason="Windows does not tell who started a program that has ended")
def test_a_helper_left_behind_is_ended_and_does_not_hang_the_scan():
    started = time.monotonic()
    events, _ = scan(["leaves_helper", "echo"])
    assert time.monotonic() - started < 10
    assert not running(int(lines(events)[0].split()[1]))
    assert results(events) == {"leaves_helper": "done", "echo": "done"}


def test_a_chatty_module_finishes():
    events, _ = scan(["chatty"])
    assert "result one" in lines(events) and "result two" in lines(events)
    assert results(events) == {"chatty": "done"}


def test_a_finished_progress_bar_is_not_an_error():
    """Progress bars are written to the error output, but only real errors may turn red."""
    events, _ = scan(["chatty"])
    bar = next(event for event in events if event["type"] == "output" and event["text"].startswith("progress"))
    assert bar["stream"] == "normal"
    events, _ = scan(["asks"])
    assert any(event["stream"] == "error" for event in events if event["type"] == "output")


def test_progress_is_limited_and_not_stored():
    events, runner = scan(["chatty"])
    progress = [event for event in events if event["type"] == "progress"]
    assert 1 <= len(progress) < 100
    assert not any("n" in event for event in progress)
    assert not any(event["type"] == "progress" for event in runner.events)


def test_a_module_that_asks_for_typing_fails():
    """Also when the server itself runs in a terminal where somebody could type."""
    terminal, keyboard = os.pipe()
    saved = os.dup(0)
    os.dup2(terminal, 0, inheritable=True)
    started = time.monotonic()
    try:
        events, _ = scan(["asks"], minutes=0.1)
    finally:
        os.dup2(saved, 0)
        for handle in (saved, terminal, keyboard):
            os.close(handle)
    assert results(events) == {"asks": "failed"} and time.monotonic() - started < 10


def test_a_failing_module_is_shown_as_failed_and_the_next_one_runs():
    events, _ = scan(["fails", "echo"])
    assert results(events) == {"fails": "failed", "echo": "done"}
    assert events[-1]["results"] == {"fails": "failed", "echo": "done"}


def test_time_limit_then_the_next_module():
    events, _ = scan(["slow", "echo"], minutes=0.02)
    assert results(events) == {"slow": "timed out", "echo": "done"}
    assert not running(int(lines(events)[0].split()[1]))


def test_an_endless_line_is_cut():
    events, _ = scan(["endless_line"])
    text = lines(events)
    assert len(text) == 2 and len(text[0]) <= 4001 and text[1] == "after"


def test_broken_bytes_and_terminal_codes_become_plain_text():
    events, _ = scan(["bad_bytes"])
    assert lines(events) == ["\ufffd\ufffd broken red end", "café ok"]


def test_what_is_refused_starts_nothing():
    async def go():
        runner = ScanRunner(FAKES, "tests.fake_modules", ".", Limits)
        for target, modules, software, confirmed, code in [
            ("-F", ["echo"], "", True, "bad_target"),
            ("127.0.0.1", ["../server"], "", True, "bad_module"),
            ("127.0.0.1", ["echo", "nope"], "", True, "bad_module"),
            ("127.0.0.1", [], "", True, "bad_module"),
            ("127.0.0.1", ["software_only"], "", True, "bad_software"),
            ("127.0.0.1", ["echo"], "", False, "needs_permission"),
        ]:
            with pytest.raises(Refused) as refusal:
                await runner.start(target, modules, software, confirmed)
            assert refusal.value.code == code
        assert runner.snapshot()["state"] == "idle" and not runner.events
    asyncio.run(go())


def test_permission_is_asked_once_for_each_target():
    async def go():
        runner = ScanRunner(FAKES, "tests.fake_modules", ".", Limits)
        await runner.start("127.0.0.1", ["echo"], "", True)
        await runner.finished()
        await runner.start("127.0.0.1", ["echo"], "", False)
        await runner.finished()
        with pytest.raises(Refused):
            await runner.start("127.0.0.2", ["echo"], "", False)
        await runner.start("", ["software_only"], "openssh 7.2", False)  # searches a public database, no target
        await runner.finished()
        assert runner.events[-1]["state"] == "finished"
        await runner.close()
    asyncio.run(go())


def test_one_scan_at_a_time():
    async def go():
        runner = ScanRunner(FAKES, "tests.fake_modules", ".", Limits)
        await runner.start("127.0.0.1", ["slow"], "", True)
        with pytest.raises(Refused) as refusal:
            await runner.start("127.0.0.1", ["echo"], "", True)
        assert refusal.value.code == "busy"
        await runner.close()
        assert runner.snapshot()["state"] == "stopped"
    asyncio.run(go())


def test_catching_up_gives_exactly_the_missing_events():
    async def go():
        runner = ScanRunner(FAKES, "tests.fake_modules", ".", Limits)
        await runner.start("127.0.0.1", ["echo", "fails"], "", True)
        await runner.finished()
        total = runner.last
        watcher = runner.watch(runner.run, 3)
        numbers = [(await watcher.next())["n"] for _ in range(total - 3)]
        assert numbers == list(range(4, total + 1))
        other_run = runner.watch("an older server", 3)
        assert (await other_run.next())["n"] == 1
    asyncio.run(go())


def test_lost_lines_are_admitted():
    async def go():
        runner = ScanRunner(FAKES, "tests.fake_modules", ".", Limits)
        await runner.start("127.0.0.1", ["many_lines"], "", True)
        await runner.finished()
        assert len(runner.events) == 5000
        first = await runner.watch(runner.run, 0).next()
        assert first["type"] == "gap" and first["missed"] == runner.last - 5000
    asyncio.run(go())


def test_modules_run_with_the_same_python(monkeypatch):
    monkeypatch.setenv("PATH", "")
    events, _ = scan(["echo"])
    assert results(events) == {"echo": "done"}, sys.executable


@pytest.mark.parametrize("chunks, expected", [
    ([b"a\r\nb\n"], [("line", "a"), ("line", "b")]),
    ([b"a\r", b"\nb\n"], [("line", "a"), ("line", "b")]),
    ([b"\r10%\r20%\r30%\n"], [("progress", "10%"), ("progress", "20%"), ("line", "30%")]),
    ([b"\n\n  \nx\n"], [("line", "x")]),
    ([b"\xc3", b"\xa9\n"], [("line", "é")]),
])
def test_line_reader(chunks, expected):
    reader = LineReader()
    assert [item for chunk in chunks for item in reader.feed(chunk)] + reader.finish() == expected


def test_line_reader_gives_the_last_unfinished_line():
    reader = LineReader()
    assert reader.feed(b"no newline") == []
    assert reader.finish() == [("line", "no newline")]
