"""The shipped files name no real team key, no real team name and no real id.

The team of a board is the `team` key of `.guild/config.yaml` (`linear.md` 0.1). The plugin has no fixed team, so
a shipped file may use only the made-up example key `ENG` or read the key from the config. This test reads every
text file of the plugin, except the changelogs, and fails on the old real key and name. The one allowed use is the
identifier of the sandbox Project that the owner chose to keep in `sandbox-report.md`. The test builds the words from
parts, so that this file does not name them. It reads files only: nothing reaches the network.
"""
import os
import re
import unittest

import linear_test_guard as guard

KEY = "I" + "MA"
NAME = "Hu" + "mans"
KEPT = "P-" + KEY + "-36"
SKIP_DIRS = {".git", "__pycache__", "node_modules"}
SKIP_FILES = {"CHANGELOG.md"}


def plugin_files():
    for folder, dirs, files in os.walk(guard.PLUGIN):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name in SKIP_FILES:
                continue
            yield os.path.join(folder, name)


def lines_of(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read().splitlines()
    except (UnicodeDecodeError, OSError):
        return []


class NoPrivateNamesTest(guard.GuardedTestCase):
    def test_no_shipped_file_names_the_old_team_key_or_name(self):
        key = re.compile(r"(?<![A-Za-z])" + KEY + r"(?![A-Za-z])")
        name = re.compile(r"(?<![A-Za-z])" + NAME + r"(?![A-Za-z])")
        found = []
        for path in plugin_files():
            for number, line in enumerate(lines_of(path), 1):
                text = line.replace(KEPT, "")
                if key.search(text) or name.search(text):
                    found.append("%s:%d" % (os.path.relpath(path, guard.PLUGIN), number))
        self.assertEqual(found, [], "a shipped file names the old team key or name")

    def test_the_kept_identifier_is_only_in_the_sandbox_report(self):
        where = [os.path.relpath(p, guard.PLUGIN) for p in plugin_files()
                 if any(KEPT in line for line in lines_of(p))]
        self.assertEqual(sorted(set(where)), [os.path.join("evals", "linear", "sandbox-report.md")])


if __name__ == "__main__":
    unittest.main()
