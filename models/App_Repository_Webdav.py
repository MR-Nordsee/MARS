"""
WebDAV repository backend for storing and retrieving application assets.

This module provides a simple wrapper around a WebDAV server that stores files
under /app/version/ directories.
"""

from webdav4.client import Client
from pathlib import Path
import os
from typing import List
from dotenv import load_dotenv

from services.Logger import get_logger

logger = get_logger(__name__)

load_dotenv(override=True)
webdav_hostname = os.getenv("WEBDAV_HOSTNAME", "")
webdav_login = os.getenv("WEBDAV_LOGIN", "")
webdav_password = os.getenv("WEBDAV_PASSWORD", "")

if not all([webdav_hostname, webdav_login, webdav_password]):
    raise ValueError("WEBDAV environment variables must be set")


class AppRepository:
    """WebDAV-backed storage helper for application version assets."""

    def __init__(self):
        hostname = webdav_hostname
        if hostname is None:
            raise ValueError("WEBDAV_HOSTNAME environment variable is not set")
        if webdav_login is None:
            raise ValueError("WEBDAV_LOGIN environment variable is not set")
        if webdav_password is None:
            raise ValueError("WEBDAV_PASSWORD environment variable is not set")
        hostname = hostname.rstrip("/")
        self.client = Client(hostname, auth=(webdav_login, webdav_password))
        self.endpoint_url = webdav_hostname
        logger.debug("Initialized WebDAV repository endpoint=%s", self.endpoint_url)

    def _remote_dir(self, app: str, version: str) -> str:
        """Build the remote WebDAV directory path for an app/version."""
        remote_dir = f"/{app}/{version}/"
        logger.debug("Built WebDAV remote directory=%s app=%s version=%s", remote_dir, app, version)
        return remote_dir

    # ------------------------------------------------------------
    # Check if an app/version exists
    # ------------------------------------------------------------
    def exists(self, app: str, version: str, *filename: str) -> bool:  # Is Case sensitive!
        """Return True if the app/version or specific file exists on WebDAV."""
        remote_dir = self._remote_dir(app.lower(), version)
        if filename:
            remote_dir += filename[0]

        logger.debug("Checking WebDAV existence for path=%s", remote_dir)
        try:
            exists = self.client.exists(remote_dir)
            logger.debug("WebDAV exists=%s path=%s", exists, remote_dir)
            return exists
        except Exception as e:
            logger.error("WebDAV exists check failed for %s: %s", remote_dir, e)
            return False

    # ------------------------------------------------------------
    # Download all files for an app/version
    # ------------------------------------------------------------
    def download_all(self, app: str, version: str, local_dir: Path) -> List[Path]:
        """Download every file stored under the WebDAV app/version directory."""
        remote_dir = self._remote_dir(app.lower(), version)

        logger.debug("Downloading all WebDAV files for app=%s version=%s from %s to %s", app, version, remote_dir, local_dir)
        files = self.client.ls(remote_dir)
        files = files if isinstance(files, list) else [files]
        downloaded = []

        for file in files:
            if isinstance(file, dict):
                if Path(file["name"]).name.startswith("."):  # Ignore hidden files like .DS_Store
                    continue
                else:
                    filename = str(Path(file["name"]).name)
                    remote_path = remote_dir + filename
                    local_path = Path(local_dir / filename)
                    local_path.parent.mkdir(parents=True, exist_ok=True)

                    try:
                        self.client.download_file(from_path=remote_path, to_path=local_path.resolve())
                        downloaded.append(local_path.resolve())
                        logger.debug("Downloaded WebDAV file=%s to %s", remote_path, local_path)
                    except Exception as e:
                        logger.error("Failed to download WebDAV file=%s: %s", remote_path, e)
                        raise

        return downloaded

    # ------------------------------------------------------------
    # Upload a single file to an app/version folder
    # ------------------------------------------------------------
    def upload_file(self, app: str, version: str, local_file: Path):
        """Upload a local file into the WebDAV repository for the given app/version."""
        app = app.lower()
        try:
            self.client.ls(f"/{app}")
        except Exception:
            self.client.mkdir(f"/{app}")
            logger.debug("Created WebDAV app directory=/%s", app)

        try:
            self.client.ls(f"/{app}/{version}")
        except Exception:
            self.client.mkdir(f"/{app}/{version}")
            logger.debug("Created WebDAV version directory=/%s/%s", app, version)

        remote_dir = self._remote_dir(app, version)
        remote_path = remote_dir + local_file.name
        logger.debug("Uploading local file=%s to WebDAV path=%s", local_file, remote_path)

        self.client.upload_file(from_path=local_file, to_path=remote_path, overwrite=True)
        logger.debug("Uploaded local file=%s to WebDAV path=%s", local_file, remote_path)

        return remote_path

    # ------------------------------------------------------------
    # Delete a single file or folder
    # ------------------------------------------------------------
    def delete_file(self, app: str, version: str, *filename: str) -> bool:
        """Delete a specific file or the entire app/version directory on WebDAV."""
        remote_dir = self._remote_dir(app.lower(), version)
        if filename:
            remote_dir += filename[0]

        logger.debug("Deleting WebDAV path=%s", remote_dir)
        try:
            self.client.remove(remote_dir)
            logger.debug("Deleted WebDAV path=%s", remote_dir)
            return True
        except Exception as e:
            logger.error("Failed to delete WebDAV path=%s: %s", remote_dir, e)
            return False
