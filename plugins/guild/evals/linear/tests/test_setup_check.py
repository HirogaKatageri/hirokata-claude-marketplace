"""Mocked tests of the Linear setup path: the config reader, the setup check and the other backends.

REQ-127 criteria 2, 3 and 4. The tests play the session of `references/linear.md` section 0.6 in code:

    1. read `.guild/config.yaml` with the reader block of 0.1 (the real block, run with bash in a scratch folder);
    2. on `backend: linear` only, run `linear-setup-check.py` (the real script), make each read it asks for
       (`ask a`, `ask b`, ...) through the STUB `orca` and the canned MCP answers of `fixtures/mcp/`, add the
       answer, run the script again, until it prints `stop` or `pass`;
    3. assert on what the real script prints.

So the script, the reader block and the messages are the plugin's own; only Orca and the MCP server are mocked.
The messages asserted here are the words of REQ-131 criterion 5 written out again in this file, so that a message
changed in the script alone fails here.

Known gaps (a mock cannot cover them): the real answers of Orca and of the Linear MCP server. The shapes come from
`fixtures/orca-answers.json` and `fixtures/mcp/`, each marked `_shape_source`; the MCP ones follow the
real run of 2026-12-10 and the Orca ones are hand-made (Orca had no Linear). The Project status `In Review` was seen
on 2026-12-10, but setup cannot read the Project statuses, so case (g) tests only that the message is the one
place's words and that nothing is written.

Mutation check by hand: copy `linear-setup-check.py` to a scratch folder, change one message in the copy, and run
this file with `LINEAR_TEST_SCRIPT=<copy>`: the case of that message must fail.
"""
import importlib.util
import json
import os
import re
import sys
import tempfile
import shutil
import unittest

import linear_mock as mock

guard = mock.guard

CONFIG_DIR = os.path.join(mock.FIXTURES, "config")
PREFIX = mock.load_fixture("mcp-linear-tools.json")["prefixes"]["plugin"]

# The words of REQ-131 criterion 5 (and the in_review message of the owner's decision), written out again.
MSG = {
    "a": "Orca is not installed: the Linear backend needs the orca command.",
    "b": 'Orca is installed but Linear is not connected: "orca linear team list" returned no team. Connect Linear in Orca.',
    "c": "The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp.",
    "d": 'Team "<KEY>" from .guild/config.yaml was not found in Linear. Teams found: <teams>.',
    "e": "Initiatives are not available in this Linear workspace: goals will be kept as a label instead.",
    "f": 'Team "<KEY>" has no status "<name>" that the guild needs.',
    "in_review": "The workspace has no Project status named 'In Review'. Add it in Linear: Settings, Projects, "
                 "Project statuses, add 'In Review' in the In Progress group. Then run again.",
}
SKIP_B = 'skip b Skipped: "orca linear team list" needs the orca command, which was not found.'
SKIP_D = ("skip d Skipped: the team check needs the team list of Orca and of the Linear MCP server, "
          "and a check before it failed.")
SKIP_F = "skip f Skipped: the status check needs the team, and the team was not confirmed."
STANDARD_PROJECT_STATUSES = ["Backlog", "Planned", "In Progress", "Completed", "Canceled"]

# `orca linear` commands that write. None may be logged by a setup path.
WRITE_COMMANDS = {"create", "save-issue", "comment", "status", "label", "relation", "priority", "attach",
                  "assignee", "due-date", "estimate"}


def read_block_01():
    blocks = mock.fenced_blocks(mock.PAGE, "0.1")
    assert blocks and blocks[0].lang == "bash", "the first block under 0.1 must be the bash reader"
    return blocks[0].text


class Reading:
    def __init__(self, completed):
        self.exit = completed.returncode
        self.stdout = completed.stdout
        self.stderr = completed.stderr
        found = re.search(r"^RESULT backend=(.*?) team=(.*)$", completed.stdout, re.MULTILINE)
        self.backend = found.group(1) if found else None
        self.team = found.group(2) if found else None


