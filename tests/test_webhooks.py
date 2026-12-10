import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.core.config import settings
from app.core.database import get_db
from app.models import Plan, Subscription
from app.models.checkout_order import CheckoutOrder


WEBHOOK_SECRET = "automated_webhook_test_secret"


def signed_request(client, payload, event_id, secret=WEBHOOK_SECRET):
    body = json.dumps(payload, separators=(",", ":")).encode()
    signature = hmac.new(
        secret.encode(), body, hashlib.sha256
    ).hexdigest()

    return client.post(
        "/api/v1/webhooks/razorpay",
        content=body,
        headers={
            "Content-Type": "application/json",
            "X-Razorpay-Signature": signature,
            "X-Razorpay-Event-Id": event_id,
        },
    )


def test_invalid_webhook_signature_rejected(
    db, free_tenant, monkeypatch
):
    monkeypatch.setattr(
        settings, "RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET
    )

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db

    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/webhooks/razorpay",
                json={"event": "order.paid"},
                headers={
                    "X-Razorpay-Signature": "invalid",
                    "X-Razorpay-Event-Id": "invalid-event-001",
                },
            )

        assert response.status_code == 400
        assert response.json()["detail"] == "Invalid webhook signature"
    finally:
        app.dependency_overrides.clear()


def test_valid_webhook_upgrades_subscription_once(
    db, free_tenant, monkeypatch
):
    monkeypatch.setattr(
        settings, "RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET
    )

    pro_plan = Plan(
        name="Pro",
        monthly_api_limit=100000,
        monthly_token_limit=10000000,
        price_paise=49900,
        is_active=True,
    )
    db.add(pro_plan)
    db.flush()

    checkout = CheckoutOrder(
        provider_order_id="order_automated_test_001",
        tenant_id=free_tenant.id,
        plan_id=pro_plan.id,
        amount_paise=49900,
        currency="INR",
        status="created",
    )
    db.add(checkout)
    db.commit()

    payload = {
        "event": "order.paid",
        "payload": {
            "order": {
                "entity": {
                    "id": "order_automated_test_001",
                    "status": "paid",
                    "amount": 49900,
                    "currency": "INR",
                    "notes": {
                        "tenant_id": str(free_tenant.id)
                    },
                }
            }
        },
    }

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db

    try:
        with TestClient(app) as client:
            first = signed_request(
                client, payload, "automated-event-001"
            )
            replay = signed_request(
                client, payload, "automated-event-001"
            )
            second_event = signed_request(
                client, payload, "automated-event-002"
            )

        assert first.status_code == 200
        assert first.json()["processed"] is True

        assert replay.status_code == 200
        assert replay.json()["status"] == "duplicate"
        assert replay.json()["processed"] is False

        assert second_event.status_code == 200
        assert second_event.json()["status"] == "already_processed"
        assert second_event.json()["processed"] is False

        db.refresh(checkout)
        assert checkout.status == "paid"
        assert checkout.paid_at is not None

        subscription = db.query(Subscription).filter_by(
            tenant_id=free_tenant.id
        ).one()

        db.refresh(subscription)
        assert subscription.plan_id == pro_plan.id
        assert subscription.status == "active"
    finally:
        app.dependency_overrides.clear()


def test_webhook_cannot_upgrade_using_unknown_order(
    db, free_tenant, monkeypatch
):
    monkeypatch.setattr(
        settings, "RAZORPAY_WEBHOOK_SECRET", WEBHOOK_SECRET
    )

    payload = {
        "event": "order.paid",
        "payload": {
            "order": {
                "entity": {
                    "id": "order_not_created_by_application",
                    "status": "paid",
                    "amount": 49900,
                    "currency": "INR",
                    "notes": {
                        "tenant_id": str(free_tenant.id)
                    },
                }
            }
        },
    }

    def override_db():
        yield db

    app.dependency_overrides[get_db] = override_db

    try:
        with TestClient(app) as client:
            response = signed_request(
                client, payload, "unknown-order-event-001"
            )

        assert response.status_code == 404
        assert response.json()["detail"] == "Checkout order not found"

        subscription = db.query(Subscription).filter_by(
            tenant_id=free_tenant.id
        ).one()

        free_plan = db.query(Plan).filter_by(name="Free").one()
        assert subscription.plan_id == free_plan.id
    finally:
        app.dependency_overrides.clear()
