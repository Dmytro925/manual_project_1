import allure

from src.api import ProductsClient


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


@allure.id("PROD-001")
@allure.feature("Products")
@allure.severity(allure.severity_level.CRITICAL)
@allure.title("Fetching the product catalog returns the full active product list")
def test_catalog_returns_full_active_product_list(products_client: ProductsClient):
    """An unauthenticated GET /api/products returns the full active product
    catalog with the standard success envelope: HTTP 200, a non-empty data array
    whose length equals meta.total, every element a fully documented product item
    marked active, and unique product ids.

    Trace: FRD 11.2 (list all active products), FR-PROD-003; API doc
    "Get All Products".

    Preconditions: none (public endpoint, no authentication required).
    """
    with allure.step("Send GET /api/products with no Authorization header"):
        response = products_client.get_all()
        assert response.status_code == 200
        assert response.headers["Content-Type"].startswith("application/json")
        payload = response.json()
        assert payload["success"] is True

        data = payload["data"]
        assert isinstance(data, list) and data
        assert len(data) == payload["meta"]["total"]

        for product in data:
            _assert_product_contract(product)

        product_ids = [product["id"] for product in data]
        assert len(product_ids) == len(set(product_ids))
