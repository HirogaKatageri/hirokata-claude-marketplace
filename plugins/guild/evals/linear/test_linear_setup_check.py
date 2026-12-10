"""Unit tests of the setup check: `scripts/linear-setup-check.py` and section 0.6 of `references/linear.md`.

The script makes no call. The tests feed it mocked `orca` and MCP answers (fixtures/setup/*.json) and
assert the exact line and exit code. Each fixture has a `source` note that says where its shape was read
from, or that it is hand-made. A fixture holds either `answers` (an object, sent as JSON) or `stdin`
(raw text, for garbage input), and `expect` (`exit` and the exact `stdout`).

REQ-100 criteria 3 and 4 and 8: the exact message of each failure, a good board passes, the check
stops at the first failed step, "not proven" and "not checked" are printed, no write call is made, no
`orca` run and no network.

Gap a test cannot cover: the real answers of Orca and of the Linear MCP server. The shapes here are the
ones the page documents. A drift between them and a real answer shows only in the sandbox project.
"""
import glob
import importlib.util
import json
import os
import re
import subprocess
import sys
import unittest

import linear_test_guard as guard

SETUP_FIXTURES = os.path.join(guard.FIXTURES, "setup")

# The reads the page may name in 0.6. Everything else is refused, so a write added to the page fails.
READ_ALLOWLIST = (
    re.compile(r"^command -v orca$"),
    re.compile(r"^orca linear team (list|states|labels|members)( .*)?$"),
    re.compile(r"^orca linear project list( .*)?$"),
    re.compile(r"^(list|get)_[a-z_]+$"),
)
# Names that write. None may appear anywhere in 0.6 (an `orca linear` command, or an MCP tool name).
WRITE_WORDS = re.compile(
    r"orca linear (create|save-issue|comment|status set|label (add|remove|set)|relation|priority|attach)"
    r"|\b(save|create|update|delete|add|remove|set)_[a-z_]+\b")


def is_read(call):
    return any(pattern.match(call) for pattern in READ_ALLOWLIST)


def section_06():
    page = guard.read_page()
    start = re.search(r"^### 0\.6\b.*$", page, re.MULTILINE)
    assert start, "no section 0.6"
    rest = page[start.end():]
    end = re.search(r"^(### |## |---$)", rest, re.MULTILINE)
    return rest[:end.start()]


def read_calls(text):
    """The calls of the `The read` column of the steps table of 0.6.

    A cell names the call first and may go on after a semicolon with prose that has code spans of its
    own (`result.teams`, `"ok": false`); only the part before the first semicolon holds calls."""
    calls = []
    for line in text.splitlines():
        row = re.match(r"^\|\s*([a-g])(?:,[^|]*)?\s*\|(?P<read>[^|]*)\|", line)
        if row:
            calls.extend(re.findall(r"`([^`]+)`", row.group("read").split(";")[0]))
    return calls


def load_fixtures():
    fixtures = {}
    for path in sorted(glob.glob(os.path.join(SETUP_FIXTURES, "*.json"))):
        with open(path, encoding="utf-8") as handle:
            fixtures[os.path.basename(path)[:-len(".json")]] = json.load(handle)
    return fixtures


