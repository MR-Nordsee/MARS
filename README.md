# MARS — macOS App Release System

A macOS application release automation toolkit for Workspace ONE UEM.
It uses Installomator label logic, Git workflows, and app storage backends to detect, download, and upload macOS app packages to Workspace ONE UEM.

## What this project does

- Detects app updates using Installomator labels and version checks
- Downloads new installer packages and generates Munki-style metadata
- Stores app builds in S3 or WebDAV repository backends
- Uploads new macOS app versions into Workspace ONE UEM
- Tracks app state through `applist.json` and `sw-download.json`
- Provides a workflow using pipeline actions and pull requests.

## Core workflows

### 1. Check for app updates (`CheckAppUpdates.py`)

- Reads tracked apps from `applist.json`
- Clones the Installomator repo if needed
- Verifies each `Installomator_AppName` against `Installomator/Labels.txt`
- Uses `services.Installomator_Helper.get_newestAppVersion()` to find the latest version
- Compares with `Notify_Over_Version` and existing Workspace ONE app version
- If the version is new but not yet stored in the repository, adds the app name to `DOWNLOADTARGET_JSON`
- Creates a new branch that sets `DoUpdate` to true when a new version is ready for upload

### 2. Download new app assets (`DownloadNewApp.py`)

- Reads app names from `DOWNLOADTARGET_JSON`
- Clones Installomator repo if missing
- Uses Installomator scripts to download the latest installer
- Generates Munki-style `.plist` metadata via `makepkginfo`
- Uploads installer and metadata into the configured app repository
- Removes successfully handled app names from `DOWNLOADTARGET_JSON`

### 3. Add a new app to UEM (`AddNewApp.py`)

- Accepts a new Installomator label via environment variables
- Validates the label against `Installomator/Labels.txt`
- Detects the newest version for the label
- If the version is not yet stored in the repository, adds the app name to `DOWNLOADTARGET_JSON`
- Uploads app package and metadata as UEM blobs and creates the app inside the OG
- Updates `applist.json` with new app metadata and workflow flags

### 4. Upload app updates to Workspace ONE UEM (`UploadAppUpdate.py`)

- Reads `applist.json` and checks each app marked for update
- Downloads repository files for the app version
- Merges existing Workspace ONE app metadata into the downloaded `.plist`
- Uploads app package and metadata as UEM blobs
- Creates a new Workspace ONE macOS app record if successful
- Updates the information in `applist.json` for the new version

## Files and modules

### Python entrypoints

- `CheckAppUpdates.py` — identifies apps with new versions and schedules downloads
- `DownloadNewApp.py` — downloads new installers and saves package metadata to storage. (need to run on macOS so it can use Installomator and create pkginfo file using munki tools)
- `AddNewApp.py` — registers a new Installomator label in the app tracking list
- `UploadAppUpdate.py` — uploads new macOS app versions into Workspace ONE UEM

### Helper modules

- `services/Helper.py`
  - JSON read/write helpers
  - Git repo clone helper with optional credentials
  - app grouping utility

- `services/Installomator_Helper.py`
  - Runs `CheckNewVersion.zsh` to read latest app versions
  - Runs `DownloadNewVersion.zsh` to download installers
  - Creates Munki metadata via `makepkginfo`

- `services/API_Helper.py`
  - Workspace ONE API helpers for blob uploads and OG info lookups

- `services/Application_API.py`
  - Retrieves app metadata and creates new macOS apps in Workspace ONE

- `services/Logger.py`
  - Central logging configuration
  - Reads `LOG_LEVEL` from environment

- `models/App_Repository_S3.py`
  - S3 storage backend for versioned app assets

- `models/App_Repository_Webdav.py`
  - WebDAV storage backend for versioned app assets
  - To use WebDAV as backend you need to change the module import in the scripts from S3 to webdav

- `models/Request_Header.py`
  - Builds Workspace ONE API authorization headers from env vars

- `models/App_Infos.py`
  - `appinfo` dataclass for tracked app entries with version thresholds

### Installomator scripts

- `services/CheckNewVersion.zsh` — determines the newest release version for a label
- `services/DownloadNewVersion.zsh` — downloads the latest package for a label
- `services/makepkginfo` — generates Munki-compatible metadata for installers

## Configuration

This project uses environment variables for runtime configuration.
Set them in a `.env` file or in your CI environment.

