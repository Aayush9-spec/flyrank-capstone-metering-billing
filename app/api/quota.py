from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_tenant
from app.models.tenant import Tenant
from app.models.subscription import Subscription
from app.models.plan import Plan
from app.models.usage_event import UsageEvent

router = APIRouter(prefix="/api/v1/quota", tags=["Quota"])


@router.get("")
def get_quota(
    tenant: Tenant = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    subscription = db.scalar(
        select(Subscription).where(
            Subscription.tenant_id == tenant.id,
            Subscription.status == "active",
        )
    )

    if subscription is None:
        raise HTTPException(status_code=404, detail="No active subscription")

    plan = db.get(Plan, subscription.plan_id)

    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    filters = (
        UsageEvent.tenant_id == tenant.id,
        UsageEvent.created_at >= subscription.current_period_start,
        UsageEvent.created_at < subscription.current_period_end,
    )

    api_calls_used = db.scalar(
        select(func.count(UsageEvent.id)).where(*filters)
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
        ).where(*filters)
    ) or 0

    return {
        "plan_name": plan.name,
        "api_calls_used": api_calls_used,
        "api_calls_limit": plan.monthly_api_limit,
        "ai_tokens_used": ai_tokens_used,
        "ai_tokens_limit": plan.monthly_token_limit,
        "api_calls_remaining": max(0, plan.monthly_api_limit - api_calls_used),
        "ai_tokens_remaining": max(0, plan.monthly_token_limit - ai_tokens_used),
    }
