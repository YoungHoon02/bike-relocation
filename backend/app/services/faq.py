import logging
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.app import ResultCurrent, StationHourlyRow as R
from app.services import analytics as svc
from app.timeutil import signed

logger = logging.getLogger("app.faq")


@dataclass(frozen=True)
class Intent:
    code: str
    question: str
    keyword_sets: tuple[tuple[str, ...], ...]
    numeric: bool = False


# 더 구체적인 의도를 앞에 둔다. 각 keyword_set은 모든 단어가 포함되어야 일치하며, 먼저 일치한 의도를 사용한다.
INTENTS = (
    Intent("top_station", "순유출 1위 대여소는 어디인가요?", (("1위",), ("순유출", "가장"), ("순유출", "최대"), ("순유출", "제일"), ("top",)), True),
    Intent("candidate_rule", "재배치 점검 후보 기준은 무엇인가요?", (("후보", "기준"), ("후보", "조건"), ("후보", "선정"))),
    Intent("candidate_count", "재배치 점검 후보는 몇 곳인가요?", (("후보",),), True),
    Intent("net_definition", "순유출은 무엇을 뜻하나요?", (("순유출", "뜻"), ("순유출", "의미"), ("순유출이란",), ("순유출", "무엇"), ("순유출", "정의"))),
    Intent("checkout_count", "출근 시간 대여 건수는 얼마인가요?", (("대여", "건수"), ("대여건수",), ("대여량",), ("빌린",), ("대여", "몇"))),
    Intent("net_outflow", "출근 시간 순유출은 얼마인가요?", (("순유출",),), True),
    Intent("request_how", "재배치 점검 요청은 어떻게 하나요?", (("요청",), ("신청",))),
    Intent("data_basis", "데이터는 어떤 기준으로 집계되나요?", (("데이터",), ("기준", "기간"), ("업로드",), ("언제",), ("집계",))),
)
INTENT_MAP = {i.code: i for i in INTENTS}
NUMERIC_INTENTS = {"top_station", "candidate_count", "checkout_count", "net_outflow"}

STATIC_ANSWERS = {
    "candidate_rule": f"선택 기간(출근 시간 3시간)의 대여소별 순유출 합계가 +{svc.CANDIDATE_THRESHOLD}건 이상이면 재배치 점검 후보입니다. 기준은 고정값입니다.",
    "net_definition": "순유출은 대여 건수에서 반납 건수를 뺀 값입니다. 양수이면 자전거가 빠져나간 대여소로, 재배치 판단에 참고합니다. 실제 재고와는 다릅니다.",
    "request_how": "대여소 상세 화면에서 '재배치 점검 요청'에 사유를 입력해 등록합니다. 처리 상태는 '내 점검 요청' 메뉴에서 확인할 수 있습니다.",
    "data_basis": "관리자가 반영한 최신 SYNCBOX 결과 Excel의 대여소·시간대 집계를 사용합니다. 대시보드 수치는 07:00 이상 10:00 미만 시간대 행만 합산합니다.",
}


def supported_questions() -> list[dict]:
    return [{"intent": i.code, "question": i.question} for i in INTENTS]


def match_intent(message: str) -> str | None:
    text = message.lower().replace(" ", "")
    for intent in INTENTS:
        if any(all(k.replace(" ", "") in text for k in ks) for ks in intent.keyword_sets):
            return intent.code
    return None


def _latest_period(db: Session) -> datetime | None:
    return db.scalar(
        select(ResultCurrent.period_start).where(ResultCurrent.result_type == svc.RESULT_TYPE, ResultCurrent.pin_name == svc.PIN_NAME).order_by(ResultCurrent.period_start.desc()).limit(1)
    )


def _scope_label(meta: dict, region_id: str | None, station_id: str | None) -> str:
    target = f"대여소 {station_id}" if station_id else (f"권역 {region_id}" if region_id else "전체")
    return f"[{meta['period_start']} ~ {meta['period_end']}, {target}, 결과 업로드 {meta['uploaded_at']}]"


