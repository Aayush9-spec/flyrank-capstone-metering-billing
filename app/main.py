from fastapi import FastAPI

from app.core.config import settings
from app.api import (
    health,
    tenants,
    plans,
    usage,
    usage_summary,
    quota,
    subscription,
    billing,
)

app = FastAPI(
    title=settings.APP_NAME,
    description="Multi-tenant LLM Usage Metering and Billing Service",
    version="1.0.0",
)

app.include_router(health.router)
app.include_router(tenants.router)
app.include_router(plans.router)
app.include_router(usage.router)
app.include_router(usage_summary.router)
app.include_router(quota.router)
app.include_router(subscription.router)
app.include_router(billing.router)


@app.get("/")
def root():
    return {
        "service": settings.APP_NAME,
        "status": "running",
        "docs": "/docs",
    }
