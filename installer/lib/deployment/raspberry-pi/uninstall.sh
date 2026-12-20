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

# Require explicit approval before disabling automatic startup and stopping the running Agent.

# Retain credentials, outbox and application files for deliberate recovery or removal.
set -eu
[ "$(id -u)" -eq 0 ] && [ "${1:-}" = --approved ] || { echo 'Usage: sudo sh uninstall.sh --approved' >&2; exit 2; }
if [ -f /etc/systemd/system/ionwings-station-agent.service ]; then
    systemctl disable --now ionwings-station-agent.service
    rm /etc/systemd/system/ionwings-station-agent.service
    systemctl daemon-reload
fi
echo 'Only the IonWings service was removed. Agent files, account, private config and buffered history are retained for recovery.'
