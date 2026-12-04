from pathlib import Path
from time import perf_counter
from traceback import extract_tb
from uuid import uuid4

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.logging_config import SAFE_ID


log = structlog.get_logger(__name__)


class RequestTracingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        structlog.contextvars.clear_contextvars()
        supplied_id = Headers(scope=scope).get("X-Request-ID", "")
        request_id = supplied_id if SAFE_ID.fullmatch(supplied_id) else uuid4().hex
        structlog.contextvars.bind_contextvars(request_id=request_id)
        start = perf_counter()
        status_code = 500

        async def send_with_headers(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception as exc:
            # Frame locations retain the trace without copying exception messages,
            # locals, or source lines that could contain private data.
            trace = [
                f"{Path(frame.filename).name}:{frame.lineno} in {frame.name}"
                for frame in extract_tb(exc.__traceback__)
            ]
            log.error("request_failed", error_type=type(exc).__name__, stack_trace=trace)
            # The ASGI server may log the propagated error independently.
            raise RuntimeError("Unexpected NetPulse request failure") from None
        finally:
            try:
                route = scope.get("route")
                log.info(
                    "request_completed",
                    method=scope["method"],
                    path=getattr(route, "path", None) or scope["path"][:256],
                    status_code=status_code,
                    duration_ms=round((perf_counter() - start) * 1000, 2),
                )
            finally:
                structlog.contextvars.clear_contextvars()
