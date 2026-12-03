from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_raw_db
from app.errors import ApiError
from app.models.app import User
from app.models.raw import RawBikeCheckout, RawBikeReturn, RawBikeUpdate, RawLoadFile, RawStation
from app.schemas import OptKstDateTime
from app.security import require_permission
from app.services.analytics import escape_like
from app.timeutil import fmt

router = APIRouter(prefix="/api/admin/raw", tags=["관리자 · 별도 데이터 관리"])

FileKind = Literal["stations", "checkouts", "returns", "updates"]
_EVENT_FILTERS = [
    {"field": "event_id", "label": "이벤트 ID", "type": "exact"},
    {"field": "station_id", "label": "대여소 ID", "type": "exact"},
    {"field": "event_type", "label": "이벤트 유형", "type": "exact"},
]
_EVENT_COLUMNS = ["event_id", "station_id", "event_at", "event_type", "updated_at"]
KINDS = {
    "stations": {
        "model": RawStation,
        "label": "대여소 기준표(master.csv)",
        "date_fields": ["loaded_at"],
        "columns": ["station_id", "station_name", "region_id", "region_name", "capacity", "latitude", "longitude", "loaded_at"],
        "filters": [
            {"field": "station_id", "label": "대여소 ID", "type": "exact"},
            {"field": "region_id", "label": "권역 ID", "type": "exact"},
            {"field": "station_name", "label": "대여소 이름", "type": "partial"},
            {"field": "region_name", "label": "권역 이름", "type": "partial"},
            {"field": "capacity", "label": "거치 용량", "type": "range"},
            {"field": "latitude", "label": "위도", "type": "range"},
            {"field": "longitude", "label": "경도", "type": "range"},
        ],
    },
    "checkouts": {"model": RawBikeCheckout, "label": "대여 이력(events_checkout.csv)", "date_fields": ["event_at", "updated_at"], "columns": _EVENT_COLUMNS, "filters": _EVENT_FILTERS},
    "returns": {"model": RawBikeReturn, "label": "반납 이력(events_return.csv)", "date_fields": ["event_at", "updated_at"], "columns": _EVENT_COLUMNS, "filters": _EVENT_FILTERS},
    "updates": {"model": RawBikeUpdate, "label": "정정 이력(events_update.csv)", "date_fields": ["event_at", "updated_at"], "columns": _EVENT_COLUMNS, "filters": _EVENT_FILTERS},
}


class QueryReq(BaseModel):
    file_kind: FileKind
    date_field: str | None = None
    date_from: OptKstDateTime = None
    date_to: OptKstDateTime = None
    filters: dict[str, object] = Field(default_factory=dict)
    page: int = Field(1, ge=1)
    size: int = Field(50, ge=1, le=200)


def _current_file(db: Session, kind: str) -> RawLoadFile | None:
    return db.scalar(select(RawLoadFile).where(RawLoadFile.file_kind == kind, RawLoadFile.is_current.is_(True)).order_by(RawLoadFile.id.desc()).limit(1))


def _number(value, field: str):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ApiError(400, "VALIDATION_ERROR", "범위 값은 숫자로 입력하세요.", field)
    return Decimal(str(value))


def _cell(value):
    if hasattr(value, "strftime"):
        return fmt(value)
    if isinstance(value, Decimal):
        return float(value)
    return value


@router.post("/files")
def files(_: User = Depends(require_permission("raw_data", "VIEW")), db: Session = Depends(get_raw_db)):
    items = []
    for kind, spec in KINDS.items():
        f = _current_file(db, kind)
        items.append(
            {
                "file_kind": kind,
                "label": spec["label"],
                "file_name": f.file_name if f else None,
                "row_count": f.row_count if f else None,
                "error_count": f.error_count if f else None,
                "loaded_at": fmt(f.loaded_at) if f else None,
                "date_field": spec["date_fields"][0],
                "date_fields": spec["date_fields"],
                "columns": spec["columns"],
                "filters": spec["filters"],
            }
        )
    return {"items": items}


@router.post("/query")
def query(body: QueryReq, _: User = Depends(require_permission("raw_data", "VIEW")), db: Session = Depends(get_raw_db)):
    spec = KINDS[body.file_kind]
    model = spec["model"]
    date_field = body.date_field or spec["date_fields"][0]
    if date_field not in spec["date_fields"]:
        raise ApiError(400, "VALIDATION_ERROR", "이 파일에서 사용할 수 없는 날짜 필드입니다.", "date_field")
    if body.date_from and body.date_to and body.date_from >= body.date_to:
        raise ApiError(400, "INVALID_RANGE", "종료 시각은 시작 시각보다 늦어야 합니다.", "date_to")
    result = {"file_kind": body.file_kind, "total": 0, "page": body.page, "size": body.size, "columns": spec["columns"], "items": []}
    current = _current_file(db, body.file_kind)
    if current is None:
        return result
    conditions = [model.load_file_id == current.id]
    date_col = getattr(model, date_field)
    if body.date_from:
        conditions.append(date_col >= body.date_from)
    if body.date_to:
        conditions.append(date_col < body.date_to)
    filter_types = {f["field"]: f["type"] for f in spec["filters"]}
    for name, value in body.filters.items():
        field = f"filters.{name}"
        if name not in filter_types:
            raise ApiError(400, "VALIDATION_ERROR", "지원하지 않는 조회 조건입니다.", field)
        if value is None or value == "":
            continue
        col = getattr(model, name)
        kind = filter_types[name]
        if kind == "range":
            if not isinstance(value, dict) or set(value) - {"min", "max"}:
                raise ApiError(400, "VALIDATION_ERROR", '범위 조건은 {"min":..,"max":..} 형식으로 입력하세요.', field)
            low = _number(value["min"], field) if value.get("min") is not None else None
            high = _number(value["max"], field) if value.get("max") is not None else None
            if low is not None and high is not None and low > high:
                raise ApiError(400, "INVALID_RANGE", "최솟값이 최댓값보다 큽니다.", field)
            if low is not None:
                conditions.append(col >= low)
            if high is not None:
                conditions.append(col <= high)
            continue
        if not isinstance(value, str):
            raise ApiError(400, "VALIDATION_ERROR", "문자열로 입력하세요.", field)
        value = value.strip()
        if value:
            conditions.append(col.like(escape_like(value)) if kind == "partial" else col == value)
    result["total"] = db.scalar(select(func.count(model.id)).where(*conditions))
    rows = db.scalars(select(model).where(*conditions).order_by(model.row_no).offset((body.page - 1) * body.size).limit(body.size)).all()
    result["items"] = [{"row_no": r.row_no, **{c: _cell(getattr(r, c)) for c in spec["columns"]}} for r in rows]
    return result
