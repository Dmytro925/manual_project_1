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
    """Assert the JSON product-not-found contract for an unknown id."""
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
        f"{_request_label(response)} returned a data key for an unknown id"
    )


def _assert_unmatched_route_not_found(response: Response) -> None:
    """Assert the JSON not-found envelope for an unmatched by-id route."""
    _assert_status(response, 404)
    _assert_json_content_type(response)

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
        f"{_request_label(response)} returned a product record for an unmatched route"
    )


def _assert_invalid_product_id(
    response: Response, expected_message: str | None = "Invalid product ID"
) -> None:
    """Assert the JSON invalid-product-id validation contract."""
    _assert_status(response, 400)
    _assert_json_content_type(response)

    payload = response.json()
    assert payload["success"] is False, (
        f"{_request_label(response)} returned success = {payload['success']!r}"
    )
    assert payload["error"]["code"] == "VALIDATION_ERROR", (
        f"{_request_label(response)} returned error.code = {payload['error']['code']!r}"
    )
    message = payload["error"]["message"]
    assert isinstance(message, str) and message, (
        f"{_request_label(response)} returned error.message = {message!r}"
    )
    if expected_message is not None:
        assert message == expected_message, (
            f"{_request_label(response)} returned error.message = {message!r}, "
            f"expected {expected_message!r}"
        )
    assert "data" not in payload, (
        f"{_request_label(response)} returned a data key for an invalid id"
    )


@allure.id("PID-001")
@allure.feature("Products")
@allure.severity(allure.severity_level.CRITICAL)
@allure.title("Fetching an active product by id returns its complete product record")
def test_active_product_by_id_returns_complete_record(
    base_client: BaseClient,
    known_active_product: dict[str, Any],
):
    """The public product detail-by-id endpoint serves an active product under its
    numeric id: HTTP 200 with a single-resource success envelope (a data object, no
    meta) and the full product record — every documented field present, the
    description in full (not truncated), and id echoing the requested id. This is
    the “check product availability” read the API doc advertises: stock and
    isActive come back in the record.

    Trace: FR-PROD-009 (complete product information), FRD 11.2 (get product by
    ID); API doc “Get Product by ID” and “Check Product Availability”.

    Preconditions: an active product with a known id N is available (setup:
    GET /api/products).
    """
    product_id = known_active_product["id"]

    with allure.step(
        f"Send GET /api/products/id/{product_id} with no Authorization header"
    ):
        response = base_client.get(f"/api/products/id/{product_id}")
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

        assert product["id"] == product_id, (
            f"{_request_label(response)} returned id {product['id']!r}, "
            f"expected {product_id!r}"
        )
        assert product["description"] == known_active_product["description"], (
            f"{_request_label(response)} returned a truncated or altered description"
        )


@allure.id("PID-002")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title(
    "The by-id product detail is public — authentication is neither required nor "
    "inspected"
)
def test_product_detail_by_id_ignores_authentication_credentials(
    base_client: BaseClient,
    standard_user_client: UserClient,
    admin_user_client: UserClient,
    known_active_product: dict[str, Any],
):
    """GET /api/products/id/:id serves the product identically whether the caller
    is anonymous or presents valid or garbage credentials: no Authorization
    header, a standard user’s access token, the admin’s access token, a malformed
    Bearer token, and the standard account’s Basic credentials all return HTTP 200
    with the same product data. The endpoint never rejects a request over its
    credentials (contrast the admin-only routes).

    Trace: FRD 11.2 (Auth Required: No); API doc “Public Endpoints”.

    Preconditions: an active product with a known id N is available (setup:
    GET /api/products); standard-user and admin clients are authenticated; the
    standard account’s Basic credentials come from the environment.
    """
    standard_user = get_standard_user()
    product_id = known_active_product["id"]

    with allure.step(
        f"Send GET /api/products/id/{product_id} with no Authorization header and "
        "record data as D"
    ):
        response = base_client.get(f"/api/products/id/{product_id}")
        _assert_status(response, 200)
        payload = response.json()
        assert payload["success"] is True, (
            f"{_request_label(response)} returned success = {payload['success']!r}"
        )
        baseline = payload["data"]

    with allure.step(
        f"Send GET /api/products/id/{product_id} with Authorization: Bearer "
        "<standard user access token>"
    ):
        response = base_client.get(
            f"/api/products/id/{product_id}",
            headers={
                "Authorization": (
                    f"Bearer {standard_user_client.user_session.access_token}"
                )
            },
        )
        _assert_same_data(response, baseline)

    with allure.step(
        f"Send GET /api/products/id/{product_id} with Authorization: Bearer "
        "<admin access token>"
    ):
        response = base_client.get(
            f"/api/products/id/{product_id}",
            headers={
                "Authorization": f"Bearer {admin_user_client.user_session.access_token}"
            },
        )
        _assert_same_data(response, baseline)

    with allure.step(
        f"Send GET /api/products/id/{product_id} with Authorization: Bearer not.a.jwt"
    ):
        response = base_client.get(
            f"/api/products/id/{product_id}",
            headers={"Authorization": "Bearer not.a.jwt"},
        )
        _assert_same_data(response, baseline)

    with allure.step(
        f"Send GET /api/products/id/{product_id} with Authorization: Basic "
        "<standard account credentials>"
    ):
        response = base_client.get(
            f"/api/products/id/{product_id}",
            auth=(standard_user.username, standard_user.password),
        )
        _assert_same_data(response, baseline)


