from http import HTTPStatus

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.logging import logger
from app.schemas.errors import ErrorDetail, ErrorResponse


class ApiError(Exception):
    def __init__(
        self, status: int, code: str, message: str, headers: dict[str, str] | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.headers = headers


def error_response(
    status_code: int, code: str, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(status_code=status_code, content=body.model_dump(), headers=headers)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        headers = {"Cache-Control": "private, no-store", **(exc.headers or {})}
        return error_response(exc.status, exc.code, exc.message, headers)

    @app.exception_handler(HTTPException)
    async def handle_http_error(_request: Request, exc: HTTPException) -> Response:
        if exc.status_code < 200 or exc.status_code in {204, 205, 304}:
            return Response(status_code=exc.status_code, headers=exc.headers)
        status = HTTPStatus(exc.status_code) if exc.status_code in HTTPStatus else None
        return error_response(
            exc.status_code,
            status.name.lower() if status else "http_error",
            status.phrase if status else "HTTP error",
            exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, _exc: RequestValidationError
    ) -> JSONResponse:
        return error_response(422, "validation_error", "Request validation failed")

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled application error (%s)", type(exc).__name__)
        return error_response(500, "internal_server_error", "Internal Server Error")