def load_script_module():
    spec = importlib.util.spec_from_file_location("linear_setup_check", guard.SETUP_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SetupCheckTest(guard.GuardedTestCase):
    def run_check(self, answers=None, stdin=None):
        """Run the script as the page does (`python3 -I script --json -`), under the guard."""
        if stdin is None:
            stdin = json.dumps(answers)
        completed = subprocess.run(
            [sys.executable, "-I", guard.SETUP_CHECK, "--json", "-"], input=stdin, env=self.child_env(),
            capture_output=True, text=True, timeout=30)
        return completed

    def test_every_fixture_gives_its_exact_line_and_exit_code(self):
        fixtures = load_fixtures()
        self.assertGreaterEqual(len(fixtures), 40)

        for name, fixture in fixtures.items():
            with self.subTest(fixture=name):
                completed = self.run_check(fixture.get("answers"), fixture.get("stdin"))

                expected = fixture["expect"]
                line = expected["stdout"] + "\n" if expected["stdout"] else ""
                self.assertEqual((completed.returncode, completed.stdout), (expected["exit"], line))

    def test_every_fixture_says_where_its_shape_was_read_from(self):
        for name, fixture in load_fixtures().items():
            with self.subTest(fixture=name):
                self.assertIsInstance(fixture.get("source"), str)
                self.assertTrue(fixture["source"].strip())

    # ---- one test for each failure the requirement names -----------------------------------------

    def test_orca_not_installed_stops_at_step_a(self):
        fixture = load_fixtures()["a_orca_not_installed"]

        completed = self.run_check(fixture["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertTrue(completed.stdout.startswith("stop a Orca is not installed: `orca` was not found on the path."))

    def test_orca_without_linear_connected_stops_at_step_b_with_and_without_a_version(self):
        without = self.run_check(load_fixtures()["b_orca_not_connected"]["answers"])
        with_version = self.run_check(load_fixtures()["b_orca_not_connected_with_version"]["answers"])

        self.assertTrue(without.stdout.startswith("stop b Orca has no Linear connected"))
        self.assertNotIn("Orca version", without.stdout)
        self.assertIn(" Orca version: 1.4.267. An Orca that is too old has no `orca linear`: update Orca.", with_version.stdout)
        self.assertEqual((without.returncode, with_version.returncode), (1, 1))

    def test_orca_connected_with_no_teams_stops_at_step_b(self):
        completed = self.run_check(load_fixtures()["b_orca_connected_no_teams"]["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertTrue(completed.stdout.startswith("stop b Orca has Linear connected but no teams."))

    def test_mcp_not_signed_in_stops_at_step_c(self):
        completed = self.run_check(load_fixtures()["c_mcp_not_signed_in_no_prefix"]["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertTrue(completed.stdout.startswith("stop c The Linear MCP server is not signed in"))

    def test_team_not_found_stops_at_step_d_and_lists_the_existing_teams(self):
        completed = self.run_check(load_fixtures()["d_team_not_found_lists_existing_teams"]["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertIn("team IMA not found, these teams exist: ABC, DEF.", completed.stdout)

    def test_two_accounts_stop_at_step_d_and_name_both_team_lists(self):
        completed = self.run_check(load_fixtures()["d_two_accounts_orca_has_team_mcp_does_not"]["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertIn("Orca teams: IMA, ABC.", completed.stdout)
        self.assertIn("Linear MCP teams by prefix: plugin_guild_linear: XYZ.", completed.stdout)

    def test_initiatives_not_available_stops_at_step_e(self):
        completed = self.run_check(load_fixtures()["e_initiatives_not_available_on_the_plan"]["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertTrue(completed.stdout.startswith("stop e initiatives are not available"))

    def test_a_rate_limited_initiatives_read_is_not_read_as_unavailable(self):
        completed = self.run_check(load_fixtures()["e_initiatives_rate_limited_is_not_a_stop"]["answers"])

        self.assertEqual((completed.returncode, completed.stdout), (3, "ask f\n"))

    def test_a_server_error_or_a_rate_limit_that_names_the_plan_is_not_a_stop_at_e(self):
        fixtures = load_fixtures()

        for name in ("e_initiatives_service_unavailable_is_not_a_stop",
                     "e_initiatives_rate_limit_naming_the_plan_is_not_a_stop"):
            with self.subTest(fixture=name):
                completed = self.run_check(fixtures[name]["answers"])

                self.assertEqual((completed.returncode, completed.stdout), (3, "ask f\n"))

    def test_one_missing_status_is_named(self):
        completed = self.run_check(load_fixtures()["f_one_status_missing"]["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertIn("lacks these statuses: Canceled.", completed.stdout)

    def test_several_missing_statuses_are_all_named(self):
        completed = self.run_check(load_fixtures()["f_several_statuses_missing_every_one_named"]["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertIn("lacks these statuses: In Progress, Done, Canceled.", completed.stdout)

    def test_a_good_board_passes_and_names_the_team_the_prefix_and_the_unproven_points(self):
        completed = self.run_check(load_fixtures()["pass_good_board"]["answers"])

        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout.count("\n"), 1, "the check prints exactly one line")
        self.assertIn("team IMA; prefix plugin_guild_linear", completed.stdout)
        self.assertIn("not proven: initiatives (only a create proves them)", completed.stdout)

    def test_a_point_that_was_not_read_is_printed_as_not_checked_never_passed(self):
        completed = self.run_check(load_fixtures()["pass_nothing_read_for_step_g_prints_not_checked"]["answers"])

        self.assertEqual(completed.returncode, 0)
        self.assertIn("not checked: project statuses, project labels", completed.stdout)

    # ---- the order of the steps ------------------------------------------------------------------

    def test_a_partial_answer_that_failed_early_asks_for_nothing_later(self):
        fixture = load_fixtures()["partial_failed_at_step_b_asks_nothing_later"]

        completed = self.run_check(fixture["answers"])

        self.assertEqual(completed.returncode, 1)
        self.assertTrue(completed.stdout.startswith("stop b "))
        self.assertNotIn("ask", completed.stdout)

    def test_answers_for_later_steps_do_not_change_an_earlier_stop(self):
        failed_early = load_fixtures()["a_orca_not_installed_later_keys_present"]

        completed = self.run_check(failed_early["answers"])

        self.assertEqual(completed.stdout, failed_early["expect"]["stdout"] + "\n")

    # ---- garbage input ---------------------------------------------------------------------------

    def test_garbage_input_exits_2_with_nothing_on_standard_output(self):
        for name, fixture in load_fixtures().items():
            if "stdin" not in fixture:
                continue
            with self.subTest(fixture=name):
                completed = self.run_check(stdin=fixture["stdin"])

                self.assertEqual(completed.returncode, 2)
                self.assertEqual(completed.stdout, "")
                self.assertNotEqual(completed.stderr.strip(), "")

    def test_a_call_without_the_json_flag_is_a_usage_error(self):
        completed = subprocess.run([sys.executable, "-I", guard.SETUP_CHECK], env=self.child_env(),
                                   capture_output=True, text=True, timeout=30)

        self.assertEqual((completed.returncode, completed.stdout), (2, ""))
        self.assertIn("usage:", completed.stderr)

    def test_the_answers_given_as_an_argument_are_a_usage_error(self):
        answers = load_fixtures()["pass_good_board"]["answers"]

        completed = subprocess.run([sys.executable, "-I", guard.SETUP_CHECK, "--json", json.dumps(answers)],
                                   env=self.child_env(), capture_output=True, text=True, timeout=30)

        self.assertEqual(completed.returncode, 2)
        self.assertEqual(completed.stdout, "")
        self.assertIn("usage:", completed.stderr)


class SetupCheckAgainstThePageTest(guard.GuardedTestCase):
    def test_every_message_the_script_can_print_appears_word_for_word_in_section_0_6(self):
        module = load_script_module()
        section = section_06()

        for name, template in module.MESSAGES.items():
            with self.subTest(message=name):
                self.assertIn(template.strip(), section)

    def test_the_status_names_the_script_checks_are_the_four_names_of_section_0_1(self):
        module = load_script_module()

        self.assertEqual(module.STATUS_KEYS, ("status_todo", "status_in_progress", "status_done", "status_canceled"))
        self.assertEqual([module.DEFAULT_NAMES[key] for key in module.STATUS_KEYS],
                         ["Todo", "In Progress", "Done", "Canceled"])


class NoWriteTest(guard.GuardedTestCase):
    def test_section_0_6_names_at_least_the_reads_the_check_makes(self):
        calls = read_calls(section_06())

        self.assertIn("command -v orca", calls)
        self.assertIn("list_teams", calls)
        self.assertIn("list_initiatives", calls)
        self.assertTrue(any(call.startswith("orca linear team list") for call in calls), calls)
        self.assertTrue(any(call.startswith("orca linear team states") for call in calls), calls)

    def test_every_read_the_page_names_is_on_the_read_only_allowlist(self):
        for call in read_calls(section_06()):
            with self.subTest(call=call):
                self.assertTrue(is_read(call), "not a read-only call: " + call)

    def test_no_write_command_or_tool_is_named_anywhere_in_section_0_6(self):
        found = WRITE_WORDS.findall(section_06())

        self.assertEqual(found, [])

    def test_the_allowlist_accepts_the_reads_and_refuses_the_writes(self):
        reads = ["command -v orca", "orca linear team list --json", "orca linear team states --team IMA --json",
                 "orca linear team labels --team IMA", "orca linear team members", "orca linear project list",
                 "list_teams", "get_project"]
        writes = ["orca linear create --title x", "orca linear comment add", "orca linear status set --to Done",
                  "orca linear label add", "orca linear save-issue ENG-1", "save_project", "create_issue_label",
                  "save_comment", "orca linear project create", "list_teams && save_project"]

        self.assertEqual([call for call in reads if not is_read(call)], [])
        self.assertEqual([call for call in writes if is_read(call)], [])

    def test_the_write_word_scan_catches_a_write_in_a_sample_section(self):
        sample = "| b | `orca linear comment add --body x` | and `save_comment` and `create_issue_label` |"

        found = [match.group(0) for match in WRITE_WORDS.finditer(sample)]

        self.assertEqual(found, ["orca linear comment", "save_comment", "create_issue_label"])

    def test_the_script_imports_nothing_that_makes_a_call(self):
        with open(guard.SETUP_CHECK, encoding="utf-8") as handle:
            source = handle.read()

        imports = re.findall(r"^\s*(?:import|from)\s+([a-zA-Z_][\w.]*)", source, re.MULTILINE)

        self.assertEqual(sorted(set(imports)), ["json", "re", "sys"])

    def test_running_every_fixture_runs_no_orca_and_opens_no_socket(self):
        for name, fixture in load_fixtures().items():
            with self.subTest(fixture=name):
                stdin = fixture["stdin"] if "stdin" in fixture else json.dumps(fixture["answers"])
                subprocess.run([sys.executable, "-I", guard.SETUP_CHECK, "--json", "-"], input=stdin,
                               env=self.child_env(), capture_output=True, text=True, timeout=30)

        self.assertOrcaNotRun()


class NoCallGuardTest(guard.GuardedTestCase):
    """The guard itself: a test that calls `orca` or the network must fail."""

    def test_a_child_that_runs_orca_runs_the_stub_and_leaves_the_marker(self):
        completed = subprocess.run(["orca", "linear", "team", "list"], env=self.child_env(),
                                   capture_output=True, text=True, timeout=30)

        self.assertEqual(completed.returncode, 99)
        with self.assertRaises(AssertionError):
            self.assertOrcaNotRun()
        self.forget_orca_run()

    def test_the_path_of_a_child_holds_the_stub_first_and_no_other_folder(self):
        parts = self.child_env()["PATH"].split(os.pathsep)

        self.assertEqual(parts, [self.bin_dir, "/usr/bin", "/bin"])

    def test_opening_a_socket_in_this_process_raises(self):
        import socket

        with self.assertRaises(guard.NetworkReached):
            socket.socket()
        with self.assertRaises(guard.NetworkReached):
            socket.create_connection(("localhost", 9))

    def test_the_marker_is_absent_when_nothing_ran_orca(self):
        self.assertOrcaNotRun()


if __name__ == "__main__":
    unittest.main()
