"""Unit tests of the setup check: `scripts/linear-setup-check.py` and section 0.6 of `references/linear.md`.

The script makes no call. The tests feed it mocked `orca` and MCP answers (fixtures/setup/*.json) and
assert the exact line and exit code. Each fixture has a `source` note that says where its shape was read
from, or that it is hand-made. A fixture holds either `answers` (an object, sent as JSON) or `stdin`
(raw text, for garbage input), and `expect` (`exit` and the exact `stdout`).

REQ-100 criteria 3 and 4 and 8: the exact message of each failure, a good board passes, the check
stops at the first failed step (checks a, b and c are all made and named together, then `skip` lines),
"not proven" and "not checked" are printed, no write call is made, no `orca` run and no network. The
words are the ones of REQ-131 criterion 5; initiatives are not a step (only a create proves them) and
the Project status `In Review` is read at step g only when a tool gave the Project statuses.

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
        self.assertGreaterEqual(len(fixtures), 50)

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

    A = "Orca is not installed: the Linear backend needs the orca command."
    B = ('Orca is installed but Linear is not connected: "orca linear team list" returned no team.'
         " Connect Linear in Orca.")
    C = "The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp."
    SKIP_B = 'skip b Skipped: "orca linear team list" needs the orca command, which was not found.'
    SKIP_D = ("skip d Skipped: the team check needs the team list of Orca and of the Linear MCP server,"
              " and a check before it failed.")
    SKIP_F = "skip f Skipped: the status check needs the team, and the team was not confirmed."
    IN_REVIEW = ("stop g The workspace has no Project status named '%s'. Add it in Linear: Settings, Projects,"
                 " Project statuses, add '%s' in the In Progress group. Then run again.")

    def stdout_of(self, name):
        completed = self.run_check(load_fixtures()[name]["answers"])
        return completed.returncode, completed.stdout

    def test_orca_not_installed_stops_at_step_a_and_skips_the_steps_that_need_it(self):
        code, out = self.stdout_of("a_orca_not_installed")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), ["stop a " + self.A, self.SKIP_B, self.SKIP_D, self.SKIP_F])

    def test_orca_without_linear_connected_stops_at_step_b_with_and_without_a_version(self):
        without = self.run_check(load_fixtures()["b_orca_not_connected"]["answers"])
        with_version = self.run_check(load_fixtures()["b_orca_not_connected_with_version"]["answers"])

        self.assertEqual(without.stdout.splitlines()[0], "stop b " + self.B)
        self.assertNotIn("Orca version", without.stdout)
        self.assertEqual(
            with_version.stdout.splitlines()[0],
            "stop b " + self.B + " Orca version: 1.4.267. An Orca that is too old has no `orca linear`: update Orca.")
        self.assertEqual((without.returncode, with_version.returncode), (1, 1))
        self.assertEqual(without.stdout.splitlines()[1:], [self.SKIP_D, self.SKIP_F])

    def test_orca_connected_with_no_teams_stops_at_step_b_with_the_message_of_b(self):
        code, out = self.stdout_of("b_orca_connected_no_teams")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), ["stop b " + self.B, self.SKIP_D, self.SKIP_F])

    def test_mcp_not_signed_in_stops_at_step_c(self):
        code, out = self.stdout_of("c_mcp_not_signed_in_no_prefix")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), ["stop c " + self.C, self.SKIP_D, self.SKIP_F])

    def test_prefixes_that_answered_with_an_error_are_named_in_the_message_of_c(self):
        code, out = self.stdout_of("c_mcp_not_signed_in_prefixes_answered_with_error")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines()[0], "stop c " + self.C + " Prefixes tried: mcp__linear, plugin_guild_linear.")

    def test_team_not_found_stops_at_step_d_lists_the_existing_teams_and_skips_f(self):
        code, out = self.stdout_of("d_team_not_found_lists_existing_teams")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), [
            'stop d Team "ENG" from .guild/config.yaml was not found in Linear. Teams found: ABC, DEF.', self.SKIP_F])

    def test_the_team_key_is_compared_as_written(self):
        code, out = self.stdout_of("d_team_not_found_case_is_kept")

        self.assertEqual(code, 1)
        self.assertTrue(out.startswith('stop d Team "eng" from .guild/config.yaml was not found in Linear.'))

    def test_two_accounts_stop_at_step_d_and_name_both_team_lists(self):
        code, out = self.stdout_of("d_two_accounts_orca_has_team_mcp_does_not")

        self.assertEqual(code, 1)
        self.assertIn("Orca teams: ENG, ABC.", out)
        self.assertIn("Linear MCP teams by prefix: plugin_guild_linear: XYZ.", out)
        self.assertIn("Sign in to the same account in both.", out)

    def test_two_prefixes_that_hold_the_team_stop_at_step_d(self):
        code, out = self.stdout_of("d_two_prefixes_hold_the_team")

        self.assertEqual(code, 1)
        self.assertIn("is in the team list of more than one Linear MCP prefix: mcp__linear, plugin_guild_linear.", out)

    # ---- checks a, b and c are all made and named together ----------------------------------------

    def test_a_and_c_failing_give_two_stop_lines_in_that_order_then_the_skips(self):
        code, out = self.stdout_of("a_and_c_fail_together")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), ["stop a " + self.A, "stop c " + self.C,
                                            self.SKIP_B, self.SKIP_D, self.SKIP_F])

    def test_b_and_c_failing_give_two_stop_lines_in_that_order_then_the_skips(self):
        code, out = self.stdout_of("b_and_c_fail_together")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), [
            "stop b " + self.B + " Orca version: 1.4.267. An Orca that is too old has no `orca linear`: update Orca.",
            "stop c " + self.C, self.SKIP_D, self.SKIP_F])

    def test_b_with_an_empty_team_list_and_c_with_a_prefix_error_are_named_together(self):
        code, out = self.stdout_of("b_and_c_fail_together_empty_team_list_and_prefix_error")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), [
            "stop b " + self.B, "stop c " + self.C + " Prefixes tried: plugin_guild_linear.",
            self.SKIP_D, self.SKIP_F])

    def test_step_b_is_skipped_only_when_a_failed(self):
        for name in ("a_orca_not_installed", "a_and_c_fail_together"):
            with self.subTest(fixture=name):
                self.assertIn(self.SKIP_B, self.stdout_of(name)[1].splitlines())
        for name in ("b_orca_not_connected", "b_and_c_fail_together", "c_mcp_not_signed_in_no_prefix"):
            with self.subTest(fixture=name):
                self.assertNotIn(self.SKIP_B, self.stdout_of(name)[1].splitlines())

    def test_skip_lines_come_after_every_stop_line_and_never_before(self):
        for name in ("a_orca_not_installed", "a_and_c_fail_together", "b_and_c_fail_together",
                     "c_mcp_not_signed_in_no_prefix", "d_two_prefixes_hold_the_team"):
            with self.subTest(fixture=name):
                kinds = [line.split(" ", 1)[0] for line in self.stdout_of(name)[1].splitlines()]
                self.assertEqual(kinds, sorted(kinds, key=lambda kind: kind != "stop"))

    def test_a_failed_check_never_asks_for_a_later_step(self):
        for name in ("a_orca_not_installed", "a_and_c_fail_together", "b_orca_not_connected",
                     "c_mcp_not_signed_in_no_prefix", "d_team_not_found_lists_existing_teams"):
            with self.subTest(fixture=name):
                self.assertNotIn("ask ", self.stdout_of(name)[1])

    def test_checks_a_b_and_c_are_all_asked_for_before_any_stop(self):
        """A failed a or b does not end the asking: c is independent and is asked next."""
        self.assertEqual(self.stdout_of("ask_c_after_a_failed_still_asks_c"), (3, "ask c\n"))
        self.assertEqual(self.stdout_of("ask_c_after_b_failed_still_asks_c"), (3, "ask c\n"))

    # ---- step e: initiatives are not a step -------------------------------------------------------

    def test_an_initiatives_answer_of_any_kind_is_ignored_and_never_a_stop(self):
        base = load_fixtures()["pass_good_board"]["answers"]
        answers = [{"ok": True}, {"ok": False, "error": "Initiatives are not available on your plan"},
                   {"ok": False, "error": "Rate limit exceeded, retry in 30 seconds"},
                   {"ok": False, "error": "Service Unavailable (503)"}, None, "garbage", [1, 2], {}]

        without = self.run_check({key: value for key, value in base.items() if key != "initiatives"})

        for answer in answers:
            with self.subTest(initiatives=answer):
                completed = self.run_check(dict(base, initiatives=answer))

                self.assertEqual((completed.returncode, completed.stdout), (without.returncode, without.stdout))
        self.assertEqual(without.returncode, 0)

    def test_initiatives_not_available_on_the_plan_passes_and_says_initiatives_are_not_proven(self):
        code, out = self.stdout_of("e_initiatives_not_available_on_the_plan_is_ignored")

        self.assertEqual(code, 0)
        self.assertNotIn("stop e", out)
        self.assertIn("not proven: initiatives (only a create proves them)", out)

    def test_the_script_never_asks_for_step_e(self):
        for name, fixture in load_fixtures().items():
            if "answers" in fixture and fixture["expect"]["exit"] == 3:
                with self.subTest(fixture=name):
                    self.assertNotEqual(fixture["expect"]["stdout"], "ask e")
        self.assertEqual(self.stdout_of("ask_f_without_any_initiatives_answer"), (3, "ask f\n"))
        self.assertNotIn("e_ask", " ".join(load_fixtures()))

    def test_a_rate_limited_or_unavailable_initiatives_read_does_not_change_the_next_ask(self):
        for name in ("e_initiatives_rate_limited_is_ignored", "e_initiatives_rate_limit_naming_the_plan_is_ignored",
                     "e_initiatives_service_unavailable_is_ignored"):
            with self.subTest(fixture=name):
                self.assertEqual(self.stdout_of(name), (3, "ask f\n"))

    # ---- step f -----------------------------------------------------------------------------------

    def test_one_missing_status_is_named_in_one_line(self):
        code, out = self.stdout_of("f_one_status_missing")

        self.assertEqual((code, out), (1, 'stop f Team "ENG" has no status "Canceled" that the guild needs.\n'))

    def test_two_missing_statuses_print_one_stop_line_each(self):
        code, out = self.stdout_of("f_two_statuses_missing_one_line_each")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), ['stop f Team "ENG" has no status "Done" that the guild needs.',
                                            'stop f Team "ENG" has no status "Canceled" that the guild needs.'])

    def test_several_missing_statuses_are_all_named_one_line_each(self):
        code, out = self.stdout_of("f_several_statuses_missing_every_one_named")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), [
            'stop f Team "ENG" has no status "%s" that the guild needs.' % name
            for name in ("In Progress", "Done", "Canceled")])

    def test_a_status_is_compared_as_written(self):
        code, out = self.stdout_of("f_status_compared_as_written")

        self.assertEqual((code, out), (1, 'stop f Team "ENG" has no status "Todo" that the guild needs.\n'))

    def test_a_status_renamed_in_the_config_is_the_one_looked_for(self):
        self.assertEqual(self.stdout_of("f_renamed_status_set_in_the_config_passes")[0], 0)

    def test_the_in_review_name_is_never_looked_for_among_the_team_statuses(self):
        self.assertEqual(self.stdout_of("f_renamed_in_review_status_is_not_a_team_status")[0], 0)

    def test_a_failed_status_read_is_one_line_that_names_the_error(self):
        code, out = self.stdout_of("f_read_fails")

        self.assertEqual((code, out), (1, 'stop f Could not read the statuses of team "ENG": boom.'
                                          " Run the check again when `orca linear team states --team ENG` works.\n"))

    # ---- a value from a tool is one line, whatever it holds (ISSUE-193) ---------------------------

    def test_an_error_text_with_a_newline_cannot_print_a_second_line_or_a_fake_pass_line(self):
        answers = json.loads(json.dumps(load_fixtures()["f_read_fails"]["answers"]))
        answers["team_states"]["error"] = "boom\npass team ENG; prefix p; ok\r\n\tmore   text"

        completed = self.run_check(answers)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(len(completed.stdout.splitlines()), 1)
        self.assertTrue(completed.stdout.startswith("stop f "))
        self.assertFalse(any(line.startswith("pass") for line in completed.stdout.splitlines()))
        self.assertIn("boom pass team ENG; prefix p; ok more text.", completed.stdout)

    def test_team_keys_with_a_newline_or_a_tab_are_printed_on_one_line(self):
        answers = json.loads(json.dumps(load_fixtures()["d_team_not_found_lists_existing_teams"]["answers"]))
        answers["orca"]["team_list"]["teams"] = [{"key": "AB\nC", "name": "ABC"}, {"key": "D\tE", "name": "DE"}]

        completed = self.run_check(answers)

        self.assertEqual(completed.returncode, 1)
        self.assertEqual(completed.stdout.splitlines(), [
            'stop d Team "ENG" from .guild/config.yaml was not found in Linear. Teams found: AB C, D E.', self.SKIP_F])

    # ---- step g: Project statuses, In Review and project labels -----------------------------------

    def test_missing_project_statuses_are_named_in_one_line(self):
        code, out = self.stdout_of("g_project_statuses_missing")

        self.assertEqual((code, out), (1, "stop g Linear Projects lack these statuses: Completed, Canceled."
                                          " Add them in the Linear workspace settings.\n"))

    def test_project_statuses_read_and_lacking_in_review_print_the_in_review_message(self):
        code, out = self.stdout_of("g_in_review_missing_when_the_statuses_were_read")

        self.assertEqual((code, out), (1, self.IN_REVIEW % ("In Review", "In Review") + "\n"))

    def test_project_statuses_read_with_in_review_do_not_print_the_in_review_message(self):
        code, out = self.stdout_of("pass_good_board")

        self.assertEqual(code, 0)
        self.assertNotIn("Project status named", out)
        self.assertNotIn("Project status 'In Review'", out)

    def test_two_failures_of_step_g_print_two_stop_lines_missing_statuses_first(self):
        code, out = self.stdout_of("g_project_statuses_and_in_review_missing_print_two_lines")

        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines(), [
            "stop g Linear Projects lack these statuses: Completed, Canceled. Add them in the Linear workspace settings.",
            self.IN_REVIEW % ("In Review", "In Review")])

    def test_the_configured_in_review_name_is_the_name_in_the_message(self):
        code, out = self.stdout_of("g_renamed_in_review_name_is_the_one_in_the_message")

        self.assertEqual(code, 1)
        self.assertEqual(out, self.IN_REVIEW % ("Waiting for review", "Waiting for review") + "\n")
        self.assertNotIn("'In Review'", out)

    def test_a_renamed_in_review_status_that_the_workspace_has_passes(self):
        code, out = self.stdout_of("pass_renamed_project_label_and_renamed_in_review_status")

        self.assertEqual(code, 0)
        self.assertNotIn("Waiting for review", out)

    def test_a_missing_in_review_is_a_stop_even_when_every_label_is_there_or_to_create(self):
        code, out = self.stdout_of("g_in_review_missing_when_a_label_is_to_create")

        self.assertEqual((code, out), (1, self.IN_REVIEW % ("In Review", "In Review") + "\n"))

    # ---- the passing line -------------------------------------------------------------------------

    def test_a_good_board_passes_and_names_the_team_the_prefix_and_the_unproven_points(self):
        completed = self.run_check(load_fixtures()["pass_good_board"]["answers"])

        self.assertEqual(completed.returncode, 0)
        self.assertEqual(completed.stdout.count("\n"), 1, "the check prints exactly one line")
        self.assertEqual(completed.stdout,
                         "pass team ENG; prefix plugin_guild_linear; not proven: initiatives (only a create proves them)\n")

    def test_a_point_that_was_not_read_is_printed_as_not_checked_never_passed(self):
        completed = self.run_check(load_fixtures()["pass_nothing_read_for_step_g_prints_not_checked"]["answers"])

        self.assertEqual(completed.returncode, 0)
        self.assertIn("not checked: project statuses, project labels", completed.stdout)

    def test_project_statuses_null_lists_in_review_as_not_proven_and_the_statuses_as_not_checked(self):
        code, out = self.stdout_of("pass_statuses_null_lists_project_statuses_as_not_checked_and_in_review_unproven")

        self.assertEqual(code, 0)
        self.assertEqual(out, "pass team ENG; prefix plugin_guild_linear;"
                              " not proven: initiatives (only a create proves them);"
                              " not proven: Project status 'In Review' (only the first move into review proves it,"
                              " recipe 4.14); not checked: project statuses\n")

    def test_the_not_proven_line_for_in_review_uses_the_configured_name(self):
        answers = dict(load_fixtures()["pass_nothing_read_for_step_g_prints_not_checked"]["answers"])
        answers["config"] = {"team": "ENG", "status_project_in_review": "Waiting for review"}

        completed = self.run_check(answers)

        self.assertEqual(completed.returncode, 0)
        self.assertIn("not proven: Project status 'Waiting for review' (only the first move into review proves it,"
                      " recipe 4.14)", completed.stdout)
        self.assertNotIn("'In Review'", completed.stdout)

    def test_project_labels_null_is_not_checked_while_the_statuses_were_read(self):
        code, out = self.stdout_of("pass_project_labels_null_with_statuses_read")

        self.assertEqual((code, out), (0, "pass team ENG; prefix plugin_guild_linear;"
                                          " not proven: initiatives (only a create proves them);"
                                          " not checked: project labels\n"))

    def test_the_project_labels_to_create_hold_only_proposed(self):
        code, out = self.stdout_of("pass_project_labels_missing_are_listed_to_create")

        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("; project labels to create: proposed\n"), out)

    def test_a_renamed_project_label_is_the_one_listed_to_create(self):
        code, out = self.stdout_of("pass_renamed_project_label_missing_is_listed_to_create")

        self.assertEqual(code, 0)
        self.assertTrue(out.endswith("; project labels to create: pending\n"), out)

    def test_the_label_of_the_old_human_review_design_is_no_name_and_never_to_create(self):
        answers = dict(load_fixtures()["pass_good_board"]["answers"], project_labels=[])
        answers["config"] = {"team": "ENG", "label_project_for_human_review": "waiting"}

        completed = self.run_check(answers)

        self.assertEqual(completed.returncode, 0)
        self.assertTrue(completed.stdout.endswith("; project labels to create: proposed\n"), completed.stdout)
        self.assertNotIn("waiting", completed.stdout)
        self.assertNotIn("human-review", completed.stdout)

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

    def test_the_in_review_message_is_held_once_in_section_0_6_and_names_the_status_by_its_placeholder(self):
        module = load_script_module()
        section = section_06()

        self.assertEqual(section.count(module.MESSAGES["in_review"]), 1)
        self.assertIn("<status>", module.MESSAGES["in_review"])
        self.assertIn("In Progress group", module.MESSAGES["in_review"])

    def test_the_six_messages_of_the_requirement_are_the_words_of_req_131_criterion_5(self):
        module = load_script_module()

        self.assertEqual(module.MESSAGES["a"], "Orca is not installed: the Linear backend needs the orca command.")
        self.assertEqual(module.MESSAGES["b"], 'Orca is installed but Linear is not connected: "orca linear team list"'
                                              " returned no team. Connect Linear in Orca.")
        self.assertEqual(module.MESSAGES["c"], "The Linear MCP server is not signed in, or no Linear MCP tool is"
                                              " connected. Sign in with /mcp.")
        self.assertEqual(module.MESSAGES["d"], 'Team "<KEY>" from .guild/config.yaml was not found in Linear.'
                                              " Teams found: <teams>.")
        self.assertEqual(module.MESSAGES["e"], "Initiatives are not available in this Linear workspace: goals will"
                                              " be kept as a label instead.")
        self.assertEqual(module.MESSAGES["f"], 'Team "<KEY>" has no status "<name>" that the guild needs.')

    def test_the_project_label_the_script_creates_is_only_proposed(self):
        module = load_script_module()

        self.assertEqual(module.PROJECT_LABEL_KEYS, ("label_project_proposed",))
        self.assertNotIn("label_project_for_human_review", module.DEFAULT_NAMES)
        self.assertEqual(module.DEFAULT_NAMES["status_project_in_review"], "In Review")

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
        self.assertNotIn("list_initiatives", calls, "initiatives are not read at setup: only a create proves them")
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
        reads = ["command -v orca", "orca linear team list --json", "orca linear team states --team ENG --json",
                 "orca linear team labels --team ENG", "orca linear team members", "orca linear project list",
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

        self.assertEqual(sorted(set(imports)), ["json", "sys"])

    def test_no_message_of_the_script_names_a_write_command_or_tool(self):
        module = load_script_module()

        for name, template in module.MESSAGES.items():
            with self.subTest(message=name):
                self.assertEqual(WRITE_WORDS.findall(template), [])

    def test_the_script_has_no_call_that_runs_a_program_or_opens_a_file_or_a_socket(self):
        with open(guard.SETUP_CHECK, encoding="utf-8") as handle:
            source = handle.read()
        code = re.sub(r'"""(.|\n)*?"""', "", source, count=1)

        for word in ("subprocess", "os.system", "popen", "socket", "urllib", "open(", "requests"):
            with self.subTest(word=word):
                self.assertNotIn(word, code)

    def test_no_fixture_answer_makes_the_script_print_a_write_call(self):
        for name, fixture in load_fixtures().items():
            if "answers" not in fixture:
                continue
            with self.subTest(fixture=name):
                completed = subprocess.run([sys.executable, "-I", guard.SETUP_CHECK, "--json", "-"],
                                           input=json.dumps(fixture["answers"]), env=self.child_env(),
                                           capture_output=True, text=True, timeout=30)

                self.assertEqual(WRITE_WORDS.findall(completed.stdout), [])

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
