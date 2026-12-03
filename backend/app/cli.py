import argparse
import getpass
import os
import sys
from pathlib import Path

from pydantic import TypeAdapter, ValidationError
from sqlalchemy import func, select

from app.db import app_sessionmaker, raw_sessionmaker
from app.models.app import User
from app.schemas import DisplayName, Email, LoginId, Password
from app.services.raw_loader import load_directory
from app.services.seed import seed
from app.services.users import role_by_code


def _validated(adapter_type, value: str, label: str) -> str:
    try:
        return TypeAdapter(adapter_type).validate_python(value)
    except ValidationError as exc:
        raise SystemExit(f"{label}: {exc.errors()[0]['msg']}") from None


def cmd_seed(_args) -> None:
    with app_sessionmaker()() as db:
        added = seed(db)
    print(f"시드 완료: 역할 {added['roles']}개, 메뉴 {added['menus']}개, 권한 {added['role_permissions']}행 추가")


def cmd_create_superadmin(_args) -> None:
    login_id = os.environ.get("SUPERADMIN_LOGIN_ID") or input("최고관리자 아이디: ")
    login_id = _validated(LoginId, login_id, "아이디")
    with app_sessionmaker()() as db:
        seed(db)
        if db.scalar(select(User.id).where(User.login_id == login_id)) is not None:
            print(f"'{login_id}' 계정이 이미 있어 생성하지 않았습니다(기존 비밀번호 유지).")
            return
        email = _validated(Email, os.environ.get("SUPERADMIN_EMAIL") or input("최고관리자 이메일: "), "이메일")
        if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
            raise SystemExit("같은 이메일을 쓰는 계정이 이미 있습니다.")
        password = os.environ.get("SUPERADMIN_PASSWORD")
        if not password:
            password = getpass.getpass("비밀번호(12~128자): ")
            if password != getpass.getpass("비밀번호 확인: "):
                raise SystemExit("비밀번호 확인이 일치하지 않습니다.")
        password = _validated(Password, password, "비밀번호")
        db.add(
            User(
                login_id=login_id,
                display_name=_validated(DisplayName, os.environ.get("SUPERADMIN_DISPLAY_NAME") or "최고관리자", "표시 이름"),
                email=email,
                password=password,
                role_id=role_by_code(db, "SUPER_ADMIN").id,
                is_active=True,
                signup_source="ADMIN",
            )
        )
        db.commit()
    print(f"최고관리자 '{login_id}' 계정을 만들었습니다.")


def cmd_load_raw(args) -> None:
    directory = Path(args.dir).resolve()
    if not directory.is_dir():
        raise SystemExit(f"폴더가 없습니다: {directory}")
    with raw_sessionmaker()() as db:
        for message in load_directory(db, directory):
            print(message)


def main(argv: list[str] | None = None) -> None:
    # Windows에서 파이프·Git Bash로 출력할 때 cp949로 깨지지 않도록 UTF-8로 고정한다.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="공공자전거 대여소 재배치 운영 명령")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("seed", help="역할·메뉴·기본 권한 시드(멱등)").set_defaults(func=cmd_seed)
    sub.add_parser("create-superadmin", help="최초 최고관리자 생성(기존 계정은 유지)").set_defaults(func=cmd_create_superadmin)
    load = sub.add_parser("load-raw", help="원본 CSV를 bike_raw에 적재")
    load.add_argument("--dir", required=True, help="master.csv 등이 있는 폴더")
    load.set_defaults(func=cmd_load_raw)
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
