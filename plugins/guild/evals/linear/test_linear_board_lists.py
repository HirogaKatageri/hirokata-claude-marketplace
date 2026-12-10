"""Unit tests of every list, the brief facts, the recent changes and the dashboard rows of `linear_board.py`
(REQ-122, REQ-124, REQ-141 and REQ-158, and REQ-159 criteria 2 and 4).

One `TestCase` class holds the cases of each requirement. Each list has a case and a test: `plans_ready`,
`plans_blocked`, `plans_running`, `plans_stuck`, `goals_without_projects`, `projects_without_requirements`,
`requirements_without_plans`, `plans_without_capabilities`, `projects_to_propose`, `projects_proposed`,
`projects_ready`, `projects_to_review`, `projects_to_document`, `projects_for_human_review`,
`projects_sent_back`, `goals_complete`, the three progress lists, `open_issues`, `issues_without_fix`,
`issues_open_on_cancelled_work`, `docs_current`, `brief.facts`, `recent_changes` and `rows`.

Small boards are built with `linear_board_cases`; the sample fixture gives the clean board whose lists are
written down once in `CLEAN_BOARD`. The rows are mocked: nothing reaches the network.
"""
import json
import re
import unittest

import linear_board_cases as cases
import linear_test_guard as guard

SCRIPT = cases.load_script()

# The lists of the sample fixture, written once (ids, in the order of the list).
CLEAN_BOARD = {
    "plans_ready": ["IMA-10", "IMA-16", "IMA-19"],
    "plans_blocked": ["IMA-15", "IMA-23", "IMA-24"],
    "plans_running": ["IMA-14"],
    "plans_stuck": ["IMA-17"],
    "goals_without_projects": [],
    "projects_without_requirements": [],
    "requirements_without_plans": [],
    "plans_without_capabilities": [],
    "projects_to_propose": ["P-IMA-10", "P-IMA-7"],
    "projects_proposed": ["P-IMA-6"],
    "projects_ready": ["P-IMA-4", "P-IMA-3"],
    "projects_to_review": [],
    "projects_to_document": [],
    "projects_for_human_review": ["P-IMA-2"],
    "projects_sent_back": ["P-IMA-3"],
    "goals_complete": ["Keep the lights on"],
    "open_issues": ["IMA-20", "IMA-11"],
    "issues_without_fix": ["IMA-20"],
    "issues_open_on_cancelled_work": [],
    "docs_current": ["doc-0002", "doc-0004", "doc-0005", "doc-0003"],
}


def ids(rows, key="id"):
    return [row[key] for row in rows]


def world(project="approved", requirement="open", plans=("open",), **options):
    """One goal, one project (P-IMA-1), one requirement (IMA-1) and plans IMA-2 on, in guild words."""
    return cases.scenario(project=project, requirement=requirement, plans=plans, **options)


def listed(board, name):
    return cases.output(board)[name]


def plan_ids(board, name):
    return ids(listed(board, name))


def add_project_world(board, project_id, status="in-progress", initiative="Goal", **record):
    """Another project with a requirement `<id>-r` and a plan `<id>-p`, in guild words."""
    cases.add_project(board, project_id, initiative, **record)
    cases.set_guild_status(board, project_id, status)
    return board


def row_of(result, level, row_id):
    return next(row for row in result["rows"][level] if row["id"] == row_id)


class CleanBoardTest(guard.GuardedTestCase):
    """REQ-159 criterion 4: the clean board gives the lists written above, no move and no breach."""

    def setUp(self):
        super().setUp()
        self.result = cases.output(cases.clean_board())

    def test_every_list_of_the_sample_is_the_expected_list(self):
        for name, expected in CLEAN_BOARD.items():
            with self.subTest(list=name):
                self.assertEqual(ids(self.result[name]), expected)

    def test_the_clean_board_has_no_move_and_no_breach(self):
        self.assertEqual(self.result["moves"], [])
        self.assertTrue(self.result["ok"])
        self.assertEqual({key: lines for key, lines in self.result["breaches"].items() if lines}, {})

    def test_every_list_name_the_requirements_name_is_an_output_section(self):
        for name in CLEAN_BOARD:
            self.assertIn(name, SCRIPT.OUTPUT_SECTIONS)


# ---- REQ-122: the four plan lists ----------------------------------------------------------------------

class PlansReadyTest(guard.GuardedTestCase):
    """REQ-122 criteria 1 and 4."""

    def test_an_open_plan_of_an_approved_or_running_project_with_nothing_to_wait_for_is_ready(self):
        for project in ("approved", "in-progress"):
            with self.subTest(project=project):
                self.assertEqual(plan_ids(world(project), "plans_ready"), ["IMA-2"])

    def test_a_ready_row_has_exactly_the_fields_of_the_requirement(self):
        board = world()
        plan = cases.find(board, "IMA-2")
        plan["labels"] = ["kind-fix", "capability-rust", "capability-implement"]
        plan["files"] = ["a.rs", "b.rs"]
        plan["priority"] = 2

        row = listed(board, "plans_ready")[0]

        self.assertEqual(row, {"id": "IMA-2", "requirement": "IMA-1", "project": "P-IMA-1", "goal": "Goal",
                               "kind": "fix", "priority": 2, "needs": "implement+rust",
                               "files": ["a.rs", "b.rs"], "title": "Plan IMA-2"})
        self.assertEqual(list(row), ["id", "requirement", "project", "goal", "kind", "priority", "needs",
                                     "files", "title"])

    def test_a_plan_that_names_no_file_has_an_empty_list_and_one_that_has_no_capability_a_minus(self):
        board = world()
        plan = cases.find(board, "IMA-2")
        plan["files"] = []
        plan["labels"] = ["kind-build"]
        del plan["files"]

        row = listed(board, "plans_ready")[0]

        self.assertEqual((row["files"], row["needs"]), ([], "-"))

    def test_a_plan_whose_blocking_plans_are_all_done_is_ready(self):
        board = world(plans=("done", "done", "open"))
        cases.add_relation(board, "IMA-4", "blocked-by", "IMA-2")
        cases.add_relation(board, "IMA-4", "blocked-by", "IMA-3")

        self.assertEqual(plan_ids(board, "plans_ready"), ["IMA-4"])

    def test_a_plan_of_a_project_whose_dependencies_are_all_done_is_ready(self):
        board = world("in-progress")
        add_project_world(board, "P-IMA-2", "done", approved=True)
        cases.set_record_field(cases.find(board, "P-IMA-1"), "depends_on", "P-IMA-2")

        self.assertEqual(plan_ids(board, "plans_ready"), ["IMA-2"])

    def test_the_plans_of_a_project_that_is_not_approved_or_running_are_in_no_list(self):
        for project in ("draft", "proposed", "for-human-review", "done", "cancelled"):
            with self.subTest(project=project):
                board = world(project)

                for name in ("plans_ready", "plans_blocked"):
                    self.assertEqual(plan_ids(board, name), [])

    def test_the_plans_of_a_cancelled_requirement_are_in_no_list(self):
        board = world(requirement="cancelled")

        self.assertEqual(plan_ids(board, "plans_ready"), [])
        self.assertEqual(plan_ids(board, "plans_blocked"), [])

    def test_a_plan_that_is_not_open_is_not_ready_or_blocked(self):
        board = world(plans=("in-progress", "done", "cancelled"))

        self.assertEqual(plan_ids(board, "plans_ready") + plan_ids(board, "plans_blocked"), [])

    def test_an_open_plan_with_an_open_execution_issue_is_still_ready_and_not_stuck(self):
        board = world()
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", source="execution")

        self.assertEqual(plan_ids(board, "plans_ready"), ["IMA-2"])
        self.assertEqual(plan_ids(board, "plans_stuck"), [])


class PlansBlockedTest(guard.GuardedTestCase):
    """REQ-122 criteria 2 and 3."""

    def test_an_open_plan_with_an_unfinished_blocker_is_blocked_and_the_blockers_are_named(self):
        board = world(plans=("open", "in-progress", "open", "open"))
        cases.add_relation(board, "IMA-5", "blocked-by", "IMA-2")
        cases.add_relation(board, "IMA-5", "blocked-by", "IMA-3")

        blocked = listed(board, "plans_blocked")

        self.assertEqual(ids(blocked), ["IMA-5"])
        self.assertEqual(blocked[0]["wait"], "plan-deps:IMA-2,IMA-3")
        self.assertEqual(list(blocked[0]), ["id", "requirement", "project", "goal", "kind", "priority", "needs",
                                            "files", "wait", "title"])

    def test_a_blocker_that_is_done_is_not_named(self):
        board = world(plans=("done", "open", "open"))
        cases.add_relation(board, "IMA-4", "blocked-by", "IMA-2")
        cases.add_relation(board, "IMA-4", "blocked-by", "IMA-3")

        self.assertEqual(listed(board, "plans_blocked")[0]["wait"], "plan-deps:IMA-3")

    def test_without_an_unfinished_plan_blocker_an_unfinished_project_dependency_is_named(self):
        board = world("in-progress")
        add_project_world(board, "P-IMA-2", "in-progress")
        add_project_world(board, "P-IMA-3", "approved")
        add_project_world(board, "P-IMA-4", "done")
        cases.set_record_field(cases.find(board, "P-IMA-1"), "depends_on", "P-IMA-3, P-IMA-4, P-IMA-2")

        blocked = listed(board, "plans_blocked")

        self.assertEqual(ids(blocked), ["IMA-2"])
        self.assertEqual(blocked[0]["wait"], "project-deps:P-IMA-2,P-IMA-3")
        self.assertEqual(plan_ids(board, "plans_ready"), [])

    def test_plan_blockers_are_named_first_when_both_kinds_wait(self):
        board = world("in-progress", plans=("open", "open"))
        add_project_world(board, "P-IMA-2", "in-progress")
        cases.set_record_field(cases.find(board, "P-IMA-1"), "depends_on", "P-IMA-2")
        cases.add_relation(board, "IMA-3", "blocked-by", "IMA-2")

        waits = {row["id"]: row["wait"] for row in listed(board, "plans_blocked")}

        self.assertEqual(waits, {"IMA-2": "project-deps:P-IMA-2", "IMA-3": "plan-deps:IMA-2"})

    def test_a_cancelled_blocker_keeps_the_plan_blocked_and_is_named(self):
        board = world(plans=("cancelled", "open"))
        cases.add_relation(board, "IMA-3", "blocked-by", "IMA-2")

        self.assertEqual(listed(board, "plans_blocked")[0]["wait"], "plan-deps:IMA-2")
        self.assertEqual(plan_ids(board, "plans_ready"), [])

    def test_a_cancelled_project_dependency_keeps_the_plan_blocked_and_is_named(self):
        board = world("in-progress")
        add_project_world(board, "P-IMA-2", "cancelled")
        cases.set_record_field(cases.find(board, "P-IMA-1"), "depends_on", "P-IMA-2")

        self.assertEqual(listed(board, "plans_blocked")[0]["wait"], "project-deps:P-IMA-2")

    def test_a_blocker_that_is_not_in_the_input_blocks_and_is_named(self):
        board = world("in-progress")
        cases.add_relation(board, "IMA-2", "blocked-by", "IMA-404")
        self.assertEqual(listed(board, "plans_blocked")[0]["wait"], "plan-deps:IMA-404")

        board = world("in-progress")
        cases.set_record_field(cases.find(board, "P-IMA-1"), "depends_on", "P-IMA-404")
        self.assertEqual(listed(board, "plans_blocked")[0]["wait"], "project-deps:P-IMA-404")

    def test_a_project_that_runs_but_whose_own_dependency_is_not_done_blocks_its_plans(self):
        board = world("in-progress")
        add_project_world(board, "P-IMA-2", "approved")
        cases.set_record_field(cases.find(board, "P-IMA-1"), "depends_on", "P-IMA-2")

        self.assertEqual(plan_ids(board, "plans_ready"), [])
        self.assertEqual(plan_ids(board, "plans_blocked"), ["IMA-2"])

    def test_a_plan_blocked_by_a_plan_of_another_project_is_blocked_as_usual(self):
        board = world("in-progress")
        add_project_world(board, "P-IMA-2", "in-progress")
        cases.add_requirement(board, "IMA-20", "P-IMA-2", "In Progress")
        cases.add_plan(board, "IMA-21", "IMA-20", "In Progress")
        cases.add_relation(board, "IMA-2", "blocked-by", "IMA-21")

        self.assertEqual(listed(board, "plans_blocked")[0]["wait"], "plan-deps:IMA-21")

    def test_two_plans_that_block_each_other_are_both_blocked(self):
        board = world("in-progress", plans=("open", "open"))
        cases.add_relation(board, "IMA-2", "blocked-by", "IMA-3")
        cases.add_relation(board, "IMA-3", "blocked-by", "IMA-2")

        self.assertEqual(plan_ids(board, "plans_blocked"), ["IMA-2", "IMA-3"])
        self.assertEqual(plan_ids(board, "plans_ready"), [])


