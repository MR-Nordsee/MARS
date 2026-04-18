import os
import services.Helper
import models.App_Repository_S3 as App_Repository
import services.Application_API
import services.Installomator_Helper
import subprocess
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

# Prepare Installomator Repo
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
    app_name = item.get("Installomator_AppName").lower()
    logger.info("Checking app updates for %s", app_name)
    if not app_name in label_list:
        logger.warning("Software label %s not found in Labels.txt", app_name)
        continue
    # Get Version from Installomator and compare with Notify_Over_Version
    app_version = services.Installomator_Helper.get_newestAppVersion(app_name)
    if app_version == "0.0.0":
        logger.error(f"Error while fetching the newest version for {app_name}")
        continue
    if Version(app_version) <= Version(item.get("Notify_Over_Version")):
        logger.info(f"No update needed for {app_name}. Current version: {app_version}, Notify_Over_Version: {item.get('Notify_Over_Version')}")
        continue
    # check if version in UEM is already uploaded
    uem_app_infos = services.Application_API.get_appinfo(item.get("UEM_AppID"))
    if not uem_app_infos:
        logger.error(f"Error while fetching UEM app info for {app_name}")
        continue
    if Version(app_version) <= Version(uem_app_infos.get("version", "0.0.0")):
        logger.info(f"Version {app_version} for {app_name} is already uploaded in UEM. Current UEM version: {uem_app_infos.get('version', '0.0.0')}")
        continue
    # Check if version is on storage
    repo = App_Repository.AppRepository()
    if not repo.exists(app_name, app_version):
        # if not on storage add to sw-download.json
        logger.info(f"{app_name} version {app_version} does NOT exist in the repository.")
        software_target_list = services.Helper.read_json(json_filepath)
        if isinstance(software_target_list, list):
            if not app_name in software_target_list:
                software_target_list.append(app_name)
                services.Helper.write_json(software_target_list, json_filepath)
                logger.info(f"{app_name} added to {json_filepath}")
            else:
                logger.info(f"{app_name} already in {json_filepath}")
        else:
            logger.error(f"Error: {json_filepath} does not contain a list.")
        continue
    
    # Check if there is a branch present for this update already
    subprocess.run(["git", "fetch", "--all", "--prune"], check=True)
    subprocess.run(["git", "checkout", "main"], check=True)
    # list remote branches and check if Update/{app_name} exists
    result = subprocess.run(
            ["git", "branch", "-r"],
            check=True,
            capture_output=True,
            text=True,
        )
    branches = []
    for line in result.stdout.splitlines():
        line = line.strip()
        # skip empty lines
        if not line:
            continue
        # skip the HEAD pointer line
        if "->" in line:
            continue
        # remove the "origin/" prefix
        if line.startswith("origin/"):
            line = line[len("origin/"):]

        branches.append(line)
    #print(f"Existing branches: {branches}")
    if f"Update/{app_name.lower()}" in branches:
        logger.info(f"{app_name} already has a update branch")
        continue
    
    # All Checks passed, set doupdate to true and commit changes to new branch
    logger.info(f"All checks passed for {app_name}, setting DoUpdate to true and creating branch.")
    item["DoUpdate"] = True
    services.Helper.write_json(appinfo_list, appinfo_filepath)

    # Create branch and commit changes
    subprocess.run(["git", "checkout", "-b", f"Update/{app_name.lower()}"], check=True)
    subprocess.run(["git", "add", str(appinfo_filepath)], check=True)
    subprocess.run(["git", "commit", "-m", f"Add Update Trigger for {app_name}"], check=True)