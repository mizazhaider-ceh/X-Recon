"""Start and stop the server as the user does: as its own program."""
import json
import os
import socket
import stat
import urllib.error
import urllib.request

import psutil
import pytest

from server.server_manager import ServerManager


def free_port():
    with socket.create_server(("127.0.0.1", 0)) as listener:
        return listener.getsockname()[1]


@pytest.fixture
def manager(tmp_path):
    manager = ServerManager(port=free_port(), data_dir=tmp_path, open_browser=False)
    yield manager
    manager.stop()


def test_start_link_and_stop(manager, capsys):
    assert manager.start_background() is True
    output = capsys.readouterr().out
    assert f"http://127.0.0.1:{manager.port}/open?key=" in output
    pid = manager.get_pid()
    assert manager.is_running() and psutil.pid_exists(pid)
    if os.name != "nt":
        assert stat.S_IMODE(manager.run_file.stat().st_mode) == 0o600
        assert stat.S_IMODE(manager.log_file.stat().st_mode) == 0o600

    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor())
    assert b"X-RECON" in opener.open(manager.new_link(), timeout=5).read()
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(f"http://127.0.0.1:{manager.port}/", timeout=5)

    assert manager.start_background() is False  # already running
    assert manager.stop() is True
    assert not manager.is_running() and not manager.run_file.exists()
    assert not psutil.pid_exists(pid) or psutil.Process(pid).status() == psutil.STATUS_ZOMBIE


def test_a_busy_port_is_explained(manager, capsys):
    with socket.create_server(("127.0.0.1", 0)) as listener:
        manager.port = listener.getsockname()[1]
        assert manager.start_background() is False
    output = capsys.readouterr().out
    assert "in use" in output and "--port" in output and "Traceback" not in output


def test_a_leftover_run_file_of_another_program_is_ignored(manager):
    manager.run_file.write_text(json.dumps({"pid": os.getpid(), "created": 1.0, "port": 1, "control": "x"}))
    assert not manager.is_running()
    assert manager.stop() is False  # and it did not end this test run


@pytest.mark.parametrize("text", ["", "123", "{}", "[]", '{"pid": "x"}'])
def test_a_damaged_run_file_is_ignored(manager, text):
    manager.run_file.write_text(text)
    assert not manager.is_running()
