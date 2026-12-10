"""Unit tests of the breach report of `linear_board.py` (REQ-144, REQ-154, REQ-155, REQ-156, and REQ-159
criteria 1 and 4: one case for each breach name, and a clean board with no breach).

The table `CASES` has one row for each breach name of the script's `BREACHES` constant:
`(invariant id, breach name, row it names, the one change that causes it, the other breaches that change
implies)`. A case builds the clean board (the sample fixture), makes the one change, runs the script and checks
two things: the named breach is on the named row, and the only other breaches are the ones the row lists. An
unrelated breach fails the case. The cases that follow the table are the ones the requirements name.
The rows are mocked: nothing reaches the network. `test_linear_board_breach_list.py` imports `CASES`.
"""
import copy
import json
import unittest

import linear_board_cases as cases
import linear_test_guard as guard

SCRIPT = cases.load_script()

BREACH_KEYS = [(entry["id"], entry["breach"]) for entry in SCRIPT.BREACHES]


# ---- the changes ---------------------------------------------------------------------------------------

def edit(row_id, **fields):
    """Set some top-level fields of a row."""
    def change(board):
        cases.find(board, row_id).update(fields)
    return change


def record(project_id, **fields):
    """Set some lines of the Guild record of a project."""
    def change(board):
        for field, value in fields.items():
            cases.set_record_field(cases.find(board, project_id), field, value)
    return change


def unlabel(row_id, *names):
    def change(board):
        row = cases.find(board, row_id)
        row["labels"] = [label for label in row["labels"] if label not in names]
    return change


def label(row_id, *names):
    def change(board):
        cases.find(board, row_id)["labels"] += list(names)
    return change


def status(row_id, word):
    """Set a row to a guild word (one that exists at its level)."""
    def change(board):
        cases.set_guild_status(board, row_id, word)
    return change


def linear(row_id, text, labels=None):
    def change(board):
        cases.set_status(board, row_id, text, labels)
    return change


def comments_of(row_id, keep=lambda body: False):
    def change(board):
        row = cases.find(board, row_id)
        row["comments"] = [item for item in row["comments"] if keep(item["body"])]
    return change


def add_comment(row_id, kind, agent, time, text=""):
    def change(board):
        cases.add_comment(board, row_id, kind, agent, time, text)
    return change


def relation(row_id, kind, other):
    def change(board):
        cases.add_relation(board, row_id, kind, other)
    return change


def drop(*row_ids):
    def change(board):
        for row_id in row_ids:
            cases.drop_row(board, row_id)
    return change


def finish_plan(plan_id, agent="developer"):
    """A plan that is done, with its claim and its log (so the plan itself is healthy)."""
    def change(board):
        cases.set_guild_status(board, plan_id, "done")
        plan = cases.find(board, plan_id)
        plan["comments"] = []
        cases.add_comment(board, plan_id, "claim", agent, "2026-12-09T10:00:00Z")
        cases.add_comment(board, plan_id, "log", agent, "2026-12-09T10:30:00Z", "Wrote the code")
    return change


def running_plan(plan_id, agent="developer"):
    def change(board):
        cases.set_guild_status(board, plan_id, "in-progress")
        cases.find(board, plan_id)["comments"] = []
        cases.add_comment(board, plan_id, "claim", agent, "2026-12-09T10:00:00Z")
    return change


