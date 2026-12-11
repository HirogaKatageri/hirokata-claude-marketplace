"""The guard every Linear unit test imports: no `orca`, no network, and no read of the real config.

What it does
    1. In this process, `socket.socket` and `socket.create_connection` raise, so code under test that
       reaches the network fails the test at once.
    2. For child processes, it builds a temporary `bin` folder that holds a stub `orca`. The stub writes
       a marker file and exits 99. The environment it hands out has `PATH` set to that folder plus
       `/usr/bin:/bin` only, so a child that runs `orca` runs the stub, never a real Orca.
    3. After each test, the assertion `assertOrcaNotRun` checks that the marker file does not exist.

Use it by deriving from `GuardedTestCase`. Every test then runs under the guard, and a test fails if the
code under test ran `orca` or tried to reach the network.

What a mock cannot cover (the gaps, stated once for every Linear test)
    - A real Orca prints a shape this suite has not seen from a connected account: Orca had no Linear
      connected where the page was written. The answer fixtures say where each shape was read from, or
      that it is hand-made. A drift between a fixture and a real answer shows only in the sandbox
      project (PROJ-020).
    - The guard cannot see a program that does not use `PATH` (an absolute path such as `/opt/orca`), a
      program that opens a socket in a child process that is not Python, or a call that goes through a
      library that holds a socket opened before the guard was installed. The suite runs small
      standard-library code and `bash`, so these gaps do not apply to it today.
    - A stub proves that `orca` was not run. It does not prove that the page names the right `orca`
      command: that is settled by the sandbox project.

Paths can be overridden for a mutation check (break one thing in a scratch copy, see the right test
fail): set `LINEAR_TEST_PAGE` to another copy of `linear.md` and `LINEAR_TEST_SCRIPT` to another copy of
`linear-setup-check.py`. Without them the tests read the files of the plugin.
"""
import os
import shutil
import socket
import stat
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", ".."))
FIXTURES = os.path.join(HERE, "fixtures")

PAGE = os.environ.get("LINEAR_TEST_PAGE") or os.path.join(
    PLUGIN, "skills", "warehouse", "references", "linear.md")
SETUP_CHECK = os.environ.get("LINEAR_TEST_SCRIPT") or os.path.join(
    PLUGIN, "skills", "warehouse", "scripts", "linear-setup-check.py")

MARKER_VARIABLE = "LINEAR_TEST_ORCA_MARKER"

STUB_ORCA = """#!/bin/sh
# Stub orca of the Linear tests: any run is a test failure. It records the call and exits 99.
echo "$0 $*" >> "$%s"
exit 99
""" % MARKER_VARIABLE


class NetworkReached(AssertionError):
    """Code under test tried to open a network connection."""


def _refuse_network(*args, **kwargs):
    raise NetworkReached("a Linear test reached the network: %r %r" % (args, kwargs))


def read_page():
    with open(PAGE, encoding="utf-8") as handle:
        return handle.read()


class GuardedTestCase(unittest.TestCase):
    """A test case that runs with the network refused and a stub `orca` first on the child `PATH`."""

    def setUp(self):
        super().setUp()
        self.guard_dir = tempfile.mkdtemp(prefix="linear-test-guard-")
        self.addCleanup(shutil.rmtree, self.guard_dir, True)
        self.bin_dir = os.path.join(self.guard_dir, "bin")
        os.mkdir(self.bin_dir)
        self.orca_marker = os.path.join(self.guard_dir, "orca-was-run")
        stub = os.path.join(self.bin_dir, "orca")
        with open(stub, "w", encoding="utf-8") as handle:
            handle.write(STUB_ORCA)
        os.chmod(stub, os.stat(stub).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        for target in ("socket.socket", "socket.create_connection"):
            patcher = mock.patch(target, _refuse_network)
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.assertOrcaNotRun()
        super().tearDown()

    def child_env(self, **extra):
        """The environment of a child process: the stub first on PATH, and nothing else inherited."""
        env = {
            "PATH": self.bin_dir + os.pathsep + "/usr/bin:/bin",
            "HOME": self.guard_dir,
            "LC_ALL": "C",
            MARKER_VARIABLE: self.orca_marker,
        }
        env.update(extra)
        return env

    def assertOrcaNotRun(self):
        if os.path.exists(self.orca_marker):
            with open(self.orca_marker, encoding="utf-8") as handle:
                calls = handle.read()
            self.fail("the code under test ran orca: " + calls)

    def forget_orca_run(self):
        """Only for the guard's own tests, which run the stub on purpose."""
        if os.path.exists(self.orca_marker):
            os.remove(self.orca_marker)
