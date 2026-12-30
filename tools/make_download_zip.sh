#!/usr/bin/env bash
# Builds dist/ventuno-q-rover-<version>.zip, which users download onto the VENTUNO Q.
# It extracts to ventuno-q-rover/ whatever the version, because the /IOTCONNECT Solution's commands use that path.
#
# Usage:
#   bash tools/make_download_zip.sh

set -euo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
NAME="ventuno-q-rover"
VERSION="$(sed -n 's/^VERSION = "\([0-9.]*\).*/\1/p' "$REPO_DIR/app/python/main.py")"
[ -n "$VERSION" ] || { echo "No VERSION in app/python/main.py" >&2; exit 1; }

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
mkdir -p "$STAGE/$NAME/app/python" "$STAGE/$NAME/app/sketch" "$REPO_DIR/dist"
cp "$REPO_DIR/LICENSE" "$REPO_DIR/tools/install.sh" "$REPO_DIR/tools/iotconnect.sh" "$STAGE/$NAME/"
cp "$REPO_DIR/app/app.yaml" "$STAGE/$NAME/app/"
cp "$REPO_DIR"/app/python/*.py "$REPO_DIR/app/python/requirements.txt" "$STAGE/$NAME/app/python/"
cp "$REPO_DIR/app/sketch/sketch.ino" "$REPO_DIR/app/sketch/sketch.yaml" "$STAGE/$NAME/app/sketch/"

OUT="$REPO_DIR/dist/$NAME-$VERSION.zip"
rm -f "$OUT"
(cd "$STAGE" && zip -qrX "$OUT" "$NAME")
echo "$OUT"
unzip -l "$OUT"