class Session:
    """The session of linear.md 0.6, played by the test. Every read goes to the stub or to a canned file."""

    def __init__(self, test, env, config_fixture, mcp_teams="ok", project_labels=True, extra_answers=None):
        self.test = test
        self.env = env
        self.config_fixture = config_fixture
        self.mcp_teams = mcp_teams
        self.project_labels = project_labels
        self.extra_answers = extra_answers or {}
        self.script_runs = 0
        self.asked = []
        self.mcp_calls = []                      # the MCP tools the session called, in order
        self.reading = None

    def read_config(self):
        scratch = tempfile.mkdtemp(prefix="linear-config-")
        self.test.addCleanup(shutil.rmtree, scratch, True)
        os.mkdir(os.path.join(scratch, ".guild"))
        shutil.copy(os.path.join(CONFIG_DIR, self.config_fixture), os.path.join(scratch, ".guild", "config.yaml"))
        script = read_block_01() + "\nprintf 'RESULT backend=%s team=%s\\n' \"$backend\" \"$team\"\n"
        self.reading = Reading(self.env.run(["bash", "-c", script], cwd=scratch))
        return self.reading

    def script(self, answers):
        self.script_runs += 1
        done = self.env.run([sys.executable, "-I", mock.SETUP_CHECK, "--json", "-"], input_text=json.dumps(answers))
        return done.returncode, done.stdout.rstrip("\n"), done.stderr

    def team_list_of_orca(self):
        done = self.env.orca("linear", "team", "list", "--json")
        try:
            answer = json.loads(done.stdout)
        except ValueError:
            return {"ok": False, "error": done.stderr.strip() or "no answer"}
        if done.returncode != 0 or not answer.get("ok"):
            return {"ok": False, "error": answer.get("error", {}).get("message", "failed")}
        return {"ok": True, "teams": answer["result"]["teams"]}

    def team_list_of_mcp(self):
        self.mcp_calls.append("list_teams")
        if self.mcp_teams == "not-signed-in":
            answer = mock.mcp("not-signed-in")
            return {"ok": False, "error": answer["text"]}
        return {"ok": True, "teams": mock.mcp("list_teams", self.mcp_teams)["teams"]}

    def gather(self, step, answers):
        if step == "a":
            found = self.env.run(["sh", "-c", "command -v orca"]).returncode == 0
            answers["orca"] = {"found": found}
        elif step == "b":
            answers["orca"]["team_list"] = self.team_list_of_orca()
        elif step == "c":
            answers["mcp"] = {"prefixes": {PREFIX: {"team_list": self.team_list_of_mcp()}}}
        elif step == "f":
            done = self.env.orca("linear", "team", "states", "--team", self.reading.team, "--json")
            answer = json.loads(done.stdout) if done.stdout else {}
            if done.returncode != 0 or not answer.get("ok"):
                answers["team_states"] = {"ok": False, "error": answer.get("error", {}).get("message", "failed")}
            else:
                answers["team_states"] = [state["name"] for state in answer["result"]["states"]]
        elif step == "g":
            answers["project_statuses"] = None          # no tool reads the Project statuses (0.6, step g)
            if self.project_labels:
                self.mcp_calls.append("list_project_labels")
                answers["project_labels"] = [row["name"] for row in mock.mcp("list_project_labels", "ok")["labels"]]
            else:
                answers["project_labels"] = None
        else:
            self.test.fail("the script asked for a step this test does not know: " + step)
        answers.update(self.extra_answers.get(step, {}))

    def run(self):
        """The whole setup path. Returns (exit, stdout), or None when the backend is not linear."""
        reading = self.read_config()
        if reading.exit != 0 or reading.backend != "linear":
            return None
        answers = {"config": {"team": reading.team}}
        for _ in range(12):
            code, out, err = self.script(answers)
            if code != 3:
                self.final = (code, out, err)
                return code, out
            step = out.split()[1]
            self.asked.append(step)
            self.gather(step, answers)
        self.test.fail("the setup path did not end: asked " + " ".join(self.asked))


