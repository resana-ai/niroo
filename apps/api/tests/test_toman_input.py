import pytest
from pydantic import TypeAdapter, ValidationError

from niroo_api.money import Toman


@pytest.mark.parametrize("amount", ["۲۵٬۰۰۰٬۰۰۰", "25 000 000", "٢٥،٠٠٠،٠٠٠", "25_000_000"])
def test_whole_toman_accepts_grouped_digits(amount: str) -> None:
    assert TypeAdapter(Toman).validate_python(amount) == 25_000_000


@pytest.mark.parametrize(
    "amount", ["25,00,000", "۲۵٬۰۰٬۰۰۰", "2 5000000", "25,,000,000", True, 25.5]
)
def test_malformed_amounts_cannot_turn_into_a_plausible_salary(amount: object) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(Toman).validate_python(amount)
