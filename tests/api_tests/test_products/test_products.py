from typing import Any

import allure
import pytest
from requests import Response

from config.environments import get_standard_user
from src.api import BaseClient, UserClient
from tests.api_tests.conftest import DisposableProduct


def _assert_product_contract(product: dict[str, object]) -> None:
    """Assert that a catalog item carries the documented product fields."""
    product_id = product["id"]
    assert isinstance(product_id, int) and not isinstance(product_id, bool), (
        f"product {product_id}: id is not an integer"
    )
    assert product_id > 0, f"product {product_id}: id is not positive"

    for field in ("name", "slug", "description", "imageUrl", "imageKey"):
        assert isinstance(product[field], str), (
            f"product {product_id}: {field} is not a string"
        )

    price = product["price"]
    assert isinstance(price, (int, float)) and not isinstance(price, bool), (
        f"product {product_id}: price is not a number"
    )
    assert price > 0, f"product {product_id}: price is not positive"

    stock = product["stock"]
    assert isinstance(stock, int) and not isinstance(stock, bool), (
        f"product {product_id}: stock is not an integer"
    )
    assert stock >= 0, f"product {product_id}: stock is negative"

    assert product["isActive"] is True, f"product {product_id}: product is not active"
    assert isinstance(product["createdAt"], str), (
        f"product {product_id}: createdAt is missing"
    )
    assert isinstance(product["updatedAt"], str), (
        f"product {product_id}: updatedAt is missing"
    )


def _request_label(response: Response) -> str:
    """Name the request for assertion failure messages."""
    return f"{response.request.method} {response.url}"


def _assert_status(response: Response, expected: int) -> None:
    """Assert the response status, naming the request on failure."""
    assert response.status_code == expected, (
        f"{_request_label(response)} returned {response.status_code}, "
        f"expected {expected}"
    )


def _assert_full_catalog(response: Response) -> dict[str, Any]:
    """Assert the full-catalog success envelope and return the payload."""
    _assert_status(response, 200)
    content_type = response.headers["Content-Type"]
    assert content_type.startswith("application/json"), (
        f"{_request_label(response)} returned Content-Type {content_type!r}"
    )
    payload = response.json()
    assert payload["success"] is True, (
        f"{_request_label(response)} returned success = {payload['success']!r}"
    )
    data = payload["data"]
    assert isinstance(data, list) and data, (
        f"{_request_label(response)} returned an empty or non-list data field"
    )
    assert len(data) == payload["meta"]["total"], (
        f"{_request_label(response)} returned {len(data)} products, "
        f"meta.total = {payload['meta']['total']}"
    )
    return payload


def _assert_catalog_matches_baseline(response: Response, baseline_total: int) -> None:
    """Assert that a catalog response matches the anonymous baseline."""
    _assert_status(response, 200)
    payload = response.json()
    assert payload["success"] is True, (
        f"{_request_label(response)} returned success = {payload['success']!r}"
    )
    assert payload["meta"]["total"] == baseline_total, (
        f"{_request_label(response)} returned meta.total = "
        f"{payload['meta']['total']}, baseline {baseline_total}"
    )


def _assert_route_not_found(response: Response) -> None:
    """Assert the JSON not-found envelope for an unmatched product route."""
    _assert_status(response, 404)
    content_type = response.headers["Content-Type"]
    assert content_type.startswith("application/json"), (
        f"{_request_label(response)} returned Content-Type {content_type!r}"
    )

    payload = response.json()
    assert payload["success"] is False, (
        f"{_request_label(response)} returned success = {payload['success']!r}"
    )
    assert payload["error"]["code"] == "NOT_FOUND", (
        f"{_request_label(response)} returned error.code = {payload['error']['code']!r}"
    )
    message = payload["error"]["message"]
    assert isinstance(message, str) and message, (
        f"{_request_label(response)} returned error.message = {message!r}"
    )
    assert "data" not in payload, (
        f"{_request_label(response)} returned a catalog for an unmatched route"
    )


