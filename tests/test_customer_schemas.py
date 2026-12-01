from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.customers.models import CustomerStatus
from app.customers.schemas import CustomerCreate, CustomerRead, CustomerStatusUpdate


def build_email(total_length: int) -> str:
    """Well-formed address: 64-char local part, DNS labels <= 63 chars."""
    last_label = total_length - 64 - 1 - (63 + 1 + 63 + 1) - len(".com")
    return f"{'a' * 64}@{'b' * 63}.{'b' * 63}.{'b' * last_label}.com"


def test_customer_create_normalizes_name_and_email() -> None:
    customer = CustomerCreate(name="  Juan Pérez  ", email=" Juan@Example.COM ")

    assert customer.name == "Juan Pérez"
    assert customer.email == "juan@example.com"


def test_customer_create_accepts_name_with_100_characters() -> None:
    customer = CustomerCreate(name="a" * 100, email="juan@example.com")

    assert customer.name == "a" * 100


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Juan", "email": "not-an-email"},
        {"name": "Juan", "email": "juan@"},
        {"name": "Juan", "email": "@example.com"},
        {"name": "Juan", "email": ""},
        {"name": "", "email": "juan@example.com"},
        {"name": "   ", "email": "juan@example.com"},
        {"name": "a" * 101, "email": "juan@example.com"},
        {"name": 123, "email": "juan@example.com"},
        {"email": "juan@example.com"},
        {"name": "Juan"},
        {"name": "Juan", "email": "juan@example.com", "status": "ACTIVE"},
    ],
)
def test_customer_create_rejects_invalid_payloads(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        CustomerCreate.model_validate(payload)


def test_customer_create_accepts_email_with_254_characters() -> None:
    email = build_email(254)

    customer = CustomerCreate(name="Juan", email=email)

    assert customer.email == email
    assert len(customer.email) == 254


def test_customer_create_rejects_email_longer_than_254_characters() -> None:
    with pytest.raises(ValidationError) as exc_info:
        CustomerCreate(name="Juan", email=build_email(255))

    assert any(error["loc"] == ("email",) for error in exc_info.value.errors())


@pytest.mark.parametrize("status", list(CustomerStatus))
def test_customer_status_update_accepts_valid_statuses(status: CustomerStatus) -> None:
    update = CustomerStatusUpdate(status=status)

    assert update.status == status


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "active"},
        {"status": "FOO"},
        {"status": ""},
        {"status": None},
        {"status": "ACTIVE", "extra": "value"},
    ],
)
def test_customer_status_update_rejects_invalid_payloads(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        CustomerStatusUpdate.model_validate(payload)


def test_customer_read_serializes_naive_datetime_as_utc() -> None:
    customer = CustomerRead(
        id=uuid4(),
        name="Juan Pérez",
        email="juan@example.com",
        status=CustomerStatus.PENDING,
        created_at=datetime(2026, 11, 30, 18, 25, 43, 511000),
    )

    assert customer.model_dump(mode="json")["created_at"] == "2026-11-30T18:25:43.511000Z"


def test_customer_read_converts_aware_datetime_to_utc() -> None:
    utc_minus_six = timezone(timedelta(hours=-6))
    customer = CustomerRead(
        id=uuid4(),
        name="Juan Pérez",
        email="juan@example.com",
        status=CustomerStatus.ACTIVE,
        created_at=datetime(2026, 11, 30, 12, 25, 43, 511000, tzinfo=utc_minus_six),
    )

    serialized = customer.model_dump(mode="json")["created_at"]

    assert serialized == "2026-11-30T18:25:43.511000Z"
    assert customer.created_at == datetime(2026, 11, 30, 18, 25, 43, 511000, tzinfo=UTC)


def test_customer_read_validates_from_attributes() -> None:
    record = SimpleNamespace(
        id=uuid4(),
        name="Juan Pérez",
        email="juan@example.com",
        status=CustomerStatus.BLOCKED,
        created_at=datetime(2026, 11, 30, 18, 25, 43, 511000, tzinfo=UTC),
    )

    customer = CustomerRead.model_validate(record)

    assert customer.name == "Juan Pérez"
    assert customer.status is CustomerStatus.BLOCKED