def _numeric_answer(db: Session, intent: str, period_start: datetime | None, region_id: str | None, station_id: str | None) -> dict:
    if period_start is None:
        period_start = _latest_period(db)
        if period_start is None:
            return {"status": "NO_RESULT", "answer": "반영된 결과가 없습니다. 관리자가 결과를 반영한 뒤 다시 질문하세요.", "data": None}
    meta, has_period = svc.build_meta(db, period_start)
    if not has_period:
        status, text = ("NO_DATA", "선택한 기간에 반영된 결과가 없습니다.") if meta["has_any_result"] else ("NO_RESULT", "반영된 결과가 없습니다.")
        return {"status": status, "answer": text, "data": {"meta": meta}}
    filters = svc.scope_filters(period_start, region_id, station_id, rush_hours_only=True)
    label = _scope_label(meta, region_id, station_id)
    no_data = {"status": "NO_DATA", "answer": f"조건에 맞는 데이터가 없습니다. {label}", "data": {"meta": meta}}

    if intent in ("checkout_count", "net_outflow"):
        count, checkout, net = db.execute(select(func.count(R.id), func.sum(R.checkout_count), func.sum(R.net_outflow_count)).where(*filters)).one()
        if not count:
            return no_data
        if intent == "checkout_count":
            value, text = int(checkout), f"출근 시간(07~10시) 대여 건수는 {int(checkout):,}{svc.UNIT}입니다. {label}"
        else:
            value, text = int(net), f"출근 시간(07~10시) 순유출은 {signed(int(net))}{svc.UNIT}입니다. {label}"
        return {"status": "OK", "answer": text, "data": {"meta": meta, "value": value, "unit": svc.UNIT}}

    sums = svc.station_agg(filters).subquery()
    if intent == "candidate_count":
        total = db.scalar(select(func.count()).select_from(sums))
        if not total:
            return no_data
        value = db.scalar(select(func.count()).select_from(sums).where(sums.c.net_outflow_count >= svc.CANDIDATE_THRESHOLD))
        text = f"재배치 점검 후보(순유출 합계 +{svc.CANDIDATE_THRESHOLD}건 이상)는 {value:,}곳입니다. {label}"
        return {"status": "OK", "answer": text, "data": {"meta": meta, "value": value, "unit": "곳"}}

    top = db.execute(select(sums).order_by(sums.c.net_outflow_count.desc(), sums.c.station_id.asc()).limit(1)).first()
    if top is None:
        return no_data
    item = svc.station_item(top)
    text = f"순유출 1위 대여소는 {item['station_name']}({item['station_id']})로 순유출 {signed(item['net_outflow_count'])}{svc.UNIT}입니다. {label}"
    return {"status": "OK", "answer": text, "data": {"meta": meta, "station": item, "unit": svc.UNIT}}


def ask(db: Session, message: str, intent: str | None, period_start: datetime | None, region_id: str | None, station_id: str | None) -> dict:
    code = intent if intent in INTENT_MAP else match_intent(message or "")
    if code is None:
        return {
            "intent": None,
            "matched": False,
            "status": "UNMATCHED",
            "answer": "지원하지 않는 질문입니다. 아래 질문 중에서 선택해 주세요.",
            "supported_questions": supported_questions(),
            "data": None,
        }
    if code not in NUMERIC_INTENTS:
        return {"intent": code, "matched": True, "status": "OK", "answer": STATIC_ANSWERS[code], "data": None}
    try:
        result = _numeric_answer(db, code, period_start, region_id, station_id)
    except SQLAlchemyError:
        logger.exception("FAQ 수치 조회 실패 intent=%s", code)
        db.rollback()
        result = {"status": "ERROR", "answer": "데이터를 불러오지 못했습니다. 잠시 후 다시 시도하세요.", "data": None}
    return {"intent": code, "matched": True, **result}
