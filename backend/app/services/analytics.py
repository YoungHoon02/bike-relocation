from datetime import datetime, timedelta

from sqlalchemy import Select, exists, func, or_, select
from sqlalchemy.orm import Session

from app.models.app import ResultCurrent, ResultUpload, StationHourlyRow as R
from app.timeutil import fmt, signed

RESULT_TYPE = "station_hourly"
PIN_NAME = "station_hourly"
PERIOD_HOURS = 3
CANDIDATE_THRESHOLD = 10
UNIT = "건"
STATION_SORTS = ("net_outflow_count", "checkout_count", "return_count", "capacity", "station_id", "station_name")


def period_end_of(period_start: datetime) -> datetime:
    return period_start + timedelta(hours=PERIOD_HOURS)


def has_any_result(db: Session) -> bool:
    return bool(db.scalar(select(exists().where(ResultCurrent.result_type == RESULT_TYPE, ResultCurrent.pin_name == PIN_NAME))))


def current_of(db: Session, period_start: datetime) -> ResultCurrent | None:
    return db.get(ResultCurrent, (RESULT_TYPE, PIN_NAME, period_start, period_end_of(period_start)))


def build_meta(db: Session, period_start: datetime) -> tuple[dict, bool]:
    current = current_of(db, period_start)
    upload = current.current_upload if current else None
    meta = {
        "period_start": fmt(period_start),
        "period_end": fmt(period_end_of(period_start)),
        "unit": UNIT,
        "uploaded_at": fmt(upload.uploaded_at) if upload else None,
        "file_name": upload.original_filename if upload else None,
        "has_any_result": current is not None or has_any_result(db),
        "has_period_result": current is not None,
    }
    return meta, current is not None


def escape_like(text: str) -> str:
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def scope_filters(period_start: datetime, region_id: str | None = None, station_id: str | None = None, rush_hours_only: bool = False) -> list:
    filters = [R.result_type == RESULT_TYPE, R.pin_name == PIN_NAME, R.period_start == period_start, R.period_end == period_end_of(period_start)]
    if region_id:
        filters.append(R.region_id == region_id)
    if station_id:
        filters.append(R.station_id == station_id)
    if rush_hours_only:
        filters += [func.hour(R.hour_start) >= 7, func.hour(R.hour_start) < 10]
    return filters


def station_agg(filters: list) -> Select:
    return (
        select(
            R.station_id.label("station_id"),
            func.max(R.station_name).label("station_name"),
            func.max(R.region_id).label("region_id"),
            func.max(R.region_name).label("region_name"),
            func.max(R.capacity).label("capacity"),
            func.sum(R.checkout_count).label("checkout_count"),
            func.sum(R.return_count).label("return_count"),
            func.sum(R.net_outflow_count).label("net_outflow_count"),
        )
        .where(*filters)
        .group_by(R.station_id)
    )


def station_item(row) -> dict:
    net = int(row.net_outflow_count)
    return {
        "station_id": row.station_id,
        "station_name": row.station_name,
        "region_id": row.region_id,
        "region_name": row.region_name,
        "capacity": int(row.capacity),
        "checkout_count": int(row.checkout_count),
        "return_count": int(row.return_count),
        "net_outflow_count": net,
        "is_candidate": net >= CANDIDATE_THRESHOLD,
    }


def hourly_rows(db: Session, filters: list) -> list[dict]:
    rows = db.execute(select(R.hour_start, func.sum(R.checkout_count), func.sum(R.return_count), func.sum(R.net_outflow_count)).where(*filters).group_by(R.hour_start).order_by(R.hour_start)).all()
    return [{"hour_start": fmt(h), "checkout_count": int(c), "return_count": int(r), "net_outflow_count": int(n)} for h, c, r, n in rows]


def dashboard_summary(db: Session, period_start, region_id, station_id, candidate_only: bool, ranking_limit: int) -> dict:
    meta, has_period = build_meta(db, period_start)
    result = {"meta": meta, "kpi": {"net_outflow_count": None, "checkout_count": None, "return_count": None}, "hourly": [], "ranking": [], "candidate_threshold": CANDIDATE_THRESHOLD}
    if not has_period:
        return result
    filters = scope_filters(period_start, region_id, station_id, rush_hours_only=True)
    count, checkout, ret, net = db.execute(select(func.count(R.id), func.sum(R.checkout_count), func.sum(R.return_count), func.sum(R.net_outflow_count)).where(*filters)).one()
    if count:
        result["kpi"] = {"net_outflow_count": int(net), "checkout_count": int(checkout), "return_count": int(ret)}
    result["hourly"] = hourly_rows(db, filters)
    stmt = station_agg(filters)
    if candidate_only:
        stmt = stmt.having(func.sum(R.net_outflow_count) >= CANDIDATE_THRESHOLD)
    stmt = stmt.order_by(func.sum(R.net_outflow_count).desc(), R.station_id.asc()).limit(ranking_limit)
    result["ranking"] = [{"rank": i, **station_item(row)} for i, row in enumerate(db.execute(stmt).all(), start=1)]
    return result


