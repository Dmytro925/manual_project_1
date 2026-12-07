from src.api.base_client import BaseClient
from src.api.user_client import UserClient, UserSession


class AuthClient(BaseClient):
    """Client for authentication API endpoints."""

    def login(self, username: str, password: str) -> UserClient:
        """Authenticate a user and return an authenticated API client."""
        response = self.post(
            "/api/auth/login",
            json={"username": username, "password": password},
        )
        response.raise_for_status()

        data = response.json()["data"]
        user_session = UserSession(
            user=data["user"],
            access_token=data["accessToken"],
        )

        return UserClient(
            user_session=user_session,
            base_url=self.base_url,
            session=self.session,
        )

    def signup(self, email: str, phone: str, password: str) -> UserClient:
        """Create a standard account and return an authenticated API client."""
        response = self.post(
            "/api/auth/signup",
            json={"email": email, "phone": phone, "password": password},
        )
        response.raise_for_status()

        data = response.json()["data"]
        user_session = UserSession(
            user=data["user"],
            access_token=data["accessToken"],
        )

        return UserClient(
            user_session=user_session,
            base_url=self.base_url,
            session=self.session,
        )