class PlansRunningAndStuckTest(guard.GuardedTestCase):
    """REQ-122 criteria 5, 6 and 7."""

    def running_board(self, claim=None, **plan):
        board = world("in-progress", "in-progress", ("in-progress",))
        cases.find(board, "IMA-2")["comments"] = []
        if claim:
            cases.add_comment(board, "IMA-2", "claim", claim[0], claim[1])
        cases.find(board, "IMA-2").update(plan)
        return board

    def test_a_running_plan_has_the_fields_of_the_requirement(self):
        board = self.running_board(("developer-svelte", "2026-12-10T10:00:00Z"))

        row = listed(board, "plans_running")[0]

        self.assertEqual(row, {"id": "IMA-2", "requirement": "IMA-1", "claimed_by": "developer-svelte",
                               "since": "2026-12-10T10:00:00Z", "minutes": 120, "title": "Plan IMA-2"})
        self.assertEqual(list(row), ["id", "requirement", "claimed_by", "since", "minutes", "title"])

    def test_the_minutes_are_whole_minutes_from_the_claim_to_the_time_of_the_run(self):
        for now, minutes in (("2026-12-10T10:00:00Z", 0), ("2026-12-10T10:00:59Z", 0), ("2026-12-10T10:01:00Z", 1),
                             ("2026-12-10T10:59:59Z", 59), ("2026-12-11T10:00:00Z", 1440)):
            board = self.running_board(("developer", "2026-12-10T10:00:00Z"))
            board["now"] = now
            with self.subTest(now=now):
                self.assertEqual(listed(board, "plans_running")[0]["minutes"], minutes)

    def test_the_minutes_are_never_negative(self):
        board = self.running_board(("developer", "2026-12-10T13:00:00Z"))

        self.assertEqual(listed(board, "plans_running")[0]["minutes"], 0)

    def test_a_running_plan_with_no_claim_has_a_dash_and_the_updated_time_as_its_start(self):
        board = self.running_board(updated_at="2026-12-10T11:30:00.000Z")

        row = listed(board, "plans_running")[0]

        self.assertEqual(row["claimed_by"], "-")
        self.assertTrue(row["since"].startswith("2026-12-10T11:30:00"))
        self.assertEqual(row["minutes"], 30)

    def test_a_running_plan_with_no_claim_and_no_updated_time_has_an_empty_start_and_0_minutes(self):
        board = self.running_board()
        del cases.find(board, "IMA-2")["updated_at"]

        row = listed(board, "plans_running")[0]

        self.assertEqual((row["claimed_by"], row["since"], row["minutes"]), ("-", "", 0))

    def test_a_plan_in_progress_with_no_open_execution_issue_is_running(self):
        board = self.running_board(("developer", "2026-12-10T10:00:00Z"))
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", source="review")

        self.assertEqual(plan_ids(board, "plans_running"), ["IMA-2"])
        self.assertEqual(plan_ids(board, "plans_stuck"), [])

    def test_a_plan_with_an_open_execution_issue_is_stuck_and_not_running(self):
        for status in ("open", "in-progress"):
            board = self.running_board(("developer", "2026-12-10T10:00:00Z"))
            cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", source="execution", severity="critical")
            cases.set_guild_status(board, "IMA-9", status)
            with self.subTest(issue=status):
                stuck = listed(board, "plans_stuck")

                self.assertEqual(stuck, [{"id": "IMA-2", "requirement": "IMA-1", "issue": "IMA-9",
                                          "severity": "critical", "issue_status": status,
                                          "issue_title": "Issue IMA-9", "plan_title": "Plan IMA-2"}])
                self.assertEqual(plan_ids(board, "plans_running"), [])

    def test_an_execution_issue_that_is_done_or_wontfix_does_not_make_a_plan_stuck(self):
        for status in ("done", "wontfix"):
            board = self.running_board(("developer", "2026-12-10T10:00:00Z"))
            cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", source="execution")
            cases.set_guild_status(board, "IMA-9", status)
            with self.subTest(issue=status):
                self.assertEqual(plan_ids(board, "plans_running"), ["IMA-2"])
                self.assertEqual(plan_ids(board, "plans_stuck"), [])

    def test_every_open_execution_issue_of_a_stuck_plan_is_a_row_in_the_order_of_the_issues(self):
        board = self.running_board(("developer", "2026-12-10T10:00:00Z"))
        cases.add_issue(board, "IMA-8", "P-IMA-1", "IMA-1", "IMA-2", source="execution")
        cases.add_issue(board, "IMA-7", "P-IMA-1", "IMA-1", "IMA-2", source="execution")

        self.assertEqual([(row["id"], row["issue"]) for row in listed(board, "plans_stuck")],
                         [("IMA-2", "IMA-7"), ("IMA-2", "IMA-8")])

    def test_on_the_sample_each_plan_is_in_at_most_one_list_and_by_its_status(self):
        result = cases.output(cases.clean_board())
        status = {row["id"]: row["status"] for row in result["rows"]["plans"]}
        seen = {}
        for name in ("plans_ready", "plans_blocked", "plans_running", "plans_stuck"):
            for plan_id in ids(result[name]):
                seen.setdefault(plan_id, []).append(name)

        self.assertEqual({plan_id: lists for plan_id, lists in seen.items() if len(lists) > 1}, {})
        for plan_id, lists in seen.items():
            expected = ("plans_ready", "plans_blocked") if status[plan_id] == "open" \
                else ("plans_running", "plans_stuck")
            self.assertIn(lists[0], expected, plan_id)
        self.assertLessEqual(set(seen), {plan_id for plan_id, word in status.items()
                                         if word in ("open", "in-progress")})


class PlanOrderTest(guard.GuardedTestCase):
    """REQ-122 criterion 8: priority (1 first), then created time, then identifier."""

    def test_ready_blocked_running_and_stuck_rows_are_ordered_by_priority_created_and_identifier(self):
        board = world("in-progress", plans=("open", "open", "open", "open", "open"))
        for plan_id, priority, created in (("IMA-2", 3, "2026-12-03T11:00:00.000Z"),
                                           ("IMA-3", 2, "2026-12-05T11:00:00.000Z"),
                                           ("IMA-4", 2, "2026-12-04T11:00:00.000Z"),
                                           ("IMA-5", 1, "2026-12-09T11:00:00.000Z"),
                                           ("IMA-6", 2, "2026-12-04T11:00:00.000Z")):
            cases.find(board, plan_id).update(priority=priority, created_at=created)

        self.assertEqual(plan_ids(board, "plans_ready"), ["IMA-5", "IMA-4", "IMA-6", "IMA-3", "IMA-2"])

    def test_a_created_time_that_cannot_be_read_sorts_last_within_its_priority(self):
        board = world("in-progress", plans=("open", "open", "open"))
        cases.find(board, "IMA-2")["created_at"] = "never"
        cases.find(board, "IMA-3")["created_at"] = "2026-12-09T11:00:00.000Z"
        cases.find(board, "IMA-4")["created_at"] = "2026-12-10T11:00:00.000Z"

        self.assertEqual(plan_ids(board, "plans_ready"), ["IMA-3", "IMA-4", "IMA-2"])

    def test_running_and_stuck_rows_follow_the_same_order(self):
        board = world("in-progress", "in-progress", ("in-progress", "in-progress", "in-progress"))
        for plan_id, priority in (("IMA-2", 3), ("IMA-3", 1), ("IMA-4", 2)):
            cases.find(board, plan_id)["priority"] = priority
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", source="execution")
        cases.add_issue(board, "IMA-8", "P-IMA-1", "IMA-1", "IMA-4", source="execution")

        self.assertEqual(plan_ids(board, "plans_running"), ["IMA-3"])
        self.assertEqual(plan_ids(board, "plans_stuck"), ["IMA-4", "IMA-2"])

    def test_two_runs_on_the_same_input_give_the_same_order(self):
        board = cases.clean_board()

        first, second = cases.output(board), cases.output(board)

        for name in ("plans_ready", "plans_blocked", "plans_running", "plans_stuck"):
            self.assertEqual(first[name], second[name])


# ---- REQ-124: project, goal and define-gap lists --------------------------------------------------------------

