from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_app_db
from app.models.app import User
from app.schemas import OptKstDateTime, OptStr
from app.security import require_permission
from app.services import faq

router = APIRouter(prefix="/api/faq", tags=["FAQ 챗봇"])


class FaqFilters(BaseModel):
    period_start: OptKstDateTime = None
    region_id: OptStr = None
    station_id: OptStr = None


class AskReq(BaseModel):
    message: str = Field("", max_length=500)
    intent: str | None = Field(None, max_length=50)
    filters: FaqFilters = Field(default_factory=FaqFilters)


@router.post("/questions")
def questions(_: User = Depends(require_permission("faq", "VIEW"))):
    return {"items": faq.supported_questions()}


@router.post("/ask")
def ask(body: AskReq, _: User = Depends(require_permission("faq", "VIEW")), db: Session = Depends(get_app_db)):
    f = body.filters
    return faq.ask(db, body.message, body.intent, f.period_start, f.region_id, f.station_id)
