import csv
import hashlib
import io
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from openpyxl import load_workbook
from sqlalchemy import delete, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import ApiError, not_found
from app.models.app import ResultCurrent, ResultUpload, ResultUploadError, StationHourlyRow, User
from app.models.raw import RawLoadFile, RawStation
from app.services.analytics import PIN_NAME, RESULT_TYPE
from app.timeutil import DT_MESSAGE, KST, fmt, now_kst, parse_dt

logger = logging.getLogger("app.results")

HEADER = [
    "period_start",
    "period_end",
    "region_id",
    "region_name",
    "station_id",
    "station_name",
    "hour_start",
    "checkout_count",
    "return_count",
    "net_outflow_count",
    "capacity",
]
RESULT_TYPES = [{"code": RESULT_TYPE, "name": "대여소·시간대 집계", "pins": [PIN_NAME]}]
HEAD_ROWS = 10
MAX_ERRORS_IN_RESPONSE = 1000
INSERT_CHUNK = 2000
INT_MAX = 2_147_483_647
NUMERIC_ID_MESSAGES = {
    "station_id": "대여소 ID가 숫자로 저장되었습니다. CSV를 텍스트로 다시 가져오세요.",
    "region_id": "권역 ID가 숫자로 저장되었습니다. CSV를 텍스트로 다시 가져오세요.",
}
TEXT_LIMITS = {"region_id": 50, "region_name": 50, "station_id": 10, "station_name": 200}
_INT_RE = re.compile(r"-?[0-9]+")


class FileLevelError(Exception):
    def __init__(self, code: str, message: str, field: str, row: int | None = None):
        super().__init__(message)
        self.code, self.message, self.field, self.row = code, message, field, row


@dataclass
class Parsed:
    period_start: datetime
    period_end: datetime
    total_rows: int
    rows: list[dict] = field(default_factory=list)
    errors: list[dict] = field(default_factory=list)
    head: list[dict] = field(default_factory=list)
    content_hash: str | None = None


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def cell_datetime(value) -> datetime | None:
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            value = value.astimezone(KST).replace(tzinfo=None)
        # Excel 날짜는 부동소수로 저장되어 07:00:00이 06:59:59.999처럼 읽힐 수 있어 가장 가까운 초로 맞춘다.
        return (value + timedelta(microseconds=500_000)).replace(microsecond=0)
    if isinstance(value, str):
        return parse_dt(value.strip())
    return None


def cell_int(value) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        result = value
    elif isinstance(value, float) and value.is_integer():
        result = int(value)
    elif isinstance(value, str) and _INT_RE.fullmatch(value.strip()):
        result = int(value.strip())
    else:
        return None
    return result if -INT_MAX <= result <= INT_MAX else None


def _display(value):
    if isinstance(value, datetime):
        return fmt(cell_datetime(value))
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def read_sheet(path: Path) -> list[tuple[int, tuple]]:
    try:
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise FileLevelError("FILE_READ_ERROR", "Excel 파일을 읽을 수 없습니다. 손상되지 않은 .xlsx 파일인지 확인하세요.", "file") from exc
    try:
        if "result" not in wb.sheetnames:
            raise FileLevelError("NO_RESULT_SHEET", "'result' 시트가 없습니다. 결과를 'result' 시트에 저장하세요.", "file")
        rows = wb["result"].iter_rows(values_only=True)
        header = list(next(rows, None) or [])
        while header and _blank(header[-1]):
            header.pop()
        if [str(h).strip() if h is not None else "" for h in header] != HEADER:
            raise FileLevelError("HEADER_MISMATCH", "헤더가 올바르지 않습니다. 첫 행은 " + ",".join(HEADER) + " 순서여야 합니다.", "header")
        data = []
        for row_no, values in enumerate(rows, start=2):
            values = tuple(values[: len(HEADER)]) + (None,) * (len(HEADER) - len(values))
            if not all(_blank(v) for v in values):
                data.append((row_no, values))
        return data
    except FileLevelError:
        raise
    except Exception as exc:
        raise FileLevelError("FILE_READ_ERROR", "Excel 파일을 읽는 중 오류가 발생했습니다.", "file") from exc
    finally:
        wb.close()


