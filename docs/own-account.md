# Using Your Own /IOTCONNECT Account

The [VENTUNO Q Rover /IOTCONNECT Solution](https://rover.app.iotconnect.io/) uses Avnet's /IOTCONNECT account.
To connect the rover to an account of your own instead, follow the [README](../README.md) up to and including
Step 4, then follow this guide in place of Step 5.

## 1. Cloud Account Setup

An /IOTCONNECT account with an **AWS backend** is required. If you need to create an account, a
**free trial subscription** is available — no credit card required:

- Sign
  up: [https://subscription.iotconnect.io/subscribe?cloud=aws](https://subscription.iotconnect.io/subscribe?cloud=aws)
  (see
  the [AWS Marketplace option](https://github.com/avnet-iotconnect/avnet-iotconnect.github.io/blob/main/documentation/iotconnect/subscription/iotconnect_aws_marketplace.md)
  if you prefer)
- Log in: [https://console.iotconnect.io/login](https://console.iotconnect.io/login)

> [!NOTE]
> Be sure to check your SPAM folder for the temporary password after registering if you don't see
> it after a couple of minutes.

## 2. Import the Device Template

The template defines the rover's telemetry and its movement commands.

1. Log in at [console.iotconnect.io](https://console.iotconnect.io).
2. Open the **Device** module:

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/device-page.png" width="300"/>

3. At the bottom of the page, click **Templates**:

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/templates-button.png" width="500"/>

4. Click **Create Template**:

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/create-template-button.png" width="300"/>

5. Click **Import**, and select
   [`templates/ventuno-rover-template.json`](../templates/ventuno-rover-template.json):

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/import-button.png" width="300"/>

## 3. Print the Device Certificate

On the board, over SSH, run this command. Replace `MYUNIQUEID` with a Unique ID of your own choosing, made of letters,
numbers and hyphens:

```bash
bash ~/ventuno-q-rover/iotconnect.sh cert MYUNIQUEID
```

The script prints the device certificate, from `-----BEGIN CERTIFICATE-----` to `-----END CERTIFICATE-----`.
Running it again with the same Unique ID prints the same certificate.

## 4. Create the Device in /IOTCONNECT

1. In the /IOTCONNECT console, go to the **Device** page and click **Create Device**:

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/create-device-button.png" width="300"/>

2. Set the Unique ID and Device Name:

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/device-name.png" width="700"/>

   - **Unique ID**: the **exact same** `MYUNIQUEID` value you used in Step 3
   - **Device Name**: a display name for the /IOTCONNECT console, which can use spaces

3. Select your **Entity**:

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/select-entity.png" width="400"/>

4. Select the `vqrover` template you imported in [Step 2](#2-import-the-device-template):

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/template-name.png" width="500"/>

5. Under **Device Certificate**, choose **Use my certificate**, and paste the certificate the script printed,
   including the `BEGIN` and `END` lines:

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/use-my-cert.png" width="400"/>

6. Click **Save & View**.
7. On the device page, click the paper-and-cog icon above **Connection Info** to download the device
   configuration file, and save it as `iotcDeviceConfig.json`:

   <img src="https://raw.githubusercontent.com/avnet-iotconnect/iotc-python-lite-sdk-demos/main/common/media/paper-and-cog.png" width="400"/>

## 5. Install the Device Configuration

On the board, run:

```bash
bash ~/ventuno-q-rover/iotconnect.sh config
```

Open `iotcDeviceConfig.json` in a text editor, copy all of it and paste it into the SSH window.
Then press **Enter** and **Ctrl+D**. Wait for `/IOTCONNECT connected.`

## 6. Drive the Rover

Open the [own-account dashboard](https://ggdhq09rvj.execute-api.us-east-1.amazonaws.com) and sign in with your
/IOTCONNECT solution key, environment, email and password. The environment is shown under
**Settings &rarr; Key Vault** in the console.

Commands can also be sent from the device's **Commands** tab in the console. Select the command (`wheels`),
enter the rest (`30 0 0 0 2000`) as its parameter, and click **Execute Command**.
See [DEVELOPER.md](../DEVELOPER.md#rover-commands) for every command. Telemetry is on the device's **Live Data** tab.

To host your own copy of the dashboard, see [dashboard/README.md](../dashboard/README.md#deployment).
