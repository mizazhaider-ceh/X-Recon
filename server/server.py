"""The X-Recon web server: routes and sockets. The work happens in the other files."""

import asyncio
import json
import socket
import sys
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from server import VERSION, catalog
from server.access import Access, AccessMiddleware, locked_page
from server.ai import AiError, Chat
from server.reports import REPORT_HEADERS, ReportStore
from server.runner import Limits, Refused, ScanRunner
from server.settings import ROOT, Settings

HOST = "127.0.0.1"  # never another address: the dashboard is for this computer only
DEFAULT_PORT = 8000
WEB_DIR = ROOT / "web"
_LONGEST_MESSAGE = 65_536


def create_app(port: int, *, data_dir: Path = ROOT / "data", env_file: Path = ROOT / ".env",
               modules=catalog.MODULES, package: str = "modules") -> FastAPI:
    data_dir = Path(data_dir)
    access = Access(port)
    settings = Settings(data_dir, env_file)
    reports = ReportStore(data_dir / "results")
    chat = Chat(settings)
    runner = ScanRunner(modules, package, reports.folder,
                        lambda: Limits(settings.module_minutes, settings.directory_rate))

    @asynccontextmanager
    async def lifespan(_app):
        yield
        await runner.close()
        await chat.cancel()

    app = FastAPI(title="X-Recon", version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(AccessMiddleware, access=access)
    app.state.access, app.state.settings, app.state.runner, app.state.chat = access, settings, runner, chat

    # --- Pages ---

    @app.get("/open")
    async def open_dashboard(request: Request, key: str = ""):
        if not access.use_launch_key(key):
            # The browser may have opened by itself with another link
            return RedirectResponse("/", 303) if access.has_session(request.headers) else locked_page()
        answer = RedirectResponse("/", 303)
        answer.set_cookie(access.cookie_name, access.session, httponly=True, samesite="strict")
        return answer

    @app.post("/api/launch-link")
    async def launch_link():
        return {"link": access.new_launch_link()}

    @app.get("/")
    async def index():
        return FileResponse(WEB_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

    # --- Data ---

    @app.get("/api/status")
    async def status():
        return {"status": "online", "version": VERSION, "scan": runner.snapshot()}

    @app.get("/api/stats")
    def stats():
        return {**reports.counts(), "ai": chat.status()}

    @app.get("/api/modules")
    def module_cards():
        return catalog.public_list()

    @app.get("/api/reports")
    def list_reports():
        return reports.list()

    @app.get("/reports/{name}")
    def open_report(name: str):
        path = reports.path(name)
        if path is None:
            raise HTTPException(404, "There is no such report")
        return FileResponse(path, media_type=reports.media_type(path), headers=REPORT_HEADERS)

    @app.delete("/api/reports/{name}")
    def delete_report(name: str):
        path = reports.path(name)
        if path is None:
            raise HTTPException(404, "There is no such report")
        path.unlink(missing_ok=True)
        return {"deleted": name}

    @app.get("/api/settings")
    async def read_settings():
        return settings.public()

    @app.post("/api/settings")
    async def change_settings(request: Request):
        try:
            changes = await request.json()
            if not isinstance(changes, dict):
                raise ValueError("Send the settings as an object")
            settings.change(**changes)
        except (ValueError, TypeError) as error:
            return JSONResponse({"detail": str(error)}, 400)
        chat.settings_changed()
        return settings.public()

    @app.get("/api/ai/models")
    async def ai_models(provider: str = ""):
        try:
            return {"models": await chat.client.models(provider or None), "problem": ""}
        except AiError as error:
            return {"models": [], "problem": str(error)}

    # --- Sockets ---

    @app.websocket("/ws/scan")
    async def scan_socket(websocket: WebSocket):
        await websocket.accept()
        await websocket.send_json({"type": "hello", "run": runner.run, "state": runner.snapshot(), "last": runner.last})
        sender = None

        async def handle(message):
            nonlocal sender
            match message:
                case {"type": "catch_up", "after": int(after)} if sender is None and after >= 0:
                    sender = _Sender(websocket, runner.watchers, runner.watch(message.get("run"), after))
                case {"type": "stop_scan", "scan": int(number)}:
                    await runner.stop(number)
                case {"type": "start_scan", "modules": list(names)} if all(isinstance(name, str) for name in names):
                    target, software = message.get("target", ""), message.get("software", "")
                    if not isinstance(target, str) or not isinstance(software, str):
                        return
                    try:
                        await runner.start(target, names, software, message.get("confirmed") is True)
                    except Refused as refusal:
                        await websocket.send_json({"type": "refused", "code": refusal.code, "reason": refusal.reason})

        try:
            await _listen(websocket, handle)
        finally:
            if sender:
                await sender.close()

    @app.websocket("/ws/ai")
    async def ai_socket(websocket: WebSocket):
        await websocket.accept()
        sender = _Sender(websocket, chat.watchers, chat.watch())

        async def handle(message):
            match message:
                case {"type": "ask", "text": str(text)}:
                    chat.ask(text)
                case {"type": "cancel"}:
                    await chat.cancel()
                case {"type": "clear"}:
                    await chat.clear()

        try:
            await _listen(websocket, handle)
        finally:
            await sender.close()

    return app


async def _listen(websocket: WebSocket, handle) -> None:
    """Pass on each JSON message until the page goes away. Nonsense is ignored."""
    try:
        while True:
            try:
                message = json.loads(await websocket.receive_text())
            except (ValueError, KeyError):
                continue
            await handle(message)
    except (WebSocketDisconnect, RuntimeError):
        pass


class _Sender:
    """Sends a page its events in the background, so its messages are still heard."""

    def __init__(self, websocket, watchers, watcher):
        self._websocket, self._watchers, self._watcher = websocket, watchers, watcher
        self._task = asyncio.create_task(self._send())

    async def _send(self):
        try:
            while (event := await self._watcher.next()) is not None:
                await self._websocket.send_json(event)
            await self._websocket.close(1013)  # too far behind: the page connects again and catches up
        except (WebSocketDisconnect, RuntimeError):
            pass

    async def close(self):
        self._watchers.remove(self._watcher)
        self._task.cancel()
        await asyncio.wait([self._task])


def _listener(port: int) -> socket.socket:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32":
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, port))
        listener.listen(128)
    except OSError:
        listener.close()
        raise
    return listener


def serve(port: int = DEFAULT_PORT, *, open_browser: bool = True, data_dir: Path = ROOT / "data", on_start=None) -> bool:
    """Run until Ctrl+C or a stop signal. False when the port is taken."""
    try:
        listener = _listener(port)
    except OSError as error:
        print(f"[x] Port {port} is in use or not allowed ({error.strerror}). "
              f"Try another one: python main.py web --port {port + 1 if port < 65535 else 8001}")
        return False
    app = create_app(port, data_dir=data_dir)
    access = app.state.access
    if on_start:
        on_start(access)
    print(f"X-Recon {VERSION} is running. Open this link in your browser (it works once):\n\n"
          f"    {access.new_launch_link()}\n\nPress Ctrl+C to stop.", flush=True)
    if open_browser:
        webbrowser.open(access.new_launch_link())
    uvicorn.Server(uvicorn.Config(
        app, log_level="warning", access_log=False, server_header=False,  # an access log would hold launch keys
        timeout_graceful_shutdown=2, ws_max_size=_LONGEST_MESSAGE)).run(sockets=[listener])
    return True
