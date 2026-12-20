#!/bin/sh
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

# Run receiver checks as the service account so administrator privileges cannot hide decoder access problems.

# Report local health without displaying credentials or authentication headers.
set -eu
if [ -t 1 ]; then
    printf '%s\n' '' '  IONWINGS  /  STATION DIAGNOSTICS' '  -------------------------------------------------------------'
fi
[ "$(id -u)" -eq 0 ] || { echo 'Run: sudo bash diagnostics.sh' >&2; exit 1; }
if [ -t 1 ]; then printf '\n  %s\n' 'BOOT       /  Automatic startup'; fi
systemctl is-enabled ionwings-station-agent.service || true
if [ -t 1 ]; then printf '\n  %s\n' 'SERVICE    /  Station Agent'; fi
systemctl is-active ionwings-station-agent.service || true
if [ -t 1 ]; then printf '\n  %s\n' 'RECEIVER   /  Decoder and feeder checks'; fi
runuser -u ionwings-agent -- env PYTHONPATH=/opt/ionwings/station-agent/agent /opt/ionwings/station-agent/venv/bin/python -m ionwings_agent.cli diagnostics
if [ -t 1 ]; then printf '\n  %s\n' 'LINK       /  Latest Agent report'; fi
runuser -u ionwings-agent -- env PYTHONPATH=/opt/ionwings/station-agent/agent /opt/ionwings/station-agent/venv/bin/python -m ionwings_agent.cli status
