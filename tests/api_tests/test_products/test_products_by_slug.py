from typing import Any

import allure
from requests import Response

from config.environments import get_standard_user
from src.api import BaseClient, UserClient
from tests.api_tests.conftest import DisposableProduct


def _request_label(response: Response) -> str:
    """Name the request for assertion failure messages."""
    return f"{response.request.method} {response.url}"


def _assert_status(response: Response, expected: int) -> None:
    """Assert the response status, naming the request on failure."""
    assert response.status_code == expected, (
        f"{_request_label(response)} returned {response.status_code}, "
        f"expected {expected}"
    )


def _assert_json_content_type(response: Response) -> None:
    """Assert that the response is served as JSON."""
    content_type = response.headers["Content-Type"]
    assert content_type.startswith("application/json"), (
        f"{_request_label(response)} returned Content-Type {content_type!r}"
    )


def _assert_product_record(product: dict[str, Any]) -> None:
    """Assert that a product record carries every documented field and type."""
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

    for field in ("createdAt", "updatedAt"):
        assert isinstance(product[field], str) and product[field], (
            f"product {product_id}: {field} is not a non-empty string"
        )


def _assert_same_data(response: Response, baseline: dict[str, Any]) -> None:
    """Assert a 200 success response carrying the same data as the baseline."""
    _assert_status(response, 200)
    payload = response.json()
    assert payload["success"] is True, (
        f"{_request_label(response)} returned success = {payload['success']!r}"
    )
    assert payload["data"] == baseline, (
        f"{_request_label(response)} returned different product data than the "
        f"anonymous request"
    )


def _assert_product_not_found(response: Response) -> None:
    """Assert the JSON product-not-found contract for an unknown slug."""
    _assert_status(response, 404)
    _assert_json_content_type(response)

    payload = response.json()
    assert payload["success"] is False, (
        f"{_request_label(response)} returned success = {payload['success']!r}"
    )
    assert payload["error"]["code"] == "NOT_FOUND", (
        f"{_request_label(response)} returned error.code = {payload['error']['code']!r}"
    )
    assert payload["error"]["message"] == "Product not found", (
        f"{_request_label(response)} returned error.message = "
        f"{payload['error']['message']!r}"
    )
    assert "data" not in payload, (
        f"{_request_label(response)} returned a data key for an unknown slug"
    )


def _assert_route_not_found(response: Response) -> None:
    """Assert the router's plain-text 404 for an unmatched product route."""
    _assert_status(response, 404)
    content_type = response.headers["Content-Type"]
    assert content_type.startswith("text/plain"), (
        f"{_request_label(response)} returned Content-Type {content_type!r}"
    )
    assert response.text == "404 Not Found", (
        f"{_request_label(response)} returned body {response.text!r}"
    )


def _assert_missing_authentication(response: Response) -> None:
    """Assert the JSON missing-authentication error."""
    _assert_status(response, 401)
    _assert_json_content_type(response)

    payload = response.json()
    assert payload["success"] is False, (
        f"{_request_label(response)} returned success = {payload['success']!r}"
    )
    assert payload["error"]["code"] == "UNAUTHORIZED", (
        f"{_request_label(response)} returned error.code = {payload['error']['code']!r}"
    )
    assert payload["error"]["message"] == "Missing authentication", (
        f"{_request_label(response)} returned error.message = "
        f"{payload['error']['message']!r}"
    )
    assert "data" not in payload, (
        f"{_request_label(response)} returned a data key for a protected route"
    )


@allure.id("PSLUG-001")
@allure.feature("Products")
@allure.severity(allure.severity_level.CRITICAL)
@allure.title("Fetching an active product by slug returns its complete product record")
def test_active_product_by_slug_returns_complete_record(
    base_client: BaseClient,
    known_active_product: dict[str, Any],
):
    """The public detail endpoint serves an active product under its exact slug:
    HTTP 200 with a single-resource success envelope (data object, no meta) and
    the full product record — every documented field present, the description in
    full (not truncated), and slug echoing the requested slug.

    Trace: FR-PROD-009 (complete product information), FRD 11.2 (get product by
    slug); API doc "Get Single Product".

    Preconditions: an active product with a known slug S is available (setup:
    GET /api/products).
    """
    slug = known_active_product["slug"]

    with allure.step("Send GET /api/products/<S> with no Authorization header"):
        response = base_client.get(f"/api/products/{slug}")
        _assert_status(response, 200)
        _assert_json_content_type(response)

        payload = response.json()
        assert set(payload) == {"success", "data"}, (
            f"{_request_label(response)} returned payload keys {sorted(payload)}, "
            f'expected only "success" and "data"'
        )
        assert payload["success"] is True, (
            f"{_request_label(response)} returned success = {payload['success']!r}"
        )

        product = payload["data"]
        assert isinstance(product, dict), (
            f"{_request_label(response)} returned a non-object data field"
        )
        _assert_product_record(product)

        assert product["slug"] == slug, (
            f"{_request_label(response)} returned slug {product['slug']!r}, "
            f"expected {slug!r}"
        )
        assert product["description"] == known_active_product["description"], (
            f"{_request_label(response)} returned a truncated or altered description"
        )


