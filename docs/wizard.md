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
<!-- Record the capture version so operators can distinguish older prompts from the current installer. -->

[IonWings Feeder](../README.md) / Terminal walkthrough

# Inside the installer

These are terminal captures of all eight prompts from the signed **v1.0.0-rc.5** package, with **Agent v0.1.4**. Each prompt ran separately in a local terminal. No station was activated. The secret field shows masking with harmless keystrokes.

[Start](#1-welcome) · [Credentials](#2-station-uuid) · [Decoder](#5-decoder-directory) · [Antenna](#6-receiver-latitude) · [Activation](#review-and-activate)

Use **Enter** to continue, **Backspace** to edit and **Esc** to cancel in full-screen mode. The eight segments track completed prompts, the current step and what remains. A UTF-8 terminal of 80 columns by 24 rows shows the full IonWings masthead. The compact layout works down to 64 by 18. Smaller terminals switch to plain text at startup. For plain text, use `sudo bash install.sh --plain` instead.

## 1. Welcome

Have the three credentials and antenna position ready. Type `START` to continue. The administrator assigns the station name in IonWings.

![Welcome prompt with START entered](terminal/welcome.png)

## 2. Station UUID

Copy **Station UUID** from the setup panel for the receiver you are installing. This identifies the station and stays the same when its key changes.

![Station UUID prompt with an empty input field](terminal/station-uuid.png)

## 3. Key UUID

Use the **Key UUID** belonging to that station and the secret you were just given. The wizard also calls this the Key ID.

![Key UUID prompt asking for the matching credential identifier](terminal/key-uuid.png)

## 4. Station Secret

Paste the secret once. The full-screen wizard masks the input. If you have lost it, ask your administrator for a replacement.

![Station secret prompt showing only masking characters](terminal/secret.png)

## 5. Decoder directory

Choose the directory containing the decoder's current `aircraft.json`. If the proposed directory is right, press **Enter**. Otherwise enter its absolute path, without the filename.

![Decoder prompt showing no detected directory on the capture machine](terminal/decoder.png)

This capture machine had no running decoder. On your Pi the wizard checks for live decoder data before accepting a path. [Help finding the decoder](operations.md#no-decoder-found)

## 6. Receiver latitude

Enter the fixed antenna's latitude in decimal degrees, from -90 to 90. North is positive and south is negative.

![Receiver latitude input and valid range](terminal/latitude.png)

## 7. Receiver longitude

Enter longitude from -180 to 180. East is positive and west is negative. Check the sign before continuing.

![Receiver longitude input and direction convention](terminal/longitude.png)

## 8. Antenna altitude

Enter metres above **mean sea level (MSL)**. Include the antenna's mounting height above the ground. The accepted range is -500 to 10,000 metres.

![Antenna altitude prompt explaining the MSL reference](terminal/altitude.png)

## Review and activate

Confirm that the decoder directory is correct and the destination is `station.ionwings.gr`. Type `INSTALL` to approve. Setup reports configuration, service startup and verification separately. During a longer wait, the verification line shows elapsed time and the actual service and startup states. The installer waits up to 120 seconds for the running service to report a fresh decoder status and an acknowledged transmission.

The **ON AIR** message requires fresh decoder data, an acknowledged Agent transmission and an active service enabled at boot. If the check times out, watch the recovery messages before retrying.

[Confirm the first transmission](../README.md#4-confirm-your-first-transmission) · [Troubleshooting](operations.md)

## Already installed?

Use [the antenna relocation guide](operations.md#moving-the-antenna) to change latitude, longitude or altitude independently with `sudo bash install.sh --location`. The eight setup screens above are for first installation only.