class GoalAndDefineListsTest(guard.GuardedTestCase):
    """REQ-124 criteria 1 to 3."""

    def test_a_goal_with_no_project_that_is_not_cancelled_is_listed_with_its_fields(self):
        board = cases.blank_board()
        cases.add_goal(board, "Alpha", "Planned", priority=2)
        cases.add_goal(board, "Beta", "Active", priority=1)

        rows = listed(board, "goals_without_projects")

        self.assertEqual(ids(rows), ["Beta", "Alpha"])
        self.assertEqual(rows[0], {"id": "Beta", "priority": 1, "title": "Beta",
                                   "success_criteria": "The goal Beta is met."})

    def test_a_goal_whose_projects_are_all_cancelled_is_listed_too(self):
        board = cases.blank_board()
        cases.add_goal(board, "Alpha", "Active")
        cases.add_project(board, "P-IMA-1", "Alpha", "Canceled")

        self.assertEqual(plan_ids(board, "goals_without_projects"), ["Alpha"])

    def test_a_goal_with_a_live_project_a_done_goal_and_a_cancelled_goal_are_not_listed(self):
        board = cases.blank_board()
        cases.add_goal(board, "Has project", "Active")
        cases.add_project(board, "P-IMA-1", "Has project", "Backlog")
        cases.add_goal(board, "Finished", "Completed")
        cases.add_goal(board, "Dropped", "Planned", cancelled=True)

        self.assertEqual(plan_ids(board, "goals_without_projects"), [])

    def test_a_draft_project_with_no_live_requirement_is_listed(self):
        board = world("draft")
        cases.set_guild_status(board, "IMA-1", "cancelled")

        rows = listed(board, "projects_without_requirements")

        self.assertEqual(rows, [{"id": "P-IMA-1", "goal": "Goal", "priority": 3, "title": "P-IMA-1"}])

    def test_a_live_requirement_of_a_draft_project_with_no_live_plan_is_listed(self):
        board = world("draft", plans=("cancelled",))

        rows = listed(board, "requirements_without_plans")

        self.assertEqual(rows, [{"id": "IMA-1", "project": "P-IMA-1", "goal": "Goal", "priority": 3,
                                 "title": "Requirement IMA-1"}])

    def test_a_live_plan_of_a_draft_project_with_no_capability_label_is_listed(self):
        board = world("draft")
        cases.find(board, "IMA-2")["labels"] = ["kind-build"]

        rows = listed(board, "plans_without_capabilities")

        self.assertEqual(rows, [{"id": "IMA-2", "requirement": "IMA-1", "project": "P-IMA-1",
                                 "title": "Plan IMA-2"}])

    def test_cancelled_requirements_and_plans_are_never_missing_work(self):
        board = world("draft", "cancelled", ("open",))
        cases.find(board, "IMA-2")["labels"] = ["kind-build"]
        cases.add_requirement(board, "IMA-8", "P-IMA-1", "Todo")
        cases.add_plan(board, "IMA-9", "IMA-8", "Canceled", capabilities=())
        cases.set_guild_status(board, "IMA-2", "cancelled")

        for name in ("requirements_without_plans", "plans_without_capabilities"):
            self.assertEqual([row for row in listed(board, name) if row["id"] in ("IMA-1", "IMA-2", "IMA-9")], [])
        self.assertEqual(plan_ids(board, "requirements_without_plans"), ["IMA-8"])

    def test_the_rows_of_a_project_that_is_not_draft_are_not_define_gaps(self):
        for project in ("proposed", "approved", "in-progress", "done"):
            board = world(project, plans=("cancelled",))
            cases.set_guild_status(board, "IMA-1", "cancelled")
            with self.subTest(project=project):
                for name in ("projects_without_requirements", "requirements_without_plans",
                             "plans_without_capabilities"):
                    self.assertEqual(listed(board, name), [])

    def test_a_fully_written_draft_project_is_listed_to_propose_with_its_counts(self):
        board = world("draft", plans=("open", "open", "cancelled"))
        cases.add_requirement(board, "IMA-8", "P-IMA-1", "Todo")
        cases.add_plan(board, "IMA-9", "IMA-8")
        cases.add_requirement(board, "IMA-10", "P-IMA-1", "Canceled")

        rows = listed(board, "projects_to_propose")

        self.assertEqual(rows, [{"id": "P-IMA-1", "goal": "Goal", "priority": 3, "requirements": 2, "plans": 3,
                                 "title": "P-IMA-1"}])

    def test_a_draft_project_that_is_not_fully_written_is_not_listed_to_propose(self):
        no_requirement = world("draft", "cancelled")
        no_plan = world("draft", plans=("cancelled",))
        no_capability = world("draft")
        cases.find(no_capability, "IMA-2")["labels"] = ["kind-build"]
        one_requirement_bare = world("draft")
        cases.add_requirement(one_requirement_bare, "IMA-8", "P-IMA-1", "Todo")

        for name, board in (("all requirements cancelled", no_requirement), ("a requirement without a plan", no_plan),
                            ("a plan without a capability", no_capability),
                            ("another requirement without a plan", one_requirement_bare)):
            with self.subTest(case=name):
                self.assertEqual(listed(board, "projects_to_propose"), [])


class ProjectStageListsTest(guard.GuardedTestCase):
    """REQ-124 criteria 4 to 8."""

    def test_a_proposed_project_is_listed_with_its_counts_and_its_stop_issues(self):
        board = world("proposed", plans=("open", "open"))
        cases.add_issue(board, "IMA-8", "P-IMA-1", "IMA-1", source="requirement")
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", source="requirement", status="In Progress")
        cases.add_issue(board, "IMA-10", "P-IMA-1", "IMA-1", source="requirement", status="Done")
        cases.add_issue(board, "IMA-11", "P-IMA-1", "IMA-1", source="review")

        rows = listed(board, "projects_proposed")

        self.assertEqual(rows, [{"id": "P-IMA-1", "goal": "Goal", "priority": 3, "requirements": 1, "plans": 2,
                                 "stop_issues": 2, "created_at": "2026-12-03T09:00:00.000Z",
                                 "title": "P-IMA-1"}])
        self.assertEqual(list(rows[0]), ["id", "goal", "priority", "requirements", "plans", "stop_issues",
                                         "created_at", "title"])

    def test_a_proposed_project_with_no_stop_issue_shows_0(self):
        self.assertEqual(listed(world("proposed"), "projects_proposed")[0]["stop_issues"], 0)

    def test_an_approved_or_running_project_whose_dependencies_are_done_is_listed_with_its_counts(self):
        board = world("in-progress", plans=("open", "open", "in-progress", "done", "cancelled"))
        cases.set_record_field(cases.find(board, "P-IMA-1"), "shape", "parallel")

        rows = listed(board, "projects_ready")

        self.assertEqual(rows, [{"id": "P-IMA-1", "goal": "Goal", "priority": 3, "status": "in-progress",
                                 "shape": "parallel", "plans_open": 2, "plans_running": 1, "plans_done": 1,
                                 "title": "P-IMA-1"}])

    def test_the_shape_is_a_dash_when_the_record_names_none(self):
        self.assertEqual(listed(world("approved"), "projects_ready")[0]["shape"], "-")

    def test_a_project_with_a_dependency_that_is_not_done_is_not_ready_and_other_statuses_are_not_ready(self):
        board = world("approved")
        add_project_world(board, "P-IMA-2", "in-progress")
        cases.set_record_field(cases.find(board, "P-IMA-1"), "depends_on", "P-IMA-2")
        self.assertEqual(plan_ids(board, "projects_ready"), ["P-IMA-2"])
        for status in ("draft", "proposed", "for-human-review", "done", "cancelled"):
            with self.subTest(status=status):
                self.assertEqual(listed(world(status), "projects_ready"), [])

    def test_a_done_project_with_no_review_is_listed_to_review_with_the_time_it_became_done(self):
        board = world("done", plans=("done",))
        project = cases.find(board, "P-IMA-1")
        project["completed_at"] = "2026-12-09T14:00:00.000Z"
        cases.set_record_field(project, "review_rounds", 1)

        rows = listed(board, "projects_to_review")

        self.assertEqual(rows, [{"id": "P-IMA-1", "goal": "Goal", "priority": 3, "review_rounds": 1,
                                 "done_at": "2026-12-09T14:00:00.000Z", "title": "P-IMA-1"}])

    def test_the_time_it_became_done_is_the_updated_time_when_there_is_no_completed_time(self):
        board = world("done", plans=("done",))

        self.assertEqual(listed(board, "projects_to_review")[0]["done_at"], "2026-12-09T09:00:00.000Z")

    def test_a_reviewed_project_a_project_for_human_review_and_a_running_one_are_not_listed_to_review(self):
        reviewed = world("done", plans=("done",), documented=True)
        waiting = world("for-human-review", plans=("done",), documented=True)
        self.assertEqual(cases.find(waiting, "P-IMA-1")["status"], "In Review")
        running = world("in-progress")

        for board in (reviewed, waiting, running):
            self.assertEqual(listed(board, "projects_to_review"), [])

    def test_projects_to_review_are_ordered_by_priority_then_the_time_they_were_done_then_identifier(self):
        board = world("done", plans=("done",))
        add_project_world(board, "P-IMA-2", "done")
        add_project_world(board, "P-IMA-3", "done")
        add_project_world(board, "P-IMA-4", "done", priority=1)
        for project_id, done in (("P-IMA-1", "2026-12-09T10:00:00.000Z"), ("P-IMA-2", "2026-12-08T10:00:00.000Z"),
                                 ("P-IMA-3", "2026-12-08T10:00:00.000Z"), ("P-IMA-4", "2026-12-10T10:00:00.000Z")):
            cases.find(board, project_id)["completed_at"] = done
        cases.find(board, "P-IMA-4")["priority"] = 1
        cases.set_record_field(cases.find(board, "P-IMA-4"), "priority", 1)

        self.assertEqual(plan_ids(board, "projects_to_review"), ["P-IMA-4", "P-IMA-2", "P-IMA-3", "P-IMA-1"])

    def test_a_reviewed_project_with_no_documentation_is_listed_to_document_with_its_open_issues(self):
        board = world("done", plans=("done",))
        cases.set_record_field(cases.find(board, "P-IMA-1"), "reviewed_by", "reviewer")
        cases.set_record_field(cases.find(board, "P-IMA-1"), "reviewed_at", "2026-12-09T15:00:00Z")
        cases.add_issue(board, "IMA-8", "P-IMA-1")
        cases.add_issue(board, "IMA-9", "P-IMA-1", status="In Progress")
        cases.add_issue(board, "IMA-10", "P-IMA-1", status="Done")
        cases.add_issue(board, "IMA-11", "P-IMA-1", status="Canceled")

        rows = listed(board, "projects_to_document")

        self.assertEqual(rows, [{"id": "P-IMA-1", "goal": "Goal", "priority": 3,
                                 "reviewed_at": "2026-12-09T15:00:00Z", "open_issues": 2, "title": "P-IMA-1"}])

    def test_a_documented_or_unreviewed_project_is_not_listed_to_document(self):
        self.assertEqual(listed(world("done", plans=("done",), documented=True), "projects_to_document"), [])
        self.assertEqual(listed(world("done", plans=("done",)), "projects_to_document"), [])