@allure.id("PID-003")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("Ids of no active product are answered with the product-not-found error")
def test_unregistered_id_returns_product_not_found(base_client: BaseClient):
    """A positive-integer id that no active product carries — one far above the current id range,
    and one the store never had (or no longer has) — is refused with HTTP 404
    and the documented JSON not-found contract naming the product;
    no product data is returned.

    Trace: FR-PROD-011 (invalid product identifier → not found, by analogy with the slug route),
    FR-ERR-004; API doc “Get Product by ID” and HTTP status table (404).

    Preconditions: None (public endpoint; no product currently uses either id below).
    """
    with allure.step(
        "Send GET /api/products/id/999999999 (far beyond the current id range) with no Authorization header"
    ):
        response = base_client.get("/api/products/id/999999999")
        _assert_product_not_found(response)

    with allure.step(
        "Send GET /api/products/id/1 (a small id, as in the API doc example)"
    ):
        response = base_client.get("/api/products/id/1")
        _assert_product_not_found(response)


@allure.id("PID-004")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title(
    "Id values with no leading digit, zero, and negatives are rejected by id validation"
)
def test_invalid_product_id_returns_validation_error(base_client: BaseClient):
    """The by-id route validates the :id segment before lookup: a segment that
    starts with no digit at all (abc, null, Infinity, NaN, whitespace only), as
    well as the numeric values zero and negative integers, never reaches the
    product lookup — each is refused with HTTP 400 and the JSON invalid-id error.

    Trace: FR-ERR-001 (validation error response); API doc error codes table
    (VALIDATION_ERROR).

    Preconditions: None (public endpoint; every segment below names no product
    regardless).
    """
    with allure.step("Send GET /api/products/id/abc"):
        _assert_invalid_product_id(base_client.get("/api/products/id/abc"))

    with allure.step("Send GET /api/products/id/null"):
        _assert_invalid_product_id(base_client.get("/api/products/id/null"))

    with allure.step("Send GET /api/products/id/Infinity"):
        _assert_invalid_product_id(base_client.get("/api/products/id/Infinity"))

    with allure.step("Send GET /api/products/id/NaN"):
        _assert_invalid_product_id(base_client.get("/api/products/id/NaN"))

    with allure.step("Send GET /api/products/id/%20%20 (whitespace-only segment)"):
        _assert_invalid_product_id(base_client.get("/api/products/id/%20%20"))

    with allure.step("Send GET /api/products/id/0"):
        _assert_invalid_product_id(base_client.get("/api/products/id/0"))

    with allure.step("Send GET /api/products/id/-1"):
        _assert_invalid_product_id(base_client.get("/api/products/id/-1"))


