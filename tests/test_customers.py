from datetime import datetime
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.customers.models import Customer, CustomerStatus

CUSTOMER_FIELDS = {"id", "name", "email", "status", "created_at"}


def test_create_customer_returns_created_resource(client: TestClient) -> None:
    response = client.post(
        "/customers",
        json={"name": "Juan Pérez", "email": "juan@example.com"},
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == CUSTOMER_FIELDS
    assert body["status"] == "PENDING"
    assert UUID(body["id"]).version == 4
    assert body["created_at"].endswith("Z")
    datetime.fromisoformat(body["created_at"].replace("Z", "+00:00"))
    assert response.headers["location"] == f"/customers/{body['id']}"

    follow_up = client.get(response.headers["location"])
    assert follow_up.status_code == 200
    assert follow_up.json() == body


def test_create_customer_normalizes_email(client: TestClient) -> None:
    response = client.post(
        "/customers",
        json={"name": "Juan Pérez", "email": " Juan@Example.COM "},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "juan@example.com"
    assert client.get(f"/customers/{body['id']}").json()["email"] == "juan@example.com"


def test_create_customer_with_duplicate_email_returns_conflict(client: TestClient) -> None:
    client.post("/customers", json={"name": "Juan Pérez", "email": "juan@example.com"})

    response = client.post(
        "/customers",
        json={"name": "Ana López", "email": " Juan@EXAMPLE.com "},
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "A customer with this email already exists",
        "code": "EMAIL_ALREADY_EXISTS",
    }
    assert len(client.get("/customers").json()) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {"name": "Juan", "email": "not-an-email"},
        {"name": "", "email": "juan@example.com"},
        {"name": "   ", "email": "juan@example.com"},
        {"email": "juan@example.com"},
        {"name": "Juan"},
        {"name": "Juan", "email": "juan@example.com", "status": "ACTIVE"},
    ],
)
def test_create_customer_with_invalid_payload_returns_422(
    client: TestClient,
    payload: dict[str, object],
) -> None:
    response = client.post("/customers", json=payload)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_list_customers_returns_empty_list(client: TestClient) -> None:
    response = client.get("/customers")

    assert response.status_code == 200
    assert response.json() == []


def test_list_customers_orders_by_created_at_descending(
    client: TestClient,
    db_session: Session,
) -> None:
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

    response = client.get("/customers")

    assert response.status_code == 200
    assert [customer["id"] for customer in response.json()] == [
        str(newest.id),
        str(middle.id),
        str(oldest.id),
    ]


def test_list_customers_filters_by_status(client: TestClient, db_session: Session) -> None:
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

    filtered = client.get("/customers", params={"status": "ACTIVE"})

    assert filtered.status_code == 200
    assert [customer["id"] for customer in filtered.json()] == [str(active.id)]
    assert len(client.get("/customers").json()) == 3


@pytest.mark.parametrize("status", ["FOO", "active"])
def test_list_customers_rejects_invalid_status(client: TestClient, status: str) -> None:
    response = client.get("/customers", params={"status": status})

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_get_customer_returns_existing_customer(client: TestClient) -> None:
    created = client.post(
        "/customers",
        json={"name": "Juan Pérez", "email": "juan@example.com"},
    ).json()

    response = client.get(f"/customers/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_get_customer_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.get(f"/customers/{uuid4()}")

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Customer not found",
        "code": "CUSTOMER_NOT_FOUND",
    }


def test_get_customer_returns_422_for_invalid_uuid(client: TestClient) -> None:
    response = client.get("/customers/not-a-uuid")

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_patch_customer_status_updates_and_persists(client: TestClient) -> None:
    created = client.post(
        "/customers",
        json={"name": "Juan Pérez", "email": "juan@example.com"},
    ).json()

    response = client.patch(
        f"/customers/{created['id']}/status",
        json={"status": "ACTIVE"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ACTIVE"
    assert client.get(f"/customers/{created['id']}").json()["status"] == "ACTIVE"

    repeated = client.patch(
        f"/customers/{created['id']}/status",
        json={"status": "ACTIVE"},
    )
    assert repeated.status_code == 200
    assert repeated.json()["status"] == "ACTIVE"


@pytest.mark.parametrize(
    "payload",
    [
        {"status": "FOO"},
        {"status": "ACTIVE", "extra": "value"},
    ],
)
def test_patch_customer_status_with_invalid_payload_returns_422(
    client: TestClient,
    payload: dict[str, object],
) -> None:
    created = client.post(
        "/customers",
        json={"name": "Juan Pérez", "email": "juan@example.com"},
    ).json()

    response = client.patch(f"/customers/{created['id']}/status", json=payload)

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_patch_customer_status_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.patch(
        f"/customers/{uuid4()}/status",
        json={"status": "ACTIVE"},
    )

    assert response.status_code == 404
    assert response.json() == {
        "detail": "Customer not found",
        "code": "CUSTOMER_NOT_FOUND",
    }


def test_openapi_documents_customer_endpoints(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    assert "/customers" in paths
    assert "post" in paths["/customers"]
    assert "get" in paths["/customers"]
    assert "get" in paths["/customers/{customer_id}"]
    assert "patch" in paths["/customers/{customer_id}/status"]
    assert "409" in paths["/customers"]["post"]["responses"]
    assert "404" in paths["/customers/{customer_id}"]["get"]["responses"]
    assert "404" in paths["/customers/{customer_id}/status"]["patch"]["responses"]
