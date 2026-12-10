from typing import Any

from src.api.base_client import BaseClient


class ProductsClient(BaseClient):
    """Client for products API endpoints."""

    def get_products(self) -> dict[str, Any]:
        """Return the public product catalog payload."""
        response = self.get("/api/products")
        response.raise_for_status()
        return response.json()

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
