"""Unit tests of the reading of Linear words as guild words in `linear_board.py` (REQ-120, and REQ-159
criterion 8 first half).

The part under test is `read_board` and what it hands to every list, move and breach: statuses (a Project
status with its label, a requirement or plan, a guild issue, an Initiative with its markers), the team's own
words (`names`), the Guild record and the goal record, the priority, the capabilities, the relations, the
claim and the cancel reason, and the parents of a row. The tests are table driven. The status tables of the
script are compared with the reverse table and the priority tables of `references/linear.md` 0.5, parsed at
test time, so a change on the page fails a test here until the script follows it.
"""
import unittest

import linear_board_cases as cases
import linear_test_guard as guard
from test_linear_config import keys_table
from test_linear_model import heading_block, reverse_entries, strip_ticks, tables

SCRIPT = cases.load_script()


# ---- small boards and readers --------------------------------------------------------------------------

def project_board(status, labels=(), **fields):
    board = cases.blank_board()
    cases.add_goal(board, "Goal")
    cases.add_project(board, "P-ENG-1", "Goal", status, labels, **fields)
    return board


def row_of(result, level, row_id):
    return next(row for row in result["rows"][level] if row["id"] == row_id)


def project_status(status, labels=(), names=None):
    board = project_board(status, labels)
    if names:
        board["names"] = names
    return row_of(cases.output(board), "projects", "P-ENG-1")["status"]


def work_board(requirement_status="Todo", plan_status="Todo", project_status="Planned"):
    board = cases.blank_board()
    cases.add_goal(board, "Goal")
    cases.add_project(board, "P-ENG-1", "Goal", project_status)
    cases.add_requirement(board, "ENG-1", "P-ENG-1", requirement_status)
    cases.add_plan(board, "ENG-2", "ENG-1", plan_status)
    return board


def issue_status(linear_status):
    board = cases.blank_board()
    cases.add_goal(board, "Goal")
    cases.add_project(board, "P-ENG-1", "Goal")
    cases.add_issue(board, "ENG-9", "P-ENG-1", status=linear_status)
    return row_of(cases.output(board), "issues", "ENG-9")["status"]


def goal_row(status, standing=False, cancelled=False):
    board = cases.blank_board()
    cases.add_goal(board, "Goal", status, standing=standing, cancelled=cancelled)
    return row_of(cases.output(board), "goals", "Goal")


def reasons_for(result, name, row):
    return [line["detail"] for _id, line in cases.breach_lines(result, name) if line["row"] == row]


# ---- statuses -----------------------------------------------------------------------------------------

PROJECT_PAIRS = [
    ("Backlog", [], "draft"), ("Backlog", ["proposed"], "proposed"), ("Planned", [], "approved"),
    ("In Progress", [], "in-progress"), ("In Review", [], "for-human-review"),
    ("Completed", [], "done"), ("Canceled", [], "cancelled"),
]
PROJECT_FORBIDDEN = [
    ("Planned", ["proposed"], "unknown:Planned+proposed"),
    ("In Progress", ["proposed"], "unknown:In Progress+proposed"),
    ("In Review", ["proposed"], "unknown:In Review+proposed"),
    ("Completed", ["proposed"], "unknown:Completed+proposed"),
    ("Canceled", ["proposed"], "unknown:Canceled+proposed"),
    ("status_project_in_review", [], "unknown:status_project_in_review"),
    ("Triage", [], "unknown:Triage"),
    ("In Progress ", [], "unknown:In Progress "),
    ("in progress", [], "unknown:in progress"),
    ("", [], "unknown:"),
]
WORK_PAIRS = [("Todo", "open"), ("In Progress", "in-progress"), ("Done", "done"), ("Canceled", "cancelled")]
WORK_FORBIDDEN = ["In Review", "Backlog", "Triage", "Duplicate", "todo", ""]
ISSUE_PAIRS = [("Todo", "open"), ("Backlog", "open"), ("In Progress", "in-progress"), ("Done", "done"),
               ("Canceled", "wontfix")]
GOAL_PAIRS = [("Planned", "open"), ("Active", "in-progress"), ("Completed", "done")]


class ProjectStatusTest(guard.GuardedTestCase):
    """REQ-120 criteria 1 and 6: a Project status and its label read as one guild word."""

    def test_every_status_and_label_pair_of_the_table_reads_as_its_guild_word(self):
        for status, labels, word in PROJECT_PAIRS:
            with self.subTest(status=status, labels=labels):
                self.assertEqual(project_status(status, labels), word)

    def test_a_label_that_has_nothing_to_do_with_the_table_changes_nothing(self):
        self.assertEqual(project_status("Backlog", ["team-a", "urgent"]), "draft")
        self.assertEqual(project_status("In Review", ["team-a"]), "for-human-review")

    def test_a_label_is_matched_as_written_and_never_guessed(self):
        self.assertEqual(project_status("Backlog", ["Proposed"]), "draft")
        self.assertEqual(project_status("Backlog", [" proposed"]), "draft")

    def test_the_old_label_for_human_review_is_an_unknown_label_and_is_ignored_on_every_status(self):
        # The one allowed use of the old label: it marks nothing any more (linear.md 1.8).
        old = "for-human-review"
        for status, word in (("Backlog", "draft"), ("Planned", "approved"), ("In Progress", "in-progress"),
                             ("In Review", "for-human-review"), ("Completed", "done"), ("Canceled", "cancelled")):
            with self.subTest(status=status):
                self.assertEqual(project_status(status, [old]), word)
        self.assertEqual(project_status("In Progress", ["For-Human-Review"]), "in-progress")
        self.assertEqual(project_status("Backlog", ["proposed", old]), "proposed")

    def test_the_old_label_for_human_review_on_in_progress_is_an_unknown_label_no_vocabulary_breach_and_no_waiting_project(self):
        result = cases.output(project_board("In Progress", ["for-human-review"]))

        self.assertNotIn("project.status", cases.breach_names(result))
        self.assertEqual(result["projects_for_human_review"], [])
        self.assertEqual(result["projects_sent_back"], [])

    def test_the_status_in_review_is_read_as_for_human_review_and_is_no_vocabulary_breach(self):
        result = cases.output(project_board("In Review"))

        self.assertEqual(row_of(result, "projects", "P-ENG-1")["status"], "for-human-review")
        self.assertNotIn("project.status", cases.breach_names(result))

    def test_in_review_with_the_label_proposed_is_one_vocabulary_breach(self):
        result = cases.output(project_board("In Review", ["proposed"]))

        self.assertEqual(row_of(result, "projects", "P-ENG-1")["status"], "unknown:In Review+proposed")
        self.assertEqual(reasons_for(result, "project.status", "P-ENG-1"), ["unknown:In Review+proposed"])
        self.assertFalse(result["ok"])

    def test_a_combination_that_the_table_does_not_allow_reads_as_unknown_with_its_words(self):
        for status, labels, word in PROJECT_FORBIDDEN:
            with self.subTest(status=status, labels=labels):
                self.assertEqual(project_status(status, labels), word)

    def test_a_project_with_no_status_reads_as_unknown(self):
        board = project_board("Backlog")
        del board["projects"][0]["status"]

        self.assertEqual(row_of(cases.output(board), "projects", "P-ENG-1")["status"], "unknown:")

    def test_an_unknown_project_status_is_one_vocabulary_breach_with_the_status_as_detail(self):
        for status, labels, word in PROJECT_FORBIDDEN:
            with self.subTest(status=status, labels=labels):
                result = cases.run_json(project_board(status, labels))

                self.assertEqual(reasons_for(result, "project.status", "P-ENG-1"), [word])
                self.assertFalse(result["ok"])

    def test_a_status_the_table_allows_is_no_vocabulary_breach(self):
        for status, labels, _word in PROJECT_PAIRS:
            with self.subTest(status=status, labels=labels):
                result = cases.output(project_board(status, labels))

                self.assertNotIn("project.status", cases.breach_names(result))


