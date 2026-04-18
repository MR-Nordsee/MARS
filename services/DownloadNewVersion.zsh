#!/bin/zsh --no-rcs

export PATH=/usr/bin:/bin:/usr/sbin:/sbin
# MARK: Constants

#setup some folders
script_dir=${0:A:h}
repo_dir=${script_dir:h}/Installomator
build_dir="$repo_dir/build"
destination_file="$build_dir/Installomator.sh"
fragments_dir="$repo_dir/fragments"
labels_dir="$fragments_dir/labels"

# MARK: Functions

# will get the latest release download from a github repo
downloadURLFromGit() { # $1 git user name, $2 git repo name
    gitusername=${1?:"no git user name"}
    gitreponame=${2?:"no git repo name"}

    if [[ $type == "pkgInDmg" ]]; then
        filetype="dmg"
    elif [[ $type == "pkgInZip" ]]; then
        filetype="zip"
    else
        filetype=$type
    fi

    if [ -n "$archiveName" ]; then
        downloadURL=https://github.com$(curl -sfL "https://github.com/$gitusername/$gitreponame/releases/latest" | tr '"' "\n" | grep -i "^/.*\/releases\/download\/.*$archiveName" | head -1)
    else
        downloadURL=https://github.com$(curl -sfL "https://github.com/$gitusername/$gitreponame/releases/latest" | tr '"' "\n" | grep -i "^/.*\/releases\/download\/.*\.$filetype" | head -1)
    fi
    echo "$downloadURL"
    return 0
}

versionFromGit() { # $1 git user name, $2 git repo name
    gitusername=${1?:"no git user name"}
    gitreponame=${2?:"no git repo name"}

    appNewVersion=$(curl -sLI "https://github.com/$gitusername/$gitreponame/releases/latest" | grep -i "^location" | tr "/" "\n" | tail -1 | sed 's/[^0-9\.]//g')
    if [ -z "$appNewVersion" ]; then
        exit 9
    else
        echo "$appNewVersion"
        return 0
    fi
}

getJSONValue() {
	# $1: JSON string OR file path to parse (tested to work with up to 1GB string and 2GB file).
	# $2: JSON key path to look up (using dot or bracket notation).
	printf '%s' "$1" | /usr/bin/osascript -l 'JavaScript' \
		-e "let json = $.NSString.alloc.initWithDataEncoding($.NSFileHandle.fileHandleWithStandardInput.readDataToEndOfFile$(/usr/bin/uname -r | /usr/bin/awk -F '.' '($1 > 18) { print "AndReturnError(ObjC.wrap())" }'), $.NSUTF8StringEncoding)" \
		-e 'if ($.NSFileManager.defaultManager.fileExistsAtPath(json)) json = $.NSString.stringWithContentsOfFileEncodingError(json, $.NSUTF8StringEncoding, ObjC.wrap())' \
		-e "const value = JSON.parse(json.js)$([ -n "${2%%[.[]*}" ] && echo '.')$2" \
		-e 'if (typeof value === "object") { JSON.stringify(value, null, 4) } else { value }'
}

# Handling of differences in xpath between Catalina and Big Sur
xpath() {
    # the xpath tool changes in Big Sur and now requires the `-e` option
    /usr/bin/xpath -e $@
}

# Handling architecture, so I can verify both i386 and arm64 architectures
arch () {
    echo "arm64"
}

if (( $# == 0 )); then
    exit 1
fi

printlog(){
    # if triggerted supress output
}

label=$1
expectedExtension=""; URLextension=""
name=""; type=""; downloadURL=""; curlOptions=""; appNewVersion=""; expectedTeamID=""; blockingProcesses=""; updateTool=""; updateToolArguments=""; archiveName=""

if cat "${labels_dir}/${label}.sh" | grep -v -E '^[a-z0-9\_-]*(\)|\|\\)$' | grep -v ";;" > checkLabelCurrent.sh; then
    INSTALL=force # This is only to prevent various Microsoft labels from running "msupdate --list"
    source checkLabelCurrent.sh

    cmd_output=$( $repo_dir/Installomator.sh $label DEBUG=1 INSTALL=force IGNORE_APP_STORE_APPS=yes BLOCKING_PROCESS_ACTION=ignore NOTIFY=silent)
    exit_status=$( echo "$cmd_output" | grep --binary-files=text exit | tail -1 | sed -E 's/.*exit code ([0-9]).*/\1/g' )
    archive_name=$( echo "$cmd_output" | grep --binary-files=text "archiveName:" | tail -1 | sed -E 's/.*archiveName: (.*)/\1/' )

    if [[ $exit_status -ne 0 ]]; then
        exit $exit_status
    fi
    case $type in
        zip|InZip)
            # Derive base name (strip .zip)
            BASENAME="${archive_name:r}"

            # Temporary extraction directory
            EXTRACT_DIR="$repo_dir"

            # Extract ZIP → folder
            ditto -x -k "$archive_name" "$EXTRACT_DIR"

            # Find the .app inside the extracted folder
            APP_PATH="$(find "$EXTRACT_DIR" -maxdepth 1 -name '*.app' -print -quit)"

            if [[ -z "$APP_PATH" ]]; then
                echo "Error: No .app found inside ZIP."
                exit 1
            fi

            # Output DMG name
            OUTPUT_DMG="${repo_dir}/${BASENAME}.dmg"

            # Create DMG from the .app
            hdiutil create -volname "$BASENAME" -srcfolder "$APP_PATH" -ov -format UDZO "$OUTPUT_DMG" > /dev/null
            archive_name="${BASENAME}.dmg"
            ;;
        tbz|bz2)
            #tar -xf "$archive_name"
            #archive_name="${archive_name%.$type}.app"
            #TODO Edge Case
            ;;
    esac
    echo "$repo_dir/$archive_name"
    echo "$name"
    echo "$archive_name"
else
    rm checkLabelCurrent.sh
    exit 1
fi

rm checkLabelCurrent.sh