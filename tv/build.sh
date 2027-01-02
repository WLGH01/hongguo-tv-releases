#!/usr/bin/env bash
set -euo pipefail
root=$PWD
mkdir -p packages
cd src
grep -Fx "def appVersion = \"$UPSTREAM\"" android/app/build.gradle
patches=(../tv/android.patch ../tv/playback-registration.patch)
git apply --check "${patches[@]}"
git apply "${patches[@]}"
node --test tests/*.test.cjs > "$RUNNER_TEMP/tv-tests.log" || { grep -A30 '^not ok' "$RUNNER_TEMP/tv-tests.log"; exit 1; }
tail -10 "$RUNNER_TEMP/tv-tests.log"
go test ./core/...
python3 ../tv/version.py
export HONGGUO_CORE_VERSION="$TV_VERSION-$(git rev-parse --short HEAD)"
VERSION="$HONGGUO_CORE_VERSION" bash scripts/build_android_binaries.sh
python3 scripts/prepare_mpv.py
python3 scripts/package_mpv_sources.py --out "$root/packages/hongguo-tv-mpv-library-source-$TV_VERSION.zip"

# This job executes upstream code. It has no publishing credentials or release key.
export ANDROID_KEYSTORE_FILE="$RUNNER_TEMP/disposable.p12" ANDROID_KEY_ALIAS=build
export ANDROID_KEYSTORE_PASSWORD=temporary ANDROID_KEY_PASSWORD=temporary
keytool -genkeypair -alias build -storetype PKCS12 -keystore "$ANDROID_KEYSTORE_FILE" -storepass temporary -keyalg RSA -validity 2 -dname CN=Build
export GRADLE_OPTS="-Dorg.gradle.jvmargs=-Xmx3g"
for variant in Standard Mpv; do
  gradle --no-daemon --max-workers=2 -p android "test${variant}ReleaseUnitTest" "assemble${variant}Release" "lint${variant}Release"
  name=${variant,,}
  cp "android/app/build/outputs/apk/$name/release/app-$name-release.apk" "$root/packages/$name.apk"
done
python3 scripts/verify_apks.py --standard ../packages/standard.apk --mpv ../packages/mpv.apk --version "$TV_VERSION" --standard-code "$TV_CODE" --mpv-code "$TV_CODE"
