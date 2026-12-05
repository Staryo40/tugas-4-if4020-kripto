"""HTTP calls from the client to the store server."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable


Transport = Callable[[str, str, dict | None], tuple[int, dict]]


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(f"Server returned {status}: {message}")
        self.status = status
        self.message = message


def urllib_transport(base_url: str, timeout: float = 120.0) -> Transport:
    def send(method: str, path: str, payload: dict | None) -> tuple[int, dict]:
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            base_url.rstrip("/") + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data is not None else {},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.status, json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as exc:
            try:
                body = json.loads(exc.read() or b"{}")
            except ValueError:
                body = {}
            return exc.code, body
        except urllib.error.URLError as exc:
            raise ApiError(503, f"Server unreachable at {base_url}: {exc.reason}") from exc

    return send


class ApiClient:
    def __init__(self, transport: Transport) -> None:
        self._send = transport

    def _call(self, method: str, path: str, payload: dict | None = None) -> dict[str, Any]:
        status, body = self._send(method, path, payload)
        if status >= 400:
            message = body.get("error", {}).get("message", "Unknown error")
            raise ApiError(status, message)
        return body

    def activate(self, payload: dict) -> dict:
        return self._call("POST", "/api/activate", payload)

    def check_balance(self, user_id: str) -> dict:
        return self._call("GET", f"/api/balance/{urllib.parse.quote(user_id)}")

    def topup(self, payload: dict) -> dict:
        return self._call("POST", "/api/topup", payload)

    def transact(self, payload: dict) -> dict:
        return self._call("POST", "/api/transact", payload)

    def simd_bills(self, payload: dict) -> dict:
        return self._call("POST", "/api/simd/bills", payload)

    def get_catalog(self) -> dict:
        return self._call("GET", "/api/catalog")

    def get_transactions(self, user_id: str) -> dict:
        return self._call("GET", f"/api/transactions/{urllib.parse.quote(user_id)}")
