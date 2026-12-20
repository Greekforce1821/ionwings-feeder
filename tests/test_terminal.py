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
import tempfile
import termios
import time
import tomllib
import unittest
from unittest.mock import patch
import zipfile


ROOT = Path(__file__).resolve().parents[1]
VERSION = tomllib.loads((ROOT / "release.toml").read_text())["installer"]


class TerminalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.lib = Path(temp.name) / "ionwings-feeder/lib"
        with zipfile.ZipFile(ROOT / f"dist/v{VERSION}/ionwings-feeder-v{VERSION}.zip") as package:
            package.extractall(temp.name)
        sys.path.insert(0, str(cls.lib))
        import installer
        cls.installer = installer

    def prompt(self, rows, columns, plain=False, mono=False):
        # Use a controlling PTY so plain mode exercises getpass rather than a pipe.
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
        for size in [(18, 64), (23, 80), (24, 80), (32, 132), (17, 100), (30, 63)]:
            with self.subTest(size=size):
                self.prompt(*size)
        self.prompt(24, 80, plain=True)
        self.prompt(24, 80, mono=True)

    def test_plain_retry_and_cancel_guidance(self):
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
