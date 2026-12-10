from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.plan import Plan

router = APIRouter(prefix="/api/v1/plans", tags=["Plans"])


@router.get("")
def list_plans(db: Session = Depends(get_db)):
    plans = db.scalars(
        select(Plan)
        .where(Plan.is_active.is_(True))
        .order_by(Plan.price_paise)
    ).all()

    return [
        {
            "id": str(plan.id),
            "name": plan.name,
            "monthly_api_limit": plan.monthly_api_limit,
            "monthly_token_limit": plan.monthly_token_limit,
            "price_paise": plan.price_paise,
            "currency": "INR",
            "is_active": plan.is_active,
        }
        for plan in plans
    ]
