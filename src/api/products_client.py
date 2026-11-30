from typing import Any

from requests import Response

from src.api.base_client import ApiClient


class ProductsClient(ApiClient):
    """Client for products API endpoints."""

    def get_all(self, **kwargs: Any) -> Response:  # noqa: ANN401
        """Get all products."""
        return self.get("/api/products", **kwargs)

    def get_product_by_name(self, product_name: str) -> Response:
        """Get a product by its name."""
        return self.get(f"/api/products/{product_name}")

    def create_product(
        self,
        *,
        name: str,
        price: float,
        stock: int,
    ) -> Response:
        """Create an active product as an administrator."""
        return self.post(
            "/api/products",
            json={
                "name": name,
                "price": price,
                "stock": stock,
                "isActive": True,
            },
        )

    def update_product(self, product_id: int, **fields: Any) -> Response:  # noqa: ANN401
        """Update a product as an administrator."""
        return self.patch(f"/api/products/{product_id}", json=fields)

    def bulk_delete_products(self, product_ids: list[int]) -> Response:
        """Permanently delete products as an administrator."""
        return self.post(
            "/api/admin/products/bulk-delete",
            json={"ids": product_ids},
        )