class SetupCase(guard.GuardedTestCase):
    def make_env(self, **options):
        env = mock.stub_env(**options)
        self.addCleanup(env.close)
        return env

    def session(self, env, config="linear-good.yaml", **options):
        return Session(self, env, config, **options)

    def assertNoWrite(self, env, session):
        for argv in mock.calls(env):
            self.assertNotIn(argv[1], WRITE_COMMANDS, "the setup path wrote with orca: %r" % argv)
        saves = [name for name in session.mcp_calls if name.startswith(("save_", "create_"))]
        self.assertEqual(saves, [], "the setup path wrote with an MCP tool")


# ----- criterion 3: the config reader ---------------------------------------------------------------

class TestConfigReader(SetupCase):
    def read(self, fixture):
        env = self.make_env()
        reading = Session(self, env, fixture).read_config()
        mock.assert_real_orca_not_reached(env)
        self.assertEqual(mock.calls(env), [], "the reader must not call orca")
        return reading

    def test_a_linear_block_with_no_backend_line_is_a_stop_that_asks_which_backend(self):
        reading = self.read("linear-no-backend.yaml")
        self.assertNotEqual(reading.exit, 0)
        self.assertIn("STOP: .guild/config.yaml has a linear: block but no backend: line. "
                      "Which backend does this board use?", reading.stdout)
        self.assertIsNone(reading.backend)

    def test_an_unknown_backend_word_is_a_stop_that_names_the_word(self):
        reading = self.read("unknown-backend.yaml")
        self.assertNotEqual(reading.exit, 0)
        self.assertIn("STOP: backend is 'cloud', not local, kumiai or linear", reading.stdout)

    def test_backend_linear_with_no_team_is_a_stop_that_says_to_fix_the_config(self):
        reading = self.read("linear-no-team.yaml")
        self.assertNotEqual(reading.exit, 0)
        self.assertIn("STOP: linear.team in .guild/config.yaml is empty or has more than one word: "
                      "fix .guild/config.yaml", reading.stdout)

    def test_a_good_linear_config_exits_zero_and_gives_the_team_ima(self):
        reading = self.read("linear-good.yaml")
        self.assertEqual(reading.exit, 0, reading.stdout + reading.stderr)
        self.assertEqual((reading.backend, reading.team), ("linear", "ENG"))
        self.assertNotIn("STOP", reading.stdout)


# ----- criterion 2: the setup check names exactly the missing part -----------------------------------

