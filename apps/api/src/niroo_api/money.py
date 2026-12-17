"""Amounts the way people say them: whole toman, in words, with limits that catch a lost «million».

Niroo stores integer Rials. An assistant sends toman, so an amount that is a million times too small
or ten times too big is refused here, before it reaches an advert.
"""

import re
from collections.abc import Mapping
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, TypeAdapter

type Limits = Mapping[str, tuple[int, int]]
type PayWarning = Literal["too_low", "too_high"]

RIALS = 10
# least and most an assistant may send, in toman (``NIROO_API_PAY_LIMITS_TOMAN`` changes them)
LIMITS: dict[str, tuple[int, int]] = {"monthly": (2_000_000, 200_000_000)}
PERIODS = {"monthly": ("در ماه", "a month")}
SCALES = (  # size, smallest step that still reads well, Persian, English
    (10**9, 10**7, "میلیارد", "billion"),
    (10**6, 10**4, "میلیون", "million"),
    (10**3, 10**3, "هزار", "thousand"),
)
FA_DIGITS = str.maketrans("0123456789,.", "۰۱۲۳۴۵۶۷۸۹٬٫")
LATIN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789", ",،٬ _")


class ImplausiblePayError(ValueError):
    """The message says what to send instead."""


def whole(value: Any) -> Any:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise ImplausiblePayError("Send a whole number of toman")
    if isinstance(value, int):
        return value
    text = value.strip()
    if not re.fullmatch(r"\d+|\d{1,3}([,،٬ _])\d{3}(?:\1\d{3})*", text):
        raise ValueError("Use whole toman with groups of three digits, for example 25,000,000")
    return text.translate(LATIN)


Toman = Annotated[int, BeforeValidator(whole), Field(ge=0, le=10**12)]

TOMAN = TypeAdapter[int](Toman)


def _parts(amount: int) -> tuple[str, str, str]:
    for size, step, persian, english in SCALES:
        if amount >= size and amount % step == 0:
            return f"{Decimal(amount) / size:f}", persian, english
    return f"{amount:,}", "", ""


def _fa(number: str) -> str:
    return number.translate(FA_DIGITS)


def _join(*words: str) -> str:
    return " ".join(w for w in words if w)


def in_words(low: int | None, high: int | None, kind: str = "") -> dict[str, str]:
    """``25_000_000, 35_000_000, "monthly"`` → ``۲۵ تا ۳۵ میلیون تومان در ماه``."""
    period_fa, period_en = PERIODS.get(kind, ("", ""))
    if low is None and high is None:
        return {"fa": "", "en": ""}
    if low is not None and high is not None and low != high:
        a, a_fa, a_en = _parts(low)
        b, b_fa, b_en = _parts(high)
        same = a_fa == b_fa
        return {
            "fa": _join(_fa(a), "" if same else a_fa, "تا", _fa(b), b_fa, "تومان", period_fa),
            "en": _join(a, "" if same else a_en, "to", b, b_en, "toman", period_en),
        }
    number, persian, english = _parts(low if low is not None else high or 0)
    before_fa, before_en = ("", "") if low == high else ("از", "from")
    if low is None:
        before_fa, before_en = "تا", "up to"
    return {
        "fa": _join(before_fa, _fa(number), persian, "تومان", period_fa),
        "en": _join(before_en, number, english, "toman", period_en),
    }


def amount_in_words(amount: int, kind: str = "") -> dict[str, str]:
    return in_words(amount, amount, kind)


def warning(amount: int | None, kind: str, limits: Limits) -> PayWarning | None:
    if amount is None or kind not in limits:
        return None
    least, most = limits[kind]
    if amount < least:
        return "too_low"
    return "too_high" if amount > most else None


def _meant(amount: int, kind: str, limits: Limits) -> int | None:
    """What the caller probably meant: the million or thousand left out, or Rials."""
    if warning(amount, kind, limits) == "too_high":
        tries = [amount // RIALS]
    else:
        tries = [amount * 10**6, amount * 10**3]
    return next((t for t in tries if warning(t, kind, limits) is None), None)


def ensure_plausible(amount: int | None, kind: str, limits: Limits) -> None:
    found = warning(amount, kind, limits)
    if amount is None or found is None:
        return
    period = PERIODS[kind][1]
    least, most = (amount_in_words(v)["en"] for v in limits[kind])
    if found == "too_low":
        text = f"{amount} toman {period} is not possible"
        guess = "for {words} send {value}"
    else:
        text = f"{amount} toman {period} is more than Niroo takes from an assistant"
        guess = "if this was in rials, it is {words}: send {value}"
    meant = _meant(amount, kind, limits)
    if meant is not None:
        text += "; " + guess.format(words=amount_in_words(meant)["en"], value=meant)
    text += f". Expected: {least} to {most} {period}."
    if found == "too_high":
        text += " If a person really means more, they write it in the ad on the page."
    raise ImplausiblePayError(text)


def ensure_range(low: int | None, high: int | None, kind: str, limits: Limits) -> None:
    ensure_plausible(low, kind, limits)
    ensure_plausible(high, kind, limits)
    if low is not None and high is not None and low > high:
        raise ImplausiblePayError(
            f"the lowest amount ({amount_in_words(low)['en']}) is more than the highest "
            f"({amount_in_words(high)['en']})"
        )


def read_pay(values: dict[str, Any], limits: Limits, low: str, high: str) -> dict[str, Any]:
    """Convert public toman amounts to the API's project or ad salary fields."""
    out = dict(values)
    for name in (low, high):
        # Project salary keys are unitless. Ad fact sheets explicitly use _rial.
        key = f"{name.removesuffix('_rial')}_toman"
        aliases = {key, f"{name}_toman"}
        supplied = [k for k in aliases if out.get(k) is not None]
        if len(supplied) > 1 or (supplied and out.get(name) is not None):
            raise ImplausiblePayError(f"Send only {key} for this amount.")
        if supplied:
            out[name] = TOMAN.validate_python(out.pop(supplied[0])) * RIALS
    least, most = (
        None if out.get(n) is None else TOMAN.validate_python(out[n]) // RIALS for n in (low, high)
    )
    ensure_range(least, most, "monthly", limits)
    return out
