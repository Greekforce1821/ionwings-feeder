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

# Keep decoder discovery independent of station credentials so operators can check reception before registration.

"""Install the IonWings Station Agent or edit its receiver position.

The wizard never creates a station on the server or requests human account credentials.
It activates an station identity issued by an administrator using the existing signed heartbeat.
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

VERSION = "1.0.0-rc.11"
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
    """An error safe to display that never contains credentials or HTTP response bodies."""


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


def step(message: str, phase: str = "SETUP") -> None:
    """Keep phase labels consistent when progress is printed outside the wizard."""
    print(f"  [ {phase:<9} ]  {message}", flush=True)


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
    """Reject malformed signing material without including it in error messages."""
    value = value.strip()
    if not re.fullmatch(r"[0-9a-f]{64,4096}", value):
        raise ValueError("Use at least 64 lowercase hexadecimal characters.")
    if value in {"01" * 32, "0" * 64}:
        raise ValueError("Example credentials cannot be used.")
    return value


def detect_decoders(candidates=DECODERS) -> list[Path]:
    """Observe two successive decoder publications, even when the sky is empty."""
    pending = {}
    for candidate in candidates:
        try:
            if (candidate / "aircraft.json").is_file():
                pending[candidate.resolve(strict=True)] = None
        except (OSError, RuntimeError):
            continue
    if not pending:
        return []
    step("Watching aircraft.json for two timestamp advances (up to 15 seconds).", "DECODER")
    deadline = time.monotonic() + 15
    advances = dict.fromkeys(pending, 0)
    found = []
    while pending:
        for path, previous in list(pending.items()):
            sample = aircraft(path) if (path / "aircraft.json").is_file() else None
            if sample is None:
                # A decoder writing in place can briefly leave incomplete JSON.
                advances[path] = 0
                pending[path] = None
                continue
            stamp = sample["now"]
            if previous is not None and stamp < previous:
                advances[path] = 0
            elif previous is not None and stamp > previous:
                advances[path] += 1
            pending[path] = stamp
            if advances[path] == 2:
                found.append(path)
                del pending[path]
        remaining = deadline - time.monotonic()
        if not pending or remaining <= 0:
            break
        time.sleep(min(0.5, remaining))
    return found


def decoder_path(value: str) -> Path:
    """Apply the same live decoder check to manual paths and discovered defaults."""
    path = Path(value.strip())
    if not path.is_absolute() or not (path / "aircraft.json").is_file():
        raise ValueError("Enter an absolute directory containing aircraft.json.")
    live = detect_decoders([path])
    if not live:
        raise ValueError("No live aircraft.json. Check read access, decoder updates and Pi time.")
    return live[0]


def coordinate(value: str, field: str) -> float:
    """Use exactly the Agent 0.1.5 receiver position bounds, never infer a location."""
    try:
        number = float(value.strip())
    except ValueError:
        raise ValueError("Use a decimal point between digits.") from None
    fixture = {"latitude": 0.0, "longitude": 0.0, "altitude_m": 0.0}
    fixture[field] = number
    try:
        result = validate_location(fixture)
    except ValueError:
        bounds = {"latitude": "-90 to 90", "longitude": "-180 to 180", "altitude_m": "-500 to 10000"}
        raise ValueError(f"Enter a value from {bounds[field]}.") from None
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
        # Additional decoder access requires an explicit local storage decision.
        "archive_mb": 0, "archive_hours": 24, "history_files": 0,
        "sample_beast": False, "compress_payloads": False,
    }
    position = validate_location(location)
    if position is None:
        raise ValueError("A complete receiver location is required for a new IonWings station.")
    # Keep global options before the location table so TOML preserves their scope.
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


WORDMARK = (
    "██╗ █████╗ ███╗ ██╗██╗   ██╗██╗███╗ ██╗ █████╗ ██████╗",
    "██║██╔══██╗████╗██║██║   ██║██║████╗██║██╔═══╝ ██╔═══╝",
    "██║██║  ██║██╔████║██║█╗ ██║██║██╔████║██║ ███╗██████╗",
    "██║██║  ██║██║╚███║███╔███╔╝██║██║╚███║██║  ██║╚═══██║",
    "██║╚█████╔╝██║ ╚██║╚██╝╚██╝ ██║██║ ╚██║╚█████╔╝██████║",
    "╚═╝ ╚════╝ ╚═╝  ╚═╝ ╚═╝ ╚═╝ ╚═╝╚═╝  ╚═╝ ╚════╝ ╚═════╝",
)


class UI:
    """One prompt at a time, with an ASCII fallback for small SSH terminals."""

    phases = ("PREFLIGHT", "IDENTITY", "IDENTITY", "IDENTITY",
              "RECEIVER", "POSITION", "POSITION", "POSITION")

    @staticmethod
    def _index(title: str) -> int:
        """Map numbered prompts to progress segments and reserve zero for review."""
        return int(title[0]) if re.match(r"^[1-8]/8  ", title) else 0

    def __init__(self, plain: bool = False):
        """Choose a display mode that the current terminal can render safely."""
        size = shutil.get_terminal_size((80, 24))
        self.plain = plain or os.environ.get("TERM", "") in ("", "dumb") or size.columns < 64 or size.lines < 18
        if not self.plain:
            try:
                import curses
                curses.setupterm()
                self.plain = not curses.tigetstr("cup")
            except ImportError:
                self.plain = True
            except curses.error:
                self.plain = True
        if self.plain:
            print(f"\n  IONWINGS   /   GROUND STATION    +    1090 MHz\n"
                  f"  Feeder {VERSION}     Station Agent {AGENT_VERSION}\n"
                  "  Beyond the horizon. Beyond the data.")

    def ask(self, title: str, description: str, *, default: str = "", hidden: bool = False,
            hint: str = "", error: str = "") -> str:
        """Collect one response without echoing protected input in either display mode."""
        if self.plain:
            import textwrap
            index = self._index(title)
            phase = self.phases[index - 1] if index else "ACTIVATION"
            columns = max(20, min(76, shutil.get_terminal_size().columns - 3))
            print(f"\n  [ {phase} ]  {title}")
            print(textwrap.fill(description, columns, initial_indent="  ", subsequent_indent="  "))
            if hint:
                print("  " + hint.replace("Esc cancels", "Ctrl+C cancels"))
            if error:
                print(f"  [RETRY] {error}")
            if hidden:
                # Refuse to echo a password if a terminal cannot turn echo off.
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    try:
                        return getpass.getpass("  Station Secret (hidden) > ")
                    except getpass.GetPassWarning as exc:
                        raise SetupError("This terminal cannot hide the secret. Reconnect using ssh -t.") from exc
            value = input("  " + (f"[{default}] " if default else "") + "> ")
            return value or default
        import curses
        return curses.wrapper(self._draw, title, description, default, hidden, hint, error)

    @staticmethod
    def _palette():
        """Select readable terminal attributes while respecting monochrome preferences."""
        import curses
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        bold = curses.A_BOLD
        mono = (bold, bold, bold, curses.A_NORMAL, curses.A_REVERSE, curses.A_REVERSE | bold)
        if os.environ.get("NO_COLOR") or not curses.has_colors():
            return mono
        try:
            curses.start_color()
            curses.use_default_colors()
            if curses.COLORS >= 256:
                colors = [(87, 234), (85, 234), (222, 234), (153, 234), (231, 24), (234, 87)]
                curses.init_pair(7, 231, 234)
            else:
                colors = [(curses.COLOR_CYAN, -1), (curses.COLOR_GREEN, -1),
                          (curses.COLOR_YELLOW, -1), (-1, -1),
                          (curses.COLOR_WHITE, curses.COLOR_BLUE), (curses.COLOR_BLACK, curses.COLOR_CYAN)]
            for index, pair in enumerate(colors, 1):
                curses.init_pair(index, *pair)
            return tuple(curses.color_pair(i) | (bold if i != 4 else 0) for i in range(1, 7))
        except curses.error:
            return mono

    @staticmethod
    def _header(screen, palette, rich: bool):
        """Reserve room for the entry field and navigation before expanding the masthead."""
        import curses
        h, w = screen.getmaxyx()
        accent, _, gold, muted, _, badge = palette
        if not os.environ.get("NO_COLOR") and getattr(curses, "COLORS", 0) >= 256 and palette[0] != curses.A_BOLD:
            try:
                screen.bkgd(" ", curses.color_pair(7))
            except curses.error:
                pass
        screen.erase()
        width = min(w - 6, 96)
        x = (w - width) // 2
        y = max(0, (h - 25) // 2)
        screen.addstr(y + 1, x, " IONWINGS ", badge)
        screen.addstr(y + 1, x + 11, "GROUND STATION  /  FEEDER", accent)
        band = "ADS-B  /  1090 MHz"
        screen.addstr(y + 1, x + width - len(band), band, gold)
        if h >= 24 and width >= 74 and rich:
            for row, line in enumerate(WORDMARK, y + 3):
                screen.addstr(row, x, line[:19], curses.A_BOLD)
                screen.addstr(row, x + 19, line[19:], accent)
            col = x + width - 18
            screen.addstr(y + 3, col, "STATION SETUP", gold)
            screen.addstr(y + 5, col, "Feeder  " + VERSION, muted)
            screen.addstr(y + 6, col, "Agent   " + AGENT_VERSION, muted)
            return x, width, y + 10
        screen.addstr(y + 3, x, f"Feeder {VERSION}   /   Agent {AGENT_VERSION}", muted)
        return x, width, y + 5

    @staticmethod
    def _draw(screen, title: str, description: str, default: str, hidden: bool,
              hint: str = "", error: str = "") -> str:
        """Render one prompt and handle keyboard input inside the curses session."""
        import curses
        import textwrap
        screen.keypad(True)
        curses.noecho()
        palette = UI._palette()
        accent, good, gold, muted, field, badge = palette
        rich = screen.encoding.lower().replace("-", "") == "utf8"
        chars = list(default)
        cursor = len(chars)
        pristine = bool(default)
        index = UI._index(title)
        while True:
            h, w = screen.getmaxyx()
            if h < 18 or w < 64:
                screen.erase()
                screen.addnstr(0, 0, "IonWings | Resize to 64 x 18 or press Esc.", max(w-1, 0))
                screen.refresh()
                if screen.get_wch() == "\x1b":
                    raise Cancelled
                continue
            x, width, top = UI._header(screen, palette, rich)
            phase = UI.phases[index - 1] if index else "ACTIVATION"
            screen.addstr(top, x, f" {phase} ", badge)
            bar = (width - 22) // 8
            for n in range(8):
                current = n + 1 == index
                done = not index or n + 1 < index
                segment = ("━" if rich else "=") if done or current else ("─" if rich else "-")
                screen.addstr(top, x + 14 + n * bar, segment * (bar - 2) + (("▶" if rich else ">") if current else segment),
                              good if done else gold if current else muted)
            count = f"{index}/8" if index else "FINAL"
            screen.addstr(top, x + width - len(count), count, gold)
            screen.addstr(top + 2, x, title[5:] if index else title, curses.A_BOLD)
            lines = textwrap.wrap(description, width)
            if len(lines) > 3:
                lines[2] = lines[2][:width - 3] + "..."
            for i, line in enumerate(lines[:3], top + 3):
                screen.addstr(i, x, line)
            y = top + (9 if top + 13 < h else 7)
            if error:
                if y - top > 7:
                    screen.addnstr(y - 2, x, hint, width, accent)
                screen.addnstr(y - 1, x, "! " + error, width, gold)
            else:
                screen.addnstr(y - 1, x, hint, width, accent)
            field_width = width - 5
            visible = ("*" * len(chars)) if hidden else "".join(chars)
            start = max(0, cursor - field_width + 1)
            part = visible[start:start + field_width]
            screen.addstr(y, x, " > ", badge)
            screen.addstr(y, x + 3, " " + part.ljust(field_width) + " ", field)
            screen.addstr(y + 2, x, "ENTER", accent)
            screen.addstr(y + 2, x + 6, "Confirm" if not index else "Continue", muted)
            screen.addstr(y + 2, x + 18, "BACKSPACE", accent)
            screen.addstr(y + 2, x + 28, "Edit", muted)
            screen.addstr(y + 2, x + 36, "ESC", accent)
            screen.addstr(y + 2, x + 40, "Cancel", muted)
            if y + 4 < h:
                screen.addstr(y + 4, x, "station.ionwings.gr", muted)
                motto = "Beyond the horizon. Beyond the data."
                screen.addstr(y + 4, x + width - len(motto), motto, muted)
            screen.move(y, x + 4 + min(cursor - start, field_width - 1))
            try:
                curses.curs_set(1)
            except curses.error:
                pass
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
        """Display the verified activation result while the terminal is still available."""
        import curses
        palette = UI._palette()
        _, good, _, muted, _, badge = palette
        screen.keypad(True)
        while True:
            h, w = screen.getmaxyx()
            if h < 18 or w < 64:
                return
            x, width, top = UI._header(screen, palette, screen.encoding.lower().replace("-", "") == "utf8")
            screen.addstr(top, x, " ON AIR ", badge)
            screen.addstr(top, x + 10, "First Agent transmission acknowledged", good)
            for y, label in enumerate(("Station authenticated", "Antenna position saved on this Pi",
                                       "Current decoder data available", "Service active and enabled at boot"), top + 2):
                screen.addstr(y, x, "[ OK ]", good)
                screen.addstr(y, x + 8, label)
            screen.addstr(top + 7, x, "Welcome to the IonWings network.", curses.A_BOLD)
            screen.addstr(top + 8, x, "Check your station at https://station.ionwings.gr", muted)
            screen.addstr(top + 10, x, " ENTER ", badge)
            screen.addstr(top + 10, x + 8, "Return to terminal", muted)
            screen.refresh()
            if screen.get_wch() in ("\n", "\r", curses.KEY_ENTER, "\x1b"):
                return

    def validated(self, title: str, description: str, validation, **options):
        """Keep field guidance visible on retries. Never echo a rejected value."""
        error = ""
        while True:
            value = self.ask(title, description, error=error, **options)
            try:
                return validation(value)
            except ValueError as exc:
                error = str(exc)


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
    """Inspect prerequisites without installing packages or altering feeder services."""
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
    started = time.monotonic()
    deadline = started + timeout
    next_report = started + 10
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
        if time.monotonic() >= next_report:
            elapsed = int(time.monotonic() - started)
            status = "service active" if active else "service not yet active"
            boot = "boot enabled" if enabled else "boot not yet enabled"
            step(f"{elapsed}s elapsed  /  {status}  /  {boot}", "VERIFY")
            next_report = time.monotonic() + 10
        time.sleep(2)
    raise SetupError("No fresh acknowledged runtime transmission within the verification window. Check decoder, clock, credentials and network.")


def rollback_new_install() -> bool:
    """Remove only resources created by this installation after stopping the newly created unit."""
    step("Stopping the new Agent and removing this installation only.", "RECOVERY")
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
        step("Rollback complete. Correct the issue before retrying.", "RECOVERY")
        return True
    except (SetupError, OSError):
        step("Rollback incomplete. Stop here and ask your administrator to inspect the Agent and private files.", "ATTENTION")
        return False


def run_upstream() -> None:
    """Stop the entire installer process group before attempting rollback on interruption."""
    args = ["sh", str(ROOT / "deployment/raspberry-pi/install.sh"), "--approved", sys.executable]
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
    """Use the upstream installer only after explicit consent and checking again for existing data."""
    check_fresh_install()
    # This directory did not exist in check_fresh_install; do not overwrite any file.
    try:
        if not CONFIG_DIR.parent.exists():
            CONFIG_DIR.parent.mkdir(mode=0o755)
            CONFIG_DIR.parent.chmod(0o755)  # Only root can write here. The Agent needs directory traversal.
        CONFIG_DIR.mkdir(mode=0o750)
    except OSError as exc:
        raise SetupError("Could not create fresh private configuration directory; existing data is untouched.") from exc
    try:
        write_private_config(CONFIG_PATH, config_text)
        if Config.load(CONFIG_PATH).location is None:
            raise SetupError("Receiver coordinates and antenna altitude are required for new installations.")
        step("Private configuration saved. Checking decoder access and authentication.", "01 / 03")
        run_upstream()
        step("Waiting for the first Agent acknowledgement. Allow up to 120 seconds.", "03 / 03")
        verify_running()
    except (Exception, KeyboardInterrupt):
        rollback_new_install()
        raise


def run_wizard(plain: bool) -> None:
    """Serialize installation attempts and require explicit consent before activation."""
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
        welcome = ui.ask("1/8  Welcome aboard", "Join the IonWings network. Have your station credentials and antenna position ready. Your existing feeders keep their settings.", hint="Type START to begin setup.")
        if welcome.strip().upper() != "START":
            raise Cancelled
        station = ui.validated("2/8  Station UUID", "Which receiver is joining the network? Copy the Station UUID from IonWings Feeder Setup. Your administrator has already named the station.", safe_uuid, hint="Station UUID  /  36 characters including hyphens")
        key = ui.validated("3/8  Key UUID", "Use the Key UUID issued for this receiver. It must match the Station Secret you will enter next.", safe_uuid, hint="Key UUID  /  Use the key from the same setup panel")
        secret = ui.validated("4/8  Station Secret", "This secret signs your station's uploads. Paste it directly into the protected field below. Keep it out of commands and support messages.", safe_secret, hidden=True, hint="Protected input  /  Your secret stays hidden")
        listed = "; ".join(str(path) for path in paths)
        directory = ui.validated("5/8  Decoder directory", f"Detected: {listed}. Confirm the folder containing aircraft.json or enter a different path." if paths else "No live decoder found in the standard folders. Enter the full path to the folder where your decoder updates aircraft.json.", decoder_path, default=str(paths[0]) if paths else "", hint="Directory only  /  Leave out the filename")
        latitude = ui.validated("6/8  Receiver latitude", "Where is your antenna? Enter its latitude in decimal degrees. North is positive. South is negative.", lambda value: coordinate(value, "latitude"), hint="Latitude  /  -90 to 90 degrees")
        longitude = ui.validated("7/8  Receiver longitude", "Enter the antenna longitude in decimal degrees. East is positive. West is negative. Check the sign before continuing.", lambda value: coordinate(value, "longitude"), hint="Longitude  /  -180 to 180 degrees")
        altitude = ui.validated("8/8  Antenna altitude (MSL)", "Enter the antenna's height above mean sea level. Add the antenna mounting height to the ground elevation at your site.", lambda value: coordinate(value, "altitude_m"), hint="Altitude  /  -500 to 10000 metres MSL")
        location = {"latitude": latitude, "longitude": longitude, "altitude_m": altitude}
        confirm = ui.ask("Review and activate", f"Share signed reports and antenna position with station.ionwings.gr. Enable startup at boot. Decoder: {directory}", hint="Type INSTALL to activate. Esc cancels setup.")
        if confirm.strip().upper() != "INSTALL":
            raise Cancelled
        # Review can last several minutes. Fail before writing anything if the decoder stopped.
        if not detect_decoders([directory]):
            raise SetupError("Decoder lost before activation. Check aircraft.json and run bash install.sh --check.")
        install_new(encode_config(station, key, secret, directory, location))
        step("First transmission acknowledged. Decoder data is current.", "ON AIR")
        step("Agent active. Automatic startup enabled. You can close SSH.", "VERIFIED")
        try:
            ui.finish()
        except (KeyboardInterrupt, Exception):
            # UI display failure cannot undo or misreport an already verified installation.
            pass
        step("Welcome to IonWings. Check your station at https://station.ionwings.gr", "COMPLETE")
    finally:
        os.close(lock_fd)


def edit_position() -> None:
    """Keep the installed Agent responsible for atomic edits and credential preservation."""
    if CONFIG_PATH.is_symlink() or not CONFIG_PATH.is_file():
        raise SetupError("Expected a regular installed Agent configuration. Contact your administrator.")
    before = CONFIG_PATH.read_bytes()
    current = Config.load(CONFIG_PATH).location or {}
    step("Use a private terminal. Entries are visible. Ctrl+C cancels before SAVE.", "POSITION")
    if current:
        step("Press Enter to keep any existing measurement.", "GUIDE")
    fields = (
        ("latitude", "Latitude (-90 to 90, south negative)"),
        ("longitude", "Longitude (-180 to 180, west negative)"),
        ("altitude_m", "Antenna altitude (-500 to 10000 metres above mean sea level)"),
    )
    values = {}
    for index, (field, label) in enumerate(fields, 1):
        while True:
            raw = input(f"  [ {index}/3 ]  {label} > ").strip()
            if not raw and field in current:
                values[field] = current[field]
                break
            try:
                values[field] = coordinate(raw, field)
                break
            except ValueError as exc:
                step(str(exc), "RETRY")
    changed = [label.split(" (")[0] for field, label in fields if values[field] != current.get(field)]
    if not changed:
        step("Nothing changed. No restart requested.", "UNCHANGED")
        return
    step("Changing " + ", ".join(changed) + ". Credentials and other feeders stay unchanged.", "REVIEW")
    if input("  Type SAVE to store the position privately, or Enter to cancel > ").strip() != "SAVE":
        step("No changes saved.", "CANCELLED")
        return
    if CONFIG_PATH.is_symlink() or CONFIG_PATH.read_bytes() != before:
        raise SetupError("Configuration changed during review. Run the location editor again.")
    # Pass measurements on stdin only. The installed editor validates again before replacing TOML.
    editor = ROOT / "deployment/raspberry-pi/configure-location.sh"
    result = subprocess.run(["/bin/sh", str(editor)], text=True, capture_output=True,
                            input="".join(f"{values[field]}\n" for field, _ in fields), timeout=30)
    if result.returncode or Config.load(CONFIG_PATH).location != values:
        raise SetupError("Could not verify the saved position. Check Agent compatibility before restarting.")
    step(f"Saved. To apply later run sudo systemctl restart {UNIT}", "SAVED")
    if input("  Type RESTART to briefly interrupt IonWings now, or Enter to defer > ").strip() != "RESTART":
        return
    try:
        command(["systemctl", "restart", UNIT], quiet=True)
        command(["systemctl", "is-active", "--quiet", UNIT], quiet=True)
    except SetupError:
        raise SetupError("Position saved. Restart unconfirmed. Run sudo bash diagnostics.sh.") from None
    step("Agent active. Confirm the next receiver report in Ground Station > Stations.", "PENDING")


def main() -> int:
    """Dispatch checks and interactive operations while keeping private errors off screen."""
    parser = argparse.ArgumentParser(description=f"IonWings Feeder Installer {VERSION} (Agent {AGENT_VERSION})")
    parser.add_argument("--plain", action="store_true", help="Use plain text prompts instead of the full-screen terminal wizard.")
    parser.add_argument("--check", action="store_true", help="Read-only local prerequisites and decoder discovery; no credentials or network requests.")
    parser.add_argument("--location", action="store_true", help="Edit an installed Agent position.")
    args = parser.parse_args()
    try:
        if args.location:
            if args.check or os.geteuid() != 0 or not (sys.stdin.isatty() and sys.stdout.isatty()):
                raise SetupError("Use sudo bash install.sh --location in a private interactive terminal.")
            edit_position()
            return 0
        if args.check:
            paths = preflight(verify_fresh=False)
            if paths:
                step("Live decoder data found in " + ", ".join(map(str, paths)), "READY")
            else:
                step("No live aircraft.json in standard folders. Check decoder updates, read access and Pi time.", "ATTENTION")
            return 0 if paths else 2
        signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
        run_wizard(args.plain)
        return 0
    except (Cancelled, KeyboardInterrupt, EOFError):
        step("Setup cancelled. No further steps will run.", "CANCELLED")
        return 2
    except SetupError as exc:
        step(str(exc), "STOPPED")
        return 1
    except Exception as exc:
        # Do not print traceback or exception values: TOML parsing errors can contain private text.
        step(f"Setup failed: {type(exc).__name__}. Check dependencies and terminal size; use --plain if needed.", "STOPPED")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