| Variable | Used by | Purpose |
|---|---|---|
| `INSTALLOMATOR_REPO_URL` | all main scripts | Git URL for Installomator repository |
| `INSTALLOMATOR_REPO_BRANCH` | all main scripts | Branch of Installomator repo to clone (default: `main`) |
| `INSTALLOMATOR_REPO_USERNAME` | all main scripts | Optional Git username for private repo access |
| `INSTALLOMATOR_REPO_PASSWORD` | all main scripts | Optional Git password for private repo access |
| `DOWNLOADTARGET_JSON` | `CheckAppUpdates.py`, `DownloadNewApp.py` | Path to list of apps needing download |
| `APPLIST_JSON` | `CheckAppUpdates.py`, `AddNewApp.py`, `UploadAppUpdate.py` | Path to tracked apps metadata |
| `WORKSPACE_ONE_API_URL` | `services/API_Helper.py`, `services/Application_API.py` | Workspace ONE UEM API base URL |
| `WORKSPACE_ONE_API_USER` | `models/Request_Header.py` | Workspace ONE API username |
| `WORKSPACE_ONE_API_PASSWORD` | `models/Request_Header.py` | Workspace ONE API password |
| `WORKSPACE_ONE_API_KEY` | `models/Request_Header.py` | Workspace ONE API tenant key |
| `UEM_OGID` | `AddNewApp.py` | Workspace ONE Organization Group ID |
| `APPLIST_JSON` | `AddNewApp.py`, `UploadAppUpdate.py`, `CheckAppUpdates.py` | path to app metadata file |
| `S3_ENDPOINT_URL` | `models/App_Repository_S3.py` | S3-compatible storage endpoint |
| `S3_BUCKET_NAME` | `models/App_Repository_S3.py` | Bucket name for app assets |
| `S3_ACCESS_KEY_ID` | `models/App_Repository_S3.py` | S3 credential key |
| `S3_SECRET_ACCESS_KEY` | `models/App_Repository_S3.py` | S3 credential secret |
| `S3_REGION_NAME` | `models/App_Repository_S3.py` | Optional S3 region name |
| `WEBDAV_HOSTNAME` | `models/App_Repository_Webdav.py` | WebDAV host URL |
| `WEBDAV_LOGIN` | `models/App_Repository_Webdav.py` | WebDAV username |
| `WEBDAV_PASSWORD` | `models/App_Repository_Webdav.py` | WebDAV password |
| `APP_NAME` | `AddNewApp.py` | Installomator label to add |
| `OVERRIDE_APP_NAME` | `AddNewApp.py`, `UploadAppUpdate.py` | Optional display name override |
| `LOG_LEVEL` | `services/Logger.py` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`) |
| `CI_GITEA_TOKEN` | Pipeline Pull Request | Gitea Access token |

## Python dependencies

The project dependencies are listed in `requirements.txt`.

| Package | Purpose |
|---|---|
| `anyio` | async compatibility layer used by HTTP stack |
| `boto3` | AWS S3-compatible storage access |
| `botocore` | low-level AWS SDK support for `boto3` |
| `certifi` | SSL certificate bundle for secure HTTPS requests |
| `charset-normalizer` | character encoding handling for HTTP responses |
| `h11` | HTTP/1.1 protocol implementation used by HTTP clients |
| `httpcore` | HTTP transport layer used by `httpx` |
| `httpx` | HTTP client for Workspace ONE API calls |
| `idna` | internationalized domain name support for HTTP requests |
| `jmespath` | JSON query language support for API response parsing |
| `jsonpath-ng` | advanced JSON path evaluation for app metadata handling |
| `packaging` | version parsing and package metadata utilities |
| `python-dateutil` | flexible date/time parsing and arithmetic |
| `python-dotenv` | alternative `.env` loader in some environments |
| `requests` | HTTP client used by Workspace ONE and repository helpers |
| `s3transfer` | multipart upload support for `boto3` |
| `six` | Python 2/3 compatibility utilities for dependency packages |
| `urllib3` | HTTP connection pooling and retry support |
| `webdav4` | WebDAV client for repository storage backend |

## How to run

### Local prep

1. Create a `.env` file with required variables.
2. Install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip3 install -r requirements.txt
   ```

### Run update detection

```bash
python3 CheckAppUpdates.py
```

### Run downloads for missing apps

```bash
python3 DownloadNewApp.py
```

### Add a new Installomator app entry

```bash
python3 AddNewApp.py
```

### Upload app updates to Workspace ONE

```bash
python3 UploadAppUpdate.py
```

## JSON files

### `applist.json`

Tracks apps and where they are used in Workspace ONE UEM.

Each item includes:
- `Installomator_AppName`
- `UEM_OG_ID`
- `UEM_AppID`
- `Notify_Over_Version`
  - By setting the `Notify_Over_Version` to a specific version, the workflow will only trigger an update if a newer version is detected. This allows you to skip certain versions if needed. 
- `Override_AppName`
  - The `Override_AppName` can only be set when adding a new app. It allows you to specify a custom display name for the app in Workspace ONE UEM, instead of using the Installomator label as the app name.
- `DoUpdate`
  - The `DoUpdate` flag is used to indicate that an update should be uploaded to Workspace ONE UEM once the new version is downloaded and ready.

### `sw-download.json`

Tracks Installomator labels that need package download and repository upload.
It is seperated to run independently on macOS. So not all the workflows need to use a macOS runner.
In this way the download process can also be approved by a pull request.

## Notes

- The project is designed for automation in CI/CD workflows and Provides examples for that.
- You should use your own fork of the Installomator repository to avoid issues with rate limits and to have control over the labels you want to track.
- 

## External references

- `makepkginfo` is used from the Munki project to generate Munki-compatible installer metadata. [Munki Repo Documentation](https://github.com/munki/munki/wiki/makepkginfo)
- This repository uses Installomator and references Installomator label logic and scripts in several helper workflows. [Installomator Repository](https://github.com/Installomator/Installomator)
- Credit to the Installomator project for providing the app packaging and download automation logic that this toolkit builds on.

## Future ideas & Todos

- Add a workflow to handle apps and updates outside of Installomator, enabling manual app sources or alternate metadata providers.
- Include Workflows for gitlab and github actions.
- Add Cleanup workflows to remove old app versions from the repository and Workspace ONE UEM.

## Recommended flow

1. Run `CheckAppUpdates.py` daily to detect new app versions.
2. Run `DownloadNewApp.py` to create storage assets and metadata.
3. Run `UploadAppUpdate.py` to upload new macOS apps into Workspace ONE.
