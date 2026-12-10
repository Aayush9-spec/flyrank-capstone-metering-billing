# LLM Usage Metering & Billing Service

A multi-tenant usage metering and billing backend built with FastAPI, PostgreSQL, SQLAlchemy, and Razorpay Test Mode.

## Features

- Multi-tenant API-key authentication with hashed key storage.
- Idempotent usage recording.
- Transactional monthly quota enforcement.
- Token-based cost calculation using integer paise.
- Separate pricing for normal and cached input tokens.
- Reasoning tokens billed as output tokens.
- Razorpay order creation and signed webhook verification.
- Duplicate webhook event protection.
- PostgreSQL persistence and Alembic migrations.

## Technology Stack

- Python 3.12+
- FastAPI
- PostgreSQL 17
- SQLAlchemy 2
- Alembic
- Pydantic Settings
- Razorpay Python SDK
- Pytest
- Docker Compose

## Subscription Plans

| Feature | Free | Pro |
|---|---:|---:|
| Monthly API calls | 1,000 | 100,000 |
| Monthly AI tokens | 100,000 | 10,000,000 |
| Price | ₹0 | ₹499 |

Usage periods follow UTC calendar months.

Pro checkout currently creates a one-time Razorpay order. A verified payment grants a 30-day Pro period. Automatic recurring renewal is not implemented.

## Architecture

```text
Client
  |
  v
FastAPI Application
  |
  +--> Tenant Authentication
  |
  +--> Usage Metering
  |      +--> Idempotency Check
  |      +--> Atomic Quota Enforcement
  |      +--> Cost Calculation
  |      +--> Usage Event Storage
  |
  +--> Subscription and Plan APIs
  |
  +--> Razorpay Checkout
         |
         v
      Razorpay Webhook
         +--> Signature Verification
         +--> Event Deduplication
         +--> Checkout Order Validation
         +--> Subscription Upgrade
  |
  v
PostgreSQL
```

## Project Structure

```text
app/
  api/
  core/
  models/
  schemas/
  services/
  webhooks/
docs/
  DESIGN.md
migrations/
tests/
```

## Prerequisites

- Python 3.12 or newer
- Docker Desktop or Docker Engine
- Git
- Razorpay Test Mode credentials for checkout testing

## Local Setup

### 1. Clone the repository

```bash
git clone https://github.com/Aayush9-spec/flyrank-capstone-metering-billing.git
cd flyrank-capstone-metering-billing
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Configure `.env`:

```dotenv
APP_NAME=LLM Usage Metering and Billing Service
APP_ENV=development
DATABASE_URL=postgresql+psycopg://billing_user:billing_dev_password@localhost:15432/metering_billing
RAZORPAY_KEY_ID=your_razorpay_test_key_id
RAZORPAY_KEY_SECRET=your_razorpay_test_secret
RAZORPAY_WEBHOOK_SECRET=your_razorpay_webhook_secret
```

Never commit `.env` or real credentials.

### 5. Start PostgreSQL

```bash
docker compose up -d db
```

Wait until the database health check reports healthy.

### 6. Apply database migrations

```bash
alembic upgrade head
```

### 7. Seed subscription plans

```bash
python -m app.core.seed
```

### 8. Start the API

```bash
uvicorn app.main:app --reload --port 8000
```

Application URLs:

- API root: http://localhost:8000/
- Swagger UI: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## API Reference

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/v1/tenants` | Register a tenant |
| GET | `/api/v1/plans` | List plans |
| POST | `/api/v1/usage` | Record billable usage |
| GET | `/api/v1/usage/summary` | Retrieve usage totals |
| GET | `/api/v1/quota` | Retrieve quota consumption |
| GET | `/api/v1/subscription` | Retrieve subscription |
| POST | `/api/v1/checkout` | Create a Razorpay order |
| POST | `/api/v1/webhooks/razorpay` | Process signed payment events |
| GET | `/health` | Check application and database health |

Tenant-specific endpoints require the `X-API-Key` header.