class TestSetupCheckNamesTheMissingPart(SetupCase):
    def go(self, scenario="ok", with_stub=True, **options):
        env = self.make_env(scenario=scenario, with_stub=with_stub)
        session = self.session(env, **options)
        result = session.run()
        self.assertIsNotNone(result, "the good config must reach the setup check")
        if with_stub:
            mock.assert_real_orca_not_reached(env)
        else:
            self.assertIsNone(shutil.which("orca", path=env.env["PATH"]), "the PATH of case (a) must have no orca")
        self.assertNoWrite(env, session)
        return env, session, result

    def test_a_orca_is_not_on_the_path(self):
        env, session, (code, out) = self.go(with_stub=False)
        self.assertEqual(code, 1)
        self.assertEqual(out.split("\n"), ["stop a " + MSG["a"], SKIP_B, SKIP_D, SKIP_F])
        self.assertEqual(mock.calls(env), [], "with no orca there is no orca call")
        self.assertEqual(session.asked, ["a", "c"], "b needs orca, c does not")

    def test_b_orca_is_installed_but_linear_is_not_connected(self):
        env, session, (code, out) = self.go(scenario="no-linear")
        self.assertEqual(code, 1)
        self.assertEqual(out.split("\n"), ["stop b " + MSG["b"], SKIP_D, SKIP_F])
        self.assertEqual(mock.calls(env), [["linear", "team", "list", "--json"]])

    def test_c_the_linear_mcp_server_is_not_signed_in(self):
        env, session, (code, out) = self.go(mcp_teams="not-signed-in")
        self.assertEqual(code, 1)
        self.assertEqual(out.split("\n"), ["stop c " + MSG["c"] + " Prefixes tried: %s." % PREFIX, SKIP_D, SKIP_F])

    def test_d_the_configured_team_is_not_in_the_team_lists(self):
        env, session, (code, out) = self.go(scenario="team-missing", mcp_teams="no-eng")
        self.assertEqual(code, 1)
        self.assertEqual(out.split("\n"), ['stop d Team "ENG" from .guild/config.yaml was not found in Linear. '
                                           "Teams found: ZZZ.", SKIP_F])

    def test_d_orca_and_mcp_that_disagree_name_the_two_accounts_not_a_missing_team(self):
        env, session, (code, out) = self.go(scenario="ok", mcp_teams="no-eng")
        self.assertEqual(code, 1)
        lines = out.split("\n")
        self.assertEqual(len(lines), 2, out)
        self.assertTrue(lines[0].startswith('stop d Team "ENG" is in the Orca team list but not in the Linear MCP '
                                            "team list"), out)
        self.assertEqual(lines[1], SKIP_F)

    def test_e_a_refused_initiative_is_not_a_setup_stop_and_is_said_once_by_the_first_create(self):
        # Setup never reads the Initiatives (only a create proves them). A refusal of the create is said as
        # message e and is not a stop: the setup check on the same board still passes.
        refusal = mock.mcp("save_initiative", "refused")
        self.assertTrue(refusal["isError"])
        self.assertIn("not available", refusal["text"])
        env, session, (code, out) = self.go(extra_answers={"f": {"initiatives": {"ok": False, "error": refusal["text"]}}})
        self.assertEqual(code, 0, out)
        self.assertTrue(out.startswith("pass team ENG; prefix %s; not proven: initiatives" % PREFIX), out)
        self.assertNotIn("stop", out)
        self.assertNotIn(MSG["e"], out, "the script does not say message e: only the first create does")
        self.assertNotIn("list_initiatives", session.mcp_calls)
        self.assertNotIn("save_initiative", session.mcp_calls)
        # The first-create recipe (4.1) is the one place that says it.
        self.assertIn(MSG["e"], mock.section_text(mock.PAGE, "4.1"))

    def test_f_a_missing_team_status_is_named(self):
        env, session, (code, out) = self.go(scenario="missing-status")
        self.assertEqual(code, 1)
        self.assertEqual(out, 'stop f Team "ENG" has no status "Canceled" that the guild needs.')
        self.assertEqual(mock.calls(env), [["linear", "team", "list", "--json"],
                                           ["linear", "team", "states", "--team", "ENG", "--json"]])

    def test_g_a_refused_in_review_write_gives_the_in_review_message_and_writes_nothing_more(self):
        # The first write that sets the Project status In Review is refused by the (canned) MCP server. The
        # session then says the in_review message, which only the script's MESSAGES hold, so it asks the script.
        env = self.make_env()
        session = self.session(env, project_labels=False)
        code, out = session.run()
        self.assertEqual(code, 0, out)                       # setup passes: it cannot read the Project statuses
        self.assertIn("not proven: Project status 'In Review'", out)
        refusal = mock.mcp("save_project", "refused-in-review")
        session.mcp_calls.append("save_project (refused)")
        self.assertTrue(refusal["isError"])
        answers = {"config": {"team": "ENG"},
                   "orca": {"found": True, "team_list": session.team_list_of_orca()},
                   "mcp": {"prefixes": {PREFIX: {"team_list": session.team_list_of_mcp()}}},
                   "team_states": ["Backlog", "Todo", "In Progress", "Done", "Canceled"],
                   "project_statuses": STANDARD_PROJECT_STATUSES, "project_labels": []}
        code, out, _ = session.script(answers)
        self.assertEqual(code, 1)
        self.assertEqual(out, "stop g " + MSG["in_review"])
        # Nothing is written: no write command reached the stub, and the only MCP write is the refused one.
        for argv in mock.calls(env):
            self.assertNotIn(argv[1], WRITE_COMMANDS)
        self.assertEqual([c for c in session.mcp_calls if c.startswith(("save_", "create_"))],
                         ["save_project (refused)"])
        mock.assert_real_orca_not_reached(env)

    def test_g_the_renamed_in_review_status_is_the_name_in_the_message(self):
        env = self.make_env()
        session = self.session(env)
        session.read_config()
        answers = {"config": {"team": "ENG", "status_project_in_review": "Waiting"},
                   "orca": {"found": True, "team_list": session.team_list_of_orca()},
                   "mcp": {"prefixes": {PREFIX: {"team_list": session.team_list_of_mcp()}}},
                   "team_states": ["Backlog", "Todo", "In Progress", "Done", "Canceled"],
                   "project_statuses": STANDARD_PROJECT_STATUSES, "project_labels": []}
        code, out, _ = session.script(answers)
        self.assertEqual(code, 1)
        self.assertEqual(out, "stop g " + MSG["in_review"].replace("'In Review'", "'Waiting'"))
        mock.assert_real_orca_not_reached(env)

    def test_h_everything_present_prints_no_missing_part(self):
        env, session, (code, out) = self.go()
        self.assertEqual(code, 0, out)
        self.assertEqual(session.asked, ["a", "b", "c", "f", "g"])
        self.assertNotRegex(out, r"(?m)^(stop|skip) ")
        self.assertTrue(out.startswith("pass team ENG; prefix %s;" % PREFIX), out)
        self.assertIn("not proven: initiatives (only a create proves them)", out)
        self.assertIn("not proven: Project status 'In Review'", out)
        self.assertNotIn("project labels to create", out)
        self.assertEqual(mock.calls(env), [["linear", "team", "list", "--json"],
                                           ["linear", "team", "states", "--team", "ENG", "--json"]])

    def test_h_a_missing_project_label_is_not_a_stop_it_is_to_create(self):
        env = self.make_env()
        session = self.session(env, project_labels=False)
        code, out = session.run()
        self.assertEqual(code, 0, out)
        self.assertIn("not checked: project statuses, project labels", out)


