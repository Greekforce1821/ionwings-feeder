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

# Read-only local health report; never displays configuration or authentication headers.
set -eu
[ "$(id -u)" -eq 0 ] || { echo 'Run: sudo bash diagnostics.sh' >&2; exit 1; }
systemctl is-enabled ionwings-station-agent.service || true
systemctl is-active ionwings-station-agent.service || true
runuser -u ionwings-agent -- env PYTHONPATH=/opt/ionwings/station-agent/agent /opt/ionwings/station-agent/venv/bin/python -m ionwings_agent.cli diagnostics
runuser -u ionwings-agent -- env PYTHONPATH=/opt/ionwings/station-agent/agent /opt/ionwings/station-agent/venv/bin/python -m ionwings_agent.cli status
