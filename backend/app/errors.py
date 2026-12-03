import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.types import ASGIApp, Receive, Scope, Send

from app.timeutil import DT_MESSAGE

logger = logging.getLogger("app")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, field: str | None = None, **extra):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.field = field
        self.extra = extra

    def body(self) -> dict:
        return {"code": self.code, "message": self.message, "field": self.field, **self.extra}


def not_found(message: str = "대상을 찾을 수 없습니다. 목록을 다시 조회하세요.") -> ApiError:
    return ApiError(404, "NOT_FOUND", message)


_TYPE_MESSAGES = {
    "missing": "필수 입력 항목입니다.",
    "extra_forbidden": "허용되지 않는 항목입니다.",
    "string_type": "문자열을 입력하세요.",
    "string_too_short": "길이가 허용 범위보다 짧습니다.",
    "string_too_long": "길이가 허용 범위를 넘었습니다.",
    "int_type": "정수를 입력하세요.",
    "int_parsing": "정수를 입력하세요.",
    "int_from_float": "정수를 입력하세요.",
    "bool_type": "true 또는 false를 입력하세요.",
    "bool_parsing": "true 또는 false를 입력하세요.",
    "greater_than_equal": "허용 범위를 벗어났습니다.",
    "less_than_equal": "허용 범위를 벗어났습니다.",
    "greater_than": "허용 범위를 벗어났습니다.",
    "less_than": "허용 범위를 벗어났습니다.",
    "literal_error": "허용되지 않는 값입니다.",
    "enum": "허용되지 않는 값입니다.",
    "json_invalid": "JSON 형식이 올바르지 않습니다.",
    "dict_type": "객체 형식으로 입력하세요.",
    "model_type": "객체 형식으로 입력하세요.",
    "model_attributes_type": "객체 형식으로 입력하세요.",
    "list_type": "목록 형식으로 입력하세요.",
    "float_type": "숫자를 입력하세요.",
    "float_parsing": "숫자를 입력하세요.",
}


def _field_of(loc: tuple) -> str | None:
    parts = [str(p) for p in loc[1:] if not (isinstance(p, str) and "[" in p)]
    return ".".join(parts) or None


def _translate(err: dict) -> dict:
    etype = err.get("type", "")
    field = _field_of(tuple(err.get("loc", ())))
    if etype == "invalid_datetime":
        return {"code": "INVALID_DATETIME", "message": DT_MESSAGE, "field": field}
    if etype == "invalid_value":
        return {"code": "VALIDATION_ERROR", "message": err.get("msg", "입력값이 올바르지 않습니다."), "field": field}
    if etype == "missing" and field is None:
        return {"code": "VALIDATION_ERROR", "message": "요청 본문이 필요합니다.", "field": None}
    return {"code": "VALIDATION_ERROR", "message": _TYPE_MESSAGES.get(etype, "입력값이 올바르지 않습니다."), "field": field}


async def _api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
    return JSONResponse(status_code=exc.status, content=exc.body())


async def _validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    # 입력 원문(input)과 비밀번호가 응답에 섞이지 않도록 pydantic 오류를 자체 형식으로 다시 만든다.
    errors = [_translate(e) for e in exc.errors()]
    first = errors[0] if errors else {"code": "VALIDATION_ERROR", "message": "입력값이 올바르지 않습니다.", "field": None}
    return JSONResponse(status_code=400, content={**first, "errors": errors})


_HTTP_CODES = {404: ("NOT_FOUND", "요청한 경로를 찾을 수 없습니다."), 405: ("METHOD_NOT_ALLOWED", "허용되지 않는 메서드입니다.")}


async def _http_handler(_request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code, message = _HTTP_CODES.get(exc.status_code, ("HTTP_ERROR", "요청을 처리할 수 없습니다."))
    return JSONResponse(status_code=exc.status_code, content={"code": code, "message": message, "field": None})


class CatchAllMiddleware:
    """CORS 미들웨어 안쪽에서 500을 만들어 브라우저가 오류 본문을 읽을 수 있게 한다."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def _send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, _send)
        except Exception:
            trace_id = uuid.uuid4().hex
            logger.exception("처리되지 않은 오류 trace_id=%s path=%s", trace_id, scope.get("path"))
            if started:
                raise
            response = JSONResponse(
                status_code=500,
                content={"code": "INTERNAL_ERROR", "message": "서버 오류가 발생했습니다. 잠시 후 다시 시도하세요.", "trace_id": trace_id},
            )
            await response(scope, receive, send)


def install_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(ApiError, _api_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_handler)
