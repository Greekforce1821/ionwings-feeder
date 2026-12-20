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

# Run against the extracted candidate so tests exercise the files operators actually receive.

"""Exercise the packaged installer offline, without sudo, a network or a service manager."""
import contextlib
import fcntl
import io
import json
import os
from pathlib import Path
import pty
import select
import signal
import struct
import sys
import subprocess
import tempfile
import uuid
import termios
import time
import tomllib
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "release.toml").read_text())["installer"]


class TerminalTests(unittest.TestCase):
    """Exercise packaged setup and maintenance flows without touching a live station."""
    @classmethod
    def setUpClass(cls):
        """Load the candidate ZIP so missing release files fail the same way as on a Pi."""
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.lib = Path(temp.name) / "ionwings-feeder/lib"
        with zipfile.ZipFile(ROOT / f"dist/v{VERSION}/ionwings-feeder-v{VERSION}.zip") as package:
            package.extractall(temp.name)
        sys.path.insert(0, str(cls.lib))
        import installer
        cls.installer = installer

    def test_altinstall(self):
        """Exercise the packaged shell selector with an old default and a real second Python."""
        with tempfile.TemporaryDirectory() as work:
            root = Path(work).resolve()
            system = root / "usr/bin/python3"
            local = root / "usr/local/bin/python3.11"
            for path in (system, local):
                path.parent.mkdir(parents=True)
                path.touch(mode=0o755)
            system.write_text("#!/bin/sh\necho 'Python 3.7.3 is below 3.11' >&2\nexit 1\n")
            local.write_text('#!/bin/sh\nexec "$TEST_PYTHON" "$@"\n')
            # Redirect the absolute Linux paths without changing any system interpreter.
            script = (self.lib / "bootstrap.sh").read_text().replace("/usr/", str(root) + "/usr/")
            script += """
stat() { echo "${TEST_MODE}"; }
readlink() { printf '%s' "$2"; }
python_ready || exit 2
"$agent_python" -IB -m venv --without-pip "$TEST_TARGET"
"$TEST_TARGET/bin/python" -IB -c 'import ssl, sqlite3, tomllib, sys; print(sys.version.split()[0])'
"""
            for mode in ("0:755", "0:775", "1000:755"):
                result = subprocess.run(["sh", "-eu"], input=script, capture_output=True, text=True,
                                        env=dict(os.environ, TEST_MODE=mode, TEST_PYTHON=sys.executable,
                                                 TEST_TARGET=str(root / "venv")))
                self.assertIn("3.7.3", result.stdout)
                if mode == "0:755":
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn(str(local), result.stdout)
                    self.assertTrue(result.stdout.strip().endswith(sys.version.split()[0]))
                else:
                    self.assertEqual(result.returncode, 2)
            with patch.object(self.installer.subprocess, "Popen") as process:
                process.return_value.__enter__.return_value.wait.return_value = 0
                self.installer.run_upstream()
                self.assertEqual(process.call_args.args[0][-1], sys.executable)

    def test_live_decoder_gate(self):
        """Require two advances even when a decoder rewrites the same recent snapshot."""
        app = self.installer
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            root = Path(folder)
            live, frozen, stale, broken, backwards = [root / name for name in
                                                     ("live", "frozen", "stale", "broken", "backwards")]
            def publish(path, stamp):
                """Write a decoder snapshot for a quiet sky at a controlled time."""
                path.mkdir(exist_ok=True)
                (path / "aircraft.json").write_text(json.dumps({"now": stamp, "aircraft": []}))

            now = int(time.time())
            for path in (live, frozen, backwards):
                publish(path, now)
            publish(stale, now - 60)
            broken.mkdir()
            (broken / "aircraft.json").write_text("{")
            with patch.object(app.time, "monotonic", side_effect=[0, 0, 1, 15]), \
                    patch.object(app.time, "sleep") as pause:
                def refresh(_):
                    """Advance one decoder while the others stall or move backwards."""
                    publish(live, now + pause.call_count)
                    publish(frozen, now)
                    publish(backwards, now - pause.call_count)
                pause.side_effect = refresh
                paths = app.detect_decoders([frozen, stale, broken, backwards, live, live])
                self.assertEqual(paths, [live.resolve()])
            with patch.object(app.time, "monotonic", side_effect=[0, 0, 15]), \
                    patch.object(app.time, "sleep", side_effect=lambda _: publish(live, now + 3)):
                with self.assertRaises(ValueError):
                    app.decoder_path(str(live))
            with self.assertRaises(ValueError):
                app.decoder_path(str(root))

    def test_move_antenna(self):
        # Redirect only the installed paths in a disposable copy. Use the actual Agent editor.
        """Verify that edits preserve credentials and restart only with explicit consent."""
        app = self.installer
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            config = root / "config.toml"
            editor = Path("deployment/raspberry-pi/configure-location.sh")
            (root / editor).parent.mkdir(parents=True)
            script = (self.lib / editor).read_text()
            script = script.replace("/opt/ionwings/station-agent/agent", f'"{self.lib}/agent"')
            script = script.replace("/opt/ionwings/station-agent/venv/bin/python", f'"{sys.executable}"')
            (root / editor).write_text(script.rstrip() + f' --config "{config}"\n')
            initial = dict(latitude=10.5, longitude=20.25, altitude_m=45)
            secret = os.urandom(32).hex()
            config.write_text(app.encode_config(str(uuid.uuid4()), str(uuid.uuid4()), secret, root, initial))
            config.chmod(0o640)
            original = config.read_bytes()
            output = io.StringIO()
            with (patch.object(app, "CONFIG_PATH", config), patch.object(app, "ROOT", root),
                  patch.object(app, "command") as service, contextlib.redirect_stdout(output)):
                for answers in (["", "", ""], ["10", "", "", "cancel"]):
                    with patch("builtins.input", side_effect=answers):
                        app.edit_position()
                    self.assertEqual(config.read_bytes(), original)
                with patch("builtins.input", side_effect=["", "181", "nan", "-22", "", "SAVE", ""]):
                    app.edit_position()
                service.assert_not_called()
                expected = tomllib.loads(original.decode())
                expected["location"]["longitude"] = -22
                self.assertEqual(tomllib.loads(config.read_text()), expected)
                self.assertEqual(config.stat().st_mode & 0o777, 0o640)
                with patch("builtins.input", side_effect=["-12", "", "50", "SAVE", "RESTART"]):
                    app.edit_position()
                self.assertEqual(app.Config.load(config).location, dict(latitude=-12, longitude=-22, altitude_m=50))
                self.assertEqual([call.args[0] for call in service.call_args_list],
                                 [["systemctl", "restart", app.UNIT], ["systemctl", "is-active", "--quiet", app.UNIT]])
                self.assertNotIn(secret, output.getvalue())
                self.assertIn("PENDING", output.getvalue())

    def prompt(self, rows, columns, plain=False, mono=False):
        # Use a controlling PTY so plain mode exercises getpass rather than a pipe.
        """Drive a real terminal and collect screen output to check secret masking."""
        pid, fd = pty.fork()
        if pid == 0:
            try:
                fcntl.ioctl(1, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
                os.environ.update(TERM="xterm-256color", LINES=str(rows), COLUMNS=str(columns),
                                  NO_COLOR="1" if mono else "", ESCDELAY="40")
                source = f"""
import sys
sys.path.insert(0, {str(self.lib)!r})
import installer
ui = installer.UI({plain!r})
print('LINE MODE' if ui.plain else 'SCREEN MODE', flush=True)
ui.ask('4/8  Station Secret', 'Masked input', hidden=True, hint='Protected input')
print('RETURNED', flush=True)
"""
                os.execv(sys.executable, [sys.executable, "-IBc", source])
            finally:
                os._exit(1)
        output = bytearray()

        def wait_for(token):
            """Bound the wait for each prompt so a broken terminal cannot stall publication."""
            deadline = time.monotonic() + 5
            while token not in output:
                self.assertGreater(deadline, time.monotonic(), "Terminal prompt timed out")
                if select.select([fd], [], [], .1)[0]:
                    chunk = os.read(fd, 65536)
                    self.assertTrue(chunk, "Unexpected terminal close")
                    output.extend(chunk)

        try:
            line_mode = plain or rows < 18 or columns < 64
            wait_for(b"Station Secret (hidden)" if line_mode else b"BACKSPACE")
            self.assertIn(b"LINE MODE" if line_mode else b"SCREEN MODE", output)
            if not line_mode:
                self.assertIn(b"4/8", output)
                self.assertIn(b"IDENTITY", output)
                self.assertEqual(b"STATION SETUP" in output, rows >= 24 and columns >= 80)
            os.write(fd, b"private-test-value\r")
            wait_for(b"RETURNED")
            self.assertNotIn(b"private-test-value", output)
            if line_mode:
                self.assertNotIn(b"\x1b[", output)
            if mono:
                self.assertNotIn(b"38;5;", output)
        finally:
            os.close(fd)
            if not os.waitpid(pid, os.WNOHANG)[0]:
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, signal.SIGTERM)
                os.waitpid(pid, 0)

    def test_terminal_sizes_and_hidden_input(self):
        """Check masking across terminal sizes and display modes."""
        for size in [(18, 64), (23, 80), (24, 80), (32, 132), (17, 100), (30, 63)]:
            with self.subTest(size=size):
                self.prompt(*size)
        self.prompt(24, 80, plain=True)
        self.prompt(24, 80, mono=True)

    def test_plain_retry_and_cancel_guidance(self):
        """Verify that invalid input can be corrected or cancelled in plain mode."""
        log = io.StringIO()
        with contextlib.redirect_stdout(log), patch("builtins.input", side_effect=["NaN", "45", ""]):
            ui = self.installer.UI(True)
            value = ui.validated("6/8  Receiver latitude", "Latitude",
                                 lambda raw: self.installer.coordinate(raw, "latitude"))
            ui.ask("Review and activate", "Review", hint="Esc cancels setup.")
        self.assertEqual(value, 45)
        self.assertIn("Enter a value from -90 to 90", log.getvalue())
        self.assertIn("Ctrl+C cancels", log.getvalue())
        self.assertNotIn("NaN", log.getvalue())

    def test_verification_rejects_stale_or_incomplete_reports(self):
        """Require current runtime evidence before announcing a successful transmission."""
        app = self.installer
        report = dict(agent_version=app.AGENT_VERSION, decoder_available=True,
                      last_success=1000, updated_at=1000)
        with tempfile.TemporaryDirectory() as work, patch.object(app, "STATE", Path(work)), \
                patch.object(app, "command") as command, patch.object(app.time, "time", return_value=1000), \
                patch.object(app.time, "sleep"), patch.object(app.time, "monotonic") as clock:
            state = Path(work) / "status.json"
            command.return_value.returncode = 0
            state.write_text(json.dumps(report))
            clock.side_effect = [0, 0]
            app.verify_running()
            for change in ({"last_success": 800}, {"updated_at": 800}, {"decoder_available": False},
                           {"agent_version": "wrong"}, {}):
                with self.subTest(change=change):
                    state.write_text(json.dumps(report | change))
                    command.return_value.returncode = 0 if change else 1
                    clock.side_effect = [0, 11, 11, 11, 11, 121]
                    log = io.StringIO()
                    with contextlib.redirect_stdout(log), self.assertRaises(app.SetupError):
                        app.verify_running()
                    self.assertIn("11s elapsed", log.getvalue())
                    self.assertNotIn("ON AIR", log.getvalue())


if __name__ == "__main__":
    unittest.main()
