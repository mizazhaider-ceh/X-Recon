import json
import os
import stat

import pytest

from server.settings import Settings, write_env_value


@pytest.fixture
def settings(tmp_path, monkeypatch):
    for name in list(os.environ):
        if name.endswith("_API_KEY") or name.startswith("XRECON_"):
            monkeypatch.delenv(name)
    return Settings(tmp_path / "data", tmp_path / ".env")


def test_defaults(settings):
    assert (settings.provider, settings.model, settings.module_minutes, settings.directory_rate) == ("", "", 30, 10)


def test_values_survive_a_restart(settings, tmp_path):
    settings.change(provider="groq", model="some/model", module_minutes=5, directory_rate=3)
    again = Settings(tmp_path / "data", tmp_path / ".env")
    assert (again.provider, again.model, again.module_minutes, again.directory_rate) == ("groq", "some/model", 5, 3)


@pytest.mark.parametrize("change", [{"provider": "nope"}, {"module_minutes": 0}, {"module_minutes": 241}, {"directory_rate": 0},
                                    {"directory_rate": 101}, {"model": "x" * 201}, {"model": "a\nb"}, {"nonsense": 1}])
def test_wrong_values_are_refused_and_change_nothing(settings, change):
    with pytest.raises(ValueError):
        settings.change(**{"directory_rate": 7, **change})
    assert settings.directory_rate == 10


def test_another_provider_forgets_the_old_model(settings):
    settings.change(provider="groq", model="some/model")
    settings.change(provider="gemini")
    assert settings.model == ""


@pytest.mark.parametrize("text", ["", "not json", "[]", '{"provider": 5, "module_minutes": "x", "directory_rate": 7}'])
def test_a_damaged_file_falls_back_to_defaults(tmp_path, text):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "settings.json").write_text(text)
    settings = Settings(tmp_path / "data", tmp_path / ".env")
    assert settings.provider == "" and settings.module_minutes == 30
    assert settings.directory_rate == (7 if "directory_rate" in text else 10)


def test_a_new_key_works_without_a_restart(settings, tmp_path):
    assert settings.key("GROQ_API_KEY") == ""
    write_env_value(tmp_path / ".env", "GROQ_API_KEY", "abc")
    assert settings.key("GROQ_API_KEY") == "abc"


def test_the_example_text_is_not_a_key(settings, tmp_path):
    (tmp_path / ".env").write_text("GROQ_API_KEY=your_api_key_here\n")
    assert settings.key("GROQ_API_KEY") == ""


def test_saving_a_key_keeps_the_other_lines(tmp_path):
    path = tmp_path / ".env"
    path.write_text("# my notes\nCEREBRAS_API_KEY=old\nOTHER=1\n")
    write_env_value(path, "CEREBRAS_API_KEY", "new")
    write_env_value(path, "GROQ_API_KEY", "gsk")
    assert path.read_text().splitlines() == ["# my notes", "CEREBRAS_API_KEY=new", "OTHER=1", "GROQ_API_KEY=gsk"]
    if os.name != "nt":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.parametrize("value", ["a\nEVIL=1", "a\rb", "a b", "a'b", 'a"b', "a#b"])
def test_a_key_cannot_add_lines(tmp_path, value):
    with pytest.raises(ValueError):
        write_env_value(tmp_path / ".env", "GROQ_API_KEY", value)


@pytest.mark.skipif(os.name == "nt", reason="file rights work differently on Windows")
def test_an_open_env_file_is_closed_to_others(tmp_path):
    (tmp_path / ".env").write_text("A=1\n")
    (tmp_path / ".env").chmod(0o644)
    Settings(tmp_path / "data", tmp_path / ".env")
    assert stat.S_IMODE((tmp_path / ".env").stat().st_mode) == 0o600


def test_the_page_never_sees_a_key(settings, tmp_path):
    write_env_value(tmp_path / ".env", "GROQ_API_KEY", "super-secret")
    public = settings.public()
    assert "super-secret" not in json.dumps(public)
    groq = next(provider for provider in public["providers"] if provider["id"] == "groq")
    assert groq["key_set"] is True
