"""Unit tests of the config reader of section 0.1 of `references/linear.md`.

The test reads the page, not a copy: it extracts the first fenced `bash` block under the `### 0.1`
heading, runs it with `bash` in a temporary folder that holds one fixture config as
`.guild/config.yaml`, and reads the variables back with `declare -p` appended after the block.

REQ-100 criteria 2 and 4 (the reader on fixture configs; no `orca` run, no network).
Fixtures: `fixtures/config/`, one file per case, each with a first line `# case: ...`.
The repository's own `.guild/config.yaml` is never read: the reader runs in a temporary folder.

Gap a test cannot cover: the reader runs under the `bash` of this machine. A different `bash` or `awk`
(the page needs only POSIX awk and bash 3.1 `printf -v`) is not tried here.
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import linear_test_guard as guard

CONFIG_FIXTURES = os.path.join(guard.FIXTURES, "config")
BASH = shutil.which("bash")

# What the page says the keys of the linear: block are called, in the order of the `for key in` loop.
DECLARE_LINE = re.compile(r'^declare -- (?P<name>[a-z_]+)="(?P<value>.*)"$')


def section(page, heading):
    """The text of one `### x.y` section of the page, up to the next heading or rule."""
    start = re.search(r"^### " + re.escape(heading) + r"\b.*$", page, re.MULTILINE)
    assert start, "no heading " + heading
    rest = page[start.end():]
    end = re.search(r"^(### |## |---$)", rest, re.MULTILINE)
    return rest[:end.start()] if end else rest


def first_fence(text, language):
    """The body of the first fenced block of the given language in the text."""
    found = re.search(r"^```" + language + r"\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
    assert found, "no " + language + " fence"
    return found.group(1)


def reader_block():
    return first_fence(section(guard.read_page(), "0.1"), "bash")


def keys_table():
    """The keys table of 0.1: {key: default}. The team has no default (None)."""
    table = {}
    for line in section(guard.read_page(), "0.1").splitlines():
        row = re.match(r"^\|\s*`(?P<key>[a-z_]+)`\s*\|.*\|\s*(?P<default>[^|]*?)\s*\|$", line)
        if not row:
            continue
        default = row.group("default")
        table[row.group("key")] = default.strip("`") if default.startswith("`") else None
    return table


def loop_keys(block):
    """The keys the reader loops over (`for key in ...; do`), the team first."""
    loop = re.search(r"for key in(?P<keys>.*?); do", block, re.DOTALL)
    assert loop, "no key loop in the reader"
    return loop.group("keys").replace("\\\n", " ").split()


class ReaderResult:
    def __init__(self, completed):
        self.exit = completed.returncode
        self.stdout = completed.stdout
        self.stderr = completed.stderr
        self.variables = {}
        for line in completed.stdout.splitlines():
            declared = DECLARE_LINE.match(line)
            if declared:
                self.variables[declared.group("name")] = declared.group("value")


@unittest.skipIf(BASH is None, "bash is not installed")
class ConfigReaderTest(guard.GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.work = tempfile.mkdtemp(prefix="linear-config-")
        self.addCleanup(shutil.rmtree, self.work, True)
        self.block = reader_block()

    def run_reader(self, fixture=None):
        """Run the page's reader in a temporary folder; `fixture` is a file of fixtures/config/ or None."""
        os.makedirs(os.path.join(self.work, ".guild"), exist_ok=True)
        config = os.path.join(self.work, ".guild", "config.yaml")
        if fixture is not None:
            shutil.copyfile(os.path.join(CONFIG_FIXTURES, fixture), config)
        names = " ".join(loop_keys(self.block) + ["backend"])
        script = self.block + "\ndeclare -p " + names + "\n"
        completed = subprocess.run(
            [BASH, "-c", script], cwd=self.work, env=self.child_env(),
            capture_output=True, text=True, timeout=30)
        return ReaderResult(completed)

    def assertStop(self, result, *words):
        self.assertEqual(result.exit, 1, result.stdout + result.stderr)
        self.assertTrue(result.stdout.startswith("STOP: "), result.stdout)
        for word in words:
            self.assertIn(word, result.stdout)
        self.assertEqual(result.variables, {}, "a stop must not go on to print the variables")

    # ---- the page itself -------------------------------------------------------------------------

    def test_the_block_is_the_first_bash_fence_under_the_0_1_heading(self):
        self.assertIn("cfg=.guild/config.yaml", self.block)
        self.assertIn("backend=local", self.block)

    def test_the_keys_of_the_table_are_the_keys_the_reader_loops_over(self):
        table = keys_table()
        self.assertEqual(table["team"], None)
        self.assertEqual(sorted(table), sorted(loop_keys(self.block)))

    # ---- which backend ---------------------------------------------------------------------------

    def test_no_file_gives_local(self):
        result = self.run_reader(None)

        self.assertEqual(result.exit, 0)
        self.assertEqual(result.variables["backend"], "local")
        self.assertEqual(result.variables["team"], "")

    def test_a_file_with_no_backend_line_and_no_block_gives_local(self):
        for fixture in ("no_backend_no_block.yaml", "comment_only.yaml", "commented_backend.yaml",
                        "kumiai_block_no_backend.yaml", "backend_local.yaml"):
            with self.subTest(fixture=fixture):
                result = self.run_reader(fixture)

                self.assertEqual(result.exit, 0, result.stdout)
                self.assertEqual(result.variables["backend"], "local")

    def test_backend_kumiai_gives_kumiai(self):
        result = self.run_reader("backend_kumiai.yaml")

        self.assertEqual(result.exit, 0)
        self.assertEqual(result.variables["backend"], "kumiai")

    def test_backend_linear_with_a_team_gives_linear_and_the_team(self):
        result = self.run_reader("linear_basic.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["backend"], "linear")
        self.assertEqual(result.variables["team"], "ENG")

    def test_a_linear_block_without_a_backend_line_is_a_stop_that_names_the_missing_line(self):
        result = self.run_reader("linear_block_no_backend.yaml")

        self.assertStop(result, "has a linear: block but no backend: line", ".guild/config.yaml")

    def test_an_unknown_backend_value_is_a_stop_that_names_the_value(self):
        for fixture, value in (("backend_wrong_case.yaml", "Linear"), ("backend_cloud.yaml", "cloud"),
                               ("backend_empty.yaml", "")):
            with self.subTest(fixture=fixture):
                result = self.run_reader(fixture)

                self.assertStop(result, "backend is '%s', not local, kumiai or linear" % value)

    def test_the_first_backend_line_wins(self):
        local_first = self.run_reader("backend_twice_local_first.yaml")
        linear_first = self.run_reader("backend_twice_linear_first.yaml")

        self.assertEqual((local_first.exit, local_first.variables["backend"]), (0, "local"))
        self.assertEqual((linear_first.exit, linear_first.variables["backend"]), (0, "linear"))
        self.assertEqual(linear_first.variables["team"], "ENG")

    def test_a_kumiai_block_next_to_backend_linear_is_ignored(self):
        result = self.run_reader("kumiai_block_with_linear.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["backend"], "linear")
        self.assertEqual(result.variables["team"], "ENG")

    # ---- the team --------------------------------------------------------------------------------

    def test_a_missing_empty_or_multi_word_team_is_a_stop_that_names_the_config_file(self):
        for fixture in ("team_missing.yaml", "team_no_block.yaml", "team_empty.yaml",
                        "team_empty_quotes.yaml", "team_multiword.yaml", "team_in_other_block.yaml"):
            with self.subTest(fixture=fixture):
                result = self.run_reader(fixture)

                self.assertStop(result, "linear.team", ".guild/config.yaml", "empty or has more than one word")

    def test_the_team_is_trimmed_at_the_ends_and_keeps_its_case(self):
        result = self.run_reader("team_trailing_spaces.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["team"], "eng")

    # ---- the other keys --------------------------------------------------------------------------

    def test_every_default_is_used_when_the_key_is_absent(self):
        result = self.run_reader("linear_basic.yaml")

        defaults = {key: value for key, value in keys_table().items() if key != "team"}
        found = {key: result.variables[key] for key in defaults}
        self.assertEqual(found, defaults)

    def test_a_key_with_an_empty_value_keeps_its_default(self):
        result = self.run_reader("empty_value_keeps_default.yaml")

        self.assertEqual(result.variables["status_todo"], "Todo")
        self.assertEqual(result.variables["status_done"], "Done")

    def test_names_with_spaces_are_kept_whole_quoted_or_not(self):
        result = self.run_reader("names_with_spaces.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["status_todo"], "To Do")
        self.assertEqual(result.variables["status_in_progress"], "In Progress")
        self.assertEqual(result.variables["status_done"], "Shipped")
        self.assertEqual(result.variables["label_review_finding"], "Review Finding")
        self.assertEqual(result.variables["status_canceled"], "Canceled")

    def test_unknown_keys_are_ignored_and_a_known_key_outside_the_block_is_not_read(self):
        result = self.run_reader("unknown_keys.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["status_done"], "Shipped")
        self.assertEqual(result.variables["status_todo"], "Todo")
        self.assertNotIn("colour", result.variables)
        self.assertNotIn("fruit", result.variables)

    # ---- the text of the file --------------------------------------------------------------------

    def test_quotes_and_trailing_comments_are_stripped(self):
        result = self.run_reader("quotes_and_comments.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["backend"], "linear")
        self.assertEqual(result.variables["team"], "ENG")
        self.assertEqual(result.variables["status_todo"], "To Do")

    def test_a_comment_line_inside_the_block_is_skipped(self):
        result = self.run_reader("quotes_and_comments.yaml")

        self.assertEqual(result.variables["status_done"], "Done")

    def test_a_hash_with_no_space_before_it_is_part_of_the_value(self):
        result = self.run_reader("quotes_and_comments.yaml")

        self.assertEqual(result.variables["status_canceled"], "Canceled#not a comment")

    def test_carriage_returns_are_stripped(self):
        result = self.run_reader("crlf.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["backend"], "linear")
        self.assertEqual(result.variables["team"], "ENG")
        self.assertEqual(result.variables["status_todo"], "To Do")

    def test_indentation_of_any_kind_is_accepted(self):
        result = self.run_reader("indentation.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["backend"], "linear")
        self.assertEqual(result.variables["team"], "ENG")
        self.assertEqual(result.variables["status_done"], "Shipped")

    def test_no_space_after_the_colon_is_accepted(self):
        result = self.run_reader("no_space_after_colon.yaml")

        self.assertEqual(result.exit, 0, result.stdout)
        self.assertEqual(result.variables["backend"], "linear")
        self.assertEqual(result.variables["team"], "ENG")
        self.assertEqual(result.variables["status_todo"], "To Do")

    # ---- an unreadable file ----------------------------------------------------------------------

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0,
                     "running as root: chmod 000 does not stop a root read, so the stop cannot be shown")
    def test_an_unreadable_file_is_a_stop_with_the_read_error_visible(self):
        os.makedirs(os.path.join(self.work, ".guild"))
        config = os.path.join(self.work, ".guild", "config.yaml")
        shutil.copyfile(os.path.join(CONFIG_FIXTURES, "linear_basic.yaml"), config)
        os.chmod(config, 0)
        self.addCleanup(os.chmod, config, 0o600)

        result = self.run_reader(None)

        self.assertStop(result, "exists and cannot be read")
        self.assertIn("Permission denied", result.stderr)


if __name__ == "__main__":
    unittest.main()