class UnknownRowsAreLeftAloneTest(guard.GuardedTestCase):
    """REQ-120 criterion 6: a row of an unknown status is kept, never listed as ready and never rolled up."""

    def test_the_plans_of_a_project_with_an_unknown_status_are_not_ready_nor_blocked(self):
        for status, labels in (("In Review", []), ("Planned", ["proposed"])):
            board = work_board(project_status=status)
            board["projects"][0]["labels"] = labels
            with self.subTest(status=status, labels=labels):
                result = cases.output(board)

                self.assertEqual(result["plans_ready"], [])
                self.assertEqual(result["plans_blocked"], [])

    def test_a_plan_of_an_unknown_status_is_in_no_plan_list(self):
        result = cases.output(work_board(plan_status="In Review"))

        for name in ("plans_ready", "plans_blocked", "plans_running", "plans_stuck"):
            self.assertEqual(result[name], [], name)
        self.assertEqual(row_of(result, "plans", "ENG-2")["status"], "unknown:In Review")

    def test_a_plan_under_a_requirement_of_an_unknown_status_is_not_ready(self):
        result = cases.output(work_board(requirement_status="In Review"))

        self.assertEqual(result["plans_ready"], [])
        self.assertEqual(result["plans_blocked"], [])

    def test_an_unknown_row_is_never_moved_and_never_moves_its_parent(self):
        board = cases.scenario(project="approved", requirement="open", plans=("in-progress",))
        cases.set_status(board, "ENG-1", "In Review")

        moves = cases.output(board)["moves"]

        self.assertEqual(moves, [])

    def test_an_unknown_project_is_neither_started_nor_finished_and_does_not_start_its_goal(self):
        board = cases.scenario(goal="open", project="in-progress", requirement="in-progress",
                               plans=("done",))
        cases.set_status(board, "P-ENG-1", "In Progress", ["proposed"])

        moves = cases.output(board)["moves"]

        self.assertEqual([move for move in moves if move["level"] in ("project", "goal")], [])

    def test_an_unknown_goal_is_never_closed(self):
        board = cases.scenario(goal="in-progress", project="done", requirement="done", plans=("done",),
                               documented=True)
        cases.set_status(board, "Goal", "Paused")

        self.assertEqual(cases.output(board)["moves"], [])


