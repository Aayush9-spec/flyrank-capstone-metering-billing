from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.tenant import Tenant
from app.models.subscription import Subscription
from app.models.plan import Plan
from app.models.usage_event import UsageEvent
from app.schemas.usage import UsageCreate
from app.services.cost_calculator import calculate_cost_paise


class QuotaExceededError(Exception):
    pass


def record_usage(
    db: Session,
    tenant_id,
    payload: UsageCreate,
) -> tuple[UsageEvent, bool]:
    try:
        # Serialize usage requests for this tenant.
        tenant = db.scalar(
            select(Tenant)
            .where(Tenant.id == tenant_id)
            .with_for_update()
        )

        if tenant is None:
            raise ValueError("Tenant not found")

        # Return the original event for a repeated idempotency key.
        existing = db.scalar(
            select(UsageEvent).where(
                UsageEvent.tenant_id == tenant_id,
                UsageEvent.idempotency_key == payload.idempotency_key,
            )
        )

        if existing is not None:
            db.rollback()
            return existing, False

        subscription = db.scalar(
            select(Subscription).where(
                Subscription.tenant_id == tenant_id,
                Subscription.status == "active",
            )
        )

        if subscription is None:
            raise ValueError("No active subscription found")

        plan = db.get(Plan, subscription.plan_id)

        if plan is None or not plan.is_active:
            raise ValueError("Subscription plan is unavailable")

        # Count usage within the active billing period.
        usage_filter = (
            UsageEvent.tenant_id == tenant_id,
            UsageEvent.created_at >= subscription.current_period_start,
            UsageEvent.created_at < subscription.current_period_end,
        )

        api_calls_used = db.scalar(
            select(func.count(UsageEvent.id)).where(*usage_filter)
        ) or 0

        ai_tokens_used = db.scalar(
            select(
                func.coalesce(
                    func.sum(
                        UsageEvent.input_tokens
                        + UsageEvent.output_tokens
                        + UsageEvent.reasoning_tokens
                    ),
                    0,
                )
            ).where(*usage_filter)
        ) or 0

        requested_tokens = (
            payload.input_tokens
            + payload.output_tokens
            + payload.reasoning_tokens
        )

        if api_calls_used + 1 > plan.monthly_api_limit:
            raise QuotaExceededError("Monthly API call quota exceeded")

        if ai_tokens_used + requested_tokens > plan.monthly_token_limit:
            raise QuotaExceededError("Monthly AI token quota exceeded")

        cost_paise = calculate_cost_paise(
            input_tokens=payload.input_tokens,
            cached_input_tokens=payload.cached_input_tokens,
            output_tokens=payload.output_tokens,
            reasoning_tokens=payload.reasoning_tokens,
        )

        event = UsageEvent(
            tenant_id=tenant_id,
            idempotency_key=payload.idempotency_key,
            request_type=payload.request_type,
            input_tokens=payload.input_tokens,
            cached_input_tokens=payload.cached_input_tokens,
            output_tokens=payload.output_tokens,
            reasoning_tokens=payload.reasoning_tokens,
            cost_paise=cost_paise,
        )

        db.add(event)
        db.commit()
        db.refresh(event)

        return event, True

    except Exception:
        db.rollback()
        raise
