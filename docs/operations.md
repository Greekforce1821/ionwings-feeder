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
<!-- Keep recovery procedures safe for receivers already sharing data with multiple networks. -->

[IonWings Feeder](../README.md) / Station help

# Station help

Start in the extracted `ionwings-feeder` directory. If this Pi already has an Agent, keep its existing configuration and avoid rerunning the fresh installer.

## Download or verification failed

| Symptom | Next step |
| --- | --- |
| GitHub returns 404 | No GitHub account is required. Check the URL and open the [latest release](https://github.com/Greekforce1821/ionwings-feeder/releases/latest). |
| Missing Agent files | Download the **ionwings-feeder.zip** release asset. GitHub's automatic source archives only contain the installer sources. |
| Missing `gpg`, `gpgv` or `unzip` | On a supported Debian-based Pi, install the missing verification tools with `sudo apt-get install gnupg gpgv unzip`. |
| Signature, fingerprint or checksum mismatch | Stop. Confirm the fingerprint privately with your administrator. Download all four files from one release into a new directory and [verify again](../README.md#2-verify-before-installing). |

## Older Debian and Python altinstall

On Debian 10 Buster, `python3` can still report 3.7.3 after `make altinstall`. Keep the Debian interpreter intact. For a new receiver, prefer a supported Debian or Raspberry Pi OS release. The installer can use an existing Python 3.11 or newer alongside the system Python. This does not upgrade the operating system.

Extract the latest verified release ZIP into a new empty directory. From its `ionwings-feeder` folder, run `bash install.sh --check`. The installer tries the system interpreter first and then numbered binaries in `/usr/bin` and `/usr/local/bin`. Look for `Selected /usr/local/bin/python3.11 (Python 3.11.11)` or another compatible version. The wizard and Agent virtual environment use the selected interpreter. Keep it installed.

If the check fails, inspect the first skipped interpreter message for the local build. The binary must be a regular file owned by root, with no group or world write access to it or its parent directories. Check the compiled modules with

```sh
/usr/local/bin/python3.11 -IB -c 'import ssl, sqlite3, tomllib, venv, zlib, hashlib; print(ssl.OPENSSL_VERSION, sqlite3.sqlite_version)'
```

A missing `_ssl` or `_sqlite3` indicates an incomplete build. Ask the administrator to rebuild with the corresponding development libraries or migrate to a supported OS. Never redirect `/usr/bin/python3`. If an Agent already exists, preserve its settings and use the approved update procedure. This ZIP is for fresh setup.

## No decoder found

Run the read-only check. It requires no credentials and makes no network requests.

```sh
bash install.sh --check
```

Setup checks standard folders automatically, tests your selected directory at step 5 and checks again after you type `INSTALL`, before writing configuration. Each check allows 15 seconds for the decoder's `now` timestamp to advance twice. A readable file with a frozen timestamp fails even if the file was just rewritten. An empty `aircraft` list is fine. The Agent account must also be able to read the file during activation.

If the check fails, verify that the decoder is running, the Pi clock is synchronized and the decoder publishes often enough. Do not edit the file to simulate updates.

The installer looks in `/run/dump1090-fa`, `/run/readsb`, `/run/dump1090` and `/run/dump1090-mutability`. Check where your decoder writes its file and whether the modification time advances.

```sh
for dir in /run/dump1090-fa /run/readsb /run/dump1090 /run/dump1090-mutability; do
  if test -f "$dir/aircraft.json"; then
    stat -c '%y  %n' "$dir/aircraft.json"
  fi
done
```

If your decoder writes elsewhere, enter its absolute **directory** at [step 5](wizard.md#5-decoder-directory). Leave working feeder services and permissions alone.

## Station offline or authentication failed

```sh
systemctl is-active ionwings-station-agent.service
systemctl is-enabled ionwings-station-agent.service
timedatectl status
sudo bash diagnostics.sh
```

| Check | What to look for |
| --- | --- |
| Process | `active` means the service is running. `enabled` means it should start at boot. |
| Time | Confirm the Pi's clock is synchronized. Signed requests depend on accurate time. |
| Decoder | Confirm the Agent can read fresh local data. |
| Delivery | Look for a recent successful transmission. Ask your administrator to check the station's last authenticated contact and key status. |

If a key has expired, been revoked or been exposed, contact your administrator privately. A replacement belongs to the same station. Never paste the configuration file into a ticket or reinstall to change a key.

## Moving the antenna

From the verified, extracted `ionwings-feeder` directory on the Pi, use a private interactive SSH session. With installer v1.0.0-rc.6 or later and installed Agent 0.1.4, run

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

## Updates and removal

The ZIP is for fresh installations. An existing station requires an approved signed update and a separately provisioned verification tool. Contact the administrator before making changes. [Update policy](../installer/README.md#7-software-updates-and-optional-capabilities)

[Removal instructions](../installer/README.md#8-troubleshooting-and-removal) explain what stays on the Pi for recovery. Removing the service, revoking a key and deleting a station are separate operations.