@allure.id("PROD-001")
@allure.feature("Products")
@allure.severity(allure.severity_level.CRITICAL)
@allure.title("Fetching the product catalog returns the full active product list")
def test_catalog_returns_full_active_product_list(base_client: BaseClient):
    """An unauthenticated GET /api/products returns the full active product
    catalog with the standard success envelope: HTTP 200, a non-empty data array
    whose length equals meta.total, every element a fully documented product item
    marked active, and unique product ids.

    Trace: FRD 11.2 (list all active products), FR-PROD-003; API doc
    "Get All Products".

    Preconditions: none (public endpoint, no authentication required).
    """
    with allure.step("Send GET /api/products with no Authorization header"):
        response = base_client.get("/api/products")
        payload = _assert_full_catalog(response)

        for product in payload["data"]:
            _assert_product_contract(product)

        product_ids = [product["id"] for product in payload["data"]]
        duplicates = sorted({pid for pid in product_ids if product_ids.count(pid) > 1})
        assert len(product_ids) == len(set(product_ids)), (
            f"{_request_label(response)} returned duplicate product ids: {duplicates}"
        )


@allure.id("PROD-002")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title(
    "The catalog is public — authentication is neither required nor inspected"
)
def test_catalog_ignores_authentication_credentials(
    base_client: BaseClient,
    standard_user_client: UserClient,
    admin_user_client: UserClient,
):
    """GET /api/products answers identically whether the caller is anonymous or
    presents valid or garbage credentials: no Authorization header, a standard
    user's access token, the admin's access token, a malformed Bearer token, and
    the standard account's Basic credentials all return the same HTTP 200
    catalog with the same meta.total. The endpoint never rejects a request over
    its credentials.

    Trace: FRD 11.2 (Auth Required: No); API doc "Public Endpoints".

    Preconditions: standard-user and admin clients are authenticated; the
    standard account's Basic credentials come from the environment.
    """
    standard_user = get_standard_user()

    with allure.step(
        "Send GET /api/products with no Authorization header and record "
        "meta.total as the baseline"
    ):
        response = base_client.get("/api/products")
        payload = _assert_full_catalog(response)
        baseline_total = payload["meta"]["total"]

    with allure.step(
        "Send GET /api/products with Authorization: Bearer <standard user access token>"
    ):
        response = base_client.get(
            "/api/products",
            headers={
                "Authorization": (
                    f"Bearer {standard_user_client.user_session.access_token}"
                )
            },
        )
        _assert_catalog_matches_baseline(response, baseline_total)

    with allure.step(
        "Send GET /api/products with Authorization: Bearer <admin access token>"
    ):
        response = base_client.get(
            "/api/products",
            headers={
                "Authorization": f"Bearer {admin_user_client.user_session.access_token}"
            },
        )
        _assert_catalog_matches_baseline(response, baseline_total)

    with allure.step("Send GET /api/products with Authorization: Bearer not.a.jwt"):
        response = base_client.get(
            "/api/products", headers={"Authorization": "Bearer not.a.jwt"}
        )
        _assert_catalog_matches_baseline(response, baseline_total)

    with allure.step(
        "Send GET /api/products with Authorization: Basic "
        "<standard account credentials>"
    ):
        response = base_client.get(
            "/api/products", auth=(standard_user.username, standard_user.password)
        )
        _assert_catalog_matches_baseline(response, baseline_total)


@allure.id("PROD-003")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("The public catalog ignores query parameters and is not paginated")
def test_catalog_ignores_query_parameters(base_client: BaseClient):
    """GET /api/products returns the whole active catalog regardless of the
    query string: pagination and filter/sort parameters (page, limit, name,
    sortBy, direction) and completely unknown parameters are accepted but have
    no effect — the same products in the same order come back every time. The
    public catalog endpoint exposes no filtering or paging contract (those
    belong to the admin product list).

    Trace: API doc "Get All Products" (no query parameters documented).

    Preconditions: none (public endpoint, no authentication required).
    """
    with allure.step(
        "Send GET /api/products with no query parameters and record the ordered "
        "list of product ids and meta.total as the baseline"
    ):
        response = base_client.get("/api/products")
        payload = _assert_full_catalog(response)
        baseline_total = payload["meta"]["total"]
        baseline_ids = [product["id"] for product in payload["data"]]

    with allure.step("Send GET /api/products?page=99&limit=1"):
        response = base_client.get("/api/products", params={"page": 99, "limit": 1})
        _assert_catalog_matches_baseline(response, baseline_total)
        data = response.json()["data"]
        product_ids = [product["id"] for product in data]
        assert product_ids == baseline_ids, (
            f"{_request_label(response)} returned product ids {product_ids}, "
            f"baseline {baseline_ids}"
        )

    with allure.step("Send GET /api/products?name=Wireless&sortBy=price&direction=asc"):
        response = base_client.get(
            "/api/products",
            params={"name": "Wireless", "sortBy": "price", "direction": "asc"},
        )
        _assert_catalog_matches_baseline(response, baseline_total)
        data = response.json()["data"]
        product_ids = [product["id"] for product in data]
        assert product_ids == baseline_ids, (
            f"{_request_label(response)} returned product ids {product_ids}, "
            f"baseline {baseline_ids}"
        )

    with allure.step("Send GET /api/products?foo=bar&baz=42"):
        response = base_client.get("/api/products", params={"foo": "bar", "baz": 42})
        _assert_catalog_matches_baseline(response, baseline_total)
        data = response.json()["data"]
        product_ids = [product["id"] for product in data]
        assert product_ids == baseline_ids, (
            f"{_request_label(response)} returned product ids {product_ids}, "
            f"baseline {baseline_ids}"
        )


