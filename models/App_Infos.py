"""
Data model definitions for application information stored in applist.json.

This module defines the application metadata structure used by the UEM
and Installomator workflows.
"""

from dataclasses import dataclass, asdict
from typing import Optional
from packaging.version import Version

@dataclass
class appinfo:
    """
    Application information entry for the UEM / Installomator workflow.

    Attributes:
        Installomator_AppName: Installomator label name for the app.
        UEM_OG_ID: Workspace ONE UEM Organization Group ID.
        UEM_AppID: Workspace ONE UEM internal application ID.
        Notify_Over_Version: Version threshold for update notification.
        Override_AppName: Optional override for the application display name.
        DoUpdate: Optional flag that marks the app for an update workflow.
    """
    Installomator_AppName: str
    UEM_OG_ID: int
    UEM_AppID: int
    Notify_Over_Version: Version = Version("0.0.0")
    Override_AppName: Optional[str] = ""
    DoUpdate: Optional[bool] = False

    def to_json_dict(self):
        """Convert the dataclass into a JSON-serializable dictionary."""
        d = asdict(self)
        d["Notify_Over_Version"] = str(self.Notify_Over_Version)
        return d