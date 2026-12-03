from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import delete, exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import get_app_db
from app.errors import ApiError, not_found
from app.models.app import Favorite, SavedFilter, StationHourlyRow, User
from app.schemas import KstDateTime, OptKstDateTime, OptStr, StationId
from app.security import require_permission
from app.services import analytics as svc
from app.timeutil import fmt

router = APIRouter(prefix="/api", tags=["관심 대여소·조회 조건"])


class PeriodReq(BaseModel):
    period_start: KstDateTime


class StationReq(BaseModel):
    station_id: StationId


@router.post("/favorites/list")
def favorites_list(body: PeriodReq, user: User = Depends(require_permission("favorites", "VIEW")), db: Session = Depends(get_app_db)):
    meta, has_period = svc.build_meta(db, body.period_start)
    favorites = db.scalars(select(Favorite).where(Favorite.user_id == user.id).order_by(Favorite.created_at, Favorite.station_id)).all()
    totals = {}
    if has_period and favorites:
        rows = db.execute(svc.station_agg(svc.scope_filters(body.period_start) + [StationHourlyRow.station_id.in_([f.station_id for f in favorites])])).all()
        totals = {r.station_id: svc.station_item(r) for r in rows}
    items = []
    for fav in favorites:
        t = totals.get(fav.station_id)
        items.append(
            {
                "station_id": fav.station_id,
                "station_name": t["station_name"] if t else None,
                "region_name": t["region_name"] if t else None,
                "capacity": t["capacity"] if t else None,
                "checkout_count": t["checkout_count"] if t else None,
                "return_count": t["return_count"] if t else None,
                "net_outflow_count": t["net_outflow_count"] if t else None,
                "is_candidate": t["is_candidate"] if t else None,
                "found": t is not None,
                "created_at": fmt(fav.created_at),
            }
        )
    return {"meta": meta, "items": items}


@router.post("/favorites/add")
def favorites_add(body: StationReq, user: User = Depends(require_permission("favorites", "CREATE")), db: Session = Depends(get_app_db)):
    if db.get(Favorite, (user.id, body.station_id)) is not None:
        return {"ok": True}
    if not db.scalar(select(exists().where(StationHourlyRow.station_id == body.station_id))):
        raise not_found("반영된 결과에 없는 대여소입니다.")
    db.add(Favorite(user_id=user.id, station_id=body.station_id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
    return {"ok": True}


@router.post("/favorites/remove")
def favorites_remove(body: StationReq, user: User = Depends(require_permission("favorites", "UPDATE")), db: Session = Depends(get_app_db)):
    db.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.station_id == body.station_id))
    db.commit()
    return {"ok": True}


class FilterBody(BaseModel):
    period_start: OptKstDateTime = None
    region_id: OptStr = None
    station_id: OptStr = None
    q: OptStr = None
    candidate_only: bool = False
    sort: OptStr = None
    order: OptStr = None


class SaveFilterReq(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    filter: FilterBody


class FilterIdReq(BaseModel):
    id: int


def _filter_json(f: FilterBody) -> dict:
    data = f.model_dump()
    data["period_start"] = fmt(f.period_start)
    return data


@router.post("/saved-filters/list")
def saved_filters_list(user: User = Depends(require_permission("stations", "VIEW")), db: Session = Depends(get_app_db)):
    rows = db.scalars(select(SavedFilter).where(SavedFilter.user_id == user.id).order_by(SavedFilter.created_at.desc(), SavedFilter.id.desc())).all()
    return {"items": [{"id": r.id, "name": r.name, "filter": r.filter_json, "created_at": fmt(r.created_at)} for r in rows]}


@router.post("/saved-filters/save")
def saved_filters_save(body: SaveFilterReq, user: User = Depends(require_permission("stations", "VIEW")), db: Session = Depends(get_app_db)):
    name = body.name.strip()
    if not name:
        raise ApiError(400, "VALIDATION_ERROR", "조건 이름을 입력하세요.", "name")
    row = db.scalar(select(SavedFilter).where(SavedFilter.user_id == user.id, SavedFilter.name == name))
    if row is None:
        row = SavedFilter(user_id=user.id, name=name, filter_json=_filter_json(body.filter))
        db.add(row)
    else:
        row.filter_json = _filter_json(body.filter)
    db.commit()
    return {"id": row.id}


@router.post("/saved-filters/delete")
def saved_filters_delete(body: FilterIdReq, user: User = Depends(require_permission("stations", "VIEW")), db: Session = Depends(get_app_db)):
    row = db.get(SavedFilter, body.id)
    if row is None or row.user_id != user.id:
        raise not_found("저장된 조회 조건을 찾을 수 없습니다.")
    db.delete(row)
    db.commit()
    return {"ok": True}