class WaitingForOwnerTest(guard.GuardedTestCase):
    """REQ-124 criteria 8, 12 and 13: for human review and sent back."""

    def waiting_board(self, in_review=True, move_text="done -> for-human-review", **extra):
        """P-IMA-1 in the Project status In Review (or, with `in_review` false, In Progress with a move into
        review: the owner sent it back)."""
        board = world("for-human-review" if in_review else "in-progress", "done", ("done",), documented=True)
        project = cases.find(board, "P-IMA-1")
        project["comments"] = []
        cases.add_comment(board, "P-IMA-1", "move", "orchestrator", "2026-12-09T16:20:00Z", move_text)
        project.update(extra)
        return board

    def test_a_project_for_human_review_is_listed_with_its_fields(self):
        board = self.waiting_board()
        cases.set_record_field(cases.find(board, "P-IMA-1"), "pull_request_url", "https://example.test/pull/1")

        rows = listed(board, "projects_for_human_review")

        self.assertEqual(rows, [{"id": "P-IMA-1", "goal": "Goal", "priority": 3,
                                 "reviewed_at": "2026-12-09T15:00:00Z", "documented_at": "2026-12-09T16:00:00Z",
                                 "pull_request_url": "https://example.test/pull/1",
                                 "waiting_since": "2026-12-09T16:20:00Z", "title": "P-IMA-1"}])

    def test_waiting_since_is_the_updated_time_when_there_is_no_move_into_review_and_empty_without_one(self):
        board = self.waiting_board()
        cases.find(board, "P-IMA-1")["comments"] = []
        self.assertEqual(listed(board, "projects_for_human_review")[0]["waiting_since"], "2026-12-09T09:00:00.000Z")
        del cases.find(board, "P-IMA-1")["updated_at"]
        self.assertEqual(listed(board, "projects_for_human_review")[0]["waiting_since"], "")

    def test_projects_for_human_review_are_listed_oldest_review_first(self):
        board = self.waiting_board()
        for project_id, reviewed in (("P-IMA-2", "2026-12-08T10:00:00Z"), ("P-IMA-3", "2026-12-10T10:00:00Z")):
            cases.add_project(board, project_id, "Goal", "In Review", [],
                              reviewed_by="reviewer", reviewed_at=reviewed, review_rounds="1",
                              documented_at=reviewed)

        self.assertEqual(plan_ids(board, "projects_for_human_review"), ["P-IMA-2", "P-IMA-1", "P-IMA-3"])

    def test_a_project_that_the_owner_sent_back_is_listed_with_its_fields(self):
        board = self.waiting_board(in_review=False)
        cases.add_requirement(board, "IMA-8", "P-IMA-1", "Todo")
        cases.add_plan(board, "IMA-9", "IMA-8", kind="fix")
        cases.add_plan(board, "IMA-10", "IMA-8", "Canceled", kind="fix")
        cases.add_plan(board, "IMA-11", "IMA-8", "Done", kind="fix")
        cases.add_plan(board, "IMA-12", "IMA-8", kind="build")
        cases.add_issue(board, "IMA-13", "P-IMA-1")
        cases.set_record_field(cases.find(board, "P-IMA-1"), "review_rounds", 1)

        rows = listed(board, "projects_sent_back")

        self.assertEqual(rows, [{"id": "P-IMA-1", "goal": "Goal", "review_rounds": 1,
                                 "reviewed_at": "2026-12-09T15:00:00Z", "moved_at": "2026-12-09T16:20:00Z",
                                 "reason": "", "open_issues": 1, "fix_plans": 2, "title": "P-IMA-1"}])
        self.assertEqual(listed(board, "projects_for_human_review"), [])

    def test_a_project_in_the_status_in_review_is_for_human_review_and_never_sent_back(self):
        board = self.waiting_board()

        self.assertEqual(cases.find(board, "P-IMA-1")["status"], "In Review")
        self.assertEqual(plan_ids(board, "projects_for_human_review"), ["P-IMA-1"])
        self.assertEqual(plan_ids(board, "projects_sent_back"), [])

    def test_a_project_in_review_stays_for_human_review_with_stamps_a_move_and_a_send_back_comment(self):
        board = self.waiting_board()
        cases.add_raw_comment(board, "P-IMA-1", "Send back: more tests", created_at="2026-12-09T17:00:00.000Z")

        self.assertEqual(plan_ids(board, "projects_for_human_review"), ["P-IMA-1"])
        self.assertEqual(plan_ids(board, "projects_sent_back"), [])

    def test_the_old_label_on_an_in_progress_project_makes_it_neither_waiting_nor_sent_back_unknown_label(self):
        board = self.waiting_board(in_review=False, move_text="done -> in-progress")
        cases.set_status(board, "P-IMA-1", "In Progress", ["for-human-review"])

        result = cases.output(board)

        self.assertEqual((result["projects_for_human_review"], result["projects_sent_back"]), ([], []))
        self.assertEqual(row_of(result, "projects", "P-IMA-1")["status"], "in-progress")

    def test_the_old_label_on_an_in_review_project_changes_nothing_unknown_label(self):
        board = self.waiting_board()
        cases.set_status(board, "P-IMA-1", "In Review", ["for-human-review"])

        self.assertEqual(plan_ids(board, "projects_for_human_review"), ["P-IMA-1"])

    def test_a_project_in_a_renamed_in_review_status_is_for_human_review(self):
        board = self.waiting_board()
        cases.set_status(board, "P-IMA-1", "Waiting for review")
        board["names"] = {"status_project_in_review": "Waiting for review"}

        self.assertEqual(plan_ids(board, "projects_for_human_review"), ["P-IMA-1"])

    def test_the_plans_of_a_project_in_review_are_in_neither_ready_nor_blocked(self):
        board = self.waiting_board()
        cases.add_requirement(board, "IMA-8", "P-IMA-1", "Todo")
        cases.add_plan(board, "IMA-9", "IMA-8", "Todo")

        self.assertEqual(plan_ids(board, "plans_ready") + plan_ids(board, "plans_blocked"), [])

    # ---- the reason of a send back (the text after `Send back:` of a newer Project comment) ----

    def reason_of(self, *comments):
        """The `reason` of the sent-back project P-IMA-1 after these Project comments, (time, body)."""
        board = self.waiting_board(in_review=False)
        for number, (time, body) in enumerate(comments):
            cases.add_raw_comment(board, "P-IMA-1", body, created_at=time, id="owner-%d" % number)
        rows = listed(board, "projects_sent_back")
        self.assertEqual(ids(rows), ["P-IMA-1"])
        return rows[0]["reason"]

    def test_the_reason_is_the_text_after_send_back_of_a_comment_newer_than_the_move_into_review(self):
        self.assertEqual(self.reason_of(("2026-12-09T17:00:00.000Z", "Send back: The tests miss the login case")),
                         "The tests miss the login case")

    def test_a_send_back_comment_older_than_the_move_into_review_gives_no_reason(self):
        self.assertEqual(self.reason_of(("2026-12-09T15:00:00.000Z", "Send back: from an earlier round")), "")

    def test_a_send_back_comment_made_at_the_time_of_the_move_gives_no_reason(self):
        self.assertEqual(self.reason_of(("2026-12-09T16:20:00.000Z", "Send back: same second")), "")

    def test_no_send_back_comment_gives_an_empty_reason_and_the_project_is_still_sent_back(self):
        self.assertEqual(self.reason_of(), "")
        self.assertEqual(self.reason_of(("2026-12-09T17:00:00.000Z", "A remark that is not a send back")), "")

    def test_the_newest_send_back_comment_gives_the_reason_by_created_time_not_by_order_in_the_list(self):
        self.assertEqual(self.reason_of(("2026-12-09T19:00:00.000Z", "Send back: second thoughts"),
                                        ("2026-12-09T17:00:00.000Z", "Send back: first thoughts")),
                         "second thoughts")

    def test_a_comment_that_only_contains_send_back_later_in_its_text_is_not_a_reason(self):
        self.assertEqual(self.reason_of(("2026-12-09T17:00:00.000Z", "Please do not Send back: this one")), "")
        self.assertEqual(self.reason_of(("2026-12-09T17:00:00.000Z", "send back: lower case")), "")

    def test_the_reason_ignores_leading_blank_space_and_trims_the_text(self):
        self.assertEqual(self.reason_of(("2026-12-09T17:00:00.000Z", "  Send back:   needs a fix  \n")), "needs a fix")

    def test_a_send_back_comment_with_no_created_time_gives_no_reason(self):
        board = self.waiting_board(in_review=False)
        cases.add_raw_comment(board, "P-IMA-1", "Send back: no time")
        del cases.find(board, "P-IMA-1")["comments"][-1]["created_at"]

        self.assertEqual(listed(board, "projects_sent_back")[0]["reason"], "")

    def test_a_send_back_comment_is_not_a_guild_comment_and_breaks_no_grammar(self):
        board = self.waiting_board(in_review=False)
        cases.add_raw_comment(board, "P-IMA-1", "Send back: more tests", created_at="2026-12-09T17:00:00.000Z")

        self.assertNotIn("comment-grammar", cases.breach_names(cases.output(board)))

    def test_a_send_back_comment_without_a_move_into_review_does_not_make_a_sent_back_project(self):
        board = self.waiting_board(in_review=False, move_text="done -> in-progress")
        cases.add_raw_comment(board, "P-IMA-1", "Send back: more tests", created_at="2026-12-09T17:00:00.000Z")

        self.assertEqual(listed(board, "projects_sent_back"), [])

    def test_a_running_project_with_stamps_whose_newest_move_is_another_move_is_not_sent_back(self):
        for text in ("done -> in-progress", "approved -> in-progress", "in-progress -> done"):
            board = self.waiting_board(in_review=False, move_text=text)
            with self.subTest(move=text):
                self.assertEqual(listed(board, "projects_sent_back"), [])
                self.assertEqual(listed(board, "projects_for_human_review"), [])

    def test_only_the_newest_move_comment_counts_and_by_created_time(self):
        board = self.waiting_board(in_review=False)
        cases.add_comment(board, "P-IMA-1", "move", "orchestrator", "2026-12-09T17:00:00Z", "done -> in-progress")
        self.assertEqual(listed(board, "projects_sent_back"), [])
        cases.add_comment(board, "P-IMA-1", "move", "orchestrator", "2026-12-09T18:00:00Z",
                          "in-progress -> for-human-review")
        self.assertEqual(plan_ids(board, "projects_sent_back"), ["P-IMA-1"])
        self.assertEqual(listed(board, "projects_sent_back")[0]["moved_at"], "2026-12-09T18:00:00Z")

    def test_a_sent_back_project_needs_both_review_stamps(self):
        for field in ("reviewed_by", "reviewed_at"):
            board = self.waiting_board(in_review=False)
            cases.set_record_field(cases.find(board, "P-IMA-1"), field, None)
            with self.subTest(missing=field):
                self.assertEqual(listed(board, "projects_sent_back"), [])

    def test_a_project_is_in_at_most_one_of_the_two_lists(self):
        for board in (self.waiting_board(), self.waiting_board(in_review=False), cases.clean_board()):
            result = cases.output(board)
            self.assertEqual(set(ids(result["projects_sent_back"])) & set(ids(result["projects_for_human_review"])),
                             set())

    def test_on_the_sample_the_two_lists_hold_the_two_waiting_projects(self):
        result = cases.output(cases.clean_board())

        self.assertEqual(ids(result["projects_for_human_review"]), ["P-IMA-2"])
        self.assertEqual(ids(result["projects_sent_back"]), ["P-IMA-3"])
        sent_back = result["projects_sent_back"][0]
        self.assertEqual((sent_back["fix_plans"], sent_back["open_issues"], sent_back["review_rounds"]), (1, 1, 1))
        self.assertEqual(sent_back["reason"], "the reset link must also work on the phone")
        self.assertEqual(list(sent_back), ["id", "goal", "review_rounds", "reviewed_at", "moved_at", "reason",
                                           "open_issues", "fix_plans", "title"])

    def test_both_kinds_are_marked_waiting_for_owner_in_the_rows_and_no_other_project_is(self):
        result = cases.output(cases.clean_board())

        flags = {row["id"]: row["waiting_for_owner"] for row in result["rows"]["projects"]}

        self.assertEqual({key for key, flag in flags.items() if flag}, {"P-IMA-2", "P-IMA-3"})
        self.assertEqual(set(flags.values()), {True, False})
        self.assertEqual(row_of(result, "projects", "P-IMA-2")["status"], "for-human-review")
        self.assertEqual(row_of(result, "projects", "P-IMA-3")["status"], "in-progress")


