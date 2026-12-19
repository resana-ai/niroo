import inspect
import os

import pytest

for service in ("API", "AGENT", "CHAT", "SOURCING", "IDENTITY"):
    os.environ.setdefault(f"NIROO_{service}_AI_MODE", "rules")


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        function = getattr(item, "function", None)
        if (
            function is not None
            and inspect.iscoroutinefunction(function)
            and not item.get_closest_marker("anyio")
        ):
            item.add_marker(pytest.mark.anyio)
