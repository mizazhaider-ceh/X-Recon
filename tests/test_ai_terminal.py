"""The AI chat in the terminal and the set-up program."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

import setup_ai
from modules import ai_assistant
from server.settings import Settings
from tests.fake_provider import FakeProvider

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def settings(tmp_path, monkeypatch):
    for name in list(os.environ):
        if name.endswith("_API_KEY") or name.startswith("XRECON_"):
            monkeypatch.delenv(name)
    return Settings(tmp_path / "data", tmp_path / ".env")


@pytest.fixture
def provider(settings):
    fake = FakeProvider().start()
    settings.env_file.write_text(f"XRECON_AI_BASE_URL={fake.url}\nXRECON_AI_API_KEY={fake.key}\n")
    yield fake
    fake.stop()


def typing(monkeypatch, answers):
    waiting = iter(answers)
    monkeypatch.setattr("builtins.input", lambda *_: next(waiting))
    monkeypatch.setattr("getpass.getpass", lambda *_: next(waiting))
    monkeypatch.setattr(ai_assistant.console, "input", lambda *_, **__: next(waiting))


def test_a_chat_in_the_terminal(settings, provider, monkeypatch, capsys):
    settings.change(provider="custom", model="alpha")
    typing(monkeypatch, ["hello", "", "exit"])
    assert ai_assistant.run_ai_assistant(settings) == 0
    assert "Hello café" in capsys.readouterr().out
    assert provider.requests[-1]["model"] == "alpha"


def test_a_problem_is_shown_and_the_chat_goes_on(settings, provider, monkeypatch, capsys):
    settings.change(provider="custom", model="alpha")
    provider.mode = "limit"
    typing(monkeypatch, ["hello", "exit"])
    assert ai_assistant.run_ai_assistant(settings) == 0
    assert "limit" in capsys.readouterr().out


def test_words_of_the_provider_are_not_read_as_formatting(settings, provider, monkeypatch, capsys):
    settings.change(provider="custom", model="odd[/model]")
    provider.mode = "markup"
    typing(monkeypatch, ["hello", "exit"])
    assert ai_assistant.run_ai_assistant(settings) == 0
    output = capsys.readouterr().out
    assert "strange [/red] words" in output and "odd[/model]" in output


def test_without_a_provider_it_points_to_the_set_up(settings, monkeypatch, capsys):
    assert ai_assistant.run_ai_assistant(settings) == 1
    assert "setup_ai.py" in capsys.readouterr().out


def test_model_output_cannot_control_the_terminal():
    from io import StringIO

    from rich.console import Console
    out = StringIO()
    Console(file=out, width=80).print(ai_assistant.render_response("a \x1b[2J [red]b[/nope]\nCommand: `nmap [x] a.example`"))
    text = out.getvalue()
    assert "\x1b[2J" not in text and "[red]b[/nope]" in text and "nmap [x] a.example" in text


def test_set_up_saves_the_key_provider_and_model(settings, provider, monkeypatch, capsys):
    settings.env_file.write_text("NOTE=keep\n")
    number = str(list(setup_ai.PROVIDERS).index("custom") + 1)
    typing(monkeypatch, [number, provider.url, provider.key, "1"])
    assert setup_ai.main(settings) == 0
    assert settings.env_file.read_text().splitlines() == ["NOTE=keep", f"XRECON_AI_BASE_URL={provider.url}", f"XRECON_AI_API_KEY={provider.key}"]
    assert (settings.provider, settings.model) == ("custom", "alpha")
    assert provider.key not in capsys.readouterr().out


def test_set_up_reports_a_wrong_key(settings, provider, monkeypatch, capsys):
    settings.env_file.write_text("")
    number = str(list(setup_ai.PROVIDERS).index("custom") + 1)
    typing(monkeypatch, [number, provider.url, "wrong-key", "typed-model"])
    setup_ai.main(settings)
    assert "refused your API key" in capsys.readouterr().out


def test_set_up_can_be_left(settings, monkeypatch):
    typing(monkeypatch, [""])
    assert setup_ai.main(settings) == 1
    assert settings.provider == "" and not settings.env_file.exists()


def test_example_file_names_every_key():
    from server.providers import PROVIDERS
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    for provider in PROVIDERS.values():
        assert not provider.key_name or f"{provider.key_name}=" in text
    for name in ("XRECON_AI_BASE_URL", "NVD_API_KEY", "VULNERS_API_KEY", "XRECON_USER_AGENT"):
        assert f"{name}=" in text


def test_both_programs_load():
    for command in (["-c", "import setup_ai"], ["-c", "import modules.ai_assistant"]):
        subprocess.run([sys.executable, *command], cwd=ROOT, check=True, timeout=30)
