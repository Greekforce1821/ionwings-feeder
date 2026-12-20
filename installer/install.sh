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

# One-command IonWings setup: prepare missing prerequisites, then start the secure terminal wizard.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
# Use the system Python/OS tools installed by Debian instead of a user's custom PATH.
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
. "$ROOT/lib/bootstrap.sh"
mode=install
plain=''
for argument in "$@"; do
    case "$argument" in
        --help|-h)
            printf '%s\n' 'Usage: sudo bash install.sh [--plain]' '       bash install.sh --check' '       bash install.sh --help' 'Install missing APT prerequisites automatically, then run the interactive station setup.'
            exit 0 ;;
        --check) mode=check ;;
        --plain) plain=--plain ;;
        *) fail 'Unknown option. Run bash install.sh --help.'; exit 2 ;;
    esac
done
check_platform || exit 1
if [ "$mode" = check ]; then
    ensure_dependencies check || exit $?
    exec python3 -B "$ROOT/lib/installer.py" --check
fi
[ "$(id -u)" -eq 0 ] || { fail 'Execute: sudo bash install.sh'; exit 1; }
[ -t 0 ] && [ -t 1 ] || { fail 'Execute from an interactive SSH terminal (ssh -t for a remote command).'; exit 1; }
check_fresh_before_packages || exit 1
ensure_dependencies install || exit $?
# Only a fixed non-secret option can be passed; credentials are entered inside the wizard.
# shellcheck disable=SC2086
exec python3 -B "$ROOT/lib/installer.py" $plain
