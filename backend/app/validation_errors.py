"""Safe request validation errors (422).

FastAPI's default handler returns ``exc.errors()`` including ``input``
(the submitted value) and ``ctx``. A rejected password or token would
then be echoed back in the response. This handler returns only
``type``, ``loc`` and ``msg`` per error; the frontend only uses ``msg``
(frontend/src/lib/api.ts).
"""

from collections.abc import Iterable, Mapping
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


SAFE_ERROR_FIELDS = ("type", "loc", "msg")


def safe_validation_error_details(
    errors: Iterable[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    return [
        {
            "type": error.get("type"),
            "loc": [
                part if isinstance(part, int | str) else str(part)
                for part in error.get("loc", ())
            ],
            "msg": str(error.get("msg", "")),
        }
        for error in errors
    ]


async def request_validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"detail": safe_validation_error_details(exc.errors())},
    )