class GoalsCompleteTest(guard.GuardedTestCase):
    """REQ-124 criterion 9."""

    def goal_board(self, *projects, standing=False, goal_status="Active"):
        """projects: (status word, documented)."""
        board = cases.blank_board()
        cases.add_goal(board, "Goal", goal_status, standing=standing)
        for number, (word, documented) in enumerate(projects, 1):
            record = dict(reviewed_by="reviewer", reviewed_at="2026-12-09T15:00:00Z", review_rounds="1",
                          documented_at="2026-12-09T16:00:00Z") if documented else {}
            cases.add_project(board, "P-IMA-%d" % number, "Goal", **record)
            cases.set_guild_status(board, "P-IMA-%d" % number, word)
        return board

    def test_a_goal_with_a_done_documented_project_and_nothing_else_live_is_complete(self):
        board = self.goal_board(("done", True), ("cancelled", False))

        rows = listed(board, "goals_complete")

        self.assertEqual(rows, [{"id": "Goal", "priority": 3, "success_criteria": "The goal Goal is met.",
                                 "title": "Goal", "auto_close": True}])

    def test_an_open_goal_may_be_complete_too(self):
        self.assertEqual(plan_ids(self.goal_board(("done", True), goal_status="Planned"), "goals_complete"), ["Goal"])

    def test_a_standing_goal_stays_listed_with_auto_close_false(self):
        rows = listed(self.goal_board(("done", True), standing=True), "goals_complete")

        self.assertEqual([(row["id"], row["auto_close"]) for row in rows], [("Goal", False)])

    def test_a_goal_is_not_complete_when_one_requirement_of_the_rule_is_missing(self):
        for name, board in (("no project", self.goal_board()),
                            ("only cancelled projects", self.goal_board(("cancelled", False))),
                            ("a done project that is not documented", self.goal_board(("done", False))),
                            ("a project still running", self.goal_board(("done", True), ("in-progress", False))),
                            ("a project for human review", self.goal_board(("done", True), ("for-human-review", True))),
                            ("a draft project", self.goal_board(("done", True), ("draft", False))),
                            ("a done goal", self.goal_board(("done", True), goal_status="Completed")),
                            ("a goal that is cancelled", self.goal_board(("done", True)))):
            if name == "a goal that is cancelled":
                board["initiatives"][0]["description"] = board["initiatives"][0]["description"].replace(
                    "markers:", "markers: goal-cancelled")
            with self.subTest(case=name):
                self.assertEqual(listed(board, "goals_complete"), [])


class ProgressListsTest(guard.GuardedTestCase):
    """REQ-124 criteria 10 and 11."""

    def board(self):
        board = world("in-progress", "in-progress", ("done", "done", "cancelled", "open"))
        cases.add_requirement(board, "IMA-8", "P-IMA-1", "Done")
        cases.add_plan(board, "IMA-9", "IMA-8", "Done")
        cases.add_requirement(board, "IMA-10", "P-IMA-1", "Canceled")
        cases.add_plan(board, "IMA-11", "IMA-10", "Canceled")
        cases.add_issue(board, "IMA-12", "P-IMA-1")
        return board

    def test_requirement_progress_leaves_cancelled_plans_out_of_the_totals_and_counts_them_apart(self):
        rows = {row["id"]: row for row in listed(self.board(), "requirement_progress")}

        self.assertEqual(rows["IMA-1"], {"id": "IMA-1", "project": "P-IMA-1", "status": "in-progress",
                                         "priority": 3, "plans_total": 3, "plans_done": 2,
                                         "title": "Requirement IMA-1", "plans_cancelled": 1})
        self.assertEqual((rows["IMA-10"]["plans_total"], rows["IMA-10"]["plans_cancelled"]), (0, 1))

    def test_project_progress_leaves_cancelled_requirements_out_and_has_open_issues_and_after_done(self):
        board = self.board()
        rows = {row["id"]: row for row in listed(board, "project_progress")}

        self.assertEqual(rows["P-IMA-1"], {"id": "P-IMA-1", "goal": "Goal", "status": "in-progress",
                                           "priority": 3, "shape": "-", "requirements_total": 2,
                                           "requirements_done": 1, "open_issues": 1, "after_done": "-",
                                           "title": "P-IMA-1", "requirements_cancelled": 1})

    def test_after_done_is_documented_reviewed_or_a_dash(self):
        reviewed = world("done", plans=("done",))
        cases.set_record_field(cases.find(reviewed, "P-IMA-1"), "reviewed_at", "2026-12-09T15:00:00Z")
        for board, expected in ((world("done", plans=("done",), documented=True), "documented"),
                                (reviewed, "reviewed"), (world("done", plans=("done",)), "-")):
            with self.subTest(expected=expected):
                self.assertEqual(listed(board, "project_progress")[0]["after_done"], expected)

    def test_goal_progress_leaves_cancelled_projects_out_and_counts_them_apart(self):
        board = world("in-progress")
        add_project_world(board, "P-IMA-2", "done")
        add_project_world(board, "P-IMA-3", "cancelled")

        row = listed(board, "goal_progress")[0]

        self.assertEqual(row, {"id": "Goal", "status": "in-progress", "priority": 3, "projects_total": 2,
                               "projects_done": 1, "success_criteria": "The goal Goal is met.", "title": "Goal",
                               "projects_cancelled": 1})

    def test_the_rows_of_a_level_with_no_children_have_zero_totals(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal")

        row = listed(board, "goal_progress")[0]

        self.assertEqual((row["projects_total"], row["projects_done"], row["projects_cancelled"]), (0, 0, 0))

    def test_in_progress_rows_come_first_and_cancelled_rows_last(self):
        board = cases.blank_board()
        for name, status, cancelled in (("g-cancelled", "Planned", True), ("g-done", "Completed", False),
                                        ("g-open", "Planned", False), ("g-active", "Active", False)):
            cases.add_goal(board, name, status, cancelled=cancelled)
        for name, word in (("P-IMA-1", "cancelled"), ("P-IMA-2", "draft"), ("P-IMA-3", "done"),
                           ("P-IMA-4", "approved"), ("P-IMA-5", "in-progress"), ("P-IMA-6", "proposed")):
            cases.add_project(board, name, "g-active")
            cases.set_guild_status(board, name, word)
        for name, word in (("IMA-1", "cancelled"), ("IMA-2", "done"), ("IMA-3", "open"), ("IMA-4", "in-progress")):
            cases.add_requirement(board, name, "P-IMA-5")
            cases.set_guild_status(board, name, word)

        result = cases.output(board)

        self.assertEqual(ids(result["goal_progress"]), ["g-active", "g-open", "g-done", "g-cancelled"])
        self.assertEqual(ids(result["project_progress"]),
                         ["P-IMA-5", "P-IMA-4", "P-IMA-6", "P-IMA-2", "P-IMA-3", "P-IMA-1"])
        self.assertEqual(ids(result["requirement_progress"]), ["IMA-4", "IMA-3", "IMA-2", "IMA-1"])

    def test_on_the_sample_the_progress_of_the_goals_matches_the_projects(self):
        result = cases.output(cases.clean_board())

        goal = next(row for row in result["goal_progress"] if row["id"] == "Onboarding")

        self.assertEqual((goal["projects_total"], goal["projects_done"], goal["projects_cancelled"]), (7, 1, 0))
        old = next(row for row in result["goal_progress"] if row["id"] == "Old idea")
        self.assertEqual((old["projects_total"], old["projects_cancelled"], old["status"]), (0, 1, "cancelled"))


# ---- REQ-141: issues and the library, brief facts and recent changes -------------------------------------------

def issue_world():
    board = world("in-progress", "in-progress", ("in-progress", "open"))
    return board


class IssueListsTest(guard.GuardedTestCase):
    """REQ-141 criteria 1 to 3."""

    def test_an_open_issue_is_listed_with_the_fields_of_the_requirement(self):
        board = issue_world()
        issue = cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", severity="critical",
                                found_by="reviewer", fix_plan="IMA-3")
        issue.update(file="src/a.py", line=12)

        rows = listed(board, "open_issues")

        self.assertEqual(rows, [{"id": "IMA-9", "project": "P-IMA-1", "requirement": "IMA-1", "plan": "IMA-2",
                                 "source": "review", "severity": "critical", "severity_rank": 1,
                                 "status": "open", "found_by": "reviewer", "fix_plan": "IMA-3",
                                 "file": "src/a.py", "line": 12, "created_at": "2026-12-09T15:00:00.000Z",
                                 "title": "Issue IMA-9"}])

    def test_an_in_progress_issue_is_open_and_a_done_or_wontfix_issue_is_not(self):
        board = issue_world()
        cases.add_issue(board, "IMA-9", "P-IMA-1", status="In Progress")
        cases.add_issue(board, "IMA-10", "P-IMA-1", status="Done")
        cases.add_issue(board, "IMA-11", "P-IMA-1", status="Canceled")

        self.assertEqual(plan_ids(board, "open_issues"), ["IMA-9"])

    def test_the_severity_rank_runs_from_critical_1_to_nit_4_and_the_order_is_rank_created_identifier(self):
        board = issue_world()
        for issue_id, severity, created in (("IMA-10", "minor", "2026-12-09T10:00:00.000Z"),
                                            ("IMA-11", "critical", "2026-12-09T12:00:00.000Z"),
                                            ("IMA-12", "nit", "2026-12-09T08:00:00.000Z"),
                                            ("IMA-13", "critical", "2026-12-09T11:00:00.000Z"),
                                            ("IMA-14", "major", "2026-12-09T09:00:00.000Z"),
                                            ("IMA-15", "minor", "2026-12-09T10:00:00.000Z")):
            cases.add_issue(board, issue_id, "P-IMA-1", severity=severity, created_at=created)

        rows = listed(board, "open_issues")

        self.assertEqual(ids(rows), ["IMA-13", "IMA-11", "IMA-14", "IMA-10", "IMA-15", "IMA-12"])
        self.assertEqual([row["severity_rank"] for row in rows], [1, 1, 2, 3, 3, 4])

    def test_an_issue_on_cancelled_work_is_not_listed_as_open(self):
        for level in ("plan", "requirement", "project"):
            board = issue_world()
            cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2")
            cases.set_guild_status(board, {"plan": "IMA-2", "requirement": "IMA-1", "project": "P-IMA-1"}[level],
                                   "cancelled")
            with self.subTest(level=level):
                self.assertEqual(listed(board, "open_issues"), [])

    def test_an_issue_with_no_severity_label_reads_its_severity_from_the_priority_and_else_is_major(self):
        board = issue_world()
        by_priority = cases.add_issue(board, "IMA-9", "P-IMA-1")
        by_priority["labels"] = ["review-finding", "source-review"]
        by_priority["priority"] = 4
        neither = cases.add_issue(board, "IMA-10", "P-IMA-1")
        neither["labels"] = ["review-finding", "source-review"]
        del neither["priority"]

        severity = {row["id"]: row["severity"] for row in listed(board, "open_issues")}

        self.assertEqual(severity, {"IMA-9": "nit", "IMA-10": "major"})

    def test_issues_without_fix_are_the_open_issues_with_no_fix_plan_and_not_of_the_requirement_source(self):
        board = issue_world()
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", source="discovered", severity="minor")
        cases.add_issue(board, "IMA-10", "P-IMA-1", "IMA-1", source="review", severity="critical")
        cases.add_issue(board, "IMA-11", "P-IMA-1", "IMA-1", source="requirement")
        cases.add_issue(board, "IMA-12", "P-IMA-1", "IMA-1", fix_plan="IMA-3")
        cases.add_issue(board, "IMA-13", "P-IMA-1", "IMA-1", status="In Progress")
        cases.add_issue(board, "IMA-14", "P-IMA-1", "IMA-1", status="Done")

        rows = listed(board, "issues_without_fix")

        self.assertEqual(ids(rows), ["IMA-10", "IMA-9"])
        self.assertEqual(rows[0], {"id": "IMA-10", "project": "P-IMA-1", "requirement": "IMA-1",
                                   "source": "review", "severity": "critical", "title": "Issue IMA-10"})

    def test_an_issue_on_cancelled_work_does_not_need_a_fix(self):
        board = issue_world()
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2")
        cases.set_guild_status(board, "IMA-2", "cancelled")

        self.assertEqual(listed(board, "issues_without_fix"), [])

    def test_an_issue_open_on_cancelled_work_is_listed_with_its_most_specific_cancelled_level_first(self):
        board = issue_world()
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", source="execution", severity="critical")
        cases.set_guild_status(board, "IMA-2", "cancelled")
        cases.set_guild_status(board, "IMA-1", "cancelled")
        cases.set_guild_status(board, "P-IMA-1", "cancelled")

        rows = listed(board, "issues_open_on_cancelled_work")

        self.assertEqual(rows, [{"id": "IMA-9", "source": "execution", "severity": "critical", "status": "open",
                                 "title": "Issue IMA-9", "level": "plan", "row": "IMA-2"}])

    def test_each_cancelled_level_names_its_own_row_when_it_is_the_only_one(self):
        for level, row in (("plan", "IMA-2"), ("requirement", "IMA-1"), ("project", "P-IMA-1")):
            board = issue_world()
            cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", status="In Progress")
            cases.set_guild_status(board, row, "cancelled")
            with self.subTest(level=level):
                found = listed(board, "issues_open_on_cancelled_work")

                self.assertEqual([(r["id"], r["level"], r["row"], r["status"]) for r in found],
                                 [("IMA-9", level, row, "in-progress")])

    def test_a_done_or_wontfix_issue_is_never_listed_on_cancelled_work(self):
        board = issue_world()
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2", status="Done")
        cases.add_issue(board, "IMA-10", "P-IMA-1", "IMA-1", "IMA-2", status="Canceled")
        cases.set_guild_status(board, "P-IMA-1", "cancelled")

        self.assertEqual(listed(board, "issues_open_on_cancelled_work"), [])

    def test_an_issue_linked_only_by_a_fix_plan_to_a_cancelled_plan_is_not_on_cancelled_work(self):
        board = issue_world()
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", fix_plan="IMA-3")
        cases.set_guild_status(board, "IMA-3", "cancelled")

        self.assertEqual(listed(board, "issues_open_on_cancelled_work"), [])
        self.assertEqual(plan_ids(board, "open_issues"), ["IMA-9"])

    def test_the_list_and_the_breach_name_the_same_issues(self):
        board = issue_world()
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-2")
        cases.add_issue(board, "IMA-10", "P-IMA-1", "IMA-1")
        cases.set_guild_status(board, "IMA-2", "cancelled")
        cases.set_guild_status(board, "IMA-1", "cancelled")

        result = cases.output(board)

        flagged = {row for _id, _name, row in cases.breach_pairs(result) if _name == "issue-open-on-cancelled-work"}
        self.assertEqual(set(ids(result["issues_open_on_cancelled_work"])), flagged)
        self.assertEqual(flagged, {"IMA-9", "IMA-10"})


