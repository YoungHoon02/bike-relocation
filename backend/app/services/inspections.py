from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.app import InspectionRequest, InspectionRequestLog
from app.services.users import user_brief
from app.timeutil import fmt

STATUS_NAMES = {"RECEIVED": "접수", "REVIEWING": "검토 중", "DONE": "완료", "ON_HOLD": "보류"}
TRANSITIONS = {"RECEIVED": ("REVIEWING",), "REVIEWING": ("DONE", "ON_HOLD"), "ON_HOLD": ("REVIEWING",), "DONE": ()}
REASON_REQUIRED_STATUSES = ("DONE", "ON_HOLD")


def request_out(req: InspectionRequest) -> dict:
    return {
        "id": req.id,
        "station_id": req.station_id,
        "station_name": req.station_name,
        "period_start": fmt(req.period_start),
        "period_end": fmt(req.period_end),
        "net_outflow_count": req.net_outflow_count,
        "reason": req.reason,
        "status": req.status,
        "status_name": STATUS_NAMES[req.status],
        "relocation_qty": req.relocation_qty,
        "result_note": req.result_note,
        "handled_by_name": req.handler.display_name if req.handler else None,
        "handled_at": fmt(req.handled_at),
        "version": req.version,
        "created_at": fmt(req.created_at),
        "requester": user_brief(req.requester),
    }


def request_logs(db: Session, request_id: int) -> list[dict]:
    logs = db.scalars(select(InspectionRequestLog).where(InspectionRequestLog.request_id == request_id).order_by(InspectionRequestLog.id)).all()
    return [
        {
            "id": log.id,
            "from_status": log.from_status,
            "to_status": log.to_status,
            "to_status_name": STATUS_NAMES[log.to_status],
            "reason": log.reason,
            "relocation_qty": log.relocation_qty,
            "actor_name": log.actor.display_name,
            "created_at": fmt(log.created_at),
        }
        for log in logs
    ]
