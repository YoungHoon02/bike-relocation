import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi

from app.config import get_settings
from app.errors import CatchAllMiddleware, install_error_handlers
from app.routers import admin_members, admin_permissions, admin_raw, admin_results, analytics, auth, faq, favorites, inspections

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")

ERROR_SCHEMA = {
    "type": "object",
    "properties": {
        "code": {"type": "string"},
        "message": {"type": "string"},
        "field": {"type": "string", "nullable": True},
        "row": {"type": "integer"},
        "errors": {"type": "array", "items": {"type": "object"}},
        "trace_id": {"type": "string"},
    },
    "required": ["code", "message"],
}
ERROR_RESPONSES = {
    "400": "입력 오류(VALIDATION_ERROR, INVALID_DATETIME 등). 요청 검증 오류도 422가 아닌 400으로 반환",
    "401": "미인증·세션 만료(UNAUTHORIZED)",
    "403": "권한 부족(MENU_FORBIDDEN, ACTION_FORBIDDEN, SCOPE_FORBIDDEN, FORBIDDEN)",
    "500": "서버 오류(INTERNAL_ERROR, trace_id 포함)",
}

app = FastAPI(title="공공자전거 대여소 재배치 API", version="1.0.0")
install_error_handlers(app)
app.add_middleware(CatchAllMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    allow_credentials=True,
    expose_headers=["Content-Disposition"],
)

for module in (auth, analytics, favorites, inspections, faq, admin_members, admin_permissions, admin_results, admin_raw):
    for name in ("router", "me_router", "admin_router"):
        if hasattr(module, name):
            app.include_router(getattr(module, name))


def custom_openapi() -> dict:
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
    schema.setdefault("components", {}).setdefault("schemas", {})["ErrorResponse"] = ERROR_SCHEMA
    for schemas_key in ("HTTPValidationError", "ValidationError"):
        schema["components"]["schemas"].pop(schemas_key, None)
    ref = {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/ErrorResponse"}}}}
    for path_item in schema.get("paths", {}).values():
        for operation in path_item.values():
            responses = operation.setdefault("responses", {})
            responses.pop("422", None)
            for status, description in ERROR_RESPONSES.items():
                responses.setdefault(status, {"description": description, **ref})
    app.openapi_schema = schema
    return schema


app.openapi = custom_openapi
