"""Mocked tests of the recipes of `references/linear.md`: call shapes, call order and the retry after a lost response.

REQ-127 criteria 6, 7, 8 and 9 and their edge cases. Everything is read from the fenced blocks of the page: prose is
never guessed. Orca calls run through the STUB `orca` (strict: an unknown command or flag exits 2), MCP calls are
recorded by `Recorder` and never leave the process. No network, no Linear, no real Orca.

    criteria 6, 7   every fenced `orca linear` call, with its placeholders replaced by the fixed fake keys of
                    `linear_mock.FAKE` (an unknown placeholder fails), is checked against the frozen table
                    `fixtures/orca-linear-commands.json` (command, flags, repeats, argument order) and run through the
                    stub; every fenced MCP call is checked against `fixtures/mcp-linear-tools.json` (tool and each
                    parameter name). A call that exists only in prose is `not checkable`: the list of them must equal
                    `fixtures/recipes/not-checkable.json`, so a new prose-only call is noticed.
    criterion 8     for claim, log, finish, create plan, approve, cancel and close issue: the fenced calls of the
                    recipe, in order, equal `fixtures/recipes/<recipe>.expected.json`; the calls of the main path are
                    replayed (orca through the stub, MCP through the recorder) and the stub sees them in that order.
    criterion 9     the create recipe with ORCA_STUB_FAIL_FIRST_CREATE=1: the lookup by parent (or project) and exact
                    title comes before any second create, and the stub holds exactly one create.

Gaps a mock cannot cover: the parameter names of the MCP tools and the answers of Orca and Linear are UNCONFIRMED
until the real run (PROJ-020). A test here proves the page is consistent with the frozen tables and with itself, not
that Linear accepts the call.

Mutation check by hand: change one flag in a scratch copy of `linear.md` and run with `LINEAR_TEST_PAGE=<copy>`: the
shape test fails; swap two calls of a recipe and the order test fails.
"""
import json
import os
import re
import unittest

import linear_mock as mock

guard = mock.guard

TABLE = mock.load_fixture("orca-linear-commands.json")
MCP_TABLE = mock.load_fixture("mcp-linear-tools.json")
COMMANDS = {c["command"] for c in TABLE["commands"]}
BOARD_LINEAR = os.path.join(mock.SKILLS, "check-in", "references", "board-linear.md")
RECIPE_DIR = os.path.join(mock.FIXTURES, "recipes")

DROPPED_FLAGS = {"--json": 0, "--write-id": 1, "--limit": 1, "--body-file": 1}      # flag -> words it takes


# ----- reading calls ---------------------------------------------------------------------------------

def command_of(argv):
    """The command name of a `linear ...` argv, as the frozen table spells it."""
    for width in (3, 2):
        name = " ".join(argv[:width])
        if name in COMMANDS:
            return name
    return " ".join(argv[:2])


def check_mcp_call(tool, params):
    """The problem of one MCP call against the table of tools, or None."""
    entry = MCP_TABLE["tools"].get(tool)
    if entry is None:
        return "unknown MCP tool %s" % tool
    for name in params:
        if name not in entry["params"]:
            return "unknown parameter %s of %s" % (name, tool)
    return None


def signature_of_orca(call):
    words = []
    index = 0
    while index < len(call.argv):
        word = call.argv[index]
        if word in DROPPED_FLAGS:
            index += 1 + DROPPED_FLAGS[word]
            continue
        words.append(word)
        index += 1
    text = "orca " + " ".join(words)
    if call.body and call.body.startswith("guild:"):
        text += " [%s]" % call.body.split()[0][len("guild:"):]
    return text


def signature_of_mcp(call):
    text = "mcp %s {%s}" % (call.tool, ",".join(call.params))
    body = call.params.get("body")
    if isinstance(body, str) and body.startswith("guild:"):
        text += " [%s]" % body.split()[0][len("guild:"):]
    return text


def calls_of_blocks(blocks):
    """(kind, call, signature) for every fenced call of the blocks, in order."""
    found = []
    for block in blocks:
        for call in mock.orca_calls(block):
            found.append(("orca", call, signature_of_orca(call)))
        for call in mock.mcp_calls(block):
            found.append(("mcp", call, signature_of_mcp(call)))
    return sorted(found, key=lambda item: item[1].line)


# recipe -> (section, headings of the part of the section that is the recipe, or None for the whole section)
RECIPES = {
    "claim": ("4.9", ("Reads", "The claim")),
    "log": ("4.9", ("Log",)),
    "finish": ("4.9", ("Finish",)),
    "create-plan": ("4.8", None),
    "approve": ("4.4", None),
    "cancel": ("4.24", None),
    "close-issue": ("4.12", ("Drop an issue with a reason",)),
}