## Example Workflow

### 1. Register a tenant

```bash
curl -X POST http://localhost:8000/api/v1/tenants \
  -H "Content-Type: application/json" \
  -d '{"name":"Example Tenant"}'
```

The response contains a generated API key. Save it securely; it is shown only once.

### 2. Record usage

Replace `YOUR_API_KEY` with the key returned during registration.

```bash
curl -X POST http://localhost:8000/api/v1/usage \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_API_KEY" \
  -d '{
    "idempotency_key": "request-001",
    "request_type": "chat_completion",
    "input_tokens": 1000,
    "cached_input_tokens": 200,
    "output_tokens": 500,
    "reasoning_tokens": 100
  }'
```

The same tenant and idempotency key return the original event instead of recording another billable request.

### 3. Check quota

```bash
curl http://localhost:8000/api/v1/quota \
  -H "X-API-Key: YOUR_API_KEY"
```

### 4. Check usage summary

```bash
curl http://localhost:8000/api/v1/usage/summary \
  -H "X-API-Key: YOUR_API_KEY"
```

### 5. Check subscription

```bash
curl http://localhost:8000/api/v1/subscription \
  -H "X-API-Key: YOUR_API_KEY"
```

## Cost Calculation

| Token category | Price per million tokens |
|---|---:|
| Normal input | ₹10 |
| Cached input | ₹2 |
| Output | ₹40 |
| Reasoning | ₹40 |

Cached input tokens are included within input tokens and are not double-counted. Reasoning tokens are added to output tokens.

All monetary values are stored as integer paise. Decimal rounding uses `ROUND_HALF_UP`.

## Quota Enforcement

- Each tenant has an active subscription and plan.
- API-call and AI-token limits are checked transactionally.
- Reaching the exact quota limit is permitted.
- Requests exceeding a limit receive HTTP `429`.
- Duplicate idempotency keys do not consume additional quota.
- Database constraints protect against duplicate usage events.

## Payment Integration

The project uses Razorpay Test Mode.

The checkout endpoint creates a Razorpay order using configured test credentials. The webhook endpoint:

1. Verifies the HMAC-SHA256 signature against the raw request body.
2. Requires a provider event ID.
3. Rejects duplicate provider event IDs.
4. Validates the order against a checkout record created by this application.
5. Checks tenant, amount, and currency.
6. Updates the subscription only after successful validation.

Client-side checkout success does not independently upgrade a subscription.

Real checkout testing requires valid Razorpay test credentials and provider-side webhook configuration.

## Running Tests

The automated tests use a separate PostgreSQL database named `metering_billing_test`.

Create it before running the tests:

```bash
createdb -h localhost -p 15432 -U billing_user metering_billing_test
```

Run:

```bash
python -m pytest -q tests/
```

Tests cover:

- Cost calculation and validation.
- Idempotent usage recording.
- Exact quota boundary and overflow.
- API-call quota enforcement.
- Invalid webhook signature rejection.
- Verified subscription upgrade.
- Duplicate webhook replay protection.
- Unknown checkout order rejection.

## Environment Variables

| Variable | Description |
|---|---|
| `APP_NAME` | Application name |
| `APP_ENV` | Environment |
| `DATABASE_URL` | PostgreSQL connection URL |
| `RAZORPAY_KEY_ID` | Razorpay Test Mode key ID |
| `RAZORPAY_KEY_SECRET` | Razorpay Test Mode key secret |
| `RAZORPAY_WEBHOOK_SECRET` | Webhook verification secret |

See `.env.example` for placeholders.

## Limitations

- No production payment collection.
- Pro checkout is a one-time order with a 30-day entitlement, not automatic recurring billing.
- No real LLM provider integration; token counts are supplied through usage requests.
- No frontend dashboard.
- No production deployment configuration.
- Production-scale load testing is outside the current scope.

## Design and Evidence

- Architecture and design decisions: `docs/DESIGN.md`
- Test evidence: `EVIDENCE.md`
- Development record: `BUILDLOG.md`