import os
from uuid import UUID
import services.Helper
import models.App_Repository_S3 as App_Repository
import services.API_Helper
import services.Application_API
import services.Installomator_Helper
import plistlib
from packaging.version import Version

from pathlib import Path
from dotenv import load_dotenv

from services.Logger import get_logger

logger = get_logger(__name__)

load_dotenv(override=True)

json_filepath = os.getenv("DOWNLOADTARGET_JSON", "")
appinfo_filepath = os.getenv("APPLIST_JSON", "")
installomator_repo_url = os.getenv("INSTALLOMATOR_REPO_URL", "")
installomator_repo_username = os.getenv("INSTALLOMATOR_REPO_USERNAME")
installomator_repo_password = os.getenv("INSTALLOMATOR_REPO_PASSWORD")
installomator_repo_branch = os.getenv("INSTALLOMATOR_REPO_BRANCH", "main")
installomator_file_path = Path("Installomator").resolve()

logger.info(f"Installomator Repo URL: {installomator_repo_url}")
logger.info(f"Installomator Repo Branch: {installomator_repo_branch}")

if not installomator_file_path.exists(): #remove after testing
    services.Helper.clone_repo(
        repo_url=installomator_repo_url,
        destination=installomator_file_path,
        branch=installomator_repo_branch,
        username=installomator_repo_username,
        password=installomator_repo_password,
    )

if installomator_file_path.exists():
    logger.info("Download successful, Installomator folder exists.")
else:
    logger.error("Installomator Folder does NOT exist.")
    quit("Installomator Folder does NOT exist.")

# do prechecks
appinfo_list = services.Helper.read_json(appinfo_filepath)
logger.info("Loaded app info list from %s", appinfo_filepath)
logger.debug("App info list type=%s", type(appinfo_list).__name__)

if not isinstance(appinfo_list, list):
    logger.error("Appinfo JSON file %s does not contain a list.", appinfo_filepath)
    quit("Appinfo List does NOT exist.")

with open(f"{installomator_file_path}/Labels.txt", "r", encoding="utf-8") as f:
    label_list = f.read()

# For each App in applist.json
for item in appinfo_list:
    app_name = item.get("Installomator_AppName", "").lower()
    override_app_name = item.get("Override_AppName", "")
    uem_ogid = item.get("UEM_OG_ID", 0)
    uem_appid = item.get("UEM_AppID", 0)
    if not app_name in label_list:
        logger.warning(f"Software label {app_name} not found in Labels.txt")
        continue

    app_version = services.Installomator_Helper.get_newestAppVersion(app_name)
    if app_version == "0.0.0":
        logger.error(f"Error while fetching the newest version for {app_name}")
        continue

    repo = App_Repository.AppRepository()
    logger.debug("Using repository endpoint=%s for app=%s version=%s", repo.endpoint_url, app_name, app_version)
    if not repo.exists(app_name, app_version):
        logger.error("App not in storage %s: %s", app_name, app_version)
        continue


    # if we are here, the app exists in the repository and can be downloaded and uploaded to UEM
    logger.info("%s version %s exists in the repository. Starting download...", app_name, app_version)
    files = repo.download_all(app_name, app_version, Path("Downloads"))

    paths = [Path(p) for p in files]

    if len(paths) > 2:
        logger.error("Too many files. Expected only the Installer and .plist file.")
        continue

    pkgInfo_path = next((p for p in paths if p.suffix == ".plist"))
    app_path = next((p for p in paths if p.suffix != ".plist"))
    with open(pkgInfo_path, "r", encoding="utf-8") as f:
        pkgInfo = f.read()
        app_metadata = plistlib.loads(pkgInfo)
    if not override_app_name == "":
        logger.info(f"Overriding app name in pkgInfo from {app_name} to {override_app_name}")
        app_metadata["name"] = override_app_name

    logger.info(f"Successfully downloaded {app_name} version {app_version} from repository. Takeover Infornmation from UEM...")
    # Merge Info from UEM to the pkgInfo.plist
    og_uuid = services.API_Helper.get_oginfo(uem_ogid).get("Uuid")
    app_uuid = services.Application_API.get_appinfo(uem_appid).get("uuid")
    uem_app_metadata = services.Application_API.get_appmetadata(UUID(str(app_uuid)), UUID(str(og_uuid)))
    uem_app_metadata = plistlib.loads(uem_app_metadata)
    logger.debug("Loaded UEM app metadata for app_uuid=%s og_uuid=%s keys=%s", app_uuid, og_uuid, list(uem_app_metadata.keys()))
    takeover_items = ["uninstall_method", "uninstallable", "installcheck_script", "uninstallcheck_script", "preinstall_script", "postinstall_script", "preuninstall_script", "postuninstall_script", "uninstall_script", "RestartAction", "blocking_applications", "unattended_install", "unattended_uninstall"]
    for takeover in takeover_items:
        if takeover in uem_app_metadata and uem_app_metadata[takeover] is not None:
            logger.info(f"Taking over {takeover} from UEM app metadata to pkgInfo")
            app_metadata[takeover] = uem_app_metadata[takeover]

    plist_bytes = plistlib.dumps(app_metadata, fmt=plistlib.FMT_XML)
    with open(pkgInfo_path, "wb") as f:
        f.write(plist_bytes)
    
    logger.info(f"Start uploading {app_path} and {pkgInfo_path} to {services.API_Helper.api_base_url} in OG {uem_ogid}")
    metadata_blob = services.API_Helper.upload_blob(uem_ogid,pkgInfo_path)
    app_blob = services.API_Helper.upload_blob(uem_ogid,app_path)
    response = services.Application_API.new_macosapp(uem_ogid,metadata_blob[1],app_blob[1],app_version)

    if response != 0:
        logger.info(f"Successfully created new macOS App in UEM: {app_name} version {app_version} in OG {uem_ogid} with Application ID {response}")
        item["UEM_AppID"] = response
        item["Notify_Over_Version"] = str(Version(app_version))
        item["DoUpdate"] = False
    else:
        logger.error(f"Failed to create new macOS App in UEM: {app_name} version {app_version}")

logger.info("All apps processed. Update applist.json")
services.Helper.write_json(appinfo_list, appinfo_filepath)
