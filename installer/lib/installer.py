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

"""Interactive fresh-install wizard for the existing IonWings Station Agent 0.1.4.

The wizard never creates a server-side station or requests human account credentials.
It activates an administrator-issued station identity using the existing signed heartbeat.
"""
from __future__ import annotations

import argparse
import fcntl
import getpass
import grp
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import signal
import stat
import subprocess
import sys
import time
import uuid
import warnings

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "agent"))
from ionwings_agent.collectors import aircraft
from ionwings_agent.config import Config, validate_location
from ionwings_agent import __version__ as AGENT_VERSION

VERSION = "1.0.0-rc.4"
ENDPOINT = "https://station.ionwings.gr/api/v1/stations/ingest"
ACCOUNT = "ionwings-agent"
UNIT = "ionwings-station-agent.service"
UNIT_PATH = Path("/etc/systemd/system") / UNIT
TARGET = Path("/opt/ionwings/station-agent")
CONFIG_DIR = Path("/etc/ionwings/station-agent")
CONFIG_PATH = CONFIG_DIR / "config.toml"
STATE = Path("/var/lib/ionwings/station-agent")
DECODERS = (Path("/run/dump1090-fa"), Path("/run/readsb"), Path("/run/dump1090"), Path("/run/dump1090-mutability"))


class SetupError(Exception):
    """An operator-safe error that never contains credentials or HTTP response bodies."""


class Cancelled(Exception):
    """User cancelled the interactive wizard."""


def command(args: list[str], *, check: bool = True, quiet: bool = False, timeout: int = 60) -> subprocess.CompletedProcess:
    """Run fixed argument commands, never shell interpolation or secrets in argv."""
    try:
        return subprocess.run(args, check=check, timeout=timeout, text=True,
                              stdout=subprocess.PIPE if quiet else None,
                              stderr=subprocess.DEVNULL if quiet else None)
    except (OSError, subprocess.SubprocessError) as exc:
        raise SetupError(f"Command failed: {Path(args[0]).name}. Review service and dependency health.") from exc


def step(message: str) -> None:
    print(f"[ IonWings ] {message}", flush=True)


