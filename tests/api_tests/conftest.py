import uuid
from collections.abc import Generator
from dataclasses import dataclass
from typing import Any

import pytest

from config.environments import get_admin_user, get_standard_user
from src.api import AuthClient, BaseClient, ProductsClient, UserClient

# Fixture-local values for throwaway signups, not environment credentials.
DISPOSABLE_ACCOUNT_PASSWORD = "NewUser1!"
DISPOSABLE_ACCOUNT_PHONE = "380501234567"


@dataclass(frozen=True)
class DisposableAccount:
    """A throwaway standard account created for a test."""

    username: str
    email: str
    password: str


@pytest.fixture()
def base_client() -> Generator[BaseClient]:
    """Provide a transport-level API client."""
    client = BaseClient()
    yield client
    client.close()


@pytest.fixture()
def auth_client() -> Generator[AuthClient]:
    """Provide an authentication API client."""
    client = AuthClient()
    yield client
    client.close()


@pytest.fixture()
def disposable_account(auth_client: AuthClient) -> DisposableAccount:
    """Create a disposable standard account through the signup endpoint."""
    email = f"qa.{uuid.uuid4().hex}@mailinator.com"
    user_client = auth_client.signup(
        email=email,
        phone=DISPOSABLE_ACCOUNT_PHONE,
        password=DISPOSABLE_ACCOUNT_PASSWORD,
    )
    return DisposableAccount(
        username=user_client.user_session.username,
        email=email,
        password=DISPOSABLE_ACCOUNT_PASSWORD,
    )


@pytest.fixture
def standard_user_client(auth_client: AuthClient) -> UserClient:
    """Authenticate as the standard user."""
    user = get_standard_user()
    return auth_client.login(
        username=user.username,
        password=user.password,
    )


@pytest.fixture
def admin_user_client(auth_client: AuthClient) -> UserClient:
    """Authenticate as the admin."""
    user = get_admin_user()
    return auth_client.login(
        username=user.username,
        password=user.password,
    )


@pytest.fixture
def standard_user_products_client(
    standard_user_client: UserClient,
) -> ProductsClient:
    """Provide a products client authenticated as the standard user."""
    return ProductsClient.for_user(standard_user_client)


@pytest.fixture
def admin_products_client(admin_user_client: UserClient) -> ProductsClient:
    """Provide a products client authenticated as the admin."""
    return ProductsClient.for_user(admin_user_client)


@pytest.fixture
def active_product(base_client: BaseClient) -> dict[str, Any]:
    """Return an active catalog product, the known-slug precondition for detail reads."""
    response = base_client.get("/api/products")
    response.raise_for_status()
    for product in response.json()["data"]:
        if product["isActive"]:
            return product
    msg = "GET /api/products returned no active product"
    raise RuntimeError(msg)


@pytest.fixture
def disposable_deactivated_product(
    admin_products_client: ProductsClient,
) -> Generator[dict[str, Any]]:
    """Create a deactivated throwaway product and remove it after the test."""
    name = f"disposable inactive product {uuid.uuid4().hex}"
    created = admin_products_client.create_product(
        name=name,
        price=19.99,
        stock=1,
        is_active=True,
    )
    product_id = created["data"]["id"]
    try:
        admin_products_client.update_product(
            product_id,
            name=name,
            price=19.99,
            stock=1,
            is_active=False,
        )
        yield {"id": product_id, "slug": created["data"]["slug"]}
    finally:
        admin_products_client.bulk_delete_products([product_id])


@pytest.fixture
def disposable_inactive_product(
    disposable_deactivated_product: dict[str, Any],
) -> int:
    """Return the id of the deactivated throwaway product."""
    return disposable_deactivated_product["id"]
