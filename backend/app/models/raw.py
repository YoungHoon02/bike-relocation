from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, CHAR, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column

from app.models import TABLE_OPTS, make_metadata


class RawBase(DeclarativeBase):
    metadata = make_metadata()
    __table_args__ = TABLE_OPTS


class RawLoadFile(RawBase):
    __tablename__ = "raw_load_files"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    file_kind: Mapped[str] = mapped_column(String(20), index=True)
    file_name: Mapped[str] = mapped_column(String(255))
    sha256: Mapped[str] = mapped_column(CHAR(64))
    row_count: Mapped[int] = mapped_column(Integer)
    error_count: Mapped[int] = mapped_column(Integer)
    loaded_at: Mapped[datetime] = mapped_column(DateTime)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False)


class RawStation(RawBase):
    __tablename__ = "raw_stations"
    __table_args__ = (UniqueConstraint("load_file_id", "row_no", name="uq_raw_stations_file_row"), TABLE_OPTS)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    load_file_id: Mapped[int] = mapped_column(ForeignKey("raw_load_files.id"))
    row_no: Mapped[int] = mapped_column(Integer)
    station_id: Mapped[str] = mapped_column(String(10), index=True)
    station_name: Mapped[str] = mapped_column(String(200), index=True)
    region_id: Mapped[str] = mapped_column(String(50), index=True)
    region_name: Mapped[str] = mapped_column(String(50))
    capacity: Mapped[int] = mapped_column(Integer)
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 7))
    loaded_at: Mapped[datetime] = mapped_column(DateTime, index=True)


class _EventColumns:
    @declared_attr.directive
    def __table_args__(cls):
        return (UniqueConstraint("load_file_id", "row_no", name=f"uq_{cls.__tablename__}_file_row"), TABLE_OPTS)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    load_file_id: Mapped[int] = mapped_column(ForeignKey("raw_load_files.id"))
    row_no: Mapped[int] = mapped_column(Integer)
    event_id: Mapped[str] = mapped_column(String(40), index=True)
    station_id: Mapped[str] = mapped_column(String(10), index=True)
    event_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    event_type: Mapped[str] = mapped_column(String(10), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    loaded_at: Mapped[datetime] = mapped_column(DateTime)


class RawBikeCheckout(_EventColumns, RawBase):
    __tablename__ = "raw_bike_checkouts"


class RawBikeReturn(_EventColumns, RawBase):
    __tablename__ = "raw_bike_returns"


class RawBikeUpdate(_EventColumns, RawBase):
    __tablename__ = "raw_bike_updates"


class RawLoadError(RawBase):
    __tablename__ = "raw_load_errors"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    load_file_id: Mapped[int] = mapped_column(ForeignKey("raw_load_files.id"))
    row_no: Mapped[int] = mapped_column(Integer)
    field: Mapped[str | None] = mapped_column(String(50))
    raw_line: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(String(300))
