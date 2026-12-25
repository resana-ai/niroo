from unittest.mock import patch

import pytest
import uvicorn

from niroo_api import __main__
from niroo_api.settings import Settings


@pytest.mark.parametrize("prefix", ["", "/api"])
def test_uvicorn_preserves_the_application_mount(prefix: str) -> None:
    settings = Settings(_env_file=None, root_path=prefix)
    with (
        patch.object(__main__, "get_settings", return_value=settings),
        patch.object(uvicorn, "run") as run,
    ):
        __main__.main()
    assert run.call_args.kwargs["root_path"] == prefix
