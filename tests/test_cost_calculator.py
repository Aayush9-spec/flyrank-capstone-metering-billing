import pytest

from app.services.cost_calculator import calculate_cost_paise


@pytest.mark.parametrize(
    "input_tokens,cached_tokens,output_tokens,reasoning_tokens,expected",
    [
        (1_000_000, 0, 0, 0, 1000),
        (1_000_000, 1_000_000, 0, 0, 200),
        (0, 0, 1_000_000, 0, 4000),
        (0, 0, 0, 1_000_000, 4000),
        (1000, 200, 500, 100, 3),
    ],
)
def test_cost_calculation(
    input_tokens, cached_tokens, output_tokens, reasoning_tokens, expected
):
    assert calculate_cost_paise(
        input_tokens, cached_tokens, output_tokens, reasoning_tokens
    ) == expected


def test_cached_tokens_cannot_exceed_input():
    with pytest.raises(ValueError):
        calculate_cost_paise(100, 101, 0, 0)


@pytest.mark.parametrize("tokens", [-1, -100])
def test_negative_tokens_rejected(tokens):
    with pytest.raises(ValueError):
        calculate_cost_paise(tokens, 0, 0, 0)
