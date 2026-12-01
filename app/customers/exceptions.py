from app.errors import DomainError


class CustomerNotFoundError(DomainError):
    status_code = 404
    code = "CUSTOMER_NOT_FOUND"
    detail = "Customer not found"


class EmailAlreadyExistsError(DomainError):
    status_code = 409
    code = "EMAIL_ALREADY_EXISTS"
    detail = "A customer with this email already exists"
