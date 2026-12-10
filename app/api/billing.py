import hashlib
import hmac
import json
import uuid
from datetime import datetime, timedelta, timezone

import razorpay
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.dependencies import get_current_tenant
from app.models.checkout_order import CheckoutOrder
from app.models.payment_event import PaymentEvent
from app.models.plan import Plan
from app.models.subscription import Subscription
from app.models.tenant import Tenant

router = APIRouter(prefix="/api/v1", tags=["Billing"])


@router.post("/checkout")
def create_checkout(
    tenant: Tenant = Depends(get_current_tenant),
    db: Session = Depends(get_db),
):
    if (
        not settings.RAZORPAY_KEY_ID
        or not settings.RAZORPAY_KEY_SECRET
        or "placeholder" in settings.RAZORPAY_KEY_ID.lower()
        or "replace_with" in settings.RAZORPAY_KEY_SECRET.lower()
    ):
        raise HTTPException(
            status_code=503,
            detail="Valid Razorpay test credentials are not configured",
        )

    plan = db.scalar(
        select(Plan).where(
            Plan.name == "Pro",
            Plan.is_active.is_(True),
        )
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="Pro plan not found")

    client = razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    )

    try:
        order = client.order.create(
            data={
                "amount": plan.price_paise,
                "currency": "INR",
                "receipt": f"tenant-{tenant.id.hex[:24]}",
                "notes": {
                    "tenant_id": str(tenant.id),
                    "plan_name": plan.name,
                },
            }
        )
    except Exception:
        raise HTTPException(
            status_code=502,
            detail="Unable to create Razorpay order",
        )

    checkout_order = CheckoutOrder(
        provider_order_id=order["id"],
        tenant_id=tenant.id,
        plan_id=plan.id,
        amount_paise=plan.price_paise,
        currency="INR",
        status="created",
    )

    db.add(checkout_order)
    db.commit()

    return {
        "provider": "razorpay",
        "key_id": settings.RAZORPAY_KEY_ID,
        "order_id": order["id"],
        "amount_paise": plan.price_paise,
        "currency": "INR",
        "plan_name": plan.name,
    }


@router.post("/webhooks/razorpay")
async def razorpay_webhook(
    request: Request,
    db: Session = Depends(get_db),
    signature: str | None = Header(
        default=None,
        alias="X-Razorpay-Signature",
    ),
    event_id: str | None = Header(
        default=None,
        alias="X-Razorpay-Event-Id",
    ),
):
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=503,
            detail="Webhook secret is not configured",
        )

    if not signature or not event_id:
        raise HTTPException(
            status_code=400,
            detail="Missing webhook signature or event ID",
        )

    raw_body = await request.body()

    expected_signature = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode(),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(expected_signature, signature):
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook signature",
        )

    try:
        payload = json.loads(raw_body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload",
        )

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook payload",
        )

    event_type = payload.get("event", "unknown")

    payment_event = PaymentEvent(
        provider_event_id=event_id,
        event_type=event_type,
        payload=payload,
        processed_at=None,
    )

    try:
        db.add(payment_event)
        db.flush()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate", "processed": False}

    if event_type == "order.paid":
        order = (
            payload.get("payload", {})
            .get("order", {})
            .get("entity", {})
        )

        if not isinstance(order, dict):
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Invalid order payload",
            )

        if order.get("status") != "paid":
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Order is not paid",
            )

        provider_order_id = order.get("id")
        if not provider_order_id:
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Missing Razorpay order ID",
            )

        checkout_order = db.scalar(
            select(CheckoutOrder)
            .where(CheckoutOrder.provider_order_id == provider_order_id)
            .with_for_update()
        )

        if checkout_order is None:
            db.rollback()
            raise HTTPException(
                status_code=404,
                detail="Checkout order not found",
            )

        if checkout_order.status == "paid":
            db.rollback()
            return {
                "status": "already_processed",
                "processed": False,
            }

        if checkout_order.status != "created":
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Checkout order is not payable",
            )

        notes = order.get("notes") or {}
        try:
            tenant_uuid = uuid.UUID(notes.get("tenant_id", ""))
        except (ValueError, TypeError, AttributeError):
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Invalid tenant metadata",
            )

        if tenant_uuid != checkout_order.tenant_id:
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Order tenant does not match checkout record",
            )

        if (
            order.get("amount") != checkout_order.amount_paise
            or order.get("currency") != checkout_order.currency
        ):
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail="Payment amount or currency mismatch",
            )

        plan = db.get(Plan, checkout_order.plan_id)

        subscription = db.scalar(
            select(Subscription)
            .where(Subscription.tenant_id == checkout_order.tenant_id)
            .with_for_update()
        )

        if plan is None or subscription is None:
            db.rollback()
            raise HTTPException(
                status_code=404,
                detail="Tenant subscription or checkout plan not found",
            )

        now = datetime.now(timezone.utc)

        subscription.plan_id = plan.id
        subscription.status = "active"
        subscription.current_period_start = now
        subscription.current_period_end = now + timedelta(days=30)

        checkout_order.status = "paid"
        checkout_order.paid_at = now

    payment_event.processed_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "status": "accepted",
        "processed": True,
        "event": event_type,
    }
