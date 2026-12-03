from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db import get_app_db, get_raw_db
from app.models.app import ResultCurrent, StationHourlyRow as R, User
from app.schemas import KstDateTime, OptKstDateTime, OptStr, PageReq
from app.security import require_permission
from app.services import analytics, results
from app.timeutil import fmt

router = APIRouter(prefix="/api/admin/results", tags=["관리자 · 전처리 결과 관리"])

ROW_SORTS = ("hour_start", "station_id", "station_name", "region_id", "checkout_count", "return_count", "net_outflow_count", "capacity")


class ApplyReq(BaseModel):
    upload_id: int


class CurrentReq(BaseModel):
    result_type: OptStr = None


class RowsReq(PageReq):
    period_start: KstDateTime
    region_id: OptStr = None
    station_id: OptStr = None
    q: OptStr = None
    hour_start: OptKstDateTime = None
    sort: Literal[ROW_SORTS] = "station_id"
    order: Literal["asc", "desc"] = "asc"


@router.post("/options")
def options(_: User = Depends(require_permission("results", "VIEW"))):
    return {"result_types": results.RESULT_TYPES}


@router.post("/preview")
def preview(
    file: UploadFile = File(...),
    result_type: str = Form(...),
    pin_name: str = Form(...),
    user: User = Depends(require_permission("results", "APPLY")),
    db: Session = Depends(get_app_db),
    raw_db: Session = Depends(get_raw_db),
):
    content = file.file.read()
    return results.preview(db, raw_db, user, file.filename or "", content, result_type, pin_name)


@router.post("/apply")
def apply(body: ApplyReq, user: User = Depends(require_permission("results", "APPLY")), db: Session = Depends(get_app_db), raw_db: Session = Depends(get_raw_db)):
    return results.apply(db, raw_db, user, body.upload_id)


@router.post("/current")
def current(body: CurrentReq, _: User = Depends(require_permission("results", "VIEW")), db: Session = Depends(get_app_db)):
    stmt = select(ResultCurrent).order_by(ResultCurrent.period_start.desc(), ResultCurrent.pin_name)
    if body.result_type:
        stmt = stmt.where(ResultCurrent.result_type == body.result_type)
    return {"items": [results.current_out(c) for c in db.scalars(stmt)]}


@router.post("/rows")
def rows(body: RowsReq, _: User = Depends(require_permission("results", "VIEW")), db: Session = Depends(get_app_db)):
    meta, has_period = analytics.build_meta(db, body.period_start)
    result = {"meta": meta, "total": 0, "page": body.page, "size": body.size, "items": []}
    if not has_period:
        return result
    filters = analytics.scope_filters(body.period_start, body.region_id, body.station_id)
    if body.q:
        pattern = analytics.escape_like(body.q)
        filters.append(or_(R.station_id.like(pattern), R.station_name.like(pattern), R.region_name.like(pattern)))
    if body.hour_start:
        filters.append(R.hour_start == body.hour_start)
    result["total"] = db.scalar(select(func.count(R.id)).where(*filters))
    col = getattr(R, body.sort)
    order = [col.desc() if body.order == "desc" else col.asc(), R.station_id.asc(), R.hour_start.asc()]
    stmt = select(R).where(*filters).order_by(*order).offset((body.page - 1) * body.size).limit(body.size)
    result["items"] = [
        {
            "region_id": r.region_id,
            "region_name": r.region_name,
            "station_id": r.station_id,
            "station_name": r.station_name,
            "hour_start": fmt(r.hour_start),
            "checkout_count": r.checkout_count,
            "return_count": r.return_count,
            "net_outflow_count": r.net_outflow_count,
            "capacity": r.capacity,
        }
        for r in db.scalars(stmt)
    ]
    return result


@router.post("/errors-csv", response_class=Response, responses={200: {"content": {"text/csv": {}}, "description": "오류 행 CSV(UTF-8 BOM)"}})
def errors_csv(body: ApplyReq, _: User = Depends(require_permission("results", "DOWNLOAD")), db: Session = Depends(get_app_db)):
    filename, content = results.errors_csv(db, body.upload_id)
    return Response(content, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{filename}"'})