def _resolve_period(data: list[tuple[int, tuple]]) -> tuple[datetime, datetime]:
    if not data:
        raise FileLevelError("NO_DATA_ROWS", "데이터 행이 없어 기준 기간을 읽을 수 없습니다.", "file")
    period = None
    for row_no, values in data:
        start, end = cell_datetime(values[0]), cell_datetime(values[1])
        if start is None:
            raise FileLevelError("INVALID_DATETIME", f"{row_no}행 period_start: {DT_MESSAGE}", "period_start", row_no)
        if end is None:
            raise FileLevelError("INVALID_DATETIME", f"{row_no}행 period_end: {DT_MESSAGE}", "period_end", row_no)
        if period is None:
            if start >= end:
                raise FileLevelError("INVALID_RANGE", f"{row_no}행 period_end는 period_start보다 늦어야 합니다.", "period_end", row_no)
            period = (start, end)
        elif (start, end) != period:
            bad = "period_start" if start != period[0] else "period_end"
            raise FileLevelError("PERIOD_MIXED", f"{row_no}행의 기준 기간이 첫 행({fmt(period[0])} ~ {fmt(period[1])})과 다릅니다. 업로드 한 건에는 기준 기간 하나만 허용됩니다.", bad, row_no)
    return period


def parse_rows(data: list[tuple[int, tuple]], known_stations: set[str] | None) -> Parsed:
    period_start, period_end = _resolve_period(data)
    parsed = Parsed(period_start=period_start, period_end=period_end, total_rows=len(data))
    seen: dict[tuple[str, datetime], int] = {}
    for row_no, values in data:
        cells = dict(zip(HEADER, values, strict=True))
        if len(parsed.head) < HEAD_ROWS:
            parsed.head.append({"row_no": row_no, **{k: _display(v) for k, v in cells.items()}})
        row_errors = []

        def err(field_name: str, code: str, message: str, _row: int = row_no, _errors: list = row_errors):
            _errors.append({"row": _row, "field": field_name, "code": code, "message": message})

        out: dict = {}
        for name in ("region_id", "station_id"):
            value = cells[name]
            if _blank(value):
                err(name, "REQUIRED", "필수 값이 비어 있습니다.")
            elif isinstance(value, (bool, int, float)):
                err(name, "NUMERIC_ID", NUMERIC_ID_MESSAGES[name])
            elif not isinstance(value, str):
                err(name, "INVALID_VALUE", "문자열 ID가 아닙니다.")
            elif len(value.strip()) > TEXT_LIMITS[name]:
                err(name, "TOO_LONG", f"{TEXT_LIMITS[name]}자 이하로 입력하세요.")
            else:
                out[name] = value.strip()
        for name in ("region_name", "station_name"):
            value = cells[name]
            text = "" if _blank(value) else str(_display(value)).strip()
            if not text:
                err(name, "REQUIRED", "필수 값이 비어 있습니다.")
            elif len(text) > TEXT_LIMITS[name]:
                err(name, "TOO_LONG", f"{TEXT_LIMITS[name]}자 이하로 입력하세요.")
            else:
                out[name] = text
        if "station_id" in out and known_stations is not None and out["station_id"] not in known_stations:
            err("station_id", "UNKNOWN_STATION", "기준 대여소 목록에 없는 ID입니다.")

        hour = cell_datetime(cells["hour_start"])
        if _blank(cells["hour_start"]):
            err("hour_start", "REQUIRED", "필수 값이 비어 있습니다.")
        elif hour is None:
            err("hour_start", "INVALID_DATETIME", DT_MESSAGE)
        elif hour.minute or hour.second:
            err("hour_start", "INVALID_HOUR", "hour_start는 정시(분·초 00)여야 합니다.")
        elif not period_start <= hour < period_end:
            err("hour_start", "OUT_OF_PERIOD", "hour_start가 기준 기간(시작 이상, 종료 미만) 밖에 있습니다.")
        else:
            out["hour_start"] = hour

        for name, minimum in (("checkout_count", 0), ("return_count", 0), ("net_outflow_count", None), ("capacity", 1)):
            value = cells[name]
            number = cell_int(value)
            if _blank(value):
                err(name, "REQUIRED", "필수 값이 비어 있습니다.")
            elif number is None or (minimum is not None and number < minimum):
                err(name, "INVALID_NUMBER", "양의 정수를 입력하세요." if minimum == 1 else ("0 이상의 정수를 입력하세요." if minimum == 0 else "정수를 입력하세요."))
            else:
                out[name] = number
        if all(k in out for k in ("checkout_count", "return_count", "net_outflow_count")) and out["net_outflow_count"] != out["checkout_count"] - out["return_count"]:
            err("net_outflow_count", "NET_MISMATCH", "순유출은 대여 건수 − 반납 건수와 같아야 합니다.")

        if "station_id" in out and "hour_start" in out:
            key = (out["station_id"], out["hour_start"])
            if key in seen:
                err("station_id", "DUPLICATE_KEY", f"결과 키(station_id·hour_start)가 {seen[key]}행과 중복됩니다.")
            else:
                seen[key] = row_no
        if row_errors:
            parsed.errors.extend(row_errors)
        else:
            parsed.rows.append(out)
    if not parsed.errors:
        parsed.content_hash = content_hash(period_start, period_end, parsed.rows)
    return parsed


