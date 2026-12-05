#!/usr/bin/env bash
# Make the Android upload key for Google Play (once). Runs keytool in Docker, so it works on
# the server or any computer with Docker. Prints the four values to put in GitHub:
#   Settings > Secrets and variables > Actions > New repository secret
# Keep upload.jks and its password somewhere safe (a password manager). If lost, Google can
# reset the upload key (Play App Signing keeps the real signing key).
set -euo pipefail
OUT="${1:-$HOME/jabjob-upload-key}"
mkdir -p "$OUT"; chmod 700 "$OUT"
if [ -e "$OUT/upload.jks" ]; then echo "$OUT/upload.jks already exists; not overwriting." >&2; exit 1; fi
PASS="$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-24)"
docker run --rm -v "$OUT:/out" eclipse-temurin:21-jdk keytool -genkeypair -v \
  -keystore /out/upload.jks -storetype PKCS12 -alias upload -keyalg RSA -keysize 4096 -validity 10000 \
  -storepass "$PASS" -keypass "$PASS" -dname "CN=JabJob, O=JabJob, C=EG" >/dev/null 2>&1
base64 -w0 "$OUT/upload.jks" > "$OUT/upload.jks.base64"
printf '%s\n' "$PASS" > "$OUT/password.txt"; chmod 600 "$OUT"/*
cat <<MSG
Upload key created in $OUT

Add these GitHub repository secrets:
  ANDROID_KEYSTORE_BASE64   = the contents of $OUT/upload.jks.base64   (cat it and copy everything)
  ANDROID_KEYSTORE_PASSWORD = the contents of $OUT/password.txt
  ANDROID_KEY_ALIAS         = upload
Then copy $OUT to a safe place and delete it from this server.
MSG
