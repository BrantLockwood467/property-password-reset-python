import pytest

from src.password_reset_service import InfraiClient, PropertyPasswordReset


def transport(method, path, body, idempotency_key):
    return 200, {"ok": True, "data": {"token": "token-1", "message_id": "message-1"}, "error": None, "metadata": {}}, {}


def test_registered_tenant_gets_reset_message_and_unknown_tenant_is_rejected():
    service = PropertyPasswordReset(InfraiClient(transport=transport), {"tenant@example.com"})
    assert service.forgot_password("tenant@example.com")["data"]["message_id"] == "message-1"
    with pytest.raises(ValueError, match="not registered"):
        service.forgot_password("unknown@example.com")


def test_confirm_reset_uses_contract_field_names():
    calls = []

    def confirm_transport(method, path, body, idempotency_key):
        calls.append((method, path, body, idempotency_key))
        return 200, {"ok": True, "data": {}, "error": None, "metadata": {}}, {}

    client = InfraiClient(transport=confirm_transport)
    client.confirm_reset("tenant@example.com", "code-1", "new-password", "confirm-1")

    assert calls == [
        (
            "POST",
            "/v1/auth/password/reset_confirm",
            {"email": "tenant@example.com", "code": "code-1", "new_password": "new-password"},
            "confirm-1",
        )
    ]
