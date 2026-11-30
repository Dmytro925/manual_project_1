import uuid
from collections.abc import Generator
from dataclasses import dataclass

import pytest

from config.environments import get_admin_user, get_standard_user
from src.api import ApiClient, AuthClient, ProductsClient, UserClient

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
def api_client() -> Generator[ApiClient]:
    """Provide an API client."""
    client = ApiClient()
    yield client
    client.close()


@pytest.fixture()
def products_client() -> Generator[ProductsClient]:
    """Provide a products API client."""
    client = ProductsClient()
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
def standard_user_login_api(auth_client: AuthClient) -> UserClient:
    """Authenticate as the standard user."""
    user = get_standard_user()
    return auth_client.login(
        username=user.username,
        password=user.password,
    )


@pytest.fixture
def standard_access_token(standard_user_login_api: UserClient) -> str:
    """Return the standard user's access token."""
    return standard_user_login_api.user_session.access_token


@pytest.fixture
def admin_user_login_api(auth_client: AuthClient) -> UserClient:
    """Authenticate as the admin."""
    user = get_admin_user()
    return auth_client.login(
        username=user.username,
        password=user.password,
    )


@pytest.fixture
def admin_access_token(admin_user_login_api: UserClient) -> str:
    """Return the admin's access token."""
    return admin_user_login_api.user_session.access_token


@pytest.fixture
def admin_products_client(admin_user_login_api: UserClient) -> ProductsClient:
    """Provide a products client authenticated as the admin."""
    return ProductsClient(
        base_url=admin_user_login_api.base_url,
        session=admin_user_login_api.session,
        access_token=admin_user_login_api.user_session.access_token,
    )


@pytest.fixture
def disposable_inactive_product(
    admin_products_client: ProductsClient,
) -> Generator[int]:
    """Create a deactivated throwaway product and remove it after the test."""
    created = admin_products_client.create_product(
        name=f"PROD-004 fixture {uuid.uuid4().hex}", price=19.99, stock=1
    )
    product_id = created.json()["data"]["id"]
    try:
        admin_products_client.update_product(product_id, isActive=False)
        yield product_id
    finally:
        admin_products_client.bulk_delete_products([product_id])