@allure.id("PID-005")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title(
    "Id segments with junk suffixes, decimals, or sign decoration are refused, not "
    "resolved to the product"
)
@allure.issue(
    "https://github.com/Dmytro925/manual_project_1/issues/57",
    "BUG #57: by-id detail accepts decorated id segments",
)
def test_decorated_product_id_does_not_resolve_product(
    base_client: BaseClient,
    known_active_product: dict[str, Any],
):
    """The :id segment of GET /api/products/id/:id is an exact positive-integer id:
    a real product id decorated with a letter suffix, a decimal fraction, a leading
    zero, a leading plus, or surrounding whitespace does not resolve to that
    product — each such variant is refused with the JSON validation error and never
    returns the product record.

    Trace: API doc “Get Product by ID” (the documented contract is an exact
    positive-integer id).

    Preconditions: an active product with a known id N is available (setup:
    GET /api/products).
    """
    product_id = known_active_product["id"]

    with allure.step(
        f"Send GET /api/products/id/{product_id} (the exact id — baseline proving "
        f"{product_id} is a live active product)"
    ):
        response = base_client.get(f"/api/products/id/{product_id}")
        _assert_status(response, 200)
        payload = response.json()
        assert payload["success"] is True, (
            f"{_request_label(response)} returned success = {payload['success']!r}"
        )
        assert payload["data"]["id"] == product_id, (
            f"{_request_label(response)} returned id {payload['data']['id']!r}, "
            f"expected {product_id!r}"
        )

    with allure.step(f"Send GET /api/products/id/{product_id}abc (letter suffix)"):
        _assert_invalid_product_id(
            base_client.get(f"/api/products/id/{product_id}abc"),
            expected_message=None,
        )

    with allure.step(
        f"Send GET /api/products/id/{product_id}.5 (decimal fraction suffix)"
    ):
        _assert_invalid_product_id(
            base_client.get(f"/api/products/id/{product_id}.5"),
            expected_message=None,
        )

    with allure.step(f"Send GET /api/products/id/0{product_id} (leading zero)"):
        _assert_invalid_product_id(
            base_client.get(f"/api/products/id/0{product_id}"),
            expected_message=None,
        )

    with allure.step(f"Send GET /api/products/id/+{product_id} (leading plus sign)"):
        _assert_invalid_product_id(
            base_client.get(f"/api/products/id/+{product_id}"),
            expected_message=None,
        )

    with allure.step(
        f"Send GET /api/products/id/{product_id}%20 (trailing encoded space)"
    ):
        _assert_invalid_product_id(
            base_client.get(f"/api/products/id/{product_id}%20"),
            expected_message=None,
        )

    with allure.step(
        f"Send GET /api/products/id/%20{product_id} (leading encoded space)"
    ):
        _assert_invalid_product_id(
            base_client.get(f"/api/products/id/%20{product_id}"),
            expected_message=None,
        )


@allure.id("PID-006")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("A deactivated product is no longer served by id")
def test_deactivated_product_is_not_served_by_id(
    base_client: BaseClient,
    disposable_deactivated_product: DisposableProduct,
):
    """The by-id detail endpoint serves only active products:
    a product that exists in the store but was deactivated by an admin is answered —
    by its still-known id — exactly like an id that never existed:
    the JSON product-not-found error.

    Trace: FR-ADM-012 (inactive products not shown in the catalog),
    FR-ADM-016 (public endpoints no longer serve deactivated products).

    Preconditions: A disposable inactive product P exists with recorded id IP,
    built as admin: login as admin_user with the date-based password $Admin<DDMMYYYY
    of the current date> (POST /api/auth/login);
    POST /api/products with a unique name ({name: "<unique>", price, stock, isActive: true}) →
    HTTP 201, data carries exactly id and slug — record the id as IP;
    then PATCH /api/products/<IP> with {isActive: false} → HTTP 200, data.updated = true.

    Cleanup: remove P with POST /api/admin/products/bulk-delete {ids: [<IP>]}.
    """
    product_id = disposable_deactivated_product.id

    with allure.step("Send GET /api/products/id/<IP> with no Authorization header"):
        response = base_client.get(f"/api/products/id/{product_id}")
        _assert_product_not_found(response)


