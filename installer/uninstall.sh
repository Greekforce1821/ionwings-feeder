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

# Forward approval to the removal script so invoking this wrapper alone cannot disable the receiver.

# Retain private settings and history when the owner removes the service.
set -eu
if [ -t 1 ]; then
    printf '%s\n' '' '  IONWINGS  /  SERVICE REMOVAL' '  -------------------------------------------------------------'
    printf '%s\n' '  Private settings, Agent files and queued data stay on this Pi.'
fi
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec sh "$ROOT/lib/deployment/raspberry-pi/uninstall.sh" "$@"
