import re
from io import BytesIO
from threading import BoundedSemaphore

from anyio import fail_after
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

MIB = 1024 * 1024
DEFAULT_BODY_LIMIT = MIB
UPLOAD_ENVELOPE_ALLOWANCE = MIB
BODY_READ_TIMEOUT = 120
REPLAY_CHUNK_SIZE = 64 * 1024
UPLOAD_PATH = re.compile(r"/api/v1/cases/[^/]+/evidence/?")


def declared_length(scope: Scope, limit: int) -> int | None:
    headers = scope.get("headers", [])
    lengths = [value.strip(b" \t") for name, value in headers if name.lower() == b"content-length"]
    if not lengths:
        return None
    if len(lengths) != 1 or not lengths[0].isdigit() or any(
        name.lower() == b"transfer-encoding" for name, _ in headers
    ):
        raise ValueError("Ambiguous or invalid request length")
    value = lengths[0].lstrip(b"0") or b"0"
    if len(value) > len(str(limit)):
        return limit + 1
    return int(value)


class RequestBodyLimitMiddleware:
    """Check the whole request before FastAPI can parse or spool a multipart file."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app
        self.upload_slots = BoundedSemaphore(4)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        is_upload = scope["method"] == "POST" and UPLOAD_PATH.fullmatch(scope["path"]) is not None
        limit = settings.MAX_UPLOAD_MB * MIB + UPLOAD_ENVELOPE_ALLOWANCE if is_upload else DEFAULT_BODY_LIMIT
        try:
            length = declared_length(scope, limit)
        except ValueError:
            await JSONResponse({"detail": "Invalid request body length."}, status_code=400)(scope, receive, send)
            return
        if length is not None and length > limit:
            await self._too_large(scope, receive, send)
            return

        if is_upload and not self.upload_slots.acquire(blocking=False):
            await JSONResponse(
                {"detail": "Upload capacity reached. Please try again shortly."},
                status_code=503,
                headers={"Retry-After": "1"},
            )(scope, receive, send)
            return
        try:
            await self._forward_bounded(scope, receive, send, limit, length)
        finally:
            if is_upload:
                self.upload_slots.release()

    async def _forward_bounded(
        self, scope: Scope, receive: Receive, send: Send, limit: int, length: int | None,
    ) -> None:
        size = 0
        with BytesIO() as body:
            try:
                with fail_after(BODY_READ_TIMEOUT):
                    while True:
                        message = await receive()
                        if message["type"] == "http.disconnect":
                            return
                        chunk = message.get("body", b"")
                        size += len(chunk)
                        if size > limit:
                            break
                        body.write(chunk)
                        if not message.get("more_body", False):
                            break
            except TimeoutError:
                await JSONResponse({"detail": "Request body timed out."}, status_code=408)(scope, receive, send)
                return
            if size > limit:
                await self._too_large(scope, receive, send)
                return
            if length is not None and size != length:
                await JSONResponse({"detail": "Invalid request body length."}, status_code=400)(scope, receive, send)
                return
            body.seek(0)

            async def replay() -> Message:
                if body.closed:
                    return await receive()
                chunk = body.read(REPLAY_CHUNK_SIZE)
                more = body.tell() < size
                if not more:
                    body.close()
                return {"type": "http.request", "body": chunk, "more_body": more}

            await self.app(scope, replay, send)

    @staticmethod
    async def _too_large(scope: Scope, receive: Receive, send: Send) -> None:
        await JSONResponse({"detail": "Request body is too large."}, status_code=413)(scope, receive, send)