@allure.id("PID-007")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("The by-id product detail ignores query parameters")
def test_product_detail_by_id_ignores_query_parameters(
    base_client: BaseClient,
    known_active_product: dict[str, Any],
):
    """GET /api/products/id/:id returns the same product record regardless of the
    query string: pagination, filtering, sorting, an isActive override, and
    completely unknown parameters are accepted but have no effect — the exact same
    product data comes back every time. The endpoint exposes no parameter contract.

    Trace: API doc “Get Product by ID” (no query parameters documented).

    Preconditions: an active product with a known id N is available (setup:
    GET /api/products).
    """
    product_id = known_active_product["id"]

    with allure.step(
        f"Send GET /api/products/id/{product_id} with no query parameters and "
        "record data as D"
    ):
        response = base_client.get(f"/api/products/id/{product_id}")
        _assert_status(response, 200)
        payload = response.json()
        assert payload["success"] is True, (
            f"{_request_label(response)} returned success = {payload['success']!r}"
        )
        baseline = payload["data"]

    with allure.step(
        f"Send GET /api/products/id/{product_id}?foo=bar&page=99&limit=1 "
        "(unknown and paging parameters)"
    ):
        response = base_client.get(
            f"/api/products/id/{product_id}",
            params={"foo": "bar", "page": 99, "limit": 1},
        )
        _assert_same_data(response, baseline)

    with allure.step(
        f"Send GET /api/products/id/{product_id}?name=Wireless&sortBy=price&"
        "direction=asc (parameters the admin product list accepts)"
    ):
        response = base_client.get(
            f"/api/products/id/{product_id}",
            params={"name": "Wireless", "sortBy": "price", "direction": "asc"},
        )
        _assert_same_data(response, baseline)

    with allure.step(f"Send GET /api/products/id/{product_id}?isActive=false"):
        response = base_client.get(
            f"/api/products/id/{product_id}",
            params={"isActive": "false"},
        )
        _assert_same_data(response, baseline)


@allure.id("PID-008")
@allure.feature("Products")
@allure.severity(allure.severity_level.NORMAL)
@allure.title("Only GET /api/products/id/<id> matches the by-id route")
@allure.issue(
    "https://github.com/Dmytro925/manual_project_1/issues/58",
    "BUG #58: unmatched by-id routes return plain-text 404",
)
def test_only_get_matches_product_detail_by_id_route(
    base_client: BaseClient,
    known_active_product: dict[str, Any],
):
    """The by-id path serves the product only under GET with exactly the two path
    segments after /api: the path with no id (bare /api/products/id, with or
    without trailing slash), a double slash before the id, a trailing slash after
    the id, an extra path segment, and the full path with PUT, POST, PATCH, or
    DELETE are each answered with HTTP 404 carrying the documented JSON error
    envelope, and never return a product record. Unlike PATCH/DELETE
    /api/products/<segment>, which reach the admin routes and answer 401, the
    three-segment by-id path is not shadowed by any admin route: verbs there
    answer 404, not 401.

    Trace: API doc HTTP status table (404); FR-ERR-004.

    Preconditions: an active product with a known id N is available (setup:
    GET /api/products).
    """
    product_id = known_active_product["id"]

    with allure.step("Send GET /api/products/id (no id segment)"):
        _assert_unmatched_route_not_found(base_client.get("/api/products/id"))

    with allure.step("Send GET /api/products/id/ (bare path with trailing slash)"):
        _assert_unmatched_route_not_found(base_client.get("/api/products/id/"))

    with allure.step(
        f"Send GET /api/products/id//{product_id} (double slash before the id)"
    ):
        _assert_unmatched_route_not_found(
            base_client.get(f"/api/products/id//{product_id}")
        )

    with allure.step(
        f"Send GET /api/products/id/{product_id}/ (trailing slash after the id)"
    ):
        _assert_unmatched_route_not_found(
            base_client.get(f"/api/products/id/{product_id}/")
        )

    with allure.step(
        f"Send GET /api/products/id/{product_id}/extra (an extra path segment "
        "after the id)"
    ):
        _assert_unmatched_route_not_found(
            base_client.get(f"/api/products/id/{product_id}/extra")
        )

    with allure.step(
        f"Send PUT /api/products/id/{product_id} with an empty JSON body and no "
        "Authorization header"
    ):
        _assert_unmatched_route_not_found(
            base_client.put(f"/api/products/id/{product_id}", json={})
        )

    with allure.step(
        "Send POST /api/products/id with an empty body and no Authorization header"
    ):
        _assert_unmatched_route_not_found(base_client.post("/api/products/id"))

    with allure.step(
        f"Send PATCH /api/products/id/{product_id} with "
        '{"isActive": false} and no Authorization header'
    ):
        _assert_unmatched_route_not_found(
            base_client.patch(
                f"/api/products/id/{product_id}",
                json={"isActive": False},
            )
        )

    with allure.step(
        f"Send DELETE /api/products/id/{product_id} with no Authorization header"
    ):
        _assert_unmatched_route_not_found(
            base_client.delete(f"/api/products/id/{product_id}")
        )
