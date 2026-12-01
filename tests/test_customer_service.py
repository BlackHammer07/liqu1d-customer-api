import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.customers.exceptions import CustomerNotFoundError, EmailAlreadyExistsError
from app.customers.models import Customer, CustomerStatus
from app.customers.repository import CustomerRepository
from app.customers.schemas import CustomerCreate, CustomerStatusUpdate
from app.customers.service import CustomerService


def test_create_rejects_existing_email_before_insert(db_session: Session) -> None:
    service = CustomerService(CustomerRepository(db_session))
    service.create(CustomerCreate(name="Juan Pérez", email="juan@example.com"))

    with pytest.raises(EmailAlreadyExistsError) as exc_info:
        service.create(CustomerCreate(name="Ana López", email="juan@example.com"))

    assert exc_info.value.__cause__ is None
    assert len(service.list_customers()) == 1


def test_create_translates_email_unique_violation_from_concurrent_insert(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = CustomerRepository(db_session)
    service = CustomerService(repository)
    service.create(CustomerCreate(name="Race", email="race@example.com"))

    def always_none(_email: str) -> None:
        return None

    monkeypatch.setattr(repository, "get_by_email", always_none)

    with pytest.raises(EmailAlreadyExistsError) as exc_info:
        service.create(CustomerCreate(name="Race Two", email="race@example.com"))

    assert isinstance(exc_info.value.__cause__, IntegrityError)
    assert len(service.list_customers()) == 1


def test_create_relays_other_integrity_errors_even_when_email_exists(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = CustomerRepository(db_session)
    service = CustomerService(repository)
    service.create(CustomerCreate(name="Taken", email="taken@example.com"))

    with pytest.raises(IntegrityError) as captured:
        db_session.execute(
            text(
                "INSERT INTO customers (id, name, email, status, created_at) "
                "VALUES (:id, :name, :email, :status, :created_at)"
            ),
            {
                "id": uuid.uuid4().hex,
                "name": "Invalid",
                "email": "invalid@example.com",
                "status": "FOO",
                "created_at": "2026-01-01 10:00:00",
            },
        )
        db_session.commit()
    db_session.rollback()
    check_error = captured.value

    def raise_check_error(_customer: Customer) -> Customer:
        raise check_error

    real_get_by_email = repository.get_by_email
    get_by_email_calls = 0

    def get_by_email(_email: str) -> Customer | None:
        nonlocal get_by_email_calls
        get_by_email_calls += 1
        if get_by_email_calls == 1:
            return None
        return real_get_by_email(_email)

    monkeypatch.setattr(repository, "get_by_email", get_by_email)
    monkeypatch.setattr(repository, "add", raise_check_error)

    with pytest.raises(IntegrityError) as exc_info:
        service.create(CustomerCreate(name="Taken Two", email="taken@example.com"))

    assert exc_info.value is check_error
    assert get_by_email_calls == 1


def test_get_raises_not_found_for_unknown_id(db_session: Session) -> None:
    service = CustomerService(CustomerRepository(db_session))

    with pytest.raises(CustomerNotFoundError):
        service.get(uuid.uuid4())


def test_update_status_raises_not_found_for_unknown_id(db_session: Session) -> None:
    service = CustomerService(CustomerRepository(db_session))

    with pytest.raises(CustomerNotFoundError):
        service.update_status(
            uuid.uuid4(),
            CustomerStatusUpdate(status=CustomerStatus.ACTIVE),
        )


def test_update_status_changes_status_and_allows_repeating_it(db_session: Session) -> None:
    service = CustomerService(CustomerRepository(db_session))
    customer = service.create(CustomerCreate(name="Juan Pérez", email="juan@example.com"))
    assert customer.status == CustomerStatus.PENDING

    updated = service.update_status(
        customer.id,
        CustomerStatusUpdate(status=CustomerStatus.ACTIVE),
    )

    assert updated.status == CustomerStatus.ACTIVE
    repeated = service.update_status(
        customer.id,
        CustomerStatusUpdate(status=CustomerStatus.ACTIVE),
    )
    assert repeated.status == CustomerStatus.ACTIVE