class WorkStatusTest(guard.GuardedTestCase):
    """REQ-120 criteria 2, 3 and 6: requirements, plans and guild issues."""

    def test_every_status_pair_of_a_requirement_and_of_a_plan_reads_as_its_guild_word(self):
        for linear, word in WORK_PAIRS:
            with self.subTest(status=linear):
                result = cases.output(work_board(requirement_status=linear, plan_status=linear))

                self.assertEqual(row_of(result, "requirements", "ENG-1")["status"], word)
                self.assertEqual(row_of(result, "plans", "ENG-2")["status"], word)

    def test_a_status_the_table_does_not_list_reads_as_unknown_on_a_requirement_and_on_a_plan(self):
        for linear in WORK_FORBIDDEN:
            with self.subTest(status=linear):
                result = cases.output(work_board(requirement_status=linear, plan_status=linear))

                self.assertEqual(row_of(result, "requirements", "ENG-1")["status"], "unknown:" + linear)
                self.assertEqual(row_of(result, "plans", "ENG-2")["status"], "unknown:" + linear)
                self.assertEqual(reasons_for(result, "requirement.status", "ENG-1"), ["unknown:" + linear])
                self.assertEqual(reasons_for(result, "plan.status", "ENG-2"), ["unknown:" + linear])

    def test_in_review_on_a_plan_is_a_vocabulary_breach_of_g2(self):
        result = cases.output(work_board(plan_status="In Review"))

        self.assertIn(("G2", "plan.status", "ENG-2"), cases.breach_pairs(result))

    def test_every_status_pair_of_a_guild_issue_reads_as_its_guild_word(self):
        for linear, word in ISSUE_PAIRS:
            with self.subTest(status=linear):
                self.assertEqual(issue_status(linear), word)

    def test_a_guild_issue_in_a_status_the_table_does_not_list_reads_as_unknown_and_is_a_breach(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal")
        cases.add_project(board, "P-ENG-1", "Goal")
        cases.add_issue(board, "ENG-9", "P-ENG-1", status="In Review")

        result = cases.output(board)

        self.assertEqual(row_of(result, "issues", "ENG-9")["status"], "unknown:In Review")
        self.assertIn(("G2", "issue.status", "ENG-9"), cases.breach_pairs(result))
        self.assertEqual(result["open_issues"], [])

    def test_a_row_is_a_guild_issue_by_its_label_a_plan_by_its_parent_and_else_a_requirement(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal")
        cases.add_project(board, "P-ENG-1", "Goal")
        cases.add_requirement(board, "ENG-1", "P-ENG-1")
        cases.add_plan(board, "ENG-2", "ENG-1")
        cases.add_issue(board, "ENG-3", "P-ENG-1", "ENG-1", "ENG-2")

        rows = cases.output(board)["rows"]

        self.assertEqual([r["id"] for r in rows["requirements"]], ["ENG-1"])
        self.assertEqual([r["id"] for r in rows["plans"]], ["ENG-2"])
        self.assertEqual([r["id"] for r in rows["issues"]], ["ENG-3"])


class GoalStatusTest(guard.GuardedTestCase):
    """REQ-120 criterion 4: an Initiative, its cancelled marker and the standing marker."""

    def test_every_initiative_status_reads_as_its_guild_word(self):
        for linear, word in GOAL_PAIRS:
            with self.subTest(status=linear):
                self.assertEqual(goal_row(linear)["status"], word)

    def test_the_cancelled_marker_reads_as_cancelled_on_every_initiative_status(self):
        for linear, _word in GOAL_PAIRS:
            with self.subTest(status=linear):
                self.assertEqual(goal_row(linear, cancelled=True)["status"], "cancelled")

    def test_a_standing_goal_reads_auto_close_false_and_every_other_goal_true(self):
        self.assertIs(goal_row("Active", standing=True)["auto_close"], False)
        self.assertIs(goal_row("Active")["auto_close"], True)
        self.assertIs(goal_row("Planned", cancelled=True)["auto_close"], True)

    def test_the_standing_marker_does_not_change_the_status(self):
        for linear, word in GOAL_PAIRS:
            with self.subTest(status=linear):
                self.assertEqual(goal_row(linear, standing=True)["status"], word)

    def test_a_standing_and_cancelled_goal_is_cancelled_and_not_auto_closed(self):
        row = goal_row("Active", standing=True, cancelled=True)

        self.assertEqual(row["status"], "unknown:goal-standing+goal-cancelled")

    def test_an_initiative_status_the_table_does_not_list_reads_as_unknown_and_is_a_breach(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal", "Paused")

        result = cases.output(board)

        self.assertEqual(row_of(result, "goals", "Goal")["status"], "unknown:Paused")
        self.assertEqual(reasons_for(result, "goal.status", "Goal"), ["unknown:Paused"])

    def test_the_marker_is_the_one_of_the_page_and_the_goal_record_is_where_it_is_read(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal", "Active")
        cases.set_description(board, "Goal", "A goal.\n\n```guild-goal-record\nmarkers: goal-standing\n"
                                             "priority: 2\n```")

        row = row_of(cases.output(board), "goals", "Goal")

        self.assertEqual((row["auto_close"], row["priority"]), (False, 2))

    def test_a_goal_without_a_record_has_no_marker_and_auto_closes(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal", "Active")
        cases.set_description(board, "Goal", "Only text.")

        result = cases.output(board)

        self.assertTrue(row_of(result, "goals", "Goal")["auto_close"])
        self.assertNotIn("record-unreadable", cases.breach_names(result))

    def test_a_goal_record_that_cannot_be_read_is_a_breach_and_the_goal_auto_closes(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal", "Active", standing=True)
        cases.set_description(board, "Goal", "A goal.\n\n```guild-goal-record\nmarkers: goal-standing\nmood: ok\n```")

        result = cases.output(board)

        self.assertEqual(reasons_for(result, "record-unreadable", "Goal"), ["unknown field mood"])
        self.assertIs(row_of(result, "goals", "Goal")["auto_close"], True)


class NamesTest(guard.GuardedTestCase):
    """REQ-120 criterion 5: the team's own words read as the originals; without names the defaults hold."""

    RENAMED = {"status_todo": "Ready", "status_in_progress": "Doing", "status_done": "Shipped",
               "status_canceled": "Dropped"}

    def renamed_board(self):
        board = cases.clean_board()
        words = {"Todo": "Ready", "In Progress": "Doing", "Done": "Shipped", "Canceled": "Dropped"}
        for row in board["issues"]:
            row["status"] = words[row["status"]]
        board["names"] = dict(board["names"], **self.RENAMED)
        return board

    def test_a_board_whose_issue_statuses_are_renamed_reads_exactly_like_the_original(self):
        original = cases.output(cases.clean_board())
        renamed = cases.output(self.renamed_board())

        self.assertEqual(renamed, original)

    def test_a_renamed_status_reads_as_the_original_word(self):
        board = work_board(requirement_status="Ready", plan_status="Doing")
        board["names"] = self.RENAMED

        result = cases.output(board)

        self.assertEqual(row_of(result, "requirements", "ENG-1")["status"], "open")
        self.assertEqual(row_of(result, "plans", "ENG-2")["status"], "in-progress")

    def test_a_renamed_status_is_also_read_on_a_guild_issue(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal")
        cases.add_project(board, "P-ENG-1", "Goal")
        cases.add_issue(board, "ENG-9", "P-ENG-1", status="Dropped")
        board["names"] = self.RENAMED

        self.assertEqual(row_of(cases.output(board), "issues", "ENG-9")["status"], "wontfix")

    def test_the_status_words_of_a_project_are_not_renamed(self):
        board = project_board("Planned")
        board["names"] = self.RENAMED

        self.assertEqual(row_of(cases.output(board), "projects", "P-ENG-1")["status"], "approved")

    def test_a_renamed_in_review_status_is_read_as_for_human_review(self):
        board = project_board("Waiting for review")
        board["names"] = {"status_project_in_review": "Waiting for review"}

        result = cases.output(board)

        self.assertEqual(row_of(result, "projects", "P-ENG-1")["status"], "for-human-review")
        self.assertNotIn("project.status", cases.breach_names(result))

    def test_the_default_in_review_word_no_longer_matches_when_the_team_renamed_it(self):
        board = project_board("In Review")
        board["names"] = {"status_project_in_review": "Waiting for review"}

        result = cases.output(board)

        self.assertEqual(row_of(result, "projects", "P-ENG-1")["status"], "unknown:In Review")
        self.assertEqual(reasons_for(result, "project.status", "P-ENG-1"), ["unknown:In Review"])

    def test_a_renamed_in_review_status_with_the_label_proposed_is_unknown_with_the_renamed_word(self):
        board = project_board("Waiting for review", ["proposed"])
        board["names"] = {"status_project_in_review": "Waiting for review"}

        self.assertEqual(row_of(cases.output(board), "projects", "P-ENG-1")["status"],
                         "unknown:Waiting for review+proposed")

    def test_a_renamed_label_is_matched_as_written(self):
        board = project_board("Backlog", ["pending"])
        board["names"] = {"label_project_proposed": "pending"}

        self.assertEqual(row_of(cases.output(board), "projects", "P-ENG-1")["status"], "proposed")

    def test_the_default_label_no_longer_matches_when_the_team_renamed_it(self):
        board = project_board("Backlog", ["proposed"])
        board["names"] = {"label_project_proposed": "pending"}

        self.assertEqual(row_of(cases.output(board), "projects", "P-ENG-1")["status"], "draft")

    def test_a_renamed_capability_prefix_and_kind_labels_are_read(self):
        board = work_board()
        plan = cases.find(board, "ENG-2")
        plan["labels"] = ["cap:rust", "cap:test-authoring", "build"]
        board["names"] = {"label_capability_prefix": "cap:", "label_kind_build": "build"}

        row = row_of(cases.output(board), "plans", "ENG-2")

        self.assertEqual((row["needs"], row["kind"]), ("rust+test-authoring", "build"))

    def test_a_renamed_standing_marker_is_the_one_that_makes_a_standing_goal(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal", "Active")
        cases.set_description(board, "Goal", "x\n\n```guild-goal-record\nmarkers: forever\npriority: 3\n```")
        board["names"] = {"label_goal_standing": "forever"}

        self.assertIs(row_of(cases.output(board), "goals", "Goal")["auto_close"], False)

    def test_with_no_names_the_defaults_of_the_page_are_used(self):
        board = cases.clean_board()
        board.pop("names")

        self.assertEqual(cases.output(board), cases.output(cases.clean_board()))

    def test_a_name_that_is_empty_or_not_text_takes_its_default(self):
        board = work_board()
        board["names"] = {"status_todo": "", "status_done": "   ", "status_canceled": 5, "not_a_key": "x"}

        self.assertEqual(row_of(cases.output(board), "plans", "ENG-2")["status"], "open")

    def test_the_default_names_of_the_script_are_the_defaults_of_the_keys_table_of_the_page(self):
        expected = {key: default for key, default in keys_table().items() if key != "team"}

        self.assertEqual(SCRIPT.DEFAULT_NAMES, expected)


# ---- the tables of the script against the page ----------------------------------------------------------

class StatusTablesAgreeWithThePageTest(guard.GuardedTestCase):
    """REQ-120 technical considerations and REQ-159 criterion 8: the tables of the script are the tables of
    0.5, compared word by word."""

    def setUp(self):
        super().setUp()
        self.entries = reverse_entries()

    def page(self, kind):
        found = {}
        for (row_kind, status, marker), words in self.entries.items():
            if row_kind == kind:
                found[(status, None if marker == "none" else marker)] = words[0]
        return found

    def configured(self, found):
        """The same table with the status keys (`status_todo`) turned into their default words."""
        return {(SCRIPT.DEFAULT_NAMES.get(status, status), marker): word for (status, marker), word in found.items()}

    def test_the_project_table_is_the_project_rows_of_the_reverse_table(self):
        self.assertEqual(SCRIPT.PROJECT_STATUS, self.page("project"))

    def test_the_requirement_and_plan_table_is_the_reverse_table(self):
        found = {status: word for (status, marker), word in self.configured(self.page("requirement or plan")).items()}

        self.assertEqual(SCRIPT.WORK_STATUS, found)

    def test_the_guild_issue_table_is_the_reverse_table_with_its_backlog_row_as_open(self):
        found = {status: word for (status, marker), word in self.configured(self.page("review finding")).items()}

        self.assertEqual(SCRIPT.ISSUE_STATUS, found)
        self.assertEqual(SCRIPT.ISSUE_STATUS["Backlog"], "open")

    def test_the_goal_table_is_the_goal_rows_of_the_reverse_table(self):
        self.assertEqual(SCRIPT.GOAL_STATUS, self.page("goal"))

    def test_every_pair_of_the_page_reads_as_the_word_of_the_page_through_the_script(self):
        for (status, marker), word in self.page("project").items():
            labels = [] if marker is None else [SCRIPT.DEFAULT_NAMES[marker]]
            with self.subTest(project=(status, labels)):
                self.assertEqual(project_status(SCRIPT.DEFAULT_NAMES.get(status, status), labels), word)

    def test_the_priority_table_of_the_page_is_the_priority_table_of_the_script(self):
        table = tables(heading_block(guard.read_page(), "#### Priority"))[0]
        recovered = {}
        for guild, written, marker, back in table[1:]:
            if marker == "none":
                recovered[int(written.split()[0])] = int(back)

        self.assertEqual(SCRIPT.PRIORITY_FROM_LINEAR, recovered)
        self.assertEqual(SCRIPT.NO_PRIORITY, 3)

    def test_the_severity_table_of_the_page_is_the_severity_table_of_the_script(self):
        block = heading_block(guard.read_page(), "#### Priority")
        table = next(t for t in tables(block) if t[0][0] == "Severity")
        by_priority = {int(row[1].split()[0]): strip_ticks(row[0]) for row in table[1:]}
        by_label = {strip_ticks(row[2]): strip_ticks(row[0]) for row in table[1:]}

        self.assertEqual(SCRIPT.SEVERITY_FROM_LINEAR, by_priority)
        self.assertEqual(SCRIPT.SEVERITY_LABELS, by_label)


# ---- the Guild record ----------------------------------------------------------------------------------

FULL_RECORD = dict(approved_by="user", approved_at="2026-12-08T09:00:00Z", shape="parallel",
                   reviewed_by="reviewer", reviewed_at="2026-12-09T15:00:00Z", review_rounds="2",
                   documented_at="2026-12-09T16:00:00Z", pull_request_url="https://example.test/pull/7",
                   depends_on="P-ENG-8, P-ENG-9", priority="2")

BROKEN_RECORDS = {
    "the block twice": "```guild-record\napproved_by: user\n```\n\n```guild-record\napproved_by: user\n```",
    "text after the block": "```guild-record\napproved_by: user\n```\nMore text after it.",
    "an unknown field": "```guild-record\napproved_by: user\nmood: fine\n```",
    "a field out of order": "```guild-record\napproved_at: 2026-12-08T09:00:00Z\napproved_by: user\n```",
    "a field twice": "```guild-record\napproved_by: user\napproved_by: user\n```",
    "a line that is not key and value": "```guild-record\napproved_by user\n```",
    "a capital in a key": "```guild-record\nApproved_by: user\n```",
    "a fence that never closes": "```guild-record\napproved_by: user\n",
}


class GuildRecordTest(guard.GuardedTestCase):
    """REQ-120 criterion 7: the block is read, the text above it is ignored, a missing block is no stamp and
    a broken block is a breach and no stamp."""

    def read(self, description):
        board = project_board("Planned")
        board["projects"][0]["description"] = description
        result = cases.output(board)
        return row_of(result, "projects", "P-ENG-1"), result

    def test_every_field_of_the_block_is_read(self):
        row, result = self.read(cases.record_text(**FULL_RECORD))

        self.assertEqual((row["approved_by"], row["approved_at"], row["shape"]),
                         ("user", "2026-12-08T09:00:00Z", "parallel"))
        self.assertEqual((row["reviewed_by"], row["reviewed_at"], row["review_rounds"]),
                         ("reviewer", "2026-12-09T15:00:00Z", 2))
        self.assertEqual((row["documented_at"], row["pull_request_url"]),
                         ("2026-12-09T16:00:00Z", "https://example.test/pull/7"))
        self.assertEqual((row["depends_on"], row["priority"], row["record_ok"]), (["P-ENG-8", "P-ENG-9"], 2, True))
        self.assertNotIn("record-unreadable", cases.breach_names(result))

    def test_the_text_above_the_block_is_ignored_even_when_it_looks_like_a_record(self):
        text = "approved_by: nobody\napproved_at: 2000-01-01T00:00:00Z\n```guild-record-not\nx: y\n```\n\n"
        row, _result = self.read(text + cases.record_text(approved_by="user", approved_at="2026-12-08T09:00:00Z"))

        self.assertEqual((row["approved_by"], row["approved_at"]), ("user", "2026-12-08T09:00:00Z"))
        self.assertTrue(row["record_ok"])

    def test_a_project_with_no_block_has_no_stamps_and_no_breach(self):
        for description in ("Only some text.", "", None):
            with self.subTest(description=description):
                row, result = self.read(description)

                for field in ("approved_by", "approved_at", "shape", "reviewed_by", "reviewed_at",
                              "documented_at", "pull_request_url"):
                    self.assertIsNone(row[field], field)
                self.assertEqual((row["depends_on"], row["review_rounds"], row["record_ok"]), ([], 0, True))
                self.assertNotIn("record-unreadable", cases.breach_names(result))

    def test_a_block_that_cannot_be_read_is_a_breach_and_the_project_has_no_stamps(self):
        for name, block in BROKEN_RECORDS.items():
            with self.subTest(case=name):
                row, result = self.read("Text.\n\n" + block)

                self.assertEqual(len(reasons_for(result, "record-unreadable", "P-ENG-1")), 1)
                for field in ("approved_by", "approved_at", "shape", "reviewed_by", "reviewed_at",
                              "documented_at", "pull_request_url"):
                    self.assertIsNone(row[field], field)
                self.assertEqual((row["depends_on"], row["review_rounds"], row["record_ok"]), ([], None, False))

    def test_a_comment_line_of_the_block_is_skipped_and_windows_line_ends_are_read(self):
        text = cases.record_text(approved_by="user", approved_at="2026-12-08T09:00:00Z").replace("\n", "\r\n")

        row, _result = self.read(text)

        self.assertEqual(row["approved_by"], "user")
        self.assertTrue(row["record_ok"])

    def test_an_empty_value_reads_as_no_value_and_a_value_keeps_its_inner_spaces(self):
        row, _result = self.read(cases.record_text(approved_by="user", approved_at="", shape=""))

        self.assertIsNone(row["approved_at"])
        self.assertIsNone(row["shape"])

    def test_depends_on_is_a_list_of_the_project_keys_of_the_record_in_order(self):
        row, _result = self.read(cases.record_text(depends_on="P-ENG-3,P-ENG-1 ,  P-ENG-2"))

        self.assertEqual(row["depends_on"], ["P-ENG-3", "P-ENG-1", "P-ENG-2"])

    def test_a_review_rounds_that_is_not_a_whole_number_is_a_breach_and_reads_as_null(self):
        for value in ("two", "-1", "1.5", "1 2"):
            with self.subTest(value=value):
                row, result = self.read(cases.record_text(review_rounds=value))

                self.assertIsNone(row["review_rounds"])
                self.assertEqual(len(reasons_for(result, "review_rounds", "P-ENG-1")), 1)

    def test_a_shape_outside_the_three_is_a_breach(self):
        _row, result = self.read(cases.record_text(shape="serial"))

        self.assertEqual(reasons_for(result, "project.shape", "P-ENG-1"), ["serial"])

    def test_the_record_of_a_goal_is_read_with_its_own_fence(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal", "Active", priority=4)

        self.assertEqual(row_of(cases.output(board), "goals", "Goal")["priority"], 4)


# ---- priority ------------------------------------------------------------------------------------------

def requirement_priority(description, linear):
    board = cases.blank_board()
    cases.add_goal(board, "Goal")
    cases.add_project(board, "P-ENG-1", "Goal")
    row = cases.add_requirement(board, "ENG-1", "P-ENG-1", body=description)
    row["description"] = description
    row["priority"] = linear
    result = cases.output(board)
    return row_of(result, "requirements", "ENG-1")["priority"], result


class PriorityTest(guard.GuardedTestCase):
    """REQ-120 criterion 8: the exact value, else the mapped Linear value, else 3."""

    def test_the_exact_value_of_the_record_wins_over_the_linear_priority(self):
        for exact, linear, expected in ((5, 4, 5), (1, 4, 1), (2, 2, 2), (4, 1, 4)):
            with self.subTest(exact=exact, linear=linear):
                board = project_board("Planned", priority=linear)
                cases.set_record_field(board["projects"][0], "priority", exact)

                self.assertEqual(row_of(cases.output(board), "projects", "P-ENG-1")["priority"], expected)

    def test_a_linear_priority_is_mapped_back_when_the_record_holds_none(self):
        for linear, expected in ((1, 1), (2, 2), (3, 3), (4, 4)):
            with self.subTest(linear=linear):
                board = project_board("Planned", priority=linear)
                cases.set_record_field(board["projects"][0], "priority", None)

                self.assertEqual(row_of(cases.output(board), "projects", "P-ENG-1")["priority"], expected)

    def test_no_priority_at_all_reads_as_3_without_a_breach(self):
        board = project_board("Planned")
        board["projects"][0].pop("priority")
        cases.set_record_field(board["projects"][0], "priority", None)

        result = cases.output(board)

        self.assertEqual(row_of(result, "projects", "P-ENG-1")["priority"], 3)
        self.assertNotIn("priority", cases.breach_names(result))

    def test_a_requirement_without_a_marker_has_the_linear_value_and_none_reads_as_3(self):
        for linear, expected in ((1, 1), (2, 2), (3, 3), (4, 4), (None, 3)):
            with self.subTest(linear=linear):
                value, result = requirement_priority("Text.", linear)

                self.assertEqual(value, expected)
                self.assertNotIn("priority", cases.breach_names(result))

    def test_the_marker_line_with_linear_4_gives_5(self):
        value, result = requirement_priority("Text.\nguild-priority: 5", 4)

        self.assertEqual(value, 5)
        self.assertNotIn("priority", cases.breach_names(result))

    def test_a_marker_with_another_linear_priority_is_a_breach_and_the_linear_value_is_used(self):
        for linear in (1, 2, 3):
            with self.subTest(linear=linear):
                value, result = requirement_priority("Text.\nguild-priority: 5", linear)

                self.assertEqual(value, linear)
                self.assertEqual(len(reasons_for(result, "priority", "ENG-1")), 1)

    def test_a_marker_of_any_other_value_is_a_breach(self):
        for text in ("guild-priority: 4", "guild-priority: 6", "guild-priority: five", "guild-priority:"):
            with self.subTest(text=text):
                value, result = requirement_priority("Text.\n" + text, 4)

                self.assertEqual(value, 4)
                self.assertEqual(len(reasons_for(result, "priority", "ENG-1")), 1)

    def test_a_marker_that_is_not_the_last_line_is_not_read(self):
        value, result = requirement_priority("guild-priority: 5\nMore text after the line.", 4)

        self.assertEqual(value, 4)
        self.assertNotIn("priority", cases.breach_names(result))

    def test_a_linear_priority_of_0_on_a_guild_row_is_a_breach_and_reads_as_3(self):
        value, result = requirement_priority("Text.", 0)

        self.assertEqual(value, 3)
        self.assertEqual(len(reasons_for(result, "priority", "ENG-1")), 1)

    def test_a_value_that_cannot_be_read_is_a_breach(self):
        for linear in (5, -1, "high", True, 2.5):
            with self.subTest(linear=linear):
                value, result = requirement_priority("Text.", linear)

                self.assertEqual(value, 3)
                self.assertEqual(len(reasons_for(result, "priority", "ENG-1")), 1)

    def test_a_record_priority_outside_1_to_5_is_a_breach_and_the_linear_value_is_used(self):
        for text in ("0", "6", "high"):
            with self.subTest(value=text):
                board = project_board("Planned", priority=2)
                cases.set_record_field(board["projects"][0], "priority", text)

                result = cases.output(board)

                self.assertEqual(row_of(result, "projects", "P-ENG-1")["priority"], 2)
                self.assertEqual(len(reasons_for(result, "priority", "P-ENG-1")), 1)

    def test_a_plan_reads_its_priority_like_a_requirement(self):
        board = work_board()
        plan = cases.find(board, "ENG-2")
        plan["priority"] = 4
        plan["description"] = "Do it.\nguild-priority: 5"

        self.assertEqual(row_of(cases.output(board), "plans", "ENG-2")["priority"], 5)


# ---- capabilities, kind, relations, builder and cancel reason ---------------------------------------------

def plan_row(board, row_id="ENG-2"):
    return row_of(cases.output(board), "plans", row_id)


class PlanFieldsTest(guard.GuardedTestCase):
    """REQ-120 criteria 9, 10 and 11."""

    def test_the_capabilities_are_the_labels_of_the_family_sorted_and_joined_with_a_plus(self):
        board = work_board()
        cases.find(board, "ENG-2")["labels"] = ["kind-build", "capability-test-authoring", "capability-implement",
                                                 "capability-rust", "bug"]

        self.assertEqual(plan_row(board)["needs"], "implement+rust+test-authoring")

    def test_a_plan_with_no_capability_has_a_minus(self):
        board = work_board()
        cases.find(board, "ENG-2")["labels"] = ["kind-build", "bug", "capability-"]

        self.assertEqual(plan_row(board)["needs"], "-")

    def test_a_capability_written_twice_counts_once(self):
        board = work_board()
        cases.find(board, "ENG-2")["labels"] = ["kind-build", "capability-rust", "capability-rust"]

        self.assertEqual(plan_row(board)["needs"], "rust")

    def test_the_kind_is_build_or_fix_and_no_kind_or_both_is_a_breach(self):
        for labels, kind, faults in ((["kind-build"], "build", 0), (["kind-fix"], "fix", 0), ([], "build", 1),
                                     (["kind-build", "kind-fix"], "build", 1)):
            board = work_board()
            cases.find(board, "ENG-2")["labels"] = labels + ["capability-implement"]
            with self.subTest(labels=labels):
                result = cases.output(board)

                self.assertEqual(row_of(result, "plans", "ENG-2")["kind"], kind)
                self.assertEqual(len(reasons_for(result, "plan.kind", "ENG-2")), faults)

    def test_a_relation_seen_from_both_sides_counts_once(self):
        board = work_board()
        cases.add_plan(board, "ENG-3", "ENG-1")
        cases.add_relation(board, "ENG-2", "blocks", "ENG-3")
        cases.add_relation(board, "ENG-3", "blocked-by", "ENG-2")

        result = cases.output(board)

        self.assertEqual(row_of(result, "plans", "ENG-3")["depends_on"], ["ENG-2"])
        self.assertEqual(row_of(result, "plans", "ENG-2")["depends_on"], [])
        self.assertEqual(result["plans_blocked"][0]["wait"], "plan-deps:ENG-2")

    def test_a_blocks_relation_alone_gives_the_other_plan_its_dependency(self):
        board = work_board()
        cases.add_plan(board, "ENG-3", "ENG-1")
        cases.add_relation(board, "ENG-2", "blocks", "ENG-3")

        self.assertEqual(plan_row(board, "ENG-3")["depends_on"], ["ENG-2"])

    def test_a_blocked_by_relation_written_twice_counts_once(self):
        board = work_board()
        cases.add_plan(board, "ENG-3", "ENG-1")
        cases.add_relation(board, "ENG-3", "blocked-by", "ENG-2")
        cases.add_relation(board, "ENG-3", "blocked-by", "ENG-2")

        self.assertEqual(plan_row(board, "ENG-3")["depends_on"], ["ENG-2"])

    def test_related_and_duplicate_are_not_dependencies(self):
        board = work_board()
        cases.add_plan(board, "ENG-3", "ENG-1")
        cases.add_relation(board, "ENG-3", "related", "ENG-2")
        cases.add_relation(board, "ENG-3", "duplicate", "ENG-2")
        cases.add_relation(board, "ENG-3", "related", "ENG-404")
        cases.add_relation(board, "ENG-2", "duplicate", "ENG-3")

        result = cases.output(board)

        self.assertEqual(row_of(result, "plans", "ENG-3")["depends_on"], [])
        self.assertEqual(row_of(result, "plans", "ENG-2")["depends_on"], [])
        self.assertEqual(ids_of(result["plans_ready"]), ["ENG-2", "ENG-3"])
        self.assertNotIn("plan_dependency.depends_on", cases.breach_names(result))

    def test_a_relation_to_a_row_that_is_not_a_plan_is_kept_and_is_a_breach(self):
        board = work_board()
        cases.add_relation(board, "ENG-2", "blocked-by", "ENG-1")

        result = cases.output(board)

        self.assertEqual(plan_row(board)["depends_on"], ["ENG-1"])
        self.assertIn(("G1", "plan_dependency.depends_on", "ENG-2"), cases.breach_pairs(result))
        self.assertEqual(result["plans_blocked"][0]["wait"], "plan-deps:ENG-1")

    def test_a_relation_to_a_plan_that_is_not_in_the_input_is_kept_and_is_a_breach(self):
        for kind in ("blocked-by", "blocks"):
            board = work_board()
            cases.add_relation(board, "ENG-2", kind, "ENG-404")
            with self.subTest(kind=kind):
                result = cases.output(board)

                self.assertIn(("G1", "plan_dependency.depends_on", "ENG-2"), cases.breach_pairs(result))

    def builder_of(self, *comments):
        """The (builder, start) of a running plan whose comments are the given
        (kind, agent, time[, text[, id]]) tuples, written in that order."""
        board = work_board(plan_status="In Progress")
        cases.find(board, "ENG-2")["comments"] = []
        for index, item in enumerate(comments):
            kind, agent, time = item[:3]
            text = item[3] if len(item) > 3 else ""
            cases.add_comment(board, "ENG-2", kind, agent, time, text, id=item[4] if len(item) > 4 else "k-%02d" % index)
        row = plan_row(board)
        return row["claimed_by"], row["started_at"]

    def test_the_builder_is_the_agent_of_the_earliest_live_claim_and_the_start_is_its_time(self):
        board = work_board(plan_status="In Progress")
        plan = cases.find(board, "ENG-2")
        plan["comments"] = []
        cases.add_comment(board, "ENG-2", "claim", "first-agent", "2026-12-09T09:00:00Z")
        cases.add_comment(board, "ENG-2", "claim", "second-agent", "2026-12-09T11:00:00Z")

        row = plan_row(board)

        self.assertEqual((row["claimed_by"], row["started_at"]), ("first-agent", "2026-12-09T09:00:00Z"))

    def test_a_builder_that_lost_the_tie_and_released_is_not_the_builder(self):
        self.assertEqual(
            self.builder_of(("claim", "agent-a", "2026-12-09T09:00:00Z"),
                            ("claim", "agent-b", "2026-12-09T09:00:02Z"),
                            ("release", "agent-b", "2026-12-09T09:00:03Z", "lost the claim to agent-a")),
            ("agent-a", "2026-12-09T09:00:00Z"))

    def test_a_reset_by_the_orchestrator_ends_every_claim_before_it(self):
        self.assertEqual(
            self.builder_of(("claim", "agent-a", "2026-12-09T09:00:00Z"),
                            ("release", "orchestrator", "2026-12-09T10:00:00Z", "reset"),
                            ("claim", "agent-b", "2026-12-09T11:00:00Z")),
            ("agent-b", "2026-12-09T11:00:00Z"))

    def test_a_move_back_to_open_ends_a_claim(self):
        self.assertEqual(
            self.builder_of(("claim", "agent-a", "2026-12-09T09:00:00Z"),
                            ("move", "orchestrator", "2026-12-09T10:00:00Z", "in-progress -> open"),
                            ("claim", "agent-b", "2026-12-09T11:00:00Z")),
            ("agent-b", "2026-12-09T11:00:00Z"))

    def test_a_move_that_does_not_go_to_open_ends_nothing(self):
        self.assertEqual(
            self.builder_of(("claim", "agent-a", "2026-12-09T09:00:00Z"),
                            ("move", "orchestrator", "2026-12-09T10:00:00Z", "open -> in-progress"),
                            ("claim", "agent-b", "2026-12-09T11:00:00Z")),
            ("agent-a", "2026-12-09T09:00:00Z"))

    def test_a_release_by_another_agent_that_is_not_the_orchestrator_does_not_end_a_claim(self):
        self.assertEqual(
            self.builder_of(("claim", "agent-a", "2026-12-09T09:00:00Z"),
                            ("release", "agent-b", "2026-12-09T10:00:00Z", "not mine")),
            ("agent-a", "2026-12-09T09:00:00Z"))

    def test_a_release_ends_only_the_claims_before_it(self):
        self.assertEqual(
            self.builder_of(("release", "agent-a", "2026-12-09T08:00:00Z", "early"),
                            ("claim", "agent-a", "2026-12-09T09:00:00Z")),
            ("agent-a", "2026-12-09T09:00:00Z"))

    def test_a_claim_after_its_own_release_is_live_again(self):
        self.assertEqual(
            self.builder_of(("claim", "agent-a", "2026-12-09T09:00:00Z"),
                            ("release", "agent-a", "2026-12-09T10:00:00Z", "gave up"),
                            ("claim", "agent-a", "2026-12-09T11:00:00Z")),
            ("agent-a", "2026-12-09T11:00:00Z"))

    def test_with_equal_created_times_the_smaller_comment_id_is_earlier(self):
        board = work_board(plan_status="In Progress")
        cases.find(board, "ENG-2")["comments"] = []
        same = "2026-12-09T09:00:00.000Z"
        cases.add_comment(board, "ENG-2", "claim", "agent-b", "2026-12-09T09:00:00Z", id="c-2", created_at=same)
        cases.add_comment(board, "ENG-2", "claim", "agent-a", "2026-12-09T09:00:00Z", id="c-1", created_at=same)

        self.assertEqual(plan_row(board)["claimed_by"], "agent-a")

    def test_newer_is_the_linear_created_time_and_never_the_time_in_the_line(self):
        board = work_board(plan_status="In Progress")
        cases.find(board, "ENG-2")["comments"] = []
        cases.add_comment(board, "ENG-2", "claim", "agent-a", "2026-12-09T09:00:00Z",
                          id="c-1", created_at="2026-12-09T09:00:00.000Z")
        # the line says the release is later, Linear says it was created before the claim: it ends nothing
        cases.add_comment(board, "ENG-2", "release", "agent-a", "2026-12-09T12:00:00Z", "early",
                          id="c-2", created_at="2026-12-09T08:00:00.000Z")

        self.assertEqual(plan_row(board)["claimed_by"], "agent-a")

    def test_when_every_claim_is_ended_a_plan_in_progress_has_no_builder_and_is_a_breach(self):
        board = work_board(plan_status="In Progress")
        cases.find(board, "ENG-2")["comments"] = []
        cases.add_comment(board, "ENG-2", "claim", "agent-a", "2026-12-09T09:00:00Z")
        cases.add_comment(board, "ENG-2", "release", "agent-a", "2026-12-09T10:00:00Z", "gave up")

        row = plan_row(board)

        self.assertEqual((row["claimed_by"], row["started_at"]), (None, None))
        self.assertIn(("C3.a", "plan-moved-no-builder", "ENG-2"), cases.breach_pairs(cases.output(board)))

    def test_a_plan_with_no_claim_has_no_builder(self):
        board = work_board(plan_status="In Progress")
        cases.find(board, "ENG-2")["comments"] = []

        row = plan_row(board)

        self.assertEqual((row["claimed_by"], row["started_at"]), (None, None))
        self.assertEqual(cases.output(board)["plans_running"][0]["claimed_by"], "-")

    def test_an_open_plan_has_no_builder_even_when_it_still_has_a_claim_comment(self):
        board = work_board(plan_status="Todo")
        cases.add_comment(board, "ENG-2", "claim", "developer", "2026-12-09T09:00:00Z")

        row = plan_row(board)

        self.assertEqual((row["claimed_by"], row["started_at"]), (None, None))

    def test_the_comments_of_other_kinds_do_not_make_a_builder(self):
        board = work_board(plan_status="In Progress")
        cases.find(board, "ENG-2")["comments"] = []
        cases.add_comment(board, "ENG-2", "log", "someone", "2026-12-09T09:00:00Z", "worked")
        cases.add_comment(board, "ENG-2", "finish", "someone", "2026-12-09T10:00:00Z", "done")

        self.assertIsNone(plan_row(board)["claimed_by"])


def ids_of(rows):
    return [row["id"] for row in rows]


def cancelled_board():
    board = cases.blank_board()
    cases.add_goal(board, "Goal")
    cases.add_project(board, "P-ENG-1", "Goal")
    cases.add_requirement(board, "ENG-1", "P-ENG-1", "Todo")
    cases.add_plan(board, "ENG-2", "ENG-1", "Canceled")
    return board


class CancelReasonTest(guard.GuardedTestCase):
    """REQ-120 criterion 11: the cancel reason is the text of the newest cancel comment; blank is none."""

    def reasons(self, board, row):
        return [line["row"] for _id, line in cases.breach_lines(cases.output(board), "cancelled-no-reason")
                if line["row"] == row]

    def test_a_cancel_comment_with_a_reason_is_a_reason(self):
        board = cancelled_board()
        cases.add_comment(board, "ENG-2", "cancelled", "orchestrator", "2026-12-09T09:00:00Z", "not wanted")

        self.assertEqual(self.reasons(board, "ENG-2"), [])

    def test_a_cancelled_row_with_no_cancel_comment_has_no_reason(self):
        self.assertEqual(self.reasons(cancelled_board(), "ENG-2"), ["ENG-2"])

    def test_a_blank_reason_reads_as_no_reason(self):
        for text in ("", "   "):
            board = cancelled_board()
            cases.add_raw_comment(board, "ENG-2", "guild:cancelled orchestrator 2026-12-09T09:00:00Z" + (" " + text if text else ""))
            with self.subTest(text=text):
                self.assertEqual(self.reasons(board, "ENG-2"), ["ENG-2"])

    def test_the_newest_cancel_comment_counts_so_a_newer_blank_one_removes_the_reason(self):
        board = cancelled_board()
        cases.add_comment(board, "ENG-2", "cancelled", "orchestrator", "2026-12-09T09:00:00Z", "a reason")
        cases.add_comment(board, "ENG-2", "cancelled", "orchestrator", "2026-12-09T10:00:00Z", "")

        self.assertEqual(self.reasons(board, "ENG-2"), ["ENG-2"])

    def test_a_newer_cancel_comment_with_a_reason_replaces_an_older_blank_one(self):
        board = cancelled_board()
        cases.add_comment(board, "ENG-2", "cancelled", "orchestrator", "2026-12-09T09:00:00Z", "")
        cases.add_comment(board, "ENG-2", "cancelled", "orchestrator", "2026-12-09T10:00:00Z", "the real reason")

        self.assertEqual(self.reasons(board, "ENG-2"), [])

    def test_only_a_cancelled_comment_gives_a_reason_not_a_closed_or_a_move_comment(self):
        board = cancelled_board()
        cases.add_comment(board, "ENG-2", "closed", "orchestrator", "2026-12-09T09:00:00Z", "it is closed")
        cases.add_comment(board, "ENG-2", "move", "orchestrator", "2026-12-09T09:00:00Z", "open -> cancelled why")

        self.assertEqual(self.reasons(board, "ENG-2"), ["ENG-2"])

    def test_the_reason_of_a_goal_is_read_from_the_comments_of_the_initiative(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal", "Planned", cancelled=True)
        self.assertEqual(self.reasons(board, "Goal"), ["Goal"])

        cases.add_comment(board, "Goal", "cancelled", "orchestrator", "2026-12-09T09:00:00Z", "dropped")

        self.assertEqual(self.reasons(board, "Goal"), [])

    def test_a_row_that_is_not_cancelled_needs_no_reason(self):
        board = cases.clean_board()

        self.assertNotIn("cancelled-no-reason", cases.breach_names(cases.output(board)))


# ---- parents ---------------------------------------------------------------------------------------------

class ParentTest(guard.GuardedTestCase):
    """REQ-120 criterion 12: a parent that is not in the input is a breach and never a crash."""

    def test_a_row_knows_its_parent_by_the_linear_identifier(self):
        result = cases.output(cases.clean_board())

        self.assertEqual(row_of(result, "plans", "ENG-2")["requirement_id"], "ENG-1")
        self.assertEqual(row_of(result, "plans", "ENG-2")["project_id"], "P-ENG-1")
        self.assertEqual(row_of(result, "plans", "ENG-2")["goal_id"], "Onboarding")
        self.assertEqual(row_of(result, "requirements", "ENG-1")["project_id"], "P-ENG-1")
        self.assertEqual(row_of(result, "projects", "P-ENG-1")["goal_id"], "Onboarding")
        self.assertEqual(row_of(result, "docs", "doc-0001")["project_id"], "P-ENG-1")
        self.assertEqual(row_of(result, "issues", "ENG-11")["plan_id"], "ENG-8")

    def test_a_missing_parent_is_a_g1_breach_on_every_level_and_the_run_goes_on(self):
        for row_id, kind, name in (("ENG-19", "parent", "plan.requirement_id"),
                                   ("ENG-18", "project", "requirement.project_id"),
                                   ("P-ENG-5", "initiative", "project.goal_id"),
                                   ("doc-0003", "project", "doc.project_id"),
                                   ("ENG-20", "project", "issue.project_id"),
                                   ("ENG-20", "requirement", "issue.requirement_id"),
                                   ("ENG-20", "plan", "issue.plan_id"),
                                   ("ENG-11", "fix_plan", "issue.fix_plan_id")):
            board = cases.clean_board()
            cases.find(board, row_id)[kind] = "NOT-THERE-1"
            with self.subTest(row=row_id, link=kind):
                result = cases.output(board)

                self.assertIn(("G1", name, row_id), cases.breach_pairs(result))

    def test_a_row_with_no_parent_at_all_is_a_breach_too_where_a_parent_is_required(self):
        board = cases.clean_board()
        del cases.find(board, "ENG-18")["project"]
        del cases.find(board, "P-ENG-5")["initiative"]

        result = cases.output(board)

        self.assertIn(("G1", "requirement.project_id", "ENG-18"), cases.breach_pairs(result))
        self.assertIn(("G1", "project.goal_id", "P-ENG-5"), cases.breach_pairs(result))

    def test_a_plan_whose_requirement_is_a_plan_is_not_a_plan_of_a_requirement(self):
        board = cases.clean_board()
        cases.find(board, "ENG-19")["parent"] = "ENG-16"

        self.assertIn(("G1", "plan.requirement_id", "ENG-19"), cases.breach_pairs(cases.output(board)))

    def test_the_lists_do_not_crash_on_rows_with_missing_parents(self):
        board = cases.clean_board()
        for row_id, key in (("ENG-19", "parent"), ("ENG-18", "project"), ("P-ENG-4", "initiative")):
            cases.find(board, row_id)[key] = "NOT-THERE-1"

        code, out, err = cases.run(board)

        self.assertEqual((code, err), (0, ""))

    def test_a_plan_of_a_missing_requirement_is_in_no_plan_list_that_needs_a_project(self):
        board = cases.clean_board()
        cases.find(board, "ENG-19")["parent"] = "ENG-404"

        result = cases.output(board)

        self.assertNotIn("ENG-19", ids_of(result["plans_ready"]) + ids_of(result["plans_blocked"]))
        self.assertIsNone(row_of(result, "plans", "ENG-19")["project_id"])


class DocumentStatusTest(guard.GuardedTestCase):
    """The Document words of REQ-120 criterion 12 and linear.md 1.7: no status reads as current, a
    superseded mark reads as superseded."""

    def test_a_document_without_a_status_is_current_and_one_with_a_mark_is_superseded(self):
        result = cases.output(cases.clean_board())

        self.assertEqual(row_of(result, "docs", "doc-0003")["status"], "current")
        self.assertEqual(row_of(result, "docs", "doc-0001")["status"], "superseded")
        self.assertEqual(row_of(result, "docs", "doc-0002")["status"], "current")

    def test_a_status_that_is_not_draft_current_or_rejected_is_a_breach(self):
        board = cases.clean_board()
        cases.find(board, "doc-0003")["status"] = "published"

        result = cases.output(board)

        self.assertEqual(reasons_for(result, "doc.status", "doc-0003"), ["'published'"])

    def test_draft_and_rejected_are_read_as_written(self):
        board = cases.clean_board()
        cases.find(board, "doc-0003")["status"] = "draft"
        cases.find(board, "doc-0005")["status"] = "rejected"

        result = cases.output(board)

        self.assertEqual(row_of(result, "docs", "doc-0003")["status"], "draft")
        self.assertEqual(row_of(result, "docs", "doc-0005")["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
