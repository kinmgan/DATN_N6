"""Client DMS kết nối Cloudflare R2 (Private S3-compatible bucket, chỉ đọc).

Hỗ trợ giải mã linh hoạt `document_id` / `source_url` lưu trong CSDL:
- Object key thuần: `DOC-0001.pdf` hoặc `<application_id>/bctc-2025.pdf`
- URI nội bộ: `dms://DOC-0001.pdf`, `r2://<bucket>/<key>`, `s3://<bucket>/<key>`
- URL R2 S3 endpoint: `https://<account_id>.r2.cloudflarestorage.com/<bucket>/<key>`
- URL domain riêng: `https://<custom-domain>/<key>`
"""

from __future__ import annotations

import mimetypes
from pathlib import PurePosixPath
from urllib.parse import unquote, urlparse
from uuid import UUID

from app.core.config import get_settings
from app.core.exceptions import ExternalSourceError
from app.infrastructure.external.schemas import DmsDocument


def make_r2_uri(bucket: str, key: str) -> str:
    """Tạo URI chuẩn `r2://<bucket>/<key>` để lưu vào `source_documents.source_url`."""
    return f"r2://{bucket}/{key.lstrip('/')}"


def resolve_r2_location(uri_or_key: str, default_bucket: str) -> tuple[str, str]:
    """Tách `(bucket, key)` từ chuỗi link/key lưu trong CSDL."""
    raw = (uri_or_key or "").strip()
    if not raw:
        raise ValueError("Đường dẫn tài liệu DMS trống")

    if raw.startswith(("r2://", "s3://")):
        rest = raw.split("://", 1)[1].lstrip("/")
        bucket, _, key = rest.partition("/")
        if not key:
            return default_bucket, unquote(bucket)
        return bucket, unquote(key)

    if raw.startswith("dms://"):
        key = raw[len("dms://") :].lstrip("/")
        return default_bucket, unquote(key)

    if raw.startswith(("http://", "https://")):
        parsed = urlparse(raw)
        path = unquote(parsed.path.lstrip("/"))
        if not path:
            raise ValueError(f"URL DMS không chứa object key: {raw}")
        host = (parsed.hostname or "").lower()
        # URL chuẩn R2 S3 API: https://<account>.r2.cloudflarestorage.com/<bucket>/<key>
        if host.endswith(".r2.cloudflarestorage.com"):
            bucket, _, key = path.partition("/")
            if key:
                return bucket, key
        return default_bucket, path

    return default_bucket, unquote(raw.lstrip("/"))


class R2DmsClient:
    """DMS Client đọc tài liệu hồ sơ vay từ Cloudflare R2 Private Bucket."""

    system_code = "DMS"

    def __init__(self, base_url: str | None = None) -> None:
        s = get_settings()
        self.endpoint_url = (s.dms_r2_endpoint or base_url or "").strip()
        self.bucket = s.dms_r2_bucket
        self._access_key = s.dms_r2_access_key_id
        self._secret_key = s.dms_r2_secret_access_key
        self._region = s.dms_r2_region or "auto"
        self._session = None

    def _client(self):
        if not self.endpoint_url:
            raise ExternalSourceError(self.system_code, "Chưa cấu hình DMS_R2_ENDPOINT trong .env")
        import aioboto3
        from botocore.client import Config

        if self._session is None:
            self._session = aioboto3.Session(
                aws_access_key_id=self._access_key,
                aws_secret_access_key=self._secret_key,
                region_name=self._region,
            )
        cfg = Config(signature_version="s3v4", s3={"addressing_style": "path"}, retries={"max_attempts": 3})
        return self._session.client("s3", endpoint_url=self.endpoint_url, config=cfg)

    async def list_documents(self, application_id: UUID) -> list[DmsDocument]:
        """Liệt kê các tệp trong R2 theo prefix `<application_id>/`."""
        from botocore.exceptions import BotoCoreError, ClientError

        prefix = f"{application_id}/"
        try:
            async with self._client() as s3:
                resp = await s3.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
        except (ClientError, BotoCoreError) as exc:
            raise ExternalSourceError(
                self.system_code, f"Không liệt kê được tài liệu hồ sơ {application_id} từ R2"
            ) from exc

        docs: list[DmsDocument] = []
        for obj in resp.get("Contents") or []:
            key: str = obj.get("Key", "")
            if not key or key.endswith("/"):
                continue
            filename = PurePosixPath(key).name
            mime, _ = mimetypes.guess_type(filename)
            docs.append(
                DmsDocument(
                    document_id=key,
                    application_id=application_id,
                    title=filename,
                    mime_type=mime or "application/pdf",
                    uploaded_at=obj.get("LastModified"),
                )
            )
        return docs

    async def download(self, document_id: str) -> tuple[bytes, str]:
        """Tải nội dung tệp từ R2 Private Bucket theo key hoặc URL lưu trong CSDL."""
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            bucket, key = resolve_r2_location(document_id, self.bucket)
        except ValueError as exc:
            raise ExternalSourceError(self.system_code, str(exc)) from exc

        try:
            async with self._client() as s3:
                resp = await s3.get_object(Bucket=bucket, Key=key)
                data = await resp["Body"].read()
        except (ClientError, BotoCoreError) as exc:
            raise ExternalSourceError(
                self.system_code, f"Không tải được tài liệu '{document_id}' từ R2 ({bucket}/{key})"
            ) from exc

        content_type = resp.get("ContentType")
        if not content_type or content_type == "binary/octet-stream":
            guessed, _ = mimetypes.guess_type(key)
            content_type = guessed or "application/octet-stream"
        return data, content_type

    async def exists(self, uri_or_key: str) -> bool:
        """Kiểm tra object đã tồn tại trên R2 chưa."""
        from botocore.exceptions import BotoCoreError, ClientError

        bucket, key = resolve_r2_location(uri_or_key, self.bucket)
        try:
            async with self._client() as s3:
                await s3.head_object(Bucket=bucket, Key=key)
            return True
        except (ClientError, BotoCoreError):
            return False

    async def upload_bytes(
        self,
        key: str,
        data: bytes,
        content_type: str = "application/pdf",
        *,
        overwrite: bool = False,
    ) -> tuple[str, bool]:
        """Đẩy dữ liệu file lên R2 Private Bucket (dùng cho công cụ seed/import DMS giả lập).

        Trả về `(r2_uri, uploaded)`: `uploaded=False` nếu file đã tồn tại trên R2 và `overwrite=False`.
        """
        from botocore.exceptions import BotoCoreError, ClientError

        clean_key = key.replace("\\", "/").lstrip("/")
        uri = make_r2_uri(self.bucket, clean_key)
        if not overwrite and await self.exists(clean_key):
            return uri, False

        try:
            async with self._client() as s3:
                await s3.put_object(
                    Bucket=self.bucket,
                    Key=clean_key,
                    Body=data,
                    ContentType=content_type,
                )
        except (ClientError, BotoCoreError) as exc:
            raise ExternalSourceError(
                self.system_code, f"Không đẩy được tài liệu '{clean_key}' lên R2 bucket '{self.bucket}': {exc}"
            ) from exc
        return uri, True

    async def ping(self) -> bool:
        try:
            async with self._client() as s3:
                await s3.head_bucket(Bucket=self.bucket)
            return True
        except Exception:
            return False


# Giữ alias HttpDmsClient để tương thích ngược với ExternalGateway factory
HttpDmsClient = R2DmsClient
