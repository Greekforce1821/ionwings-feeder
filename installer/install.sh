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

# Route antenna changes directly to the editor so they cannot trigger fresh installation or dependency changes.

# Prepare missing prerequisites before starting the interactive wizard.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
# Use the system Python/OS tools installed by Debian instead of a user's custom PATH.
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
. "$ROOT/lib/bootstrap.sh"
if [ "${1:-}" = --location ] && [ "$#" -eq 1 ]; then
    exec sh "$ROOT/configure-location.sh"
fi
mode=install
plain=''
for argument in "$@"; do
    case "$argument" in
        --help|-h)
            printf '%s\n' '  IONWINGS  /  STATION FEEDER' '  Beyond the horizon. Beyond the data.' '' \
                '  sudo bash install.sh          Connect a new receiver' \
                '  sudo bash install.sh --plain  Use line-by-line prompts' \
                '  sudo bash install.sh --location  Move an existing antenna' \
                '  bash install.sh --check       Check prerequisites and decoder data' \
                '  bash install.sh --help        Show this guide' '' \
                '  Setup can install missing APT dependencies on supported systems.'
            exit 0 ;;
        --check) mode=check ;;
        --plain) plain=--plain ;;
        *) fail 'Unknown option. Run bash install.sh --help.'; exit 2 ;;
    esac
done
printf '%s\n' '' '  IONWINGS  /  STATION FEEDER                          1090 MHz' \
    '  -------------------------------------------------------------'
say 'Checking the operating system and service manager.'
check_platform || exit 1
if [ "$mode" = check ]; then
    ensure_dependencies check || exit $?
    exec "$agent_python" -IB "$ROOT/lib/installer.py" --check
fi
[ "$(id -u)" -eq 0 ] || { fail 'Execute: sudo bash install.sh'; exit 1; }
[ -t 0 ] && [ -t 1 ] || { fail 'Execute from an interactive SSH terminal (ssh -t for a remote command).'; exit 1; }
check_fresh_before_packages || exit 1
ensure_dependencies install || exit $?
# Only the display mode goes on the command line. The wizard collects credentials privately.
# shellcheck disable=SC2086
exec "$agent_python" -IB "$ROOT/lib/installer.py" $plain
