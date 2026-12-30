#!/bin/bash
# SPDX-License-Identifier: MIT
# Copyright (C) 2026 Avnet
# Authors: Zackary Andraka <zackary.andraka@avnet.com> et al.
#
# Installs or updates the rover app. Run on the VENTUNO Q, from the extracted download ZIP. See the README.
# An existing /IOTCONNECT certificate, configuration and wheel trim are kept.
#
#   bash install.sh

set -e

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/ArduinoApps/rover"
LOG=/tmp/rover-build.log

# The app is next to this script in the download ZIP, and one folder up in the repository.
SOURCE="$HERE/app"
[ -d "$SOURCE" ] || SOURCE="$HERE/../app"

if ! command -v arduino-app-cli >/dev/null; then
    echo "arduino-app-cli isn't here. Run this script on the VENTUNO Q, over SSH." >&2
    exit 1
fi

mkdir -p "$APP_DIR/python" "$APP_DIR/sketch"
cp "$SOURCE/app.yaml" "$APP_DIR/"
cp "$SOURCE"/python/*.py "$SOURCE/python/requirements.txt" "$APP_DIR/python/"
cp "$SOURCE/sketch/sketch.ino" "$SOURCE/sketch/sketch.yaml" "$APP_DIR/sketch/"

# Older board images ship an Arduino Zephyr core that doesn't know the VENTUNO Q yet.
if ! arduino-cli board details -b arduino:zephyr:ventunoq >/dev/null 2>&1; then
    echo "Updating the Arduino Zephyr core..."
    arduino-cli core update-index >/dev/null
    arduino-cli core install arduino:zephyr >/dev/null
fi

echo "Building and starting the rover app. The first build takes a few minutes..."
arduino-app-cli app stop user:rover >/dev/null 2>&1 || true
if ! arduino-app-cli app start user:rover > "$LOG" 2>&1; then
    grep -i "error" "$LOG" | tail -20 >&2 || true
    echo "Build failed. The full log is in $LOG on the board." >&2
    exit 1
fi
arduino-app-cli properties set default user:rover >/dev/null

# "app logs" follows the log, so each check is cut off after a few seconds.
shield=""
for _ in $(seq 10); do
    shield=$(timeout 5 arduino-app-cli app logs user:rover 2>/dev/null | grep -a "motor shield:" | tail -1 || true)
    [ -z "$shield" ] || break
done

echo
if [ -n "$shield" ]; then
    echo "$shield"
else
    echo "The app started, but hasn't reported the motor shield yet."
fi
echo "The rover app is installed and running. It starts by itself whenever the board boots."
echo "Next, connect it to /IOTCONNECT: https://rover.app.iotconnect.io/"
echo "Keep this folder ($HERE): the /IOTCONNECT setup uses its iotconnect.sh."
