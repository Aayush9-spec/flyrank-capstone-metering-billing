from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_tenant
from app.models.tenant import Tenant
from app.models.subscription import Subscription
from app.models.plan import Plan

router = APIRouter(prefix="/api/v1/subscription", tags=["Subscription"])


@router.get("")
def get_subscription(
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
        raise HTTPException(
            status_code=404,
            detail="No active subscription found",
        )

    plan = db.get(Plan, subscription.plan_id)

    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")

    return {
        "subscription_id": str(subscription.id),
        "plan_name": plan.name,
        "status": subscription.status,
        "price_paise": plan.price_paise,
        "currency": "INR",
        "current_period_start": subscription.current_period_start.isoformat(),
        "current_period_end": subscription.current_period_end.isoformat(),
    }
