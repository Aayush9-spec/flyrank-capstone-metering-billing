import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import generate_api_key, hash_api_key
from app.models.tenant import Tenant
from app.models.plan import Plan
from app.models.subscription import Subscription
from app.schemas.common import TenantCreate

router = APIRouter(prefix="/api/v1/tenants", tags=["Tenants"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_tenant(
    payload: TenantCreate,
    db: Session = Depends(get_db),
):
    name = payload.name.strip()

    if not name:
        raise HTTPException(
            status_code=422,
            detail="Tenant name cannot be empty",
        )

    free_plan = db.scalar(
        select(Plan).where(
            Plan.name == "Free",
            Plan.is_active.is_(True),
        )
    )

    if free_plan is None:
        raise HTTPException(
            status_code=500,
            detail="Free plan is not configured",
        )

    now = datetime.now(timezone.utc)
    period_start = datetime(
        now.year, now.month, 1, tzinfo=timezone.utc
    )

    if now.month == 12:
        period_end = datetime(now.year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        period_end = datetime(
            now.year, now.month + 1, 1, tzinfo=timezone.utc
        )

    api_key = generate_api_key()

    tenant = Tenant(
        id=uuid.uuid4(),
        name=name,
        api_key_hash=hash_api_key(api_key),
    )

    try:
        db.add(tenant)
        db.flush()  # Insert tenant before its dependent subscription.

        subscription = Subscription(
            id=uuid.uuid4(),
            tenant_id=tenant.id,
            plan_id=free_plan.id,
            status="active",
            current_period_start=period_start,
            current_period_end=period_end,
        )

        db.add(subscription)
        db.commit()
        db.refresh(tenant)

    except Exception:
        db.rollback()
        raise

    return {
        "id": str(tenant.id),
        "name": tenant.name,
        "api_key": api_key,
        "plan": "Free",
        "message": "Save this API key securely. It cannot be retrieved later.",
    }
