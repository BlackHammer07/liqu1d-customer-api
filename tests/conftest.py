from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.customers.models  # noqa: F401  (registers tables)
from app.config import get_settings
from app.database import Base, get_db


@pytest.fixture
def allowed_origin() -> str:
    return "http://tests.example"


@pytest.fixture
def db_session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    testing_session_local = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
    allowed_origin: str,
) -> Iterator[TestClient]:
    # Build the application with a controlled configuration, independent of the
    # evaluator's environment or any local .env file.
    monkeypatch.setenv("CORS_ORIGINS", allowed_origin)
    get_settings.cache_clear()

    from app.main import create_app

    application = create_app()

    def override_get_db() -> Iterator[Session]:
        yield db_session

    application.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(application)
    finally:
        application.dependency_overrides.clear()
        get_settings.cache_clear()
