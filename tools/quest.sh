#!/usr/bin/env bash
# Build a sideloadable APK for the Quest. Uses Godot's own debug key unless another is set.
set -euo pipefail
cd "$(dirname "$0")/.."
: "${ANDROID_HOME:?Set ANDROID_HOME to the Android SDK}"
: "${JAVA_HOME:?Set JAVA_HOME to a JDK 17 or later}"
test -d addons/godotopenxrvendors || bash tools/vendors.sh
mkdir -p build
touch build/.gdignore
godot --headless --xr-mode off --import
if [[ -z "${GODOT_ANDROID_KEYSTORE_RELEASE_PATH:-}" ]]; then
    export GODOT_ANDROID_KEYSTORE_RELEASE_PATH="${XDG_DATA_HOME:-$HOME/.local/share}/godot/keystores/debug.keystore"
    export GODOT_ANDROID_KEYSTORE_RELEASE_USER=androiddebugkey
    export GODOT_ANDROID_KEYSTORE_RELEASE_PASSWORD=android
fi
godot --headless --xr-mode off --install-android-build-template --export-release Quest build/OpenWorldRPG.apk
"$(ls -d "$ANDROID_HOME"/build-tools/* | tail -1)/apksigner" verify build/OpenWorldRPG.apk
sha256sum build/OpenWorldRPG.apk
