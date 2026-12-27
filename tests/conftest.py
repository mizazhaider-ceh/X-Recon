"""A real X-Recon server on a free port, with a throwaway data folder."""
import asyncio
import socket
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

import aiohttp
import pytest
import uvicorn

from server.catalog import Module
from server.server import create_app

FAKES = {name: Module(name, "🧪", name, "test module") for name in (
    "echo", "slow", "stubborn", "leaves_helper", "chatty", "asks", "fails", "endless_line", "bad_bytes", "many_lines")}
FAKES["software_only"] = Module("echo", "🧪", "software", "test module", input="software")


@dataclass
class Dashboard:
    app: object
    port: int
    data: Path
    env_file: Path
    cookies: dict = field(default_factory=dict)
    close: object = None

    @property
    def base(self):
        return f"http://127.0.0.1:{self.port}"

    def request(self, method, path, *, signed_in=True, host=None, origin=None, **kwargs):
        """One request. Returns (status, headers, body text)."""
        headers = kwargs.pop("headers", {})
        if host:
            headers["Host"] = host
        if origin:
            headers["Origin"] = origin

        async def go():
            jar = aiohttp.CookieJar(unsafe=True)
            async with aiohttp.ClientSession(cookies=self.cookies if signed_in else None, cookie_jar=jar) as session:
                async with session.request(method, self.base + path, headers=headers, allow_redirects=False,
                                           **kwargs) as answer:
                    return answer.status, answer.headers, await answer.text()
        return asyncio.run(go())

    def talk(self, path, conversation, *, signed_in=True, origin="same", host=None):
        """Open a socket and run `conversation(socket)`. Returns its result."""
        headers = {"Host": host} if host else {}
        if origin == "same":
            origin = self.base

        async def go():
            jar = aiohttp.CookieJar(unsafe=True)
            async with aiohttp.ClientSession(cookies=self.cookies if signed_in else None, cookie_jar=jar) as session:
                async with session.ws_connect(self.base + path, headers=headers, origin=origin) as ws:
                    return await asyncio.wait_for(conversation(ws), 30)
        return asyncio.run(go())


@pytest.fixture
def dashboard(tmp_path):
    env_file = tmp_path / ".env"
    listener = socket.create_server(("127.0.0.1", 0))
    port = listener.getsockname()[1]
    app = create_app(port, data_dir=tmp_path / "data", env_file=env_file, modules=FAKES, package="tests.fake_modules")
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False, timeout_graceful_shutdown=1))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.01)
    access = app.state.access

    def close():
        server.should_exit = True
        thread.join(15)
        assert not thread.is_alive(), "the server did not shut down"
    yield Dashboard(app, port, tmp_path / "data", env_file, {access.cookie_name: access.session}, close)
    close()
