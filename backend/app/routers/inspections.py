from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.db import get_app_db
from app.errors import ApiError, not_found
from app.models.app import InspectionRequest, InspectionRequestLog, User
from app.schemas import IdReq, KstDateTime, OptStr, PageReq, StationId
from app.security import require_permission
from app.services import analytics
from app.services.inspections import REASON_REQUIRED_STATUSES, TRANSITIONS, request_logs, request_out
from app.timeutil import now_kst

router = APIRouter(prefix="/api/inspections", tags=["점검 요청(사용자)"])
admin_router = APIRouter(prefix="/api/admin/inspections", tags=["관리자 · 조치 요청 관리"])

Status = Literal["RECEIVED", "REVIEWING", "DONE", "ON_HOLD"]


class CreateReq(BaseModel):
    station_id: StationId
    period_start: KstDateTime
    reason: str | None = Field(None, max_length=1000)


class MyListReq(PageReq):
    status: Status | None = None


def _reason_or_raise(reason: str | None) -> str:
    reason = (reason or "").strip()
    if not reason:
        raise ApiError(400, "REASON_REQUIRED", "사유를 입력하세요.", "reason")
    return reason


def _get(db: Session, request_id: int) -> InspectionRequest:
    req = db.get(InspectionRequest, request_id)
    if req is None:
        raise not_found("점검 요청을 찾을 수 없습니다. 목록을 다시 조회하세요.")
    return req


def _paged(db: Session, filters: list, page: int, size: int) -> dict:
    total = db.scalar(select(func.count(InspectionRequest.id)).where(*filters))
    rows = db.scalars(select(InspectionRequest).where(*filters).order_by(InspectionRequest.id.desc()).offset((page - 1) * size).limit(size)).all()
    return {"total": total, "page": page, "size": size, "items": [request_out(r) for r in rows]}


@router.post(
    "/create",
    dependencies=[Depends(require_permission("stations", "VIEW"))],
)
def create_request(body: CreateReq, user: User = Depends(require_permission("my_requests", "CREATE")), db: Session = Depends(get_app_db)):
    reason = _reason_or_raise(body.reason)
    totals = analytics.station_totals(db, body.period_start, body.station_id) if analytics.current_of(db, body.period_start) else None
    if totals is None:
        raise not_found("선택 기간 결과에 해당 대여소가 없습니다.")
    now = now_kst()
    req = InspectionRequest(
        station_id=body.station_id,
        station_name=totals["station_name"],
        period_start=body.period_start,
        period_end=analytics.period_end_of(body.period_start),
        net_outflow_count=totals["net_outflow_count"],
        reason=reason,
        requester_id=user.id,
        status="RECEIVED",
        version=1,
        created_at=now,
        updated_at=now,
    )
    db.add(req)
    db.flush()
    db.add(InspectionRequestLog(request_id=req.id, from_status=None, to_status="RECEIVED", reason=reason, actor_user_id=user.id, created_at=now))
    db.commit()
    db.refresh(req)
    return request_out(req)


@router.post("/my-list")
def my_list(body: MyListReq, user: User = Depends(require_permission("my_requests", "VIEW")), db: Session = Depends(get_app_db)):
    filters = [InspectionRequest.requester_id == user.id]
    if body.status:
        filters.append(InspectionRequest.status == body.status)
    return _paged(db, filters, body.page, body.size)


@router.post("/my-detail")
def my_detail(body: IdReq, user: User = Depends(require_permission("my_requests", "VIEW")), db: Session = Depends(get_app_db)):
    req = _get(db, body.id)
    if req.requester_id != user.id:
        raise ApiError(403, "FORBIDDEN", "본인이 등록한 요청만 조회할 수 있습니다.")
    return {**request_out(req), "logs": request_logs(db, req.id)}


class AdminListReq(PageReq):
    status: Status | None = None
    station_id: OptStr = None
    q: OptStr = None


class TransitionReq(BaseModel):
    id: int
    version: int
    to_status: Status
    reason: str | None = Field(None, max_length=1000)
    relocation_qty: int | None = Field(None, ge=0, le=100000)


@admin_router.post("/list")
def admin_list(body: AdminListReq, _: User = Depends(require_permission("inspections", "VIEW")), db: Session = Depends(get_app_db)):
    filters = []
    if body.status:
        filters.append(InspectionRequest.status == body.status)
    if body.station_id:
        filters.append(InspectionRequest.station_id == body.station_id)
    if body.q:
        pattern = analytics.escape_like(body.q)
        requester_ids = select(User.id).where(or_(User.login_id.like(pattern), User.display_name.like(pattern)))
        filters.append(
            or_(
                InspectionRequest.station_id.like(pattern),
                InspectionRequest.station_name.like(pattern),
                InspectionRequest.requester_id.in_(requester_ids),
            )
        )
    return _paged(db, filters, body.page, body.size)


@admin_router.post("/detail")
def admin_detail(body: IdReq, _: User = Depends(require_permission("inspections", "VIEW")), db: Session = Depends(get_app_db)):
    req = _get(db, body.id)
    return {**request_out(req), "logs": request_logs(db, req.id), "allowed_transitions": list(TRANSITIONS[req.status])}


@admin_router.post("/transition")
def admin_transition(body: TransitionReq, user: User = Depends(require_permission("inspections", "UPDATE")), db: Session = Depends(get_app_db)):
    reason = body.reason.strip() if body.reason and body.reason.strip() else None
    if body.to_status in REASON_REQUIRED_STATUSES:
        reason = _reason_or_raise(reason)
    req = _get(db, body.id)
    if req.version != body.version:
        raise ApiError(409, "VERSION_CONFLICT", "다른 관리자가 먼저 처리했습니다. 최신 상태를 확인하세요.", current=request_out(req))
    from_status = req.status
    if body.to_status not in TRANSITIONS[from_status]:
        raise ApiError(409, "INVALID_TRANSITION", "현재 상태에서 허용되지 않는 전환입니다.", current=request_out(req))
    now = now_kst()
    values = {"status": body.to_status, "version": req.version + 1, "handled_by": user.id, "handled_at": now, "updated_at": now}
    if reason is not None:
        values["result_note"] = reason
    if body.relocation_qty is not None:
        values["relocation_qty"] = body.relocation_qty
    # 조회한 version과 DB 값이 같을 때만 갱신해 동시 처리 중 늦은 요청을 409로 돌려보낸다.
    result = db.execute(update(InspectionRequest).where(InspectionRequest.id == req.id, InspectionRequest.version == body.version).values(**values))
    if result.rowcount != 1:
        db.rollback()
        raise ApiError(409, "VERSION_CONFLICT", "다른 관리자가 먼저 처리했습니다. 최신 상태를 확인하세요.", current=request_out(_get(db, body.id)))
    db.add(InspectionRequestLog(request_id=req.id, from_status=from_status, to_status=body.to_status, reason=reason, relocation_qty=body.relocation_qty, actor_user_id=user.id, created_at=now))
    db.commit()
    db.expire_all()
    return request_out(_get(db, body.id))