def recipe_blocks(name, page=None):
    section, headings = RECIPES[name]
    blocks = mock.fenced_blocks(page or mock.PAGE, section)
    if headings:
        blocks = [b for b in blocks if any(b.heading.startswith(h) for h in headings)]
    return blocks


def expected(name):
    with open(os.path.join(RECIPE_DIR, name + ".expected.json"), encoding="utf-8") as handle:
        return json.load(handle)["steps"]


class Recorder:
    """The MCP server of these tests: it records the call in order, checks it against the table and returns a
    canned answer when one exists. It never leaves the process."""

    CANNED = {"get_project": "ok", "save_project": "ok", "save_comment": "ok", "save_initiative": "ok",
              "create_issue_label": "ok"}

    def __init__(self, test):
        self.test = test
        self.log = []

    def call(self, tool, params):
        problem = check_mcp_call(tool, params)
        self.test.assertIsNone(problem, problem)
        self.log.append((tool, sorted(params)))
        if tool in self.CANNED:
            return mock.mcp(tool, self.CANNED[tool])
        return None


class RecipeCase(guard.GuardedTestCase):
    def make_env(self, **options):
        env = mock.stub_env(**options)
        self.addCleanup(env.close)
        return env


# ----- criteria 6 and 7: the call shapes -------------------------------------------------------------

