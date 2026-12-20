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

# Verify decoder access and authentication under the service identity before enabling automatic startup.

# Install only the approved Agent and leave other receiver services untouched.
set -eu
# Explicit permissions protect the config; a traversable venv requires a standard umask.
umask 022
[ "$(id -u)" -eq 0 ] || { echo 'Run the reviewed installer with sudo after owner approval.' >&2; exit 1; }
[ "${1:-}" = "--approved" ] || { echo 'Usage: sudo sh install.sh --approved' >&2; exit 2; }
[ "$(uname -s)" = Linux ] || exit 1
agent_root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
. "$agent_root/bootstrap.sh"
# Use exactly the interpreter that ran the wizard, even if the system default is older.
agent_python=${2:-/usr/bin/python3}
trusted_python "$agent_python" || { echo 'Untrusted Python path.' >&2; exit 1; }
"$agent_python" -IB -c 'import sys, ssl, venv, sqlite3, tomllib; assert sys.version_info >= (3,11)'
command -v systemctl >/dev/null
command -v runuser >/dev/null
agent_target=/opt/ionwings/station-agent
agent_config=/etc/ionwings/station-agent/config.toml
[ -f "$agent_config" ] || { echo 'A private config.toml is required. Run the top-level interactive installer.' >&2; exit 1; }
"$agent_python" -IB -c 'import shutil; assert shutil.disk_usage("/opt").free > 200*1024*1024'
if ! id ionwings-agent >/dev/null 2>&1; then
    useradd --system --user-group --no-create-home --home-dir /var/lib/ionwings/station-agent --shell /usr/sbin/nologin ionwings-agent
fi
[ -d /opt/ionwings ] || install -d -m 0755 /opt/ionwings
install -d -m 0755 "$agent_target"
install -d -m 0750 -o root -g ionwings-agent /etc/ionwings/station-agent
install -d -m 0700 -o ionwings-agent -g ionwings-agent /var/lib/ionwings/station-agent
chown root:ionwings-agent "$agent_config"
chmod 0640 "$agent_config"
if systemctl is-active --quiet ionwings-station-agent.service; then
    echo 'Agent already active. Use the reviewed update procedure; installer will not overwrite running code.' >&2
    exit 1
fi
install -d -m 0755 "$agent_target/agent/ionwings_agent"
for agent_file in "$agent_root"/agent/ionwings_agent/*.py; do
    install -m 0644 "$agent_file" "$agent_target/agent/ionwings_agent/"
done
"$agent_python" -IB -m venv --without-pip "$agent_target/venv"
runuser -u ionwings-agent -- env PYTHONPATH="$agent_target/agent" "$agent_target/venv/bin/python" -m ionwings_agent.cli validate-config
runuser -u ionwings-agent -- env PYTHONPATH="$agent_target/agent" "$agent_target/venv/bin/python" -m ionwings_agent.cli test-connection
printf '%s\n' '  [ 02 / 03   ]  Connection test passed. Starting the Station Agent.'
install -m 0644 "$agent_root/deployment/raspberry-pi/ionwings-station-agent.service" /etc/systemd/system/ionwings-station-agent.service
systemctl daemon-reload
systemctl enable --now ionwings-station-agent.service
systemctl is-active --quiet ionwings-station-agent.service
printf '%s\n' '  [ SERVICE   ]  Agent started. Checking live station reports.'