@allure.id("PROD-004")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("Inactive products are excluded from the public catalog")
def test_catalog_excludes_inactive_products(
    base_client: BaseClient,
    disposable_deactivated_product: DisposableProduct,
):
    """The catalog endpoint lists only active products: a product that exists in
    the store but is deactivated by an admin does not appear in GET /api/products.
    The admin calls that prepare and remove that fixture are covered by their own
    endpoint cases; here they are only the setup for this public read.

    Trace: FRD 11.2 (list all active products), FR-ADM-012, FR-ADM-016.

    Preconditions: a disposable inactive product exists; the admin access token
    comes from the environment.
    """
    with allure.step("Send GET /api/products with no Authorization header"):
        response = base_client.get("/api/products")
        _assert_status(response, 200)
        payload = response.json()
        assert payload["success"] is True, (
            f"{_request_label(response)} returned success = {payload['success']!r}"
        )

        product_ids = [product["id"] for product in payload["data"]]
        assert disposable_deactivated_product.id not in product_ids, (
            f"{_request_label(response)} returned the inactive fixture product "
            f"{disposable_deactivated_product.id}"
        )


@pytest.mark.parametrize(
    "variant",
    ["trailing-slash", "put", "delete"],
)
@allure.id("PROD-005")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title(
    "Requests that do not match GET /api/products never return the catalog ({variant})"
)
def test_requests_which_never_return_the_catalog(
    base_client: BaseClient,
    variant: str,
):
    """Only the exact GET /api/products request serves the catalog. The same
    path with a trailing slash, and the path with PUT or DELETE, are answered by
    the router with HTTP 404 and the documented JSON error envelope
    (success = false, error.code = "NOT_FOUND", a non-empty error.message, no
    data key) and never return a data array. (POST /api/products is the separate admin product-create route:
    unauthenticated it answers 401 with error.code = "UNAUTHORIZED" and
    error.message = "Missing authentication", so it is listed only for contrast,
    not asserted as a 404.)

    Trace: API doc HTTP status table (404 Not Found); FR-ERR-004.

    Preconditions: None.
    """
    routes = {
        "trailing-slash": ("GET", "/api/products/"),
        "put": ("PUT", "/api/products"),
        "delete": ("DELETE", "/api/products"),
    }
    method, path = routes[variant]

    with allure.step(f"Send {method} {path}"):
        _assert_route_not_found(base_client.request(method, path))

    with allure.step(
        "(corroboration) Send POST /api/products with no body and no "
        "Authorization header"
    ):
        response = base_client.post("/api/products")
        _assert_status(response, 401)
        assert response.json() == {
            "success": False,
            "error": {
                "code": "UNAUTHORIZED",
                "message": "Missing authentication",
            },
        }


@allure.id("PROD-006")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("The catalog is returned in a stable name order")
def test_catalog_returns_products_in_stable_name_order(
    base_client: BaseClient,
):
    """Consecutive GET /api/products calls return the products in the same order,
    and that order is ascending by product name using a case-sensitive comparison
    (uppercase initials sort before lowercase). The specific products are not
    asserted because the catalog changes over time.

    Trace: FR-PROD-003 (products sorted alphabetically by name).

    Preconditions: none (public endpoint, no authentication required).
    """
    with allure.step(
        "Send GET /api/products and record the ordered list of name values as R1"
    ):
        response = base_client.get("/api/products")
        baseline_names = [
            product["name"] for product in _assert_full_catalog(response)["data"]
        ]
        assert baseline_names == sorted(baseline_names), (
            f"{_request_label(response)} returned product names out of ascending order"
        )

    with allure.step(
        "Send GET /api/products again and record the ordered list of name values as R2"
    ):
        response = base_client.get("/api/products")
        names = [product["name"] for product in _assert_full_catalog(response)["data"]]
        assert names == baseline_names, (
            f"{_request_label(response)} returned a different product order "
            f"than the previous call"
        )
