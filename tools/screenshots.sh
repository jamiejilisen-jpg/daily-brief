#!/bin/bash
# Makes App Store screenshots in the 6.9-inch iPhone size from the simulator.
# Run on the Mac from the repository folder:   bash tools/screenshots.sh
# Screenshots are saved in store/screenshots/.
set -euo pipefail
cd "$(dirname "$0")/.."

# The largest iPhone simulator installed (App Store Connect asks for 6.9-inch screenshots).
DEVICE=$(xcrun simctl list devices available | grep -E "iPhone [0-9]+ Pro Max" | tail -1 | sed -E 's/^ *([^()]+) \(([0-9A-F-]+)\).*/\2/')
NAME=$(xcrun simctl list devices available | grep "$DEVICE" | sed -E 's/^ *([^(]+) \(.*/\1/' | xargs)
if [ -z "$DEVICE" ]; then echo "No 'Pro Max' iPhone simulator found. Add one in Xcode: Window > Devices and Simulators."; exit 1; fi
echo "Using simulator: $NAME"

echo "Building the app for the simulator..."
(cd ios && xcodegen >/dev/null)
xcodebuild -project ios/DailyBrief.xcodeproj -target DailyBrief -sdk iphonesimulator -configuration Debug \
  CONFIGURATION_BUILD_DIR="$PWD/build/screenshots" CODE_SIGNING_ALLOWED=NO -quiet
APP="$PWD/build/screenshots/DailyBrief.app"
BUNDLE=com.jamiejilisen.dailybrief

xcrun simctl boot "$DEVICE" 2>/dev/null || true
# Simulator.app lives inside Xcode, not in /Applications.
open "$(xcode-select -p)/Applications/Simulator.app" 2>/dev/null || open -a Simulator || true
xcrun simctl bootstatus "$DEVICE" -b >/dev/null
xcrun simctl status_bar "$DEVICE" override --time "9:41" --batteryState charged --batteryLevel 100 \
  --cellularBars 4 --wifiBars 3 --dataNetwork wifi
xcrun simctl install "$DEVICE" "$APP"

mkdir -p store/screenshots
shoot() {  # shoot <file name> <launch arguments...>
  local name=$1; shift
  xcrun simctl terminate "$DEVICE" "$BUNDLE" 2>/dev/null || true
  xcrun simctl launch "$DEVICE" "$BUNDLE" "$@" >/dev/null
  sleep 9   # time to load the edition, show photos and get the caption going
  xcrun simctl io "$DEVICE" screenshot "store/screenshots/$name.png" >/dev/null
  echo "  saved store/screenshots/$name.png"
}

shoot 1-feed      -forcePremium -screenshot feed
shoot 2-world     -forcePremium -screenshot world
shoot 3-details   -forcePremium -screenshot details
shoot 4-tech      -forcePremium -screenshot tech
shoot 5-settings  -forcePremium -screenshot settings

xcrun simctl status_bar "$DEVICE" clear
echo "Done. Upload the PNGs in App Store Connect under iPhone 6.9\" Display."
