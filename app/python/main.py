# SPDX-License-Identifier: MIT
# Copyright (C) 2026 Avnet
# Authors: Zackary Andraka <zackary.andraka@avnet.com> et al.

# Linux side of the rover. Receives /IOTCONNECT commands, turns them into wheel speeds
# (rover_commands.py) and sends those to the sketch over the Bridge. Publishes telemetry
# every 10 seconds, and shortly after each command.

import json
import queue
import time
from pathlib import Path

from arduino.app_utils import App, Bridge
from avnet.iotconnect.sdk.lite import Callbacks, Client, ClientSettings, DeviceConfig
from avnet.iotconnect.sdk.sdklib.mqtt import C2dAck

from command_delivery import DeliveryFilter
from rover_commands import CommandError, Rover

# The dashboard tags its commands (command_delivery.py) only for a rover whose version says so.
VERSION = "2.0.0 (tagged commands)"

# The app folder, mounted at /app in the app's container. tools/iotconnect.sh puts the
# credential files here, also while the app is running.
APP_DIR = Path(__file__).resolve().parent.parent
DEVICE_CONFIG_PATH = APP_DIR / "iotcDeviceConfig.json"
DEVICE_CERT_PATH = APP_DIR / "device-cert.pem"
DEVICE_KEY_PATH = APP_DIR / "device-pkey.pem"
TRIM_PATH = APP_DIR / "trim.json"
# Holds the Unique ID while connected, for tools/iotconnect.sh.
CONNECTED_PATH = APP_DIR / "connected-as.txt"

TELEMETRY_PERIOD_S = 10
TELEMETRY_AFTER_COMMAND_S = 0.5
RECONNECT_PERIOD_S = 30
CONFIG_CHECK_PERIOD_S = 2

# Commands arrive on the MQTT client's thread. They are queued and run from the app loop so
# that only one thread calls the Bridge.
commands = queue.Queue()
start_time = time.monotonic()
delivery = DeliveryFilter()
client = None
config_stamp = None
last_command = ""
last_result = ""
next_telemetry = 0.0
next_connect_attempt = 0.0
next_config_check = 0.0


def drive(wheels, duration_ms):
    if not Bridge.call("drive", *wheels, duration_ms):
        raise CommandError("no motor shield")


def stop():
    Bridge.call("stop")


def status():
    return Bridge.call("status")


def load_trim():
    try:
        trim = json.loads(TRIM_PATH.read_text())
        if len(trim) == 4 and all(50 <= int(t) <= 100 for t in trim):
            return [int(t) for t in trim]
    except (OSError, ValueError, TypeError):
        pass
    return None


rover = Rover(drive, stop, status, load_trim())


def on_command(msg):
    commands.put(msg)


def on_disconnect(reason, disconnected_from_server):
    print(f"/IOTCONNECT disconnected: {reason}", flush=True)
    commands.put(None)


def watch_connection(new_client, duid):
    # The SDK subscribes to commands only in Client.connect(), and its MQTT client also reconnects by itself.
    sdk_on_connect = new_client.mqtt.on_connect

    def on_connect(mqttc, obj, flags, reason_code, properties):
        sdk_on_connect(mqttc, obj, flags, reason_code, properties)
        if not reason_code.is_failure:
            mqttc.subscribe(new_client._identity_data.topics.c2d, qos=1)
            CONNECTED_PATH.write_text(duid)
            print(f"/IOTCONNECT connected as {duid}", flush=True)

    new_client.mqtt.on_connect = on_connect


def get_config_stamp():
    try:
        return DEVICE_CONFIG_PATH.stat().st_mtime_ns, DEVICE_CERT_PATH.stat().st_mtime_ns
    except OSError:
        return None


def disconnect():
    global client
    CONNECTED_PATH.unlink(missing_ok=True)
    if client is not None:
        old_client, client = client, None
        old_client.disconnect()
        old_client.mqtt.loop_stop()


def connect():
    global client
    if client is None:
        config = DeviceConfig.from_iotc_device_config_json_file(
            device_config_json_path=str(DEVICE_CONFIG_PATH),
            device_cert_path=str(DEVICE_CERT_PATH),
            device_pkey_path=str(DEVICE_KEY_PATH),
        )
        # connect_tries=2 is one attempt. The app loop retries, so it can also notice a new configuration.
        client = Client(
            config=config,
            callbacks=Callbacks(command_cb=on_command, disconnected_cb=on_disconnect),
            settings=ClientSettings(connect_tries=2)
        )
        watch_connection(client, config.duid)
    client.connect()


def run_command(msg):
    global last_command, last_result, next_telemetry
    if msg is None:
        # Disconnected: don't leave the rover driving with nobody able to stop it.
        stop()
        if client is None or not client.is_connected():
            CONNECTED_PATH.unlink(missing_ok=True)
        return
    print(f"command: {msg.command_name} {msg.command_args}", flush=True)
    args, result = delivery.check(msg.command_args, time.time())
    if result is None:
        trim_before = list(rover.trim)
        try:
            result = f"ok: {rover.handle(msg.command_name, args)}"
        except CommandError as e:
            result = f"failed: {e}"
        if rover.trim != trim_before:
            TRIM_PATH.write_text(json.dumps(rover.trim))
    # The tag stays in the reported command: the dashboard looks for its id there.
    last_command = " ".join([msg.command_name, *(msg.command_args or [])])
    last_result = result
    next_telemetry = min(next_telemetry, time.monotonic() + TELEMETRY_AFTER_COMMAND_S)
    if msg.ack_id is not None and client is not None:
        is_ok = result.startswith("ok")
        client.send_command_ack(msg, C2dAck.CMD_SUCCESS_WITH_ACK if is_ok else C2dAck.CMD_FAILED, result)


def send_telemetry():
    fl, fr, rl, rr = rover.trim
    client.send_telemetry({
        "drv": 1 if Bridge.call("is_ready") else 0,
        "cmd": last_command,
        "cmd_result": last_result,
        "up": int(time.monotonic() - start_time),
        "tfl": fl,
        "tfr": fr,
        "trl": rl,
        "trr": rr,
        "version": VERSION,
    })


def loop():
    global config_stamp, next_telemetry, next_connect_attempt, next_config_check
    now = time.monotonic()
    if now >= next_config_check:
        next_config_check = now + CONFIG_CHECK_PERIOD_S
        stamp = get_config_stamp()
        if stamp != config_stamp:
            config_stamp = stamp
            disconnect()
            next_connect_attempt = now
    if config_stamp is not None and (client is None or not client.is_connected()) and now >= next_connect_attempt:
        try:
            connect()
        except Exception as e:
            print(f"/IOTCONNECT connect failed: {e}", flush=True)
        next_connect_attempt = time.monotonic() + RECONNECT_PERIOD_S
        next_telemetry = 0.0
    try:
        run_command(commands.get(timeout=0.05))
    except queue.Empty:
        pass
    if client is not None and client.is_connected() and now >= next_telemetry:
        next_telemetry = now + TELEMETRY_PERIOD_S
        try:
            send_telemetry()
        except Exception as e:
            print(f"telemetry failed: {e}", flush=True)


CONNECTED_PATH.unlink(missing_ok=True)
print("motor shield:", status(), flush=True)
if get_config_stamp() is None:
    print("Not set up with /IOTCONNECT yet, see the README.", flush=True)
App.run(user_loop=loop)
