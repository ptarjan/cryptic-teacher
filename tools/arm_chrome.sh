#!/usr/bin/env bash
# Google's own Chrome for Arm Linux (Chrome for Testing), for the one test shard that drives a browser.
#
#     bash tools/arm_chrome.sh key    # the name of its cache entry
#     bash tools/arm_chrome.sh get    # have it in $CT_CHROME_DIR; downloads what a restored cache did not bring
#
# GitHub's Arm image has no Chrome, and its x64 image's lies on a disk that has read none of it: 3 to 15 s to read it
# through on four idle runners (lab run 51181499142), 40 s and more beside the checkout (run 51179131051). A cache
# entry goes straight to /dev/shm, and the browser starts out of memory. To move to a newer one, take the Stable
# version of https://googlechromelabs.github.io/chrome-for-testing/ and the sha256 of its linux-arm64 zip.
set -euo pipefail
version=159.0.8154.112
sha=e843c235a8544e90d5db31d8113d49b3cffc40e57e3701280791a455c2994b5d
dir=${CT_CHROME_DIR:-/dev/shm/arm-chrome}
case "${1:-}" in
  key) echo "arm-chrome-$version-${sha:0:8}" ;;
  get)
    # Restored: its cache entry was packed with the mark below, and each run took a second to find that entry there already.
    if [ -x "$dir/chrome" ]; then rm -f "$dir/downloaded"; exit 0; fi
    zip=$(mktemp)
    trap 'rm -f "$zip"' EXIT
    curl -fsSL --retry 4 --max-time 120 -o "$zip" \
      "https://storage.googleapis.com/chrome-for-testing-public/$version/linux-arm64/chrome-linux-arm64.zip"
    echo "$sha  $zip" | sha256sum -c --quiet
    rm -rf "$dir" "$dir.new"
    unzip -q "$zip" -d "$dir.new"
    mv "$dir.new/chrome-linux-arm64" "$dir"
    rmdir "$dir.new"
    touch "$dir/downloaded"   # the job saves it
    echo "arm_chrome: Chrome $version downloaded, $(du -sm "$dir" | cut -f1)MB" ;;
  *) echo "usage: $0 key|get" >&2; exit 2 ;;
esac
