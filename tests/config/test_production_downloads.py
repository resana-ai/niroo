"""Generate real signatures offline using the production endpoint wiring."""

import asyncio
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
import yaml

from niroo_sourcing.settings import Settings
from niroo_sourcing.storage import S3Storage


@pytest.mark.parametrize("public", ["", "https://files.example.test"])
def test_signed_links_use_the_recipient_host(monkeypatch: pytest.MonkeyPatch, public: str) -> None:
    compose = Path(__file__).parents[2] / "compose.production.yaml"
    env = yaml.safe_load(compose.read_text())["services"]["niroo-sourcing"]["environment"]
    private = "http://storage:9000"
    for name, value in {
        "NIROO_SOURCING_S3_ENDPOINT": private,
        "NIROO_SOURCING_S3_PUBLIC_ENDPOINT": public,
        "NIROO_SOURCING_S3_REGION": "eu-west-1",
    }.items():
        assert env[name].startswith("${" + name + ":")
        monkeypatch.setenv(name, value)
    settings = Settings(
        _env_file=None,
        env="test",
        s3_access_key="fixture",
        s3_secret_key="synthetic",
        s3_bucket="private-files",
    )
    link = urlsplit(asyncio.run(S3Storage(settings).url("sample.pdf", 120)))
    assert f"{link.scheme}://{link.netloc}" == (public or private)
    assert link.path == "/private-files/sample.pdf"
    query = parse_qs(link.query)
    assert query["X-Amz-Expires"] == ["120"]
    assert "/eu-west-1/s3/" in query["X-Amz-Credential"][0]
    assert query["X-Amz-Signature"]
