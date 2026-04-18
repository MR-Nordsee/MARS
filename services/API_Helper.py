"""
API helper utilities for Workspace ONE UEM interaction.

This module contains lightweight wrapper functions for API calls that
read or upload binary content and organizational group metadata.
"""

import os
from pathlib import Path
from typing import Dict, Any

import requests
from dotenv import load_dotenv
from models.Request_Header import RequestHeader

from services.Logger import get_logger

logger = get_logger(__name__)

load_dotenv(override=True)
api_base_url = os.getenv("WORKSPACE_ONE_API_URL")

def get_oginfo(og_id: int) -> Dict[str, Any]:
    """
    Get information for Internal UEM Organization Group
    :param og_id: Organization Group ID
    :return: Organization Group Information as JSON
    """

    headers = RequestHeader().header
    url = f"{api_base_url}/system/groups/{og_id}"
    logger.debug("Requesting OG info for og_id=%s url=%s", og_id, url)

    try:
        response = requests.get(url, headers=headers)
        logger.debug("OG info response url=%s status=%s reason=%s", response.url, response.status_code, response.reason)

        if response.ok:
            return response.json()
        else:
            logger.error(
                "Failed to get Organization Group Details: HTTP %s - %s - %s",
                response.status_code,
                response.reason,
                response.text,
            )
            return {}

    except Exception as e:
        logger.error("Failed to get Organization Group Details for og_id=%s: %s", og_id, e)
        return {}


def upload_blob(og_id: int, file_path: Path) -> tuple[bool, int]:
    """
    Upload a file as a Workspace ONE blob.

    Parameters:
        og_id: ID of the Organization Group.
        file_path: Path to the local file to upload.

    Returns:
        Tuple of upload success flag and blob ID (0 if failed).
    """

    headers = RequestHeader().header
    
    ext = file_path.suffix.lower().lstrip(".")
    application_exts = {"pkg", "dmg", "exe", "msi", "zip"}
    # Determine API module type based on file extension.
    module_type = "Application" if ext in application_exts else "General"
    params = {
        'fileName': file_path.name,
        'organizationGroupId': og_id,
        'moduleType': module_type,
        'downloadfilefromlink': False
    }

    url = f"{api_base_url}/mam/blobs/uploadblob"
    logger.info("Uploading file=%s og_id=%s module_type=%s", file_path, og_id, module_type)
    logger.debug("Upload blob request url=%s params=%s headers=%s", url, params, {k: v for k, v in headers.items() if k.lower() != 'authorization'})

    try:
        with open(file_path, "rb") as f:
            response = requests.post(url, headers=headers, params=params, data=f)

        logger.debug("Upload blob response url=%s status=%s reason=%s", response.url, response.status_code, response.reason)

        if response.ok:
            return True, int(response.json()["Value"])
        else:
            logger.error(
                "Failed to upload Application Blob: HTTP %s - %s - %s",
                response.status_code,
                response.reason,
                response.text,
            )
            return False, 0

    except Exception as e:
        logger.error("Failed to upload Application Blob for file=%s: %s", file_path, e)
        return False, 0
    

def download_pblob(url: str, filename: str, target_dir: str, timeout: int = 60) -> Path:
    """
    Download a pblob (binary blob) from a URL and write it to disk.

    Parameters
    ----------
    url : str
        The full API URL to the blob (e.g. https://.../api/.../pblob/...).
    filename : str
        The filename to write (e.g. "icon.pblob" or "installer.pkg").
    target_dir : str
        Directory where the file should be written.
    timeout : int
        Request timeout in seconds.

    Returns
    -------
    Path
        The full path to the downloaded file.

    Raises
    ------
    requests.HTTPError
        If the server returns a non-200 status code.
    IOError
        If writing the file fails.
    """
    headers = RequestHeader().header
    target_path = Path(target_dir).expanduser().resolve()
    target_path.mkdir(parents=True, exist_ok=True)

    file_path = target_path / filename
    logger.debug("Downloading pblob from url=%s to %s timeout=%s", url, file_path, timeout)

    try:
        with requests.get(url, stream=True, timeout=timeout, headers=headers) as r:
            r.raise_for_status()  # fail early if API returns 4xx/5xx

            # Write binary stream to file
            with open(file_path, "wb") as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:  # skip keep-alive chunks
                        f.write(chunk)

        logger.debug("Downloaded pblob successfully to %s", file_path)
        return file_path
    except Exception as e:
        logger.error("Failed to download pblob from %s to %s: %s", url, file_path, e)
        raise


