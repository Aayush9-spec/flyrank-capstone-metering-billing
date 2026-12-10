from decimal import Decimal, ROUND_HALF_UP

NORMAL_INPUT_PAISE_PER_MILLION = 1000
CACHED_INPUT_PAISE_PER_MILLION = 200
OUTPUT_PAISE_PER_MILLION = 4000
TOKENS_PER_MILLION = 1_000_000


def calculate_cost_paise(
    input_tokens: int,
    cached_input_tokens: int,
    output_tokens: int,
    reasoning_tokens: int,
) -> int:
    values = (
        input_tokens,
        cached_input_tokens,
        output_tokens,
        reasoning_tokens,
    )

    if any(value < 0 for value in values):
        raise ValueError("Token counts cannot be negative")

    if cached_input_tokens > input_tokens:
        raise ValueError("Cached input tokens cannot exceed input tokens")

    total_output_tokens = output_tokens + reasoning_tokens
    normal_input_tokens = input_tokens - cached_input_tokens

    numerator = (
        normal_input_tokens * NORMAL_INPUT_PAISE_PER_MILLION
        + cached_input_tokens * CACHED_INPUT_PAISE_PER_MILLION
        + total_output_tokens * OUTPUT_PAISE_PER_MILLION
    )

    rounded_cost = (
        Decimal(numerator) / Decimal(TOKENS_PER_MILLION)
    ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)

    return int(rounded_cost)
