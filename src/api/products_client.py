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
        name: str,
        price: float,
        stock: int,
        is_active: bool,
    ) -> dict[str, Any]:
        """Create a product as an administrator and return the parsed payload."""
        response = self.post(
            "/api/products",
            json={
                "name": name,
                "price": price,
                "stock": stock,
                "isActive": is_active,
            },
        )
        response.raise_for_status()
        return response.json()

    def update_product(
        self,
        product_id: int,
        name: str,
        price: float,
        stock: int,
        is_active: bool,
    ) -> dict[str, Any]:
        """Update a product as an administrator and return the parsed payload."""
        response = self.patch(
            f"/api/products/{product_id}",
            json={
                "name": name,
                "price": price,
                "stock": stock,
                "isActive": is_active,
            },
        )
        response.raise_for_status()
        return response.json()

    def bulk_delete_products(self, product_ids: list[int]) -> dict[str, Any]:
        """Permanently delete products as an administrator and return the payload."""
        response = self.post(
            "/api/admin/products/bulk-delete",
            json={"ids": product_ids},
        )
        response.raise_for_status()
        return response.json()
