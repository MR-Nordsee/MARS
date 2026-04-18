"""
S3 repository backend for packaging and distributing application assets.

This module provides a small wrapper around boto3 that stores files in
application/version folders inside an S3-compatible bucket.
"""

import os
from pathlib import Path
from typing import List

import boto3
import botocore.exceptions
from dotenv import load_dotenv

from services.Logger import get_logger

logger = get_logger(__name__)

load_dotenv(override=True)

S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "")
S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", "")
S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "")
#S3_REGION_NAME = os.getenv("S3_REGION_NAME", "local")

if not all([S3_ENDPOINT_URL, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY, S3_BUCKET_NAME]):
    raise ValueError(
        "S3 environment variables must be set: "
        "S3_ENDPOINT_URL, S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY, S3_BUCKET_NAME"
    )


class AppRepository:
    """S3-backed storage helper for app version assets."""

    def __init__(self):
        self.bucket = S3_BUCKET_NAME
        self.endpoint_url = S3_ENDPOINT_URL
        self.client = boto3.client(
            "s3",
            endpoint_url=S3_ENDPOINT_URL,
            aws_access_key_id=S3_ACCESS_KEY_ID,
            aws_secret_access_key=S3_SECRET_ACCESS_KEY,
            #region_name=S3_REGION_NAME,
        )
        logger.debug("Initialized S3 repository bucket=%s endpoint=%s", self.bucket, self.endpoint_url)

    def _object_key(self, app: str, version: str, filename: str = "") -> str:
        """Build the S3 object key for an app/version path, optionally including a filename."""
        app_name = app.lower().strip("/")
        version_name = version.strip("/")
        key = f"{app_name}/{version_name}/"
        object_key = key + filename.lstrip("/") if filename else key
        logger.debug(
            "Built S3 object key=%s app=%s version=%s filename=%s",
            object_key,
            app,
            version,
            filename,
        )
        return object_key

    # ------------------------------------------------------------
    # Check if an app/version exists
    # ------------------------------------------------------------
    def exists(self, app: str, version: str, *filename: str) -> bool:
        """Return True if the specified S3 app/version or single filename exists."""
        key = self._object_key(app, version, filename[0]) if filename else self._object_key(app, version)

        if filename:
            try:
                self.client.head_object(Bucket=self.bucket, Key=key)
                logger.debug("S3 object exists: %s", key)
                return True
            except botocore.exceptions.ClientError as e:
                status_code = int(e.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0))
                if status_code == 404:
                    logger.debug("S3 object not found: %s", key)
                    return False
                logger.error("S3 head_object failed for %s: %s", key, e)
                return False

        response = self.client.list_objects_v2(Bucket=self.bucket, Prefix=key, MaxKeys=1)
        exists = bool(response.get("Contents"))
        logger.debug("S3 prefix exists=%s prefix=%s", exists, key)
        return exists

    # ------------------------------------------------------------
    # Download all files for an app/version
    # ------------------------------------------------------------
    def download_all(self, app: str, version: str, local_dir: Path) -> List[Path]:
        """Download every file stored under the app/version prefix to a local directory."""
        prefix = self._object_key(app, version)
        paginator = self.client.get_paginator("list_objects_v2")
        page_iterator = paginator.paginate(Bucket=self.bucket, Prefix=prefix)

        downloaded: List[Path] = []
        local_dir = Path(local_dir)

        logger.debug("Downloading all S3 files for app=%s version=%s prefix=%s into %s", app, version, prefix, local_dir)

        for page in page_iterator:
            for obj in page.get("Contents", []):
                key = obj["Key"]
                if key.endswith("/"):
                    # Skip folder markers in S3 listing.
                    continue

                filename = Path(key).name
                if filename.startswith("."):
                    # Ignore hidden files like .DS_Store.
                    continue

                local_path = local_dir / filename
                local_path.parent.mkdir(parents=True, exist_ok=True)
                try:
                    self.client.download_file(self.bucket, key, str(local_path.resolve()))
                    downloaded.append(local_path.resolve())
                    logger.debug("Downloaded S3 object=%s to %s", key, local_path)
                except botocore.exceptions.ClientError as e:
                    logger.error("Failed to download S3 object=%s: %s", key, e)
                    raise

        return downloaded

    # ------------------------------------------------------------
    # Upload a single file to an app/version folder
    # ------------------------------------------------------------
    def upload_file(self, app: str, version: str, local_file: Path):
        """Upload a local file to the configured S3 app/version folder."""
        key = self._object_key(app, version, local_file.name)
        logger.debug("Uploading local file=%s to S3 key=%s", local_file, key)
        self.client.upload_file(str(local_file), self.bucket, key)
        logger.debug("Uploaded local file=%s to S3 key=%s", local_file, key)
        return f"/{key}"

    # ------------------------------------------------------------
    # Delete a single file or folder
    # ------------------------------------------------------------
    def delete_file(self, app: str, version: str, *filename: str) -> bool:
        """Delete either a single file or all files under an app/version prefix."""
        prefix = self._object_key(app, version)
        if filename:
            key = self._object_key(app, version, filename[0])
            try:
                self.client.delete_object(Bucket=self.bucket, Key=key)
                logger.debug("Deleted S3 object=%s", key)
                return True
            except botocore.exceptions.ClientError as e:
                logger.error("Failed to delete S3 object=%s: %s", key, e)
                return False

        logger.debug("Deleting all S3 objects under prefix=%s", prefix)
        paginator = self.client.get_paginator("list_objects_v2")
        page_iterator = paginator.paginate(Bucket=self.bucket, Prefix=prefix)

        objects_to_delete = []
        for page in page_iterator:
            for obj in page.get("Contents", []):
                objects_to_delete.append({"Key": obj["Key"]})

        if not objects_to_delete:
            logger.debug("No S3 objects found for prefix=%s", prefix)
            return False

        deleted_count = 0
        while objects_to_delete:
            chunk = objects_to_delete[:1000]
            self.client.delete_objects(Bucket=self.bucket, Delete={"Objects": chunk})
            deleted_count += len(chunk)
            objects_to_delete = objects_to_delete[1000:]

        logger.debug("Deleted %d S3 objects for prefix=%s", deleted_count, prefix)
        return True
