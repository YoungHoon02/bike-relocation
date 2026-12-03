import re
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
DT_FORMAT = "%Y-%m-%d %H:%M:%S"
DT_MESSAGE = "YYYY-MM-DD HH:mm:ss 형식으로 입력하세요."
_DT_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}")


def now_kst() -> datetime:
    return datetime.now(KST).replace(tzinfo=None, microsecond=0)


def parse_dt(value: object) -> datetime | None:
    if not isinstance(value, str) or not _DT_RE.fullmatch(value):
        return None
    try:
        return datetime.strptime(value, DT_FORMAT)
    except ValueError:
        return None


def fmt(value: datetime | None) -> str | None:
    return value.strftime(DT_FORMAT) if value else None


def signed(n: int) -> str:
    return f"{n:+,d}" if n else "0"
