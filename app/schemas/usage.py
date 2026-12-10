from pydantic import BaseModel, Field, ConfigDict


class UsageCreate(BaseModel):
    idempotency_key: str = Field(
        min_length=1,
        max_length=255,
    )
    request_type: str = Field(
        min_length=1,
        max_length=100,
    )
    input_tokens: int = Field(default=0, ge=0)
    cached_input_tokens: int = Field(default=0, ge=0)
    output_tokens: int = Field(default=0, ge=0)
    reasoning_tokens: int = Field(default=0, ge=0)


class UsageResponse(BaseModel):
    id: str
    request_type: str
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cost_paise: int
    created_at: str


class UsageSummary(BaseModel):
    api_calls_used: int
    ai_tokens_used: int
    total_cost_paise: int


class UsageEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    request_type: str
    input_tokens: int
    cached_input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    cost_paise: int
