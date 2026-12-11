# Build Log

## Project
LLM Usage Metering & Billing Service

## Development Approach

The project was developed incrementally using Python, FastAPI, PostgreSQL, SQLAlchemy, Alembic, and Razorpay Test Mode.

AI assistance was used for architecture discussions, implementation suggestions, debugging, test design, and documentation. Commands were executed and results reviewed during local development.

## Development Milestones

1. Defined the system architecture, database schema, API contract, plan limits, and pricing model.
2. Initialized the FastAPI project and configured PostgreSQL using Docker Compose.
3. Implemented database models and Alembic migrations.
4. Added tenant registration, API-key hashing, and authentication.
5. Implemented usage recording, idempotency, and quota enforcement.
6. Implemented token cost calculation using integer paise.
7. Implemented Razorpay order creation, webhook signature verification, payment event deduplication, and subscription activation. Completed a manual Razorpay Test Mode checkout and verified successful `order.paid` webhook processing and 30-day Pro activation.
8. Added automated tests for pricing, usage, quotas, and webhook handling.
9. Prepared project documentation and evaluator configuration.

## Technical Issues and Corrections

### 1. Tenant and Subscription Creation

**Issue:** A subscription depended on a newly created tenant before its database-generated identifier was available.

**Correction:** Used `db.flush()` after adding the tenant so its identifier was available before creating the subscription.

### 2. Idempotency

**Issue:** The initial API contract and implementation descriptions were inconsistent about where the idempotency key was supplied.

**Correction:** Standardized the implementation on the `idempotency_key` field in the JSON request body and a database uniqueness constraint on `(tenant_id, idempotency_key)`.

### 3. Checkout Order Validation

**Issue:** A webhook must not grant a subscription merely because its signature is valid. The paid order must also correspond to a checkout initiated by this application.

**Correction:** Added a persistent checkout order record and validated the provider order ID, tenant, amount, currency, and payment status before activating the subscription.

### 4. Database Migration

**Issue:** Checkout order validation required an additional database table.

**Correction:** Added the `checkout_orders` model, generated an Alembic migration, and successfully applied revision `698eeb1098db`.

### 5. Python Environment

**Issue:** Shell aliases caused `python` and `pip` commands to resolve to Homebrew's Python instead of the project virtual environment.

**Correction:** Used `.venv/bin/python` and `.venv/bin/alembic` explicitly for project commands.

### 6. Automated Testing

**Verification:** The complete test suite passed with 15 tests and no failures. Two dependency deprecation warnings remain documented.

## Current Limitations

- Only Razorpay Test Mode checkout has been verified; no production payment has been processed.
- Recurring subscription renewal is not implemented.
- LLM provider integration is not included; token usage is submitted to the metering API.
- Production deployment and production security review remain future work.

## Final Verification

- PostgreSQL connection: verified.
- Alembic migration: at head.
- Docker Compose configuration: validated.
- API health endpoint: HTTP 200.
- API documentation endpoint: HTTP 200.
- Automated tests: 15 passed, 0 failed.
- Razorpay Test Mode checkout: completed successfully.
- Razorpay `order.paid` webhook: HTTP 200, processed successfully.
- Pro subscription: active for 30 days, verified in PostgreSQL.
- Git secret exclusions: verified.
