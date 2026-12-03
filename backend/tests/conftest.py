import os
import shutil
import tempfile

import pytest

_TEST_APP = os.environ.get("TEST_APP_DB_URL")
_TEST_RAW = os.environ.get("TEST_RAW_DB_URL")
if not _TEST_APP or not _TEST_RAW:
    pytest.exit("TEST_APP_DB_URL / TEST_RAW_DB_URL 환경 변수가 필요합니다.", returncode=2)
if "test" not in _TEST_APP.rsplit("/", 1)[-1] or "test" not in _TEST_RAW.rsplit("/", 1)[-1]:
    pytest.exit("테스트 DB 이름에 'test'가 포함되어야 합니다(운영 DB 보호).", returncode=2)

_UPLOAD_DIR = tempfile.mkdtemp(prefix="bike_uploads_")
os.environ.update(
    APP_DB_URL=_TEST_APP,
    RAW_DB_URL=_TEST_RAW,
    UPLOAD_DIR=_UPLOAD_DIR,
    COOKIE_SECURE="false",
    FRONTEND_ORIGIN="http://localhost:5173",
)

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import app_sessionmaker, raw_sessionmaker  # noqa: E402
from app.models.app import AppBase, Role, User  # noqa: E402
from app.models.raw import RawBase  # noqa: E402
from app.services.seed import seed  # noqa: E402
from helpers import PASSWORD  # noqa: E402
from main import app  # noqa: E402


def _engine(maker):
    return maker.kw["bind"]


@pytest.fixture(scope="session", autouse=True)
def _schema():
    for base, maker in ((AppBase, app_sessionmaker()), (RawBase, raw_sessionmaker())):
        base.metadata.drop_all(_engine(maker))
        base.metadata.create_all(_engine(maker))
    yield
    shutil.rmtree(_UPLOAD_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def _clean(_schema):
    for base, maker in ((AppBase, app_sessionmaker()), (RawBase, raw_sessionmaker())):
        with _engine(maker).begin() as conn:
            conn.execute(text("SET FOREIGN_KEY_CHECKS=0"))
            for table in reversed(base.metadata.sorted_tables):
                conn.execute(table.delete())
            conn.execute(text("SET FOREIGN_KEY_CHECKS=1"))
    with app_sessionmaker()() as db:
        seed(db)
    for name in os.listdir(_UPLOAD_DIR):
        os.remove(os.path.join(_UPLOAD_DIR, name))
    yield


@pytest.fixture
def db():
    with app_sessionmaker()() as session:
        yield session


@pytest.fixture
def raw_db():
    with raw_sessionmaker()() as session:
        yield session


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def make_user(db):
    def _make(login_id: str, role: str = "USER", active: bool = True, password: str = PASSWORD) -> User:
        role_id = db.query(Role).filter_by(code=role).one().id
        user = User(
            login_id=login_id,
            display_name=login_id,
            email=f"{login_id}@example.com",
            password=password,
            role_id=role_id,
            is_active=active,
            signup_source="ADMIN",
        )
        db.add(user)
        db.commit()
        return user

    return _make


@pytest.fixture
def login():
    def _login(login_id: str, area: str = "USER", password: str = PASSWORD) -> TestClient:
        c = TestClient(app)
        resp = c.post("/api/auth/login", json={"login_id": login_id, "password": password, "area": area})
        assert resp.status_code == 200, resp.text
        return c

    return _login


@pytest.fixture
def superadmin(make_user, login) -> TestClient:
    make_user("superadmin", "SUPER_ADMIN")
    return login("superadmin", "ADMIN")
