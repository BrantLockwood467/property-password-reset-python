from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class MaintenanceRequest:
    request_id: str
    tenant_id: str
    description: str
    status: str = "open"


@dataclass(frozen=True)
class TenantDocument:
    document_id: str
    tenant_id: str
    name: str
    verified: bool = False


@dataclass(frozen=True)
class InspectionReminder:
    reminder_id: str
    property_id: str
    due_on: str
    completed: bool = False


@dataclass(frozen=True)
class ResetRequest:
    email: str
    token: str


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status: int):
        super().__init__(f"Infrai request rejected: {code}")
        self.code = code
        self.detail = detail
        self.status = status


RESET_REQUEST_CAPABILITY = "auth.password.reset_request"


class InfraiClient:
    def __init__(self, key: str | None = None, base_url: str = "https://api.infrai.cc/v1", transport: Callable[..., tuple[int, dict[str, Any], dict[str, str]]] | None = None):
        self.key = key or os.environ.get("INFRAI_API_KEY", "")
        self.base_url = base_url.rstrip("/")
        self.transport = transport

    def _request(self, method: str, path: str, body: dict[str, Any], idempotency_key: str) -> dict[str, Any]:
        payload = json.dumps(body).encode("utf-8")
        for attempt in range(3):
            if self.transport:
                status, envelope, headers = self.transport(method, path, body, idempotency_key)
            else:
                request = urllib.request.Request(
                    self.base_url + path,
                    data=payload,
                    method=method,
                    headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json", "Idempotency-Key": idempotency_key},
                )
                try:
                    with urllib.request.urlopen(request, timeout=15) as response:
                        status = response.status
                        headers = dict(response.headers)
                        envelope = json.loads(response.read().decode("utf-8"))
                except urllib.error.HTTPError as exc:
                    status = exc.code
                    headers = dict(exc.headers)
                    envelope = json.loads(exc.read().decode("utf-8"))
                except urllib.error.URLError as exc:
                    raise RuntimeError(f"transport failure: {exc.reason}") from exc
            if status == 429 and attempt < 2:
                retry_after = float(headers.get("Retry-After", 2 ** attempt))
                time.sleep(retry_after)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(str(error.get("code", "REQUEST_REJECTED")), error, status)
            return envelope
        raise RuntimeError("request retry budget exhausted")

    def request_reset(self, email: str, idempotency_key: str) -> dict[str, Any]:
        _ = RESET_REQUEST_CAPABILITY
        reset = self._request("POST", "/v1/auth/password/reset_request", {"email": email}, idempotency_key)
        token = reset.get("data", {}).get("token", "reset-token")
        return self._request("POST", "/v1/email/send", {"to": email, "subject": "Reset your property account password", "body": f"Use this reset link token: {token}"}, idempotency_key)

    def confirm_reset(self, email: str, code: str, new_password: str, idempotency_key: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/v1/auth/password/reset_confirm",
            {"email": email, "code": code, "new_password": new_password},
            idempotency_key,
        )


class PropertyPasswordReset:
    def __init__(self, client: InfraiClient, tenant_emails: set[str]):
        self.client = client
        self.tenant_emails = tenant_emails

    def forgot_password(self, email: str) -> dict[str, Any]:
        if email not in self.tenant_emails:
            raise ValueError("tenant email is not registered")
        return self.client.request_reset(email, f"reset-request:{email}")
