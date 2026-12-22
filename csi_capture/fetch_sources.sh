#!/bin/bash
# Downloads the two programs that we build on, each at the exact commit our patches were made for, and applies the patches.
# The result is build/vespercsi (records the CSI) and build/feitcsi-iwlwifi (the driver).
set -euo pipefail
cd "$(dirname "$0")"

fetch() {
    local folder=build/$1 address=$2 commit=$3 patches=$4
    if [ -e "$folder" ]; then
        echo "$folder is already there. Delete it to fetch it again."
        return
    fi
    # Under another name until it is complete, so that a broken download is not taken for the real thing
    rm -rf "$folder.part"
    git init -q "$folder.part"
    git -C "$folder.part" fetch -q --depth 1 "$address" "$commit"
    git -C "$folder.part" checkout -q FETCH_HEAD
    for patch in "$patches"/*.patch; do
        git -C "$folder.part" apply "$PWD/$patch"
        echo "$folder: applied $patch"
    done
    mv "$folder.part" "$folder"
}

fetch vespercsi https://github.com/technicaluserx/vespercsi 707e6bcc59ae2a7e7b6b7b61db20fdd205902776 program
fetch feitcsi-iwlwifi https://github.com/KuskoSoft/FeitCSI-iwlwifi 729678ca0bbcd0234a68d8e3859dfa6ac98e1a38 driver
