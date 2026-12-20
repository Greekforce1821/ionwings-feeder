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

# Probe local capabilities before requesting packages to avoid unnecessary changes on working receivers.

# Dependency detection and narrowly scoped Debian/Raspberry Pi OS provisioning.
# Loading these functions never starts a package manager.

# Label prerequisite progress separately from Agent output.
say() { printf '  [ PREFLIGHT ]  %s\n' "$*"; }
# Return failure so callers can stop before changing the host.
fail() { printf '  [ STOPPED   ]  %s\n' "$*" >&2; return 1; }

# Only consider administrator controlled installations outside the Debian toolchain.
trusted_python() {
    [ -x "$1" ] && [ -f "$1" ] || return 1
    case "$1" in
        /usr/bin/python3|/usr/bin/python3.[0-9][0-9]) return 0 ;;
        /usr/local/bin/python3.[0-9][0-9]) ;;
        *) return 1 ;;
    esac
    [ "$(readlink -f "$1")" = "$1" ] || return 1
    for component in /usr/local /usr/local/bin "$1"; do
        python_mode=$(stat -c '%u:%a' "$component") || return 1
        case "$python_mode" in
            0:*[2367]?|0:*[2367]) return 1 ;;
            0:*) ;;
            *) return 1 ;;
        esac
    done
}

# A source build can report a compatible version while missing native modules.
probe_python() {
    "$1" -IB -c 'import sys
if sys.version_info < (3, 11):
    sys.exit("Python " + sys.version.split()[0] + " is below 3.11")
import ssl, sqlite3, tomllib, venv, zlib, hashlib
hashlib.sha256()' || return 1
    (
        probe=$(mktemp -d "/tmp/ionwings.XXXXXXXX") || exit 1
        trap 'rm -rf -- "$probe"' EXIT HUP INT TERM
        "$1" -IB -m venv --without-pip "$probe/venv" || exit 1
        "$probe/venv/bin/python" -IB -c 'import ssl, sqlite3, tomllib'
    )
}

# Prefer the system interpreter and fall back to versioned binaries from altinstall.
python_ready() {
    agent_python=''
    for candidate in /usr/bin/python3 /usr/bin/python3.[0-9][0-9] /usr/local/bin/python3.[0-9][0-9]; do
        [ -x "$candidate" ] || continue
        if ! trusted_python "$candidate"; then
            say "Skipping $candidate. Check path ownership and permissions."
            continue
        fi
        if reason=$(probe_python "$candidate" 2>&1); then
            agent_python=$candidate
            say "Selected $agent_python ($("$agent_python" -I --version))."
            return 0
        fi
        say "Skipping $candidate. $(printf '%s' "$reason" | tail -n 1)"
    done
    say 'Python 3.11 or newer required. Check the build modules above or use a supported Debian release.'
    return 1
}

# Keep the dependency list unique when several checks need the same package.
append_package() {
    case " $missing_packages " in
        *" $1 "*) ;;
        *) missing_packages="${missing_packages:+$missing_packages }$1" ;;
    esac
}

# Translate missing host capabilities into supported package names.
collect_missing() {
    missing_packages=''
    if ! python_ready; then
        append_package python3
        append_package python3-venv
    fi
    # Debian's standard CA trust store; do not disable certificate verification.
    if [ ! -s /etc/ssl/certs/ca-certificates.crt ]; then
        append_package ca-certificates
    fi
    for program in useradd userdel groupdel; do
        command -v "$program" >/dev/null 2>&1 || append_package passwd
    done
    command -v runuser >/dev/null 2>&1 || append_package util-linux
    command -v install >/dev/null 2>&1 || append_package coreutils
}

# Limit automatic package changes to supported Debian systems.
debian_compatible() {
    # Read OS metadata without evaluating shell statements from it.
    [ -r /etc/os-release ] || return 1
    grep -Eq '^ID="?(debian|raspbian|ubuntu)"?$|^ID_LIKE="?([^" ]+ )*(debian|ubuntu)( [^"]*)?"?$' /etc/os-release
}

# Require a running service manager before attempting activation.
check_platform() {
    [ "$(uname -s)" = Linux ] || { fail 'Linux is required.'; return 1; }
    [ -d /run/systemd/system ] && command -v systemctl >/dev/null 2>&1 || {
        fail 'Boot the Raspberry Pi normally with systemd before installing.'; return 1;
    }
}

# Protect retained credentials and recovery data before invoking APT.
check_fresh_before_packages() {
    # No APT changes are made on a Pi with a recognisable existing installation.
    for path in /opt/ionwings/station-agent /etc/ionwings/station-agent /var/lib/ionwings/station-agent /etc/systemd/system/ionwings-station-agent.service; do
        if [ -e "$path" ] || [ -L "$path" ]; then
            fail "Existing IonWings installation or recovery data found: $path. To move the antenna, run sudo bash install.sh --location. For software, use the approved update procedure."; return 1
        fi
    done
    if command -v getent >/dev/null 2>&1; then
        if getent passwd ionwings-agent >/dev/null || getent group ionwings-agent >/dev/null; then
            fail 'Existing IonWings service account/group found. Use approved recovery.'; return 1
        fi
    fi
    unit_state=$(systemctl show ionwings-station-agent.service --property=LoadState --value 2>/dev/null || true)
    [ "$unit_state" = not-found ] || { fail 'Could not verify that the IonWings service is absent. No packages changed.'; return 1; }
}

# Keep inspection mode free of package changes and verify installed dependencies.
ensure_dependencies() {
    collect_missing
    if [ -z "$missing_packages" ]; then
        say "Dependencies ready. No downloads required."
        return 0
    fi
    if [ "$1" = check ]; then
        fail "Missing or unusable dependencies: $missing_packages. Run sudo bash install.sh to install only required packages."
        return 2
    fi
    command -v apt-get >/dev/null 2>&1 && debian_compatible || {
        fail "Automatic dependency installation is supported on Debian-family Linux with APT. Missing: $missing_packages."; return 1;
    }
    say "Installing only missing prerequisites using the system APT repositories: $missing_packages"
    say 'This can download packages and their required dependencies. No full OS upgrade is requested.'
    # The package list consists exclusively of fixed package names above.
    apt-get update || { fail 'APT index refresh failed. Check Internet/DNS and the configured repositories.'; return 1; }
    # shellcheck disable=SC2086
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $missing_packages || {
        fail 'APT dependency installation failed. Resolve the package-manager issue and retry.'; return 1;
    }
    collect_missing
    if [ -n "$missing_packages" ]; then
        fail "Dependencies still missing or Python is below 3.11: $missing_packages. Use a supported Raspberry Pi OS/Debian release. No IonWings service was installed."
        return 1
    fi
    say "Dependencies ready."
}
