import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.customers.models import Customer, CustomerStatus
from app.customers.schemas import CustomerRead


def test_customer_defaults_and_serialization(db_session: Session) -> None:
    customer = Customer(name="Juan Pérez", email="juan@example.com")
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)

    assert customer.status == CustomerStatus.PENDING
    assert isinstance(customer.id, uuid.UUID)
    assert customer.created_at is not None

    payload = CustomerRead.model_validate(customer).model_dump(mode="json")
    assert payload["created_at"].endswith("Z")


def test_database_rejects_invalid_status(db_session: Session) -> None:
    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO customers (id, name, email, status, created_at) "
                "VALUES (:id, :name, :email, :status, :created_at)"
            ),
            {
                "id": uuid.uuid4().hex,
                "name": "Juan Pérez",
                "email": "juan@example.com",
                "status": "FOO",
                "created_at": "2026-11-30 18:25:43.511000",
            },
        )
        db_session.commit()

    db_session.rollback()


def test_database_rejects_duplicate_email(db_session: Session) -> None:
    db_session.add(Customer(name="Juan Pérez", email="duplicate@example.com"))
    db_session.commit()

    db_session.add(Customer(name="Ana López", email="duplicate@example.com"))
    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_customer_created_at_is_generated_in_utc(db_session: Session) -> None:
    before = datetime.now(UTC).replace(tzinfo=None)
    customer = Customer(name="Juan Pérez", email="juan@example.com")
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)
    after = datetime.now(UTC).replace(tzinfo=None)

    assert before <= customer.created_at <= after