@allure.id("PSLUG-002")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title(
    "The product detail is public — authentication is neither required nor inspected"
)
def test_product_detail_ignores_authentication_credentials(
    base_client: BaseClient,
    standard_user_client: UserClient,
    admin_user_client: UserClient,
    known_active_product: dict[str, Any],
):
    """GET /api/products/:slug serves the product identically whether the caller
    is anonymous or presents valid or garbage credentials: no Authorization
    header, a standard user’s access token, the admin’s access token, a malformed
    Bearer token, and the standard account’s Basic credentials all return HTTP 200
    with the same product data. The endpoint never rejects a request over its
    credentials (contrast the admin-only routes).

    Trace: FRD 11.2 (Auth Required: No); API doc “Public Endpoints”.

    Preconditions: an active product with a known slug S is available (setup:
    GET /api/products); standard-user and admin clients are authenticated; the
    standard account’s Basic credentials come from the environment.
    """
    standard_user = get_standard_user()
    slug = known_active_product["slug"]

    with allure.step(
        "Send GET /api/products/<S> with no Authorization header and record data as D"
    ):
        response = base_client.get(f"/api/products/{slug}")
        _assert_status(response, 200)
        payload = response.json()
        assert payload["success"] is True, (
            f"{_request_label(response)} returned success = {payload['success']!r}"
        )
        baseline = payload["data"]

    with allure.step(
        "Send GET /api/products/<S> with Authorization: Bearer <standard user access token>"
    ):
        response = base_client.get(
            f"/api/products/{slug}",
            headers={
                "Authorization": (
                    f"Bearer {standard_user_client.user_session.access_token}"
                )
            },
        )
        _assert_same_data(response, baseline)

    with allure.step(
        "Send GET /api/products/<S> with Authorization: Bearer <admin access token>"
    ):
        response = base_client.get(
            f"/api/products/{slug}",
            headers={
                "Authorization": f"Bearer {admin_user_client.user_session.access_token}"
            },
        )
        _assert_same_data(response, baseline)

    with allure.step("Send GET /api/products/<S> with Authorization: Bearer not.a.jwt"):
        response = base_client.get(
            f"/api/products/{slug}",
            headers={"Authorization": "Bearer not.a.jwt"},
        )
        _assert_same_data(response, baseline)

    with allure.step(
        "Send GET /api/products/<S> with Authorization: Basic "
        "<standard account credentials>"
    ):
        response = base_client.get(
            f"/api/products/{slug}",
            auth=(standard_user.username, standard_user.password),
        )
        _assert_same_data(response, baseline)


@allure.id("PSLUG-003")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title(
    "Slugs that name no active product are answered with the product-not-found error"
)
def test_unregistered_slug_returns_product_not_found(base_client: BaseClient):
    """A slug that no active product uses is refused with HTTP 404 and the
    documented JSON not-found contract naming the product; no product data is
    returned.

    Trace: FR-PROD-011 (invalid product slug -> not found), FR-ERR-004; API doc
    “Get Single Product” and HTTP status table (404).

    Preconditions: none (public endpoint; the slug below is a name no product can
    legitimately have).
    """
    with allure.step(
        "Send GET /api/products/no-such-product-xyz-12345 (a syntactically valid, "
        "unregistered slug) with no Authorization header"
    ):
        response = base_client.get("/api/products/no-such-product-xyz-12345")
        _assert_product_not_found(response)


@allure.id("PSLUG-004")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title(
    "Slug lookup is exact — case and separator variants of a real slug are not found"
)
def test_slug_lookup_is_exact(
    base_client: BaseClient,
    known_active_product: dict[str, Any],
):
    """The slug lookup is byte-exact and case-sensitive. Every catalog slug is
    lowercase kebab-case ASCII, so presenting the same slug in uppercase,
    capitalized, with URL-encoded spaces instead of hyphens, or with a leading
    encoded space matches no product. Each variant is answered by the slug
    endpoint itself with the JSON product-not-found error (not a routing-level
    error): the request reaches the product lookup and is rejected only because no
    product carries that slug.

    Trace: FR-PROD-011 (invalid product slug).

    Preconditions: an active product with a known lowercase kebab-case ASCII slug
    S is available (setup: GET /api/products).
    """
    slug = known_active_product["slug"]
    uppercase = slug.upper()
    capitalized = slug[:1].upper() + slug[1:]
    spaced = slug.replace("-", "%20")

    with allure.step(
        f"Send GET /api/products/{uppercase} (S in ALL UPPERCASE) with no "
        "Authorization header"
    ):
        _assert_product_not_found(base_client.get(f"/api/products/{uppercase}"))

    with allure.step(
        f"Send GET /api/products/{capitalized} (S with its first letter "
        "capitalized) with no Authorization header"
    ):
        _assert_product_not_found(base_client.get(f"/api/products/{capitalized}"))

    with allure.step(
        f"Send GET /api/products/{spaced} (S with every hyphen replaced by %20) "
        "with no Authorization header"
    ):
        _assert_product_not_found(base_client.get(f"/api/products/{spaced}"))

    with allure.step(
        f"Send GET /api/products/%20{slug} (one leading encoded space) with no "
        "Authorization header"
    ):
        _assert_product_not_found(base_client.get(f"/api/products/%20{slug}"))


