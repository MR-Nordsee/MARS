"""
Workspace ONE application API helpers.

Contains functions to retrieve information about applications, query paged
results, fetch application metadata, and create new macOS applications.
"""

import json
import os
from typing import Dict, Any, List, Optional
from uuid import UUID

import requests
from dotenv import load_dotenv
from jsonpath_ng import parse

from services.Logger import get_logger
from models.Request_Header import RequestHeader

logger = get_logger(__name__)

load_dotenv(override=True)
api_base_url = os.getenv("WORKSPACE_ONE_API_URL")


def get_appinfo(app_id: int) -> Dict[str, Any]:
    """Return Workspace ONE application details for a given internal app ID."""
    headers = RequestHeader().header
    url = f"{api_base_url}/mam/apps/internal/{app_id}"
    logger.debug("Requesting application info for app_id=%s url=%s", app_id, url)

    try:
        response = requests.get(url, headers=headers)
        logger.debug("Application info response url=%s status=%s reason=%s", response.url, response.status_code, response.reason)

        if response.ok:
            return response.json()
        else:
            logger.error(
                "Failed to get Application Details: HTTP %s - %s - %s",
                response.status_code,
                response.reason,
                response.text,
            )
            return {}

    except Exception as e:
        logger.error("Failed to get Application Details for app_id=%s: %s", app_id, e)
        return {}


def get_appsfromOG(og_id: int) -> List[Dict[str, Any]]:
    """Return the list of Internal UEM applications for a given OG ID."""
    headers = RequestHeader().header
    base_url = f"{api_base_url}/mam/apps/search"
    logger.debug("Searching applications for og_id=%s url=%s", og_id, base_url)

    try:
        all_items = []
        page = 0
        while True:
            params = {
                'type': "App",
                'locationgroupid': og_id,
                'applicationtype': "Internal",
                'platform': "AppleOSX",
                'includeAppsFromChildOgs': False,
                'IncludeAppsFromParentOgs': False,
                'Page': page
            }
            logger.debug("Fetching app search page=%s params=%s", page, params)
            response = requests.get(base_url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()

            current_page = data.get("Page", data.get("page"))
            page_size = data.get("PageSize", data.get("pagesize"))
            total = data.get("Total")
            items = data.get("Application", [])

            # The Workspace ONE API returns application results under the
            # Application key, and paging information is used to collect all pages.
            all_items.extend(items)
            logger.debug(
                "App search response url=%s status=%s reason=%s items=%s total=%s",
                response.url,
                response.status_code,
                response.reason,
                len(items),
                total,
            )

            collected = (current_page + 1) * page_size
            if collected >= total:
                break
            page += 1

        logger.debug("Collected total application items=%s for og_id=%s", len(all_items), og_id)
        return all_items

    except Exception as e:
        logger.error("Failed to get application list for og_id=%s: %s", og_id, e)
        return []


def get_appmetadata(app_uuid: UUID, og_uuid: UUID) -> bytes:
    """Fetch the macOS application metadata plist from Workspace ONE."""
    headers = RequestHeader().header
    url = f"{api_base_url}/mam/groups/{og_uuid}/macos/apps/{app_uuid}/metadata"
    logger.debug("Requesting app metadata for app_uuid=%s og_uuid=%s url=%s", app_uuid, og_uuid, url)

    try:
        response = requests.get(url, headers=headers)
        logger.debug("App metadata response url=%s status=%s reason=%s", response.url, response.status_code, response.reason)

        if response.ok:
            return response.content
        else:
            logger.error(
                "Failed to get Application Metadata: HTTP %s - %s - %s",
                response.status_code,
                response.reason,
                response.text,
            )
            return b""

    except Exception as e:
        logger.error("Failed to get Application Metadata for app_uuid=%s og_uuid=%s: %s", app_uuid, og_uuid, e)
        return b""


def new_macosapp(og_id: int, metadata_blob_id: int, app_blob_id: int, app_version: str, icon_blob_id: Optional[int] = None) -> int:
    """Create a new macOS application in Workspace ONE using uploaded blob IDs."""
    headers = RequestHeader().header
    url = f"{api_base_url}/mam/groups/{og_id}/macos/apps"

    try:
        app_blob_ids = {
            'pkgInfoBlobId': metadata_blob_id,
            'applicationBlobId': app_blob_id,
            'applicationIconId': icon_blob_id,
            'version': app_version
        }
        if icon_blob_id is not None:
            app_blob_ids['applicationIconId'] = icon_blob_id

        payload = json.dumps(app_blob_ids)
        logger.info("Creating new macOS app in UEM og_id=%s app_version=%s", og_id, app_version)
        logger.debug("New macOS app payload=%s url=%s", app_blob_ids, url)

        response = requests.post(url, headers=headers, data=payload)
        logger.debug("New macOS app response url=%s status=%s reason=%s", response.url, response.status_code, response.reason)

        if response.ok:
            location = str(response.headers.get("Location"))
            application_id_str = location.rsplit("/", 1)[-1]
            application_id = int(application_id_str)
            logger.debug("Created macOS app id=%s location=%s", application_id, location)
            return application_id
        else:
            logger.error(
                "Failed to create macOS app: HTTP %s - %s - %s",
                response.status_code,
                response.reason,
                response.text,
            )
            return 0

    except Exception as e:
        logger.error("Failed to create macOS app for og_id=%s app_version=%s: %s", og_id, app_version, e)
        return 0


def get_application_by_id(applications: List[Dict[str, Any]], target_id: int) -> Dict[str, Any]:
    """Find an application dictionary by its numeric application ID."""
    for app in applications:
        id_field = app.get("Id")
        if isinstance(id_field, dict):
            id_value = id_field.get("Value")
        else:
            id_value = id_field
        if id_value == target_id:
            return app
    return {}
