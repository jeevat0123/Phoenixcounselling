"""Errors sent to clients are generic: they never repeat submitted values or internal details."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


async def validation_error_handler(_request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)  # noqa: S101 - registered for this type only
    # FastAPI's default response echoes the input, which could be a password or a session note.
    fields = [
        {"field": ".".join(str(part) for part in item["loc"]), "type": item["type"]}
        for item in error.errors()
    ]
    return JSONResponse(
        {"detail": "Invalid request.", "errors": fields},
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, validation_error_handler)