def _segment(db: Session, start: datetime, hours: int, region_id, station_id) -> dict:
    end = start + timedelta(hours=hours)
    segment = {"start": fmt(start), "end": fmt(end), "value": None, "available": False, "uploaded_at": None}
    current = db.scalar(
        select(ResultCurrent)
        .join(ResultUpload, ResultUpload.id == ResultCurrent.current_upload_id)
        .where(ResultCurrent.result_type == RESULT_TYPE, ResultCurrent.pin_name == PIN_NAME, ResultCurrent.period_start <= start, ResultCurrent.period_end >= end)
        .order_by(ResultUpload.uploaded_at.desc(), ResultUpload.id.desc())
        .limit(1)
    )
    if current is None:
        return segment
    filters = [
        R.result_type == RESULT_TYPE,
        R.pin_name == PIN_NAME,
        R.period_start == current.period_start,
        R.period_end == current.period_end,
        R.hour_start >= start,
        R.hour_start < end,
    ]
    if region_id:
        filters.append(R.region_id == region_id)
    if station_id:
        filters.append(R.station_id == station_id)
    count, net = db.execute(select(func.count(R.id), func.sum(R.net_outflow_count)).where(*filters)).one()
    if count:
        segment.update(value=int(net), available=True, uploaded_at=fmt(current.current_upload.uploaded_at))
    return segment


def dashboard_compare(db: Session, base_start, compare_start, hours: int, region_id, station_id) -> dict:
    base = _segment(db, base_start, hours, region_id, station_id)
    compare = _segment(db, compare_start, hours, region_id, station_id)
    both = base["available"] and compare["available"]
    uploaded = [s["uploaded_at"] for s in (base, compare) if s["uploaded_at"]]
    return {
        "metric": "net_outflow_count",
        "unit": UNIT,
        "hours": hours,
        "base": base,
        "compare": compare,
        "diff": compare["value"] - base["value"] if both else None,
        "uploaded_at": max(uploaded) if uploaded else None,
    }


def stations_list(db: Session, req) -> dict:
    meta, has_period = build_meta(db, req.period_start)
    result = {"meta": meta, "total": 0, "page": req.page, "size": req.size, "items": []}
    if not has_period:
        return result
    filters = scope_filters(req.period_start, req.region_id, req.station_id)
    if req.q:
        pattern = escape_like(req.q)
        filters.append(or_(R.station_id.like(pattern), R.station_name.like(pattern)))
    stmt = station_agg(filters)
    if req.candidate_only:
        stmt = stmt.having(func.sum(R.net_outflow_count) >= CANDIDATE_THRESHOLD)
    sq = stmt.subquery()
    result["total"] = db.scalar(select(func.count()).select_from(sq))
    sort_col = sq.c[req.sort]
    order = [sort_col.desc() if req.order == "desc" else sort_col.asc()]
    if req.sort != "station_id":
        order.append(sq.c.station_id.asc())
    rows = db.execute(select(sq).order_by(*order).offset((req.page - 1) * req.size).limit(req.size)).all()
    result["items"] = [station_item(r) for r in rows]
    return result


def station_totals(db: Session, period_start: datetime, station_id: str) -> dict | None:
    row = db.execute(station_agg(scope_filters(period_start, station_id=station_id))).first()
    return station_item(row) if row else None


def candidate_reason(net: int) -> str:
    verdict = "이상입니다" if net >= CANDIDATE_THRESHOLD else "미만입니다"
    return f"선택 기간 순유출 합계 {signed(net)}건이 기준 +{CANDIDATE_THRESHOLD}건 {verdict}."


def regions_list(db: Session, period_start: datetime) -> dict:
    meta, has_period = build_meta(db, period_start)
    items = []
    if has_period:
        rows = db.execute(
            select(R.region_id, func.max(R.region_name), func.count(func.distinct(R.station_id)))
            .where(*scope_filters(period_start))
            .group_by(R.region_id)
            .order_by(func.max(R.region_name), R.region_id)
        ).all()
        items = [{"region_id": rid, "region_name": name, "station_count": int(cnt)} for rid, name, cnt in rows]
    return {"meta": meta, "items": items}


def periods_list(db: Session) -> dict:
    rows = db.scalars(select(ResultCurrent).where(ResultCurrent.result_type == RESULT_TYPE, ResultCurrent.pin_name == PIN_NAME).order_by(ResultCurrent.period_start.desc())).all()
    return {
        "has_any_result": bool(rows),
        "items": [
            {
                "period_start": fmt(c.period_start),
                "period_end": fmt(c.period_end),
                "uploaded_at": fmt(c.current_upload.uploaded_at),
                "file_name": c.current_upload.original_filename,
            }
            for c in rows
        ],
    }
