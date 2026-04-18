import os
import services.Helper
import services.Installomator_Helper
import models.App_Repository_S3 as App_Repository
from pathlib import Path
from dotenv import load_dotenv

from services.Logger import get_logger

logger = get_logger(__name__)

load_dotenv(override=True)
json_filepath = os.getenv("DOWNLOADTARGET_JSON", "")
installomator_repo_url = os.getenv("INSTALLOMATOR_REPO_URL", "")
installomator_repo_username = os.getenv("INSTALLOMATOR_REPO_USERNAME", "")
installomator_repo_password = os.getenv("INSTALLOMATOR_REPO_PASSWORD", "")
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

with open(f"{installomator_file_path}/Labels.txt", "r", encoding="utf-8") as f:
    label_list = f.read()

repo = App_Repository.AppRepository()
logger.debug("Initialized repository endpoint=%s", repo.endpoint_url)

software_target_list = services.Helper.read_json(json_filepath)
logger.info("Loaded download target list from %s", json_filepath)
logger.debug("Download target list type=%s length=%s", type(software_target_list).__name__, len(software_target_list) if isinstance(software_target_list, list) else 0)
output_software_target_list = software_target_list.copy()
if isinstance(software_target_list, list) and isinstance(output_software_target_list, list):
    for softwarename in software_target_list:
        softwarename = softwarename.lower()
        logger.info(f"Start Workflow for {softwarename}")
        if not softwarename in label_list:
            logger.warning("Software label %s not found in Labels.txt, skipping.", softwarename)
            output_software_target_list.remove(softwarename)
            continue
        software_version = services.Installomator_Helper.get_newestAppVersion(softwarename)
        logger.info("Newest version for %s is %s", softwarename, software_version)
        logger.info("Start downloading app and creating pkginfo for %s", softwarename)
        download_result = services.Installomator_Helper.download_newestAppVersion(softwarename)
        logger.debug("Download result for %s: %s", softwarename, download_result)
        pgkinfo_path = services.Installomator_Helper.create_munkiMetaData(Path(download_result[0]))
        # logger.debug(f"Download result: {download_result}")
        logger.info(f"start uploading {download_result[0]} and {pgkinfo_path} to {repo.endpoint_url}")
        repo.upload_file(download_result[1], software_version, Path(download_result[0]))
        repo.upload_file(download_result[1], software_version, Path(pgkinfo_path))
        if repo.exists(download_result[1], software_version, download_result[2]):
            logger.info(f"File {download_result[2]} for {softwarename} version {software_version} exists in the repository.")
        else:
            logger.error(f"File {download_result[2]} for {softwarename} version {software_version} does NOT exist in the repository.")
            continue
        if repo.exists(download_result[1], software_version, Path(pgkinfo_path).name):
            logger.info(f"File {Path(pgkinfo_path).name} for {softwarename} version {software_version} exists in the repository.")
        else:            
            logger.error(f"File {Path(pgkinfo_path).name} for {softwarename} version {software_version} does NOT exist in the repository.")
            continue
        output_software_target_list.remove(softwarename)
    services.Helper.write_json(output_software_target_list, json_filepath)
else:
    quit("JSON data is not a list of dictionaries.")

