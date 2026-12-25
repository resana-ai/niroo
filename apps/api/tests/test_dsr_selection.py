"""Data-subject requests must be answerable and directed to this product before any effect."""

from typing import Any

import pytest

from niroo_api.events import on_dsr
from niroo_common.paths import segment


def test_current_and_legacy_request_identifiers() -> None:
    for ref in ("dsrr_test", "dsr_1", "legacy:2026-12.4"):
        assert segment(ref) is not None


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["access", "delete"])
@pytest.mark.parametrize(
    ("ref", "products"),
    [
        (None, ["niroo"]),
        (12, ["niroo"]),
        ("", ["niroo"]),
        ("..", ["niroo"]),
        ("part/other", ["niroo"]),
        ("query?x", ["niroo"]),
        ("ref#field", ["niroo"]),
        ("a%20b", ["niroo"]),
        ("dsrr_test", []),
        ("dsrr_test", ["unrelated"]),
        ("dsrr_test", "niroo"),
        ("dsrr_test", None),
    ],
)
async def test_skips_unaddressed_or_unreportable_request_before_any_work(
    kind: str, ref: object, products: object
) -> None:
    # Deliberately no database or service adapter. Touching either must fail this check.
    unused: Any = object()
    data = {
        "dsr_id": ref,
        "kind": kind,
        "products": products,
        "subject": {"user_id": "usr_demo", "emails": ["demo@example.test"]},
    }
    await on_dsr(unused, data)
