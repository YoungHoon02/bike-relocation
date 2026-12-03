from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CHAR,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.mysql import TINYINT
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.models import TABLE_OPTS, make_metadata
from app.timeutil import now_kst


class AppBase(DeclarativeBase):
    metadata = make_metadata()
    __table_args__ = TABLE_OPTS


class Role(AppBase):
    __tablename__ = "roles"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(50))
    level: Mapped[int] = mapped_column(TINYINT, unique=True)


class User(AppBase):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    login_id: Mapped[str] = mapped_column(String(30), unique=True)
    display_name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    phone: Mapped[str | None] = mapped_column(String(11))
    password: Mapped[str] = mapped_column(String(128))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    signup_source: Mapped[str] = mapped_column(String(10))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst, onupdate=now_kst)

    role: Mapped[Role] = relationship(lazy="joined")

    def __repr__(self) -> str:
        return f"User(id={self.id}, login_id={self.login_id!r})"


class LoginSession(AppBase):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst)
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)


class Menu(AppBase):
    __tablename__ = "menus"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    area: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(50))
    path: Mapped[str] = mapped_column(String(100))
    sort_order: Mapped[int] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst, onupdate=now_kst)


class RolePermission(AppBase):
    __tablename__ = "role_permissions"
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), primary_key=True)
    menu_id: Mapped[int] = mapped_column(ForeignKey("menus.id"), primary_key=True)
    action: Mapped[str] = mapped_column(String(10), primary_key=True)
    granted: Mapped[bool] = mapped_column(Boolean)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst, onupdate=now_kst)


class Delegation(AppBase):
    __tablename__ = "delegations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    delegate_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    target_role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    menu_id: Mapped[int] = mapped_column(ForeignKey("menus.id"))
    scope_type: Mapped[str] = mapped_column(String(10))
    action: Mapped[str | None] = mapped_column(String(10))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst, onupdate=now_kst)

    delegate: Mapped[User] = relationship(foreign_keys=[delegate_user_id], lazy="joined")
    target_role: Mapped[Role] = relationship(lazy="joined")
    menu: Mapped[Menu] = relationship(lazy="joined")
    creator: Mapped[User] = relationship(foreign_keys=[created_by], lazy="joined")


class PermissionLog(AppBase):
    __tablename__ = "permission_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    log_type: Mapped[str] = mapped_column(String(12), index=True)
    target_role_id: Mapped[int | None] = mapped_column(ForeignKey("roles.id"))
    menu_id: Mapped[int | None] = mapped_column(ForeignKey("menus.id"))
    action: Mapped[str | None] = mapped_column(String(10))
    change_type: Mapped[str] = mapped_column(String(10))
    detail: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst, index=True)

    actor: Mapped[User] = relationship(lazy="joined")
    target_role: Mapped[Role | None] = relationship(lazy="joined")
    menu: Mapped[Menu | None] = relationship(lazy="joined")


class MemberLog(AppBase):
    __tablename__ = "member_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    target_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(20))
    detail: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst)

    actor: Mapped[User] = relationship(foreign_keys=[actor_user_id], lazy="joined")


class ResultUpload(AppBase):
    __tablename__ = "result_uploads"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    result_type: Mapped[str] = mapped_column(String(30))
    pin_name: Mapped[str] = mapped_column(String(50))
    original_filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str | None] = mapped_column(String(500))
    period_start: Mapped[datetime | None] = mapped_column(DateTime)
    period_end: Mapped[datetime | None] = mapped_column(DateTime)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime)
    exported_at: Mapped[datetime | None] = mapped_column(DateTime)
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    row_count: Mapped[int | None] = mapped_column(Integer)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    content_hash: Mapped[str | None] = mapped_column(CHAR(64))
    status: Mapped[str] = mapped_column(String(15), index=True)
    file_deleted_at: Mapped[datetime | None] = mapped_column(DateTime)
    message: Mapped[str | None] = mapped_column(String(500))


