from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_tenant
from app.models.tenant import Tenant
from app.schemas.usage import UsageCreate
from app.services.usage_metering import (
    QuotaExceededError,
    record_usage,
)

router = APIRouter(prefix="/api/v1/usage", tags=["Usage"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_usage(
    payload: UsageCreate,
    tenant: Tenant = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    try:
        event, created = record_usage(db, tenant.id, payload)
    except QuotaExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(exc),
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )

    return {
        "id": str(event.id),
        "request_type": event.request_type,
        "input_tokens": event.input_tokens,
        "cached_input_tokens": event.cached_input_tokens,
        "output_tokens": event.output_tokens,
        "reasoning_tokens": event.reasoning_tokens,
        "cost_paise": event.cost_paise,
        "created_at": event.created_at.isoformat(),
        "created": created,
    }
