from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.customers.models import Customer, CustomerStatus

EMAIL_UNIQUE_VIOLATION = "UNIQUE constraint failed: customers.email"


def is_email_unique_violation(error: IntegrityError) -> bool:
    """SQLite-specific: True only when the UNIQUE constraint on customers.email failed."""
    return str(error.orig) == EMAIL_UNIQUE_VIOLATION


class CustomerRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, customer: Customer) -> Customer:
        self._session.add(customer)
        self._commit()
        self._session.refresh(customer)
        return customer

    def get_by_id(self, customer_id: UUID) -> Customer | None:
        return self._session.get(Customer, customer_id)

    def get_by_email(self, email: str) -> Customer | None:
        return self._session.execute(
            select(Customer).where(Customer.email == email)
        ).scalar_one_or_none()

    def list_customers(self, status: CustomerStatus | None = None) -> list[Customer]:
        statement = select(Customer).order_by(Customer.created_at.desc(), Customer.id.asc())
        if status is not None:
            statement = statement.where(Customer.status == status)
        return list(self._session.scalars(statement).all())

    def update_status(self, customer: Customer, status: CustomerStatus) -> Customer:
        customer.status = status
        self._commit()
        self._session.refresh(customer)
        return customer

    def _commit(self) -> None:
        try:
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
