from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_tenant
from app.models.tenant import Tenant
from app.models.subscription import Subscription
from app.models.usage_event import UsageEvent

router = APIRouter(prefix="/api/v1/usage", tags=["Usage"])


@router.get("/summary")
def get_usage_summary(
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

    filters = (
        UsageEvent.tenant_id == tenant.id,
        UsageEvent.created_at >= subscription.current_period_start,
        UsageEvent.created_at < subscription.current_period_end,
    )

    result = db.execute(
        select(
            func.count(UsageEvent.id),
            func.coalesce(
                func.sum(
                    UsageEvent.input_tokens
                    + UsageEvent.output_tokens
                    + UsageEvent.reasoning_tokens
                ),
                0,
            ),
            func.coalesce(func.sum(UsageEvent.cost_paise), 0),
        ).where(*filters)
    ).one()

    return {
        "api_calls_used": result[0],
        "ai_tokens_used": result[1],
        "total_cost_paise": result[2],
        "period_start": subscription.current_period_start.isoformat(),
        "period_end": subscription.current_period_end.isoformat(),
    }
