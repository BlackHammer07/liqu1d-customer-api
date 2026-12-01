import uuid
from collections.abc import Callable
from datetime import datetime
from uuid import UUID

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.customers.models import Customer, CustomerStatus
from app.customers.repository import CustomerRepository, is_email_unique_violation


def test_add_persists_customer(db_session: Session) -> None:
    repository = CustomerRepository(db_session)

    customer = repository.add(Customer(name="Juan Pérez", email="juan@example.com"))

    assert isinstance(customer.id, UUID)
    assert customer.status == CustomerStatus.PENDING
    assert customer.created_at is not None
    assert repository.get_by_id(customer.id) is not None


def test_add_duplicate_email_rolls_back_and_keeps_session_usable(db_session: Session) -> None:
    repository = CustomerRepository(db_session)
    repository.add(Customer(name="Juan Pérez", email="duplicate@example.com"))

    with pytest.raises(IntegrityError):
        repository.add(Customer(name="Ana López", email="duplicate@example.com"))

    assert repository.get_by_email("duplicate@example.com") is not None
    assert len(repository.list_customers()) == 1


def test_update_status_rolls_back_once_on_commit_failure(
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository = CustomerRepository(db_session)
    customer = repository.add(Customer(name="Juan Pérez", email="juan@example.com"))
    rollback_calls = 0
    original_rollback = db_session.rollback

    def counting_rollback() -> None:
        nonlocal rollback_calls
        rollback_calls += 1
        original_rollback()

    def failing_commit() -> None:
        raise OperationalError("stmt", {}, Exception("db down"))

    monkeypatch.setattr(db_session, "rollback", counting_rollback)
    monkeypatch.setattr(db_session, "commit", failing_commit)

    with pytest.raises(OperationalError):
        repository.update_status(customer, CustomerStatus.ACTIVE)

    assert rollback_calls == 1


def test_get_by_id_returns_none_for_unknown_id(db_session: Session) -> None:
    repository = CustomerRepository(db_session)

    assert repository.get_by_id(uuid.uuid4()) is None


def test_get_by_email_returns_none_for_unknown_email(db_session: Session) -> None:
    repository = CustomerRepository(db_session)

    assert repository.get_by_email("missing@example.com") is None


def test_get_by_email_returns_customer_for_existing_email(db_session: Session) -> None:
    repository = CustomerRepository(db_session)
    customer = repository.add(Customer(name="Juan Pérez", email="juan@example.com"))

    found = repository.get_by_email("juan@example.com")

    assert found is not None
    assert found.id == customer.id


def test_list_customers_returns_empty_list_for_empty_database(db_session: Session) -> None:
    repository = CustomerRepository(db_session)

    assert repository.list_customers() == []


def test_list_customers_orders_by_created_at_descending(db_session: Session) -> None:
    repository = CustomerRepository(db_session)
    oldest = Customer(
        name="Oldest",
        email="oldest@example.com",
        created_at=datetime(2026, 1, 1, 10, 0, 0),
    )
    newest = Customer(
        name="Newest",
        email="newest@example.com",
        created_at=datetime(2026, 1, 3, 10, 0, 0),
    )
    middle = Customer(
        name="Middle",
        email="middle@example.com",
        created_at=datetime(2026, 1, 2, 10, 0, 0),
    )
    db_session.add_all([middle, oldest, newest])
    db_session.commit()

    result = repository.list_customers()

    assert [customer.id for customer in result] == [newest.id, middle.id, oldest.id]


def test_list_customers_breaks_created_at_ties_by_id_ascending(db_session: Session) -> None:
    repository = CustomerRepository(db_session)
    same_created_at = datetime(2026, 1, 1, 10, 0, 0)
    second = Customer(
        id=UUID(int=2),
        name="Second",
        email="second@example.com",
        created_at=same_created_at,
    )
    first = Customer(
        id=UUID(int=1),
        name="First",
        email="first@example.com",
        created_at=same_created_at,
    )
    db_session.add_all([second, first])
    db_session.commit()

    result = repository.list_customers()

    assert [customer.id for customer in result] == [first.id, second.id]


def test_list_customers_filters_by_status(db_session: Session) -> None:
    repository = CustomerRepository(db_session)
    active = Customer(
        name="Active",
        email="active@example.com",
        status=CustomerStatus.ACTIVE,
    )
    pending = Customer(
        name="Pending",
        email="pending@example.com",
        status=CustomerStatus.PENDING,
    )
    blocked = Customer(
        name="Blocked",
        email="blocked@example.com",
        status=CustomerStatus.BLOCKED,
    )
    db_session.add_all([active, pending, blocked])
    db_session.commit()

    active_result = repository.list_customers(CustomerStatus.ACTIVE)

    assert [customer.id for customer in active_result] == [active.id]
    assert len(repository.list_customers(None)) == 3


def test_update_status_persists_new_status(db_session: Session) -> None:
    repository = CustomerRepository(db_session)
    customer = repository.add(Customer(name="Juan Pérez", email="juan@example.com"))

    updated = repository.update_status(customer, CustomerStatus.BLOCKED)

    assert updated.status == CustomerStatus.BLOCKED
    db_session.expire_all()
    refetched = repository.get_by_id(customer.id)
    assert refetched is not None
    assert refetched.status == CustomerStatus.BLOCKED


def capture_integrity_error(
    db_session: Session,
    action: Callable[[], None],
) -> IntegrityError:
    with pytest.raises(IntegrityError) as exc_info:
        action()
    db_session.rollback()
    return exc_info.value


def insert_customer_raw(db_session: Session, values: dict[str, object]) -> None:
    db_session.execute(
        text(
            "INSERT INTO customers (id, name, email, status, created_at) "
            "VALUES (:id, :name, :email, :status, :created_at)"
        ),
        values,
    )
    db_session.commit()


def test_is_email_unique_violation_true_for_duplicate_email(db_session: Session) -> None:
    repository = CustomerRepository(db_session)
    repository.add(Customer(name="Juan Pérez", email="duplicate@example.com"))

    error = capture_integrity_error(
        db_session,
        lambda: repository.add(Customer(name="Ana López", email="duplicate@example.com")),
    )

    assert is_email_unique_violation(error) is True


@pytest.mark.parametrize("case", ["primary_key", "status_check", "name_not_null"])
def test_is_email_unique_violation_false_for_other_constraints(
    db_session: Session,
    case: str,
) -> None:
    repository = CustomerRepository(db_session)
    existing = repository.add(Customer(name="Existing", email="existing@example.com"))
    values: dict[str, object] = {
        "id": uuid.uuid4().hex,
        "name": "Other",
        "email": "other@example.com",
        "status": "ACTIVE",
        "created_at": "2026-01-01 10:00:00",
    }
    if case == "primary_key":
        values["id"] = existing.id.hex
    elif case == "status_check":
        values["status"] = "FOO"
    else:
        values["name"] = None

    error = capture_integrity_error(
        db_session,
        lambda: insert_customer_raw(db_session, values),
    )

    assert is_email_unique_violation(error) is False