# ----- criterion 4: the other backends run no Linear check -------------------------------------------

class TestOtherBackendsAreUntouched(SetupCase):
    def check_untouched(self, fixture, backend):
        env = self.make_env()
        opened_before = len(mock.MCP_OPENED)
        session = self.session(env, config=fixture)
        result = session.run()
        self.assertIsNone(result, "on backend %s no Linear check may run" % backend)
        self.assertEqual(session.reading.backend, backend)
        self.assertEqual(session.script_runs, 0, "the setup script must not run on backend " + backend)
        self.assertEqual(mock.calls(env), [], "zero orca calls on backend " + backend)
        self.assertEqual(mock.MCP_OPENED[opened_before:], [], "no canned MCP file may be opened")
        self.assertEqual(session.mcp_calls, [])
        mock.assert_real_orca_not_reached(env)
        return session

    def test_backend_local_makes_no_orca_call_and_opens_no_mcp_answer(self):
        self.check_untouched("local.yaml", "local")

    def test_backend_kumiai_makes_no_orca_call_and_opens_no_mcp_answer(self):
        self.check_untouched("kumiai.yaml", "kumiai")

    def test_the_page_says_the_check_runs_only_on_backend_linear(self):
        text = mock.section_text(mock.PAGE, "0.6")
        self.assertIn("It runs only on `backend: linear`.", text)
        self.assertIn("no `orca` command or\n  Linear tool is called for it", text)


