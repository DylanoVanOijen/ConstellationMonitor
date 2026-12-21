"""Validation error redaction for authentication routes.

FastAPI's default 422 response echoes the offending input (``input``)
and sometimes context (``ctx``). On authentication routes that input can
be a password, for example when it exceeds the maximum length, when an
extra field is sent, or when the whole body is echoed because a field is
missing. This route class returns only the error type, location and
message for every validation error on the routes that use it.
"""

from collections.abc import Callable, Coroutine, Sequence
from typing import Any

from fastapi import Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute


def redact_validation_errors(
    errors: Sequence[Any],
) -> list[dict[str, Any]]:
    redacted: list[dict[str, Any]] = []
    for error in errors:
        redacted.append({
            "type": error.get("type"),
            "loc": list(error.get("loc", ())),
            "msg": error.get("msg"),
        })
    return redacted


class RedactedValidationErrorRoute(APIRoute):
    def get_route_handler(
        self,
    ) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original_handler = super().get_route_handler()

        async def handler(request: Request) -> Response:
            try:
                return await original_handler(request)
            except RequestValidationError as exc:
                return JSONResponse(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    content={
                        "detail": redact_validation_errors(exc.errors())
                    },
                    headers={"Cache-Control": "no-store"},
                )

        return handler
