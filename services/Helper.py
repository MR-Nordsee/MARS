"""
General helper utilities for file and Git operations.

This module contains JSON helpers, grouping utilities, and a simple Git clone
wrapper used by multiple scripts in the workflow.
"""

import json
import subprocess
import shutil
from pathlib import Path
from typing import Any, Optional, Union
from collections import defaultdict

from services.Logger import get_logger

logger = get_logger(__name__)


def write_json(data: Union[dict[str, Any], list[dict[str, Any]]], json_filepath: str) -> None:
    """Write JSON-serializable data to a file."""
    path = Path(json_filepath)
    logger.debug("Writing JSON to %s", path)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


def read_json(json_filepath: str) -> Union[dict[str, Any], list[Any]]:
    """Read JSON from a file and return parsed Python data.

    Returns an empty dict if the file is missing or invalid.
    """
    path = Path(json_filepath).resolve()
    if not path.exists():
        logger.debug("JSON file does not exist: %s", path)
        return {}
    
    with path.open("r", encoding="utf-8") as f:
        try:
            data = json.load(f)
            logger.debug("Read JSON from %s type=%s", path, type(data).__name__)
            return data
        except json.JSONDecodeError as exc:
            logger.error("Failed to parse JSON file %s: %s", path, exc)
            return {}


def group_by_appname(items: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    """Group a list of app dictionaries by their Installomator_AppName."""
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for item in items:
        appname = item.get("Installomator_AppName")
        if appname:
            grouped[appname].append(item)

    return dict(grouped)


class GitError(Exception):
    """Raised when a Git helper operation fails."""
    pass


def clone_repo(
    repo_url: str,
    destination: Path,
    branch: Optional[str] = None,
    username: Optional[str] = None,
    password: Optional[str] = None,
) -> None:
    """Clone a Git repository into a local destination folder.

    Uses optional branch selection and supports HTTPS credential injection for
    username/password authentication.
    """

    if shutil.which("git") is None:
        raise GitError("git executable not found in PATH.")

    url = repo_url
    if username and password:
        if repo_url.startswith("https://"):
            # Inject credentials directly into the HTTPS URL for git clone.
            url = repo_url.replace(
                "https://",
                f"https://{username}:{password}@",
                1
            )
        else:
            raise GitError("Username/password authentication only supported for HTTPS URLs.")

    cmd = ["git", "clone", url, str(destination)]
    if branch:
        cmd.extend(["--branch", branch])

    redacted_url = url if not (username or password) else "<redacted>"
    logger.info("Cloning git repository from %s to %s", redacted_url, destination)
    logger.debug("Running git clone command: %s", ' '.join(cmd))
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        logger.error(
            "Failed to clone repository from %s: exit_code=%s stderr=%s",
            redacted_url,
            exc.returncode,
            exc.stderr.strip(),
        )
        raise GitError(f"Failed to clone repository: {exc}") from exc
