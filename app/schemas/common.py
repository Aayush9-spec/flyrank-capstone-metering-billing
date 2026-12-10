from pydantic import BaseModel


class TenantCreate(BaseModel):
    name: str


class TenantResponse(BaseModel):
    id: str
    name: str
    api_key: str


class QuotaResponse(BaseModel):
    plan_name: str
    api_calls_used: int
    api_calls_limit: int
    ai_tokens_used: int
    ai_tokens_limit: int
    api_calls_remaining: int
    ai_tokens_remaining: int


class HealthResponse(BaseModel):
    status: str
    database: str
