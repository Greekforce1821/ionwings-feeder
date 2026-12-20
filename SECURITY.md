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
<!-- Direct credential incidents to the inviting administrator so reports never require posting station secrets. -->

[IonWings Feeder](README.md) / Security

# Security and privacy

**Report an exposed key immediately** to the IonWings administrator who invited you, using the same private channel used for onboarding. Give the station name and approximate time of exposure. Never send the secret itself. Ask for the affected key to be revoked and, if necessary, replaced.

## What stays private

- Your Station Secret authenticates requests. The Agent stores its configuration in `/etc/ionwings/station-agent/config.toml`. Keep that file and any backups private.
- The Agent reports the configured antenna location, aircraft observations, receiver statistics, feeder health and limited system telemetry to IonWings over signed HTTPS requests. Confirm the station's location visibility with your administrator.
- Repository access is separate from station access. Do not forward the ZIP or invitations without authorization. Never commit credentials, coordinates, logs or diagnostic archives.

## Verify the release

Use the [signed package instructions](README.md#2-verify-before-installing). Confirm the primary signing fingerprint through a separate trusted channel before trusting a downloaded key. If verification fails, stop and report the release version, filename and error. Do not run the installer or disable certificate checks.

## Report a problem privately

Include the installer and Agent versions, operating system, affected step, time in UTC and a short description of what happened. Remove credentials, coordinates and host identifiers. For installation problems, start with [station help](docs/operations.md).
