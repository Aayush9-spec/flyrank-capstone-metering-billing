# LLM Usage Metering & Billing Service

## 1. Project Overview

A multi-tenant usage metering and subscription billing service built with FastAPI and PostgreSQL. It records billable API requests and AI token usage, enforces monthly quotas, calculates costs, and manages subscription upgrades through verified Razorpay webhooks.

## 2. Technology Stack

- Backend: Python 3.12+, FastAPI
- Database: PostgreSQL
- ORM: SQLAlchemy
- Migrations: Alembic
- Validation: Pydantic
- Payments: Razorpay Test Mode
- Testing: Pytest
- Deployment environment: Docker Compose

## 3. Subscription Plans

| Feature | Free | Pro |
|---|---:|---:|
| API calls/month | 1,000 | 100,000 |
| AI tokens/month | 100,000 | 10,000,000 |
| Price | ₹0 | ₹499 per 30-day period |

Usage limits reset at the beginning of each UTC calendar month.

The Pro plan is activated after a verified Razorpay payment event. The current implementation creates a one-time payment order and grants 30 days of Pro access. Automatic recurring renewal is not implemented.

## 4. Database Design

### tenants
- id: UUID, primary key
- name: tenant name
- api_key_hash: securely stored API key hash
- created_at: timestamp

### plans
- id: UUID, primary key
- name: Free or Pro
- monthly_api_limit: integer
- monthly_token_limit: bigint
- price_paise: bigint
- is_active: boolean

### subscriptions
- id: UUID, primary key
- tenant_id: unique foreign key
- plan_id: foreign key
- provider_subscription_id: nullable unique identifier
- status: subscription status
- current_period_start: timestamp
- current_period_end: timestamp
- created_at: timestamp
- updated_at: timestamp

### usage_events
- id: UUID, primary key
- tenant_id: foreign key
- idempotency_key: string
- request_type: API or AI
- input_tokens: bigint
- cached_input_tokens: bigint
- output_tokens: bigint
- reasoning_tokens: bigint
- cost_paise: bigint
- created_at: timestamp

A unique constraint on (tenant_id, idempotency_key) prevents duplicate usage events.

### payment_events
- id: UUID, primary key
- provider_event_id: unique string
- event_type: string
- payload: JSONB
- processed_at: nullable timestamp
- received_at: timestamp

A unique provider event ID prevents duplicate webhook processing.

### checkout_orders
- id: UUID, primary key
- provider_order_id: unique Razorpay order identifier
- tenant_id: foreign key
- plan_id: foreign key
- amount_paise: bigint
- currency: three-character currency code
- status: order status
- created_at: timestamp
- paid_at: nullable timestamp

Checkout orders are stored before payment confirmation. Verified webhook processing checks the stored order details before granting Pro access.

## 5. API Design

### Tenant and usage

- POST /api/v1/tenants — register a tenant and create its Free subscription.
- POST /api/v1/usage — record billable usage.
- GET /api/v1/usage/summary — retrieve monthly usage totals.

### Quotas and billing

- GET /api/v1/quota — check current quota consumption.
- GET /api/v1/plans — list available plans.
- GET /api/v1/subscription — retrieve the current subscription.
- POST /api/v1/checkout — create a Razorpay payment order.

### Payment webhooks

- POST /api/v1/webhooks/razorpay — receive and verify Razorpay payment events.

### System

- GET /health — health check.
- GET / — API root information.

Protected tenant endpoints require the `X-API-Key` request header. Usage idempotency is supplied through the `idempotency_key` field in the JSON request body.


## 6. Usage Metering and Idempotency

Every billable usage request must contain an `idempotency_key` in its JSON request body.

The service:

1. Authenticates the tenant using its API key.
2. Validates the usage request.
3. Checks whether the idempotency key already exists for that tenant.
4. Returns the existing usage event without recording usage again when the key is duplicated.
5. Atomically checks monthly API and AI token quotas.
6. Records exactly one usage event when the request is permitted.
7. Returns the usage event and whether it was newly created.

A database uniqueness constraint on `(tenant_id, idempotency_key)` and transaction-based processing protect against duplicate requests. The tenant row is locked during usage processing to serialize concurrent quota checks.

The API returns HTTP 201 for a newly recorded usage event and HTTP 429 when a monthly quota is exceeded.


## 7. Quota Enforcement

Quota checks and usage insertion will happen within a database transaction.

Requests that exceed API-call or AI-token limits will be rejected with HTTP 429.

The exact quota boundary is allowed: usage may reach the plan limit, but cannot exceed it.

## 8. Cost Calculation

All monetary values are stored as integer paise. Floating-point arithmetic is not used.

For deterministic demonstration pricing:

- Normal input tokens: ₹10 per million tokens.
- Cached input tokens: ₹2 per million tokens.
- Output tokens: ₹40 per million tokens.
- Reasoning tokens are included in output tokens.

Cost calculation will use integer arithmetic with a documented rounding rule.

Cached input tokens are a subset of input tokens and are not charged twice.

## 9. Payment Integration

Razorpay Test Mode will be used instead of Stripe for this implementation.

The service will:
1. Create a test checkout or subscription.
2. Verify webhook signatures using the configured Razorpay webhook secret.
3. Reject invalid signatures.
4. Store provider event IDs to prevent duplicate processing.
5. Update subscription plans only after verified provider events.
6. Process webhook updates transactionally.

Client-side checkout success alone will not upgrade a tenant's plan.

## 10. Security

- Hash tenant API keys before storing them.
- Keep payment secrets in environment variables.
- Verify payment webhook signatures.
- Use parameterized ORM queries.
- Enforce tenant-level data isolation.
- Never commit real credentials or secrets.

## 11. Testing Strategy

Automated tests will cover:
1. Repeated requests with the same idempotency key.
2. Exact quota boundary and quota exceeded behavior.
3. Successful test checkout and verified plan upgrade.
4. Invalid webhook signature rejection.
5. Duplicate webhook replay prevention.
6. Cached input and reasoning token pricing.
7. Concurrent usage requests and tenant isolation.

## 12. Non-Goals

- No production payment collection.
- No real LLM provider integration is required.
- Token usage may be simulated through API request payloads.
- No frontend dashboard is required for the core capstone.
- Razorpay integration will run in test mode only.

## 13. Architecture Flow

Client
  -> FastAPI
  -> Tenant Authentication
  -> Idempotency Validation
  -> PostgreSQL Transaction
  -> Quota Enforcement
  -> Usage Event Recording
  -> Cost Calculation
  -> Usage and Billing Response

Payment Provider
  -> Razorpay Webhook
  -> Signature Verification
  -> Event Deduplication
  -> Subscription Update
  -> PostgreSQL
