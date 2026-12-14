import base64
import json
from typing import Any

import jwt
import requests


class TraccarError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class TraccarClient:
    def __init__(
        self,
        base_url: str,
        email: str,
        password: str,
        public_url: str,
        timeout: int = 20,
    ):
        self.base_url = base_url.rstrip("/")
        self.email = email
        self.password = password
        self.public_url = public_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.logged_in = False

    def login(self) -> None:
        self.session.cookies.clear()
        try:
            response = self.session.post(
                f"{self.base_url}/api/session",
                data={"email": self.email, "password": self.password},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise TraccarError(f"Traccar connection failed: {exc}", 502) from exc
        if response.status_code == 401:
            raise TraccarError(
                "Traccar login failed: check TRACCAR_EMAIL/TRACCAR_PASSWORD", 401
            )
        if response.status_code >= 400:
            raise TraccarError(
                f"Traccar login failed: HTTP {response.status_code}",
                response.status_code,
            )
        self.logged_in = True

    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        if not self.logged_in:
            self.login()
        try:
            response = self.session.request(
                method, f"{self.base_url}{path}", timeout=self.timeout, **kwargs
            )
            if response.status_code == 401:
                self.login()
                response = self.session.request(
                    method, f"{self.base_url}{path}", timeout=self.timeout, **kwargs
                )
        except requests.RequestException as exc:
            raise TraccarError(f"Traccar request failed: {exc}", 502) from exc
        return response

    def devices(self) -> list[dict[str, Any]]:
        response = self._request("GET", "/api/devices")
        if response.status_code >= 400:
            raise TraccarError(
                f"Traccar devices error: HTTP {response.status_code}",
                response.status_code,
            )
        data = response.json()
        if not isinstance(data, list):
            raise TraccarError("Traccar devices response is not a list")
        return data

    def positions(self, device_id: int) -> list[dict[str, Any]]:
        response = self._request(
            "GET", "/api/positions", params={"deviceId": int(device_id)}
        )
        if response.status_code >= 400:
            raise TraccarError(
                f"Traccar positions error: HTTP {response.status_code}",
                response.status_code,
            )
        data = response.json()
        if not isinstance(data, list):
            raise TraccarError("Traccar positions response is not a list")
        return data

    def share_device(self, device_id: int, expiration: str) -> str:
        response = self._request(
            "POST",
            "/api/share/device",
            data={"deviceId": int(device_id), "expiration": expiration},
        )
        if response.status_code == 409:
            raise TraccarError(
                "Traccar already has an active share for this device. "
                "Revoke/clean it in Traccar first, then retry.",
                409,
            )
        if response.status_code >= 400:
            raise TraccarError(
                f"Traccar share error: HTTP {response.status_code}: {response.text[:300]}",
                response.status_code,
            )
        token = response.text.strip()
        if not token:
            raise TraccarError("Traccar returned an empty share token")
        return token

    def get_share(self, device_id: int) -> dict[str, Any] | None:
        response = self._request(
            "GET", "/api/share/device", params={"deviceId": int(device_id)}
        )
        if response.status_code in (204, 404):
            return None
        if response.status_code >= 400:
            raise TraccarError(
                f"Traccar share lookup error: HTTP {response.status_code}",
                response.status_code,
            )
        try:
            data = response.json()
        except ValueError:
            return None
        if not isinstance(data, dict) or not data.get("token"):
            return None
        return data

    def delete_user(self, user_id: int) -> bool:
        response = self._request("DELETE", f"/api/users/{int(user_id)}")
        if response.status_code == 404:
            return False
        if response.status_code >= 400:
            raise TraccarError(
                f"Traccar delete user error: HTTP {response.status_code}",
                response.status_code,
            )
        return True

    def user_exists(self, user_id: int) -> bool:
        response = self._request("GET", f"/api/users/{int(user_id)}")
        if response.status_code == 404:
            return False
        if response.status_code >= 400:
            raise TraccarError(
                f"Traccar user error: HTTP {response.status_code}",
                response.status_code,
            )
        return True

    @staticmethod
    def decode_token(token: str) -> dict[str, Any]:
        try:
            return jwt.decode(token, options={"verify_signature": False})
        except Exception:
            pass
        try:
            padded = token + "=" * ((4 - len(token) % 4) % 4)
            raw = base64.urlsafe_b64decode(padded)
        except Exception:
            return {}
        for index, byte in enumerate(raw):
            if byte != ord("{"):
                continue
            try:
                payload = json.loads(raw[index:].decode("utf-8"))
            except Exception:
                continue
            if isinstance(payload, dict):
                return payload
        return {}

    def token_user_id(self, token: str) -> int | None:
        payload = self.decode_token(token)
        for key in ("sub", "userId", "user", "id", "u"):
            value = payload.get(key)
            if value is None:
                continue
            try:
                return int(value)
            except (TypeError, ValueError):
                continue
        return None

    def public_link(self, token: str) -> str:
        base = self.public_url or self.base_url
        return f"{base}/?token={token}"