@allure.id("PSLUG-005")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("A deactivated product is no longer served by slug")
def test_deactivated_product_is_not_served_by_slug(
    base_client: BaseClient,
    disposable_deactivated_product: DisposableProduct,
):
    """The detail endpoint serves only active products: a product that exists in
    the store but was deactivated by an admin is answered — by its still-known
    slug — exactly like a slug that was never registered: the JSON
    product-not-found error.

    Trace: FR-ADM-012 (inactive products not shown in the catalog), FR-ADM-016
    (public endpoints no longer list deactivated products).

    Preconditions: a disposable inactive product P exists with recorded id and
    slug SP; the admin client creates it, deactivates it, and removes it after the
    test.
    """
    slug = disposable_deactivated_product.slug

    with allure.step(f"Send GET /api/products/{slug} with no Authorization header"):
        _assert_product_not_found(base_client.get(f"/api/products/{slug}"))


@allure.id("PSLUG-006")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("The product detail ignores query parameters")
def test_product_detail_ignores_query_parameters(
    base_client: BaseClient,
    known_active_product: dict[str, Any],
):
    """GET /api/products/:slug returns the same product record regardless of the
    query string: pagination, filtering, sorting, and completely unknown
    parameters are accepted but have no effect — the exact same product data comes
    back every time. The detail endpoint exposes no parameter contract.

    Trace: API doc “Get Single Product” (no query parameters documented).

    Preconditions: an active product with a known slug S is available (setup:
    GET /api/products).
    """
    slug = known_active_product["slug"]

    with allure.step(
        f"Send GET /api/products/{slug} with no query parameters and record data as D"
    ):
        response = base_client.get(f"/api/products/{slug}")
        _assert_status(response, 200)
        payload = response.json()
        assert payload["success"] is True, (
            f"{_request_label(response)} returned success = {payload['success']!r}"
        )
        baseline = payload["data"]

    with allure.step(
        f"Send GET /api/products/{slug}?foo=bar&page=99&limit=1 (unknown and "
        "paging parameters)"
    ):
        response = base_client.get(
            f"/api/products/{slug}",
            params={"foo": "bar", "page": 99, "limit": 1},
        )
        _assert_same_data(response, baseline)

    with allure.step(
        f"Send GET /api/products/{slug}?name=Wireless&sortBy=price&direction=asc "
        "(parameters the admin product list accepts)"
    ):
        response = base_client.get(
            f"/api/products/{slug}",
            params={"name": "Wireless", "sortBy": "price", "direction": "asc"},
        )
        _assert_same_data(response, baseline)


@allure.id("PSLUG-007")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("Only GET matches the product detail route")
def test_only_get_matches_product_detail_route(
    base_client: BaseClient,
    known_active_product: dict[str, Any],
):
    """The product path serves the detail record only under GET. The same product
    path with a trailing slash or an extra path segment, and the path with PUT or
    POST, are answered by the router with HTTP 404 and a plain-text 404 Not Found
    body — not a JSON error envelope — and never return product data. PATCH and
    DELETE on the same path are claimed by the admin product-update and admin
    soft-delete routes (/api/products/:id), so unauthenticated they answer 401
    with the missing-authentication error rather than not-found — listed as
    corroboration that those verbs hit the admin routes, not the detail route.

    Trace: API doc HTTP status table (404, 401); FR-ERR-004.

    Preconditions: an active product with a known slug S is available (setup:
    GET /api/products).
    """
    slug = known_active_product["slug"]

    with allure.step(f"Send GET /api/products/{slug}/ (trailing slash)"):
        _assert_route_not_found(base_client.get(f"/api/products/{slug}/"))

    with allure.step(
        f"Send GET /api/products/{slug}/extra (an extra path segment after the slug)"
    ):
        _assert_route_not_found(base_client.get(f"/api/products/{slug}/extra"))

    with allure.step(f"Send PUT /api/products/{slug}"):
        _assert_route_not_found(base_client.put(f"/api/products/{slug}"))

    with allure.step(f"Send POST /api/products/{slug}"):
        _assert_route_not_found(base_client.post(f"/api/products/{slug}"))

    with allure.step(
        f"(corroboration) Send PATCH /api/products/{slug} with "
        '{"isActive": false} and no Authorization header'
    ):
        _assert_missing_authentication(
            base_client.patch(f"/api/products/{slug}", json={"isActive": False})
        )

    with allure.step(
        f"(corroboration) Send DELETE /api/products/{slug} with no Authorization header"
    ):
        _assert_missing_authentication(base_client.delete(f"/api/products/{slug}"))
