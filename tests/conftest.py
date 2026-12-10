from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.models import Tenant, Plan, Subscription, UsageEvent


TEST_DATABASE_URL = (
    "postgresql+psycopg://billing_user:billing_dev_password"
    "@localhost:15432/metering_billing_test"
)


@pytest.fixture
def db():
    engine = create_engine(TEST_DATABASE_URL)

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    TestingSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    session = TestingSession()

    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def free_tenant(db):
    tenant = Tenant(
        name="Automated Test Tenant",
        api_key_hash="test_hash_unique",
    )
    plan = Plan(
        name="Free",
        monthly_api_limit=1000,
        monthly_token_limit=100000,
        price_paise=0,
        is_active=True,
    )

    db.add_all([tenant, plan])
    db.flush()

    now = datetime.now(timezone.utc)

    subscription = Subscription(
        tenant_id=tenant.id,
        plan_id=plan.id,
        status="active",
        current_period_start=now - timedelta(days=1),
        current_period_end=now + timedelta(days=29),
    )

    db.add(subscription)
    db.commit()

    return tenant
