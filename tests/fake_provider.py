"""A local AI provider that speaks the OpenAI format, with switches for bad behaviour."""
import asyncio
import json
import threading

from aiohttp import web


class FakeProvider:
    def __init__(self):
        self.mode = "ok"
        self.requests = []
        self.sent_elsewhere = []
        self.release = threading.Event()
        self.key = "test-key-123456"

    async def models(self, request):
        if request.headers.get("Authorization") != f"Bearer {self.key}":
            return web.json_response({"error": {"message": f"Incorrect API key {self.key} provided"}}, status=401)
        return web.json_response({"data": [{"id": "models/zeta"}, {"id": "alpha"}, {"id": 5}, "junk"]})

    async def elsewhere(self, request):
        self.sent_elsewhere.append(dict(request.headers))
        return web.json_response({})

    async def chat(self, request):
        body = await request.json()
        self.requests.append(body)
        errors = {
            "wrong_key": (401, "Incorrect API key " + self.key), "gemini_key": (400, "API key not valid. Please pass a valid API key."),
            "limit": (429, "Rate limit reached"), "no_model": (404, "The model `x` does not exist"), "broken": (500, "oops " + self.key),
            "redirect": (302, ""), "markup": (500, "strange [/red] words"),
        }
        if self.mode in errors:
            status, message = errors[self.mode]
            return web.json_response({"error": {"message": message}}, status=status, headers={"Location": f"{self.url}/elsewhere"})
        if self.mode == "plain_json":
            return web.json_response({"choices": [{"message": {"content": "whole answer"}, "finish_reason": "stop"}]})
        if self.mode == "ok_but_error":
            return web.json_response({"error": {"message": "Model is loading"}})
        answer = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await answer.prepare(request)

        async def send(data):
            await answer.write(f"data: {data if isinstance(data, str) else json.dumps(data)}\n\n".encode())

        def piece(text, finish=None):
            return {"choices": [{"delta": {"content": text}, "finish_reason": finish}]}

        await answer.write(b": OPENROUTER PROCESSING\n\n")
        await send(piece("Hello "))
        if self.mode == "slow":
            while not self.release.is_set():
                await asyncio.sleep(0.02)
        if self.mode == "error_inside":
            await send({"error": {"code": 502, "message": "Provider disconnected"}, "choices": []})
            return answer
        if self.mode == "drops":
            request.transport.close()
            return answer
        if self.mode == "empty":
            await send("[DONE]")
            return answer
        # A letter cut in two between network packets
        raw = f"data: {json.dumps(piece('café'), ensure_ascii=False)}\r\n\r\n".encode()
        cut = raw.index("é".encode()) + 1
        await answer.write(raw[:cut])
        await asyncio.sleep(0.02)
        await answer.write(raw[cut:])
        await send(piece(None, "stop"))
        await send({"choices": [], "usage": {"total_tokens": 5}})
        await send("[DONE]")
        return answer

    def start(self):
        ready = threading.Event()

        def serve():
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)

            async def setup():
                app = web.Application()
                app.router.add_get("/v1/models", self.models)
                app.router.add_post("/v1/chat/completions", self.chat)
                app.router.add_route("*", "/v1/elsewhere", self.elsewhere)
                self.runner = web.AppRunner(app, shutdown_timeout=0.1)
                await self.runner.setup()
                site = web.TCPSite(self.runner, "127.0.0.1", 0)
                await site.start()
                self.port = self.runner.addresses[0][1]
                ready.set()
            self.loop.run_until_complete(setup())
            self.loop.run_forever()
        self.thread = threading.Thread(target=serve, daemon=True)
        self.thread.start()
        ready.wait(5)
        self.url = f"http://127.0.0.1:{self.port}/v1"
        return self

    def stop(self):
        self.release.set()
        asyncio.run_coroutine_threadsafe(self.runner.cleanup(), self.loop).result(5)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)
