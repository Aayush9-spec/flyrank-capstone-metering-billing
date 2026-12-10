import pytest
from sqlalchemy import select, func

from app.models.usage_event import UsageEvent
from app.schemas.usage import UsageCreate
from app.services.usage_metering import (
    QuotaExceededError,
    record_usage,
)


def make_payload(key, tokens=0):
    return UsageCreate(
        idempotency_key=key,
        request_type="chat_completion",
        input_tokens=tokens,
        cached_input_tokens=0,
        output_tokens=0,
        reasoning_tokens=0,
    )


def test_duplicate_request_is_recorded_once(db, free_tenant):
    first, created_first = record_usage(
        db, free_tenant.id, make_payload("duplicate-test", 100)
    )

    second, created_second = record_usage(
        db, free_tenant.id, make_payload("duplicate-test", 500)
    )

    assert created_first is True
    assert created_second is False
    assert first.id == second.id
    assert second.input_tokens == 100

    count = db.scalar(
        select(func.count(UsageEvent.id)).where(
            UsageEvent.tenant_id == free_tenant.id
        )
    )
    assert count == 1


def test_exact_token_quota_boundary_is_allowed(db, free_tenant):
    event, created = record_usage(
        db, free_tenant.id, make_payload("exact-boundary", 100000)
    )

    assert created is True
    assert event.input_tokens == 100000


def test_token_quota_overflow_is_rejected(db, free_tenant):
    record_usage(
        db, free_tenant.id, make_payload("quota-boundary", 100000)
    )

    with pytest.raises(QuotaExceededError):
        record_usage(
            db, free_tenant.id, make_payload("quota-overflow", 1)
        )


def test_api_call_quota_overflow_is_rejected(db, free_tenant):
    subscription = free_tenant
    from app.models.subscription import Subscription

    active_subscription = db.scalar(
        select(Subscription).where(
            Subscription.tenant_id == subscription.id
        )
    )

    plan = active_subscription
    from app.models.plan import Plan

    free_plan = db.get(Plan, plan.plan_id)
    free_plan.monthly_api_limit = 1
    db.commit()

    record_usage(
        db, free_tenant.id, make_payload("first-api-call", 0)
    )

    with pytest.raises(QuotaExceededError):
        record_usage(
            db, free_tenant.id, make_payload("second-api-call", 0)
        )
