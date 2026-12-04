from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.auth import get_current_user
from app.db.database import Base, get_session
from app.db.models import UserRow
from app.main import app


@pytest.fixture
def api_session_factory(tmp_path, monkeypatch) -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'api.sqlite3'}", connect_args={"check_same_thread": False}
    )
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr("app.main.engine", engine)
    Base.metadata.create_all(bind=engine)

    def override_get_session():
        with factory.begin() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    try:
        yield factory
    finally:
        app.dependency_overrides.pop(get_session, None)
        engine.dispose()


@pytest.fixture
def api_client(api_session_factory) -> Generator[TestClient, None, None]:
    app.dependency_overrides[get_current_user] = lambda: UserRow(role="admin")
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_current_user, None)
