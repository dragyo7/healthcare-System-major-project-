#!/usr/bin/env bash
# Rebuild the web bundle for the emulator's test backend, sync it, build the debug APK and install it over the
# existing installation (app data kept). Usage: bash tests/android/rebuild_install.sh [--clean]
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ADB="${ADB:-/d/Android Stuudio SDK/Sdk/platform-tools/adb}"
cd "$ROOT/frontend"
VITE_API_BASE_URL=http://10.0.2.2:5001 npm run build >/dev/null
npx cap sync android >/dev/null
cd android
mkdir -p /e/gtmp
# JDK 16+ on Windows builds its selector pipe from a Unix socket in TEMP; point it at a short writable folder
JAVA_HOME="${JAVA_HOME_ANDROID:-D:/Android Studio/jbr}" JAVA_TOOL_OPTIONS="-Djdk.net.unixdomain.tmpdir=E:/gtmp" ./gradlew.bat assembleDebug --console=plain -q
[ "$1" = "--clean" ] && "$ADB" uninstall com.abhyudaya.medai || true
"$ADB" install -r app/build/outputs/apk/debug/app-debug.apk
"$ADB" shell am start -W -n com.abhyudaya.medai/.MainActivity | grep -E "Status|TotalTime"
sleep 3
"$ADB" forward tcp:9333 localabstract:webview_devtools_remote_$("$ADB" shell pidof com.abhyudaya.medai | tr -d '\r')
