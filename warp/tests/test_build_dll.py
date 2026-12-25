# SPDX-FileCopyrightText: Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

import contextlib
import ctypes
import io
import os
import subprocess
import sys
import unittest

from warp._src.build_dll import _decode_command_output, run_cmd

# First character of the localized MSVC linker message "Creating library" in cp932. Not valid UTF-8.
CP932_BYTES = b"\x83\x89"


def _python_command(code):
    return f'"{sys.executable}" -c "{code}"'


class TestBuildDll(unittest.TestCase):
    def test_run_cmd_non_utf8_output(self):
        """Test that a successful command may print text that is not UTF-8."""
        cmd = _python_command(f"import sys; sys.stdout.buffer.write({CP932_BYTES!r})")
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            output = run_cmd(cmd)

        self.assertEqual(output, CP932_BYTES)
        self.assertIn("Output from:", printed.getvalue())

    def test_run_cmd_failure_with_non_utf8_output(self):
        """Test that the exit code of a failed command is reported when its output is not UTF-8."""
        cmd = _python_command(f"import sys; sys.stdout.buffer.write({CP932_BYTES!r}); sys.exit(3)")
        with contextlib.redirect_stdout(io.StringIO()) as printed, self.assertRaises(subprocess.CalledProcessError):
            run_cmd(cmd)

        self.assertIn("Command failed with exit code 3", printed.getvalue())

    def test_decode_command_output_utf8(self):
        """Test that UTF-8 output is decoded unchanged on every platform."""
        self.assertEqual(_decode_command_output("caf\u00e9 \u30e9".encode()), "caf\u00e9 \u30e9")

    @unittest.skipUnless(os.name == "nt", "The console code page only exists on Windows")
    def test_decode_command_output_console_code_page(self):
        """Test that environment variables printed by cmd.exe keep their non-ASCII characters."""
        value = "C:\\Users\\Jos\u00e9"
        code_page = ctypes.windll.kernel32.GetConsoleOutputCP()
        try:
            value.encode(f"cp{code_page}" if code_page else "oem")
        except UnicodeEncodeError:
            self.skipTest("The console code page cannot represent the test string")

        env = {**os.environ, "WARP_TEST_VALUE": value}
        output = subprocess.check_output("set WARP_TEST_VALUE", shell=True, env=env)
        self.assertEqual(_decode_command_output(output).strip(), f"WARP_TEST_VALUE={value}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
