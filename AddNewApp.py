import os
import services.Helper
import models.App_Repository_S3 as App_Repository
import services.API_Helper
import services.Application_API
import services.Installomator_Helper
import models.App_Infos
import plistlib
from packaging.version import Version

from services.Logger import get_logger

logger = get_logger(__name__)

from pathlib import Path
from dotenv import load_dotenv

load_dotenv(override=True)

app_name = os.getenv("APP_NAME", "").lower()
override_app_name = os.getenv("OVERRIDE_APP_NAME", "")
uem_ogid = int(os.getenv("UEM_OGID", ""))
json_filepath = os.getenv("DOWNLOADTARGET_JSON", "")
appinfo_filepath = os.getenv("APPLIST_JSON", "")
installomator_repo_url = os.getenv("INSTALLOMATOR_REPO_URL", "")
installomator_repo_username = os.getenv("INSTALLOMATOR_REPO_USERNAME", "")
installomator_repo_password = os.getenv("INSTALLOMATOR_REPO_PASSWORD", "")
installomator_repo_branch = os.getenv("INSTALLOMATOR_REPO_BRANCH", "main")
installomator_file_path = Path("Installomator").resolve()

logger.info(
    "Starting AddNewApp workflow app_name=%s override_app_name=%s uem_ogid=%s json_filepath=%s appinfo_filepath=%s",
    app_name,
    override_app_name,
    uem_ogid,
    json_filepath,
    appinfo_filepath,
)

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

with open(f"{installomator_file_path}/Labels.txt", "r", encoding="utf-8") as f:
    label_list = f.read()

if not app_name in label_list:
    logger.error("Software label not found in Labels.txt")
    quit("Software label not found in Labels.txt")

app_version = services.Installomator_Helper.get_newestAppVersion(app_name)
if app_version == "0.0.0":
    logger.error("Error while fetching the newest version")
    quit("Error while fetching the newest version")

appinfo_list = services.Helper.read_json(appinfo_filepath)
logger.debug("Loaded appinfo list from %s type=%s", appinfo_filepath, type(appinfo_list).__name__)

if isinstance(appinfo_list, list):
    exists = any(
                item.get("Installomator_AppName") == app_name
                and item.get("UEM_OG_ID") == uem_ogid
                and item.get("Override_AppName") == override_app_name
                for item in appinfo_list
            )
    if exists:
        quit(f"{app_name} in OG {uem_ogid} with override name {override_app_name} already in {appinfo_filepath} Assume app is already in UEM, skipping creation.")

repo = App_Repository.AppRepository()

if not repo.exists(app_name, app_version):
    logger.info("%s version %s does NOT exist in the repository.", app_name, app_version)
    software_target_list = services.Helper.read_json(json_filepath)
    logger.debug("Loaded software target list from %s type=%s", json_filepath, type(software_target_list).__name__)
    if isinstance(software_target_list, list):
        if not app_name in software_target_list:
            software_target_list.append(app_name)
            services.Helper.write_json(software_target_list, json_filepath)
            logger.info(f"{app_name} added to {json_filepath}")
        else:
            logger.error(f"{app_name} already in {json_filepath}")
            quit(f"{app_name} already in {json_filepath}")
    else:
        quit(f"Error: {json_filepath} does not contain a list.")
else:
    logger.info(f"{app_name} version {app_version} exists in the repository. Starting download...")
    files = repo.download_all(app_name, app_version, Path("Downloads"))

    paths = [Path(p) for p in files]

    if len(paths) > 2:
        quit("Too many files. Expected only the Installer and .plist file.")

    pkgInfo_path = next((p for p in paths if p.suffix == ".plist"))
    app_path = next((p for p in paths if p.suffix != ".plist"))
    if override_app_name:
        logger.info(f"Overriding app name in pkgInfo from {app_name} to {override_app_name}")
        with open(pkgInfo_path, "r", encoding="utf-8") as f:
            pkgInfo = f.read()
        app_metadata = plistlib.loads(pkgInfo)
        app_metadata["name"] = override_app_name
        plist_bytes = plistlib.dumps(app_metadata, fmt=plistlib.FMT_XML)
        with open(pkgInfo_path, "wb") as f:
            f.write(plist_bytes)
    
    logger.info(f"Start uploading {app_path} and {pkgInfo_path} to {services.API_Helper.api_base_url} in OG {uem_ogid}")
    metadata_blob = services.API_Helper.upload_blob(uem_ogid,pkgInfo_path)
    app_blob = services.API_Helper.upload_blob(uem_ogid,app_path)
    response = services.Application_API.new_macosapp(uem_ogid,metadata_blob[1],app_blob[1],app_version)
    #response = 12345 #remove after testing
    if response != 0:
        logger.info(f"Successfully created new macOS App in UEM: {app_name} version {app_version} in OG {uem_ogid} with Application ID {response}")
        appinfo_item = models.App_Infos.appinfo(
            Installomator_AppName=app_name,
            UEM_OG_ID=uem_ogid,
            UEM_AppID=response,
            Notify_Over_Version=Version(app_version),
            Override_AppName=override_app_name,
            DoUpdate=False
        )
        if isinstance(appinfo_list, list):
            appinfo_list.append(appinfo_item.to_json_dict())
            services.Helper.write_json(appinfo_list, appinfo_filepath)
            logger.info(f"{app_name} added to {appinfo_filepath}")
        else:
            quit(f"Error: {appinfo_filepath} does not contain a list.")
    else:
        quit(f"Failed to create new macOS App in UEM: {app_name} version {app_version}")