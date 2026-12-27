"""Send the same events to every open page."""

import asyncio

_TOO_FAR_BEHIND = 20_000


class Watcher:
    """The events that one page still has to receive."""

    def __init__(self, first):
        self._queue: asyncio.Queue = asyncio.Queue()
        for event in first:
            self._queue.put_nowait(event)

    async def next(self) -> dict | None:
        """The next event, or None when this page has to connect again."""
        return await self._queue.get()

    def put(self, event) -> None:
        self._queue.put_nowait(event)

    @property
    def waiting(self) -> int:
        return self._queue.qsize()


class Watchers:
    def __init__(self):
        self._watchers: set[Watcher] = set()

    def add(self, first=()) -> Watcher:
        watcher = Watcher(first)
        self._watchers.add(watcher)
        return watcher

    def remove(self, watcher: Watcher) -> None:
        self._watchers.discard(watcher)

    def send(self, event: dict) -> None:
        for watcher in list(self._watchers):
            if watcher.waiting > _TOO_FAR_BEHIND:
                # A page that stopped reading must not fill the memory
                self.remove(watcher)
                watcher.put(None)
            else:
                watcher.put(event)
