"""A practice lab on this computer: a name server and a web server."""
import asyncio
import socket
import threading

import dns.flags
import dns.message
import dns.rcode
import dns.rrset
from aiohttp import web


class DnsLab:
    """Answers for example names. Nothing leaves the computer."""

    ADDRESSES = {
        "www.normal.example.": "10.0.0.1", "mail.normal.example.": "10.0.0.2",
        "api.catchall.example.": "10.0.0.5",      # a real name on a domain that answers to everything
    }

    def __init__(self):
        self.asked = []
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind(("127.0.0.1", 0))
        self.port = self.socket.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                data, sender = self.socket.recvfrom(4096)
            except OSError:
                return
            query = dns.message.from_wire(data)
            question = query.question[0]
            name, kind = question.name.to_text().lower(), question.rdtype
            self.asked.append(name)
            answer = dns.message.make_response(query)
            answer.flags |= dns.flags.RA
            address = self.ADDRESSES.get(name)
            if address is None and name.endswith(".catchall.example."):
                address = "10.9.9.9"
            if address is None and name.endswith(".rotating.example."):
                address = f"10.9.9.{len(self.asked) % 3}"   # a catch-all with several addresses
            if name == "v6.normal.example.":
                if kind == 28:
                    answer.answer.append(dns.rrset.from_text(question.name, 60, "IN", "AAAA", "2001:db8::1"))
            elif name.endswith(".broken.example."):
                answer.set_rcode(dns.rcode.SERVFAIL)
            elif address and kind == 1:
                answer.answer.append(dns.rrset.from_text(question.name, 60, "IN", "A", address))
            elif not address:
                answer.set_rcode(dns.rcode.NXDOMAIN)
            self.socket.sendto(answer.to_wire(), sender)

    def close(self):
        self.socket.close()


class WebLab:
    """One web server; the first part of the path chooses how it behaves."""

    def __init__(self):
        self.asked = []       # (time, method, path)
        self.port = None

    async def handle(self, request):
        self.asked.append((asyncio.get_running_loop().time(), request.method, request.path))
        site, _, path = request.path.lstrip("/").partition("/")
        normal = {"admin": 200, "private": 403, "login": 401, "post-only": 405}
        if site == "normal":
            if path == "old":
                return web.Response(status=302, headers={"Location": "https://elsewhere.example/new"})
            return web.Response(status=normal.get(path, 404), text="x" * 50)
        if site == "nohead":
            if request.method == "HEAD":
                return web.Response(status=405)
            return web.Response(status=normal.get(path, 404), text="x")
        if site == "fake":            # says 200 to everything, and repeats the path
            if path == "admin":
                return web.Response(text="<h1>Admin</h1>" + "real page " * 100)
            return web.Response(text=f"<p>Sorry, {path} was not found. {path}</p>" + "." * 400)
        if site == "sendlogin":       # sends every unknown page to the login page
            if path == "admin":
                return web.Response(status=302, headers={"Location": "/admin/"})
            return web.Response(status=302, headers={"Location": f"/login?next=/{site}/{path}"})
        if site == "pieces":          # sends its pages in slow pieces, "not found" pages too
            answer = web.StreamResponse()
            await answer.prepare(request)
            await answer.write(b"x" * 100)
            await asyncio.sleep(0.05)
            await answer.write(b" Write to info@example.com " + b"y" * (5000 if path == "admin" else 100))
            return answer
        if site == "busy":
            return web.Response(status=429, headers={"Retry-After": "0"})
        return web.Response(status=404)

    def start(self):
        ready = threading.Event()

        def serve():
            self.loop = asyncio.new_event_loop()

            async def setup():
                app = web.Application()
                app.router.add_route("*", "/{path:.*}", self.handle)
                self.runner = web.AppRunner(app, shutdown_timeout=0.1)
                await self.runner.setup()
                await web.TCPSite(self.runner, "127.0.0.1", 0).start()
                self.port = self.runner.addresses[0][1]
                ready.set()
            self.loop.run_until_complete(setup())
            self.loop.run_forever()
        threading.Thread(target=serve, daemon=True).start()
        ready.wait(5)
        return self

    def close(self):
        asyncio.run_coroutine_threadsafe(self.runner.cleanup(), self.loop).result(5)
        self.loop.call_soon_threadsafe(self.loop.stop)
