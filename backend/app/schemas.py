import re
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

from app.timeutil import DT_MESSAGE, parse_dt

ACTIONS = ("ACCESS", "VIEW", "CREATE", "UPDATE", "DOWNLOAD", "APPLY")
Action = Literal["ACCESS", "VIEW", "CREATE", "UPDATE", "DOWNLOAD", "APPLY"]
RoleCode = Literal["SUPER_ADMIN", "MID_ADMIN", "ADMIN", "USER"]


def invalid(message: str) -> PydanticCustomError:
    return PydanticCustomError("invalid_value", message)


def _dt(value):
    parsed = parse_dt(value)
    if parsed is None:
        raise PydanticCustomError("invalid_datetime", DT_MESSAGE)
    return parsed


def _opt_dt(value):
    return None if value is None or value == "" else _dt(value)


def _opt_str(value):
    if isinstance(value, str):
        return value.strip() or None
    return value


KstDateTime = Annotated[datetime, BeforeValidator(_dt)]
OptKstDateTime = Annotated[datetime | None, BeforeValidator(_opt_dt)]
OptStr = Annotated[Annotated[str, StringConstraints(max_length=200)] | None, BeforeValidator(_opt_str)]


def _station_id(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 10:
        raise invalid("대여소 ID를 1~10자로 입력하세요.")
    return value


StationId = Annotated[str, AfterValidator(_station_id)]

LOGIN_ID_RE = re.compile(r"[a-z0-9_]{4,30}")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"[0-9]{10,11}")


def _login_id(value: str) -> str:
    value = value.strip()
    if not LOGIN_ID_RE.fullmatch(value):
        raise invalid("아이디는 영문 소문자·숫자·_ 조합 4~30자로 입력하세요.")
    return value


def _display_name(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 50:
        raise invalid("표시 이름은 1~50자로 입력하세요.")
    return value


def _email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not EMAIL_RE.fullmatch(value):
        raise invalid("올바른 이메일 형식으로 입력하세요.")
    return value


def _phone(value):
    if value is None:
        return None
    if not isinstance(value, str):
        raise invalid("휴대전화 번호는 숫자 10~11자리로 입력하세요.")
    value = re.sub(r"[\s\-]", "", value)
    if not value:
        return None
    if not PHONE_RE.fullmatch(value):
        raise invalid("휴대전화 번호는 숫자 10~11자리로 입력하세요.")
    return value


def _password(value: str) -> str:
    if not 12 <= len(value) <= 128:
        raise invalid("비밀번호는 12~128자로 입력하세요.")
    return value


LoginId = Annotated[str, AfterValidator(_login_id)]
DisplayName = Annotated[str, AfterValidator(_display_name)]
Email = Annotated[str, AfterValidator(_email)]
Phone = Annotated[str | None, BeforeValidator(_phone)]
Password = Annotated[str, AfterValidator(_password)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PageReq(BaseModel):
    page: int = Field(1, ge=1)
    size: int = Field(20, ge=1, le=100)


class IdReq(BaseModel):
    id: int


class MemberCreateReq(BaseModel):
    login_id: LoginId
    display_name: DisplayName
    email: Email
    phone: Phone = None
    password: Password
    password_confirm: str
