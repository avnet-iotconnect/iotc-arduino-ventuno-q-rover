# VENTUNO Q Rover /IOTCONNECT Solution

<img src="../media/solution-dashboard.png" width="700"/>

A website for onboarding rovers to /IOTCONNECT and driving them. It has a product page, sign-up and log-in,
**My rovers** (add a rover from its certificate, show its configuration command, remove it), and a dashboard with
live status and every command.

It is the [XGO-Duck /IOTCONNECT Solution](https://github.com/avnet-iotconnect/iotc-arduino-uno-q-xgo-duck) adapted to
the rover, without the video, speaker and Bluetooth features.
The page is published with GitHub Pages at [https://rover.app.iotconnect.io/](https://rover.app.iotconnect.io/).
An AWS Lambda behind an HTTP API passes its /IOTCONNECT REST calls through.

The backend runs in one of two modes:

- **Portal mode** (Avnet's deployment): locked to Avnet's /IOTCONNECT account, with sign-up and device onboarding.
  People sign in with an email and password. See [Portal Mode](#portal-mode).
- **Bring-your-own-account mode** (without `portal.env`): the page shows only the dashboard. Each person signs in
  with their own solution key, environment, email and password, and the browser sends the solution key and
  environment with every request.

```
 browser (dashboard.html)
   |  fetch(API_BASE + "api/dash/...") with the user's bearer token
   v
 Lambda (lambda_function.py)
   v
 /IOTCONNECT REST API (login, device lookup, telemetry history, template-command)
```

## Panel Functions

| Panel | Source |
|---|---|
| Status | The newest telemetry message, polled every 3 seconds |
| Safety, Drive, Wheel direction test, Trim, Advanced | `POST template-command/device/{guid}/send` with the commands in [DEVELOPER.md](../DEVELOPER.md#rover-commands) |
| Activity | Commands this browser sent, and each `cmd_result` the rover reports |
| "live" indicator | Live while the newest telemetry message is under 30 seconds old |

Values are checked against the rover's limits before a command is sent.
The diagonal buttons send `move` with equal forward and sideways parts, each half of the chosen speed, so the two
wheels that turn run at that speed.

The page doesn't read command acknowledgements. It uses the `cmd` and `cmd_result` telemetry fields to confirm each
command, and re-sends one that isn't confirmed. See [Command Delivery](../DEVELOPER.md#command-delivery).
A newer command replaces the ones still waiting, so an old move is never re-sent after a Stop.

The Lambda's `/telemetry` route reads `GET Telemetry/attribute-history/device/{duid}/from/{from}/to/{to}`, which
returns each raw device message. The latest-value endpoint `GET Telemetry/device/{guid}` can return stale data
with recent timestamps, so it's only used for the live indicator when the 10-minute window is empty.

## Deployment

The page and the backend are deployed separately.

**Page.** `.github/workflows/pages.yml` publishes `dashboard.html` and the product page's photos to GitHub Pages on
each push to `main` that changes them. One-time setup in the repository, under **Settings &rarr; Pages**:

1. Set **Build and deployment &rarr; Source** to **GitHub Actions**.
2. Set **Custom domain** to `rover.app.iotconnect.io`, and turn on **Enforce HTTPS** once the certificate is ready.

The page calls the backend at the `API_BASE` constant near the top of its script. It is fixed in the page, not taken
from the link, so a crafted link can't send the sign-in form to another server.

**Backend.** You'll need an AWS account and credentials. From this folder, run:

```bash
./deploy.sh
```

Re-run it after changing `lambda_function.py`, `iotc_client.py` or `portal.py`. `PORTAL_SECRET_ID= ./deploy.sh` deploys
without portal mode. It prints the API's URL. If that isn't the page's `API_BASE`, update `API_BASE` and push.

| Variable | Default | Use |
|---|---|---|
| `TEMPLATE_CODE` | `vqrover` | Template code the device picker is limited to. Empty lists every device |
| `AWS_REGION` | `us-east-1` | Region for the Lambda and API |
| `FUNCTION_NAME` / `ROLE_NAME` / `API_NAME` | `vq-rover-solution-api` / `-lambda` / `vq-rover-solution` | Resource names |
| `PAGE_URL` | `https://rover.app.iotconnect.io/` | Where the API's own address redirects |

`aws-deploy-policy.json` is the IAM policy the deploying user needs. It is not the Lambda's execution role.

### Own-Account Dashboard

[docs/own-account.md](../docs/own-account.md) links the rover's first dashboard, a separate deployment
(`vq-rover-dashboard-api`) that people sign in to with their own solution key. `deploy.sh` doesn't touch it.
Its source is in this repository's history, before the Solution was added.

## Portal Mode

`deploy.sh` turns portal mode on when `portal.env` (or the environment) sets `PORTAL_SECRET_ID`.

| Route | What it does |
|---|---|
| `GET /api/dash/config` | Tells the page whether portal mode is on, whether sign-up needs a code, and the CAPTCHA site key |
| `POST /api/dash/signup` | Creates an entity under `PORTAL_PARENT` and a user with `USER_ROLE` in it, then signs them in |
| `GET /api/dash/me` | The signed-in person's email, entity, and whether they signed up on this site (`siteAccount`) |
| `POST /api/dash/device/add` | Creates a rover in the person's entity from its Unique ID and certificate, and returns its `iotcDeviceConfig.json` |
| `POST /api/dash/device/remove` | Deletes one of the person's rovers |
| `GET /api/dash/device/config?uniqueId=` | The rover's `iotcDeviceConfig.json` again |

The solution key and an admin login are in a Secrets Manager secret,
`{solution_key, admin_user, admin_pass, env, pf, turnstile_secret}`. It is the XGO-Duck Solution's secret,
`xgoduck-portal/iotconnect`, because both sites use the same /IOTCONNECT account. Changing it changes both sites.
`deploy.sh` gives the Lambda's role read access to that one secret.

Limits:

- Everything the admin login creates is under `PORTAL_PARENT`. For a person whose own entity is directly under it (a
  sign-up), adding and removing rovers go through the admin login, only for rovers in that entity.
- Any other /IOTCONNECT login adds and removes rovers with its own token, so its role and entity decide which rovers
  it can reach.
- Devices, telemetry and commands use the person's own token, so /IOTCONNECT limits them to their entity.
- Each sign-up can have `MAX_DEVICES_PER_USER` rovers (default 3), and sign-up stops at `MAX_SIGNUPS` entities
  (default 500). Sign-up needs `SIGNUP_CODE` when it's set.
- Each sign-up is logged as a JSON `signup` line in the Lambda's CloudWatch Logs, without the password.

### CAPTCHA Setup

Sign-up needs a solved [Cloudflare Turnstile](https://developers.cloudflare.com/turnstile/) CAPTCHA. The Solution
shares the XGO-Duck Solution's widget. In the [Cloudflare dashboard](https://dash.cloudflare.com/), open **Turnstile**,
select that widget, and add `rover.app.iotconnect.io` to its hostnames.

To use a separate widget, put its site key in `portal.env` as `TURNSTILE_SITE_KEY`, and its secret key as
`turnstile_secret` in a separate Secrets Manager secret named by `PORTAL_SECRET_ID`.

## Files

| File | Contents |
|---|---|
| `lambda_function.py` | The backend: `/api/dash/login`, `/bootstrap`, `/telemetry` and `/command`. `/` redirects to the page |
| `iotc_client.py` | /IOTCONNECT REST client |
| `portal.py` | Portal mode: the secret, sign-up and device management |
| `portal.env` | Avnet's portal settings for `deploy.sh`: the secret's name and the entity, role and template GUIDs |
| `dashboard.html` | The page, published by GitHub Pages |
| `aws-deploy-policy.json` | IAM policy for the deploying user |
| `deploy.sh` | Creates or updates the backend: IAM role, Lambda and HTTP API |

`tests/test_dashboard_lambda.py` covers the backend's routes.
