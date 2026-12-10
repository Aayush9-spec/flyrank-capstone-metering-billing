# Evidence and Verification

## 1. Automated Test Results

Command:

```bash
.venv/bin/python -m pytest -q tests/
```

Result:

- 15 tests passed.
- 0 test failures.
- 2 dependency deprecation warnings.
- Test execution completed successfully.

## 2. Database and Migration

- Database: PostgreSQL 17.
- Database connection verified successfully.
- Latest Alembic revision: `698eeb1098db (head)`.
- Docker Compose configuration validated successfully.

## 3. API Health

Previously verified locally:

- `GET /health` returned HTTP 200.
- Database status reported as connected.
- `GET /docs` returned HTTP 200.

## 4. Usage Metering and Idempotency

- A usage request was recorded successfully.
- Repeating the same request with the same tenant and idempotency key returned the existing event.
- The repeated request returned `created: false`.
- The event was not recorded a second time.

## 5. Quota Enforcement

- A request reaching exactly 100,000 AI tokens was accepted.
- An additional token was rejected with HTTP 429.
- API call quota enforcement is covered by automated tests.

## 6. Token Cost Calculation

Verified pricing:

| Token category | Rate per million |
|---|---:|
| Normal input | ₹10 |
| Cached input | ₹2 |
| Output | ₹40 |
| Reasoning | ₹40 |

A mixed usage example was calculated as 3 paise (₹0.03).

Cached input tokens are treated as a subset of input tokens, and reasoning tokens are charged at the output-token rate.

## 7. Payment Webhook Verification

Automated tests verify:

- Invalid webhook signatures are rejected.
- Valid signed webhook events can activate a subscription when the corresponding checkout order exists.
- Duplicate provider event IDs are not processed twice.
- An unknown checkout order cannot activate a subscription.
- A previously paid order cannot grant the subscription again.

These are local signed-payload tests, not a live Razorpay payment test.

## 8. Known Verification Limitations

- Live Razorpay checkout has not been tested because valid Razorpay test credentials have not been configured.
- No production payment has been processed.
- No public production deployment has been completed.
- Automatic recurring subscription renewal is not implemented.
- LLM token usage is submitted through the metering API; live LLM provider integration is outside the current implementation.