def cancel_with_reason(row_id):
    def change(board):
        cases.set_guild_status(board, row_id, "cancelled")
        cases.add_comment(board, row_id, "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "no longer wanted")
    return change


def also(*changes):
    """Several changes, in order."""
    def change(board):
        for item in changes:
            item(board)
    return change


def doc(doc_id, **fields):
    def change(board):
        cases.find(board, doc_id).update(fields)
    return change


def copy_row(row_id, copies=1):
    """Add `copies` more rows with the same `id` to the list of the row."""
    def change(board):
        row = cases.find(board, row_id)
        for _ in range(copies):
            board[cases.list_of(board, row_id)].append(copy.deepcopy(row))
    return change


def replaces(claimer_id, old_id, **fields):
    """The claimer says `Supersedes:` and the address of the old document (read from the board)."""
    def change(board):
        address = cases.find(board, old_id)["url"]
        cases.find(board, claimer_id).update(content="Text.\n\nSupersedes: " + address, **fields)
    return change


# A name from the other group written once: the breaches a change implies besides its own.
G6_UNAPPROVED = ("G6", "plan-moved-in-unapproved-project")


# Each case: (invariant id, breach, row, change, other breaches the change implies).
CASES = [
    # G1 referential health
    ("G1", "project.goal_id", "P-IMA-7", edit("P-IMA-7", initiative="No such goal"), ()),
    ("G1", "requirement.project_id", "IMA-27", edit("IMA-27", project="P-IMA-404"), ()),
    ("G1", "plan.requirement_id", "IMA-28", edit("IMA-28", parent="IMA-404"), ()),
    ("G1", "project_dependency.depends_on", "P-IMA-5", record("P-IMA-5", depends_on="P-IMA-404"), ()),
    ("G1", "plan_dependency.depends_on", "IMA-26", relation("IMA-26", "blocked-by", "IMA-404"), ()),
    ("G1", "issue.project_id", "IMA-20", edit("IMA-20", project="P-IMA-404"), (("G8", "issue-outside-project"),)),
    ("G1", "issue.requirement_id", "IMA-20", edit("IMA-20", requirement="IMA-404"), ()),
    ("G1", "issue.plan_id", "IMA-20", edit("IMA-20", plan="IMA-404"), ()),
    ("G1", "issue.fix_plan_id", "IMA-20", edit("IMA-20", fix_plan="IMA-404"), ()),
    ("G1", "doc.project_id", "doc-0004", doc("doc-0004", project="P-IMA-404"), ()),
    ("G1", "duplicate-id", "Plan the export", copy_row("Plan the export"), ()),
    # G2 vocabulary
    ("G2", "goal.status", "Plan the export", edit("Plan the export", status="Weird"), ()),
    ("G2", "project.status", "P-IMA-7", edit("P-IMA-7", status="Weird"), ()),
    ("G2", "project.shape", "P-IMA-7", record("P-IMA-7", shape="wide"), ()),
    ("G2", "requirement.status", "IMA-27", edit("IMA-27", status="Weird"), ()),
    ("G2", "plan.status", "IMA-28", edit("IMA-28", status="Weird"), ()),
    ("G2", "plan.kind", "IMA-28", unlabel("IMA-28", "kind-build"), ()),
    ("G2", "issue.status", "IMA-20", edit("IMA-20", status="Weird"), ()),
    ("G2", "issue.source", "IMA-20", unlabel("IMA-20", "source-execution"), ()),
    ("G2", "issue.severity", "IMA-20", label("IMA-20", "severity-minor"), ()),
    ("G2", "doc.kind", "doc-0004", doc("doc-0004", title="[nonsense][orca] A title"),
     (("G10", "doc-prefix-unreadable"), ("G10", "doc-without-tag"))),
    ("G2", "doc.status", "doc-0004", doc("doc-0004", status="weird"), ()),
    ("G2", "priority", "P-IMA-7", record("P-IMA-7", priority="9"), ()),
    ("G2", "review_rounds", "P-IMA-7", record("P-IMA-7", review_rounds="two"), ()),
    ("G2", "record-unreadable", "P-IMA-7", edit("P-IMA-7", description="Text.\n\n```guild-record\nmood: happy\n```"), ()),
    ("G2", "comment-grammar", "IMA-28",
     lambda board: cases.add_raw_comment(board, "IMA-28", "guild:claim Bad 2026-12-10T09:00:00Z"), ()),
    # G3 identifier format
    ("G3", "identifier", "XYZ-9", lambda board: cases.add_requirement(board, "XYZ-9", "P-IMA-7"), ()),
    # G4 approval and review stamps
    ("G4", "approved-without-who-or-when", "P-IMA-4", record("P-IMA-4", approved_by=None, approved_at=None),
     (G6_UNAPPROVED,)),
    ("G4", "approval-half-written", "P-IMA-7", record("P-IMA-7", approved_by="user"), ()),
    ("G4", "approver-unknown", "P-IMA-4", record("P-IMA-4", approved_by="someone"), ()),
    ("G4", "review-half-written", "P-IMA-7", record("P-IMA-7", reviewed_at="2026-12-09T15:00:00Z", review_rounds="1"),
     (("G4", "reviewed-before-done"),)),
    ("G4", "reviewed-before-done", "P-IMA-4",
     record("P-IMA-4", reviewed_by="reviewer", reviewed_at="2026-12-09T15:00:00Z", review_rounds="1"), ()),
    ("G4", "reviewed-without-a-round", "P-IMA-1", record("P-IMA-1", review_rounds="0"), ()),
    ("G4", "more-than-two-rounds", "P-IMA-1", record("P-IMA-1", review_rounds="3"), ()),
    ("G4", "documented-before-reviewed", "P-IMA-4", record("P-IMA-4", documented_at="2026-12-09T16:00:00Z"), ()),
    ("G4", "bad-timestamp", "P-IMA-1", record("P-IMA-1", approved_at="yesterday"), ()),
    # G5 the roll-up agrees, and cancelled work
    ("G5", "requirement-done-plan-not-done", "IMA-1", status("IMA-3", "in-progress"), ()),
    ("G5", "requirement-done-no-plans", "IMA-29", cancel_with_reason("IMA-30"),
     (("C1.a", "requirement-without-plan"),)),
    ("G5", "requirement-open-plan-running", "IMA-18", running_plan("IMA-19"), ()),
    ("G5", "requirement-not-closed", "IMA-18", finish_plan("IMA-19"), ()),
    ("G5", "project-done-requirement-not-done", "P-IMA-1", status("IMA-1", "open"),
     (("G5", "requirement-not-closed"), ("G5", "project-done-no-requirements"))),
    ("G5", "project-done-no-requirements", "P-IMA-8", cancel_with_reason("IMA-29"),
     (("C1.a", "project-without-requirement"),)),
    ("G5", "project-not-closed", "P-IMA-1", status("P-IMA-1", "in-progress"), (("G4", "reviewed-before-done"),)),
    ("G5", "goal-open-project-started", "Plan the export",
     also(status("P-IMA-10", "in-progress"), record("P-IMA-10", approved_by="user", approved_at="2026-12-08T09:00:00Z")),
     ()),
    ("G5", "goal-done-project-not-done", "Onboarding", linear("Onboarding", "Completed"),
     (("G5", "for-human-review-unsound"),)),
    ("G5", "cancelled-parent-live-child", "P-IMA-9", status("IMA-31", "open"), ()),
    ("G5", "issue-open-on-cancelled-work", "IMA-20", cancel_with_reason("IMA-17"), ()),
    ("G5", "for-human-review-unsound", "P-IMA-2", record("P-IMA-2", documented_at=None), ()),
    # G6 no plan out of turn
    ("G6", "plan-out-of-turn", "IMA-26", running_plan("IMA-26"),
     (G6_UNAPPROVED, ("G5", "requirement-open-plan-running"))),
    ("G6", "plan-moved-in-unapproved-project", "IMA-26", finish_plan("IMA-26"), (("G5", "requirement-not-closed"),)),
    # G7 reviewer independence
    ("G7", "reviewer-built-a-plan", "P-IMA-1", record("P-IMA-1", reviewed_by="developer"),
     (("G7", "reviewer-is-not-a-reviewer"),)),
    ("G7", "reviewer-is-not-a-reviewer", "P-IMA-1", record("P-IMA-1", reviewed_by="alice"), ()),
    ("G7", "builder-named-reviewer", "IMA-2", add_comment("IMA-2", "claim", "code-reviewer", "2026-12-01T09:00:00Z"), ()),
    # G8 issue consistency
    ("G8", "issue-outside-project", "IMA-20", edit("IMA-20", project="P-IMA-3"), ()),
    ("G8", "fix-plan-outside-project", "IMA-20", edit("IMA-20", fix_plan="IMA-10"), ()),
    ("G8", "fix-plan-not-a-fix", "IMA-20", edit("IMA-20", fix_plan="IMA-16"), ()),
    ("G8", "fix-plan-without-issue", "IMA-10", edit("IMA-11", fix_plan=None), ()),
    ("G8", "issue-open-fix-done", "IMA-11", finish_plan("IMA-10"), (("G5", "requirement-not-closed"),)),
    ("G8", "issue-done-fix-not-done", "IMA-11", status("IMA-11", "done"), ()),
    # G9 cancel reason
    ("G9", "cancelled-no-reason", "IMA-4", comments_of("IMA-4"), ()),
    # G10 library integrity
    ("G10", "doc-before-review", "doc-0004", doc("doc-0004", project="P-IMA-4"), ()),
    ("G10", "doc-without-tag", "doc-0004", doc("doc-0004", title="No prefix at all"), (("G10", "doc-prefix-unreadable"),)),
    ("G10", "doc-empty-body", "doc-0004", doc("doc-0004", content="   "), ()),
    ("G10", "superseded-doc-still-live", "doc-0004",
     replaces("doc-0003", "doc-0004"), ()),
    ("G10", "superseded-without-edge", "doc-0004",
     doc("doc-0004", content="Text.\n\nSuperseded by: " + cases.doc_url("other-0099")), ()),
    ("G10", "doc-prefix-unreadable", "doc-0004", doc("doc-0004", title="[decision] no keywords"),
     (("G10", "doc-without-tag"),)),
    # C1.a fully written
    ("C1.a", "project-without-requirement", "P-IMA-6", drop("IMA-25", "IMA-26"), ()),
    ("C1.a", "requirement-without-plan", "IMA-25", drop("IMA-26"), ()),
    ("C1.a", "plan-without-capability", "IMA-26", unlabel("IMA-26", "capability-implement"), ()),
    ("C1.a", "requirement-without-body", "IMA-25", edit("IMA-25", description=""), ()),
    ("C1.a", "plan-without-body", "IMA-26", edit("IMA-26", description=""), ()),
    # C1.b dependencies stay inside their level
    ("C1.b", "plan-dependency-crosses-project", "IMA-26", relation("IMA-26", "blocked-by", "IMA-34"), ()),
    ("C1.b", "plan-dependency-cycle", "IMA-23", relation("IMA-23", "blocked-by", "IMA-24"), ()),
    ("C1.b", "project-dependency-cycle", "P-IMA-4", record("P-IMA-4", depends_on="P-IMA-5"), ()),
    # C3.a a plan carries its builder
    ("C3.a", "plan-moved-no-builder", "IMA-14", comments_of("IMA-14"), ()),
    ("C3.a", "plan-open-with-claim", "IMA-16", add_comment("IMA-16", "claim", "developer", "2026-12-10T08:00:00Z"), ()),
    ("C3.a", "plan-done-no-log", "IMA-13", comments_of("IMA-13", lambda body: body.startswith("guild:claim")), ()),
]


def run_case(change):
    board = cases.clean_board()
    change(board)
    return cases.output(board)


def pairs_of(result):
    return {(check_id, line["breach"], line["row"]) for check_id, lines in result["breaches"].items()
            for line in lines}


def names_of(result):
    return {(check_id, name) for check_id, name, _row in pairs_of(result)}


def lines_of(result, name):
    return [line for lines in result["breaches"].values() for line in lines if line["breach"] == name]


def fired_names():
    """Every (id, breach) that the table fires: used by the breach list test."""
    fired = set()
    for check_id, name, row, change, _also in CASES:
        fired |= names_of(run_case(change))
    return fired


class CleanBoardTest(guard.GuardedTestCase):
    """REQ-159 criterion 4: the clean board has no breach."""

    def setUp(self):
        super().setUp()
        self.result = cases.output(cases.clean_board())

    def test_the_clean_board_is_ok_and_every_checked_group_is_an_empty_list(self):
        self.assertTrue(self.result["ok"])
        self.assertEqual(self.result["checked"], [check_id for check_id, _check in SCRIPT.CHECKS])
        self.assertEqual(list(self.result["breaches"]), self.result["checked"])
        for check_id, lines in self.result["breaches"].items():
            self.assertEqual(lines, [], check_id)

    def test_what_is_not_checked_is_listed_and_every_entry_says_why(self):
        not_checked = self.result["not_checked"]

        self.assertTrue(not_checked)
        for entry in not_checked:
            self.assertEqual(sorted(entry), ["id", "reason"])
            self.assertTrue(entry["reason"].strip())
        self.assertEqual(not_checked, list(SCRIPT.NOT_CHECKED))

    def test_no_breach_of_the_table_is_present_on_the_clean_board(self):
        present = names_of(self.result)

        for check_id, name, _row, _change, _also in CASES:
            self.assertNotIn((check_id, name), present)

    def test_the_table_has_exactly_one_case_for_each_name_of_the_breach_constant(self):
        table = [(check_id, name) for check_id, name, _row, _change, _also in CASES]

        self.assertEqual(sorted(table), sorted(BREACH_KEYS))
        self.assertEqual(len(table), len(set(table)))
        self.assertEqual(len(table), 77)

    def test_every_other_breach_a_case_lists_is_a_real_name(self):
        for check_id, name, _row, _change, implied in CASES:
            for other in implied:
                self.assertIn(other, BREACH_KEYS, (check_id, name))


class OneCasePerBreachNameTest(guard.GuardedTestCase):
    """REQ-144, REQ-154, REQ-155 and REQ-156: each name fires on the expected row and on nothing unrelated."""

    def test_each_case_fires_its_breach_on_its_row_and_only_the_breaches_it_implies(self):
        for check_id, name, row, change, implied in CASES:
            with self.subTest(breach=name, check=check_id):
                result = run_case(change)

                self.assertIn((check_id, name, row), pairs_of(result))
                self.assertFalse(result["ok"])
                self.assertEqual(names_of(result) - {(check_id, name)}, set(implied))

    def test_a_breach_is_listed_under_its_own_invariant_id(self):
        for check_id, name, _row, change, _implied in CASES:
            with self.subTest(breach=name):
                result = run_case(change)

                self.assertIn(name, [line["breach"] for line in result["breaches"][check_id]])

    def test_every_line_has_a_breach_a_row_and_a_detail_that_are_all_text(self):
        for _check_id, name, _row, change, _implied in CASES:
            with self.subTest(breach=name):
                for lines in run_case(change)["breaches"].values():
                    for line in lines:
                        self.assertEqual(list(line), ["breach", "row", "detail"])
                        self.assertTrue(all(isinstance(value, str) for value in line.values()))


class ReportShapeTest(guard.GuardedTestCase):
    """REQ-144: the shape of the report."""

    def board(self):
        board = cases.clean_board()
        edit("IMA-28", status="Weird")(board)
        unlabel("IMA-28", "kind-build")(board)
        edit("P-IMA-7", status="Weird")(board)
        record("P-IMA-1", review_rounds="3")(board)
        return board

    def test_a_row_with_two_faults_gives_two_lines(self):
        result = cases.output(self.board())

        mine = [line for line in result["breaches"]["G2"] if line["row"] == "IMA-28"]

        self.assertEqual(sorted(line["breach"] for line in mine), ["plan.kind", "plan.status"])

    def test_the_lines_of_a_group_are_ordered_by_breach_then_row_then_detail(self):
        result = cases.output(self.board())

        for check_id, lines in result["breaches"].items():
            keys = [(line["breach"], line["row"], line["detail"]) for line in lines]
            self.assertEqual(keys, sorted(keys), check_id)

    def test_two_runs_on_the_same_board_give_the_same_report(self):
        board = self.board()

        self.assertEqual(cases.output(board)["breaches"], cases.output(board)["breaches"])
        self.assertEqual(cases.run_json(board)["breaches"], cases.output(board)["breaches"])

    def test_the_report_does_not_depend_on_the_order_of_the_input_rows(self):
        board, shuffled = self.board(), self.board()
        for key in ("initiatives", "projects", "issues", "documents"):
            shuffled[key].reverse()

        self.assertEqual(cases.output(shuffled)["breaches"], cases.output(board)["breaches"])

    def test_the_report_does_not_change_the_input(self):
        board = self.board()
        before = repr(board)

        cases.output(board)

        self.assertEqual(repr(board), before)

    def test_ok_is_false_when_any_group_has_a_line_and_true_only_when_all_are_empty(self):
        result = cases.output(self.board())

        self.assertFalse(result["ok"])
        self.assertTrue(any(result["breaches"].values()))

    def test_a_breach_group_that_is_checked_is_always_present_even_when_empty(self):
        result = cases.output(self.board())

        self.assertEqual(set(result["breaches"]), set(result["checked"]))
        self.assertEqual(result["breaches"]["G9"], [])


class G1Test(guard.GuardedTestCase):
    """REQ-154 G1: each reference names a row of the right kind."""

    def test_a_board_with_no_goal_gives_a_breach_for_every_project_and_the_other_sections_still_print(self):
        board = cases.clean_board()
        board["initiatives"] = []

        result = cases.output(board)

        flagged = {row for check_id, name, row in pairs_of(result) if name == "project.goal_id"}
        self.assertEqual(flagged, {row["id"] for row in board["projects"]})
        self.assertFalse(result["ok"])
        for section in ("plans_ready", "plans_blocked", "projects_ready", "open_issues", "moves", "rows"):
            self.assertIn(section, result)
        self.assertEqual([row["id"] for row in result["plans_ready"]], ["IMA-10", "IMA-16", "IMA-19"])

    def test_a_cancelled_row_whose_parent_is_missing_is_still_a_breach(self):
        board = cases.clean_board()
        edit("IMA-32", parent="IMA-404")(board)
        edit("P-IMA-9", initiative="No such goal")(board)

        pairs = pairs_of(cases.output(board))

        self.assertIn(("G1", "plan.requirement_id", "IMA-32"), pairs)
        self.assertIn(("G1", "project.goal_id", "P-IMA-9"), pairs)

    def test_a_row_that_names_a_row_of_the_wrong_kind_is_a_breach(self):
        board = cases.clean_board()
        edit("IMA-28", parent="P-IMA-7")(board)
        edit("IMA-20", fix_plan="IMA-27")(board)
        edit("doc-0004", project="IMA-1")(board)

        pairs = pairs_of(cases.output(board))

        self.assertIn(("G1", "plan.requirement_id", "IMA-28"), pairs)
        self.assertIn(("G1", "issue.fix_plan_id", "IMA-20"), pairs)
        self.assertIn(("G1", "doc.project_id", "doc-0004"), pairs)

    def test_a_row_that_names_nothing_is_a_breach_only_where_a_parent_is_required(self):
        board = cases.clean_board()
        edit("P-IMA-7", initiative=None)(board)
        edit("IMA-20", plan=None, fix_plan=None)(board)
        edit("doc-0004", project=None)(board)

        pairs = pairs_of(cases.output(board))

        self.assertIn(("G1", "project.goal_id", "P-IMA-7"), pairs)
        self.assertEqual({row for check_id, name, row in pairs if check_id == "G1" and name != "project.goal_id"}, set())

    def test_the_detail_is_the_identifier_that_cannot_be_found(self):
        result = run_case(edit("IMA-20", plan="IMA-404"))

        self.assertEqual([line["detail"] for line in lines_of(result, "issue.plan_id")], ["IMA-404"])

    def test_a_blocker_that_is_missing_is_one_line_for_each_missing_identifier(self):
        board = cases.clean_board()
        relation("IMA-26", "blocked-by", "IMA-404")(board)
        relation("IMA-26", "blocked-by", "IMA-405")(board)

        lines = lines_of(cases.output(board), "plan_dependency.depends_on")

        self.assertEqual(sorted(line["detail"] for line in lines), ["IMA-404", "IMA-405"])


class G1DuplicateIdTest(guard.GuardedTestCase):
    """ISSUE-139: two rows of one input list with the same `id` are kept, and each repeated id is one line."""

    def assert_one_duplicate(self, board, row_id, detail):
        result = cases.output(board)

        self.assertEqual([(line["row"], line["detail"]) for line in lines_of(result, "duplicate-id")],
                         [(row_id, detail)])
        self.assertIn("duplicate-id", [line["breach"] for line in result["breaches"]["G1"]])
        self.assertFalse(result["ok"])

    def test_a_copied_initiative_row_is_one_line(self):
        board = cases.clean_board()
        copy_row("Plan the export")(board)

        self.assert_one_duplicate(board, "Plan the export", "initiatives 2 rows")

    def test_a_copied_project_row_is_one_line(self):
        board = cases.clean_board()
        copy_row("P-IMA-7")(board)

        self.assert_one_duplicate(board, "P-IMA-7", "projects 2 rows")

    def test_a_copied_document_row_is_one_line(self):
        board = cases.clean_board()
        copy_row("doc-0004")(board)

        self.assert_one_duplicate(board, "doc-0004", "documents 2 rows")

    def test_a_plan_with_the_identifier_of_a_requirement_is_caught_in_the_issues_list(self):
        board = cases.clean_board()
        cases.find(board, "IMA-28")["id"] = "IMA-27"

        self.assert_one_duplicate(board, "IMA-27", "issues 2 rows")

    def test_three_copies_of_one_row_are_one_line_with_three_rows(self):
        board = cases.clean_board()
        copy_row("P-IMA-7", copies=2)(board)

        self.assert_one_duplicate(board, "P-IMA-7", "projects 3 rows")

    def test_the_clean_sample_board_has_no_duplicate_id_line(self):
        self.assertEqual(lines_of(cases.output(cases.clean_board()), "duplicate-id"), [])

    def test_the_list_of_breaches_names_it_under_g1(self):
        code, out, err = cases.run(None, "--list-breaches")

        self.assertEqual((code, err), (0, ""))
        entries = json.loads(out)["breaches"]
        self.assertIn(("G1", "duplicate-id"), [(entry["id"], entry["breach"]) for entry in entries])

    def test_every_row_is_still_kept(self):
        board = cases.clean_board()
        copy_row("P-IMA-7")(board)

        rows = cases.output(board)["rows"]["projects"]

        self.assertEqual([row["id"] for row in rows].count("P-IMA-7"), 2)


class G3Test(guard.GuardedTestCase):
    """REQ-154 G3: identifier format `<team key>-<digits>`, compared as written."""

    def test_the_detail_names_the_team_key(self):
        result = run_case(lambda board: cases.add_requirement(board, "XYZ-9", "P-IMA-7"))

        self.assertEqual([line["detail"] for line in lines_of(result, "identifier")], ["team key IMA"])

    def test_a_requirement_plan_or_issue_with_a_bad_identifier_is_a_breach_and_a_good_one_is_not(self):
        board = cases.clean_board()
        cases.add_requirement(board, "IMA-", "P-IMA-7")
        cases.add_requirement(board, "IMA-12a", "P-IMA-7")
        cases.add_requirement(board, "ima-90", "P-IMA-7")
        cases.add_requirement(board, "IMA-91", "P-IMA-7")
        cases.add_issue(board, "BUG-1", "P-IMA-7")
        cases.add_plan(board, "7", "IMA-27")

        flagged = {row for check_id, name, row in pairs_of(cases.output(board)) if name == "identifier"}

        self.assertEqual(flagged, {"IMA-", "IMA-12a", "ima-90", "BUG-1", "7"})

    def test_a_project_a_goal_and_a_document_have_no_team_identifier_to_check(self):
        board = cases.clean_board()
        cases.add_goal(board, "Some goal name")
        cases.add_project(board, "Some project name", "Some goal name")
        cases.add_doc(board, "free-form-id")

        self.assertEqual([row for row in pairs_of(cases.output(board)) if row[1] == "identifier"], [])

    def test_the_team_key_is_read_as_the_input_gives_it(self):
        board = cases.clean_board()
        board["team"] = "OTHER"

        flagged = {row for check_id, name, row in pairs_of(cases.output(board)) if name == "identifier"}

        self.assertIn("IMA-1", flagged)


class G4Test(guard.GuardedTestCase):
    """REQ-154 G4: approval and review stamps."""

    def test_a_sent_back_project_with_review_stamps_does_not_fire_reviewed_before_done(self):
        result = cases.output(cases.clean_board())

        self.assertEqual(cases.output(cases.clean_board())["projects_sent_back"][0]["id"], "P-IMA-3")
        self.assertNotIn(("G4", "reviewed-before-done", "P-IMA-3"), pairs_of(result))

    def test_the_same_stamps_with_another_newest_move_comment_fire_it(self):
        board = cases.clean_board()
        add_comment("P-IMA-3", "move", "orchestrator", "2026-12-10T11:00:00Z", "done -> in-progress")(board)

        result = cases.output(board)

        self.assertIn(("G4", "reviewed-before-done", "P-IMA-3"), pairs_of(result))
        self.assertEqual(result["projects_sent_back"], [])

    def test_a_project_for_human_review_with_review_stamps_is_fine(self):
        result = cases.output(cases.clean_board())

        self.assertEqual([row["id"] for row in result["projects_for_human_review"]], ["P-IMA-2"])
        self.assertEqual(cases.find(cases.clean_board(), "P-IMA-2")["status"], "In Review")
        self.assertEqual([line for line in result["breaches"]["G4"] if line["row"] == "P-IMA-2"], [])

    def test_a_project_in_review_with_stamps_and_no_move_comment_does_not_fire_reviewed_before_done(self):
        board = cases.clean_board()
        comments_of("P-IMA-2", lambda body: "move" not in body)(board)

        self.assertNotIn(("G4", "reviewed-before-done", "P-IMA-2"), pairs_of(cases.output(board)))

    def test_a_running_project_with_stamps_and_no_move_into_review_fires_reviewed_before_done(self):
        board = cases.clean_board()
        linear("P-IMA-2", "In Progress")(board)
        comments_of("P-IMA-2", lambda body: "move" not in body)(board)

        result = cases.output(board)

        self.assertIn(("G4", "reviewed-before-done", "P-IMA-2"), pairs_of(result))
        self.assertEqual(result["projects_sent_back"][0]["id"], "P-IMA-3")

    def test_the_old_label_for_human_review_does_not_excuse_stamps_on_a_running_project_unknown_label(self):
        board = cases.clean_board()
        linear("P-IMA-2", "In Progress", ["for-human-review"])(board)
        comments_of("P-IMA-2", lambda body: "move" not in body)(board)

        result = cases.output(board)

        self.assertIn(("G4", "reviewed-before-done", "P-IMA-2"), pairs_of(result))
        self.assertNotIn(("G5", "for-human-review-unsound", "P-IMA-2"), pairs_of(result))
        self.assertEqual([row["id"] for row in result["projects_for_human_review"]], [])

    def test_a_sent_back_project_with_a_send_back_comment_does_not_fire_reviewed_before_done(self):
        board = cases.clean_board()

        self.assertIn("Send back:", cases.find(board, "P-IMA-3")["comments"][-1]["body"])
        self.assertNotIn(("G4", "reviewed-before-done", "P-IMA-3"), pairs_of(cases.output(board)))

    def test_a_draft_project_with_half_an_approval_is_a_breach_and_has_no_missing_approval(self):
        names = names_of(run_case(record("P-IMA-7", approved_by="user")))

        self.assertIn(("G4", "approval-half-written"), names)
        self.assertNotIn(("G4", "approved-without-who-or-when"), names)

    def test_a_draft_proposed_or_cancelled_project_needs_no_approval(self):
        result = cases.output(cases.clean_board())

        self.assertEqual({row["status"] for row in result["rows"]["projects"]} & {"draft", "proposed", "cancelled"},
                         {"draft", "proposed", "cancelled"})
        self.assertEqual(result["breaches"]["G4"], [])

    def test_a_project_past_draft_with_no_approval_is_a_breach_for_each_status(self):
        for word in ("approved", "in-progress", "done"):
            board = cases.clean_board()
            record("P-IMA-7", approved_by=None, approved_at=None)(board)
            status("P-IMA-7", word)(board)
            with self.subTest(status=word):
                self.assertIn(("G4", "approved-without-who-or-when", "P-IMA-7"), pairs_of(cases.output(board)))

    def test_the_approver_may_be_user_or_orchestrator(self):
        for who in ("user", "orchestrator"):
            with self.subTest(approver=who):
                self.assertNotIn(("G4", "approver-unknown"), names_of(run_case(record("P-IMA-4", approved_by=who))))

    def test_two_review_rounds_are_fine_and_three_are_a_breach(self):
        self.assertNotIn(("G4", "more-than-two-rounds"), names_of(run_case(record("P-IMA-1", review_rounds="2"))))
        self.assertIn(("G4", "more-than-two-rounds"), names_of(run_case(record("P-IMA-1", review_rounds="3"))))

    def test_a_stamp_that_is_not_a_utc_time_is_a_breach_for_each_of_the_three_stamps(self):
        for field in ("approved_at", "reviewed_at", "documented_at"):
            with self.subTest(field=field):
                lines = lines_of(run_case(record("P-IMA-1", **{field: "2026-13-45"})), "bad-timestamp")

                self.assertEqual([line["detail"] for line in lines], ["%s '2026-13-45'" % field])

    def test_a_comment_with_a_created_time_that_cannot_be_read_is_a_bad_timestamp(self):
        board = cases.clean_board()
        cases.add_comment(board, "IMA-28", "log", "developer", "2026-12-10T09:00:00Z", created_at="soon")

        self.assertIn(("G4", "bad-timestamp", "IMA-28"), pairs_of(cases.output(board)))


class G5Test(guard.GuardedTestCase):
    """REQ-154 G5: the roll-up agrees, and cancelled work."""

    def test_a_requirement_done_whose_plans_are_all_cancelled_has_no_done_plan(self):
        board = cases.scenario("in-progress", "in-progress", "done", ("cancelled", "cancelled"))
        for plan_id in ("IMA-2", "IMA-3"):
            cases.add_comment(board, plan_id, "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "dropped")

        self.assertIn(("G5", "requirement-done-no-plans", "IMA-1"), pairs_of(cases.output(board)))

    def test_a_project_done_whose_requirements_are_all_cancelled_has_no_done_requirement(self):
        board = cases.scenario("in-progress", "done", "cancelled", ("cancelled",))
        cases.add_comment(board, "IMA-1", "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "dropped")
        cases.add_comment(board, "IMA-2", "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "dropped")

        self.assertIn(("G5", "project-done-no-requirements", "P-IMA-1"), pairs_of(cases.output(board)))

    def test_a_requirement_with_one_done_plan_and_the_rest_cancelled_is_not_a_breach_when_done(self):
        board = cases.scenario("in-progress", "in-progress", "done", ("done", "cancelled"))
        cases.add_comment(board, "IMA-3", "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "dropped")

        names = names_of(cases.output(board))

        self.assertNotIn(("G5", "requirement-done-no-plans"), names)
        self.assertNotIn(("G5", "requirement-done-plan-not-done"), names)

    def test_criterion_7_the_last_plan_done_reports_the_breach_the_move_and_the_move_clears_it(self):
        board = cases.clean_board()
        finish_plan("IMA-19")(board)

        result = cases.output(board)

        self.assertIn(("G5", "requirement-not-closed", "IMA-18"), pairs_of(result))
        self.assertIn({"row": "IMA-18", "level": "requirement", "from": "open", "to": "done"}, result["moves"])

        cases.apply_moves(board, result["moves"])
        after = cases.output(board)

        self.assertNotIn(("G5", "requirement-not-closed", "IMA-18"), pairs_of(after))
        self.assertNotIn(("G5", "requirement-not-closed"), names_of(after))

    def test_a_project_not_closed_is_cleared_by_its_move_too(self):
        board = cases.scenario("in-progress", "in-progress", "done", ("done",))

        result = cases.output(board)

        self.assertIn(("G5", "project-not-closed", "P-IMA-1"), pairs_of(result))
        self.assertIn({"row": "P-IMA-1", "level": "project", "from": "in-progress", "to": "done"}, result["moves"])
        cases.apply_moves(board, result["moves"])
        self.assertEqual({row for row in names_of(cases.output(board)) if row[0] == "G5"}, set())

    def test_a_sent_back_project_with_all_requirements_done_is_not_project_not_closed(self):
        board = cases.scenario("in-progress", "in-progress", "done", ("done",), documented=True)
        cases.add_comment(board, "P-IMA-1", "move", "orchestrator", "2026-12-09T16:20:00Z", "done -> for-human-review")

        self.assertNotIn(("G5", "project-not-closed"), names_of(cases.output(board)))

    def test_a_complete_open_goal_is_not_a_breach_and_a_complete_standing_goal_is_not_one_either(self):
        for standing in (False, True):
            board = cases.scenario("open", "done", "done", ("done",), documented=True, standing=standing)
            with self.subTest(standing=standing):
                result = cases.output(board)

                self.assertEqual([row["id"] for row in result["goals_complete"]], ["Goal"])
                self.assertNotIn(("G5", "goal-open-project-started"), names_of(result))

    def test_the_sample_standing_goal_is_complete_and_the_board_has_no_breach(self):
        result = cases.output(cases.clean_board())

        self.assertEqual([row["id"] for row in result["goals_complete"]], ["Keep the lights on"])
        self.assertEqual(result["breaches"]["G5"], [])

    def test_an_open_goal_with_a_running_project_is_a_breach_and_so_is_a_done_one(self):
        board = cases.scenario("open", "in-progress", "in-progress", ("in-progress",))

        self.assertIn(("G5", "goal-open-project-started", "Goal"), pairs_of(cases.output(board)))

    def test_an_issue_open_on_cancelled_work_is_one_line_for_each_cancelled_level(self):
        board = cases.clean_board()
        for row_id in ("IMA-17", "IMA-12", "P-IMA-4"):
            cancel_with_reason(row_id)(board)

        result = cases.output(board)
        lines = [line for line in result["breaches"]["G5"]
                 if line["breach"] == "issue-open-on-cancelled-work" and line["row"] == "IMA-20"]

        self.assertEqual(sorted(line["detail"] for line in lines),
                         ["plan IMA-17", "project P-IMA-4", "requirement IMA-12"])

    def test_the_breach_and_the_list_name_the_same_issues(self):
        board = cases.clean_board()
        cancel_with_reason("IMA-17")(board)
        cases.add_issue(board, "IMA-40", "P-IMA-3", "IMA-7", "IMA-8", status="In Progress")
        cancel_with_reason("IMA-7")(board)

        result = cases.output(board)

        flagged = {row for check_id, name, row in pairs_of(result) if name == "issue-open-on-cancelled-work"}
        self.assertEqual(flagged, {row["id"] for row in result["issues_open_on_cancelled_work"]})
        self.assertEqual(flagged, {"IMA-11", "IMA-20", "IMA-40"})

    def test_a_done_or_wontfix_issue_on_cancelled_work_is_no_breach(self):
        board = cases.clean_board()
        cancel_with_reason("IMA-13")(board)

        self.assertNotIn(("G5", "issue-open-on-cancelled-work"), names_of(cases.output(board)))

    def test_a_done_child_under_a_cancelled_parent_is_no_breach(self):
        board = cases.clean_board()
        cancel_with_reason("IMA-1")(board)

        self.assertNotIn(("G5", "cancelled-parent-live-child"), names_of(cases.output(board)))

    def test_a_live_child_under_a_cancelled_goal_or_requirement_is_a_breach(self):
        goal = cases.scenario("cancelled", "in-progress", "cancelled", ("cancelled",))
        requirement = cases.scenario("in-progress", "in-progress", "cancelled", ("in-progress",))

        self.assertIn(("G5", "cancelled-parent-live-child", "Goal"), pairs_of(cases.output(goal)))
        self.assertIn(("G5", "cancelled-parent-live-child", "IMA-1"), pairs_of(cases.output(requirement)))

    def test_a_cancelled_row_fires_only_the_cancelled_breaches(self):
        board = cases.scenario("in-progress", "cancelled", "cancelled", ("cancelled",))
        for row_id in ("P-IMA-1", "IMA-1", "IMA-2"):
            cases.add_comment(board, row_id, "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "dropped")

        self.assertEqual(cases.output(board)["breaches"]["G5"], [])

    def test_the_for_human_review_breach_names_what_is_unsound(self):
        board = cases.clean_board()
        record("P-IMA-2", reviewed_by=None, reviewed_at=None, documented_at=None)(board)
        add_comment("P-IMA-2", "move", "orchestrator", "2026-12-10T09:00:00Z", "done -> in-progress")(board)
        status("IMA-5", "open")(board)
        linear("Onboarding", "Completed")(board)

        details = sorted(line["detail"] for line in cases.output(board)["breaches"]["G5"]
                         if line["breach"] == "for-human-review-unsound" and line["row"] == "P-IMA-2")

        self.assertIn("reviewed_by is missing", details)
        self.assertIn("reviewed_at is missing", details)
        self.assertIn("documented_at is missing", details)
        self.assertIn("goal Onboarding is done", details)
        self.assertIn("live requirement IMA-5", details)

    def test_a_project_in_review_with_one_stamp_missing_is_unsound_for_that_stamp_only(self):
        for field in ("reviewed_by", "reviewed_at", "documented_at"):
            board = cases.clean_board()
            record("P-IMA-2", **{field: None})(board)
            with self.subTest(missing=field):
                lines = [line for line in cases.output(board)["breaches"]["G5"]
                         if line["breach"] == "for-human-review-unsound"]

                self.assertEqual([(line["row"], line["detail"]) for line in lines],
                                 [("P-IMA-2", "%s is missing" % field)])

    def test_a_project_in_review_with_a_live_plan_or_a_live_requirement_is_unsound(self):
        board = cases.clean_board()
        status("IMA-5", "in-progress")(board)
        cases.add_plan(board, "IMA-90", "IMA-5", "In Progress")

        details = sorted(line["detail"] for line in cases.output(board)["breaches"]["G5"]
                         if line["breach"] == "for-human-review-unsound" and line["row"] == "P-IMA-2")

        self.assertEqual(details, ["live plan IMA-90", "live requirement IMA-5"])

    def test_a_project_in_review_under_a_cancelled_goal_is_unsound(self):
        board = cases.clean_board()
        marked = cases.blank_board()
        cases.add_goal(marked, "Onboarding", "Planned", cancelled=True)
        cases.find(board, "Onboarding")["description"] = marked["initiatives"][0]["description"]
        cases.add_comment(board, "Onboarding", "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "no longer wanted")

        details = [line["detail"] for line in cases.output(board)["breaches"]["G5"]
                   if line["breach"] == "for-human-review-unsound" and line["row"] == "P-IMA-2"]

        self.assertIn("goal Onboarding is cancelled", details)

    def test_the_sample_project_in_review_is_sound(self):
        result = cases.output(cases.clean_board())

        self.assertEqual([line for line in result["breaches"]["G5"] if line["breach"] == "for-human-review-unsound"],
                         [])

    def test_a_running_project_with_the_old_label_is_never_unsound_unknown_label(self):
        board = cases.clean_board()
        linear("P-IMA-2", "In Progress", ["for-human-review"])(board)
        record("P-IMA-2", documented_at=None)(board)

        self.assertNotIn(("G5", "for-human-review-unsound"), names_of(cases.output(board)))

    def test_a_renamed_in_review_status_is_unsound_when_a_stamp_is_missing(self):
        board = cases.clean_board()
        linear("P-IMA-2", "Waiting for review")(board)
        board["names"] = dict(board["names"], status_project_in_review="Waiting for review")
        record("P-IMA-2", documented_at=None)(board)

        self.assertIn(("G5", "for-human-review-unsound", "P-IMA-2"), pairs_of(cases.output(board)))

    def test_in_review_with_the_label_proposed_is_a_vocabulary_breach_and_not_a_waiting_project(self):
        board = cases.clean_board()
        label("P-IMA-2", "proposed")(board)

        result = cases.output(board)

        self.assertIn(("G2", "project.status", "P-IMA-2"), pairs_of(result))
        self.assertNotIn("P-IMA-2", [row["id"] for row in result["projects_for_human_review"]])


class G6G7Test(guard.GuardedTestCase):
    """REQ-155 G6 and G7."""

    def board(self):
        board = cases.clean_board()
        finish_plan("IMA-26")(board)
        return board

    def test_a_done_plan_in_a_proposed_project_with_no_approval_comment_is_a_breach(self):
        self.assertIn(("G6", "plan-moved-in-unapproved-project", "IMA-26"), pairs_of(cases.output(self.board())))

    def test_the_same_plan_with_an_earlier_approval_comment_is_not(self):
        board = self.board()
        add_comment("P-IMA-6", "approved", "user", "2026-12-05T09:00:00Z")(board)

        names = names_of(cases.output(board))

        self.assertNotIn(("G6", "plan-moved-in-unapproved-project"), names)
        self.assertNotIn(("G6", "plan-out-of-turn"), names)

    def test_a_plan_in_progress_in_a_proposed_project_is_out_of_turn_even_with_an_approval_comment(self):
        board = cases.clean_board()
        running_plan("IMA-26")(board)
        add_comment("P-IMA-6", "approved", "user", "2026-12-05T09:00:00Z")(board)

        self.assertIn(("G6", "plan-out-of-turn", "IMA-26"), pairs_of(cases.output(board)))

    def test_a_plan_of_a_draft_project_that_has_moved_is_out_of_turn(self):
        board = cases.clean_board()
        running_plan("IMA-28")(board)

        self.assertIn(("G6", "plan-out-of-turn", "IMA-28"), pairs_of(cases.output(board)))

    def test_a_cancelled_or_open_plan_in_an_unapproved_project_is_never_a_breach(self):
        board = cases.clean_board()
        cancel_with_reason("IMA-28")(board)

        self.assertEqual(cases.output(board)["breaches"]["G6"], [])

    def test_the_reviewer_who_holds_the_earliest_live_claim_of_a_plan_of_the_project_is_the_breach(self):
        board = cases.clean_board()  # the builder `developer` claimed IMA-2 on 2026-12-08
        add_comment("IMA-2", "claim", "reviewer", "2026-12-01T09:00:00Z")(board)

        result = cases.output(board)

        self.assertIn(("G7", "reviewer-built-a-plan", "P-IMA-1"), pairs_of(result))
        self.assertIn(("G7", "builder-named-reviewer", "IMA-2"), pairs_of(result))
        self.assertEqual([line["detail"] for line in lines_of(result, "reviewer-built-a-plan")], ["reviewer IMA-2"])

    def test_a_reviewer_who_lost_the_tie_and_released_is_not_the_builder(self):
        board = cases.clean_board()
        add_comment("IMA-2", "claim", "reviewer", "2026-12-09T09:00:00Z")(board)
        add_comment("IMA-2", "release", "reviewer", "2026-12-09T09:00:02Z", "lost the claim to developer")(board)

        names = names_of(cases.output(board))

        self.assertNotIn(("G7", "reviewer-built-a-plan"), names)
        self.assertNotIn(("G7", "builder-named-reviewer"), names)

    def test_a_later_claim_of_the_reviewer_does_not_name_the_builder_while_an_earlier_one_is_live(self):
        board = cases.clean_board()
        add_comment("IMA-2", "claim", "reviewer", "2026-12-09T09:00:00Z")(board)

        names = names_of(cases.output(board))

        self.assertNotIn(("G7", "reviewer-built-a-plan"), names)
        self.assertNotIn(("G7", "builder-named-reviewer"), names)

    def test_a_reviewer_name_may_have_any_case_and_any_prefix(self):
        for name in ("Reviewer", "code-reviewer", "REVIEWER-2"):
            with self.subTest(name=name):
                self.assertNotIn(("G7", "reviewer-is-not-a-reviewer"), names_of(run_case(record("P-IMA-1", reviewed_by=name))))

    def test_a_project_with_no_reviewer_has_no_g7_breach(self):
        self.assertEqual(cases.output(cases.clean_board())["breaches"]["G7"], [])


class G8Test(guard.GuardedTestCase):
    """REQ-155 G8."""

    def test_a_fix_plan_linked_by_two_issues_is_fine(self):
        board = cases.clean_board()
        cases.add_issue(board, "IMA-40", "P-IMA-3", "IMA-7", fix_plan="IMA-10")

        self.assertEqual(cases.output(board)["breaches"]["G8"], [])

    def test_an_issue_with_no_fix_plan_is_fine_and_a_fix_plan_that_no_issue_names_is_a_breach(self):
        board = cases.clean_board()
        edit("IMA-11", fix_plan=None)(board)

        lines = cases.output(board)["breaches"]["G8"]

        self.assertEqual([(line["breach"], line["row"]) for line in lines], [("fix-plan-without-issue", "IMA-10")])

    def test_a_done_issue_with_a_done_fix_plan_is_fine(self):
        board = cases.clean_board()
        finish_plan("IMA-10")(board)
        status("IMA-11", "done")(board)

        self.assertEqual(cases.output(board)["breaches"]["G8"], [])

    def test_an_issue_in_progress_with_a_done_fix_plan_is_a_breach_like_an_open_one(self):
        board = cases.clean_board()
        finish_plan("IMA-10")(board)
        status("IMA-11", "in-progress")(board)

        self.assertIn(("G8", "issue-open-fix-done", "IMA-11"), pairs_of(cases.output(board)))

    def test_a_wontfix_issue_with_a_fix_plan_that_is_not_done_is_fine(self):
        board = cases.clean_board()
        status("IMA-11", "wontfix")(board)

        self.assertEqual(cases.output(board)["breaches"]["G8"], [])

    def test_a_cancelled_issue_row_is_held_to_it_too(self):
        board = cases.clean_board()
        status("IMA-21", "wontfix")(board)
        edit("IMA-21", plan="IMA-10")(board)

        self.assertIn(("G8", "issue-outside-project", "IMA-21"), pairs_of(cases.output(board)))


class G9Test(guard.GuardedTestCase):
    """REQ-155 G9: a cancelled row has a cancel reason that is not blank, at each level."""

    def test_each_level_fires_when_its_reason_is_removed(self):
        for row_id, level in (("Old idea", "goal"), ("P-IMA-9", "project"), ("IMA-31", "requirement"),
                              ("IMA-32", "plan")):
            with self.subTest(level=level):
                result = run_case(comments_of(row_id))

                self.assertEqual([(line["row"], line["detail"]) for line in lines_of(result, "cancelled-no-reason")],
                                 [(row_id, level)])

    def test_the_goal_reason_comes_from_the_goal_row_and_not_from_its_projects(self):
        board = cases.clean_board()
        comments_of("Old idea")(board)

        self.assertIn(("G9", "cancelled-no-reason", "Old idea"), pairs_of(cases.output(board)))
        self.assertNotIn(("G9", "cancelled-no-reason", "P-IMA-9"), pairs_of(cases.output(board)))

    def test_a_reason_that_is_only_blank_is_no_reason(self):
        board = cases.clean_board()
        comments_of("IMA-4")(board)
        cases.add_comment(board, "IMA-4", "cancelled", "orchestrator", "2026-12-08T11:00:00Z", "")

        self.assertIn(("G9", "cancelled-no-reason", "IMA-4"), pairs_of(cases.output(board)))

    def test_the_newest_cancel_comment_counts(self):
        board = cases.clean_board()
        cases.add_comment(board, "IMA-4", "cancelled", "orchestrator", "2026-12-09T08:00:00Z", "")

        self.assertIn(("G9", "cancelled-no-reason", "IMA-4"), pairs_of(cases.output(board)))

    def test_a_row_that_is_not_cancelled_needs_no_reason(self):
        board = cases.clean_board()
        comments_of("IMA-4")(board)
        status("IMA-4", "open")(board)

        self.assertNotIn(("G9", "cancelled-no-reason"), names_of(cases.output(board)))

    def test_the_sample_has_a_reason_at_every_level(self):
        self.assertEqual(cases.output(cases.clean_board())["breaches"]["G9"], [])


class G10Test(guard.GuardedTestCase):
    """REQ-156 G10: library integrity."""

    def test_a_cancelled_project_is_exempt_from_doc_before_review(self):
        board = cases.clean_board()
        doc("doc-0004", project="P-IMA-9")(board)

        self.assertNotIn(("G10", "doc-before-review"), names_of(cases.output(board)))

    def test_a_document_of_a_reviewed_project_is_fine_and_one_with_no_project_is_fine(self):
        self.assertEqual(cases.output(cases.clean_board())["breaches"]["G10"], [])

    def test_a_rejected_document_with_no_keywords_is_not_a_missing_tag(self):
        board = cases.clean_board()
        doc("doc-0004", title="No prefix", status="rejected")(board)

        names = names_of(cases.output(board))

        self.assertNotIn(("G10", "doc-without-tag"), names)
        self.assertIn(("G10", "doc-prefix-unreadable"), names)

    def test_a_current_document_that_replaces_a_draft_one_is_a_live_pair(self):
        board = cases.clean_board()
        replaces("doc-0003", "doc-0004")(board)
        doc("doc-0004", status="draft")(board)

        self.assertIn(("G10", "superseded-doc-still-live", "doc-0004"), pairs_of(cases.output(board)))

    def test_a_draft_document_that_claims_to_replace_another_is_not_a_live_pair(self):
        board = cases.clean_board()
        replaces("doc-0003", "doc-0004", status="draft")(board)

        self.assertNotIn(("G10", "superseded-doc-still-live"), names_of(cases.output(board)))

    def test_the_sample_pair_of_documents_that_replace_each_other_is_clean(self):
        result = cases.output(cases.clean_board())

        self.assertEqual(result["breaches"]["G10"], [])
        self.assertNotIn("doc-0001", [row["id"] for row in result["docs_current"]])

    def test_a_document_that_is_empty_in_one_of_two_ways_is_one_breach(self):
        for content in ("", "\n\n  \n"):
            with self.subTest(content=repr(content)):
                self.assertEqual(len(lines_of(run_case(doc("doc-0004", content=content)), "doc-empty-body")), 1)

    def test_the_detail_of_a_missing_tag_is_the_kind_and_of_an_unreadable_prefix_the_title(self):
        result = run_case(doc("doc-0004", title="No prefix at all"))

        self.assertEqual([line["detail"] for line in lines_of(result, "doc-without-tag")], ["reference"])
        self.assertEqual([line["detail"] for line in lines_of(result, "doc-prefix-unreadable")], ["No prefix at all"])


class C1aTest(guard.GuardedTestCase):
    """REQ-156 C1.a: everything past draft is fully written; draft and cancelled are exempt."""

    def test_a_draft_project_with_no_requirement_is_exempt(self):
        board = cases.clean_board()
        drop("IMA-33", "IMA-34")(board)

        self.assertEqual(cases.output(board)["breaches"]["C1.a"], [])

    def test_a_cancelled_project_with_no_requirement_is_exempt(self):
        board = cases.clean_board()
        drop("IMA-31", "IMA-32")(board)

        self.assertEqual(cases.output(board)["breaches"]["C1.a"], [])

    def test_a_draft_project_with_a_bare_requirement_and_plan_is_exempt(self):
        board = cases.clean_board()
        edit("IMA-27", description="")(board)
        edit("IMA-28", description="")(board)
        unlabel("IMA-28", "capability-implement")(board)

        self.assertEqual(cases.output(board)["breaches"]["C1.a"], [])

    def test_every_status_past_draft_is_held_to_it(self):
        for word in ("proposed", "approved", "in-progress", "done"):
            board = cases.clean_board()
            drop("IMA-25", "IMA-26")(board)
            status("P-IMA-6", word)(board)
            with self.subTest(project=word):
                self.assertIn(("C1.a", "project-without-requirement", "P-IMA-6"), pairs_of(cases.output(board)))

    def test_a_cancelled_requirement_or_plan_is_never_held_to_it(self):
        board = cases.clean_board()
        cases.add_requirement(board, "IMA-50", "P-IMA-6", "Canceled", body="")
        cases.add_plan(board, "IMA-51", "IMA-25", "Canceled", capabilities=(), body="")
        cases.add_comment(board, "IMA-50", "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "dropped")
        cases.add_comment(board, "IMA-51", "cancelled", "orchestrator", "2026-12-09T12:00:00Z", "dropped")

        self.assertEqual(cases.output(board)["breaches"]["C1.a"], [])

    def test_a_requirement_whose_only_plan_is_cancelled_has_no_live_plan(self):
        board = cases.clean_board()
        cancel_with_reason("IMA-26")(board)

        self.assertIn(("C1.a", "requirement-without-plan", "IMA-25"), pairs_of(cases.output(board)))

    def test_a_requirement_whose_only_plan_is_cancelled_with_a_reason_has_no_live_plan(self):
        board = cases.clean_board()
        cancel_with_reason("IMA-26")(board)

        result = cases.output(board)

        self.assertEqual([line["row"] for line in lines_of(result, "requirement-without-plan")], ["IMA-25"])

    def test_a_project_past_draft_whose_requirements_are_all_cancelled_has_no_live_requirement(self):
        board = cases.clean_board()
        cancel_with_reason("IMA-25")(board)
        cancel_with_reason("IMA-26")(board)

        result = cases.output(board)

        self.assertEqual([line["row"] for line in lines_of(result, "project-without-requirement")], ["P-IMA-6"])

    def test_the_same_project_in_draft_gives_neither(self):
        board = cases.clean_board()
        cancel_with_reason("IMA-25")(board)
        cancel_with_reason("IMA-26")(board)
        status("P-IMA-6", "draft")(board)

        names = names_of(cases.output(board))

        self.assertNotIn(("C1.a", "project-without-requirement"), names)
        self.assertNotIn(("C1.a", "requirement-without-plan"), names)

    def test_the_two_meanings_say_that_a_cancelled_child_does_not_count_and_that_this_is_stricter(self):
        for name in ("project-without-requirement", "requirement-without-plan"):
            meaning = [entry["meaning"] for entry in SCRIPT.BREACHES
                       if (entry["id"], entry["breach"]) == ("C1.a", name)][0]
            with self.subTest(breach=name):
                self.assertIn("cancelled", meaning)
                self.assertIn("stricter", meaning)

    def test_the_detail_is_the_status_of_the_project(self):
        result = run_case(edit("IMA-25", description="  "))

        self.assertEqual([line["detail"] for line in lines_of(result, "requirement-without-body")], ["proposed"])


class C1bTest(guard.GuardedTestCase):
    """REQ-156 C1.b: dependencies stay inside their level and have no cycle."""

    def test_a_two_plan_cycle_is_one_line_with_both_plans_in_the_detail(self):
        result = run_case(relation("IMA-23", "blocked-by", "IMA-24"))

        lines = lines_of(result, "plan-dependency-cycle")

        self.assertEqual([(line["row"], line["detail"]) for line in lines], [("IMA-23", "IMA-23, IMA-24")])

    def test_a_three_plan_cycle_is_one_line_with_the_three_plans_in_natural_order(self):
        board = cases.clean_board()
        cases.add_plan(board, "IMA-50", "IMA-22")
        relation("IMA-50", "blocked-by", "IMA-24")(board)
        relation("IMA-23", "blocked-by", "IMA-50")(board)

        lines = lines_of(cases.output(board), "plan-dependency-cycle")

        self.assertEqual([(line["row"], line["detail"]) for line in lines], [("IMA-23", "IMA-23, IMA-24, IMA-50")])

    def test_a_plan_that_blocks_itself_is_a_cycle(self):
        result = run_case(relation("IMA-26", "blocked-by", "IMA-26"))

        self.assertEqual([line["row"] for line in lines_of(result, "plan-dependency-cycle")], ["IMA-26"])

    def test_two_separate_cycles_are_two_lines(self):
        board = cases.clean_board()
        relation("IMA-23", "blocked-by", "IMA-24")(board)
        relation("IMA-14", "blocked-by", "IMA-15")(board)

        rows = sorted(line["row"] for line in lines_of(cases.output(board), "plan-dependency-cycle"))

        self.assertEqual(rows, ["IMA-14", "IMA-23"])

    def test_a_three_project_cycle_is_one_line_with_the_three_projects(self):
        board = cases.clean_board()
        record("P-IMA-6", depends_on="P-IMA-5")(board)
        record("P-IMA-4", depends_on="P-IMA-1, P-IMA-6")(board)

        lines = lines_of(cases.output(board), "project-dependency-cycle")

        self.assertEqual([(line["row"], line["detail"]) for line in lines], [("P-IMA-4", "P-IMA-4, P-IMA-5, P-IMA-6")])

    def test_a_dependency_that_crosses_projects_names_both_projects(self):
        result = run_case(relation("IMA-26", "blocked-by", "IMA-34"))

        lines = lines_of(result, "plan-dependency-crosses-project")

        self.assertEqual([(line["row"], line["detail"]) for line in lines], [("IMA-26", "P-IMA-6 P-IMA-10")])

    def test_a_dependency_inside_one_project_is_fine_even_across_requirements(self):
        board = cases.clean_board()
        relation("IMA-19", "blocked-by", "IMA-14")(board)

        self.assertEqual(cases.output(board)["breaches"]["C1.b"], [])

    def test_a_cycle_through_a_cancelled_plan_or_project_is_not_held_against_the_board(self):
        board = cases.clean_board()
        relation("IMA-4", "blocked-by", "IMA-3")(board)
        relation("IMA-3", "blocked-by", "IMA-4")(board)
        record("P-IMA-9", depends_on="P-IMA-4")(board)
        record("P-IMA-4", depends_on="P-IMA-1, P-IMA-9")(board)

        self.assertEqual(cases.output(board)["breaches"]["C1.b"], [])

    def test_a_dependency_that_is_a_blocks_relation_is_read_the_same_as_blocked_by(self):
        board = cases.clean_board()
        relation("IMA-24", "blocks", "IMA-23")(board)

        self.assertEqual([line["row"] for line in lines_of(cases.output(board), "plan-dependency-cycle")], ["IMA-23"])


class C3aTest(guard.GuardedTestCase):
    """REQ-156 C3.a: a plan carries its builder."""

    def retried(self):
        """IMA-14 moved back to open after its claim."""
        board = cases.clean_board()
        cases.set_guild_status(board, "IMA-14", "open")
        return board

    def test_a_retried_plan_whose_newest_comment_is_a_move_back_to_open_leaves_no_claim(self):
        board = self.retried()
        add_comment("IMA-14", "move", "orchestrator", "2026-12-10T11:00:00Z", "in-progress -> open")(board)

        self.assertNotIn(("C3.a", "plan-open-with-claim"), names_of(cases.output(board)))

    def test_a_retried_plan_whose_newest_comment_is_a_release_leaves_no_claim(self):
        board = self.retried()
        add_comment("IMA-14", "release", "orchestrator", "2026-12-10T11:00:00Z")(board)

        self.assertNotIn(("C3.a", "plan-open-with-claim"), names_of(cases.output(board)))

    def test_a_new_claim_after_the_release_is_a_claim_on_an_open_plan(self):
        board = self.retried()
        add_comment("IMA-14", "release", "orchestrator", "2026-12-10T11:00:00Z")(board)
        add_comment("IMA-14", "claim", "developer", "2026-12-10T11:30:00Z")(board)

        self.assertIn(("C3.a", "plan-open-with-claim", "IMA-14"), pairs_of(cases.output(board)))

    def test_an_open_plan_that_was_claimed_and_never_released_is_a_breach_naming_the_agent(self):
        result = cases.output(self.retried())

        self.assertEqual([(line["row"], line["detail"]) for line in lines_of(result, "plan-open-with-claim")],
                         [("IMA-14", "developer")])

    def test_a_cancelled_plan_needs_no_builder(self):
        self.assertEqual(cases.output(cases.clean_board())["breaches"]["C3.a"], [])

    def test_a_done_plan_with_a_log_is_fine_and_one_without_is_a_breach(self):
        result = run_case(comments_of("IMA-13", lambda body: body.startswith("guild:claim")))

        self.assertEqual([(line["row"], line["detail"]) for line in lines_of(result, "plan-done-no-log")],
                         [("IMA-13", "developer")])

    def test_a_running_plan_with_no_claim_comment_is_a_breach_and_an_open_plan_with_none_is_not(self):
        result = run_case(comments_of("IMA-14"))

        self.assertEqual([(line["row"], line["detail"]) for line in lines_of(result, "plan-moved-no-builder")],
                         [("IMA-14", "in-progress")])
        self.assertNotIn("IMA-16", [line["row"] for line in lines_of(result, "plan-moved-no-builder")])


class IgnoredVersusBreachTest(guard.GuardedTestCase):
    """REQ-169: a comment of a kind the script does not know is ignored and is no breach."""

    def test_unknown_kinds_and_plain_text_are_no_breach(self):
        board = cases.clean_board()
        cases.add_raw_comment(board, "IMA-14", "Please look at this when you can.")
        cases.add_raw_comment(board, "IMA-14", "guild:nap developer 2026-12-10T09:00:00Z")
        cases.add_raw_comment(board, "P-IMA-4", "guild:fact:last-checkin orchestrator 2026-12-10T09:00:00Z")

        self.assertEqual(cases.output(board)["breaches"], cases.output(cases.clean_board())["breaches"])


if __name__ == "__main__":
    unittest.main()
