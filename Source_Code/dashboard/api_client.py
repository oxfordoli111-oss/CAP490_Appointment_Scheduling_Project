"""Small client the dashboard uses to call the API (the dashboard never opens the database)."""
from __future__ import annotations

import requests

import config


class ApiError(Exception):
    pass


class Api:
    def __init__(self, base_url: str | None = None, token: str | None = None, timeout: float = 30):
        self.base, self.token, self.timeout = (base_url or config.API_BASE_URL).rstrip("/"), token, timeout

    def _call(self, method: str, path: str, **kw):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            r = requests.request(method, self.base + path, headers=headers, timeout=self.timeout, **kw)
        except requests.ConnectionError:
            raise ApiError(f"Cannot reach the API at {self.base}. Start it with:  uvicorn backend.main:app --reload")
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail")
            except ValueError:
                detail = r.text
            raise ApiError(f"{r.status_code}: {detail}")
        return r.json()

    def get(self, path: str, **params):
        return self._call("GET", path, params={k: v for k, v in params.items() if v is not None})

    def post(self, path: str, json: dict | None = None, **params):
        return self._call("POST", path, json=json or {}, params={k: v for k, v in params.items() if v is not None})

    def login(self, username: str, password: str) -> dict:
        data = self.post("/auth/login", {"username": username, "password": password})
        self.token = data["access_token"]
        return data["user"]
