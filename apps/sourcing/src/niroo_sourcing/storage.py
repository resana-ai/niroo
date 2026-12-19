from typing import TYPE_CHECKING, Protocol

import aioboto3
from aiobotocore.config import AioConfig
from botocore.exceptions import ClientError

from niroo_sourcing.settings import Settings

if TYPE_CHECKING:
    from aiobotocore.session import ClientCreatorContext
    from types_aiobotocore_s3.client import S3Client


class Storage(Protocol):
    async def put(self, key: str, content: bytes, content_type: str) -> None: ...

    async def url(self, key: str, ttl: int) -> str: ...

    async def delete(self, key: str) -> None: ...

    async def exists(self, key: str) -> bool: ...


class MemoryStorage:
    def __init__(self) -> None:
        self.objects: dict[str, tuple[bytes, str]] = {}

    async def put(self, key: str, content: bytes, content_type: str) -> None:
        self.objects[key] = (content, content_type)

    async def url(self, key: str, ttl: int) -> str:
        return f"memory://{key}?ttl={ttl}"

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)

    async def exists(self, key: str) -> bool:
        return key in self.objects


class S3Storage:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.session = aioboto3.Session(
            aws_access_key_id=settings.s3_access_key.get_secret_value(),
            aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
            region_name=settings.s3_region,
        )
        self.config = AioConfig(signature_version="s3v4", s3={"addressing_style": "path"})

    def _client(self, endpoint: str | None = None) -> ClientCreatorContext[S3Client]:
        return self.session.client(
            "s3", endpoint_url=endpoint or self.settings.s3_endpoint, config=self.config
        )

    async def ensure_bucket(self) -> None:
        async with self._client() as s3:
            try:
                await s3.head_bucket(Bucket=self.settings.s3_bucket)
            except ClientError:
                await s3.create_bucket(Bucket=self.settings.s3_bucket)

    async def put(self, key: str, content: bytes, content_type: str) -> None:
        async with self._client() as s3:
            await s3.put_object(
                Bucket=self.settings.s3_bucket,
                Key=key,
                Body=content,
                ContentType=content_type,
                ContentDisposition="inline",
            )

    async def url(self, key: str, ttl: int) -> str:
        async with self._client(self.settings.s3_public_endpoint) as s3:
            url: str = await s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.settings.s3_bucket, "Key": key},
                ExpiresIn=ttl,
            )
            return url

    async def delete(self, key: str) -> None:
        async with self._client() as s3:
            await s3.delete_object(Bucket=self.settings.s3_bucket, Key=key)

    async def exists(self, key: str) -> bool:
        async with self._client() as s3:
            try:
                await s3.head_object(Bucket=self.settings.s3_bucket, Key=key)
            except ClientError:
                return False
            return True
