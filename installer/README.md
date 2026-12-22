<!--
#
#                         __..----~~~~~~~~----..__
#                   _..-''    __..----------..__  ``-.._
#               _.-'     _.-''                ``-._   `-._
#            .-'     _.-'                          `-._   '-.
#           /__..---'                                  `---..__\
#
#
#       ___ ___  _  _ __        _____ _  _  ___ ___
#      |_ _/ _ \| \| |\ \      / /_ _| \| |/ __/ __|
#       | | (_) | .` | \ \ /\ / / | || .` | (_ \__ \
#      |___\___/|_|\_|  \_/\_/ |___|_|\_|\___|___/
#
#
#              BEYOND THE HORIZON. BEYOND THE DATA.
#                         THIS IS IONWINGS.
#
#                    https://ionwings.gr
#
#               Copyright (c) 2026 IonWings.
#                     All rights reserved.
#
-->
<!-- This guide travels inside the ZIP and must remain usable without access to the repository. -->

# IonWings Feeder

**Installation candidate:** 1.0.0-rc.11
**Station Agent:** 0.1.5
**Network:** https://station.ionwings.gr

## 1. Before you begin

You need a Raspberry Pi running a supported Raspberry Pi OS or Debian release with systemd, a working ADS-B decoder (`dump1090-fa` or `readsb`), Internet access and sudo permission. The IonWings administrator must deploy the compatible 0.1.5 server-side ingestion update first.

Ask the IonWings administrator to create your station and send you these three credentials privately:

- Station UUID
- Key UUID
- Station Secret

Prepare the following **mandatory receiver location details** before installation:

- **Latitude:** decimal degrees, from -90 to 90 (north positive, south negative).
- **Longitude:** decimal degrees, from -180 to 180 (east positive, west negative).
- **Antenna altitude:** metres above mean sea level (MSL), from -500 to 10000. Include the antenna's mounting height; this is not just the height above ground.

Use the actual fixed receiver antenna location. Do not copy another station's coordinates or credentials. The station name is assigned in the IonWings administration panel. The location is stored privately and reported by the Agent; it does not automatically make the position public or configure third-party MLAT clients. An administrator-configured server position may take precedence.

## 2. Transfer the ZIP to your Raspberry Pi

On your Mac or Linux computer, open Terminal. Execute this command (replace `YOUR_USER` and `YOUR_PI_HOST` with your own SSH username and host):

```bash
scp ~/Downloads/ionwings-feeder-v1.0.0-rc.11.zip YOUR_USER@YOUR_PI_HOST:~/
```

Connect to your Raspberry Pi. Execute this command:

```bash
ssh YOUR_USER@YOUR_PI_HOST
```

## 3. Extract the installer

If `unzip` is not already installed, execute:

```bash
command -v unzip >/dev/null || (sudo apt-get update && sudo apt-get install -y unzip)
```

Execute these commands:

```bash
cd ~
sha256sum ionwings-feeder-v1.0.0-rc.11.zip
unzip ionwings-feeder-v1.0.0-rc.11.zip
cd ionwings-feeder
sha256sum -c SHA256SUMS
```

Compare the ZIP SHA-256 with the checksum supplied through an authenticated channel by the IonWings administrator. All internal checksum entries should say `OK`. The internal manifest alone is not a cryptographic release signature. Review the installer before granting sudo access.

## Older Debian and Python altinstall

On Debian 10 Buster, `python3` can still report 3.7.3 after `make altinstall`. Keep the Debian interpreter intact. For a new receiver, prefer a supported Debian or Raspberry Pi OS release. The installer can use an existing Python 3.11 or newer alongside the system Python. This does not upgrade the operating system.

Extract the latest verified release ZIP into a new empty directory. From its `ionwings-feeder` folder, run `bash install.sh --check`. The installer tries the system interpreter first and then numbered binaries in `/usr/bin` and `/usr/local/bin`. Look for `Selected /usr/local/bin/python3.11 (Python 3.11.11)` or another compatible version. The wizard and Agent virtual environment use the selected interpreter. Keep it installed.

If the check fails, inspect the first skipped interpreter message for the local build. The binary must be a regular file owned by root, with no group or world write access to it or its parent directories. Check the compiled modules with

```sh
/usr/local/bin/python3.11 -IB -c 'import ssl, sqlite3, tomllib, venv, zlib, hashlib; print(ssl.OPENSSL_VERSION, sqlite3.sqlite_version)'
```