class TestCallShapes(RecipeCase):
    def all_calls(self, path=None):
        blocks = mock.fenced_blocks(path or mock.PAGE)
        return calls_of_blocks(blocks)

    def test_the_page_has_the_calls_the_tests_expect_to_find(self):
        calls = self.all_calls()
        self.assertGreater(len([c for c in calls if c[0] == "orca"]), 50)
        self.assertGreater(len([c for c in calls if c[0] == "mcp"]), 60)

    def test_every_fenced_orca_call_matches_the_frozen_table(self):
        problems = []
        for kind, call, signature in self.all_calls():
            if kind != "orca":
                continue
            try:
                argv = mock.filled_orca(call)
            except mock.UnknownPlaceholder as error:
                problems.append("line %d: %s" % (call.line, error))
                continue
            problem = mock.check_orca_shape(argv)
            if problem:
                problems.append("line %d: %s: %s" % (call.line, problem, " ".join(call.argv)))
        self.assertEqual(problems, [])

    def test_every_fenced_orca_call_is_accepted_by_the_strict_stub_in_the_same_way(self):
        # The stub and `check_orca_shape` are two separate readings of the same table. They must agree.
        env = self.make_env()
        refused = []
        for kind, call, signature in self.all_calls():
            if kind != "orca":
                continue
            result = env.orca(*mock.filled_orca(call), input_text=call.body or "")
            if result.returncode != 0:
                refused.append("line %d: exit %d: %s" % (call.line, result.returncode, result.stderr.strip()))
        self.assertEqual(refused, [])
        mock.assert_real_orca_not_reached(env)

    def test_every_fenced_mcp_call_has_a_known_tool_and_known_parameters(self):
        problems = []
        for path in (mock.PAGE, BOARD_LINEAR):
            for kind, call, signature in self.all_calls(path):
                if kind != "mcp":
                    continue
                problem = check_mcp_call(call.tool, call.params)
                if problem:
                    problems.append("%s:%d: %s" % (os.path.basename(path), call.line, problem))
        self.assertEqual(problems, [])

    def test_a_placeholder_that_is_not_in_the_fixed_table_fails(self):
        with self.assertRaises(mock.UnknownPlaceholder):
            mock.fill("<made-up-key>")
        self.assertEqual(mock.fill("<PLAN>"), mock.FAKE["PLAN"])

    def test_every_placeholder_of_every_recipe_call_is_in_the_fixed_table(self):
        names = set()
        for kind, call, signature in self.all_calls():
            if kind == "orca":
                for word in call.argv:
                    names |= set(mock.PLACEHOLDER.findall(word))
        self.assertEqual(sorted(names - set(mock.FAKE)), [])

    # The checker itself must notice each fault, or a green run means nothing.
    def test_the_shape_check_notices_an_unknown_flag_command_and_a_wrong_order(self):
        good = ["linear", "status", "set", "ENG-1", "--to", "Done", "--json"]
        self.assertIsNone(mock.check_orca_shape(good))
        self.assertIn("unknown flag --stat", mock.check_orca_shape(["linear", "status", "set", "ENG-1", "--stat", "Done"]))
        self.assertIn("unknown command", mock.check_orca_shape(["linear", "status", "put", "ENG-1", "--to", "Done"]))
        self.assertIn("after a flag", mock.check_orca_shape(["linear", "status", "set", "--to", "Done", "ENG-1"]))
        self.assertIn("missing required flag --to", mock.check_orca_shape(["linear", "status", "set", "ENG-1"]))
        self.assertIn("has no value", mock.check_orca_shape(["linear", "status", "set", "ENG-1", "--to"]))
        self.assertIn("twice", mock.check_orca_shape(["linear", "status", "set", "ENG-1", "--to", "A", "--to", "B"]))
        self.assertIsNone(mock.check_orca_shape(["linear", "label", "set", "ENG-1", "--label", "a", "--label", "b"]))

    def test_the_mcp_check_notices_an_unknown_tool_and_an_unknown_parameter(self):
        self.assertIsNone(check_mcp_call("save_comment", {"projectId": "p", "body": "b"}))
        self.assertIn("unknown MCP tool", check_mcp_call("save_issue", {"title": "t"}))
        self.assertIn("unknown parameter issueId", check_mcp_call("save_comment", {"issueId": "i", "body": "b"}))

    # Prose-only calls.
    def prose_only(self):
        """`<section> <tool or command>` for every recipe section (4.N) that names a call in prose and has no fenced
        call of it in the same section."""
        sections = {}
        current = None
        for kind, number, line, data in mock.scan(mock.PAGE):
            if kind == "heading":
                if data[0] <= 3:
                    found = re.match(r"(4\.\d+)\b", data[1]) if data[0] == 3 else None
                    current = found.group(1) if found else None
            elif kind == "text" and current:
                sections.setdefault(current, []).append(line)
        tools = "|".join(sorted(MCP_TABLE["tools"], key=len, reverse=True))
        result = []
        for section, lines in sections.items():
            text = "\n".join(lines)
            blocks = mock.fenced_blocks(mock.PAGE, section)
            fenced = calls_of_blocks(blocks)
            fenced_tools = {call.tool for kind, call, sig in fenced if kind == "mcp"}
            fenced_commands = {command_of(call.argv) for kind, call, sig in fenced if kind == "orca"}
            for name in sorted(set(re.findall(r"`(%s)`" % tools, text)) - fenced_tools):
                result.append("%s %s" % (section, name))
            for match in re.findall(r"`orca (linear [a-z-]+(?: [a-z-]+)?)", text):
                words = match.split()
                command = None
                for width in (3, 2):
                    if " ".join(words[:width]) in COMMANDS:
                        command = " ".join(words[:width])
                        break
                if command and command not in fenced_commands:
                    result.append("%s orca %s" % (section, command))
        return sorted(set(result), key=lambda item: ([int(part) for part in item.split()[0].split(".")], item))

    def test_prose_only_calls_are_listed_and_equal_the_stored_list(self):
        found = self.prose_only()
        for item in found:
            print("not checkable: " + item)
        with open(os.path.join(RECIPE_DIR, "not-checkable.json"), encoding="utf-8") as handle:
            stored = json.load(handle)["not_checkable"]
        self.assertEqual(found, stored, "a prose-only call was added or removed: report it, then update the stored list")


# ----- criterion 8: the order of the calls -----------------------------------------------------------

# Order the page states in words, as pairs of signatures: the first must come before the second.
MUST_COME_BEFORE = {
    "claim": [("mcp get_project {query}", "orca linear comment add <PLAN> [claim]"),
              ("orca linear issue <BLOCKER>", "orca linear comment add <PLAN> [claim]"),
              ("orca linear comment add <PLAN> [claim]", "orca linear issue <PLAN> --comments"),
              ("orca linear comment add <PLAN> [claim]", "orca linear status set <PLAN> --to <status_in_progress>")],
    "finish": [("orca linear comment add <PLAN> [finish]", "orca linear status set <PLAN> --to <status_done>"),
               ("orca linear status set <PLAN> --to <status_done>", "orca linear issue <PLAN>")],
    "create-plan": [("orca linear list-issues --parent-id <REQ>",
                     "orca linear create --team <team> --project <project> --parent <REQ> --title <title> --priority <priority> --state <status_todo> --label <label_kind_build> --label <capability-label> --label <capability-label>"),
                    ("orca linear team labels --team <team>", "orca linear relation add <PLAN> --related <BLOCKER> --type blocked-by"),
                    ("orca linear relation add <PLAN> --related <BLOCKER> --type blocked-by", "orca linear issue <PLAN> --relations")],
    "approve": [("mcp get_project {query}", "mcp save_project {id,description}"),
                ("mcp save_project {id,description}", "mcp save_project {id,state,labels}"),
                ("mcp save_project {id,state,labels}", "mcp save_comment {projectId,body} [approved]"),
                ("mcp save_comment {projectId,body} [approved]", "mcp save_comment {projectId,body} [move]")],
    "cancel": [("orca linear comment add <PLAN> [cancelled]", "orca linear status set <PLAN> --to <status_canceled>"),
               ("mcp save_comment {projectId,body} [cancelled]", "mcp save_project {id,state,labels}"),
               ("mcp save_comment {initiativeId,body} [cancelled]", "mcp save_initiative {id,description}")],
    "close-issue": [("orca linear comment add <ISSUE> [closed]", "orca linear status set <ISSUE> --to <status_canceled>")],
}


