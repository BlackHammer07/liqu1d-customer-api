import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Connection, create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

import app.customers.models  # noqa: F401  (registers tables)
from alembic import command
from app.config import get_settings
from app.database import Base


@pytest.fixture
def database_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    url = f"sqlite:///{(tmp_path / 'customers.db').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", url)
    get_settings.cache_clear()
    try:
        yield url
    finally:
        get_settings.cache_clear()


def insert_customer(connection: Connection, email: str, status: str = "PENDING") -> None:
    connection.execute(
        text(
            "INSERT INTO customers (id, name, email, status, created_at) "
            "VALUES (:id, :name, :email, :status, :created_at)"
        ),
        {
            "id": uuid.uuid4().hex,
            "name": "Test Customer",
            "email": email,
            "status": status,
            "created_at": "2026-12-01 10:00:00",
        },
    )


def test_upgrade_head_matches_model_metadata(database_url: str) -> None:
    config = Config("alembic.ini")
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            context = MigrationContext.configure(connection)
            assert compare_metadata(context, Base.metadata) == []
    finally:
        engine.dispose()


def test_upgrade_head_creates_unique_and_check_constraints(database_url: str) -> None:
    config = Config("alembic.ini")
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    try:
        inspector = inspect(engine)
        unique_constraints = inspector.get_unique_constraints("customers")
        assert any(
            constraint["name"] == "uq_customers_email" and constraint["column_names"] == ["email"]
            for constraint in unique_constraints
        )

        check_constraints = inspector.get_check_constraints("customers")
        status_checks = [
            constraint["sqltext"]
            for constraint in check_constraints
            if constraint["name"] == "customer_status"
        ]
        assert len(status_checks) == 1
        for status in ("ACTIVE", "PENDING", "BLOCKED"):
            assert status in status_checks[0]
    finally:
        engine.dispose()


def test_duplicate_email_is_rejected_by_unique_constraint(database_url: str) -> None:
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = create_engine(database_url)
    try:
        with engine.begin() as connection:
            insert_customer(connection, "duplicate@example.com")

        with pytest.raises(IntegrityError) as exc_info, engine.begin() as connection:
            insert_customer(connection, "duplicate@example.com")

        assert "UNIQUE constraint failed: customers.email" in str(exc_info.value.orig)
    finally:
        engine.dispose()


def test_invalid_status_is_rejected_by_check_constraint(database_url: str) -> None:
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    engine = create_engine(database_url)
    try:
        with pytest.raises(IntegrityError) as exc_info, engine.begin() as connection:
            insert_customer(connection, "invalid@example.com", status="ARCHIVED")

        assert "CHECK constraint failed" in str(exc_info.value.orig)
    finally:
        engine.dispose()


def test_downgrade_base_and_upgrade_again(database_url: str) -> None:
    config = Config("alembic.ini")
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    try:
        assert inspect(engine).has_table("customers")
    finally:
        engine.dispose()

    command.downgrade(config, "base")

    engine = create_engine(database_url)
    try:
        assert not inspect(engine).has_table("customers")
    finally:
        engine.dispose()

    command.upgrade(config, "head")

    engine = create_engine(database_url)
    try:
        assert inspect(engine).has_table("customers")
    finally:
        engine.dispose()
