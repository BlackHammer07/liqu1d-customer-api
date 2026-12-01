from uuid import UUID

from sqlalchemy.exc import IntegrityError

from app.customers.exceptions import CustomerNotFoundError, EmailAlreadyExistsError
from app.customers.models import Customer, CustomerStatus
from app.customers.repository import CustomerRepository, is_email_unique_violation
from app.customers.schemas import CustomerCreate, CustomerStatusUpdate


class CustomerService:
    def __init__(self, repository: CustomerRepository) -> None:
        self._repository = repository

    def create(self, data: CustomerCreate) -> Customer:
        if self._repository.get_by_email(data.email) is not None:
            raise EmailAlreadyExistsError()

        customer = Customer(
            name=data.name,
            email=data.email,
            status=CustomerStatus.PENDING,
        )
        try:
            return self._repository.add(customer)
        except IntegrityError as exc:
            if is_email_unique_violation(exc):
                raise EmailAlreadyExistsError() from exc
            raise

    def get(self, customer_id: UUID) -> Customer:
        customer = self._repository.get_by_id(customer_id)
        if customer is None:
            raise CustomerNotFoundError()
        return customer

    def list_customers(self, status: CustomerStatus | None = None) -> list[Customer]:
        return self._repository.list_customers(status)

    def update_status(self, customer_id: UUID, data: CustomerStatusUpdate) -> Customer:
        customer = self.get(customer_id)
        return self._repository.update_status(customer, data.status)
