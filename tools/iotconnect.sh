#!/bin/bash
# SPDX-License-Identifier: MIT
# Copyright (C) 2026 Avnet
# Authors: Zackary Andraka <zackary.andraka@avnet.com> et al.
#
# Connects the rover to /IOTCONNECT. Run on the VENTUNO Q, after install.sh:
#
#   bash iotconnect.sh cert MYUNIQUEID   create the device certificate and print it
#   bash iotconnect.sh config [FILE]     install iotcDeviceConfig.json, from FILE or pasted
#   bash iotconnect.sh status            print the connection status

set -e

APP_DIR="$HOME/ArduinoApps/rover"
CONFIG="$APP_DIR/iotcDeviceConfig.json"
CERT="$APP_DIR/device-cert.pem"
KEY="$APP_DIR/device-pkey.pem"
# The running app writes its Unique ID here while it's connected.
CONNECTED="$APP_DIR/connected-as.txt"

usage() {
    sed -n '8,10p' "${BASH_SOURCE[0]}" | sed 's/^# *//' >&2
    exit 1
}

get_cert_duid() {
    openssl x509 -in "$CERT" -noout -subject | sed 's/.*CN *= *//'
}

make_cert() {
    local duid="$1"
    if ! [[ "$duid" =~ ^[A-Za-z0-9][A-Za-z0-9-]{2,39}$ ]]; then
        echo "The Unique ID needs 3-40 letters, numbers and hyphens, starting with a letter or number." >&2
        exit 1
    fi
    if [ -f "$CERT" ] && [ -f "$KEY" ] && [ "$(get_cert_duid)" = "$duid" ]; then
        echo "Using the existing certificate for $duid."
    else
        # Without its configuration, the app disconnects from the device it was set up as before.
        rm -f "$CONFIG"
        (umask 077 && openssl ecparam -name prime256v1 -genkey -noout -out "$KEY")
        openssl req -new -x509 -days 36500 -key "$KEY" -subj "/CN=$duid" -out "$CERT"
        echo "Created a new certificate for $duid."
    fi
    echo
    cat "$CERT"
}

install_config() {
    local json duid cert_duid
    if [ ! -f "$CERT" ]; then
        echo "No device certificate on the board. Run the cert step first." >&2
        exit 1
    fi
    if [ -n "$1" ]; then
        json=$(cat -- "$1")
    else
        echo "Paste the contents of iotcDeviceConfig.json, then press Enter and Ctrl+D." >&2
        json=$(cat)
    fi
    if ! duid=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["uid"])' <<< "$json" 2>/dev/null); then
        echo "That isn't an /IOTCONNECT device configuration." >&2
        exit 1
    fi
    cert_duid=$(get_cert_duid)
    if [ "$duid" != "$cert_duid" ]; then
        echo "The configuration is for device $duid, but the board's certificate is for $cert_duid." >&2
        exit 1
    fi
    rm -f "$CONNECTED"
    # Written next to the final name first, so the running app never reads half a file.
    (umask 077 && printf '%s\n' "$json" > "$CONFIG.new")
    mv "$CONFIG.new" "$CONFIG"
    echo "Installed the configuration for $duid. Waiting for the rover to connect..."
    for _ in $(seq 45); do
        if [ "$(cat "$CONNECTED" 2>/dev/null)" = "$duid" ]; then
            echo "/IOTCONNECT connected."
            return
        fi
        sleep 2
    done
    echo "Not connected yet. Check that the board has internet access, then run: iotconnect.sh status" >&2
    echo "The app's log: arduino-app-cli app logs user:rover" >&2
    exit 1
}

show_status() {
    if [ -s "$CONNECTED" ]; then
        echo "/IOTCONNECT connected as $(cat "$CONNECTED")."
    elif [ -f "$CONFIG" ]; then
        echo "Set up as $(get_cert_duid), not connected. The app's log: arduino-app-cli app logs user:rover"
    else
        echo "Not set up with /IOTCONNECT yet. Open https://rover.app.iotconnect.io/"
    fi
}

if [ ! -f "$APP_DIR/python/main.py" ]; then
    echo "The rover app isn't installed. Run install.sh first." >&2
    exit 1
fi
case "$1" in
    cert)
        [ $# -eq 2 ] || usage
        make_cert "$2"
        ;;
    config)
        [ $# -le 2 ] || usage
        install_config "$2"
        ;;
    status)
        show_status
        ;;
    *)
        usage
        ;;
esac
