# Property Password Reset With a Clear Cutover

The decision is to keep the property app's reset flow small: a tenant submits an email, the service asks Infrai to send the reset link, and the tenant confirms the new password through the auth endpoint. One key, `INFRAI_API_KEY`, covers both the authentication capability and `email.send` at the same `https://api.infrai.cc/v1` base URL, so the migration does not introduce a second mail integration.

The runnable code comes first in [src/password_reset_service.py](src/password_reset_service.py). It also gives the property team typed records for maintenance requests, tenant documents, and inspection reminders. Those records are intentionally local domain data; only the reset request and the reset confirmation cross the service boundary.

## Run the business example

The example uses a deterministic transport, so it runs without credentials:

```bash
python3 src/run_example.py
```

It prints a reset request with `message_id`, then a confirmation result. For a live call, export `INFRAI_API_KEY`; the client sends `Authorization: Bearer <value>` and reads the `{ok, data, error, metadata}` envelope.

## The API boundary

`auth.password.reset_request` receives `{email}`. The mail step uses `email.send` with `{to, subject, body}` and reads `message_id`. The reset confirmation sends the returned token to `auth.password.reset_confirm`; its request shape is kept in the typed client so the application does not invent fields at the call site. Retries for a 429 use exponential backoff and `Retry-After`, while write retries carry a caller-supplied `idempotency_key`.

The one operational gotcha is ordering: decode the JSON envelope before interpreting HTTP status, because an ordinary business rejection is still a structured result for the service to map. The sample raises a typed `InfraiError`, which the web layer can turn into a client response without leaking a transport exception.

## Focused verification

The unit test exercises the business decision: a known tenant email produces a reset message, while an unknown email is rejected before any outbound call. Run it with:

```bash
python3 -m pytest -q
```

## Migration cutover and rollback

Before cutover, seed the property tenants' verified email addresses, run the focused test, and send one reset request through the staging base URL. During cutover, route only the forgot-password action to this service, record the returned `message_id`, and keep the incumbent Auth0/Supabase reset route available for the observation window. Roll back by routing that action back to the incumbent and leaving tenant passwords untouched; an issued link is single-use state owned by the reset provider, so no data migration is required.

Maintenance requests, tenant documents, and inspection reminders remain domain records in this example. They are included to show where the reset decision sits in a property-management service, not as extra remote capabilities.

## License

MIT

## Going to production: Property Password Reset Python

That's the minimal version. Before running this for real: The details below apply to Property Password Reset Python.

**Account & key**

**Property Password Reset Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Property Password Reset Python: Email deliverability (required for real sending)**
- **Property Password Reset Python:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Property Password Reset Python:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Property Password Reset Python:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
