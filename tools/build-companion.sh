#!/bin/bash
# Builds the Droidipelago Companion Android app (companion/) into dist/DroidipelagoCompanion.apk with the
# Android SDK's command-line tools; no Gradle. Works in Git Bash on Windows and on Linux.
#
# Needs an Android SDK with build-tools and one platform (Android Studio installs both) and a JDK 17 or later
# (Android Studio's own "jbr" is found by itself). Override with ANDROID_SDK_ROOT and JAVA_HOME.
#
# Signing: with COMPANION_KEYSTORE (and COMPANION_KS_PASS, COMPANION_KS_ALIAS) in tools/local.env, the APK is
# signed with that key. Releases must always use the same key, or players cannot install an update over the
# old app. Without it, Android's standard debug key (~/.android/debug.keystore, made if missing) is used,
# which is fine for testing only. Keystores never go in the repo.
. "$(dirname "${BASH_SOURCE[0]}")/env.sh"      # (before strict mode: local.env may run commands that fail)
set -euo pipefail
cd "$H"

win=0; case "$(uname -s)" in MINGW*|MSYS*|CYGWIN*) win=1 ;; esac
if [ -z "${ANDROID_SDK_ROOT:-}" ]; then
  for d in "${ANDROID_HOME:-}" "${LOCALAPPDATA:-}/Android/Sdk" "$HOME/Android/Sdk"; do
    [ -n "$d" ] && [ -d "$d/build-tools" ] && { ANDROID_SDK_ROOT=$d; break; }
  done
fi
[ -n "${ANDROID_SDK_ROOT:-}" ] || { echo "!! no Android SDK found; set ANDROID_SDK_ROOT"; exit 1; }
if [ -z "${JAVA_HOME:-}" ]; then
  for d in "/c/Program Files/Android/Android Studio/jbr" "/opt/android-studio/jbr" "$HOME/android-studio/jbr"; do
    [ -x "$d/bin/javac" ] || [ -x "$d/bin/javac.exe" ] && { JAVA_HOME=$d; break; }
  done
fi
[ -n "${JAVA_HOME:-}" ] || { echo "!! no JDK found; set JAVA_HOME"; exit 1; }
export JAVA_HOME PATH="$JAVA_HOME/bin:$PATH"

BT=$(ls -d "$ANDROID_SDK_ROOT"/build-tools/* | sort -V | tail -1)
JAR=$(ls -d "$ANDROID_SDK_ROOT"/platforms/android-* | sort -V | tail -1)/android.jar
x() { if [ $win = 1 ] && [ -f "$BT/$1.exe" ]; then echo "$BT/$1.exe"; elif [ $win = 1 ]; then echo "$BT/$1.bat"; else echo "$BT/$1"; fi; }
PY=$(command -v python3 || command -v python)
echo "== build-tools $(basename "$BT"), $(basename "$(dirname "$JAR")"), $("$JAVA_HOME/bin/java" -version 2>&1 | head -1)"

W=dist/companion-build
rm -rf "$W"; mkdir -p "$W/gen" "$W/classes" "$W/dex"
# A build signed with the debug key is a separate app (org.droidipelago.companion.debug, "Droidipelago Companion
# (test)"), so it installs next to the released app instead of clashing with its signature.
MANIFEST=companion/AndroidManifest.xml
if [ -z "${COMPANION_KEYSTORE:-}" ]; then
  MANIFEST=$W/AndroidManifest.xml
  sed -e 's/package="org.droidipelago.companion"/package="org.droidipelago.companion.debug"/' \
      -e 's/android:name="\.MainActivity"/android:name="org.droidipelago.companion.MainActivity"/' \
      -e 's/android:label="Droidipelago Companion"/android:label="Droidipelago Companion (test)"/' \
      companion/AndroidManifest.xml > "$MANIFEST"
fi
# The list of known tracker packs (the launcher's own copy is inside a runtime layer) goes in as an asset, for
# the new-game screens' tracker step.
mkdir -p "$W/assets"
cp build/files/tracker_packs.json "$W/assets/"
"$(x aapt2)" compile --dir companion/res -o "$W/res.zip"
"$(x aapt2)" link -I "$JAR" --manifest "$MANIFEST" --java "$W/gen" --custom-package org.droidipelago.companion \
  --min-sdk-version 26 --target-sdk-version 34 -A "$W/assets" -o "$W/unsigned.apk" "$W/res.zip"
javac -Xlint:-options -source 11 -target 11 -encoding UTF-8 -cp "$JAR" -d "$W/classes" \
  $(find companion/src "$W/gen" -name '*.java')
"$(x d8)" --min-api 26 --lib "$JAR" --output "$W/dex" $(find "$W/classes" -name '*.class')
# Add classes.dex without touching the entries aapt2 wrote (resources.arsc must stay uncompressed).
"$PY" -I -c "import sys, zipfile; zipfile.ZipFile(sys.argv[1], 'a', zipfile.ZIP_DEFLATED).write(sys.argv[2], 'classes.dex')" \
  "$W/unsigned.apk" "$W/dex/classes.dex"
"$(x zipalign)" -f -p 4 "$W/unsigned.apk" "$W/aligned.apk"

if [ -n "${COMPANION_KEYSTORE:-}" ]; then
  KS=$COMPANION_KEYSTORE; PASS=${COMPANION_KS_PASS:?set COMPANION_KS_PASS in tools/local.env}
  ALIAS=${COMPANION_KS_ALIAS:-droidipelago}
else
  KS=$HOME/.android/debug.keystore; PASS=android; ALIAS=androiddebugkey
  if [ ! -f "$KS" ]; then
    mkdir -p "$HOME/.android"
    keytool -genkeypair -keystore "$KS" -storepass android -keypass android -alias androiddebugkey \
      -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US" >/dev/null
  fi
  echo "== signing with the debug key (testing only; package org.droidipelago.companion.debug)"
fi
# The password goes through the environment: on Windows apksigner is a .bat, and cmd mangles & ! % ^ and
# friends in its arguments. In tools/local.env, put a password with such characters in single quotes.
export DROIDIPELAGO_KS_PASS=$PASS
"$(x apksigner)" sign --ks "$KS" --ks-pass env:DROIDIPELAGO_KS_PASS --ks-key-alias "$ALIAS" \
  --out dist/DroidipelagoCompanion.apk "$W/aligned.apk"
unset DROIDIPELAGO_KS_PASS
"$(x apksigner)" verify dist/DroidipelagoCompanion.apk
ls -l dist/DroidipelagoCompanion.apk
