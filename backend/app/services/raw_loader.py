import csv
import hashlib
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from app.models.raw import RawBikeCheckout, RawBikeReturn, RawBikeUpdate, RawLoadError, RawLoadFile, RawStation
from app.timeutil import now_kst, parse_dt

STATION_HEADER = ["station_id", "station_name", "region_id", "region_name", "capacity", "latitude", "longitude"]
EVENT_HEADER = ["event_id", "station_id", "event_at", "event_type", "updated_at"]
CHUNK = 5000
_COORD_STEP = Decimal("0.0000001")


@dataclass(frozen=True)
class FileSpec:
    file_name: str
    kind: str
    model: type
    header: list[str]


FILE_SPECS = (
    FileSpec("master.csv", "stations", RawStation, STATION_HEADER),
    FileSpec("events_checkout.csv", "checkouts", RawBikeCheckout, EVENT_HEADER),
    FileSpec("events_return.csv", "returns", RawBikeReturn, EVENT_HEADER),
    FileSpec("events_update.csv", "updates", RawBikeUpdate, EVENT_HEADER),
)


class RowError(Exception):
    def __init__(self, field: str | None, reason: str):
        super().__init__(reason)
        self.field, self.reason = field, reason


def _text(values: dict, name: str, limit: int) -> str:
    value = values[name].strip()
    if not value:
        raise RowError(name, "필수 값이 비어 있습니다.")
    if len(value) > limit:
        raise RowError(name, f"{limit}자를 넘었습니다.")
    return value


def _datetime(values: dict, name: str):
    value = parse_dt(values[name].strip())
    if value is None:
        raise RowError(name, "YYYY-MM-DD HH:mm:ss 형식이 아닙니다.")
    return value


def _coord(values: dict, name: str) -> Decimal | None:
    raw = values[name].strip()
    if not raw:
        return None
    try:
        value = Decimal(raw).quantize(_COORD_STEP)
    except InvalidOperation:
        raise RowError(name, "숫자가 아닙니다.") from None
    if not value.is_finite() or abs(value) >= 1000:
        raise RowError(name, "좌표 범위를 벗어났습니다.")
    return value


def parse_station(values: dict) -> dict:
    capacity = values["capacity"].strip()
    if not capacity.isascii() or not capacity.isdigit():
        raise RowError("capacity", "0 이상의 정수가 아닙니다.")
    return {
        "station_id": _text(values, "station_id", 10),
        "station_name": _text(values, "station_name", 200),
        "region_id": _text(values, "region_id", 50),
        "region_name": _text(values, "region_name", 50),
        "capacity": int(capacity),
        "latitude": _coord(values, "latitude"),
        "longitude": _coord(values, "longitude"),
    }


def parse_event(values: dict) -> dict:
    return {
        "event_id": _text(values, "event_id", 40),
        "station_id": _text(values, "station_id", 10),
        "event_at": _datetime(values, "event_at"),
        "event_type": _text(values, "event_type", 10),
        "updated_at": _datetime(values, "updated_at"),
    }


def load_file(db: Session, path: Path, spec: FileSpec) -> str:
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    if db.scalar(select(RawLoadFile.id).where(RawLoadFile.file_kind == spec.kind, RawLoadFile.sha256 == sha)) is not None:
        return f"{spec.file_name}: 같은 파일(sha256)이 이미 적재되어 건너뜀"
    try:
        lines = data.decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        return f"{spec.file_name}: UTF-8로 읽을 수 없어 적재하지 않음"
    if not lines or [h.strip() for h in next(csv.reader([lines[0]]))] != spec.header:
        return f"{spec.file_name}: 헤더가 {','.join(spec.header)}와 달라 적재하지 않음"

    loaded_at = now_kst()
    load = RawLoadFile(file_kind=spec.kind, file_name=spec.file_name, sha256=sha, row_count=0, error_count=0, loaded_at=loaded_at, is_current=False)
    db.add(load)
    db.flush()
    parser = parse_station if spec.kind == "stations" else parse_event
    good: list[dict] = []
    errors: list[dict] = []
    row_count = 0
    for row_no, line in enumerate(lines[1:], start=2):
        if not line.strip():
            continue
        cells = next(csv.reader([line]))
        try:
            if len(cells) != len(spec.header):
                raise RowError(None, f"열 개수가 {len(spec.header)}개가 아닙니다({len(cells)}개).")
            record = parser(dict(zip(spec.header, cells, strict=True)))
        except RowError as exc:
            errors.append({"load_file_id": load.id, "row_no": row_no, "field": exc.field, "raw_line": line, "reason": exc.reason})
            continue
        good.append({"load_file_id": load.id, "row_no": row_no, "loaded_at": loaded_at, **record})
        row_count += 1
        if len(good) >= CHUNK:
            db.execute(insert(spec.model), good)
            good.clear()
    if good:
        db.execute(insert(spec.model), good)
    for i in range(0, len(errors), CHUNK):
        db.execute(insert(RawLoadError), errors[i : i + CHUNK])
    db.execute(update(RawLoadFile).where(RawLoadFile.file_kind == spec.kind, RawLoadFile.id != load.id).values(is_current=False))
    load.row_count, load.error_count, load.is_current = row_count, len(errors), True
    db.commit()
    return f"{spec.file_name}: {row_count}행 적재, 오류 {len(errors)}행"


def load_directory(db: Session, directory: Path) -> list[str]:
    messages = []
    for spec in FILE_SPECS:
        path = directory / spec.file_name
        if not path.is_file():
            messages.append(f"{spec.file_name}: 파일이 없어 건너뜀")
            continue
        try:
            messages.append(load_file(db, path, spec))
        except Exception:
            db.rollback()
            raise
    return messages
