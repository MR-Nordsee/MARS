"""
Installomator helper utilities for version detection, download, and metadata creation.

This module wraps the external Zsh scripts used by Installomator and provides
file paths and metadata generation for app downloads.
"""

import subprocess
from pathlib import Path
from dotenv import load_dotenv

from services.Logger import get_logger

load_dotenv(override=True)
script_dir = Path(__file__).resolve().parent

logger = get_logger(__name__)


def get_newestAppVersion(label: str) -> str:
    zsh_script = script_dir / "CheckNewVersion.zsh"
    command = ["zsh", "-c", f"{zsh_script} '{label}'"]
    logger.debug("Checking newest app version for label=%s using script=%s", label, zsh_script)
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
        version = result.stdout.strip()
        logger.debug("Newest version for %s: %s", label, version)
        return version
    except subprocess.CalledProcessError as exc:
        logger.error(
            "Error while getting newest app version for %s: exit_code=%s stderr=%s",
            label,
            exc.returncode,
            exc.stderr.strip(),
        )
        return "0.0.0"
    except Exception as exc:
        logger.error("Unexpected error while getting newest app version for %s: %s", label, exc)
        return "0.0.0"
    
def download_newestAppVersion(label: str) -> tuple[str, str, str]:
    """Download the newest Installomator version and return path metadata."""
    zsh_script = script_dir / "DownloadNewVersion.zsh"
    command = ["zsh", "-c", f"{zsh_script} '{label}'"]
    logger.debug("Downloading newest app version for label=%s using script=%s", label, zsh_script)
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
        lines = result.stdout.strip().splitlines() 
        filepath = lines[0] if len(lines) > 0 else "" 
        app_name = lines[1] if len(lines) > 1 else ""
        filename = lines[2] if len(lines) > 2 else ""
        logger.debug(
            "DownloadNewVersion output label=%s filepath=%s app_name=%s filename=%s",
            label,
            filepath,
            app_name,
            filename,
        )
        return filepath, app_name, filename
    except subprocess.CalledProcessError as exc:
        logger.error(
            "Error downloading newest app version for %s: exit_code=%s stderr=%s",
            label,
            exc.returncode,
            exc.stderr.strip(),
        )
        return "","",""
    except Exception as e:
        logger.error("Unexpected error downloading newest app version for %s: %s", label, e)
        return "","",""
    
def create_munkiMetaData(file_path: Path) -> str:
    """Generate Munki pkginfo metadata for a downloaded installer."""
    munkipkginfo_exec = script_dir / "makepkginfo"
    command = [f"{munkipkginfo_exec}", f"{file_path}"]
    logger.debug("Creating Munki metadata for file=%s using executable=%s", file_path, munkipkginfo_exec)
    try:
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
        pkginfo = result.stdout.strip()
        pkgexport_path = f"{script_dir.parent}/Installomator/{file_path.stem}.plist"
        with open(pkgexport_path, "w", encoding="utf-8") as f:
            f.write(pkginfo)
        return pkgexport_path
    except subprocess.CalledProcessError as exc:
        logger.error(
            "Error creating Munki metadata for %s: exit_code=%s stderr=%s",
            file_path,
            exc.returncode,
            exc.stderr.strip(),
        )
        return ""
    except Exception as exc:
        logger.error("Unexpected error creating Munki metadata for %s: %s", file_path, exc)
        return ""