class TestCallOrder(RecipeCase):
    def replay(self, name):
        """Run the main path of one recipe: orca through the stub, MCP through the recorder. Returns what ran."""
        env = self.make_env()
        recorder = Recorder(self)
        ran = []
        wanted = {step["sig"]: step["optional"] for step in expected(name)}
        sent = []
        for kind, call, signature in calls_of_blocks(recipe_blocks(name)):
            if wanted.get(signature):
                continue                                         # an optional call: not on the main path
            if kind == "orca":
                argv = mock.filled_orca(call)
                result = env.orca(*argv, input_text=call.body or "")
                self.assertEqual(result.returncode, 0, "%s: %s" % (signature, result.stderr))
                sent.append(argv)
            else:
                recorder.call(call.tool, call.params)
            ran.append(signature)
        mock.assert_real_orca_not_reached(env)
        self.assertEqual(mock.calls(env, valid_only=True), sent, "the stub saw the orca calls in another order")
        self.assertEqual(len(mock.calls(env)), len(sent), "the stub refused a call of the recipe")
        self.assertEqual(len(recorder.log), len([s for s in ran if s.startswith("mcp")]))
        return ran

    def check_recipe(self, name):
        steps = expected(name)
        page_order = [sig for kind, call, sig in calls_of_blocks(recipe_blocks(name))]
        self.assertEqual(page_order, [step["sig"] for step in steps],
                         "the fenced calls of recipe %s are not the stored sequence (a call is missing, extra or moved)" % name)
        ran = self.replay(name)
        self.assertEqual(ran, [step["sig"] for step in steps if not step["optional"]])
        for first, second in MUST_COME_BEFORE.get(name, []):
            self.assertIn(first, page_order, first)
            self.assertIn(second, page_order, second)
            self.assertLess(page_order.index(first), page_order.index(second), "%s must come before %s" % (first, second))

    def test_claim_reads_then_writes_the_claim_comment_then_sets_in_progress(self):
        self.check_recipe("claim")

    def test_log_is_one_comment(self):
        self.check_recipe("log")

    def test_finish_writes_the_comment_then_the_status_then_reads_back(self):
        self.check_recipe("finish")

    def test_create_plan_looks_first_creates_with_labels_then_writes_the_relations(self):
        self.check_recipe("create-plan")

    def test_approve_writes_the_record_then_the_status_then_the_comments(self):
        self.check_recipe("approve")

    def test_cancel_writes_the_reason_comment_before_the_status_at_every_level(self):
        self.check_recipe("cancel")

    def test_closing_an_issue_writes_the_reason_comment_before_the_status(self):
        self.check_recipe("close-issue")

    def test_a_recipe_with_a_missing_extra_or_moved_call_fails(self):
        # The check compares two lists, so each fault shows. Plant each one in the stored sequence.
        steps = [step["sig"] for step in expected("finish")]
        page = [sig for kind, call, sig in calls_of_blocks(recipe_blocks("finish"))]
        self.assertEqual(page, steps)
        self.assertNotEqual(page, steps[:-1], "a missing call")
        self.assertNotEqual(page, steps + ["orca linear issue <PLAN>"], "an extra call")
        self.assertNotEqual(page, [steps[1], steps[0], steps[2]], "a moved call")

    def test_the_expected_files_name_every_recipe_and_every_call_is_a_known_shape(self):
        for name in RECIPES:
            for step in expected(name):
                self.assertIn(step["sig"].split()[0], ("orca", "mcp"))
                self.assertIsInstance(step["optional"], bool)


# ----- criterion 9: a lost response after a create -----------------------------------------------------

