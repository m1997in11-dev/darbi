#!/usr/bin/env bash
# Builds ONLY a local, test-signed APK. Never distribute to real passengers.
set -euo pipefail
if [[ "${DARBI_BUILD_TEST_ONLY:-}" != "1" ]]; then
  echo 'Set DARBI_BUILD_TEST_ONLY=1 to acknowledge local test builds only.' >&2; exit 2
fi
ROOT=$(cd "$(dirname "$0")/.." && pwd)
case "${1:-}" in
  driver) PROJECT="$ROOT"; PACKAGE=com.darbi.driver; GUARD=scripts/check-build.cjs;;
  customer) PROJECT="$ROOT/customer"; PACKAGE=com.darbi.customer; GUARD=check-build.cjs;;
  *) echo 'Usage: scripts/build-preview.sh driver|customer' >&2; exit 2;;
esac
: "${ANDROID_HOME:=${ANDROID_SDK_ROOT:-}}"
[[ -d "$ANDROID_HOME" ]] || { echo 'Android SDK is required.' >&2; exit 2; }
export ANDROID_HOME ANDROID_SDK_ROOT="$ANDROID_HOME"
export CI=1 DARBI_LOCAL_PREVIEW=1 EXPO_PUBLIC_DARBI_LOCAL_SERVER=1 EAS_BUILD_PROFILE=preview
cd "$PROJECT"
[[ ! -d android ]] || { echo 'Use a fresh checkout; existing native Android directory is not accepted.' >&2; exit 2; }
node "$GUARD"
# Resolve dependencies and generate UI before compiling. No paid EAS service is used.
if [[ -f package-lock.json ]]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
npm run build:ui
npx --no-install expo prebuild --platform android --no-install
# Verify generated configuration before building.
python3 "$ROOT/scripts/verify-preview-manifest.py" android/app/src/main/AndroidManifest.xml android/app/src/main/res/xml/darbi_network_security.xml
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
# Ephemeral, explicitly test-only signing key. Never use it for Play publishing.
keytool -genkeypair -keystore "$TMP/preview.jks" -storetype JKS -storepass android -keypass android -alias darbi-preview -keyalg RSA -keysize 2048 -validity 365 -dname 'CN=Darbi Local Preview, O=Testing Only' -noprompt
(cd android && ./gradlew :app:assembleRelease --no-daemon \
  -Pandroid.injected.signing.store.file="$TMP/preview.jks" \
  -Pandroid.injected.signing.store.password=android \
  -Pandroid.injected.signing.key.alias=darbi-preview \
  -Pandroid.injected.signing.key.password=android)
APK=android/app/build/outputs/apk/release/app-release.apk
[[ -f "$APK" ]] || { echo 'Expected release APK was not produced.' >&2; exit 1; }
SIGNER=$(find "$ANDROID_HOME/build-tools" -type f -name apksigner | sort -V | tail -1)
ANALYZER=$(find "$ANDROID_HOME/cmdline-tools" -type f -name apkanalyzer | sort -V | tail -1)
[[ -x "$SIGNER" && -x "$ANALYZER" ]] || { echo 'Android SDK verification tools missing.' >&2; exit 1; }
OUT="$ROOT/release-artifacts/$1"
mkdir -p "$OUT"
"$SIGNER" verify --verbose --print-certs "$APK" | tee "$OUT/signature.txt"
# Confirm the APK actually uses the ephemeral preview certificate, not a production key.
grep -F 'CN=Darbi Local Preview' "$OUT/signature.txt" >/dev/null
[[ $("$ANALYZER" manifest application-id "$APK") == "$PACKAGE" ]]
[[ $("$ANALYZER" manifest version-name "$APK") == '0.9.1' ]]
[[ $("$ANALYZER" manifest version-code "$APK") == '10' ]]
"$ANALYZER" manifest print "$APK" > "$OUT/AndroidManifest.xml"
"$ANALYZER" manifest permissions "$APK" > "$OUT/permissions.txt"
if grep -E 'android.permission.(ACCESS_BACKGROUND_LOCATION|RECORD_AUDIO)' "$OUT/permissions.txt"; then echo 'Forbidden permission in APK.' >&2; exit 1; fi
cp "$APK" "$OUT/darbi-$1-0.9.1-LOCAL-TEST.apk"
(cd "$OUT" && sha256sum *.apk > SHA256SUMS.txt)
echo "Local preview created: $OUT (requires adb reverse and the local server)."