A missing `_ssl` or `_sqlite3` indicates an incomplete build. Ask the administrator to rebuild with the corresponding development libraries or migrate to a supported OS. Never redirect `/usr/bin/python3`. If an Agent already exists, preserve its settings and use the approved update procedure. This ZIP is for fresh setup.

## 4. Install IonWings Feeder

Execute this command:

```bash
sudo bash install.sh
```

The installer checks Python 3.11+, the required Python modules and a working virtual environment. If any prerequisites are missing, it downloads and installs only the required packages using the Pi's configured APT repositories. If the requirements are already satisfied, it does not download packages. It does not install a decoder, perform a full operating system upgrade or change existing ADS-B feeder configurations. Required APT dependencies may be installed or upgraded by the package manager.

Follow the **IonWings** installation wizard:

1. Type `START` and press Enter.
2. Enter your **Station UUID**.
3. Enter your **Key UUID**.
4. Enter your **Station Secret** (the text is hidden).
5. Confirm the detected decoder directory, or enter your own absolute path containing fresh `aircraft.json`.
6. Enter your **receiver latitude** in decimal degrees.
7. Enter your **receiver longitude** in decimal degrees.
8. Enter your **antenna altitude above mean sea level** in metres.
9. Type `INSTALL` and press Enter to authorize the IonWings configuration, private location reporting and service activation.
10. Wait for the **INSTALLATION COMPLETE** screen.

All three location values are mandatory. Empty, out-of-range and non-finite numbers are rejected. The service uses the original Agent 0.1.5 signed ingestion protocol at `https://station.ionwings.gr/api/v1/stations/ingest`.

The installer verifies readable decoder data and an authenticated signed heartbeat, enables the service on boot and waits for a current runtime acknowledgement from Agent 0.1.5. Confirm the reported position, station identity and aircraft on the website after installation.

The progress strip follows all eight prompts. Use Enter to continue and Esc to cancel in full-screen mode. Use an 80 by 24 UTF-8 terminal for the full display. The compact view fits 64 by 18. Smaller terminals start in plain mode, where Ctrl+C cancels.

After approval, follow the three activation stages. The Agent is only reported ON AIR after a fresh runtime acknowledgement, current decoder data and active, enabled service checks.

For line-by-line prompts over SSH, execute:

```bash
sudo bash install.sh --plain
```

For a read-only dependency and decoder check (no APT downloads), execute:

```bash
bash install.sh --check
```

**Important:** Use this installer only on a new IonWings station. It refuses to overwrite an existing Agent, credentials, service or retained recovery data. Automatic prerequisite installation is supported on Debian-family Linux with APT; Python 3.11+ must already be installed or available from the system repositories. If APT fails or the operating system is too old, ask your administrator to resolve the prerequisites.

Setup checks standard folders automatically, tests your selected directory at step 5 and checks again after you type `INSTALL`, before writing configuration. Each check allows 15 seconds for the decoder's `now` timestamp to advance twice. A readable file with a frozen timestamp fails even if the file was just rewritten. An empty `aircraft` list is fine. The Agent account must also be able to read the file during activation.

If the check fails, verify that the decoder is running, the Pi clock is synchronized and the decoder publishes often enough. Do not edit the file to simulate updates.

## 5. Confirm your station is online

Execute these commands:

```bash
systemctl is-active ionwings-station-agent.service
systemctl is-enabled ionwings-station-agent.service
sudo bash diagnostics.sh
```

Expected states: `active`, `enabled`, Agent version `0.1.5`, readable decoder and a recent successful transmission. Open https://station.ionwings.gr and verify your station name, reported location, last communication and live aircraft. An acknowledgement alone does not establish that the map or server location has updated.

The service starts on boot and restarts after failure with a 15-second delay. It reconnects after network outages, using the existing bounded SQLite queue. Close the SSH session after validation. The Pi must actually boot after a power outage; no router port forwarding, SSH server access from IonWings, VPN or static public IP is required.

## 6. Update your receiver location

From the verified, extracted `ionwings-feeder` directory on the Pi, use a private interactive SSH session. With installer v1.0.0-rc.11 or later and installed Agent 0.1.5, run

```sh
sudo bash install.sh --location
```

This opens the same editor as `sudo bash configure-location.sh`. You do not need new credentials, a reinstall or a reboot. If you deleted the folder, verify and extract the latest signed ZIP in a fresh directory first. Skip the new station setup.

