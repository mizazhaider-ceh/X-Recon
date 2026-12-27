"""Run scans as their own job. Pages only watch, so they can come and go."""

import asyncio
import codecs
import os
import re
import secrets
import sys
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from modules.targets import Target, TargetError, parse_target
from modules.text import clean_text
from server import catalog
from server.catalog import Module
from server.events import Watcher, Watchers
from server.processes import ModuleProcess

ROOT = Path(__file__).resolve().parent.parent
KEPT_EVENTS = 5000
_PROGRESS_EVERY = 0.25  # seconds
_LONGEST_LINE = 4000


class Refused(Exception):
    """A scan that was not started. The message is written for the user."""

    def __init__(self, code: str, reason: str):
        super().__init__(reason)
        self.code = code
        self.reason = reason


@dataclass(frozen=True)
class Limits:
    module_minutes: float = 30
    directory_rate: int = 10


@dataclass
class Job:
    number: int
    target: Target | None
    modules: list[Module]
    software: list[str]
    stop: asyncio.Event = field(default_factory=asyncio.Event)
    results: dict[str, str] = field(default_factory=dict)
    left_running: list[int] = field(default_factory=list)
    ended: asyncio.Event = field(default_factory=asyncio.Event)


class LineReader:
    """Turn raw output into lines and progress updates.

    A progress bar redraws one line with carriage returns, so reading line by
    line would wait for ever. Text that ends in a carriage return is progress;
    text that ends in a new line is a result.
    """

    def __init__(self, longest: int = _LONGEST_LINE):
        self._decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._longest = longest
        self._waiting = ""
        self._cut = False

    def feed(self, data: bytes) -> list[tuple[str, str]]:
        text = self._waiting + self._decoder.decode(data)
        held = ""
        if text.endswith("\r"):  # it may be the first half of \r\n
            text, held = text[:-1], "\r"
        parts = re.split(r"(\r\n|\n|\r)", text)
        found = []
        for piece, end in zip(parts[0::2], parts[1::2], strict=False):
            self._add(found, "progress" if end == "\r" else "line", piece)
        rest = parts[-1]
        if len(rest) > self._longest:  # a line without an end must not fill the memory
            rest = rest[:self._longest]
            self._cut = True
        self._waiting = rest + held
        return found

    def finish(self) -> list[tuple[str, str]]:
        text = self._waiting + self._decoder.decode(b"", final=True)
        self._waiting = ""
        found = []
        self._add(found, "line", text)
        return found

    def _add(self, found, kind, text):
        cut = self._cut or len(text) > self._longest
        self._cut = False
        indent = text[:len(text) - len(text.lstrip(" "))][:40]
        text = clean_text(text[:self._longest], self._longest)
        if text:
            found.append((kind, indent + text + ("…" if cut else "")))


