"""Adds security headers and a request id to every response, including unexpected errors."""

import json
import logging
import traceback
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("phoenix.admin")

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
# Swagger UI loads its script and style from a CDN and starts with an inline script.
# Only the local docs page gets this policy; every other response keeps the strict one.
DOCS_PATH = "/api/docs"
DOCS_CSP = "; ".join(
    [
        "default-src 'none'",
        "script-src https://cdn.jsdelivr.net 'unsafe-inline'",
        "style-src https://cdn.jsdelivr.net 'unsafe-inline'",
        "img-src data: https://fastapi.tiangolo.com",
        "connect-src 'self'",
        "frame-ancestors 'none'",
    ]
)
HSTS = ("Strict-Transport-Security", "max-age=31536000; includeSubDomains")


class SecurityMiddleware:
    def __init__(self, app: ASGIApp, *, hsts: bool, local_docs: bool) -> None:
        self.app = app
        self.hsts = hsts
        self.local_docs = local_docs

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started = False

        async def send_with_headers(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                for name, value in SECURITY_HEADERS.items():
                    headers[name] = value
                if self.local_docs and scope["path"] == DOCS_PATH:
                    headers["Content-Security-Policy"] = DOCS_CSP
                if self.hsts:
                    headers[HSTS[0]] = HSTS[1]
                headers["X-Request-ID"] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception as error:
            # The exception message is left out on purpose: it may contain submitted values.
            logger.error(
                "Unhandled %s in request %s\n%s",
                type(error).__name__,
                request_id,
                "".join(traceback.format_tb(error.__traceback__)),
            )
            if started:
                raise RuntimeError("Response failed after it had started") from None
            body = json.dumps({"detail": "Something went wrong."}).encode()
            await send_with_headers(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode()),
                    ],
                }
            )
            await send_with_headers({"type": "http.response.body", "body": body})
