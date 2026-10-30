"""Client MinIO / S3 (aioboto3). URI nội bộ có dạng `s3://<bucket>/<key>`."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import aioboto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings

_CFG = Config(signature_version="s3v4", s3={"addressing_style": "path"}, retries={"max_attempts": 3})


def make_uri(bucket: str, key: str) -> str:
    return f"s3://{bucket}/{key}"


def parse_uri(uri: str) -> tuple[str, str]:
    if not uri.startswith("s3://"):
        raise ValueError(f"URI không hợp lệ: {uri}")
    bucket, _, key = uri[5:].partition("/")
    return bucket, key


class StorageClient:
    def __init__(self) -> None:
        s = get_settings()
        self._s = s
        self._session = aioboto3.Session(
            aws_access_key_id=s.minio_access_key,
            aws_secret_access_key=s.minio_secret_key,
            region_name=s.minio_region,
        )
        self.bucket = s.minio_bucket

    def _client(self, endpoint: str | None = None):
        return self._session.client("s3", endpoint_url=endpoint or self._s.minio_endpoint, config=_CFG)

    async def ensure_bucket(self) -> None:
        async with self._client() as s3:
            try:
                await s3.head_bucket(Bucket=self.bucket)
            except ClientError:
                await s3.create_bucket(Bucket=self.bucket)

    async def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        async with self._client() as s3:
            await s3.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type)
        return make_uri(self.bucket, key)

    async def get_object(self, uri_or_key: str) -> bytes:
        bucket, key = self._resolve(uri_or_key)
        async with self._client() as s3:
            resp = await s3.get_object(Bucket=bucket, Key=key)
            return await resp["Body"].read()

    async def exists(self, uri_or_key: str) -> bool:
        bucket, key = self._resolve(uri_or_key)
        async with self._client() as s3:
            try:
                await s3.head_object(Bucket=bucket, Key=key)
                return True
            except ClientError:
                return False

    async def presigned_get_url(
        self, uri_or_key: str, *, expires: int | None = None, download_name: str | None = None
    ) -> str:
        """URL tạm cho trình duyệt xem/tải tệp gốc (ký bằng endpoint công khai)."""
        bucket, key = self._resolve(uri_or_key)
        params: dict[str, Any] = {"Bucket": bucket, "Key": key}
        if download_name:
            params["ResponseContentDisposition"] = f'inline; filename="{download_name}"'
        endpoint = self._s.minio_public_endpoint or self._s.minio_endpoint
        async with self._client(endpoint) as s3:
            return await s3.generate_presigned_url(
                "get_object", Params=params, ExpiresIn=expires or self._s.presigned_url_expire_seconds
            )

    async def ping(self) -> bool:
        async with self._client() as s3:
            await s3.head_bucket(Bucket=self.bucket)
        return True

    def _resolve(self, uri_or_key: str) -> tuple[str, str]:
        return parse_uri(uri_or_key) if uri_or_key.startswith("s3://") else (self.bucket, uri_or_key)


@lru_cache
def get_storage() -> StorageClient:
    return StorageClient()
