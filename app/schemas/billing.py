from datetime import datetime
from pydantic import BaseModel, ConfigDict


class PlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    monthly_api_limit: int
    monthly_token_limit: int
    price_paise: int
    is_active: bool


class SubscriptionResponse(BaseModel):
    id: str
    plan_name: str
    status: str
    current_period_start: datetime
    current_period_end: datetime


class CheckoutRequest(BaseModel):
    plan_name: str = "Pro"


class CheckoutResponse(BaseModel):
    provider: str
    checkout_url: str | None = None
    order_id: str | None = None
    amount_paise: int
    currency: str = "INR"