class ResultUploadError(AppBase):
    __tablename__ = "result_upload_errors"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    upload_id: Mapped[int] = mapped_column(ForeignKey("result_uploads.id"), index=True)
    row_no: Mapped[int | None] = mapped_column(Integer)
    field: Mapped[str | None] = mapped_column(String(50))
    code: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(String(300))


class ResultCurrent(AppBase):
    __tablename__ = "result_current"
    result_type: Mapped[str] = mapped_column(String(30), primary_key=True)
    pin_name: Mapped[str] = mapped_column(String(50), primary_key=True)
    period_start: Mapped[datetime] = mapped_column(DateTime, primary_key=True)
    period_end: Mapped[datetime] = mapped_column(DateTime, primary_key=True)
    current_upload_id: Mapped[int] = mapped_column(ForeignKey("result_uploads.id"))
    data_upload_id: Mapped[int] = mapped_column(ForeignKey("result_uploads.id"))
    content_hash: Mapped[str] = mapped_column(CHAR(64))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst, onupdate=now_kst)

    current_upload: Mapped[ResultUpload] = relationship(foreign_keys=[current_upload_id], lazy="joined")


class StationHourlyRow(AppBase):
    __tablename__ = "station_hourly_rows"
    __table_args__ = (
        UniqueConstraint("result_type", "pin_name", "period_start", "period_end", "station_id", "hour_start", name="uq_station_hourly_rows_key"),
        TABLE_OPTS,
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    result_type: Mapped[str] = mapped_column(String(30))
    pin_name: Mapped[str] = mapped_column(String(50))
    period_start: Mapped[datetime] = mapped_column(DateTime, index=True)
    period_end: Mapped[datetime] = mapped_column(DateTime)
    station_id: Mapped[str] = mapped_column(String(10), index=True)
    hour_start: Mapped[datetime] = mapped_column(DateTime)
    region_id: Mapped[str] = mapped_column(String(50), index=True)
    region_name: Mapped[str] = mapped_column(String(50))
    station_name: Mapped[str] = mapped_column(String(200))
    checkout_count: Mapped[int] = mapped_column(Integer)
    return_count: Mapped[int] = mapped_column(Integer)
    net_outflow_count: Mapped[int] = mapped_column(Integer)
    capacity: Mapped[int] = mapped_column(Integer)
    source_upload_id: Mapped[int] = mapped_column(ForeignKey("result_uploads.id"))


class InspectionRequest(AppBase):
    __tablename__ = "inspection_requests"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    station_id: Mapped[str] = mapped_column(String(10), index=True)
    station_name: Mapped[str] = mapped_column(String(200))
    period_start: Mapped[datetime] = mapped_column(DateTime)
    period_end: Mapped[datetime] = mapped_column(DateTime)
    net_outflow_count: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(1000))
    requester_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(10), index=True)
    relocation_qty: Mapped[int | None] = mapped_column(Integer)
    result_note: Mapped[str | None] = mapped_column(String(1000))
    handled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    handled_at: Mapped[datetime | None] = mapped_column(DateTime)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst, onupdate=now_kst)

    requester: Mapped[User] = relationship(foreign_keys=[requester_id], lazy="joined")
    handler: Mapped[User | None] = relationship(foreign_keys=[handled_by], lazy="joined")


class InspectionRequestLog(AppBase):
    __tablename__ = "inspection_request_logs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    request_id: Mapped[int] = mapped_column(ForeignKey("inspection_requests.id"), index=True)
    from_status: Mapped[str | None] = mapped_column(String(10))
    to_status: Mapped[str] = mapped_column(String(10))
    reason: Mapped[str | None] = mapped_column(String(1000))
    relocation_qty: Mapped[int | None] = mapped_column(Integer)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst)

    actor: Mapped[User] = relationship(lazy="joined")


class Favorite(AppBase):
    __tablename__ = "favorites"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    station_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst)


class SavedFilter(AppBase):
    __tablename__ = "saved_filters"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_saved_filters_user_id_name"), TABLE_OPTS)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(50))
    filter_json: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_kst)
