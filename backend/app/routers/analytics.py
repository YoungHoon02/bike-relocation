from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_app_db
from app.models.app import Favorite, InspectionRequest, User
from app.schemas import KstDateTime, OptStr, PageReq, StationId
from app.security import require_any_permission, require_permission
from app.services import analytics as svc
from app.services.inspections import request_out

router = APIRouter(prefix="/api", tags=["사용자 분석"])


class PeriodReq(BaseModel):
    period_start: KstDateTime


class SummaryReq(BaseModel):
    period_start: KstDateTime
    region_id: OptStr = None
    station_id: OptStr = None
    candidate_only: bool = False
    ranking_limit: int = Field(10, ge=1, le=100)


class CompareReq(BaseModel):
    base_start: KstDateTime
    compare_start: KstDateTime
    hours: int = Field(1, ge=1, le=3)
    region_id: OptStr = None
    station_id: OptStr = None


class StationsReq(PageReq):
    period_start: KstDateTime
    region_id: OptStr = None
    station_id: OptStr = None
    q: OptStr = None
    candidate_only: bool = False
    sort: Literal[svc.STATION_SORTS] = "net_outflow_count"
    order: Literal["asc", "desc"] = "desc"


class StationDetailReq(BaseModel):
    period_start: KstDateTime
    station_id: StationId


@router.post("/periods/list")
def periods_list(_: User = Depends(require_any_permission(("dashboard", "VIEW"), ("stations", "VIEW"))), db: Session = Depends(get_app_db)):
    return svc.periods_list(db)


@router.post("/regions/list")
def regions_list(body: PeriodReq, _: User = Depends(require_permission("stations", "VIEW")), db: Session = Depends(get_app_db)):
    return svc.regions_list(db, body.period_start)


@router.post("/dashboard/summary")
def dashboard_summary(body: SummaryReq, _: User = Depends(require_permission("dashboard", "VIEW")), db: Session = Depends(get_app_db)):
    return svc.dashboard_summary(db, body.period_start, body.region_id, body.station_id, body.candidate_only, body.ranking_limit)


@router.post("/dashboard/compare")
def dashboard_compare(body: CompareReq, _: User = Depends(require_permission("dashboard", "VIEW")), db: Session = Depends(get_app_db)):
    return svc.dashboard_compare(db, body.base_start, body.compare_start, body.hours, body.region_id, body.station_id)


@router.post("/stations/list")
def stations_list(body: StationsReq, _: User = Depends(require_permission("stations", "VIEW")), db: Session = Depends(get_app_db)):
    return svc.stations_list(db, body)


@router.post("/stations/detail")
def station_detail(body: StationDetailReq, user: User = Depends(require_permission("stations", "VIEW")), db: Session = Depends(get_app_db)):
    meta, has_period = svc.build_meta(db, body.period_start)
    totals = svc.station_totals(db, body.period_start, body.station_id) if has_period else None
    is_favorite = db.get(Favorite, (user.id, body.station_id)) is not None
    my_requests = db.scalars(select(InspectionRequest).where(InspectionRequest.requester_id == user.id, InspectionRequest.station_id == body.station_id).order_by(InspectionRequest.id.desc())).all()
    result = {
        "meta": meta,
        "found": totals is not None,
        "station": None,
        "totals": None,
        "hourly": [],
        "is_candidate": False,
        "candidate_reason": None,
        "candidate_threshold": svc.CANDIDATE_THRESHOLD,
        "is_favorite": is_favorite,
        "my_requests": [request_out(r) for r in my_requests],
    }
    if totals:
        result.update(
            station={k: totals[k] for k in ("station_id", "station_name", "region_id", "region_name", "capacity")},
            totals={k: totals[k] for k in ("checkout_count", "return_count", "net_outflow_count")},
            hourly=svc.hourly_rows(db, svc.scope_filters(body.period_start, station_id=body.station_id)),
            is_candidate=totals["is_candidate"],
            candidate_reason=svc.candidate_reason(totals["net_outflow_count"]),
        )
    return result
