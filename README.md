# Arduino VENTUNO Q Mecanum Rover /IOTCONNECT Demo

A four-wheel mecanum rover driven from [Avnet /IOTCONNECT](https://www.iotconnect.io/), built on the
**Arduino VENTUNO Q** and the **Adafruit Motor/Stepper/Servo Shield for Arduino**.
The VENTUNO Q has two processors, and the demo uses both.
The Linux side (Qualcomm Dragonwing IQ8) runs a Python app that connects to /IOTCONNECT with the
[/IOTCONNECT Python Lite SDK](https://github.com/avnet-iotconnect/iotc-python-lite-sdk) and receives commands.
The STM32 microcontroller runs an Arduino sketch that drives the four motors through the motor shield.
The two talk over Arduino's Bridge.

Each wheel has its own motor channel, so the rover drives forward and backward, strafes sideways,
moves diagonally and rotates in place, from movement commands sent over the cloud.
Every move runs for a set time and then stops.
The rover publishes its status (motor shield health, last command, uptime, wheel trim) to
/IOTCONNECT every 10 seconds.

You create an account, onboard the rover and drive it on one website, the
[VENTUNO Q Rover /IOTCONNECT Solution](https://rover.app.iotconnect.io/).

<img src="media/rover-profile.png" width="500"/>

## Table of Contents

1. [Prerequisites](#1-prerequisites)
2. [Board First-Time Setup](#2-board-first-time-setup)
3. [Assembling the Rover](#3-assembling-the-rover)
4. [Install the Rover App](#4-install-the-rover-app)
5. [Connect to /IOTCONNECT](#5-connect-to-iotconnect)
6. [Run the Demo](#6-run-the-demo)
7. [Resources](#7-resources)

## 1. Prerequisites

### Hardware

1. [Arduino VENTUNO Q (ABX00181)](https://store.arduino.cc/products/ventuno-q)
2. [Adafruit Motor/Stepper/Servo Shield for Arduino](https://www.adafruit.com/product/1438)
3. [LewanSoul Mecanum Wheel Chassis Car Kit](https://www.amazon.com/dp/B093WDD9N5)
4. USB-C PD power supply of 60W or more, such as a laptop charger
5. USB-C to USB-C cable rated for 60W (3A)
6. Monitor and HDMI cable
7. USB keyboard and mouse
8. A Wi-Fi network

### Tools and Materials

1. Soldering iron and solder
2. Heat-shrink tubing or electrical tape
3. Phillips screwdriver
4. Small flathead screwdriver
5. Zip ties
6. Small pliers
7. Wire strippers and cutters
8. 22 AWG stranded electronics wire

### Recommended Mounting Hardware

The board mounts to the chassis on standoffs, which come with neither the board nor the chassis:

- 4 M3 standoffs, about 20 mm long, with M3 screws and nuts

### Mobile Power (Optional)

To drive the rover around without a power cord, power it from a USB-C PD power bank instead:

- [Anker 20,000mAh 87W Power Bank](https://www.amazon.com/dp/B0CXDXP8VR)

### Software

1. A PC with `ssh`, which comes with Linux, macOS and Windows 10/11
2. A web browser

> [!NOTE]
> The VENTUNO Q only powers up from a USB-C PD supply of 9V or more, the barrel jack (12-24V) or the
> screw terminal (7-24V). A PC's USB-C port or a plain 5V USB charger won't start it,
> and the board's red fault LED blinks instead.

## 2. Board First-Time Setup

The board's first-time setup runs on its own desktop, so it needs a monitor, keyboard and mouse.

1. Connect the monitor to the board's HDMI port, and the keyboard and mouse to its two USB-A ports.
2. Power the board from the USB-C PD power supply. The first boot takes about 20-30 seconds.
3. Arduino App Lab opens on the desktop. Follow its prompts to name the board (the default is `arduino`),
   set the password of the board's `arduino` user, and connect the board to your Wi-Fi network.
   You'll use the name and password in later steps.
4. Open a terminal on your board and use the command `ip a` to see the IP address. Note this address as
   it will be needed later.

The monitor, keyboard and mouse can then come off. The board reconnects to Wi-Fi after every power-up.

## 3. Assembling the Rover

Follow
[this assembly guide video](https://www.amazon.com/live/video/0834f4dc06c44533a88f57900d84450c?ref_=cm_sw_cp_r_ib_dt_UfI0sVFk76dT1)
to build the chassis.

The **front** of the rover is the end the VENTUNO Q's heatsink and fan face once the board is mounted.
The wheels are named from that end as front-left (FL), front-right (FR), rear-left (RL) and rear-right (RR).

### Wheel Orientation

The kit has two mirror-image types of mecanum wheel, with their rollers angled in opposite directions.
FL and RR are one type, and FR and RL are the other.
Seen from above, the rollers on top of each wheel point toward the center of the rover, forming an X.
The rollers on the bottom of the wheels, touching the ground, form the opposite pattern.
Match your wheels to these photos:

<table>
  <tr>
    <td align="center"><img src="media/front-wheels.png" width="350"><br>Front, with FR on the left and FL on the right</td>
    <td align="center"><img src="media/rear-wheels.png" width="350"><br>Rear, with RL on the left and RR on the right</td>
  </tr>
</table>

### Motor Shield Headers

The shield ships with its header pins loose. Solder them on by following Adafruit's
[header installation guide](https://learn.adafruit.com/adafruit-motor-shield-v2-for-arduino/install-headers).

> [!IMPORTANT]
> Leave the shield's power jumper cap **off**. The jumper connects the motor supply to the board's
> VIN pin, and the motors get their power from a separate wire instead (see [Motor Power](#motor-power)).

### Board Mounting

Screw an M3 standoff into each of the board's four corner mounting holes.

Set the board on the top plate with the heatsink and fan facing the front, and the UNO headers toward the rear.
The two front standoffs and the rear-left standoff line up with gaps in the top plate.
Fasten those three to the plate with M3 screws and nuts through the gaps. The rear-right standoff doesn't
line up with a gap, and rests on the plate for support.

<table>
  <tr>
    <td align="center"><img src="media/front-standoffs.png" width="350"><br>Front standoffs, both fastened</td>
    <td align="center">
      <img src="media/rear-standoffs.png" width="350"><br>Rear standoffs, left fastened (green), right resting (red)
    </td>
  </tr>
</table>

> [!IMPORTANT]
> The chassis is aluminum, which conducts electricity. The standoffs keep the pins and solder joints on the
> underside of the VENTUNO Q off the top plate and its screw heads, so mount all four.
> Without standoffs, put a sheet of insulating material, such as cardboard, between the board and the
> top plate, and hold the board down with zip ties through the chassis slots.

Plug the motor shield onto the board's UNO headers.

### Motor Wiring

Each motor gets its own channel on the shield:

| Motor | Shield terminal |
|---|---|
| Front-left (FL) | **M4** |
| Front-right (FR) | **M2** |
| Rear-left (RL) | **M3** |
| Rear-right (RR) | **M1** |

```
            FRONT
   FL (M4)          (M2) FR
        \           /
          \       /
            \   /
              X
            /   \
          /       \
        /           \
   RL (M3)          (M1) RR
            REAR
```

The shield has two 5-position motor terminal blocks, **M1, M1, GND, M2, M2** on one side and
**M3, M3, GND, M4, M4** on the other. The center **GND** screw on each block stays empty.
It's only used by stepper motors.

The motor leads are too short to reach the shield on the top plate, so each one needs an extension.
For each motor:

1. Cut the connector off the motor's two leads.
2. Cut two 22 AWG stranded extension wires long enough to reach from the motor, up past the edge of the
   top plate, to the shield's terminal blocks, with a few centimeters of slack.
3. Strip about 1 cm from each lead and each extension wire, twist each lead together with one extension
   wire, and solder.
4. **Insulate both joints** with heat-shrink tubing or electrical tape.
   A bare joint touching the aluminum chassis or another joint will short the motor output.
5. Label both extension wires with the motor's name (FL, FR, RL or RR) on a piece of tape near the end,
   so you know which pair of wires belongs to which motor.
6. Strip about 5 mm from the end of each extension wire, twist the strands, and clamp the two wires under
   the two screws of the motor's channel, using the small flathead screwdriver.
   Give each wire a gentle tug.

<table>
  <tr>
    <td align="center"><img src="media/m1-m2-terminals.png" width="350"><br>M1 (RR) and M2 (FR)</td>
    <td align="center"><img src="media/m3-m4-terminals.png" width="350"><br>M3 (RL) and M4 (FL)</td>
  </tr>
</table>

Which of a motor's two wires goes to which screw doesn't matter at this point. It only sets the direction
the wheel spins, which the direction test in [Step 6](#wheel-direction-test) checks.

### Motor Power

The shield takes motor power only from its 2-position power terminal block, marked **+** and **−**.
The motors run from the VENTUNO Q's 5V supply through one wire:

1. Find the shield's **5V** pin on its power header, and the unused hole labeled **5v** just above it.
2. Solder one end of a short 22 AWG wire into that unused 5v hole.
3. Clamp the other end under the power terminal's **+** screw.

The **−** screw is already connected to ground on the shield, so it needs no wire.

<img src="media/5v-connection.png" width="350"/>

Once the board is powered, the shield's green **Power** LED lights:

<img src="media/power-led.png" width="350"/>

The board's 5V supply is limited to 2.8A. The rover app ramps the motors up over 200 ms so that
four motors starting together stay under that limit.

### Mobile Power (Optional)

To use the power bank, turn it sideways and fasten it in the middle "cargo" section of the chassis,
below the top plate, with zip ties. Run a USB-C to USB-C cable from the power bank's USB-C port up to the
board's USB-C port.

<img src="media/secure-battery.png" width="500"/>

> [!NOTE]
> When you first connect the board, the power bank may not start supplying power on its own.
> Press the power bank's button once to wake it and boot the board.
> The board draws enough current to keep the power bank on after that.

### Cable Management

Use zip ties to bundle the motor leads and extension wires against the chassis,
as shown below, and route them well clear of the wheels and their rollers.
A wire caught in a mecanum wheel's rollers can stall the motor or pull a joint apart.

<img src="media/rover-underside.png" width="500"/>

## 4. Install the Rover App

With the board powered and on Wi-Fi, connect to it from your PC over SSH. Use the IP address from Step 2,
and enter the board's password when asked:

```bash
ssh arduino@<board-ip>
```

Then download and run the installer on the board:

```bash
curl -fLO https://avnetpublicaccess.s3.us-east-1.amazonaws.com/ventuno-q-rover-2.0.0.zip
python3 -m zipfile -e ventuno-q-rover-2.0.0.zip .
bash ventuno-q-rover/install.sh
```

The first build takes a few minutes. When it finishes, the installer prints the motor shield's status:

```
motor shield: shield ok, duty 0 0 0 0
The rover app is installed and running. It starts by itself whenever the board boots.
```

If it prints `no motor shield` instead, check that the shield sits fully on the board's headers.

Keep the extracted `ventuno-q-rover` folder and the SSH session. Step 5 uses both.

> [!TIP]
> To update the rover app later, run the same commands again.
> The rover's certificate, configuration and wheel trim are kept.

## 5. Connect to /IOTCONNECT

The last step moves from this guide to the **VENTUNO Q Rover /IOTCONNECT Solution**, a website where you create a
free account, onboard your rover to [Avnet /IOTCONNECT](https://www.iotconnect.io/) and drive it.

<p align="center">
  <a href="https://rover.app.iotconnect.io/"><img src="media/open-solution-button.svg" width="820" alt="Click here to open the Rover /IOTCONNECT Solution"></a>
</p>

The Solution walks you through these steps and shows the exact commands.

1. **Create your account.** Click **Create a free account**. You get your own private space in /IOTCONNECT for
   your rovers.
2. **Add your rover.** Click **Add a rover** and choose a Unique ID for it, made of letters, numbers and hyphens.
   It must be unique across every user, so include your name, for example `rover-ann-1`. On the board, run:

   ```bash
   bash ~/ventuno-q-rover/iotconnect.sh cert <your-unique-id>
   ```

   The rover creates its own key and certificate. The key stays on the board. Paste the printed certificate, from
   `-----BEGIN CERTIFICATE-----` to `-----END CERTIFICATE-----`, into the form and click **Add rover**.
3. **Install the configuration.** The Solution shows one command with your rover's configuration built in.
   Click **Copy command**, paste it into the SSH window and press **Enter**. Wait for `/IOTCONNECT connected.`
4. **Open the dashboard.** Click **Open the dashboard**. The indicator next to your rover's name shows **live**.

To check the connection later, run `bash ~/ventuno-q-rover/iotconnect.sh status` on the board.

To use an /IOTCONNECT account of your own instead, see [docs/own-account.md](docs/own-account.md).

## 6. Run the Demo

The rover app starts by itself every time the board boots.
To drive the rover without a power cord, move the board's USB-C cable from the power supply to the
power bank. The board restarts, and the rover app starts about a minute later.

Log in to the [Solution](https://rover.app.iotconnect.io/) to open the dashboard:

<img src="media/solution-dashboard.png" width="800"/>

| Panel | Contents |
|---|---|
| Status | Motor shield health, the last command and its result, time since the app started, and wheel trim |
| Safety | **Stop** stops all four wheels |
| Drive | Forward, backward, sideways, diagonals and rotation, at the **Speed %** and for the **Seconds** you set |
| Wheel direction test | Spins one wheel at a time, see [below](#wheel-direction-test) |
| Trim | The speed trim of each wheel, see [Calibration](#calibration) |
| Advanced | `move` and `drive` mix directions, and `wheels` sets each wheel's speed |
| Activity | Every command sent, and the result the rover reported for it |

If /IOTCONNECT is slow to deliver a command, the dashboard sends it again after 3 seconds, and the rover runs it
only once. **My rovers** adds and removes rovers, and shows a rover's configuration command again.

See [DEVELOPER.md](DEVELOPER.md#rover-commands) for the full command and telemetry reference.

### Wheel Direction Test

Set the rover on a box or cup so its wheels spin freely, then press each button in the dashboard's
**Wheel direction test** panel. Each one should spin the wheel it names **forward** for 2 seconds.

- **The wrong wheel spins:** that motor is on the wrong channel. Check it against the table in
  [Motor Wiring](#motor-wiring).
- **The right wheel spins backward:** swap that motor's two wires on its terminal block.

Then put the rover on the floor, set **Speed %** to 40, and try **Forward**, **Right**, **Fwd-right**
and **Rotate right**.

- **Right moves the rover left:** all four wheels are on the wrong corners.
  Swap FL with FR and RL with RR. See [Wheel Orientation](#wheel-orientation).
- **Right turns the rover, barely moves it or makes it shudder:** two of the wheels are on the wrong corners.
  Check each wheel against [Wheel Orientation](#wheel-orientation).

> [!TIP]
> Mecanum wheels need grip. Run the demo on concrete, a rubber mat or low carpet.
> On a smooth table or glossy floor the rollers slip and strafing drifts.

### Calibration

Some rovers drift because one wheel runs faster than the others.
The **Trim** fields set each wheel's speed as a percent (50-100) of what a move asks for.
On a good surface, set **Speed %** to 50 and **Seconds** to 2, press **Forward**, **Left** and **Right**, and watch
the drift:

- **Curves right going forward:** the left wheels are stronger. Lower FL and RL in steps of about 5,
  starting with FL 95, FR 100, RL 95, RR 100. Curving left is the opposite.
- **Drifts forward going left and backward going right:** the front-right and rear-left wheels are stronger.
  Lower FR and RL, starting with FL 100, FR 95, RL 95, RR 100. The opposite drift means lowering FL and RR.

Click **Save trim** after each change, and repeat until the rover drives and strafes straight.
The rover keeps the trim after a restart. Set all four fields to 100 to clear it.

## 7. Resources

- [VENTUNO Q Rover /IOTCONNECT Solution](https://rover.app.iotconnect.io/), to onboard and drive your rover
- [docs/own-account.md](docs/own-account.md), for using your own /IOTCONNECT account instead of the Solution
- [DEVELOPER.md](DEVELOPER.md), covering the app's architecture, the full command and telemetry reference,
  and how to change the wheel layout. Not needed just to run the demo.
- [dashboard/README.md](dashboard/README.md), the Solution's own documentation (architecture, deployment)
  for whoever maintains or hosts it. Not needed just to use it.
- [Arduino VENTUNO Q](https://store.arduino.cc/products/ventuno-q) and
  [Arduino App Lab](https://docs.arduino.cc/software/app-lab/)
- [Adafruit Motor Shield V2 guide](https://learn.adafruit.com/adafruit-motor-shield-v2-for-arduino)
- [/IOTCONNECT Python Lite SDK](https://github.com/avnet-iotconnect/iotc-python-lite-sdk)
- [iotc-mchp-dspic33](https://github.com/avnet-iotconnect/iotc-mchp-dspic33) (same rover chassis driven by
  a Microchip dsPIC33AK Curiosity board)