class DocsCurrentTest(guard.GuardedTestCase):
    """REQ-141 criterion 4."""

    def docs(self, *rows):
        board = cases.blank_board()
        for row in rows:
            cases.add_doc(board, **row)
        return board

    def test_a_current_document_is_listed_with_the_fields_of_the_requirement(self):
        board = cases.clean_board()

        row = next(r for r in listed(board, "docs_current") if r["id"] == "doc-0002")

        self.assertEqual(row, {"id": "doc-0002", "project": "P-IMA-1", "kind": "decision",
                               "keywords": ["auth", "sessions", "redis"], "status": "current",
                               "author": "librarian", "created_at": "2026-12-09T16:30:00.000Z",
                               "updated_at": "2026-12-09T16:30:00.000Z", "link_count": 1,
                               "title": "Session store: use Redis"})

    def test_a_document_that_carries_a_superseded_mark_is_hidden_and_so_is_one_a_current_document_replaces(self):
        board = self.docs(
            dict(row_id="a", title="[decision][x] Old", content="Text.\n\nSuperseded by: " + cases.doc_url("b"),
                 url=cases.doc_url("a")),
            dict(row_id="b", title="[decision][x] New", content="Text.\n\nSupersedes: " + cases.doc_url("a"),
                 url=cases.doc_url("b")),
            dict(row_id="c", title="[decision][x] Replaced but unmarked", content="Text.", url=cases.doc_url("c")),
            dict(row_id="d", title="[decision][x] Newer", content="Text.\n\nSupersedes: " + cases.doc_url("c"),
                 url=cases.doc_url("d")))

        self.assertEqual(plan_ids(board, "docs_current"), ["b", "d"])

    def test_a_draft_or_rejected_document_that_claims_to_replace_another_does_not_hide_it(self):
        for status in ("draft", "rejected"):
            board = self.docs(
                dict(row_id="a", title="[decision][x] Old", content="Text.", url=cases.doc_url("a")),
                dict(row_id="b", title="[decision][x] New", content="Text.\n\nSupersedes: " + cases.doc_url("a"),
                     url=cases.doc_url("b"), status=status))
            with self.subTest(claimer=status):
                shown = plan_ids(board, "docs_current")

                self.assertIn("a", shown)
                self.assertEqual("b" in shown, status == "draft")

    def test_two_documents_that_each_claim_to_replace_the_other_both_stay_visible(self):
        board = self.docs(
            dict(row_id="a", title="[decision][x] One", content="Supersedes: " + cases.doc_url("b"),
                 url=cases.doc_url("a")),
            dict(row_id="b", title="[decision][x] Two", content="Supersedes: " + cases.doc_url("a"),
                 url=cases.doc_url("b")))

        self.assertEqual(plan_ids(board, "docs_current"), ["a", "b"])

    def test_a_rejected_document_is_not_listed_and_a_draft_one_is(self):
        board = self.docs(dict(row_id="a", status="rejected"), dict(row_id="b", status="draft"))

        rows = listed(board, "docs_current")

        self.assertEqual([(row["id"], row["status"]) for row in rows], [("b", "draft")])

    def test_the_kind_and_keywords_come_from_the_title_and_the_listed_title_has_no_prefix(self):
        board = self.docs(dict(row_id="a", title="[runbook][ops, backups] How to restore"),
                          dict(row_id="b", title="No prefix at all"))

        rows = {row["id"]: row for row in listed(board, "docs_current")}

        self.assertEqual((rows["a"]["kind"], rows["a"]["keywords"], rows["a"]["title"]),
                         ("runbook", ["ops", "backups"], "How to restore"))
        self.assertEqual((rows["b"]["kind"], rows["b"]["keywords"], rows["b"]["title"]),
                         ("reference", [], "No prefix at all"))

    def test_documents_are_ordered_by_kind_then_identifier(self):
        board = self.docs(dict(row_id="z", title="[technical][a] T"), dict(row_id="b", title="[runbook][a] R"),
                          dict(row_id="a", title="[technical][a] T2"), dict(row_id="c", title="[business][a] B"))

        self.assertEqual(plan_ids(board, "docs_current"), ["c", "b", "a", "z"])

    def test_the_link_count_counts_links_to_other_documents_in_both_directions_once_each(self):
        board = self.docs(
            dict(row_id="a", content="See " + cases.doc_url("b") + " and again " + cases.doc_url("b")
                                     + ", and " + cases.doc_url("a") + " itself, and https://other.test/x."),
            dict(row_id="b", content="Plain."),
            dict(row_id="c", content="Back to " + cases.doc_url("a") + "."))

        counts = {row["id"]: row["link_count"] for row in listed(board, "docs_current")}

        self.assertEqual(counts, {"a": 2, "b": 1, "c": 1})