# ----- the messages: where they are held, and where they are only pointed at -------------------------

def load_setup_script():
    spec = importlib.util.spec_from_file_location("linear_setup_check_under_test", mock.SETUP_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestMessagesAreHeldWordForWord(SetupCase):
    """REQ-131: the exact words live in three files; the others point at them and do not copy them.

    The plan of this test says "the four files": linear.md, board-linear.md, check-in SKILL.md, shift SKILL.md.
    REQ-131 and the design notes say only check-in Step 1.1 (now `references/setup.md`), `linear-setup-check.py` and
    `linear.md` 0.6 carry the words, and `board-linear.md` and `shift/SKILL.md` point at them. This test follows the
    requirement: the three carriers are checked word for word, the two others are checked to point and not to copy."""

    CARRIERS = {
        "linear.md 0.6": lambda: mock.section_text(mock.PAGE, "0.6"),
        "skills/check-in/references/setup.md": lambda: mock.read(os.path.join(mock.SKILLS, "check-in", "references",
                                                                              "setup.md")),
    }
    POINTERS = {
        "skills/check-in/references/board-linear.md": os.path.join(mock.SKILLS, "check-in", "references", "board-linear.md"),
        "skills/shift/SKILL.md": os.path.join(mock.SKILLS, "shift", "SKILL.md"),
    }

    def test_the_script_holds_every_message_word_for_word(self):
        messages = load_setup_script().MESSAGES
        for key in ("a", "b", "c", "d", "e", "f"):
            self.assertEqual(messages[key], MSG[key], "message %s of linear-setup-check.py" % key)
        self.assertEqual(messages["in_review"].replace("<status>", "In Review"), MSG["in_review"])

    def test_each_carrier_holds_each_message_word_for_word_and_the_lacking_file_is_listed(self):
        messages = load_setup_script().MESSAGES
        lacking = []
        for key in ("a", "b", "c", "d", "e", "f"):
            for name, getter in self.CARRIERS.items():
                if messages[key] not in getter():
                    lacking.append("%s lacks message %s" % (name, key))
        self.assertEqual(lacking, [], "a message differs between the files that carry it")

    def test_the_in_review_message_is_held_in_linear_md_0_6_check_in_step_1_1_and_the_script(self):
        script = load_setup_script().MESSAGES["in_review"]
        self.assertEqual(script, MSG["in_review"].replace("'In Review'", "'<status>'"))
        # linear.md 0.6 quotes the <status> form; check-in Step 1.1 (setup.md) and recipe 4.14 show the default name.
        self.assertIn(script, self.CARRIERS["linear.md 0.6"]())
        self.assertIn(MSG["in_review"], self.CARRIERS["skills/check-in/references/setup.md"]())
        self.assertIn(MSG["in_review"], mock.section_text(mock.PAGE, "4.14"))

    def test_the_pointer_pages_point_at_the_carriers_and_do_not_copy_the_words(self):
        messages = load_setup_script().MESSAGES
        copies = []
        for name, path in self.POINTERS.items():
            text = mock.read(path)
            for key in ("a", "b", "c", "d", "e", "f"):
                if messages[key] in text:
                    copies.append("%s copies message %s" % (name, key))
            if MSG["in_review"] in text or messages["in_review"] in text:
                copies.append("%s copies the in_review message" % name)
            self.assertIn("Step 1.1", text, name + " must point at Step 1.1 of the check-in skill")
        self.assertEqual(copies, [])
        self.assertIn("0.6", mock.read(self.POINTERS["skills/check-in/references/board-linear.md"]))

    def test_the_carriers_say_the_first_five_are_stops_and_the_sixth_is_not(self):
        text = self.CARRIERS["skills/check-in/references/setup.md"]()
        self.assertIn("The first five are stops. The sixth is not a stop", text)


if __name__ == "__main__":
    unittest.main()
