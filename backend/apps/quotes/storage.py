"""Private object storage for uploaded Gerber ZIPs (S3-compatible).

Browsers upload straight to the bucket with a presigned POST (size-limited by
the signed policy), so files never pass through or land on the app server.
Downloads use short-lived presigned GET URLs.

Two endpoints:
  S3_ENDPOINT_URL  how Django reaches storage (e.g. http://s3:8333 in Docker)
  S3_PUBLIC_URL    how browsers reach it (e.g. https://laminixpcb.in, with nginx
                   proxying /<bucket>/ to storage, so there's no CORS)
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache

from django.conf import settings


class StorageError(Exception):
    pass


@dataclass
class PresignedPost:
    url: str
    fields: dict[str, str]


class S3Storage:
    def __init__(self, cfg: dict):
        import boto3
        from botocore.config import Config

        common = dict(
            aws_access_key_id=cfg["ACCESS_KEY"],
            aws_secret_access_key=cfg["SECRET_KEY"],
            region_name=cfg.get("REGION", "us-east-1"),
            config=Config(signature_version="s3v4", s3={"addressing_style": "path"}, retries={"max_attempts": 3}),
        )
        self.bucket = cfg["BUCKET"]
        self.internal = boto3.client("s3", endpoint_url=cfg["ENDPOINT_URL"], **common)
        self.public = boto3.client("s3", endpoint_url=cfg.get("PUBLIC_URL") or cfg["ENDPOINT_URL"], **common)
        self.public_url = (cfg.get("PUBLIC_URL") or cfg["ENDPOINT_URL"]).rstrip("/")

    def ensure_bucket(self) -> None:
        from botocore.exceptions import ClientError

        try:
            self.internal.head_bucket(Bucket=self.bucket)
        except ClientError:
            self.internal.create_bucket(Bucket=self.bucket)

    def presigned_post(self, key: str, max_bytes: int, content_type: str, expires: int = 600) -> PresignedPost:
        post = self.public.generate_presigned_post(
            self.bucket,
            key,
            Fields={"Content-Type": content_type},
            Conditions=[["content-length-range", 1, max_bytes], {"Content-Type": content_type}],
            ExpiresIn=expires,
        )
        return PresignedPost(url=post["url"], fields=post["fields"])

    def presigned_get(self, key: str, filename: str, expires: int = 300) -> str:
        return self.public.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": self.bucket,
                "Key": key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"',
            },
            ExpiresIn=expires,
        )

    def size(self, key: str) -> int | None:
        from botocore.exceptions import ClientError

        try:
            return self.internal.head_object(Bucket=self.bucket, Key=key)["ContentLength"]
        except ClientError:
            return None

    def read(self, key: str, max_bytes: int) -> bytes:
        obj = self.internal.get_object(Bucket=self.bucket, Key=key)
        body = obj["Body"].read(max_bytes + 1)
        if len(body) > max_bytes:
            raise StorageError("object larger than allowed")
        return body

    def put(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        self.internal.put_object(Bucket=self.bucket, Key=key, Body=io.BytesIO(data), ContentType=content_type)

    def delete(self, key: str) -> None:
        self.internal.delete_object(Bucket=self.bucket, Key=key)


class MemoryStorage:
    """In-process stand-in used by the test-suite."""

    def __init__(self, cfg: dict | None = None):
        self.objects: dict[str, bytes] = {}
        self.public_url = "http://storage.test"
        self.bucket = "test-bucket"

    def ensure_bucket(self) -> None:
        pass

    def presigned_post(self, key, max_bytes, content_type, expires=600) -> PresignedPost:
        return PresignedPost(url=f"{self.public_url}/{self.bucket}", fields={"key": key, "Content-Type": content_type})

    def presigned_get(self, key, filename, expires=300) -> str:
        return f"{self.public_url}/{self.bucket}/{key}?signed=1&expires={expires}"

    def size(self, key):
        return len(self.objects[key]) if key in self.objects else None

    def read(self, key, max_bytes):
        data = self.objects[key]
        if len(data) > max_bytes:
            raise StorageError("object larger than allowed")
        return data

    def put(self, key, data, content_type="application/octet-stream"):
        self.objects[key] = data

    def delete(self, key):
        self.objects.pop(key, None)


@lru_cache(maxsize=1)
def get_storage():
    cfg = settings.UPLOAD_STORAGE
    backend = cfg.get("BACKEND", "s3")
    if backend == "memory":
        return MemoryStorage(cfg)
    return S3Storage(cfg)