class BriefFactsTest(guard.GuardedTestCase):
    """REQ-141 criteria 5 to 8."""

    def schema_facts(self):
        """The fact names of v_brief in schema.sql, in order."""
        with open(cases.SCHEMA_SQL, encoding="utf-8") as handle:
            text = handle.read()
        view = text[text.index("CREATE VIEW v_brief AS"):]
        view = view[:view.index(" ORDER BY ord;")]
        names = re.findall(r"SELECT\s+\d+(?: AS ord)?, '([a-z_]+)'", view)
        return names

    def facts(self, board):
        result = cases.output(board)
        return result, {fact["fact"]: fact["value"] for fact in result["brief"]["facts"]}

    def test_the_facts_are_the_facts_of_v_brief_in_the_same_order_with_the_three_differences(self):
        exempt = {"actor", "events_since_checkin"}
        schema = self.schema_facts()
        produced = ids(cases.output(cases.clean_board())["brief"]["facts"], "fact")

        self.assertEqual(len(schema), 27)
        self.assertEqual(exempt - set(schema), set())
        expected = ["changes_since_checkin" if name == "events_since_checkin" else name
                    for name in schema if name != "actor"]
        expected.insert(expected.index("projects_to_document") + 1, "projects_for_human_review")
        self.assertEqual(produced, expected)

    def test_a_fact_of_the_schema_is_either_produced_or_in_the_written_exemption_list(self):
        produced = set(ids(cases.output(cases.clean_board())["brief"]["facts"], "fact"))
        exemptions = {"actor": "the script has no actor",
                      "events_since_checkin": "named changes_since_checkin here"}

        missing = [name for name in self.schema_facts() if name not in produced and name not in exemptions]

        self.assertEqual(missing, [])

    def test_the_ord_numbers_run_from_1_in_the_order_printed_and_the_values_are_text(self):
        facts = cases.output(cases.clean_board())["brief"]["facts"]

        self.assertEqual(ids(facts, "ord"), list(range(1, len(facts) + 1)))
        for fact in facts:
            self.assertIsInstance(fact["value"], str)
            self.assertEqual(sorted(fact), ["fact", "ord", "value"])

    def test_the_generated_at_fact_is_the_now_of_the_input_and_the_generated_at_of_the_output(self):
        board = cases.clean_board()
        board["now"] = "2031-05-06T07:08:09Z"

        result, facts = self.facts(board)

        self.assertEqual(facts["generated_at"], "2031-05-06T07:08:09Z")
        self.assertEqual(facts["generated_at"], result["generated_at"])
        self.assertEqual(result["brief"]["facts"][0]["fact"], "generated_at")

    def test_the_last_checkin_fact_is_the_input_value_or_null(self):
        board = cases.clean_board()
        self.assertEqual(self.facts(board)[1]["last_checkin"], "2026-12-10T06:00:00Z")
        board["last_checkin"] = None
        self.assertEqual(self.facts(board)[1]["last_checkin"], "null")

    def test_every_count_fact_is_the_length_of_its_list(self):
        for label, board in (("sample", cases.clean_board()), ("cancelled work", self.cancelled_board())):
            result, facts = self.facts(board)
            counted = ("goals_without_projects", "goals_complete", "projects_to_propose", "projects_proposed",
                       "projects_ready", "projects_to_review", "projects_to_document",
                       "projects_for_human_review", "requirements_without_plans", "plans_ready",
                       "plans_blocked", "plans_running", "plans_stuck", "issues_without_fix", "docs_current")
            with self.subTest(board=label):
                for name in counted:
                    self.assertEqual(facts[name], str(len(result[name])), name)
                self.assertEqual(facts["issues_open"], str(len(result["open_issues"])))
                self.assertEqual(facts["issues_critical"],
                                 str(sum(1 for row in result["open_issues"] if row["severity"] == "critical")))
                self.assertEqual(facts["projects_stopped"],
                                 str(sum(1 for row in result["projects_proposed"] if row["stop_issues"] > 0)))
                self.assertEqual(facts["changes_since_checkin"], str(len(result["recent_changes"])))

    def cancelled_board(self):
        board = world("in-progress", "in-progress", ("done", "open", "cancelled"))
        add_project_world(board, "P-IMA-2", "cancelled")
        cases.add_requirement(board, "IMA-8", "P-IMA-2", "Canceled")
        cases.add_goal(board, "Dropped", "Planned", cancelled=True)
        cases.add_issue(board, "IMA-9", "P-IMA-1", "IMA-1", "IMA-4", severity="critical")
        return board

    def test_the_counts_that_have_no_list_leave_cancelled_and_done_work_out(self):
        board = self.cancelled_board()
        result, facts = self.facts(board)

        self.assertEqual(facts["goals_open"], "1")
        self.assertEqual(facts["projects_open"], "1")
        self.assertEqual(facts["requirements_open"], "1")
        self.assertEqual(facts["plans_done"], "1")
        self.assertEqual(facts["projects_draft"], "0")
        self.assertEqual(facts["work_cancelled"], "4")
        self.assertEqual(facts["plans_ready"], "1")
        self.assertEqual(facts["issues_open"], "0")
        self.assertEqual(facts["issues_critical"], "0")

    def test_the_counts_of_the_sample_are_the_counts_of_the_lists_written_above(self):
        facts = self.facts(cases.clean_board())[1]

        self.assertEqual({name: facts[name] for name in ("goals_open", "projects_open", "projects_draft",
                                                         "requirements_open", "plans_done", "issues_open",
                                                         "issues_without_fix", "work_cancelled")},
                         {"goals_open": "3", "projects_open": "7", "projects_draft": "2",
                          "requirements_open": "7", "plans_done": "6", "issues_open": "2",
                          "issues_without_fix": "1", "work_cancelled": "5"})
        for name, expected in CLEAN_BOARD.items():
            if name in facts:
                self.assertEqual(facts[name], str(len(expected)), name)


class RecentChangesTest(guard.GuardedTestCase):
    """REQ-141 criteria 9 to 11."""

    def board(self, last_checkin="2026-12-10T00:00:00Z"):
        board = world("in-progress", "in-progress", ("in-progress",))
        board["last_checkin"] = last_checkin
        for key in cases.LISTS:
            for row in board[key]:
                row["comments"] = []
                row["updated_at"] = "2026-01-01T00:00:00.000Z"
        return board

    def test_a_move_comment_is_a_moved_change_with_its_time_agent_and_phrase(self):
        board = self.board()
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2026-12-10T09:41:00Z", "open -> in-progress")

        changes = cases.output(board)["recent_changes"]

        self.assertEqual(changes, [{"ts": "2026-12-10T09:41:00Z", "actor": "orchestrator", "verb": "moved",
                                    "subject_type": "plan", "subject": "IMA-2", "subject_title": "Plan IMA-2",
                                    "phrase": "open -> in-progress"}])

    def test_the_move_text_after_the_two_words_is_a_reason_and_is_not_part_of_the_phrase(self):
        board = self.board()
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2026-12-10T09:41:00Z",
                          "in-progress -> open the builder stopped")

        self.assertEqual(cases.output(board)["recent_changes"][0]["phrase"], "in-progress -> open")

    def test_a_cancel_comment_is_a_cancelled_change(self):
        board = self.board()
        cases.add_comment(board, "IMA-1", "cancelled", "user", "2026-12-10T10:00:00Z", "not wanted")

        change = cases.output(board)["recent_changes"][0]

        self.assertEqual((change["verb"], change["actor"], change["subject_type"], change["subject"]),
                         ("cancelled", "user", "requirement", "IMA-1"))
        self.assertTrue(change["phrase"].endswith("-> cancelled"))

    def test_a_row_changed_since_the_check_in_with_no_such_comment_is_an_updated_change(self):
        board = self.board()
        cases.find(board, "IMA-2")["updated_at"] = "2026-12-10T08:30:00.000Z"

        changes = cases.output(board)["recent_changes"]

        self.assertEqual(changes, [{"ts": "2026-12-10T08:30:00Z", "actor": "-", "verb": "updated",
                                    "subject_type": "plan", "subject": "IMA-2", "subject_title": "Plan IMA-2",
                                    "phrase": ""}])

    def test_a_row_with_a_move_comment_since_the_check_in_has_no_updated_entry_too(self):
        board = self.board()
        cases.find(board, "IMA-2")["updated_at"] = "2026-12-10T08:30:00.000Z"
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2026-12-10T08:00:00Z", "open -> in-progress")

        self.assertEqual([c["verb"] for c in cases.output(board)["recent_changes"]], ["moved"])

    def test_a_row_is_listed_once_for_each_move_comment_and_not_once_for_each_field(self):
        board = self.board()
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2026-12-10T08:00:00Z", "open -> in-progress")
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2026-12-10T09:00:00Z", "in-progress -> done")

        changes = cases.output(board)["recent_changes"]

        self.assertEqual([(c["ts"], c["phrase"]) for c in changes],
                         [("2026-12-10T09:00:00Z", "in-progress -> done"), ("2026-12-10T08:00:00Z", "open -> in-progress")])

    def test_comments_of_other_kinds_and_text_that_is_not_in_the_grammar_are_ignored(self):
        board = self.board()
        for kind, text in (("claim", ""), ("log", "wrote code"), ("finish", "done"), ("approved", "user"),
                           ("fact:last-checkin", "x")):
            cases.add_comment(board, "IMA-2", kind, "developer", "2026-12-10T09:00:00Z", text)
        cases.add_raw_comment(board, "IMA-2", "just a remark")
        cases.add_raw_comment(board, "IMA-2", "guild:nap developer 2026-12-10T09:00:00Z x")

        self.assertEqual(cases.output(board)["recent_changes"], [])

    def test_a_move_comment_whose_text_does_not_read_as_from_to_is_ignored(self):
        board = self.board()
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2026-12-10T09:00:00Z", "somewhere else")

        self.assertEqual(cases.output(board)["recent_changes"], [])

    def test_changes_before_the_check_in_are_left_out_and_the_check_in_time_itself_is_kept(self):
        board = self.board("2026-12-10T08:00:00Z")
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2026-12-10T07:59:59Z", "open -> in-progress")
        cases.add_comment(board, "IMA-1", "move", "orchestrator", "2026-12-10T08:00:00Z", "open -> in-progress")
        cases.find(board, "P-IMA-1")["updated_at"] = "2026-12-10T07:00:00.000Z"

        changes = cases.output(board)["recent_changes"]

        self.assertEqual([(c["subject"], c["verb"]) for c in changes], [("IMA-1", "moved")])

    def test_with_no_check_in_there_is_no_cutoff(self):
        board = self.board(None)
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2001-01-01T00:00:00Z", "open -> in-progress")
        cases.find(board, "IMA-1")["updated_at"] = "2002-02-02T00:00:00.000Z"

        changes = cases.output(board)["recent_changes"]

        self.assertEqual({(c["subject"], c["verb"]) for c in changes},
                         {("Goal", "updated"), ("P-IMA-1", "updated"), ("IMA-1", "updated"), ("IMA-2", "moved")})
        self.assertEqual(ids(changes, "subject")[-2:], ["IMA-1", "IMA-2"])

    def test_a_move_comment_with_a_time_in_the_future_is_kept_and_listed_first(self):
        board = self.board()
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2027-01-01T00:00:00Z", "open -> in-progress")
        cases.add_comment(board, "IMA-1", "move", "orchestrator", "2026-12-10T11:00:00Z", "open -> in-progress")

        self.assertEqual(ids(cases.output(board)["recent_changes"], "subject"), ["IMA-2", "IMA-1"])

    def test_the_time_of_a_change_is_the_time_written_in_the_comment_not_the_created_time(self):
        board = self.board()
        cases.add_comment(board, "IMA-2", "move", "orchestrator", "2026-12-10T09:00:00Z", "open -> in-progress",
                          created_at="2026-12-10T10:00:00.000Z")

        self.assertEqual(cases.output(board)["recent_changes"][0]["ts"], "2026-12-10T09:00:00Z")

    def test_changes_are_newest_first_and_equal_times_keep_a_fixed_order(self):
        board = self.board()
        for row_id in ("IMA-3", "IMA-2", "IMA-1"):
            if row_id == "IMA-3":
                cases.add_plan(board, "IMA-3", "IMA-1")
                cases.find(board, "IMA-3")["updated_at"] = "2026-01-01T00:00:00.000Z"
            cases.add_comment(board, row_id, "move", "orchestrator", "2026-12-10T09:00:00Z", "open -> in-progress")
        cases.add_comment(board, "P-IMA-1", "move", "orchestrator", "2026-12-10T10:00:00Z", "approved -> in-progress")

        changes = cases.output(board)["recent_changes"]

        self.assertEqual(ids(changes, "subject"), ["P-IMA-1", "IMA-1", "IMA-2", "IMA-3"])
        self.assertEqual(cases.output(board)["recent_changes"], changes)

    def test_a_board_of_exactly_100_changes_is_not_truncated(self):
        board = self.board()
        for number in range(97):
            cases.add_plan(board, "IMA-%d" % (number + 3), "IMA-1")
            cases.find(board, "IMA-%d" % (number + 3))["updated_at"] = "2026-12-10T08:00:00.000Z"
        cases.find(board, "IMA-2")["updated_at"] = "2026-12-10T08:00:00.000Z"
        cases.find(board, "IMA-1")["updated_at"] = "2026-12-10T08:00:00.000Z"
        cases.find(board, "P-IMA-1")["updated_at"] = "2026-12-10T08:00:00.000Z"

        result = cases.output(board)

        self.assertEqual(len(result["recent_changes"]), 100)
        self.assertFalse(result["recent_changes_truncated"])

    def test_more_than_100_changes_are_cut_to_100_and_the_fact_counts_them_all(self):
        board = self.board()
        for number in range(130):
            cases.add_plan(board, "IMA-%d" % (number + 3), "IMA-1")
            cases.find(board, "IMA-%d" % (number + 3))["updated_at"] = "2026-12-10T08:00:00.000Z"

        result = cases.output(board)

        self.assertEqual(len(result["recent_changes"]), 100)
        self.assertTrue(result["recent_changes_truncated"])
        facts = {fact["fact"]: fact["value"] for fact in result["brief"]["facts"]}
        self.assertEqual(facts["changes_since_checkin"], "130")
        self.assertEqual(len(result["rows"]["recent_changes"]), 100)


