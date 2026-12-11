"""File storage: local disk by default, S3-compatible object storage (R2, S3, B2...) when S3_BUCKET is set."""
from functools import lru_cache
from pathlib import Path
from .config import settings

class LocalStorage:
    def __init__(self, root: str):
        self.root = Path(root).resolve()
    def _p(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root not in p.parents:
            raise ValueError("Invalid storage key")
        return p
    def save(self, key: str, data: bytes):
        p = self._p(key); p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    def read(self, key: str) -> bytes:
        return self._p(key).read_bytes()  # FileNotFoundError if missing
    def delete(self, key: str):
        self._p(key).unlink(missing_ok=True)

class S3Storage:
    def __init__(self, client, bucket: str):
        self.c, self.bucket = client, bucket
    def save(self, key: str, data: bytes):
        self.c.put_object(Bucket=self.bucket, Key=key, Body=data)
    def read(self, key: str) -> bytes:
        try:
            return self.c.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except Exception as e:
            code = getattr(e, "response", {}).get("Error", {}).get("Code")
            if code in ("NoSuchKey", "404") or type(e).__name__ == "NoSuchKey":
                raise FileNotFoundError(key)
            raise
    def delete(self, key: str):
        self.c.delete_object(Bucket=self.bucket, Key=key)

@lru_cache
def get_storage():
    if settings.s3_bucket:
        import boto3
        client = boto3.client("s3", endpoint_url=settings.s3_endpoint_url or None, region_name=settings.s3_region,
                              aws_access_key_id=settings.s3_access_key_id, aws_secret_access_key=settings.s3_secret_access_key)
        return S3Storage(client, settings.s3_bucket)
    return LocalStorage(settings.storage_dir)
