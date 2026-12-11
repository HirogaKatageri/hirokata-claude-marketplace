"""Unit tests of the harness of PROJ-020: the stub `orca`, its two data files and `linear_mock.py`.

REQ-127 criterion 1 and the REQ-129 edge case "a mocked test passes only because the stub is too lenient":
the stub must refuse what the real Orca would refuse. The stub reads the table of `fixtures/orca-linear-commands.json`
(captured from `orca agent-context --json`, Orca 1.4.267) and the answers of `fixtures/orca-answers.json`.

Nothing here reaches the network or a real Orca: every test runs the stub on a temporary PATH.

Gap a test cannot cover: the answers of the stub are hand-made (each says so in `_shape_source`). Whether a real
Orca prints the same shape is settled by the real run (PROJ-020).
"""
import json
import re
import os
import shutil
import unittest

import linear_mock as mock

guard = mock.guard


class StubCase(guard.GuardedTestCase):
    def make_env(self, **options):
        env = mock.stub_env(**options)
        self.addCleanup(env.close)
        return env


class TestStubRefusesWhatOrcaWouldRefuse(StubCase):
    """The stub is strict: unknown command, unknown flag and a wrong shape all exit 2 (not 0)."""

    def test_unknown_command_exits_two_with_a_clear_message(self):
        env = self.make_env()
        result = env.orca("linear", "frobnicate", "ENG-1", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown command", result.stderr)
        self.assertIn("frobnicate", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_unknown_flag_exits_two_and_names_the_flag(self):
        env = self.make_env()
        result = env.orca("linear", "status", "set", "ENG-1", "--to", "Done", "--wibble", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown flag --wibble", result.stderr)

    def test_a_flag_of_another_command_is_unknown_here(self):
        env = self.make_env()
        # --parent belongs to `create`, not to `save-issue` (which has --parent-id).
        result = env.orca("linear", "save-issue", "ENG-1", "--parent", "ENG-2", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown flag --parent", result.stderr)

    def test_help_of_a_linear_command_is_refused_because_it_is_broken(self):
        env = self.make_env()
        result = env.orca("linear", "team", "list", "--help")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--help", result.stderr)

    def test_a_missing_required_flag_exits_two(self):
        env = self.make_env()
        result = env.orca("linear", "status", "set", "ENG-1", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing required flag --to", result.stderr)

    def test_a_value_flag_with_no_value_exits_two(self):
        env = self.make_env()
        result = env.orca("linear", "team", "states", "--team")
        self.assertEqual(result.returncode, 2)
        self.assertIn("needs a value", result.stderr)

    def test_a_flag_that_is_not_repeatable_twice_exits_two_and_label_may_repeat(self):
        env = self.make_env()
        twice = env.orca("linear", "list-issues", "--team", "ENG", "--team", "ENG", "--json")
        self.assertEqual(twice.returncode, 2)
        self.assertIn("twice", twice.stderr)
        labels = env.orca("linear", "label", "set", "ENG-1", "--label", "a", "--label", "b", "--json")
        self.assertEqual(labels.returncode, 0, labels.stderr)

    def test_a_positional_after_a_flag_and_too_many_positionals_exit_two(self):
        env = self.make_env()
        late = env.orca("linear", "issue", "--json", "ENG-1")
        self.assertEqual(late.returncode, 2)
        self.assertIn("after a flag", late.stderr)
        many = env.orca("linear", "issue", "ENG-1", "ENG-2", "--json")
        self.assertEqual(many.returncode, 2)
        self.assertIn("too many positional", many.stderr)

    def test_one_of_a_group_is_required(self):
        env = self.make_env()
        result = env.orca("linear", "comment", "add", "ENG-1", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("one of --body, --body-file is required", result.stderr)

    def test_a_program_that_is_not_orca_linear_is_refused_except_version(self):
        env = self.make_env()
        self.assertEqual(env.orca("--version").stdout.strip(), "1.4.267")
        other = env.orca("agent-context", "--json")
        self.assertEqual(other.returncode, 2)
        self.assertIn("only `orca linear", other.stderr)

    def test_a_scenario_with_no_answer_for_a_command_is_refused_not_guessed(self):
        env = self.make_env(scenario="not-a-scenario")
        result = env.orca("linear", "team", "list", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unknown scenario", result.stderr)

    def test_every_command_of_the_frozen_table_has_an_answer_in_the_ok_scenario_or_is_a_known_gap(self):
        table = mock.load_fixture("orca-linear-commands.json")
        answers = mock.load_fixture("orca-answers.json")["scenarios"]["ok"]["answers"]
        # Commands the guild never calls and the stub does not answer: the stub refuses them (exit 2),
        # so a recipe that starts to use one fails loudly instead of passing on a made-up answer.
        not_used = {"assignee clear", "assignee set", "attach", "comment delete", "comment edit", "connect",
                    "due-date clear", "due-date set", "estimate clear", "estimate set", "list",
                    "priority clear", "priority set"}
        missing = {c["command"][len("linear "):] for c in table["commands"]} - set(answers) - not_used
        self.assertEqual(missing, set())


class TestStubRecordsCalls(StubCase):
    def test_every_call_is_logged_in_order_with_its_argv(self):
        env = self.make_env()
        first = ["linear", "team", "list", "--json"]
        second = ["linear", "issue", "ENG-1", "--comments", "--json"]
        third = ["linear", "status", "set", "ENG-1", "--to", "In Progress", "--json"]
        for argv in (first, second, third):
            self.assertEqual(env.orca(*argv).returncode, 0)
        self.assertEqual(mock.calls(env), [first, second, third])
        self.assertEqual(env.calls(valid_only=True), [first, second, third])

    def test_a_refused_call_is_logged_but_marked_not_valid(self):
        env = self.make_env()
        env.orca("linear", "team", "list", "--json")
        env.orca("linear", "nonsense")
        self.assertEqual(len(mock.calls(env)), 2)
        self.assertEqual(mock.calls(env, valid_only=True), [["linear", "team", "list", "--json"]])

    def test_a_body_sent_on_standard_input_is_logged(self):
        env = self.make_env()
        result = env.orca("linear", "comment", "add", "ENG-1", "--body-file", "-", "--write-id", "u-1", "--json",
                          input_text="guild:claim developer-svelte 2026-12-10T09:00:00Z\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        line = mock.log_lines(env)[0]
        self.assertIn("guild:claim", line["stdin"])

    def test_the_answer_is_the_canned_json_of_the_scenario(self):
        env = self.make_env()
        result = env.orca("linear", "team", "list", "--json")
        self.assertEqual(json.loads(result.stdout), {"ok": True, "result": {"teams": [{"key": "ENG", "name": "Engineering"}]}})

    def test_the_no_linear_scenario_answers_an_empty_team_list_and_refuses_the_rest(self):
        env = self.make_env(scenario="no-linear")
        teams = json.loads(env.orca("linear", "team", "list", "--json").stdout)
        self.assertEqual(teams["result"]["teams"], [])
        states = env.orca("linear", "team", "states", "--team", "ENG", "--json")
        self.assertEqual(states.returncode, 1)
        self.assertEqual(json.loads(states.stdout)["error"]["code"], "linear_not_connected")

    def test_every_canned_answer_names_where_its_shape_came_from(self):
        answers = mock.load_fixture("orca-answers.json")
        for name, scenario in answers["scenarios"].items():
            for command, answer in scenario["answers"].items():
                self.assertTrue(answer.get("_shape_source"), "%s / %s has no _shape_source" % (name, command))


class TestFailFirstCreate(StubCase):
    CREATE = ["linear", "create", "--team", "ENG", "--project", "p", "--parent", "ENG-10", "--title", "Plan A",
              "--write-id", "u-1", "--json"]

    def test_the_first_create_is_recorded_as_done_but_answers_with_a_timeout(self):
        env = self.make_env(fail_first_create=True)
        result = env.orca(*self.CREATE)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("timed out", result.stderr)
        creates = [argv for argv in mock.calls(env) if argv[:2] == ["linear", "create"]]
        self.assertEqual(len(creates), 1)
        rows = mock.stub_state(env)["created"]
        self.assertEqual([row["title"] for row in rows], ["Plan A"])

    def test_the_lookup_by_parent_finds_the_row_that_the_failed_create_made(self):
        env = self.make_env(fail_first_create=True)
        env.orca(*self.CREATE)
        found = json.loads(env.orca("linear", "list-issues", "--parent-id", "ENG-10", "--limit", "100", "--json").stdout)
        titles = [row["title"] for row in found["result"]["issues"]]
        self.assertEqual(titles, ["Plan A"])
        other = json.loads(env.orca("linear", "list-issues", "--parent-id", "ENG-99", "--json").stdout)
        self.assertEqual(other["result"]["issues"], [])

    def test_only_the_first_create_fails_and_a_second_one_makes_a_second_row(self):
        env = self.make_env(fail_first_create=True)
        env.orca(*self.CREATE)
        second = env.orca(*self.CREATE)
        self.assertEqual(second.returncode, 0)
        self.assertEqual(len(mock.stub_state(env)["created"]), 2)
        creates = [argv for argv in mock.calls(env) if argv[:2] == ["linear", "create"]]
        self.assertEqual(len(creates), 2)

    def test_without_the_mode_a_create_never_fails(self):
        env = self.make_env()
        self.assertEqual(env.orca(*self.CREATE).returncode, 0)


class TestGuardAndHelpers(StubCase):
    def test_orca_under_stub_env_resolves_to_the_stub(self):
        env = self.make_env()
        found = shutil.which("orca", path=env.env["PATH"])
        self.assertEqual(os.path.realpath(found), os.path.realpath(mock.STUB))
        mock.assert_real_orca_not_reached(env)

    def test_with_the_stub_removed_from_path_the_guard_fails_the_test(self):
        env = self.make_env(with_stub=False)
        with self.assertRaises(AssertionError) as caught:
            mock.assert_real_orca_not_reached(env)
        self.assertIn("not on the stub PATH", str(caught.exception))

    def test_with_another_orca_first_on_path_the_guard_fails_the_test(self):
        env = self.make_env(with_stub=False)
        fake = os.path.join(env.bin, "orca")
        with open(fake, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\nexit 0\n")
        os.chmod(fake, 0o755)
        with self.assertRaises(AssertionError) as caught:
            mock.assert_real_orca_not_reached(env)
        self.assertIn("is not the stub", str(caught.exception))

    def test_the_real_orca_is_not_on_the_stub_path(self):
        # The stub PATH is the stub folder plus /usr/bin:/bin: a real Orca in the user's home is not there.
        env = self.make_env()
        for folder in env.env["PATH"].split(os.pathsep)[1:]:
            self.assertFalse(os.path.exists(os.path.join(folder, "orca")), folder)

    def test_a_canned_mcp_answer_loads_and_the_counter_counts_it(self):
        before = len(mock.MCP_OPENED)
        answer = mock.mcp("list_teams", "ok")
        self.assertEqual(answer["teams"][0]["key"], "ENG")
        self.assertEqual(mock.MCP_OPENED[before:], ["list_teams.ok.json"])
        self.assertTrue(mock.mcp("not-signed-in")["isError"])

    def test_every_canned_mcp_file_has_an_answer_and_a_shape_source_that_says_unconfirmed(self):
        folder = os.path.join(mock.FIXTURES, "mcp")
        names = sorted(os.listdir(folder))
        self.assertTrue(names)
        for name in names:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                data = json.load(handle)
            self.assertIn("answer", data, name)
            self.assertIn("UNCONFIRMED", data["_shape_source"], name)
            # no real id: a uuid in a canned answer must be a made-up one
            for found in re.findall(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", json.dumps(data)):
                self.assertIn("-0000-4000-8000-", found, name)

    def test_fenced_blocks_of_a_section_keep_to_that_section(self):
        blocks = mock.fenced_blocks(mock.PAGE, "4.9")
        self.assertTrue(blocks)
        self.assertTrue(all("claim" in b.text.lower() or "orca" in b.text or b.lang for b in blocks))
        first_section = mock.fenced_blocks(mock.PAGE, "0.1")[0]
        self.assertEqual(first_section.lang, "bash")
        self.assertIn("backend=local", first_section.text)
        # A `#` comment inside a shell block is not a heading: the 0.1 section still holds its yaml example.
        self.assertTrue(any(b.lang == "yaml" for b in mock.fenced_blocks(mock.PAGE, "0.1")))
        self.assertTrue(len(mock.fenced_blocks(mock.PAGE)) > len(blocks))

    def test_orca_calls_read_the_heredoc_body_and_split_the_words(self):
        blocks = mock.fenced_blocks(mock.PAGE, "4.9")
        claim = [call for b in blocks for call in mock.orca_calls(b)
                 if call.argv[:3] == ["linear", "comment", "add"]][0]
        self.assertIn("--body-file", claim.argv)
        self.assertTrue(claim.body.startswith("guild:claim"))

    def test_fill_replaces_known_placeholders_and_refuses_unknown_ones(self):
        self.assertEqual(mock.fill("<PLAN>"), "ENG-11")
        with self.assertRaises(mock.UnknownPlaceholder):
            mock.fill("<made-up-name>")


class TestNoNetworkLibrary(unittest.TestCase):
    """The harness files read files and run a local stub only."""

    def test_no_harness_file_imports_a_network_library(self):
        banned = tuple("import " + name for name in ("sock" + "et", "url" + "lib", "req" + "uests", "http")) + ("http." + "client",)
        paths = [os.path.join(mock.LINEAR_DIR, "tests", "linear_mock.py"), mock.STUB, os.path.abspath(__file__)]
        for path in paths:
            with open(path, encoding="utf-8") as handle:
                lines = [line for line in handle if line.lstrip().startswith(("import ", "from "))]
            for line in lines:
                for word in banned:
                    self.assertNotIn(word, line, path)


if __name__ == "__main__":
    unittest.main()