def safe_uuid(value: str) -> str:
    """Require canonical UUIDs as issued by the server, without case or format ambiguity."""
    value = value.strip()
    if not re.fullmatch(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", value):
        raise ValueError("Enter the issued lowercase UUID (36 characters).")
    identifier = uuid.UUID(value)
    if identifier.int == 0:
        raise ValueError("A nil UUID is not a station credential.")
    return str(identifier)


def safe_secret(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[0-9a-f]{64,4096}", value):
        raise ValueError("Enter the issued secret: at least 64 lowercase hexadecimal characters.")
    if value in {"01" * 32, "0" * 64}:
        raise ValueError("Example credentials cannot be used.")
    return value


def decoder_path(value: str) -> Path:
    """Accept only an absolute directory with fresh, compatible decoder data."""
    p = Path(value.strip())
    if not p.is_absolute() or aircraft(p) is None:
        raise ValueError("Choose an absolute directory containing current, readable aircraft.json.")
    return p.resolve()


def detect_decoders(candidates=DECODERS) -> list[Path]:
    """Identify existing decoder JSON without touching the decoder or SDR."""
    found = []
    for path in candidates:
        if aircraft(path) is not None and path.resolve() not in found:
            found.append(path.resolve())
    return found


def coordinate(value: str, field: str) -> float:
    """Use exactly the Agent 0.1.4 receiver-position bounds, never infer a location."""
    try:
        number = float(value.strip())
    except ValueError:
        raise ValueError("Enter a decimal number using a dot, not a comma.") from None
    fixture = {"latitude": 0.0, "longitude": 0.0, "altitude_m": 0.0}
    fixture[field] = number
    result = validate_location(fixture)
    assert result is not None
    return result[field]


def encode_config(station: str, key: str, secret: str, directory: Path, location: dict[str, float]) -> str:
    """Render exact upstream TOML values without command interpolation."""
    values = {
        "station_id": safe_uuid(station), "key_id": safe_uuid(key), "secret": safe_secret(secret),
        "endpoint": ENDPOINT, "data_directory": str(directory), "state_directory": str(STATE),
        "snapshot_seconds": 1, "feeder_seconds": 15, "telemetry_seconds": 30,
        "receiver_seconds": 60, "track_seconds": 15, "retention_hours": 24,
        "max_queue_bytes": 33554432, "max_records": 10000,
        "sample_beast": False, "compress_payloads": False,
    }
    position = validate_location(location)
    if position is None:
        raise ValueError("A complete receiver location is required for a new IonWings station.")
    # The top-level keys, including optional decoder/gzip flags, come before [location].
    return "# Private IonWings agent settings. Never share this file.\n" + "\n".join(
        f"{name} = {json.dumps(value, ensure_ascii=False)}" for name, value in values.items()
    ) + "\n\n[location]\n" + "\n".join(
        f"{name} = {value!r}" for name, value in position.items()
    ) + "\n"


def write_private_config(path: Path, content: str) -> None:
    """Create rather than overwrite; permissions are private from the first byte."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            fd = -1
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
    finally:
        if fd != -1:
            os.close(fd)


class UI:
    """Small, dependency-free terminal wizard; masked input via curses or getpass."""

    def __init__(self, plain: bool = False):
        self.plain = plain
        if not plain:
            try:
                import curses
                size = shutil.get_terminal_size((80, 24))
                self.plain = not os.environ.get("TERM") or os.environ.get("TERM") == "dumb" or size.columns < 64 or size.lines < 18
            except ImportError:
                self.plain = True

    def ask(self, title: str, description: str, *, default: str = "", hidden: bool = False) -> str:
        if self.plain:
            print(f"\n--- {title} ---\n{description}")
            if hidden:
                # Refuse to echo a password if a terminal cannot turn echo off.
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    try:
                        return getpass.getpass("Secret: ")
                    except getpass.GetPassWarning as exc:
                        raise SetupError("Cannot securely hide the secret on this terminal.") from exc
            value = input(f"{title}" + (f" [{default}]" if default else "") + ": ")
            return value or default
        import curses
        return curses.wrapper(self._draw, title, description, default, hidden)

    @staticmethod
    def _palette():
        import curses
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        if curses.has_colors():
            curses.start_color()
            curses.use_default_colors()
            curses.init_pair(1, curses.COLOR_CYAN, -1)
            curses.init_pair(2, curses.COLOR_GREEN, -1)
            return curses.color_pair(1) | curses.A_BOLD, curses.color_pair(2) | curses.A_BOLD
        return curses.A_BOLD, curses.A_BOLD

    @staticmethod
    def _brand(screen, x: int, width: int, accent) -> None:
        import curses
        screen.addnstr(1, x, "IONWINGS  /  STATION FEEDER", width, accent)
        screen.addnstr(2, x, "station.ionwings.gr  |  GROUND STATION NETWORK", width, curses.A_BOLD)
        screen.addnstr(3, x, f"Installer {VERSION}  /  Agent {AGENT_VERSION}", width, curses.A_DIM)
        screen.addnstr(4, x, "=" * width, width, accent)

    @staticmethod
    def _draw(screen, title: str, description: str, default: str, hidden: bool) -> str:
        import curses
        import textwrap
        screen.keypad(True)
        curses.noecho()
        accent, _ = UI._palette()
        chars = list(default)
        cursor = len(chars)
        pristine = bool(default)
        while True:
            h, w = screen.getmaxyx()
            screen.erase()
            if h < 18 or w < 64:
                screen.addnstr(0, 0, "IonWings | Resize to at least 64 x 18; Esc cancels.", max(w-1, 0))
                screen.refresh()
                if screen.get_wch() == "\x1b":
                    raise Cancelled
                continue
            width = min(w - 6, 90)
            x = max(3, (w - width) // 2)
            UI._brand(screen, x, width, accent)
            screen.addnstr(6, x, title, width, curses.A_BOLD)
            lines = textwrap.wrap(description, width)[:5]
            for i, line in enumerate(lines, start=8):
                screen.addnstr(i, x, line, width)
            y = max(13, 9 + len(lines))
            field_width = width - 4
            visible = ("*" * len(chars)) if hidden else "".join(chars)
            start = max(0, cursor - field_width + 1)
            part = visible[start:start + field_width]
            screen.addnstr(y, x, "> " + part.ljust(field_width), width, curses.A_REVERSE)
            screen.addnstr(y + 2, x, "ENTER Continue   |   ESC Cancel   |   BACKSPACE Edit", width, curses.A_DIM)
            screen.move(y, x + 2 + min(cursor - start, field_width - 1))
            screen.refresh()
            k = screen.get_wch()
            if k in ("\n", "\r", curses.KEY_ENTER):
                return "".join(chars)
            if k == "\x1b":
                raise Cancelled
            if k in (curses.KEY_BACKSPACE, "\x7f", "\b"):
                pristine = False
                if cursor:
                    del chars[cursor-1]
                    cursor -= 1
            elif k == curses.KEY_DC:
                pristine = False
                if cursor < len(chars):
                    del chars[cursor]
            elif k == curses.KEY_LEFT:
                pristine = False
                cursor = max(0, cursor-1)
            elif k == curses.KEY_RIGHT:
                pristine = False
                cursor = min(len(chars), cursor+1)
            elif k == curses.KEY_HOME:
                pristine = False
                cursor = 0
            elif k == curses.KEY_END:
                pristine = False
                cursor = len(chars)
            elif isinstance(k, str) and k.isprintable() and len(chars) < 4096:
                if pristine:
                    chars.clear()
                    cursor = 0
                    pristine = False
                chars.insert(cursor, k)
                cursor += 1

    def finish(self) -> None:
        """Present a genuine success screen only after runtime verification completes."""
        if self.plain:
            return
        import curses
        curses.wrapper(self._finish)

    @staticmethod
    def _finish(screen) -> None:
        import curses
        accent, good = UI._palette()
        screen.keypad(True)
        h, w = screen.getmaxyx()
        if h < 18 or w < 64:
            return
        width = min(w - 6, 90)
        x = max(3, (w - width) // 2)
        UI._brand(screen, x, width, accent)
        screen.addnstr(6, x, "INSTALLATION COMPLETE", width, good)
        for y, label in enumerate(("Station authentication", "Receiver location configuration saved", "Decoder data available", "Runtime transmission acknowledged", "Systemd service enabled and active", "Automatic startup on reboot"), 8):
            screen.addnstr(y, x, "[ OK ]", 6, good)
            screen.addnstr(y, x+8, label, width-8)
        screen.addnstr(15, x, "Your IonWings feeder is connected.", width, curses.A_BOLD)
        screen.addnstr(16, x, "Confirm your station and live aircraft at station.ionwings.gr.", width-1)
        screen.addnstr(18 if h > 19 else 17, x, "Press ENTER to exit", width, curses.A_DIM)
        screen.refresh()
        screen.get_wch()

    def validated(self, title: str, description: str, validation, **options):
        """Re-prompt on invalid input without displaying the rejected value."""
        while True:
            value = self.ask(title, description, **options)
            try:
                return validation(value)
            except ValueError as exc:
                description = f"{exc} Retry, or press Esc to cancel."


def check_fresh_install() -> None:
    """Never overwrite credentials, code, spool or an existing service, including a stopped one."""
    for path in (TARGET, CONFIG_DIR, STATE, UNIT_PATH):
        if os.path.lexists(path):
            raise SetupError(f"Existing IonWings installation or recovery data found at {path}. No files were changed. Use the approved update/recovery path instead.")
    for lookup in (pwd.getpwnam, grp.getgrnam):
        try:
            lookup(ACCOUNT)
        except KeyError:
            pass
        else:
            raise SetupError("Existing IonWings service account/group found. Use approved recovery; this installer is fresh-install only.")
    result = command(["systemctl", "show", UNIT, "--property=LoadState", "--value"], check=False, quiet=True)
    if result.stdout.strip() != "not-found":
        raise SetupError("Could not establish that the IonWings systemd unit is absent. Existing units will not be modified.")
    for base in (TARGET.parent, CONFIG_DIR.parent, STATE.parent):
        if os.path.lexists(base):
            info = base.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
                raise SetupError(f"Unsafe existing parent directory: {base}. No files were changed.")


def preflight(*, verify_fresh: bool = True) -> list[Path]:
    """Read-only prerequisites; never install packages or alter existing feeder services."""
    if sys.version_info < (3, 11) or sys.platform != "linux":
        raise SetupError("Linux and Python 3.11+ are required.")
    try:
        import venv, sqlite3, tomllib  # noqa: F401
    except ImportError as exc:
        raise SetupError("Python venv, sqlite3 and tomllib are required. Ask the owner to supply missing OS packages.") from exc
    for program in ("systemctl", "runuser", "useradd", "userdel", "groupdel", "install", "sh"):
        if not shutil.which(program):
            raise SetupError(f"Missing system dependency: {program}.")
    if not Path("/run/systemd/system").is_dir():
        raise SetupError("The Pi must be booted normally with systemd.")
    for path in (Path("/opt"), Path("/var/lib")):
        if shutil.disk_usage(path).free < 200 * 1024 * 1024:
            raise SetupError(f"At least 200 MiB free is required on {path}.")
    if verify_fresh:
        check_fresh_install()
    return detect_decoders()


def verify_running(timeout: int = 120) -> None:
    """Wait for a fresh decoder status and an acknowledged real runtime transmission."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        enabled = command(["systemctl", "is-enabled", UNIT], check=False, quiet=True).returncode == 0
        active = command(["systemctl", "is-active", UNIT], check=False, quiet=True).returncode == 0
        try:
            value = json.loads((STATE / "status.json").read_text())
            now = time.time()
            valid = (value.get("agent_version") == AGENT_VERSION and
                     value.get("decoder_available") is True and
                     type(value.get("last_success")) in (int, float) and
                     abs(now - value["last_success"]) < 90 and
                     abs(now - value["updated_at"]) < 90)
        except (OSError, ValueError, TypeError, KeyError):
            valid = False
        if enabled and active and valid:
            return
        time.sleep(2)
    raise SetupError("No fresh acknowledged runtime transmission within the verification window. Check decoder, clock, credentials and network.")


def rollback_new_install() -> bool:
    """Remove only fresh installer-owned resources after stopping the newly created unit."""
    step("Rolling back this new installation; existing ADS-B feeders are not touched.")
    try:
        if os.path.lexists(UNIT_PATH):
            command(["systemctl", "disable", "--now", UNIT], quiet=True)
            if command(["systemctl", "is-active", UNIT], check=False, quiet=True).returncode == 0:
                raise SetupError("The new unit is still active; cannot safely remove files.")
            UNIT_PATH.unlink()
            command(["systemctl", "daemon-reload"], quiet=True)
        for path in (TARGET, CONFIG_DIR, STATE):
            if os.path.lexists(path):
                if path.is_symlink():
                    raise SetupError("Unexpected link during rollback; manual recovery required.")
                shutil.rmtree(path)
        try:
            pwd.getpwnam(ACCOUNT)
        except KeyError:
            pass
        else:
            command(["userdel", ACCOUNT], quiet=True)
        try:
            grp.getgrnam(ACCOUNT)
        except KeyError:
            pass
        else:
            command(["groupdel", ACCOUNT], quiet=True)
        step("New station installation rolled back. You may correct the issue and retry.")
        return True
    except (SetupError, OSError):
        step("Rollback incomplete. Do not retry or remove directories blindly. Ask the administrator to inspect the new IonWings unit and private files.")
        return False


def run_upstream() -> None:
    """Stop the entire installer process group before attempting rollback on interruption."""
    args = ["sh", str(ROOT / "deployment/raspberry-pi/install.sh"), "--approved"]
    with subprocess.Popen(args, start_new_session=True) as process:
        try:
            if process.wait(timeout=180) != 0:
                raise SetupError("The upstream installer rejected the configuration or could not start the service.")
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass
            # The direct child might have exited while another group member remained.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            raise SetupError("Installation interrupted or timed out.") from None


def install_new(config_text: str) -> None:
    """Use the upstream installer only after explicit consent and a second fresh-state check."""
    check_fresh_install()
    # This directory did not exist in check_fresh_install; do not overwrite any file.
    try:
        if not CONFIG_DIR.parent.exists():
            CONFIG_DIR.parent.mkdir(mode=0o755)
            CONFIG_DIR.parent.chmod(0o755)  # root-only writes; account can traverse to private child
        CONFIG_DIR.mkdir(mode=0o750)
    except OSError as exc:
        raise SetupError("Could not create fresh private configuration directory; existing data is untouched.") from exc
    try:
        write_private_config(CONFIG_PATH, config_text)
        if Config.load(CONFIG_PATH).location is None:
            raise SetupError("Receiver coordinates and antenna altitude are required for new installations.")
        step("Private configuration created. The upstream installer now validates decoder access and the signed server acknowledgement.")
        run_upstream()
        step("Waiting for the running service to send an acknowledged transmission (up to 120 seconds)...")
        verify_running()
    except (Exception, KeyboardInterrupt):
        rollback_new_install()
        raise


def run_wizard(plain: bool) -> None:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SetupError("Use an interactive SSH terminal (ssh -t when running a remote command). Secrets are not accepted through pipes or arguments.")
    if os.geteuid() != 0:
        raise SetupError("Run the reviewed installer with: sudo bash install.sh")
    os.umask(0o077)
    lock_fd = os.open("/run/lock/ionwings-feeder-install.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise SetupError("Another IonWings installation is running.") from exc
        paths = preflight()
        ui = UI(plain)
        welcome = ui.ask("1/8  Welcome", "Create your station in the IonWings admin panel first. Have your Station UUID, Key UUID, Secret, receiver coordinates and antenna altitude ready. Existing ADS-B feeders remain unchanged. Type START to continue.")
        if welcome.strip().upper() != "START":
            raise Cancelled
        station = ui.validated("2/8  Station UUID", "Paste the Station ID from the IonWings administration panel. The station name is assigned there.", safe_uuid)
        key = ui.validated("3/8  Key UUID", "Paste the separate Key ID from the same authorized station credential.", safe_uuid)
        secret = ui.validated("4/8  Station secret", "Paste the issued secret. It will remain masked and will never appear in a command argument or the installation log.", safe_secret, hidden=True)
        listed = "; ".join(str(path) for path in paths) or "none found in the standard locations"
        directory = ui.validated("5/8  Decoder directory", f"Detected: {listed}. Select the current decoder directory or enter a custom absolute path.", decoder_path, default=str(paths[0]) if paths else "")
        latitude = ui.validated("6/8  Receiver latitude", "Enter the fixed antenna latitude in decimal degrees (-90 to 90). North is positive, south is negative. The location is required and sent privately.", lambda value: coordinate(value, "latitude"))
        longitude = ui.validated("7/8  Receiver longitude", "Enter the fixed antenna longitude in decimal degrees (-180 to 180). East is positive, west is negative.", lambda value: coordinate(value, "longitude"))
        altitude = ui.validated("8/8  Antenna altitude (MSL)", "Enter the antenna altitude in metres above mean sea level (-500 to 10000). Include the antenna's mounting height. Do not enter only height above ground.", lambda value: coordinate(value, "altitude_m"))
        location = {"latitude": latitude, "longitude": longitude, "altitude_m": altitude}
        confirm = ui.ask("Review & activate", f"Decoder: {directory}. Receiver position: configured. Target: station.ionwings.gr. The owner-configured position will be sent privately. Activate the signed service and enable startup on boot. Type INSTALL to approve.")
        if confirm.strip().upper() != "INSTALL":
            raise Cancelled
        install_new(encode_config(station, key, secret, directory, location))
        step("SUCCESS: authenticated runtime transmission, current decoder and enabled/active service verified.")
        step("Open station.ionwings.gr and confirm the named station, last seen time and live aircraft.")
        step("After reboot systemd starts the service automatically; no SSH session is required.")
        try:
            ui.finish()
        except (KeyboardInterrupt, Exception):
            # UI display failure cannot undo or misreport an already verified installation.
            pass
        step("IonWings installation complete. View your station at https://station.ionwings.gr.")
    finally:
        os.close(lock_fd)


def main() -> int:
    parser = argparse.ArgumentParser(description=f"IonWings Feeder Installer {VERSION} (Agent {AGENT_VERSION})")
    parser.add_argument("--plain", action="store_true", help="Use plain text prompts instead of the full-screen terminal wizard.")
    parser.add_argument("--check", action="store_true", help="Read-only local prerequisites and decoder discovery; no credentials or network requests.")
    args = parser.parse_args()
    try:
        if args.check:
            paths = preflight(verify_fresh=False)
            step("System prerequisites passed. Current decoders: " + (", ".join(map(str, paths)) or "none"))
            return 0 if paths else 2
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
        run_wizard(args.plain)
        return 0
    except (Cancelled, KeyboardInterrupt, EOFError):
        step("Installation cancelled.")
        return 2
    except SetupError as exc:
        step(str(exc))
        return 1
    except Exception as exc:
        # Do not print traceback or exception values: TOML parsing errors can contain private text.
        step(f"Setup failed: {type(exc).__name__}. Check dependencies and terminal size; use --plain if needed.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
