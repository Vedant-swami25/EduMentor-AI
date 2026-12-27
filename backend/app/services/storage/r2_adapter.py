import boto3
from botocore.config import Config
from typing import Optional, BinaryIO
from datetime import datetime, timezone

from app.services.storage.interface import StorageService, FileMetadata
from app.core.config import settings


class R2StorageAdapter(StorageService):
    """Cloudflare R2 storage adapter."""

    def __init__(
        self,
        account_id: str,
        access_key_id: str,
        secret_access_key: str,
        bucket_name: str,
        endpoint_url: Optional[str] = None,
    ):
        self.bucket_name = bucket_name
        self.endpoint_url = endpoint_url or f"https://{account_id}.r2.cloudflarestorage.com"

        self.client = boto3.client(
            "s3",
            endpoint_url=self.endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            config=Config(signature_version="s3v4"),
            region_name="auto",
        )

    async def upload_file(
        self,
        key: str,
        file: BinaryIO,
        content_type: str,
        metadata: Optional[dict] = None,
    ) -> FileMetadata:
        """Upload a file to R2."""
        # Read file content
        content = file.read()
        size = len(content)

        # Prepare metadata
        extra_args = {
            "ContentType": content_type,
        }
        if metadata:
            extra_args["Metadata"] = {k: str(v) for k, v in metadata.items()}

        # Upload
        self.client.put_object(
            Bucket=self.bucket_name,
            Key=key,
            Body=content,
            **extra_args,
        )

        # Get object metadata
        response = self.client.head_object(Bucket=self.bucket_name, Key=key)

        return FileMetadata(
            key=key,
            size=size,
            content_type=content_type,
            etag=response.get("ETag", "").strip('"'),
            last_modified=response.get("LastModified", datetime.now(timezone.utc)).isoformat(),
        )

    async def delete_file(self, key: str) -> bool:
        """Delete a file from R2."""
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception:
            return False

    async def get_file(self, key: str) -> Optional[BinaryIO]:
        """Get a file stream from R2."""
        try:
            response = self.client.get_object(Bucket=self.bucket_name, Key=key)
            return response["Body"]
        except Exception:
            return None

    async def generate_presigned_url(
        self,
        key: str,
        expiration: int = 3600,
        method: str = "GET",
    ) -> Optional[str]:
        """Generate a presigned URL for R2."""
        try:
            if method == "GET":
                url = self.client.generate_presigned_url(
                    "get_object",
                    Params={"Bucket": self.bucket_name, "Key": key},
                    ExpiresIn=expiration,
                )
            elif method == "PUT":
                url = self.client.generate_presigned_url(
                    "put_object",
                    Params={"Bucket": self.bucket_name, "Key": key},
                    ExpiresIn=expiration,
                )
            else:
                return None
            return url
        except Exception:
            return None

    async def file_exists(self, key: str) -> bool:
        """Check if a file exists in R2."""
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception:
            return False