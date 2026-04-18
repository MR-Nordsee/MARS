"""
RequestHeader produces authorization headers for Workspace ONE UEM API calls.

The header produced by this module includes:
- aw-tenant-code: API key
- Content-Type
- Accept
- Authorization: Basic auth using configured username/password
"""

import os
from base64 import b64encode
from urllib.parse import quote
from dotenv import load_dotenv

from services.Logger import get_logger

load_dotenv(override=True)
logger = get_logger(__name__)
aw_tenant_code = os.getenv("WORKSPACE_ONE_API_KEY", "")
api_username = os.getenv("WORKSPACE_ONE_API_USER", "")
api_password = os.getenv("WORKSPACE_ONE_API_PASSWORD", "")

class RequestHeader:
    """Build and expose a standard Workspace ONE API request header."""

    def __init__(self, content_type='application/json', accept_header='application/json;version=1'):
        """
        Construct the request header dictionary.

        :param content_type: HTTP Content-Type header value.
        :param accept_header: HTTP Accept header value.
        """

        if not all([aw_tenant_code, api_username, api_password]):
            logger.error("Workspace ONE API credentials are not fully configured in environment variables.")

        self.header: dict = {'aw-tenant-code': aw_tenant_code,
                             'Content-Type': content_type,
                             'Accept': accept_header,
                             'Authorization': 'Basic ' + b64encode(f"{api_username}:{api_password}".encode("utf-8")).decode("ascii")
                             }