def content_hash(period_start: datetime, period_end: datetime, rows: list[dict]) -> str:
    # 파일명·행 순서·형식이 달라도 같은 행 집합이면 같은 해시가 되도록 정렬된 정규화 값으로 계산한다.
    normalized = sorted(
        [r["station_id"], fmt(r["hour_start"]), r["region_id"], r["region_name"], r["station_name"], r["checkout_count"], r["return_count"], r["net_outflow_count"], r["capacity"]] for r in rows
    )
    payload = json.dumps([fmt(period_start), fmt(period_end), normalized], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def known_station_ids(raw_db: Session) -> set[str] | None:
    file_id = raw_db.scalar(select(RawLoadFile.id).where(RawLoadFile.file_kind == "stations", RawLoadFile.is_current.is_(True)).order_by(RawLoadFile.id.desc()).limit(1))
    if file_id is None:
        return None
    return set(raw_db.scalars(select(RawStation.station_id).where(RawStation.load_file_id == file_id)))


def _file_path(upload: ResultUpload) -> Path | None:
    return get_settings().upload_path / upload.stored_path if upload.stored_path else None


def _delete_file(upload: ResultUpload) -> bool:
    path = _file_path(upload)
    try:
        if path is not None:
            path.unlink(missing_ok=True)
    except OSError:
        logger.warning("업로드 파일 삭제 실패 upload_id=%s", upload.id, exc_info=True)
        return False
    upload.stored_path = None
    upload.file_deleted_at = now_kst()
    return True


def _store_errors(db: Session, upload: ResultUpload, errors: list[dict]) -> None:
    db.execute(delete(ResultUploadError).where(ResultUploadError.upload_id == upload.id))
    if errors:
        db.execute(
            insert(ResultUploadError),
            [{"upload_id": upload.id, "row_no": e.get("row"), "field": e.get("field"), "code": e["code"], "message": e["message"][:300]} for e in errors],
        )


def current_out(current: ResultCurrent) -> dict:
    upload = current.current_upload
    return {
        "result_type": current.result_type,
        "pin_name": current.pin_name,
        "period_start": fmt(current.period_start),
        "period_end": fmt(current.period_end),
        "file_name": upload.original_filename,
        "uploaded_at": fmt(upload.uploaded_at),
        "row_count": upload.row_count,
        "upload_id": upload.id,
    }


def _scope_key(upload: ResultUpload) -> tuple:
    return (upload.result_type, upload.pin_name, upload.period_start, upload.period_end)


def preview(db: Session, raw_db: Session, user: User, file_name: str, content: bytes, result_type: str, pin_name: str) -> dict:
    if result_type != RESULT_TYPE:
        raise ApiError(400, "VALIDATION_ERROR", "지원하지 않는 결과 종류입니다.", "result_type")
    if pin_name != PIN_NAME:
        raise ApiError(400, "VALIDATION_ERROR", "지원하지 않는 출력 Pin입니다.", "pin_name")
    file_name = (Path(file_name or "").name or "upload.xlsx")[:255]
    upload = ResultUpload(result_type=result_type, pin_name=pin_name, original_filename=file_name, uploaded_at=now_kst(), uploader_id=user.id, error_count=0, status="PREVIEWED")
    db.add(upload)
    db.flush()
    try:
        if not file_name.lower().endswith(".xlsx"):
            raise FileLevelError("FILE_TYPE", "Excel(.xlsx) 파일만 업로드할 수 있습니다.", "file")
        if len(content) > get_settings().upload_max_bytes:
            raise FileLevelError("FILE_READ_ERROR", "파일이 너무 큽니다. 20MB 이하로 업로드하세요.", "file")
        upload_dir = get_settings().upload_path
        upload_dir.mkdir(parents=True, exist_ok=True)
        upload.stored_path = f"{upload.id}.xlsx"
        (upload_dir / upload.stored_path).write_bytes(content)
        parsed = parse_rows(read_sheet(upload_dir / upload.stored_path), known_station_ids(raw_db))
    except FileLevelError as exc:
        upload.status = "INVALID"
        upload.message = exc.message[:500]
        _store_errors(db, upload, [{"row": exc.row, "field": exc.field, "code": exc.code, "message": exc.message}])
        _delete_file(upload)
        db.commit()
        extra = {"row": exc.row} if exc.row is not None else {}
        raise ApiError(400, exc.code, exc.message, exc.field, upload_id=upload.id, **extra) from None

    upload.period_start, upload.period_end = parsed.period_start, parsed.period_end
    upload.row_count = parsed.total_rows
    upload.error_count = len(parsed.errors)
    upload.content_hash = parsed.content_hash
    same_as_current = False
    if parsed.errors:
        upload.status = "INVALID"
        upload.message = f"행 오류 {len(parsed.errors)}건"
        _store_errors(db, upload, parsed.errors)
        _delete_file(upload)
    else:
        current = db.get(ResultCurrent, _scope_key(upload))
        same_as_current = current is not None and current.content_hash == upload.content_hash
    db.commit()
    return {
        "upload_id": upload.id,
        "status": upload.status,
        "file_name": upload.original_filename,
        "uploaded_at": fmt(upload.uploaded_at),
        "result_type": upload.result_type,
        "pin_name": upload.pin_name,
        "period_start": fmt(upload.period_start),
        "period_end": fmt(upload.period_end),
        "total_rows": parsed.total_rows,
        "head": parsed.head,
        "error_count": len(parsed.errors),
        "errors": parsed.errors[:MAX_ERRORS_IN_RESPONSE],
        "can_apply": not parsed.errors,
        "same_as_current": same_as_current,
    }


def _stored_errors(db: Session, upload_id: int) -> list[dict]:
    rows = db.scalars(select(ResultUploadError).where(ResultUploadError.upload_id == upload_id).order_by(ResultUploadError.id).limit(MAX_ERRORS_IN_RESPONSE)).all()
    return [{"row": e.row_no, "field": e.field, "code": e.code, "message": e.message} for e in rows]


def _validation_failed(upload_id: int, errors: list[dict]) -> ApiError:
    return ApiError(400, "VALIDATION_FAILED", "결과 파일 검증에 실패해 반영하지 않았습니다. 오류를 확인하세요.", None, upload_id=upload_id, errors=errors)


def _lock_scope(db: Session, upload: ResultUpload) -> tuple[ResultCurrent, bool]:
    key = dict(result_type=upload.result_type, pin_name=upload.pin_name, period_start=upload.period_start, period_end=upload.period_end)
    stmt = select(ResultCurrent).filter_by(**key).with_for_update()
    current = db.scalar(stmt)
    if current is not None:
        return current, False
    try:
        with db.begin_nested():
            current = ResultCurrent(**key, current_upload_id=upload.id, data_upload_id=upload.id, content_hash=upload.content_hash, updated_at=now_kst())
            db.add(current)
        return current, True
    except IntegrityError:
        # 동시에 같은 범위를 처음 반영하는 요청이 먼저 행을 만들었으면 그 행을 잠그고 이어서 비교한다.
        return db.scalar(stmt.execution_options(populate_existing=True)), False


def apply(db: Session, raw_db: Session, user: User, upload_id: int) -> dict:
    upload = db.get(ResultUpload, upload_id)
    if upload is None:
        raise not_found("업로드 기록을 찾을 수 없습니다.")
    if upload.status == "INVALID":
        raise _validation_failed(upload.id, _stored_errors(db, upload.id))
    if upload.status not in ("PREVIEWED", "FAILED"):
        raise ApiError(409, "INVALID_TRANSITION", "이미 처리된 업로드입니다. 파일을 다시 업로드하세요.", upload_id=upload.id, status=upload.status)
    path = _file_path(upload)
    if path is None or not path.exists():
        raise ApiError(400, "FILE_READ_ERROR", "업로드 파일이 없어 반영할 수 없습니다. 파일을 다시 업로드하세요.", "file")
    try:
        parsed = parse_rows(read_sheet(path), known_station_ids(raw_db))
    except FileLevelError as exc:
        parsed = None
        errors = [{"row": exc.row, "field": exc.field, "code": exc.code, "message": exc.message}]
    else:
        errors = parsed.errors
        if not errors and (parsed.period_start, parsed.period_end, parsed.content_hash) != (upload.period_start, upload.period_end, upload.content_hash):
            errors = [{"row": None, "field": "file", "code": "FILE_CHANGED", "message": "미리보기 이후 파일 내용이 달라졌습니다. 다시 업로드하세요."}]
    if errors:
        upload.status, upload.error_count, upload.message = "INVALID", len(errors), "반영 전 재검증 실패"
        _store_errors(db, upload, errors)
        _delete_file(upload)
        db.commit()
        raise _validation_failed(upload.id, errors[:MAX_ERRORS_IN_RESPONSE])
    db.commit()

    # 같은 범위 반영을 직렬화할 때 없는 행에 대한 갭 잠금 교착을 피하려고 READ COMMITTED로 실행한다.
    db.connection(execution_options={"isolation_level": "READ COMMITTED"})
    try:
        upload = db.get(ResultUpload, upload_id, populate_existing=True)
        current, created = _lock_scope(db, upload)
        if not created:
            latest = db.get(ResultUpload, current.current_upload_id)
            if (latest.uploaded_at, latest.id) > (upload.uploaded_at, upload.id):
                upload.status, upload.message = "STALE", f"더 최신 업로드(#{latest.id})가 이미 반영되어 있습니다."
                _delete_file(upload)
                db.commit()
                return {"status": "STALE", "message": "더 최신 업로드가 이미 반영되어 현재 결과를 유지합니다.", "current": current_out(current)}
        if not created and current.content_hash == upload.content_hash:
            current.current_upload_id = upload.id
            current.updated_at = now_kst()
            upload.status, upload.message = "SAME_CONTENT", "이미 반영됨"
            status, message = "SAME_CONTENT", "이미 반영됨"
        else:
            scope = _scope_key(upload)
            db.execute(
                delete(StationHourlyRow).where(
                    StationHourlyRow.result_type == scope[0],
                    StationHourlyRow.pin_name == scope[1],
                    StationHourlyRow.period_start == scope[2],
                    StationHourlyRow.period_end == scope[3],
                )
            )
            values = [{"result_type": scope[0], "pin_name": scope[1], "period_start": scope[2], "period_end": scope[3], "source_upload_id": upload.id, **r} for r in parsed.rows]
            for i in range(0, len(values), INSERT_CHUNK):
                db.execute(insert(StationHourlyRow), values[i : i + INSERT_CHUNK])
            current.current_upload_id = current.data_upload_id = upload.id
            current.content_hash = upload.content_hash
            current.updated_at = now_kst()
            upload.status, upload.message = "APPLIED", "반영 완료"
            status, message = "APPLIED", "반영했습니다."
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("결과 반영 실패 upload_id=%s", upload_id)
        failed = db.get(ResultUpload, upload_id)
        failed.status, failed.message = "FAILED", "DB 저장 중 오류로 반영하지 못했습니다."
        db.commit()
        raise

    cleanup_files(db)
    db.refresh(current)
    return {"status": status, "message": message, "current": current_out(current)}


def cleanup_files(db: Session) -> None:
    current_ids = select(ResultCurrent.current_upload_id)
    pending = db.scalars(
        select(ResultUpload).where(
            ResultUpload.stored_path.is_not(None),
            ResultUpload.file_deleted_at.is_(None),
            ResultUpload.status.in_(("APPLIED", "SAME_CONTENT", "STALE", "INVALID")),
            ResultUpload.id.not_in(current_ids),
        )
    ).all()
    for upload in pending:
        _delete_file(upload)
    db.commit()


def errors_csv(db: Session, upload_id: int) -> tuple[str, bytes]:
    if db.get(ResultUpload, upload_id) is None:
        raise not_found("업로드 기록을 찾을 수 없습니다.")
    rows = db.scalars(
        select(ResultUploadError).where(ResultUploadError.upload_id == upload_id).order_by(ResultUploadError.row_no.is_(None).desc(), ResultUploadError.row_no, ResultUploadError.id)
    ).all()
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(["row_no", "field", "code", "message"])
    for e in rows:
        writer.writerow([e.row_no if e.row_no is not None else "", e.field or "", e.code, e.message])
    return f"upload_{upload_id}_errors.csv", ("﻿" + buf.getvalue()).encode("utf-8")