# ---- REQ-158: the dashboard rows ---------------------------------------------------------------------------

class DashboardRowsTest(guard.GuardedTestCase):
    """REQ-158 criteria 1 to 6."""

    def setUp(self):
        super().setUp()
        self.result = cases.output(cases.clean_board())

    def test_every_row_of_every_list_has_every_field_of_the_constant_and_no_other(self):
        for level, fields in SCRIPT.ROW_FIELDS.items():
            self.assertGreater(len(self.result["rows"][level]), 0, level)
            for row in self.result["rows"][level]:
                with self.subTest(level=level, row=row["id"]):
                    self.assertEqual(list(row), list(fields))

    def test_the_fields_of_the_requirement_are_in_the_constant(self):
        named = {
            "goals": {"id", "status", "priority", "title", "success_criteria", "auto_close", "link"},
            "projects": {"id", "goal_id", "status", "priority", "shape", "title", "approved_by", "approved_at",
                         "reviewed_by", "reviewed_at", "review_rounds", "documented_at", "pull_request_url",
                         "depends_on", "waiting_for_owner", "record_ok", "created_at", "updated_at", "link"},
            "requirements": {"id", "project_id", "status", "priority", "title", "link"},
            "plans": {"id", "requirement_id", "project_id", "goal_id", "status", "kind", "priority", "needs",
                      "files", "depends_on", "claimed_by", "started_at", "title", "link"},
            "issues": {"id", "project_id", "requirement_id", "plan_id", "source", "severity", "status",
                       "found_by", "fix_plan_id", "file", "line", "created_at", "title", "link"},
            "docs": {"id", "project_id", "kind", "keywords", "status", "author", "created_at", "updated_at",
                     "link_count", "title", "link"},
        }

        self.assertEqual({level: set(fields) for level, fields in SCRIPT.ROW_FIELDS.items()}, named)

    def test_a_row_that_knows_nothing_but_its_id_has_every_field_as_null_or_empty(self):
        board = cases.blank_board()
        board["initiatives"].append({"id": "G"})
        board["projects"].append({"id": "P-IMA-1"})
        board["issues"] += [{"id": "IMA-1"}, {"id": "IMA-2", "parent": "IMA-1"},
                            {"id": "IMA-3", "labels": ["review-finding"]}]
        board["documents"].append({"id": "doc-1"})

        rows = cases.output(board)["rows"]

        for level in SCRIPT.ROW_FIELDS:
            for row in rows[level]:
                with self.subTest(level=level):
                    self.assertEqual(list(row), list(SCRIPT.ROW_FIELDS[level]))
        self.assertIsNone(rows["goals"][0]["link"])
        self.assertIsNone(rows["plans"][0]["claimed_by"])
        self.assertIsNone(rows["issues"][0]["found_by"])
        self.assertIsNone(rows["projects"][0]["link"])

    def test_the_sample_holds_a_row_of_each_kind_and_each_kind_of_project_and_cancelled_level(self):
        rows = self.result["rows"]

        for level in ("goals", "projects", "requirements", "plans", "issues", "docs"):
            self.assertTrue(rows[level], level)
        self.assertIn("for-human-review", {row["status"] for row in rows["projects"]})
        self.assertTrue(any(row["waiting_for_owner"] and row["status"] == "in-progress" for row in rows["projects"]))
        for level in ("goals", "projects", "requirements", "plans"):
            self.assertIn("cancelled", {row["status"] for row in rows[level]}, level)
        self.assertIn("wontfix", {row["status"] for row in rows["issues"]})

    def test_cancelled_rows_are_in_the_rows_and_out_of_the_lists_and_counts(self):
        rows = self.result["rows"]

        self.assertEqual(row_of(self.result, "plans", "IMA-32")["status"], "cancelled")
        self.assertEqual(row_of(self.result, "projects", "P-IMA-9")["status"], "cancelled")
        self.assertEqual(row_of(self.result, "requirements", "IMA-31")["status"], "cancelled")
        self.assertEqual(row_of(self.result, "goals", "Old idea")["status"], "cancelled")
        for name in ("plans_ready", "plans_blocked", "plans_running", "plans_stuck"):
            self.assertNotIn("IMA-32", ids(self.result[name]))
        self.assertNotIn("P-IMA-9", ids(self.result["projects_ready"]))
        requirement = next(r for r in self.result["requirement_progress"] if r["id"] == "IMA-31")
        self.assertEqual((requirement["plans_total"], requirement["plans_cancelled"]), (0, 1))
        goal = next(row for row in self.result["goal_progress"] if row["id"] == "Old idea")
        self.assertEqual((goal["projects_total"], goal["projects_cancelled"]), (0, 1))
        self.assertEqual(len(rows["plans"]), 19)

    def test_the_priority_never_goes_down_along_a_list_of_rows(self):
        for level in ("goals", "projects", "requirements", "plans"):
            priorities = [row["priority"] for row in self.result["rows"][level]]
            with self.subTest(level=level):
                self.assertEqual(priorities, sorted(priorities))

    def test_a_row_order_case_on_a_small_board(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal")
        for name, priority, created in (("P-IMA-1", 3, "2026-12-03T09:00:00.000Z"),
                                        ("P-IMA-2", 1, "2026-12-05T09:00:00.000Z"),
                                        ("P-IMA-3", 3, "2026-12-02T09:00:00.000Z"),
                                        ("P-IMA-4", 3, "2026-12-02T09:00:00.000Z")):
            cases.add_project(board, name, "Goal", priority=priority)
            cases.find(board, name)["created_at"] = created

        self.assertEqual(ids(cases.output(board)["rows"]["projects"]), ["P-IMA-2", "P-IMA-3", "P-IMA-4", "P-IMA-1"])

    def test_the_progress_lists_the_recent_changes_and_the_brief_facts_are_the_same_objects_as_the_sections(self):
        data = cases.clean_board()
        out = SCRIPT.build_output(data)

        self.assertIs(out["rows"]["goal_progress"], out["goal_progress"])
        self.assertIs(out["rows"]["project_progress"], out["project_progress"])
        self.assertIs(out["rows"]["requirement_progress"], out["requirement_progress"])
        self.assertIs(out["rows"]["recent_changes"], out["recent_changes"])
        self.assertIs(out["rows"]["brief_facts"], out["brief"]["facts"])

    def test_the_printed_rows_hold_the_same_values_as_the_sections(self):
        rows = self.result["rows"]

        self.assertEqual(rows["goal_progress"], self.result["goal_progress"])
        self.assertEqual(rows["project_progress"], self.result["project_progress"])
        self.assertEqual(rows["requirement_progress"], self.result["requirement_progress"])
        self.assertEqual(rows["recent_changes"], self.result["recent_changes"])
        self.assertEqual(rows["brief_facts"], self.result["brief"]["facts"])

    def test_no_description_text_of_any_row_is_in_the_rows(self):
        board = cases.clean_board()
        token = "UNIQUE-BODY-TOKEN-4711"
        for key in ("initiatives", "projects", "issues"):
            for row in board[key]:
                row["description"] = token + " " + (row.get("description") or "")
        for row in board["documents"]:
            row["content"] = token + " " + (row.get("content") or "")

        text = json.dumps(cases.output(board)["rows"])

        self.assertNotIn(token, text)
        for rows in cases.output(board)["rows"].values():
            for row in rows:
                if isinstance(row, dict):
                    self.assertEqual(set(row) & {"body", "description", "content", "comments"}, set())

    def test_the_titles_are_in_the_rows(self):
        titles = {row["id"]: row["title"] for row in self.result["rows"]["requirements"]}

        self.assertEqual(titles["IMA-1"], "Users can sign up with an email")

    def test_a_project_with_an_unreadable_record_has_null_stamps_and_a_false_record_ok(self):
        board = cases.clean_board()
        cases.find(board, "P-IMA-1")["description"] += "\nand some more text after the block"

        row = row_of(cases.output(board), "projects", "P-IMA-1")

        self.assertIs(row["record_ok"], False)
        for field in ("approved_by", "approved_at", "shape", "reviewed_by", "reviewed_at", "review_rounds",
                      "documented_at", "pull_request_url"):
            self.assertIsNone(row[field], field)

    def test_a_project_with_a_readable_record_has_its_stamps_and_a_true_record_ok(self):
        row = row_of(self.result, "projects", "P-IMA-1")

        self.assertIs(row["record_ok"], True)
        self.assertEqual((row["approved_by"], row["review_rounds"], row["shape"]), ("user", 1, "single"))
        self.assertEqual(row["depends_on"], [])
        self.assertEqual(row_of(self.result, "projects", "P-IMA-2")["depends_on"], ["P-IMA-1"])

    def test_a_plan_with_no_claim_has_a_null_builder_and_a_document_with_no_prefix_is_a_reference(self):
        board = cases.clean_board()
        cases.add_doc(board, "doc-9", "Untitled note", "Some text.")

        result = cases.output(board)

        self.assertIsNone(row_of(result, "plans", "IMA-16")["claimed_by"])
        self.assertEqual(row_of(result, "plans", "IMA-14")["claimed_by"], "developer")
        doc = row_of(result, "docs", "doc-9")
        self.assertEqual((doc["kind"], doc["keywords"]), ("reference", []))

    def test_the_plan_and_issue_rows_carry_their_links_files_and_dependencies(self):
        plan = row_of(self.result, "plans", "IMA-15")
        issue = row_of(self.result, "issues", "IMA-11")

        self.assertEqual((plan["needs"], plan["files"], plan["depends_on"], plan["kind"]),
                         ("implement", ["src/lib/expiry.ts"], ["IMA-14"], "build"))
        self.assertEqual((issue["project_id"], issue["requirement_id"], issue["plan_id"], issue["fix_plan_id"],
                          issue["source"], issue["severity"], issue["file"], issue["line"]),
                         ("P-IMA-3", "IMA-7", "IMA-8", "IMA-10", "review", "minor", "src/lib/reset.ts", 10))


if __name__ == "__main__":
    unittest.main()