1. Enter **latitude** in decimal degrees from -90 to 90. South is negative.
2. Enter **longitude** from -180 to 180. West is negative.
3. Enter **antenna altitude** in metres above mean sea level from -500 to 10000. Include mounting height.

Use a decimal point. Press **Enter** to keep an existing value. For example, to correct longitude alone, press Enter, type the corrected longitude, then press Enter again. If no position exists, enter all three values. Typed measurements are visible in the terminal. Keep screenshots and session recordings private.

4. Review the changed fields. Type `SAVE` to write the private configuration or press Enter to cancel. An unchanged position skips the write and restart.
5. Type `RESTART` to briefly restart only the IonWings Agent. Press Enter to defer. A saved change takes effect on the next service start, including a reboot. To apply a deferred change manually, run

```sh
sudo systemctl restart ionwings-station-agent.service
```

### Confirm the move

Run `sudo bash diagnostics.sh`. Check for an active Agent and recent successful delivery. Ask the administrator to compare the **reported** position and synchronization time in Ground Station > Stations after the next receiver report (normally every 60 seconds). A running service alone cannot confirm synchronization. An administrator override may keep the map pin at the previous position.

If the restart fails, check diagnostics before retrying. To undo a move, enter the previous measurements and save and restart again. This changes the reported antenna position only. Reception range depends on actual observations. Check third-party MLAT and decoder settings separately.

**Older installer folder (rc.5)** - Run `sudo bash configure-location.sh`, enter all three values and restart manually with the command above. That editor saves immediately after validation and has no `SAVE` or `RESTART` prompt.

## 7. Software updates and optional capabilities

The new Agent 0.1.5 supports a separately authenticated, root-installed signed release update gate. This fresh-installation ZIP does not install or replace that trusted gate or its keyring, and is not an update package.

Contact the IonWings administrator before updating. Once the administrator has independently provisioned the trusted gate and verified release key, the `update.sh` wrapper delegates to `/usr/local/lib/ionwings/verified_update.py`. Use only the original signed Agent release archive, its signed SHA-256 manifest and the administrator-approved exact digest. Do not use this fresh-installation ZIP as a release archive. The wrapper fails closed if the trusted gate is missing or unsafe. The separately provisioned gate also supports administrator-approved rollback.

Agent 0.1.5's `sample_beast` and `compress_payloads` capabilities are preserved, but disabled by default. Enable them only after the administrator has verified matching server support. There is no automatic key rotation or unattended code update in this fresh installer.

## 8. Troubleshooting and removal

- If authentication fails, verify credentials, expiration, time synchronization, Internet connectivity and compatible server deployment. Never share `/etc/ionwings/station-agent/config.toml`.
- If no decoder is found, make sure your existing decoder is active and producing current JSON data. Do not change decoder permissions or stop another feeder without owner approval.
- For a local health report, execute `sudo bash diagnostics.sh`.
- To disable and remove only the IonWings service, execute:

```bash
sudo bash uninstall.sh --approved
```

Removal preserves private settings, installed code and the buffered history for administrator-approved recovery. Do not run `install.sh` over retained recovery data. Failed fresh installations attempt rollback of newly created IonWings components. If rollback is incomplete, contact the administrator.

## Security and consent

Your secret and receiver coordinates are stored in the restricted file `/etc/ionwings/station-agent/config.toml`. The Agent uses the existing signed HTTPS ingestion protocol. It sends ADS-B observations, receiver statistics, the configured receiver position, feeder/service health and limited system telemetry; it does not collect third-party feeder passwords or SSH keys. Proceed only with the station owner's authorization. Expired/revoked keys require administrator-approved replacement.

This is a release candidate. Agent runtime 0.1.5 is unchanged from the supplied source. The installer has been tested offline, but real installation, matching production server ingestion, location acceptance and reboot recovery on the new Raspberry Pi must still be confirmed before treating this as a stable release.

Copyright (c) 2026 IonWings. Authorized distribution only. See `LICENSE`.

## Optional local history

Agent 0.1.5 leaves raw capture and startup history disabled. Existing upgrades retain their configuration. Before enabling either, back up the private configuration and verify free disk space. Set global TOML values before the location section. Set history_files between 0 and 120 for recent decoder history. Set archive_mb to 0 to disable or 8 through 8192 for compressed local Beast recording from localhost port 30005. Set archive_hours from 1 through 168. No raw file is uploaded. Monitor free space and run the agent verify-archive command under its service account. Disabling capture leaves completed files in place. Do not expose decoder ports.