class TestLostResponseRetry(RecipeCase):
    def create_call(self, section, flag):
        for kind, call, signature in calls_of_blocks(mock.fenced_blocks(mock.PAGE, section)):
            if kind == "orca" and call.argv[:2] == ["linear", "create"] and flag in call.argv:
                return call
        self.fail("no create call with %s in section %s" % (flag, section))

    def lookup_call(self, flags):
        """The lookup of 3.5 whose flags are exactly the ones named (for example `--parent-id`)."""
        for kind, call, signature in calls_of_blocks(mock.fenced_blocks(mock.PAGE, "3.5")):
            if kind == "orca" and call.argv[:2] == ["linear", "list-issues"] and all(f in call.argv for f in flags):
                return call
        self.fail("no lookup with %s in 3.5" % flags)

    def run_create_and_retry(self, create, lookup, first_lookup=None):
        env = self.make_env(fail_first_create=True)
        if first_lookup:
            before = env.orca(*mock.filled_orca(first_lookup))
            self.assertEqual(before.returncode, 0, before.stderr)
            self.assertEqual(json.loads(before.stdout)["result"]["issues"], [])
        argv = mock.filled_orca(create)
        sent = env.orca(*argv, input_text=create.body or "")
        self.assertEqual(sent.returncode, 1, "the first create must fail like a timeout")
        title = argv[argv.index("--title") + 1]
        # The recipe now says: do not create again; look the row up by its parent (or project) and exact title.
        found = env.orca(*mock.filled_orca(lookup))
        self.assertEqual(found.returncode, 0, found.stderr)
        rows = [row for row in json.loads(found.stdout)["result"]["issues"] if row["title"] == title]
        self.assertEqual(len(rows), 1, "the lookup must find the row the failed create made")
        mock.assert_real_orca_not_reached(env)
        return env, rows[0]

    def creates(self, env):
        return [argv for argv in mock.calls(env) if argv[:2] == ["linear", "create"]]

    def test_a_plan_whose_create_timed_out_is_looked_up_by_parent_and_title_before_any_second_create(self):
        create = self.create_call("4.8", "--parent")
        env, row = self.run_create_and_retry(create, self.lookup_call(["--parent-id"]),
                                             first_lookup=self.lookup_call(["--parent-id"]))
        log = mock.calls(env)
        kinds = [argv[1] for argv in log]
        self.assertEqual(kinds, ["list-issues", "create", "list-issues"])
        self.assertEqual(log[2][log[2].index("--parent-id") + 1], mock.FAKE["REQ"])
        self.assertEqual(len(self.creates(env)), 1, "exactly one create")
        self.assertEqual(row["parent"], mock.FAKE["REQ"])

    def test_a_requirement_whose_create_timed_out_is_looked_up_by_project_and_title(self):
        create = self.create_call("4.7", "--project")
        env, row = self.run_create_and_retry(create, self.lookup_call(["--team", "--project"]),
                                             first_lookup=self.lookup_call(["--team", "--project"]))
        self.assertEqual([argv[1] for argv in mock.calls(env)], ["list-issues", "create", "list-issues"])
        self.assertEqual(len(self.creates(env)), 1)
        self.assertEqual(row["project"], mock.FAKE["project"])

    def test_a_blind_retry_makes_a_second_row_and_the_stub_shows_it(self):
        # The control: this is what the recipe forbids. The test above would notice it.
        env = self.make_env(fail_first_create=True)
        create = self.create_call("4.8", "--parent")
        argv = mock.filled_orca(create)
        self.assertEqual(env.orca(*argv, input_text="").returncode, 1)
        self.assertEqual(env.orca(*argv, input_text="").returncode, 0)
        self.assertEqual(len(self.creates(env)), 2)
        self.assertEqual(len(mock.stub_state(env)["created"]), 2, "two rows with the same title")

    def test_the_page_tells_the_session_to_look_first_and_never_to_retry_blind(self):
        text_35 = mock.section_text(mock.PAGE, "3.5")
        self.assertIn("find the row first, create only when it is not there, and never create twice", text_35)
        self.assertIn("never sent again before the lookup has been made", text_35)
        self.assertIn("Do not call the create again. Find the row first (3.5).", mock.section_text(mock.PAGE, "3.4"))
        self.assertIn("The lookup key is the parent requirement and the exact title.", mock.section_text(mock.PAGE, "4.8"))
        self.assertIn("The lookup key is the project and the exact title.", mock.section_text(mock.PAGE, "4.7"))

    def test_the_lookup_of_the_page_is_a_read(self):
        for flags in (["--parent-id"], ["--team", "--project"]):
            call = self.lookup_call(flags)
            self.assertEqual(call.argv[:2], ["linear", "list-issues"])
            self.assertNotIn(command_of(call.argv).split()[1], ("create", "save-issue"))


if __name__ == "__main__":
    unittest.main()
