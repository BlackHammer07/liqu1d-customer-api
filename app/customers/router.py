from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.customers.dependencies import get_customer_service
from app.customers.models import CustomerStatus
from app.customers.schemas import CustomerCreate, CustomerRead, CustomerStatusUpdate
from app.customers.service import CustomerService
from app.errors import ErrorResponse

router = APIRouter(prefix="/customers", tags=["customers"])

ServiceDep = Annotated[CustomerService, Depends(get_customer_service)]


@router.post(
    "",
    status_code=201,
    response_model=CustomerRead,
    responses={409: {"model": ErrorResponse}},
)
def create_customer(
    data: CustomerCreate,
    response: Response,
    service: ServiceDep,
) -> CustomerRead:
    customer = service.create(data)
    response.headers["Location"] = f"/customers/{customer.id}"
    return CustomerRead.model_validate(customer)


@router.get("", response_model=list[CustomerRead])
def list_customers(
    service: ServiceDep,
    status: Annotated[CustomerStatus | None, Query()] = None,
) -> list[CustomerRead]:
    return [CustomerRead.model_validate(customer) for customer in service.list_customers(status)]


@router.get(
    "/{customer_id}",
    response_model=CustomerRead,
    responses={404: {"model": ErrorResponse}},
)
def get_customer(customer_id: UUID, service: ServiceDep) -> CustomerRead:
    return CustomerRead.model_validate(service.get(customer_id))


@router.patch(
    "/{customer_id}/status",
    response_model=CustomerRead,
    responses={404: {"model": ErrorResponse}},
)
def update_customer_status(
    customer_id: UUID,
    data: CustomerStatusUpdate,
    service: ServiceDep,
) -> CustomerRead:
    return CustomerRead.model_validate(service.update_status(customer_id, data))
