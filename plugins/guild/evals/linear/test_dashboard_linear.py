"""Unit tests of `skills/dashboard/scripts/dashboard-linear.py`, the converter that turns the saved output of
the board script into the data island of the dashboard (REQ-105 criterion 9; criteria 3, 4 and 8 in code).

What the tests do
    The input is mocked. The board script (`linear_board.py`) runs in this process on the sample fixture
    (through `linear_board_cases`), and its output is saved as `helper.json` in a temporary folder, with an
    optional `cancelled.json`. One test changes one thing of that output, runs the converter and reads the
    island. Nothing reaches Linear, Orca or the network, and the real files are never written.

The key list is read from `skills/dashboard/scripts/dashboard.sql`: the keys at the top level of its one
`json_object(` (a line that starts with two spaces and a quoted word), in order. The field names of every
section are read from the same file, by a small reader that follows the parentheses and the quotes of the
section's own `json_object(`. So the converter and the SQL cannot drift apart without a test failing.

The converter is loaded by its path (its file name has a hyphen) and also run in a child process with
`python3 -I`.
"""
import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

import linear_board_cases as cases
import linear_test_guard as guard

# `DASHBOARD_LINEAR_TEST_SCRIPT` and `DASHBOARD_LINEAR_TEST_SQL` point at scratch copies, for the mutation
# check (break one thing in a copy and see the right test fail). Without them the real files are read.
SCRIPT_PATH = os.environ.get("DASHBOARD_LINEAR_TEST_SCRIPT") or os.path.join(
    guard.PLUGIN, "skills", "dashboard", "scripts", "dashboard-linear.py")
SQL_PATH = os.environ.get("DASHBOARD_LINEAR_TEST_SQL") or os.path.join(
    guard.PLUGIN, "skills", "dashboard", "scripts", "dashboard.sql")

HOSTILE = "</script><img onerror=alert(1)>"

_MODULE = []


