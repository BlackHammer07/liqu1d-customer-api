import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.customers.exceptions import CustomerNotFoundError, EmailAlreadyExistsError
from app.database import engine
from app.errors import DomainError, register_exception_handlers
from app.main import create_app


@pytest.fixture
def error_app() -> FastAPI:
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/not-found")
    def raise_not_found() -> None:
        raise CustomerNotFoundError()

    @test_app.get("/conflict")
    def raise_conflict() -> None:
        raise EmailAlreadyExistsError()

    @test_app.get("/unhandled")
    def raise_unhandled() -> None:
        raise RuntimeError("boom juan@example.com")

    return test_app


@pytest.fixture
def error_client(error_app: FastAPI) -> TestClient:
    return TestClient(error_app, raise_server_exceptions=False)


def test_customer_not_found_error_response(error_client: TestClient) -> None:
    response = error_client.get("/not-found")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Customer not found",
        "code": "CUSTOMER_NOT_FOUND",
    }


def test_email_already_exists_error_response(error_client: TestClient) -> None:
    response = error_client.get("/conflict")

    assert response.status_code == 409
    assert response.json() == {
        "detail": "A customer with this email already exists",
        "code": "EMAIL_ALREADY_EXISTS",
    }


def test_unhandled_error_response_hides_internal_details(error_client: TestClient) -> None:
    response = error_client.get("/unhandled")

    assert response.status_code == 500
    assert response.json() == {
        "detail": "Internal server error",
        "code": "INTERNAL_ERROR",
    }
    assert "juan@example.com" not in response.text
    assert "boom" not in response.text
    assert "Traceback" not in response.text


def test_unhandled_error_is_logged_without_pii(
    error_client: TestClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.errors"):
        error_client.get("/unhandled")

    messages = [record.getMessage() for record in caplog.records if record.name == "app.errors"]

    assert any("RuntimeError" in message and "/unhandled" in message for message in messages)
    combined = " ".join(messages)
    assert "juan@example.com" not in combined
    assert "boom" not in combined


def test_create_app_registers_exception_handlers() -> None:
    application = create_app()

    assert DomainError in application.exception_handlers
    assert Exception in application.exception_handlers


def test_engine_hides_parameters() -> None:
    assert engine.hide_parameters is True
