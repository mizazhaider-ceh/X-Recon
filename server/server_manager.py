"""Start, stop and look after the web server."""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

import psutil
from colorama import Fore, Style

from server.access import CONTROL_HEADER, LINK_PATH
from server.server import DEFAULT_PORT, HOST, serve
from server.settings import ROOT, write_file

_START_SECONDS = 30
_STOP_SECONDS = 20  # the server first ends a running scan


class ServerManager:
    def __init__(self, port: int | None = None, data_dir: Path = ROOT / "data", open_browser: bool = True):
        self.port = port or DEFAULT_PORT
        self.data_dir = Path(data_dir)
        self.open_browser = open_browser
        # Both files are readable by their owner only: they hold a way into the dashboard
        self.run_file = self.data_dir / "server.json"
        self.log_file = self.data_dir / "server.log"

    # --- What is running ---

    def _running(self) -> dict | None:
        """The details of the running server. Clears up a leftover file."""
        try:
            info = json.loads(self.run_file.read_text(encoding="utf-8"))
            process = psutil.Process(info["pid"])
            # Process numbers are used again, so the start time has to match too
            if abs(process.create_time() - info["created"]) < 1 and process.status() != psutil.STATUS_ZOMBIE:
                return {**info, "process": process}
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError, psutil.Error):
            pass
        self.run_file.unlink(missing_ok=True)
        return None

    def is_running(self) -> bool:
        return self._running() is not None

    def get_pid(self) -> int | None:
        info = self._running()
        return info["pid"] if info else None

    def new_link(self) -> str:
        """A fresh one-time link from the running server."""
        info = self._running()
        if info is None:
            raise RuntimeError("The server is not running")
        request = urllib.request.Request(f"http://{HOST}:{info['port']}{LINK_PATH}", method="POST",
                                         headers={CONTROL_HEADER: info["control"]})
        # Never through a proxy such as Burp: the request holds the control token
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(request, timeout=5) as answer:
            return json.load(answer)["link"]

    # --- Start and stop ---

    def start_foreground(self) -> bool:
        """Run the server here until Ctrl+C."""
        if self._already_running():
            return False

        def write_run_file(access):
            write_file(self.run_file, json.dumps({
                "pid": os.getpid(), "created": psutil.Process().create_time(), "port": self.port,
                "control": access.control_token}))
        try:
            return serve(self.port, open_browser=self.open_browser, data_dir=self.data_dir, on_start=write_run_file)
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}[i] Server stopped{Style.RESET_ALL}")
            return True
        finally:
            info = self._running()
            if info and info["pid"] == os.getpid():
                self.run_file.unlink(missing_ok=True)

    def start_background(self) -> bool:
        """Start the server as its own program and wait until it answers."""
        if self._already_running():
            return False
        print(f"{Fore.CYAN}>> Starting the server in the background...{Style.RESET_ALL}")
        write_file(self.log_file, "")
        if os.name == "nt":
            own_group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
        else:
            own_group = {"start_new_session": True}
        with open(self.log_file, "a", encoding="utf-8") as log:
            process = subprocess.Popen(
                [sys.executable, "-m", "server", "--port", str(self.port), "--data-dir", str(self.data_dir.resolve())],
                cwd=ROOT, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                env={**os.environ, "PYTHONUTF8": "1"}, **own_group)

        deadline = time.monotonic() + _START_SECONDS
        while process.poll() is None and time.monotonic() < deadline:
            if self.is_running():
                try:
                    link = self.new_link()
                except (OSError, urllib.error.URLError):
                    pass
                else:
                    print(f"{Fore.GREEN}✓ The server is running (process {self.get_pid()}){Style.RESET_ALL}")
                    self._show_link(link)
                    return True
            time.sleep(0.1)
        if process.poll() is None:
            process.kill()
        print(f"{Fore.RED}✗ The server did not start:{Style.RESET_ALL}")
        print(self.log_file.read_text(encoding="utf-8", errors="replace").strip())
        return False

    def stop(self) -> bool:
        info = self._running()
        if info is None:
            print(f"{Fore.YELLOW}[!] The server is not running{Style.RESET_ALL}")
            return False
        process = info["process"]
        print(f"{Fore.CYAN}>> Stopping the server (process {process.pid})...{Style.RESET_ALL}")
        try:
            helpers = process.children(recursive=True)
            process.terminate()
            # The server ends its own scan first. On Windows it cannot, so its helpers are ended here
            _, left = psutil.wait_procs([process], timeout=_STOP_SECONDS)
            left += psutil.wait_procs(helpers, timeout=1)[1]
            for unfinished in left:
                unfinished.kill()
            psutil.wait_procs(left, timeout=5)
        except psutil.NoSuchProcess:
            pass
        self.run_file.unlink(missing_ok=True)
        print(f"{Fore.GREEN}✓ The server has stopped{Style.RESET_ALL}")
        return True

    def restart(self) -> bool:
        info = self._running()
        if info:
            self.port = info["port"]
            self.stop()
        return self.start_background()

    def _already_running(self) -> bool:
        info = self._running()
        if info:
            print(f"{Fore.YELLOW}[!] The server is already running (process {info['pid']}, port {info['port']})"
                  f"{Style.RESET_ALL}")
            self._open_dashboard()
        return info is not None

    def _open_dashboard(self) -> None:
        try:
            self._show_link(self.new_link())
        except (OSError, RuntimeError) as error:
            print(f"{Fore.RED}[!] No link: {error}{Style.RESET_ALL}")

    def _show_link(self, link: str) -> None:
        print(f"Open this link in your browser (it works once):\n\n    {link}\n")
        if self.open_browser:
            webbrowser.open(self.new_link())

    # --- Menu ---

    def status(self) -> None:
        info = self._running()
        if info:
            process = info["process"]
            print(f"\n{Fore.GREEN}● Server: RUNNING{Style.RESET_ALL}")
            print(f"  Process: {process.pid}   Port: {info['port']}   "
                  f"Up for: {int(time.time() - process.create_time())} s\n")
        else:
            print(f"\n{Fore.RED}○ Server: STOPPED{Style.RESET_ALL}\n")

    def show_menu(self) -> None:
        actions = {
            "1": ("Open dashboard (new link)", self._open_dashboard),
            "2": ("Start here (Ctrl+C stops it)", self.start_foreground),
            "3": ("Start in the background", self.start_background),
            "4": ("Stop", self.stop),
            "5": ("Restart in the background", self.restart),
            "6": ("Show the log", self._show_log),
        }
        while True:
            print(f"\n{Fore.CYAN}{Style.BRIGHT}X-RECON WEB SERVER{Style.RESET_ALL}")
            self.status()
            for number, (label, _) in actions.items():
                print(f"{Fore.MAGENTA}[{number}]{Style.RESET_ALL} {label}")
            print(f"{Fore.RED}[0]{Style.RESET_ALL} Back to the main menu\n")
            choice = input(f"{Fore.GREEN}Select option: {Style.RESET_ALL}").strip()
            if choice == "0":
                return
            if choice in actions:
                actions[choice][1]()
            else:
                print(f"{Fore.RED}[!] Invalid option{Style.RESET_ALL}")

    def _show_log(self) -> None:
        if self.log_file.exists():
            print(self.log_file.read_text(encoding="utf-8", errors="replace") or "The log is empty.")
        else:
            print(f"{Fore.YELLOW}[!] There is no log yet{Style.RESET_ALL}")
