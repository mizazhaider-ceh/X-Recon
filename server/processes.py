"""Start a module, and end it together with every helper program it started."""

import asyncio
import os
import subprocess

import psutil

_CHECK_EVERY = 0.05


class ModuleProcess:
    def __init__(self, process: asyncio.subprocess.Process):
        self.process = process
        self.pid = process.pid

    @classmethod
    async def start(cls, command: list[str], folder, environment: dict) -> "ModuleProcess":
        if os.name == "nt":
            own_group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW}
        else:
            own_group = {"start_new_session": True}
        process = await asyncio.create_subprocess_exec(
            *command, cwd=folder, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, **own_group)
        return cls(process)

    async def ended(self) -> int:
        """Wait until the module itself has ended.

        `process.wait()` is not used: in some Python versions it also waits
        for helpers that still hold the output open.
        """
        while self.process.returncode is None:
            await asyncio.sleep(_CHECK_EVERY)
        return self.process.returncode

    def running(self) -> list[psutil.Process]:
        """The module and its helpers that still run."""
        found = {}
        try:
            leader = psutil.Process(self.pid)
            for process in [leader, *leader.children(recursive=True)]:
                found[process.pid] = process
        except psutil.NoSuchProcess:
            pass
        if os.name != "nt":
            # Also finds helpers whose parent has already ended
            for process in psutil.process_iter():
                try:
                    if os.getsid(process.pid) == self.pid:
                        found[process.pid] = process
                except (OSError, psutil.Error):
                    continue
        return [process for process in found.values() if _alive(process)]

    async def end(self, grace: float) -> list[int]:
        """End everything. Returns the process ids that could not be ended."""
        known = {process.pid: process for process in self.running()}
        for signal_name, patience in (("terminate", grace), ("kill", 3.0)):
            deadline = asyncio.get_running_loop().time() + patience
            told = set()
            while True:
                known.update({process.pid: process for process in self.running()})
                left = [process for process in known.values() if _alive(process)]
                if not left:
                    return []
                for process in left:
                    if process.pid not in told:
                        told.add(process.pid)
                        try:
                            getattr(process, signal_name)()
                        except psutil.Error:
                            pass
                if asyncio.get_running_loop().time() >= deadline:
                    break
                await asyncio.sleep(_CHECK_EVERY)
        return [process.pid for process in known.values() if _alive(process)]


def _alive(process: psutil.Process) -> bool:
    try:
        return process.is_running() and process.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False
    except psutil.AccessDenied:
        return True
