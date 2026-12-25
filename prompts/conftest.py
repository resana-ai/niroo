import json
from pathlib import Path
from typing import Any

import pytest

from niroo_common.integrations.llm import prompt
from niroo_testkit import Ask, free_model, openrouter_key


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if Path(str(item.path)).is_relative_to(Path(__file__).parent):
            item.add_marker(pytest.mark.eval)


@pytest.fixture
def golden(request: pytest.FixtureRequest) -> list[dict[str, Any]]:
    path = Path(str(request.path)).parent / "golden.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


@pytest.fixture
def ask() -> Ask:
    if openrouter_key() is None:
        pytest.skip("OPENROUTER_API_KEY is not set")
    model = free_model()

    async def call(prompt_id: str, content: dict[str, Any]) -> dict[str, Any] | None:
        for _ in range(3):
            answer = await model.json(prompt(prompt_id), json.dumps(content, ensure_ascii=False))
            if answer is not None:
                return answer
        return None

    return call
