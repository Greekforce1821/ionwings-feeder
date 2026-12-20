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

# Edit only the installed Agent's private position; restarting the service is a separate approved action.
set -eu
if [ -t 1 ]; then
    printf '%s\n' '' '  IONWINGS  /  ANTENNA POSITION' '  -------------------------------------------------------------'
fi
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
[ "$(id -u)" -eq 0 ] || { echo '[ IonWings ] Execute: sudo bash configure-location.sh' >&2; exit 1; }
[ -t 0 ] && [ -t 1 ] || { echo '[ IonWings ] Use an interactive terminal.' >&2; exit 1; }
exec sh "$ROOT/lib/deployment/raspberry-pi/configure-location.sh"
