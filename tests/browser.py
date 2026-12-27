"""Drive a real Chrome through its own debugging socket. No extra package needed."""
import asyncio
import os
import shutil
import subprocess
import time
from pathlib import Path

import aiohttp

_PLACES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome",
           r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]


def find_chrome():
    for place in [os.environ.get("CHROME_PATH", ""), *_PLACES]:
        if place and (path := shutil.which(place) or (place if Path(place).is_file() else None)):
            return path
    return None


class Browser:
    """`async with Browser(folder) as page: await page.open(url)`"""

    def __init__(self, folder, size=(1400, 900)):
        self.folder, self.size = Path(folder), size
        self.requests, self.problems = [], []
        self._answers, self._number = {}, 0

    async def __aenter__(self):
        self.process = subprocess.Popen(
            [find_chrome(), "--headless=new", "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
             "--disable-component-update", "--no-sandbox", f"--window-size={self.size[0]},{self.size[1]}",
             "--remote-debugging-port=0", f"--user-data-dir={self.folder}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port_file = self.folder / "DevToolsActivePort"
        deadline = time.monotonic() + 40
        while not (port_file.exists() and port_file.read_text().count("\n")):
            assert time.monotonic() < deadline and self.process.poll() is None, "Chrome did not start"
            await asyncio.sleep(0.1)
        port = port_file.read_text().splitlines()[0]
        self.session = aiohttp.ClientSession()
        async with self.session.get(f"http://127.0.0.1:{port}/json") as answer:
            target = next(item for item in await answer.json() if item["type"] == "page")
        self.socket = await self.session.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=0)
        self.reader = asyncio.create_task(self._read())
        for domain in ("Page", "Runtime", "Log", "Network"):
            await self.send(f"{domain}.enable")
        return self

    async def __aexit__(self, *_):
        self.reader.cancel()
        try:
            await asyncio.wait_for(self.send("Browser.close"), 1)
        except Exception:
            pass
        await self.session.close()
        try:
            self.process.wait(10)
        except subprocess.TimeoutExpired:
            self.process.kill()

    async def _read(self):
        async for message in self.socket:
            data = message.json()
            if "id" in data:
                self._answers.pop(data["id"]).set_result(data)
            elif data["method"] == "Network.requestWillBeSent":
                self.requests.append(data["params"]["request"]["url"])
            elif data["method"] == "Runtime.exceptionThrown":
                self.problems.append(str(data["params"]["exceptionDetails"].get("exception", {}).get("description")))
            elif data["method"] == "Log.entryAdded" and data["params"]["entry"]["level"] == "error":
                self.problems.append(data["params"]["entry"]["text"] + " " + data["params"]["entry"].get("url", ""))
            elif data["method"] == "Page.javascriptDialogOpening":
                asyncio.ensure_future(self.send("Page.handleJavaScriptDialog", accept=True))

    async def send(self, method, **params):
        self._number += 1
        answer = self._answers[self._number] = asyncio.get_running_loop().create_future()
        await self.socket.send_json({"id": self._number, "method": method, "params": params})
        data = await asyncio.wait_for(answer, 30)
        assert "error" not in data, data
        return data["result"]

    async def open(self, url):
        await self.send("Page.navigate", url=url)
        await self.until("document.readyState === 'complete'")

    async def run(self, script):
        result = await self.send("Runtime.evaluate", expression=script, awaitPromise=True, returnByValue=True, userGesture=True)
        assert "exceptionDetails" not in result, result["exceptionDetails"]
        return result["result"].get("value")

    async def until(self, script, seconds=20):
        deadline = time.monotonic() + seconds
        while True:
            try:
                value = await self.run(script)
            except AssertionError:
                value = None   # the page is still changing
            if value:
                return value
            assert time.monotonic() < deadline, f"never became true: {script}\n{await self.run('document.body.innerText')}"
            await asyncio.sleep(0.05)

    async def click(self, selector):
        await self.until(f"!!document.querySelector({selector!r})")
        await self.run(f"document.querySelector({selector!r}).click()")

    async def type(self, selector, text):
        await self.until(f"!!document.querySelector({selector!r})")
        await self.run(f"(() => {{ const field = document.querySelector({selector!r}); field.value = {text!r}; "
                       "field.dispatchEvent(new Event('input', {bubbles: true})); "
                       "field.dispatchEvent(new Event('change', {bubbles: true})); })()")

    async def picture(self, path):
        import base64
        data = await self.send("Page.captureScreenshot", format="png")
        Path(path).write_bytes(base64.b64decode(data["data"]))
