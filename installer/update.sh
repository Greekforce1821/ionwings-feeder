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

# Check the complete path to the update verifier because a writable parent could allow replacement of the verifier.

# Delegate solely to the independently provisioned, trusted upstream 0.1.4 update gate.
set -eu
if [ -t 1 ]; then
    printf '%s\n' '' '  IONWINGS  /  VERIFIED AGENT UPDATE' '  -------------------------------------------------------------'
fi
PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
[ "$(id -u)" -eq 0 ] || { echo '[ IonWings ] An authorized administrator with sudo is required.' >&2; exit 1; }
[ -f /usr/local/lib/ionwings/verified_update.py ] && [ ! -L /usr/local/lib/ionwings/verified_update.py ] || {
    echo '[ IonWings ] Trusted update gate not provisioned. Contact the IonWings administrator. Do not install an unsigned update.' >&2; exit 1;
}
# Match the supplied release gate's separately provisioned trust boundary. Do not install it here.
[ "$(stat -c %u /usr/local/lib/ionwings/verified_update.py)" = 0 ] || { echo '[ IonWings ] Unsafe update gate ownership.' >&2; exit 1; }
/usr/bin/python3 -I -c 'from pathlib import Path; p=Path("/usr/local/lib/ionwings/verified_update.py"); assert p.resolve()==p and all(q.stat().st_uid==0 and not q.stat().st_mode & 0o022 for q in (p,*p.parents))' || { echo '[ IonWings ] Unsafe update gate permissions or path.' >&2; exit 1; }
exec sh "$ROOT/lib/deployment/raspberry-pi/update.sh" "$@"
