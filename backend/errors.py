"""统一 HTTP 错误响应。"""

from collections.abc import Mapping

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .schemas import ErrorInfo, ErrorResponse, FieldError

NOT_IMPLEMENTED = {501: {"model": ErrorResponse, "description": "功能待接入"}}
MISSING_WEAPON = {404: {"model": ErrorResponse}}


class ApiError(HTTPException):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(status_code, message)
        self.code = code


def weapon_not_found() -> ApiError:
    return ApiError(404, "WEAPON_NOT_FOUND", "找不到该武器。")


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[FieldError] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    data = ErrorResponse(error=ErrorInfo(code=code, message=message, details=details))
    return JSONResponse(
        status_code=status_code,
        content=data.model_dump(exclude_none=True),
        headers=headers,
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_error(
        _request: Request, error: StarletteHTTPException
    ) -> JSONResponse:
        code = error.code if isinstance(error, ApiError) else "HTTP_ERROR"
        message = str(error.detail)
        return error_response(error.status_code, code, message, headers=error.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        _request: Request, error: RequestValidationError
    ) -> JSONResponse:
        details = [
            FieldError(location=item["loc"], message=item["msg"], type=item["type"])
            for item in error.errors()
        ]
        return error_response(422, "VALIDATION_ERROR", "请求参数无效。", details)

    @app.exception_handler(Exception)
    async def internal_error(_request: Request, _error: Exception) -> JSONResponse:
        return error_response(500, "INTERNAL_ERROR", "服务内部错误。")
