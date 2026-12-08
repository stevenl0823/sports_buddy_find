"""Lightweight synchronous ASGI 3.0 test client for FastAPI (zero external HTTP client dependencies)."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit


@dataclass
class ASGIResponse:
    status_code: int
    headers: dict[str, str]
    body: bytes

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.text)


from concurrent.futures import ThreadPoolExecutor

_FALLBACK_POOL = ThreadPoolExecutor(max_workers=2)


class ASGITestClient:
    """Minimal in-process ASGI test client compatible with FastAPI / Starlette."""

    def __init__(self, app: Any) -> None:
        self.app = app

    def request(
        self,
        method: str,
        url: str,
        json_body: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> ASGIResponse:
        coro = self._async_request(method, url, json_body=json_body, headers=headers)
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(coro)
        return _FALLBACK_POOL.submit(asyncio.run, coro).result()

    def get(self, url: str, headers: dict[str, str] | None = None) -> ASGIResponse:
        return self.request("GET", url, headers=headers)

    def post(self, url: str, json_body: Any | None = None, headers: dict[str, str] | None = None) -> ASGIResponse:
        return self.request("POST", url, json_body=json_body, headers=headers)

    def patch(self, url: str, json_body: Any | None = None, headers: dict[str, str] | None = None) -> ASGIResponse:
        return self.request("PATCH", url, json_body=json_body, headers=headers)

    def delete(self, url: str, headers: dict[str, str] | None = None) -> ASGIResponse:
        return self.request("DELETE", url, headers=headers)

    async def _async_request(
        self,
        method: str,
        url: str,
        json_body: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> ASGIResponse:
        parsed = urlsplit(url)
        raw_body = b""
        req_headers: list[tuple[bytes, bytes]] = [(b"host", b"testserver")]

        if json_body is not None:
            raw_body = json.dumps(json_body).encode("utf-8")
            req_headers.append((b"content-type", b"application/json"))
            req_headers.append((b"content-length", str(len(raw_body)).encode("ascii")))

        if headers:
            for k, v in headers.items():
                req_headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": "http",
            "path": parsed.path or "/",
            "raw_path": (parsed.path or "/").encode("ascii"),
            "query_string": parsed.query.encode("ascii"),
            "headers": req_headers,
            "client": ("127.0.0.1", 50000),
            "server": ("testserver", 80),
        }

        request_sent = False
        response_done = asyncio.Event()
        status_code = 500
        resp_headers: dict[str, str] = {}
        body_chunks: list[bytes] = []

        async def receive() -> dict[str, Any]:
            nonlocal request_sent
            if not request_sent:
                request_sent = True
                return {"type": "http.request", "body": raw_body, "more_body": False}
            await response_done.wait()
            return {"type": "http.disconnect"}

        async def send(message: dict[str, Any]) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                for hk, hv in message.get("headers", []):
                    resp_headers[hk.decode("latin-1").lower()] = hv.decode("latin-1")
            elif message["type"] == "http.response.body":
                body_chunks.append(message.get("body", b""))
                if not message.get("more_body", False):
                    response_done.set()

        await self.app(scope, receive, send)
        return ASGIResponse(status_code=status_code, headers=resp_headers, body=b"".join(body_chunks))
