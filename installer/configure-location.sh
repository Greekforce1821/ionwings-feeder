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

# Use the installed Python environment so moving an antenna requires no package installation.

# Edit only the installed Agent's private position; restart only with explicit approval.
set -eu
if [ -t 1 ]; then
    printf '%s\n' '' '  IONWINGS  /  ANTENNA POSITION' '  -------------------------------------------------------------'
fi
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
[ "$(id -u)" -eq 0 ] || { echo '[ IonWings ] Execute: sudo bash configure-location.sh' >&2; exit 1; }
[ -t 0 ] && [ -t 1 ] || { echo '[ IonWings ] Use an interactive terminal.' >&2; exit 1; }
[ "$#" -eq 0 ] || { echo 'Enter measurements at the prompts only.' >&2; exit 2; }
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
python=/opt/ionwings/station-agent/venv/bin/python
[ -x "$python" ] || { echo 'Installed Station Agent required. Check the installation with your administrator.' >&2; exit 1; }
exec "$python" -IB "$ROOT/lib/installer.py" --location
