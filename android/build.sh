#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk=${R6_ANDROID_SDK:-${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}}
if [[ -n "$sdk" && -d "$sdk/build-tools/34.0.0" ]]; then
    bt=${R6_BUILD_TOOLS:-$sdk/build-tools/34.0.0}
    jar=${R6_ANDROID_JAR:-$sdk/platforms/android-34/android.jar}
else
    bt=${R6_BUILD_TOOLS:-$sdk/bt/android-14}
    jar=${R6_ANDROID_JAR:-$sdk/platform/android-34/android.jar}
fi
: "${R6_KEYSTORE:?Provide a private keystore outside the project}"
: "${R6_KEYSTORE_PASS_FILE:?Provide an external password file}"
test -s "$R6_KEYSTORE" && test -r "$R6_KEYSTORE_PASS_FILE" && test -s "$jar" && test -x "$bt/aapt"
bt="$(realpath "$bt")"
python3 tools/bundle.py
mkdir -p build
work="$(mktemp -d "$PWD/build/work.XXXXXXXX")"
mkdir -p "$work/classes" "$work/dex" "$work/generated"
s=app/src/main
apk=build/R6-Remote-0.6.0.apk
"$bt/aapt" package -f --no-crunch -M "$s/AndroidManifest.xml" -S "$s/res" \
 -A "$s/assets" -I "$jar" -J "$work/generated" -F "$work/unsigned.apk"
mapfile -t sources < <(find "$s/java" "$work/generated" -name '*.java' | sort)
if command -v javac >/dev/null; then
 javac -encoding UTF-8 -source 8 -target 8 -classpath "$jar" -d "$work/classes" "${sources[@]}"
else
 java -jar "$sdk/ecj.jar" -encoding UTF-8 -source 1.8 -target 1.8 -proc:none -classpath "$jar" -d "$work/classes" "${sources[@]}"
fi
(cd "$work/classes" && zip -q -r ../classes.jar .)
"$bt/d8" --min-api 23 --lib "$jar" --output "$work/dex" "$work/classes.jar"
(cd "$work/dex" && "$bt/aapt" add ../unsigned.apk classes.dex)
"$bt/zipalign" -p -f 4 "$work/unsigned.apk" "$work/aligned.apk"
sign=(--ks "$R6_KEYSTORE" --ks-pass "file:$R6_KEYSTORE_PASS_FILE")
if [[ -n "${R6_KEY_PASS_FILE:-}" ]]; then sign+=(--key-pass "file:$R6_KEY_PASS_FILE"); fi
if [[ -n "${R6_KEY_ALIAS:-}" ]]; then sign+=(--ks-key-alias "$R6_KEY_ALIAS"); fi
"$bt/apksigner" sign "${sign[@]}" --out "$apk" "$work/aligned.apk"
"$bt/apksigner" verify --verbose "$apk"
"$bt/zipalign" -c -p 4 "$apk"
"$bt/aapt" dump badging "$apk" | grep -E '^(package|sdkVersion|targetSdkVersion|application-label|launchable-activity)'
"$bt/aapt" dump permissions "$apk"
unzip -t "$apk" | tail -1
unzip -p "$apk" assets/index.html | cmp - "$s/assets/index.html"
echo 'Packaged UI matches generated asset.'
