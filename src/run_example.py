from password_reset_service import InfraiClient, PropertyPasswordReset


def local_transport(method, path, body, idempotency_key):
    if path.endswith("reset_request"):
        return 200, {"ok": True, "data": {"token": "demo-token"}, "error": None, "metadata": {}}, {}
    return 200, {"ok": True, "data": {"message_id": "demo-message"}, "error": None, "metadata": {}}, {}


def main() -> None:
    service = PropertyPasswordReset(InfraiClient(transport=local_transport), {"tenant@example.com"})
    result = service.forgot_password("tenant@example.com")
    print(result["data"]["message_id"])


if __name__ == "__main__":
    main()