def load_converter():
    """The converter as a module, loaded once from its path."""
    if not _MODULE:
        spec = importlib.util.spec_from_file_location("dashboard_linear_under_test", SCRIPT_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MODULE.append(module)
    return _MODULE[0]


# ---- the key and field lists of dashboard.sql ---------------------------------------------------------

def read_sql():
    with open(SQL_PATH, encoding="utf-8") as handle:
        return handle.read()


def sql_keys(sql):
    """The top-level keys of the one json_object, in order: each is a line `  '<key>', (SELECT ...`."""
    return re.findall(r"^  '([a-z_]+)',\s*\(", sql, re.MULTILINE)


def sql_section(sql, key):
    """The text of one section: from its key line to the next top-level key line (or the end)."""
    marks = list(re.finditer(r"^  '([a-z_]+)',\s*\(", sql, re.MULTILINE))
    for number, mark in enumerate(marks):
        if mark.group(1) == key:
            end = marks[number + 1].start() if number + 1 < len(marks) else len(sql)
            return sql[mark.start():end]
    raise KeyError(key)


def sql_fields(section):
    """The field names of the first `json_object(` of a section: its quoted arguments at depth 1,
    every second one (name, value, name, value...). Follows quotes, so a `,` or `)` in a string is safe."""
    start = section.index("json_object(") + len("json_object(")
    depth, quote, arguments, current = 1, None, [], ""
    for ch in section[start:]:
        if quote:
            current += ch
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
            current += ch
        elif ch == "(":
            depth += 1
            current += ch
        elif ch == ")":
            depth -= 1
            if depth == 0:
                arguments.append(current.strip())
                break
            current += ch
        elif ch == "," and depth == 1:
            arguments.append(current.strip())
            current = ""
        else:
            current += ch
    names = []
    for text in arguments[0::2]:
        match = re.fullmatch(r"'([a-z_]+)'", text)
        if not match:
            raise AssertionError("dashboard.sql: not a quoted field name: %r" % text)
        names.append(match.group(1))
    return names


# ---- the mocked input -----------------------------------------------------------------------------------

def helper_output():
    """The output of the board script on the sample fixture: a deep copy, so a test may change it."""
    return cases.output(cases.clean_board())


def write_input(directory, helper, reasons=None, raw_helper=None, raw_reasons=None):
    """Save helper.json (and cancelled.json when given) in the folder."""
    with open(os.path.join(directory, "helper.json"), "w", encoding="utf-8") as handle:
        handle.write(raw_helper if raw_helper is not None else json.dumps(helper))
    if reasons is not None or raw_reasons is not None:
        with open(os.path.join(directory, "cancelled.json"), "w", encoding="utf-8") as handle:
            handle.write(raw_reasons if raw_reasons is not None else json.dumps(reasons))


class DashboardLinearCase(guard.GuardedTestCase):
    """Base: a fresh folder for every test, and the helpers that run the converter."""

    def setUp(self):
        super().setUp()
        holder = tempfile.TemporaryDirectory(prefix="dashboard-linear-test-")
        self.addCleanup(holder.cleanup)
        self.dir = holder.name
        self.converter = load_converter()

    def island(self, helper=None, reasons=None):
        """Write the input, build in this process and return the island parsed back from the text."""
        write_input(self.dir, helper if helper is not None else helper_output(), reasons)
        return json.loads(self.converter.dump(self.converter.build(self.dir)))

    def run_child(self, *arguments, directory=None):
        """The converter in a child process with `python3 -I`: (exit code, stdout, stderr)."""
        done = subprocess.run([sys.executable, "-I", SCRIPT_PATH] + list(arguments if arguments else
                              [directory or self.dir]), capture_output=True, env=self.child_env(),
                              timeout=60)
        return done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8")


# ---- the key list and the field names -----------------------------------------------------------------

class TestKeys(DashboardLinearCase):
    def test_the_sql_key_reader_finds_the_twelve_keys(self):
        self.assertEqual(
            ["brief", "goals", "goals_complete", "projects", "requirements", "plans", "issues", "docs",
             "links", "undocumented", "activity", "cancelled"], sql_keys(read_sql()))

    def test_top_level_keys_equal_dashboard_sql_in_order(self):
        helper = helper_output()
        helper["projects_for_human_review"] = []
        island = self.island(helper)
        self.assertEqual(sql_keys(read_sql()), list(island.keys()))
        self.assertNotIn("for_review", island)

    def test_field_names_of_every_section_equal_dashboard_sql_in_order(self):
        helper = helper_output()
        helper["projects_to_document"] = [{"id": "P-IMA-1", "goal": "Onboarding", "reviewed_at": "2026-12-09T15:00:00Z",
                                           "open_issues": 2, "title": "Sign-up form"}]
        island = self.island(helper)
        sql = read_sql()
        for key in sql_keys(sql):
            expected = sql_fields(sql_section(sql, key))
            rows = island[key]
            self.assertTrue(rows, "section %s has no row in the sample, so its fields cannot be checked" % key)
            for row in rows:
                fields = list(row.keys())
                if key == "goals":
                    fields = fields[:-1] if fields[-1] == "for_review" else fields
                self.assertEqual(expected, fields, "fields of a row of %s" % key)

    def test_the_child_process_prints_the_same_line_as_the_module(self):
        write_input(self.dir, helper_output(), [])
        code, out, err = self.run_child()
        self.assertEqual((0, ""), (code, err))
        self.assertEqual(self.converter.dump(self.converter.build(self.dir)), out)
        self.assertTrue(out.endswith("\n"))
        self.assertEqual(1, len(out.splitlines()), "the island is ONE line")


# ---- the projects that wait for human review ----------------------------------------------------------

class TestForReview(DashboardLinearCase):
    def test_for_review_is_the_last_key_and_goals_rows_end_with_for_review(self):
        helper = helper_output()
        self.assertTrue(helper["projects_for_human_review"], "the sample has a project in review")
        island = self.island(helper)
        self.assertEqual(sql_keys(read_sql()) + ["for_review"], list(island.keys()))
        self.assertEqual(["id", "goal", "priority", "waiting_since", "pull_request_url", "reviewed_at",
                          "documented_at", "sent_back_reason", "sent_back_at", "title"],
                         list(island["for_review"][0].keys()))
        self.assertEqual(["P-IMA-2"], [row["id"] for row in island["for_review"]])
        for row in island["goals"]:
            self.assertEqual("for_review", list(row.keys())[-1])
        by_goal = {row["id"]: row["for_review"] for row in island["goals"]}
        self.assertEqual(1, by_goal["Onboarding"])
        self.assertEqual(0, by_goal["Keep the lights on"])

    def test_no_project_waiting_means_no_for_review_key_and_no_goal_field(self):
        helper = helper_output()
        helper["projects_for_human_review"] = []
        island = self.island(helper)
        self.assertNotIn("for_review", island)
        for row in island["goals"]:
            self.assertNotIn("for_review", row)

    def test_a_missing_projects_for_human_review_input_means_no_for_review_key(self):
        helper = helper_output()
        del helper["projects_for_human_review"]
        island = self.island(helper)
        self.assertNotIn("for_review", island)
        self.assertEqual(sql_keys(read_sql()), list(island.keys()))
        for row in island["goals"]:
            self.assertNotIn("for_review", row)

    def test_a_null_projects_for_human_review_input_means_no_for_review_key(self):
        helper = helper_output()
        helper["projects_for_human_review"] = None
        self.assertNotIn("for_review", self.island(helper))

    def test_a_project_in_review_is_never_shown_as_done_or_running(self):
        island = self.island()
        project = {row["id"]: row for row in island["projects"]}["P-IMA-2"]
        self.assertEqual("for-human-review", project["status"])
        self.assertNotIn(project["status"], ("done", "in-progress", "approved"))
        # The other projects keep their own words: the converter does not move anything.
        self.assertEqual("done", {row["id"]: row for row in island["projects"]}["P-IMA-1"]["status"])
        # The project is not among the ready ones and is not counted as done by its goal.
        self.assertEqual(0, project["ready"])
        goal = {row["id"]: row for row in island["goals"]}["Onboarding"]
        self.assertEqual(1, goal["projects_done"])

    def test_sent_back_fields_are_empty_strings(self):
        row = self.island()["for_review"][0]
        self.assertEqual(("", ""), (row["sent_back_reason"], row["sent_back_at"]))

    def test_the_https_pull_request_address_is_kept(self):
        self.assertEqual("https://github.com/example/repo/pull/42",
                         self.island()["for_review"][0]["pull_request_url"])

    def test_an_address_that_is_not_https_comes_out_empty(self):
        for value in ("javascript:alert(1)", "http://example.test/pull/1", "HTTPS://example.test/x",
                      "ftp://example.test/x", "//example.test/x", "data:text/html,x", "",
                      "https://example.test/a b", "https://example.test/a\nb", "https://example.test/a\tb",
                      "https://example.test/a\x00b", "https://example.test/a\x7fb", None, 5, ["https://x"],
                      {"a": "https://x"}):
            with self.subTest(value=value):
                helper = helper_output()
                helper["projects_for_human_review"][0]["pull_request_url"] = value
                self.assertEqual("", self.island(helper)["for_review"][0]["pull_request_url"])

    def test_the_address_is_empty_when_the_field_is_missing(self):
        helper = helper_output()
        del helper["projects_for_human_review"][0]["pull_request_url"]
        self.assertEqual("", self.island(helper)["for_review"][0]["pull_request_url"])

    def test_the_order_of_the_script_is_kept_oldest_first(self):
        helper = helper_output()
        first = helper["projects_for_human_review"][0]
        second = dict(first, id="P-IMA-99", waiting_since="2026-12-09T17:00:00Z", title="Second")
        helper["projects_for_human_review"] = [first, second]
        island = self.island(helper)
        self.assertEqual(["P-IMA-2", "P-IMA-99"], [row["id"] for row in island["for_review"]])
        self.assertEqual(2, {row["id"]: row for row in island["goals"]}["Onboarding"]["for_review"])


# ---- the safe output ------------------------------------------------------------------------------------

class TestSafeOutput(DashboardLinearCase):
    def test_no_less_than_character_in_the_output_and_no_null_section(self):
        helper = helper_output()
        helper["rows"]["goal_progress"][0]["title"] = HOSTILE  # so a `<` would reach the output
        write_input(self.dir, helper, [])
        code, out, err = self.run_child()
        self.assertEqual(0, code, err)
        self.assertNotIn("<", out)
        self.assertNotIn(">", out)
        self.assertNotIn("&", out)
        island = json.loads(out)
        for key, value in island.items():
            self.assertIsInstance(value, list, "section %s is a list" % key)

    def test_every_section_is_a_list_when_the_board_is_empty(self):
        island = self.island(cases.output(cases.blank_board()))
        self.assertEqual(sql_keys(read_sql()), list(island.keys()))
        for key, value in island.items():
            self.assertIsInstance(value, list, key)
        self.assertEqual([], island["goals"])
        self.assertEqual([], island["links"])
        self.assertEqual([], island["cancelled"])
        self.assertNotIn("for_review", island)

    def test_missing_lists_in_the_input_are_empty_lists_never_null(self):
        helper = {"rows": {}}
        island = self.island(helper)
        self.assertEqual(sql_keys(read_sql()), list(island.keys()))
        for key, value in island.items():
            if key == "activity":
                self.assertEqual(1, len(value), "only the note row")
            else:
                self.assertEqual([], value, key)

    def test_a_hostile_title_is_escaped_in_every_section_and_decodes_back(self):
        helper = helper_output()
        rows = helper["rows"]
        for name in ("goals", "goal_progress", "projects", "project_progress", "requirements",
                     "requirement_progress", "plans", "issues", "docs"):
            for row in rows[name]:
                row["title"] = HOSTILE + row["id"]
        for row in helper["goals_complete"] + helper["projects_for_human_review"]:
            row["title"] = HOSTILE + row["id"]
        for row in rows["recent_changes"]:
            row["subject_title"] = HOSTILE
        write_input(self.dir, helper, [])
        code, out, err = self.run_child()
        self.assertEqual(0, code, err)
        for character in "<>&":
            self.assertNotIn(character, out)
        for escaped in ("\\u003c", "\\u003e"):
            self.assertIn(escaped, out)
        island = json.loads(out)
        self.assertEqual(HOSTILE + "Onboarding", {r["id"]: r for r in island["goals"]}["Onboarding"]["title"])
        self.assertEqual(HOSTILE + "P-IMA-4", {r["id"]: r for r in island["projects"]}["P-IMA-4"]["title"])
        self.assertEqual(HOSTILE + "IMA-12", {r["id"]: r for r in island["requirements"]}["IMA-12"]["title"])
        self.assertEqual(HOSTILE + "IMA-13", {r["id"]: r for r in island["plans"]}["IMA-13"]["title"])
        self.assertEqual(HOSTILE + "IMA-11", {r["id"]: r for r in island["issues"]}["IMA-11"]["title"])
        self.assertEqual(HOSTILE + "doc-0004", {r["slug"]: r for r in island["docs"]}["doc-0004"]["title"])
        self.assertEqual(HOSTILE + "P-IMA-2", island["for_review"][0]["title"])
        self.assertEqual(HOSTILE, island["activity"][0]["title"])

    def test_a_hostile_value_in_other_fields_is_escaped_too(self):
        helper = helper_output()
        helper["rows"]["goals"][0]["success_criteria"] = HOSTILE
        helper["rows"]["goal_progress"][0]["success_criteria"] = HOSTILE
        helper["rows"]["plans"][0]["claimed_by"] = "a&b"
        helper["rows"]["issues"][0]["file"] = HOSTILE
        helper["rows"]["recent_changes"][0]["phrase"] = HOSTILE
        helper["rows"]["brief_facts"][0]["value"] = HOSTILE
        helper["rows"]["projects"][0]["depends_on"] = [HOSTILE]
        helper["rows"]["docs"][0]["keywords"] = [HOSTILE, "b&c"]
        helper["projects_for_human_review"][0]["pull_request_url"] = "https://example.test/?a=1&b=<2>"
        helper["projects_for_human_review"][0]["waiting_since"] = HOSTILE
        reasons = [{"id": "Old idea", "reason": HOSTILE, "ts": "2026-12-01T00:00:00Z", "actor": "a&b"}]
        write_input(self.dir, helper, reasons)
        code, out, err = self.run_child()
        self.assertEqual(0, code, err)
        for character in "<>&":
            self.assertNotIn(character, out)
        island = json.loads(out)
        self.assertEqual(HOSTILE, island["goals"][0]["criteria"])
        self.assertEqual("a&b", island["plans"][0]["by"])
        self.assertEqual("https://example.test/?a=1&b=<2>", island["for_review"][0]["pull_request_url"])
        cancelled = {row["id"]: row for row in island["cancelled"]}["Old idea"]
        self.assertEqual((HOSTILE, "a&b"), (cancelled["reason"], cancelled["actor"]))

    def test_the_text_is_not_ascii_escaped_other_than_the_three_characters(self):
        helper = helper_output()
        helper["rows"]["goal_progress"][0]["title"] = "Café 日本"
        island = self.island(helper)
        self.assertEqual("Café 日本", island["goals"][0]["title"])
        out = self.converter.dump({"a": "x<y>&zé"})
        self.assertEqual('{"a":"x\\u003cy\\u003e\\u0026zé"}\n', out)


# ---- inputs the converter must refuse -----------------------------------------------------------------

class TestRefusals(DashboardLinearCase):
    def assertRefused(self, arguments=None, fragment=None):
        code, out, err = self.run_child(*(arguments or []))
        self.assertNotEqual(0, code, "the converter must stop")
        self.assertEqual("", out, "nothing is printed on stdout when the build stops")
        self.assertIn("dashboard-linear:", err)
        if fragment:
            self.assertIn(fragment, err)

    def test_cancelled_json_that_is_an_object_stops_the_build(self):
        write_input(self.dir, helper_output(), {"id": "Old idea", "reason": "x"})
        self.assertRefused(fragment="cancelled.json")

    def test_cancelled_json_that_is_not_json_stops_the_build(self):
        write_input(self.dir, helper_output(), raw_reasons="this is not json")
        self.assertRefused(fragment="not valid JSON")

    def test_cancelled_json_with_a_row_that_is_not_an_object_stops_the_build(self):
        write_input(self.dir, helper_output(), ["Old idea"])
        self.assertRefused(fragment="cancelled.json")

    def test_cancelled_json_that_is_empty_stops_the_build(self):
        write_input(self.dir, helper_output(), raw_reasons="")
        self.assertRefused(fragment="not valid JSON")

    def test_helper_json_that_is_not_json_stops_the_build(self):
        write_input(self.dir, None, raw_helper="{not json")
        self.assertRefused(fragment="not valid JSON")

    def test_helper_json_that_is_a_list_stops_the_build(self):
        write_input(self.dir, [{"id": "a"}])
        self.assertRefused(fragment="rows object")

    def test_helper_json_without_a_rows_object_stops_the_build(self):
        for value in ({}, {"rows": []}, {"rows": None}, {"rows": "x"}):
            with self.subTest(value=value):
                write_input(self.dir, value)
                self.assertRefused(fragment="rows object")

    def test_a_row_list_that_is_an_object_stops_the_build(self):
        for name in ("goals", "projects", "requirements", "plans", "issues", "docs", "goal_progress",
                     "project_progress", "requirement_progress", "recent_changes", "brief_facts"):
            with self.subTest(list=name):
                helper = helper_output()
                helper["rows"][name] = {"id": "x"}
                write_input(self.dir, helper)
                self.assertRefused(fragment="rows." + name)

    def test_a_top_level_list_that_is_an_object_stops_the_build(self):
        for name in ("plans_blocked", "plans_stuck", "projects_ready", "projects_to_document",
                     "projects_for_human_review", "goals_complete"):
            with self.subTest(list=name):
                helper = helper_output()
                helper[name] = {"id": "x"}
                write_input(self.dir, helper)
                self.assertRefused(fragment=name)

    def test_a_row_list_with_a_row_that_is_not_an_object_stops_the_build(self):
        helper = helper_output()
        helper["rows"]["plans"].append("IMA-99")
        write_input(self.dir, helper)
        self.assertRefused(fragment="rows.plans")

    def test_no_helper_json_stops_the_build(self):
        self.assertRefused(fragment="helper.json is missing")

    def test_a_folder_that_does_not_exist_stops_the_build(self):
        self.assertRefused([os.path.join(self.dir, "nope")], fragment="not a directory")

    def test_a_wrong_number_of_arguments_stops_the_build(self):
        self.assertRefused(["one", "two"], fragment="usage")
        done = subprocess.run([sys.executable, "-I", SCRIPT_PATH], capture_output=True,
                              env=self.child_env(), timeout=60)
        self.assertNotEqual(0, done.returncode)
        self.assertEqual(b"", done.stdout)

    def test_a_refusal_in_process_raises_system_exit(self):
        write_input(self.dir, helper_output(), {"id": "x"})
        with self.assertRaises(SystemExit) as caught:
            self.converter.build(self.dir)
        self.assertNotEqual(0, caught.exception.code)

    def test_a_file_that_is_not_utf8_stops_the_build(self):
        with open(os.path.join(self.dir, "helper.json"), "wb") as handle:
            handle.write(b"\xff\xfe{}")
        self.assertRefused()


# ---- edge cases ---------------------------------------------------------------------------------------

class TestEdgeCases(DashboardLinearCase):
    def test_no_initiative_at_all_does_not_fail(self):
        board = cases.clean_board()
        board["initiatives"] = []
        for project in board["projects"]:
            project["initiative"] = None
        island = self.island(cases.output(board))
        self.assertEqual(sql_keys(read_sql()) + ["for_review"], list(island.keys()))
        for key, value in island.items():
            self.assertIsInstance(value, list, key)

    def test_no_goal_rows_from_the_script_gives_an_empty_goals_list(self):
        helper = helper_output()
        helper["rows"]["goals"] = []
        helper["rows"]["goal_progress"] = []
        helper["goals_complete"] = []
        island = self.island(helper)
        self.assertEqual([], island["goals"])
        self.assertEqual([], island["goals_complete"])
        self.assertTrue(island["projects"])

    def test_a_label_fallback_goal_row_is_read_like_any_goal(self):
        helper = helper_output()
        helper["rows"]["goal_progress"] = [{"id": "label:onboarding", "status": "open", "priority": 3,
                                            "projects_total": 2, "projects_done": 0,
                                            "success_criteria": "", "title": "onboarding",
                                            "projects_cancelled": 0}]
        helper["rows"]["goals"] = [{"id": "label:onboarding", "status": "open", "priority": 3,
                                    "title": "onboarding", "success_criteria": "", "auto_close": True}]
        island = self.island(helper)
        self.assertEqual(["label:onboarding"], [row["id"] for row in island["goals"]])
        self.assertEqual(1, island["goals"][0]["auto_close"])
        self.assertEqual(0, island["goals"][0]["for_review"])

    def test_an_unreadable_guild_record_shows_the_raw_status_and_the_note(self):
        helper = helper_output()
        raw = {row["id"]: row for row in helper["rows"]["projects"]}["P-IMA-4"]
        raw["record_ok"] = False
        raw["approved_by"], raw["approved_at"], raw["review_rounds"] = "user", "2026-12-08T09:00:00Z", 3
        island = self.island(helper)
        project = {row["id"]: row for row in island["projects"]}["P-IMA-4"]
        self.assertEqual(raw["status"], project["status"], "the raw status is kept")
        self.assertEqual("record unreadable", project["after_done"])
        for stamp in ("approved_by", "approved_at", "reviewed_by", "reviewed_at", "documented"):
            self.assertEqual("", project[stamp], stamp)
        self.assertEqual(0, project["rounds"])
        # A project with a readable record has no note.
        self.assertNotEqual("record unreadable",
                            {row["id"]: row for row in island["projects"]}["P-IMA-1"]["after_done"])

    def test_an_unreadable_record_built_through_the_board_script(self):
        board = cases.clean_board()
        cases.set_description(board, "P-IMA-4", "A project.\n\n```guild-record\nthis line is not a field\n```")
        helper = cases.output(board)
        row = {r["id"]: r for r in helper["rows"]["projects"]}["P-IMA-4"]
        self.assertFalse(row["record_ok"], "the script reads a broken record as unreadable")
        project = {r["id"]: r for r in self.island(helper)["projects"]}["P-IMA-4"]
        self.assertEqual("record unreadable", project["after_done"])
        self.assertEqual(row["status"], project["status"])

    def test_activity_is_capped_at_200_with_the_note_row_last(self):
        helper = helper_output()
        template = helper["rows"]["recent_changes"][0]
        helper["rows"]["recent_changes"] = [
            dict(template, ts="2026-12-10T%02d:%02d:00Z" % (n // 60 % 24, n % 60), subject="IMA-%d" % n)
            for n in range(250)]
        activity = self.island(helper)["activity"]
        self.assertEqual(200, len(activity))
        self.assertEqual(["note", "note"], [activity[-1]["verb"], activity[-1]["type"]])
        self.assertEqual("IMA-0", activity[0]["subject"])
        self.assertEqual("IMA-198", activity[-2]["subject"], "199 changes and the note")
        self.assertTrue(all(row["verb"] != "note" for row in activity[:-1]))

    def test_activity_under_the_cap_keeps_every_row_and_the_note(self):
        helper = helper_output()
        count = len(helper["rows"]["recent_changes"])
        activity = self.island(helper)["activity"]
        self.assertEqual(count + 1, len(activity))
        self.assertEqual("note", activity[-1]["verb"])
        self.assertIn("Linear", activity[-1]["phrase"])

    def test_links_has_one_note_row_when_there_is_a_document_and_none_otherwise(self):
        island = self.island()
        self.assertEqual(1, len(island["links"]))
        self.assertEqual("note", island["links"][0]["rel"])
        self.assertIn("cannot list them", island["links"][0]["note"])
        helper = helper_output()
        helper["rows"]["docs"] = []
        self.assertEqual([], self.island(helper)["links"])

    def test_the_edge_count_of_a_document_is_its_link_count(self):
        docs = {row["slug"]: row for row in self.island()["docs"]}
        self.assertEqual(1, docs["doc-0004"]["edges"])
        self.assertEqual("orca linear", docs["doc-0004"]["tags"])
        helper = helper_output()
        del helper["rows"]["docs"][0]["link_count"]
        self.assertEqual(0, {row["slug"]: row for row in self.island(helper)["docs"]}
                         [helper["rows"]["docs"][0]["id"]]["edges"])

    def test_a_cancelled_item_carries_its_reason(self):
        reasons = [
            {"id": "P-IMA-9", "reason": "No longer needed", "ts": "2026-12-09T10:00:00Z", "actor": "user"},
            {"id": "Old idea", "reason": "Replaced", "ts": "2026-12-08T10:00:00Z", "actor": "strategist"},
            {"id": "IMA-4", "reason": "Out of scope", "ts": "2026-12-09T12:00:00Z", "actor": "orchestrator"}]
        cancelled = self.island(reasons=reasons)["cancelled"]
        by_id = {row["id"]: row for row in cancelled}
        self.assertEqual({"Old idea", "P-IMA-9", "IMA-31", "IMA-32", "IMA-4"}, set(by_id))
        self.assertEqual(["goal", "project", "plan"], [by_id[k]["type"] for k in ("Old idea", "P-IMA-9", "IMA-4")])
        self.assertEqual(("No longer needed", "user", "2026-12-09T10:00:00Z"),
                         (by_id["P-IMA-9"]["reason"], by_id["P-IMA-9"]["actor"], by_id["P-IMA-9"]["ts"]))
        self.assertEqual("Replaced", by_id["Old idea"]["reason"])
        self.assertEqual("Out of scope", by_id["IMA-4"]["reason"])
        self.assertEqual("no reason comment found", by_id["IMA-31"]["reason"], "no row for this item")
        for row in cancelled:
            self.assertEqual(({}, ""), (row["with"], row["by"]))
            self.assertEqual(["ts", "actor", "type", "id", "title", "reason", "with", "by"], list(row.keys()))

    def test_cancelled_rows_are_newest_first(self):
        reasons = [
            {"id": "P-IMA-9", "reason": "a", "ts": "2026-12-09T10:00:00Z", "actor": "user"},
            {"id": "Old idea", "reason": "b", "ts": "2026-12-08T10:00:00Z", "actor": "user"},
            {"id": "IMA-4", "reason": "c", "ts": "2026-12-09T12:00:00Z", "actor": "user"}]
        ids = [row["id"] for row in self.island(reasons=reasons)["cancelled"]]
        self.assertEqual(["IMA-4", "P-IMA-9", "Old idea"], ids[:3])
        self.assertEqual(sorted(ids[3:]), sorted(["IMA-31", "IMA-32"]))

    def test_without_cancelled_json_every_cancelled_row_says_the_reason_was_not_read(self):
        cancelled = self.island()["cancelled"]
        self.assertEqual(5, len(cancelled))
        self.assertEqual({"reason not read"}, {row["reason"] for row in cancelled})

    def test_a_cancelled_item_with_an_empty_reason_says_none_was_found(self):
        reasons = [{"id": "P-IMA-9", "reason": "", "ts": "", "actor": ""}]
        by_id = {row["id"]: row for row in self.island(reasons=reasons)["cancelled"]}
        self.assertEqual("no reason comment found", by_id["P-IMA-9"]["reason"])

    def test_the_script_cancelled_rows_are_only_cancelled_ones(self):
        island = self.island(reasons=[])
        for row in island["cancelled"]:
            self.assertIn(row["type"], ("goal", "project", "requirement", "plan"))
        self.assertNotIn("P-IMA-1", {row["id"] for row in island["cancelled"]})

    def test_the_cancelled_list_is_capped_at_200(self):
        helper = helper_output()
        template = helper["rows"]["plans"][0]
        helper["rows"]["plans"] = [dict(template, id="IMA-%d" % (1000 + n), status="cancelled")
                                   for n in range(250)]
        self.assertEqual(200, len(self.island(helper)["cancelled"]))

    def test_blocked_stuck_and_ready_facts_come_from_the_script_lists(self):
        island = self.island()
        plans = {row["id"]: row for row in island["plans"]}
        self.assertEqual("plan-deps:IMA-14", plans["IMA-15"]["wait"])
        self.assertEqual(1, plans["IMA-17"]["stuck"])
        self.assertEqual(0, plans["IMA-10"]["stuck"])
        self.assertEqual("", plans["IMA-10"]["wait"])
        projects = {row["id"]: row for row in island["projects"]}
        self.assertEqual(1, projects["P-IMA-4"]["ready"])
        self.assertEqual(0, projects["P-IMA-2"]["ready"])
        self.assertEqual("P-IMA-1", projects["P-IMA-2"]["depends_on"])
        self.assertEqual("not given on Linear", plans["IMA-13"]["finished"],
                         "the script carries no finished time, and the page says so")
        issues = {row["id"]: row for row in island["issues"]}
        self.assertEqual(("not given on Linear", "not given on Linear"),
                         (issues["IMA-11"]["body"], issues["IMA-11"]["fix_ref"]))

    def test_every_plan_says_that_linear_gives_no_finished_time(self):
        helper = helper_output()
        island = self.island(helper)
        self.assertEqual(len(helper["rows"]["plans"]), len(island["plans"]), "no note row is added")
        self.assertTrue(island["plans"])
        for row in island["plans"]:
            self.assertEqual("not given on Linear", row["finished"], row["id"])
        self.assertEqual(self.converter.NOT_GIVEN, "not given on Linear")
        for row in island["plans"]:
            self.assertEqual(sql_fields(sql_section(read_sql(), "plans")), list(row), "the keys are unchanged")

    def test_every_issue_says_that_linear_gives_no_body_and_no_fix_reference(self):
        helper = helper_output()
        island = self.island(helper)
        self.assertEqual(len(helper["rows"]["issues"]), len(island["issues"]), "no note row is added")
        self.assertTrue(island["issues"])
        for row in island["issues"]:
            self.assertEqual(("not given on Linear", "not given on Linear"), (row["body"], row["fix_ref"]),
                             row["id"])
            self.assertEqual(sql_fields(sql_section(read_sql(), "issues")), list(row))

    def test_the_notes_on_plans_and_issues_change_no_count_of_the_page(self):
        helper = helper_output()
        island = self.island(helper)
        # The counts of the page are read from other fields: stuck from `stuck`, open issues from `status`
        # and `open_issues`, ready from `ready`. None of them reads `finished`, `body` or `fix_ref`.
        stuck = {row["id"] for row in helper["plans_stuck"]}
        self.assertEqual(stuck, {row["id"] for row in island["plans"] if row["stuck"]})
        self.assertEqual(len(helper["projects_ready"]), sum(row["ready"] for row in island["projects"]))
        open_rows = [row for row in helper["rows"]["issues"] if row["status"] in ("open", "in-progress")]
        self.assertEqual(len(open_rows),
                         len([row for row in island["issues"] if row["status"] in ("open", "in-progress")]))
        self.assertEqual(len(helper["rows"]["projects"]), len(island["projects"]))
        self.assertEqual(len(helper["rows"]["goal_progress"]), len(island["goals"]))

    def test_the_project_order_has_no_note_row_and_keeps_the_order_of_the_script(self):
        helper = helper_output()
        island = self.island(helper)
        self.assertEqual([row["id"] for row in helper["rows"]["projects"]],
                         [row["id"] for row in island["projects"]])
        for row in island["projects"]:
            self.assertEqual(sql_fields(sql_section(read_sql(), "projects")), list(row))
            self.assertNotIn("not given on Linear", json.dumps(row))

    def test_open_issues_come_first_and_most_severe_first(self):
        issues = self.island()["issues"]
        statuses = [row["status"] for row in issues]
        open_count = sum(1 for status in statuses if status in ("open", "in-progress"))
        self.assertTrue(all(s in ("open", "in-progress") for s in statuses[:open_count]))
        self.assertFalse(any(s in ("open", "in-progress") for s in statuses[open_count:]))

    def test_the_input_files_are_not_changed_and_no_file_is_written(self):
        write_input(self.dir, helper_output(), [])
        before = {}
        for name in os.listdir(self.dir):
            with open(os.path.join(self.dir, name), "rb") as handle:
                before[name] = handle.read()
        self.run_child()
        self.assertEqual(sorted(before), sorted(os.listdir(self.dir)))
        for name, data in before.items():
            with open(os.path.join(self.dir, name), "rb") as handle:
                self.assertEqual(data, handle.read(), name)


class TestSourceHygiene(unittest.TestCase):
    """The converter reads files and prints. It must not reach for the network, a process or Orca."""

    def test_the_converter_imports_only_json_os_and_sys(self):
        with open(SCRIPT_PATH, encoding="utf-8") as handle:
            source = handle.read()
        imported = set(re.findall(r"^(?:import|from) (\w+)", source, re.MULTILINE))
        self.assertEqual({"json", "os", "sys"}, imported)


if __name__ == "__main__":
    unittest.main()
