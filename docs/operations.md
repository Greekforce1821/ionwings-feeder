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

[IonWings Feeder](../README.md) / Station help

# Station help

Start in the extracted `ionwings-feeder` directory. If this Pi already has an Agent, keep its existing configuration and avoid rerunning the fresh installer.

## Download or verification failed

| Symptom | Next step |
| --- | --- |
| GitHub returns 404 | Accept the repository invitation and sign in with that GitHub account. Open the [latest release](https://github.com/Greekforce1821/ionwings-feeder/releases/latest). |
| Missing Agent files | Download the **ionwings-feeder.zip** release asset. GitHub's automatic source archives only contain the installer sources. |
| Missing `gpg`, `gpgv` or `unzip` | On a supported Debian-based Pi, install the missing verification tools with `sudo apt-get install gnupg gpgv unzip`. |
| Signature, fingerprint or checksum mismatch | Stop. Confirm the fingerprint privately with your administrator. Download all four files from one release into a new directory and [verify again](../README.md#2-verify-before-installing). |

## No decoder found

Run the read-only check. It requires no credentials and makes no network requests.

```sh
bash install.sh --check
```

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

From the extracted directory, run the location editor and enter all three measurements.

```sh
sudo bash configure-location.sh
```

After saving the approved location, restart only the IonWings service.

```sh
sudo systemctl restart ionwings-station-agent.service
sudo bash diagnostics.sh
```

Ask the administrator to confirm synchronization. A manual station override may take precedence. Third-party MLAT locations are managed separately.

## Updates and removal

The ZIP is for fresh installations. An existing station requires an approved signed update and a separately provisioned verification tool. Contact the administrator before making changes. [Update policy](../installer/README.md#7-software-updates-and-optional-capabilities)

[Removal instructions](../installer/README.md#8-troubleshooting-and-removal) explain what stays on the Pi for recovery. Removing the service, revoking a key and deleting a station are separate operations.
