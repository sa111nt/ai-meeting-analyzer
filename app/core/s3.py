import logging
from contextlib import asynccontextmanager

import aioboto3

from app.config import settings

logger = logging.getLogger(__name__)


class S3Client:
    def __init__(self):
        self.session = aioboto3.Session()
        self.bucket = settings.s3_bucket_name
        self._client_kwargs = {
            "service_name": "s3",
            "endpoint_url": settings.s3_endpoint_url,
            "aws_access_key_id": settings.s3_access_key,
            "aws_secret_access_key": settings.s3_secret_key,
            "region_name": settings.s3_region,
        }

    @asynccontextmanager
    async def get_client(self):
        async with self.session.client(**self._client_kwargs) as client:
            yield client

    async def ensure_bucket_exists(self):
        try:
            async with self.get_client() as client:
                try:
                    await client.head_bucket(Bucket=self.bucket)
                except Exception:
                    logger.info(f"Creating bucket {self.bucket}...")
                    await client.create_bucket(Bucket=self.bucket)
                    logger.info(f"Bucket {self.bucket} created successfully.")
        except Exception as e:
            logger.error(f"Error ensuring bucket exists: {e}")
            raise

    async def upload_file(self, file_obj, object_name: str) -> str:
        async with self.get_client() as client:
            await client.upload_fileobj(file_obj, self.bucket, object_name)
        return object_name


s3_client = S3Client()
