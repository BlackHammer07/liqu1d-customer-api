from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.customers.repository import CustomerRepository
from app.customers.service import CustomerService
from app.database import get_db


def get_customer_service(db: Annotated[Session, Depends(get_db)]) -> CustomerService:
    return CustomerService(CustomerRepository(db))
