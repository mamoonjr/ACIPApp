"""Optional ACIP API authentication with local standalone fallback."""

from __future__ import annotations

import os
from typing import Any

import requests

API_BASE = os.getenv("ACIP_API_URL", "http://localhost:8002/api/v1").rstrip("/")
TOKEN_KEY = "acip_access_token"
LOCAL_MODE_KEY = "assistant_local_mode"


def api_reachable(timeout: float = 3.0) -> bool:
    try:
        response = requests.get(f"{API_BASE}/health", timeout=timeout)
        return response.status_code == 200
    except requests.RequestException:
        return False


def api_login(username: str, password: str, timeout: float = 30.0) -> str:
    response = requests.post(
        f"{API_BASE}/auth/login",
        json={"username": username, "password": password},
        timeout=timeout,
    )
    response.raise_for_status()
    body = response.json()
    return str(body.get("data", body)["access_token"])


def get_token(session_state: Any) -> str | None:
    if session_state.get(LOCAL_MODE_KEY, True):
        return None
    return session_state.get(TOKEN_KEY)


def auth_headers(session_state: Any) -> dict[str, str]:
    token = get_token(session_state)
    if not token:
        return {}
    return {"Authorization": f"Bearer {token}"}