class ScanRunner:
    def __init__(self, modules: dict[str, Module], package: str, results_dir, limits, *, grace: float = 5.0):
        self.modules = modules
        self.package = package
        self.results_dir = Path(results_dir)
        self.limits = limits              # called at the start of each module
        self.grace = grace
        self.run = secrets.token_hex(8)   # tells pages whether this is still the same server
        self.events: deque[dict] = deque(maxlen=KEPT_EVENTS)
        self.last = 0
        self.watchers = Watchers()
        self.job: Job | None = None
        self._state = {"type": "state", "state": "idle", "scan": 0}
        self._confirmed: set[str] = set()
        self._task: asyncio.Task | None = None

    # --- What pages use ---

    def snapshot(self) -> dict:
        return dict(self._state)

    def watch(self, run: str | None, after: int) -> Watcher:
        """Everything after event number `after`, then everything new."""
        if run != self.run:
            after = 0
        missed = [event for event in self.events if event["n"] > after]
        first = missed[0]["n"] if missed else self.last + 1
        if first > after + 1:
            missed.insert(0, {"type": "gap", "missed": first - after - 1})
        return self.watchers.add(missed)

    async def start(self, target: str, modules: list[str], software: str, confirmed: bool) -> None:
        """Check the request and start the scan, or raise `Refused`."""
        if self.job is not None and not self.job.ended.is_set():
            raise Refused("busy", "A scan is already running. Stop it first, or wait until it has finished.")
        if not modules or any(name not in self.modules for name in modules):
            raise Refused("bad_module", "Choose at least one module from the list.")
        chosen = [self.modules[name] for name in dict.fromkeys(modules)]
        try:
            names = catalog.parse_software(software)
        except ValueError as error:
            raise Refused("bad_software", str(error)) from None
        if any(module.input == "software" for module in chosen) and not names:
            raise Refused("bad_software", "Enter the software to look up, for example: openssh 7.2")

        parsed = None
        if any(module.input != "software" for module in chosen):
            try:
                parsed = parse_target(target)
            except TargetError as error:
                raise Refused("bad_target", str(error)) from None
            if not confirmed and parsed.host not in self._confirmed:
                raise Refused("needs_permission", f"Do you have permission to test {parsed.host}?")
            self._confirmed.add(parsed.host)

        self.job = Job(self._state["scan"] + 1, parsed, chosen, names)
        self._task = asyncio.create_task(self._scan(self.job))

    async def stop(self, number: int) -> None:
        """Ask the scan to stop. The state events tell when it really has."""
        job = self.job
        if job and job.number == number and not job.ended.is_set() and not job.stop.is_set():
            job.stop.set()
            self._set_state("stopping", job)

    async def finished(self) -> None:
        if self.job:
            await self.job.ended.wait()

    async def close(self) -> None:
        """The server closes: stop the scan and wait until nothing runs."""
        if self.job:
            await self.stop(self.job.number)
            await self.finished()

    # --- The scan itself ---

    async def _scan(self, job: Job) -> None:
        reason = ""
        try:
            self._set_state("running", job)
            for module in job.modules:
                if job.stop.is_set():
                    break
                job.results[module.id] = await self._run_module(job, module)
        except Exception as error:  # a bug here must not leave the page saying "running"
            reason = f"X-Recon had an internal problem: {type(error).__name__}: {error}"
        if job.left_running:
            numbers = ", ".join(map(str, job.left_running))
            reason = f"These programs could not be ended and still run: process {numbers}. End them by hand."
        job.ended.set()
        self._set_state("stopped" if job.stop.is_set() else "finished", job, reason=reason, results=job.results)

    async def _run_module(self, job: Job, module: Module) -> str:
        self._event({"type": "module", "scan": job.number, "module": module.id, "name": module.name, "result": "started"})
        started = time.monotonic()
        limits = self.limits()
        try:
            process = await ModuleProcess.start(self._command(module, job), ROOT, self._environment(limits))
        except OSError as error:
            self._output(job, module, f"Could not start: {error}", "error")
            result = "failed"
        else:
            result = await self._follow(job, module, process, limits.module_minutes * 60)
        self._event({"type": "module", "scan": job.number, "module": module.id, "name": module.name, "result": result,
                     "seconds": round(time.monotonic() - started, 1)})
        return result

    async def _follow(self, job: Job, module: Module, process: ModuleProcess, seconds: float) -> str:
        readers = [asyncio.create_task(self._read(job, module, stream, name)) for stream, name in
                   ((process.process.stdout, "normal"), (process.process.stderr, "error"))]
        ended = asyncio.create_task(process.ended())
        stopped = asyncio.create_task(job.stop.wait())
        try:
            await asyncio.wait({ended, stopped}, timeout=seconds, return_when=asyncio.FIRST_COMPLETED)
            by_itself = ended.done()
            job.left_running += await process.end(self.grace)
        finally:
            ended.cancel()
            stopped.cancel()
        # Nothing holds the output open any more, so the readers reach the end
        _, unfinished = await asyncio.wait(readers, timeout=3)
        for reader in unfinished:
            reader.cancel()

        if job.stop.is_set() and not by_itself:
            return "stopped"
        if not by_itself:
            self._output(job, module, f"Stopped after the time limit of {seconds / 60:g} minutes", "error")
            return "timed out"
        return "done" if process.process.returncode == 0 else "failed"

    async def _read(self, job: Job, module: Module, stream: asyncio.StreamReader, name: str) -> None:
        reader = LineReader()
        shown, in_progress = 0.0, False
        while data := await stream.read(65536):
            for kind, text in reader.feed(data):
                if kind == "line":
                    # The last state of a progress bar is not an error, although it comes from the error output
                    self._output(job, module, text, "normal" if in_progress else name)
                elif time.monotonic() - shown >= _PROGRESS_EVERY:
                    shown = time.monotonic()
                    self.watchers.send({"type": "progress", "scan": job.number, "module": module.id, "text": text})
                in_progress = kind == "progress"
            await asyncio.sleep(0)  # let the server answer others between two chunks
        for _, text in reader.finish():
            self._output(job, module, text, name)

    def _command(self, module: Module, job: Job) -> list[str]:
        return [sys.executable, "-u", "-m", f"{self.package}.{module.id}", *catalog.arguments(module, job.target, job.software)]

    def _environment(self, limits: Limits) -> dict:
        return {
            **os.environ,
            "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "TERM": "dumb", "NO_COLOR": "1", "COLUMNS": "110",
            "XRECON_RESULTS_DIR": str(self.results_dir.resolve()),
            "XRECON_DIRECTORY_RATE": str(limits.directory_rate),
        }

    # --- Events ---

    def _event(self, event: dict) -> None:
        self.last += 1
        event = {**event, "n": self.last, "at": round(time.time(), 1)}
        self.events.append(event)
        self.watchers.send(event)

    def _output(self, job, module, text, stream) -> None:
        self._event({"type": "output", "scan": job.number, "module": module.id, "text": text, "stream": stream})

    def _set_state(self, state: str, job: Job, **extra) -> None:
        self._state = {"type": "state", "state": state, "scan": job.number, "target": str(job.target or ""),
                       "modules": [module.id for module in job.modules], **extra}
        self._event(self._state)
