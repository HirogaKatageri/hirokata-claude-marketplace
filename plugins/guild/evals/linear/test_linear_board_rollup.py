"""Unit tests of the roll-up moves of `linear_board.py` (REQ-142 criteria 1 to 11, REQ-143 criteria 1 to 9, and
REQ-159 criteria 3 and 4: the clean board has no move).

A move is `{row, level, from, to}` in guild words. The script only prints moves; it never writes. A test builds a
small board with `linear_board_cases.scenario` (one goal `Goal`, one project `P-ENG-1`, one requirement `ENG-1`
and plans `ENG-2` on, each in the guild word given), changes one thing, and compares the moves. The rows are
mocked: nothing reaches the network.
"""
import unittest

import linear_board_cases as cases
import linear_test_guard as guard

SCRIPT = cases.load_script()


def moves_of(board):
    return cases.output(board)["moves"]


def move(row, level, was, to):
    return {"row": row, "level": level, "from": was, "to": to}


def scene(goal="in-progress", project="in-progress", requirement="in-progress", plans=("in-progress",), **options):
    return cases.scenario(goal=goal, project=project, requirement=requirement, plans=plans, **options)


def send_back(board, project_id="P-ENG-1"):
    """Make a project one the owner sent back: its Project status is In Progress, it holds the review stamps
    (the scene is `documented`), and its newest move comment is the move into review. The owner's `Send back:`
    comment is not needed: it is only the reason (see `with_send_back_comment`)."""
    project = cases.find(board, project_id)
    project["comments"] = []
    cases.add_comment(board, project_id, "move", "orchestrator", "2026-12-09T16:20:00Z", "done -> for-human-review")
    return board


def with_send_back_comment(board, created_at, reason="more tests", project_id="P-ENG-1"):
    """The owner's Project comment that starts with `Send back:`. It is a plain comment, not a guild comment."""
    cases.add_raw_comment(board, project_id, "Send back: " + reason, created_at=created_at)
    return board


def second_project(board, project_id, status, documented=False, goal="Goal"):
    """Another project under the goal, with its own requirement and plan, all in the same guild word."""
    record = dict(reviewed_by="reviewer", reviewed_at="2026-12-09T15:00:00Z", review_rounds="1",
                  documented_at="2026-12-09T16:00:00Z") if documented else {}
    cases.add_project(board, project_id, goal, **record)
    cases.set_guild_status(board, project_id, status)
    return board


def mixed_board():
    """A board with several rows that move, in several chains, plus rows that must not move."""
    board = scene("open", "approved", "open", ("in-progress",))
    cases.add_requirement(board, "ENG-10", "P-ENG-1")
    cases.set_guild_status(board, "ENG-10", "open")
    cases.add_plan(board, "ENG-11", "ENG-10", "Done")
    cases.add_goal(board, "Second", "Active")
    second_project(board, "P-ENG-2", "in-progress", documented=True, goal="Second")
    cases.add_requirement(board, "ENG-20", "P-ENG-2")
    cases.set_guild_status(board, "ENG-20", "in-progress")
    cases.add_plan(board, "ENG-21", "ENG-20", "Done")
    cases.add_plan(board, "ENG-22", "ENG-20", "Canceled")
    cases.add_goal(board, "Third", "Active")
    second_project(board, "P-ENG-3", "for-human-review", documented=True, goal="Third")
    cases.add_requirement(board, "ENG-30", "P-ENG-3")
    cases.set_guild_status(board, "ENG-30", "in-progress")
    cases.add_plan(board, "ENG-31", "ENG-30", "Done")
    return board


class CleanBoardHasNoMoveTest(guard.GuardedTestCase):
    """REQ-159 criteria 3 and 4, and REQ-142 criterion 11."""

    def test_the_sample_fixture_has_no_move(self):
        self.assertEqual(moves_of(cases.clean_board()), [])

    def test_a_board_with_no_row_has_no_move(self):
        self.assertEqual(moves_of(cases.blank_board()), [])

    def test_the_move_list_of_a_run_in_a_child_process_is_the_same_list(self):
        board = mixed_board()

        self.assertEqual(cases.run_json(board)["moves"], moves_of(board))

    def test_a_board_that_is_already_rolled_up_has_no_move(self):
        for name, board in (("running chain", scene()),
                            ("all open", scene("open", "approved", "open", ("open",))),
                            ("done and documented, goal done", scene("done", "done", "done", ("done",),
                                                                      documented=True)),
                            ("all cancelled", scene("in-progress", "cancelled", "cancelled", ("cancelled",)))):
            with self.subTest(board=name):
                self.assertEqual(moves_of(board), [])


class MoveShapeTest(guard.GuardedTestCase):
    """REQ-142 criterion 1: each entry has `row`, `level`, `from` and `to`, in guild words."""

    def test_every_entry_has_exactly_the_four_keys_in_order(self):
        moves = moves_of(mixed_board())

        self.assertGreater(len(moves), 3)
        for entry in moves:
            self.assertEqual(list(entry), ["row", "level", "from", "to"])

    def test_the_words_are_guild_words_and_not_linear_words(self):
        moves = moves_of(mixed_board())
        guild = {"open", "in-progress", "done", "approved", "proposed", "draft", "for-human-review", "cancelled"}

        for entry in moves:
            self.assertIn(entry["from"], guild)
            self.assertIn(entry["to"], guild)
            self.assertIn(entry["level"], ("requirement", "project", "goal"))

    def test_the_row_is_the_identifier_of_the_row_that_moves_and_the_level_is_its_level(self):
        moves = moves_of(scene("open", "approved", "open", ("in-progress",)))

        self.assertEqual({entry["row"]: entry["level"] for entry in moves},
                         {"ENG-1": "requirement", "P-ENG-1": "project", "Goal": "goal"})

    def test_a_move_is_always_to_a_status_the_status_lists_allow(self):
        for entry in moves_of(mixed_board()):
            self.assertIn(entry["to"], ("in-progress", "done"))


class StartMovesTest(guard.GuardedTestCase):
    """REQ-142 criteria 2 to 4: a running child starts its parent."""

    def test_a_plan_in_progress_starts_an_open_requirement(self):
        self.assertEqual(moves_of(scene(requirement="open")), [move("ENG-1", "requirement", "open", "in-progress")])

    def test_one_plan_in_progress_among_others_is_enough(self):
        board = scene(requirement="open", plans=("open", "done", "in-progress", "cancelled"))

        self.assertEqual(moves_of(board), [move("ENG-1", "requirement", "open", "in-progress")])

    def test_a_requirement_already_in_progress_does_not_move(self):
        self.assertEqual(moves_of(scene(requirement="in-progress")), [])

    def test_a_plan_that_is_only_open_or_done_starts_nothing(self):
        for plans in (("open",), ("done", "open"), ("cancelled", "open")):
            board = scene(requirement="open", plans=plans)
            with self.subTest(plans=plans):
                self.assertEqual([entry for entry in moves_of(board) if entry["to"] == "in-progress"], [])

    def test_a_requirement_in_progress_starts_an_approved_project(self):
        board = scene(project="approved", requirement="in-progress", plans=("open",))

        self.assertEqual(moves_of(board), [move("P-ENG-1", "project", "approved", "in-progress")])

    def test_a_project_already_in_progress_gets_no_start(self):
        self.assertEqual(moves_of(scene(project="in-progress")), [])

    def test_a_project_that_is_draft_or_proposed_is_never_started(self):
        for status in ("draft", "proposed"):
            board = scene(project=status, requirement="in-progress", plans=("open",))
            with self.subTest(project=status):
                self.assertEqual(moves_of(board), [])

    def test_a_project_in_progress_starts_an_open_goal(self):
        board = scene(goal="open", project="in-progress")

        self.assertEqual(moves_of(board), [move("Goal", "goal", "open", "in-progress")])

    def test_a_goal_already_in_progress_gets_no_start(self):
        self.assertEqual(moves_of(scene(goal="in-progress")), [])

    def test_a_goal_that_is_done_is_not_started_again_by_a_running_project(self):
        board = scene(goal="done", project="in-progress")

        self.assertEqual(moves_of(board), [])

    def test_an_approved_project_that_has_not_started_does_not_start_its_goal(self):
        board = scene(goal="open", project="approved", requirement="open", plans=("open",))

        self.assertEqual(moves_of(board), [])

    def test_a_plan_in_progress_under_a_draft_project_gives_no_project_or_goal_move(self):
        board = scene("open", "draft", "open", ("in-progress",))

        moves = moves_of(board)

        self.assertEqual([entry for entry in moves if entry["level"] in ("project", "goal")], [])


class FinishMovesTest(guard.GuardedTestCase):
    """REQ-142 criteria 5 to 7: finished children finish their parent."""

    def test_a_requirement_with_all_plans_done_or_cancelled_and_one_done_is_done(self):
        for plans in (("done",), ("done", "done"), ("done", "cancelled"), ("cancelled", "done", "done")):
            for requirement in ("open", "in-progress"):
                board = scene(project="in-progress", requirement=requirement, plans=plans)
                with self.subTest(plans=plans, requirement=requirement):
                    self.assertEqual(moves_of(board)[0], move("ENG-1", "requirement", requirement, "done"))

    def test_a_done_plan_with_an_open_or_running_plan_beside_it_finishes_nothing(self):
        for other in ("open", "in-progress"):
            board = scene(requirement="in-progress", plans=("done", other))
            with self.subTest(other=other):
                self.assertEqual([entry for entry in moves_of(board) if entry["to"] == "done"], [])

    def test_a_requirement_with_no_plan_finishes_nothing(self):
        self.assertEqual(moves_of(scene(requirement="in-progress", plans=())), [])

    def test_a_requirement_that_is_done_does_not_move_again(self):
        self.assertEqual(moves_of(scene(project="done", requirement="done", plans=("done",))), [])

    def test_a_done_requirement_does_not_move_but_finishes_its_running_project(self):
        self.assertEqual(moves_of(scene(requirement="done", plans=("done",))),
                         [move("P-ENG-1", "project", "in-progress", "done")])

    def test_a_project_with_all_requirements_done_or_cancelled_and_one_done_is_done(self):
        board = scene(requirement="done", plans=("done",))
        cases.add_requirement(board, "ENG-10", "P-ENG-1")
        cases.set_guild_status(board, "ENG-10", "cancelled")

        self.assertEqual(moves_of(board), [move("P-ENG-1", "project", "in-progress", "done")])

    def test_an_approved_project_may_finish_without_having_started(self):
        board = scene(project="approved", requirement="done", plans=("done",))

        self.assertEqual(moves_of(board), [move("P-ENG-1", "project", "approved", "done")])

    def test_a_project_with_a_requirement_still_open_does_not_finish(self):
        board = scene(requirement="done", plans=("done",))
        cases.add_requirement(board, "ENG-10", "P-ENG-1")

        self.assertEqual(moves_of(board), [])

    def test_a_project_with_no_requirement_finishes_nothing(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal")
        cases.add_project(board, "P-ENG-1", "Goal")

        self.assertEqual(moves_of(board), [])

    def test_a_project_that_is_draft_proposed_or_done_does_not_finish(self):
        for status in ("draft", "proposed", "done"):
            board = scene(project=status, requirement="done", plans=("done",))
            with self.subTest(project=status):
                self.assertEqual(moves_of(board), [])

    def test_a_requirement_that_has_an_unknown_status_stops_the_finish(self):
        board = scene(requirement="done", plans=("done",))
        cases.add_requirement(board, "ENG-10", "P-ENG-1", "Waiting for review")

        self.assertEqual(moves_of(board), [])


class ChainTest(guard.GuardedTestCase):
    """REQ-142 criterion 8: one run prints the whole chain, child first."""

    def test_a_finish_chain_is_the_requirement_then_the_project(self):
        board = scene("in-progress", "in-progress", "in-progress", ("done",))

        self.assertEqual(moves_of(board), [move("ENG-1", "requirement", "in-progress", "done"),
                                           move("P-ENG-1", "project", "in-progress", "done")])

    def test_a_start_chain_is_the_requirement_then_the_project_then_the_goal(self):
        board = scene("open", "approved", "open", ("in-progress",))

        self.assertEqual(moves_of(board), [move("ENG-1", "requirement", "open", "in-progress"),
                                           move("P-ENG-1", "project", "approved", "in-progress"),
                                           move("Goal", "goal", "open", "in-progress")])

    def test_a_documented_finish_chain_ends_with_the_goal_closing(self):
        board = scene("in-progress", "in-progress", "in-progress", ("done",), documented=True)

        self.assertEqual(moves_of(board), [move("ENG-1", "requirement", "in-progress", "done"),
                                           move("P-ENG-1", "project", "in-progress", "done"),
                                           move("Goal", "goal", "in-progress", "done")])

    def test_a_finish_chain_from_open_work_is_still_one_run(self):
        board = scene("open", "approved", "open", ("done",))

        self.assertEqual([entry["row"] for entry in moves_of(board)], ["ENG-1", "P-ENG-1", "Goal"])

    def test_a_goal_that_is_open_and_gets_a_project_done_in_the_run_is_closed_when_documented(self):
        board = scene("open", "approved", "open", ("done",), documented=True)

        self.assertEqual(moves_of(board), [move("ENG-1", "requirement", "open", "done"),
                                           move("P-ENG-1", "project", "approved", "done"),
                                           move("Goal", "goal", "open", "done")])

    def test_a_chain_in_one_run_gives_the_same_moves_as_applying_each_round_by_hand(self):
        board = scene("open", "approved", "open", ("in-progress",))
        step = []
        for _ in range(5):
            moves = moves_of(board)
            if not moves:
                break
            first = moves[0]
            step.append(first)
            cases.apply_moves(board, [first])

        self.assertEqual([entry["row"] for entry in step], ["ENG-1", "P-ENG-1", "Goal"])


class OrderTest(guard.GuardedTestCase):
    """REQ-142 criterion 9: child first, then by identifier; the same input gives the same list."""

    def test_moves_are_requirements_then_projects_then_goals_and_then_by_identifier(self):
        moves = moves_of(mixed_board())
        rank = {"requirement": 0, "project": 1, "goal": 2}

        self.assertEqual([(rank[entry["level"]], entry["row"]) for entry in moves],
                         sorted((rank[entry["level"]], entry["row"]) for entry in moves))

    def test_the_mixed_board_gives_the_moves_in_a_known_order(self):
        self.assertEqual([(entry["level"], entry["row"], entry["to"]) for entry in moves_of(mixed_board())],
                         [("requirement", "ENG-1", "in-progress"), ("requirement", "ENG-10", "done"),
                          ("requirement", "ENG-20", "done"), ("requirement", "ENG-30", "done"),
                          ("project", "P-ENG-1", "in-progress"),
                          ("project", "P-ENG-2", "done"), ("goal", "Goal", "in-progress"),
                          ("goal", "Second", "done")])

    def test_two_runs_on_the_same_board_print_the_same_moves(self):
        board = mixed_board()

        self.assertEqual(moves_of(board), moves_of(board))
        self.assertEqual(cases.run_json(board)["moves"], cases.run_json(board)["moves"])

    def test_the_order_does_not_depend_on_the_order_of_the_input_rows(self):
        board = mixed_board()
        shuffled = mixed_board()
        for key in ("initiatives", "projects", "issues"):
            shuffled[key].reverse()

        self.assertEqual(moves_of(shuffled), moves_of(board))

    def test_the_two_moves_of_one_row_keep_the_order_start_then_close(self):
        board = scene("open", "in-progress", "in-progress", ("done",), documented=True)

        goal_moves = [entry for entry in moves_of(board) if entry["row"] == "Goal"]

        self.assertEqual(goal_moves, [move("Goal", "goal", "open", "in-progress"),
                                      move("Goal", "goal", "in-progress", "done")])


class IdempotenceTest(guard.GuardedTestCase):
    """REQ-142 criterion 10: apply the moves and run again, and there is none."""

    def assert_settles(self, board):
        first = moves_of(board)
        self.assertTrue(first)
        cases.apply_moves(board, first)
        self.assertEqual(moves_of(board), [])

    def test_a_start_chain_settles(self):
        self.assert_settles(scene("open", "approved", "open", ("in-progress",)))

    def test_a_finish_chain_settles(self):
        self.assert_settles(scene("in-progress", "in-progress", "in-progress", ("done", "cancelled")))

    def test_a_finish_chain_that_closes_a_goal_settles(self):
        self.assert_settles(scene("open", "approved", "open", ("done",), documented=True))

    def test_the_mixed_board_settles(self):
        self.assert_settles(mixed_board())

    def test_applying_the_moves_twice_changes_nothing_the_second_time(self):
        board = mixed_board()
        cases.apply_moves(board, moves_of(board))
        once = cases.output(board)["rows"]

        cases.apply_moves(board, moves_of(board))

        self.assertEqual(cases.output(board)["rows"], once)

    def test_the_statuses_after_the_moves_are_the_statuses_the_moves_name(self):
        board = mixed_board()
        moves = moves_of(board)
        cases.apply_moves(board, moves)
        rows = cases.output(board)["rows"]
        status = {}
        for level, key in (("requirement", "requirements"), ("project", "projects"), ("goal", "goals")):
            for row in rows[key]:
                status[(level, row["id"])] = row["status"]

        for entry in moves:
            self.assertEqual(status[(entry["level"], entry["row"])], entry["to"])

    def test_the_sample_after_the_moves_of_a_changed_plan_settles(self):
        board = cases.clean_board()
        cases.set_status(board, "ENG-16", "In Progress")
        moves = moves_of(board)

        cases.apply_moves(board, moves)

        self.assertEqual(moves_of(board), [])


class OwnerWaitingProjectsTest(guard.GuardedTestCase):
    """REQ-142 criterion 7 and REQ-143 criterion 8: a project for human review and a sent-back project are
    never moved and never move their goal; the rows below them still move."""

    def test_a_project_for_human_review_is_not_moved_when_its_requirements_are_done(self):
        board = scene(project="for-human-review", requirement="done", plans=("done",), documented=True)

        self.assertEqual(moves_of(board), [])

    def test_a_project_for_human_review_is_not_started_by_a_requirement_in_progress(self):
        board = scene(project="for-human-review", requirement="in-progress", plans=("in-progress",),
                      documented=True)

        self.assertEqual(moves_of(board), [])

    def test_the_requirement_under_a_project_for_human_review_still_moves(self):
        board = scene(project="for-human-review", requirement="open", plans=("in-progress",), documented=True)

        self.assertEqual(moves_of(board), [move("ENG-1", "requirement", "open", "in-progress")])

    def test_a_project_for_human_review_does_not_start_an_open_goal(self):
        board = scene(goal="open", project="for-human-review", documented=True)

        self.assertEqual(moves_of(board), [])

    def test_a_project_for_human_review_never_closes_its_goal(self):
        board = scene(project="for-human-review", requirement="done", plans=("done",), documented=True)
        second_project(board, "P-ENG-2", "done", documented=True)

        self.assertEqual(moves_of(board), [])

    def test_a_sent_back_project_is_not_finished_when_its_last_requirement_is_done(self):
        board = send_back(scene(project="in-progress", requirement="done", plans=("done",), documented=True))

        self.assertEqual(moves_of(board), [])

    def test_a_sent_back_project_does_not_start_an_open_goal(self):
        board = send_back(scene(goal="open", project="in-progress", documented=True))

        self.assertEqual(moves_of(board), [])

    def test_the_requirement_under_a_sent_back_project_still_moves_and_the_project_does_not(self):
        board = send_back(scene(project="in-progress", requirement="open", plans=("in-progress",),
                                documented=True))

        self.assertEqual(moves_of(board), [move("ENG-1", "requirement", "open", "in-progress")])

    def test_the_fix_work_of_a_sent_back_project_finishes_its_requirement_and_leaves_the_project(self):
        board = send_back(scene(project="in-progress", requirement="in-progress", plans=("done",),
                                documented=True))

        self.assertEqual(moves_of(board), [move("ENG-1", "requirement", "in-progress", "done")])

    def test_a_sent_back_project_beside_a_done_documented_one_keeps_the_goal_open(self):
        board = send_back(scene(project="in-progress", requirement="done", plans=("done",), documented=True))
        second_project(board, "P-ENG-2", "done", documented=True)

        self.assertEqual(moves_of(board), [])

    def test_a_project_whose_newest_move_is_another_move_is_an_ordinary_running_project(self):
        board = scene(goal="open", project="in-progress", requirement="done", plans=("done",), documented=True)
        project = cases.find(board, "P-ENG-1")
        project["comments"] = []
        cases.add_comment(board, "P-ENG-1", "move", "orchestrator", "2026-12-09T16:20:00Z", "done -> for-human-review")
        cases.add_comment(board, "P-ENG-1", "move", "orchestrator", "2026-12-09T17:00:00Z", "done -> in-progress")

        self.assertEqual([(entry["row"], entry["to"]) for entry in moves_of(board)],
                         [("P-ENG-1", "done"), ("Goal", "in-progress"), ("Goal", "done")])

    def test_a_project_with_the_review_stamps_missing_is_not_treated_as_sent_back(self):
        board = send_back(scene(project="in-progress", requirement="done", plans=("done",), documented=True))
        cases.set_record_field(cases.find(board, "P-ENG-1"), "reviewed_at", None)

        self.assertEqual([entry["row"] for entry in moves_of(board)], ["P-ENG-1", "Goal"])


class InReviewStatusTest(guard.GuardedTestCase):
    """REQ-142 and REQ-143 on the Project status `In Review` (linear.md 1.8 and 3.7): a project in that status
    is guild `for-human-review`; the roll-up never moves a project into it or out of it. The owner's Mark done
    and Send back are the owner's own writes."""

    def test_the_scene_of_a_project_for_human_review_is_the_status_in_review_with_no_label(self):
        board = scene(project="for-human-review", documented=True)

        project = cases.find(board, "P-ENG-1")

        self.assertEqual((project["status"], project["labels"]), ("In Review", []))

    def test_a_project_in_review_is_never_moved_whatever_state_its_requirements_are_in(self):
        for requirement, plans in (("open", ("open",)), ("in-progress", ("in-progress",)), ("done", ("done",)),
                                   ("cancelled", ("cancelled",))):
            board = scene(project="for-human-review", requirement=requirement, plans=plans, documented=True)
            with self.subTest(requirement=requirement):
                self.assertEqual([entry for entry in moves_of(board) if entry["level"] == "project"], [])
                self.assertEqual([entry for entry in moves_of(board) if entry["level"] == "goal"], [])

    def test_no_move_names_a_project_in_review_as_its_row_or_goes_into_or_out_of_for_human_review(self):
        board = scene("open", "for-human-review", "done", ("done",), documented=True)
        second_project(board, "P-ENG-2", "in-progress", documented=True)
        cases.add_requirement(board, "ENG-20", "P-ENG-2")
        cases.set_guild_status(board, "ENG-20", "done")
        cases.add_plan(board, "ENG-21", "ENG-20", "Done")

        moves = moves_of(board)

        self.assertNotIn("P-ENG-1", [entry["row"] for entry in moves])
        self.assertEqual([entry for entry in moves if "for-human-review" in (entry["from"], entry["to"])], [])

    def test_the_goal_of_a_project_in_review_is_not_complete_and_not_closed(self):
        board = scene(project="for-human-review", requirement="done", plans=("done",), documented=True)
        second_project(board, "P-ENG-2", "done", documented=True)

        result = cases.output(board)

        self.assertEqual(result["goals_complete"], [])
        self.assertEqual(result["moves"], [])

    def test_the_goal_is_complete_when_the_owner_has_set_the_project_to_completed(self):
        board = scene(project="for-human-review", requirement="done", plans=("done",), documented=True)
        cases.set_status(board, "P-ENG-1", "Completed")

        result = cases.output(board)

        self.assertEqual([row["id"] for row in result["goals_complete"]], ["Goal"])
        self.assertEqual([(entry["row"], entry["to"]) for entry in result["moves"]], [("Goal", "done")])

    def test_a_project_in_a_renamed_in_review_status_is_frozen_the_same_way(self):
        board = scene(project="for-human-review", requirement="done", plans=("done",), documented=True)
        cases.set_status(board, "P-ENG-1", "Waiting for review")
        board["names"] = {"status_project_in_review": "Waiting for review"}

        self.assertEqual(moves_of(board), [])

    def test_the_old_label_is_an_unknown_label_on_a_running_project_so_it_moves_like_any_running_project(self):
        board = scene(project="in-progress", requirement="done", plans=("done",), documented=True)
        cases.set_status(board, "P-ENG-1", "In Progress", ["for-human-review"])

        self.assertEqual([(entry["row"], entry["to"]) for entry in moves_of(board)],
                         [("P-ENG-1", "done"), ("Goal", "done")])

    def test_the_old_label_on_a_project_in_review_changes_nothing_unknown_label(self):
        board = scene(project="for-human-review", requirement="done", plans=("done",), documented=True)
        cases.set_status(board, "P-ENG-1", "In Review", ["for-human-review"])

        self.assertEqual(moves_of(board), [])

    def test_a_project_in_review_with_the_label_proposed_is_unknown_and_never_moves(self):
        board = scene(project="for-human-review", requirement="done", plans=("done",), documented=True)
        cases.set_status(board, "P-ENG-1", "In Review", ["proposed"])

        self.assertEqual(moves_of(board), [])

    def test_applying_the_moves_around_a_project_in_review_leaves_it_in_review_and_a_second_run_has_none(self):
        board = scene(project="for-human-review", requirement="open", plans=("done",), documented=True)

        cases.apply_moves(board, moves_of(board))

        self.assertEqual(cases.find(board, "P-ENG-1")["status"], "In Review")
        self.assertEqual(moves_of(board), [])


class SendBackReasonTest(guard.GuardedTestCase):
    """The owner's Send back (linear.md 1.8): In Progress, the review stamps kept and the newest move into
    review make a project sent back. The `Send back:` comment is only the reason, so it never changes a move."""

    def test_a_sent_back_project_with_a_newer_send_back_comment_is_still_not_finished(self):
        board = with_send_back_comment(
            send_back(scene(project="in-progress", requirement="done", plans=("done",), documented=True)),
            "2026-12-09T17:00:00.000Z")

        self.assertEqual(moves_of(board), [])
        self.assertEqual([row["id"] for row in cases.output(board)["projects_sent_back"]], ["P-ENG-1"])

    def test_a_sent_back_project_with_an_older_send_back_comment_is_still_not_finished(self):
        board = with_send_back_comment(
            send_back(scene(project="in-progress", requirement="done", plans=("done",), documented=True)),
            "2026-12-09T15:30:00.000Z")

        self.assertEqual(moves_of(board), [])
        self.assertEqual(cases.output(board)["projects_sent_back"][0]["reason"], "")

    def test_a_sent_back_project_with_no_send_back_comment_is_not_finished_either(self):
        board = send_back(scene(project="in-progress", requirement="done", plans=("done",), documented=True))

        self.assertEqual(moves_of(board), [])
        self.assertEqual(cases.output(board)["projects_sent_back"][0]["reason"], "")

    def test_a_send_back_comment_alone_does_not_make_a_sent_back_project_so_it_is_rolled_up(self):
        board = scene(goal="open", project="in-progress", requirement="done", plans=("done",), documented=True)
        with_send_back_comment(board, "2026-12-09T17:00:00.000Z")

        self.assertEqual(cases.output(board)["projects_sent_back"], [])
        self.assertEqual([(entry["row"], entry["to"]) for entry in moves_of(board)],
                         [("P-ENG-1", "done"), ("Goal", "in-progress"), ("Goal", "done")])

    def test_a_send_back_comment_is_read_after_the_newest_move_comment_so_a_later_move_cancels_the_send_back(self):
        board = with_send_back_comment(
            send_back(scene(project="in-progress", requirement="done", plans=("done",), documented=True)),
            "2026-12-09T17:00:00.000Z")
        cases.add_comment(board, "P-ENG-1", "move", "orchestrator", "2026-12-09T18:00:00Z", "done -> in-progress")

        self.assertEqual(cases.output(board)["projects_sent_back"], [])
        self.assertIn(("P-ENG-1", "done"), [(entry["row"], entry["to"]) for entry in moves_of(board)])

    def test_a_sent_back_project_waits_while_it_is_sent_back_and_is_finished_once_the_orchestrator_takes_it_in(self):
        board = with_send_back_comment(
            send_back(scene(project="in-progress", requirement="done", plans=("done",), documented=True)),
            "2026-12-09T17:00:00.000Z")
        self.assertEqual(moves_of(board), [])
        # the orchestrator takes the send back in: it clears the review stamps and writes a move comment
        project = cases.find(board, "P-ENG-1")
        cases.set_record_field(project, "reviewed_by", None)
        cases.set_record_field(project, "reviewed_at", None)
        cases.set_record_field(project, "documented_at", None)

        self.assertEqual(cases.output(board)["projects_sent_back"], [])
        self.assertEqual([entry["row"] for entry in moves_of(board)], ["P-ENG-1"])

    def test_a_send_back_comment_is_not_a_guild_comment_and_adds_no_breach_to_the_clean_sample(self):
        result = cases.output(cases.clean_board())

        self.assertTrue(result["ok"])
        self.assertEqual(result["moves"], [])


class NeverMovesTest(guard.GuardedTestCase):
    """REQ-142 criterion 11: moves that never happen."""

    def test_a_done_project_a_done_requirement_and_a_done_goal_never_move(self):
        board = scene("done", "done", "done", ("done",), documented=True)
        cases.add_plan(board, "ENG-9", "ENG-1", "In Progress")
        cases.add_requirement(board, "ENG-10", "P-ENG-1")

        moves = moves_of(board)

        self.assertEqual([entry for entry in moves if entry["from"] == "done"], [])
        self.assertEqual([entry["row"] for entry in moves if entry["level"] in ("project", "goal")], [])

    def test_no_move_goes_to_draft_proposed_approved_or_for_human_review(self):
        for board in (mixed_board(), scene("open", "done", "open", ("in-progress",)),
                      scene("in-progress", "in-progress", "open", ("open",)), cases.clean_board()):
            for entry in moves_of(board):
                self.assertNotIn(entry["to"], ("draft", "proposed", "approved", "for-human-review", "open"))
                self.assertNotEqual(entry["from"], "for-human-review")

    def test_no_move_has_a_plan_level(self):
        board = scene("open", "approved", "open", ("in-progress", "done", "open"))

        self.assertNotIn("plan", {entry["level"] for entry in moves_of(board)})

    def test_a_plan_whose_requirement_is_done_does_not_get_a_move(self):
        board = scene(project="done", requirement="done", plans=("open", "in-progress"))

        self.assertEqual(moves_of(board), [])

    def test_a_requirement_does_not_go_back_to_open_when_its_plans_are_open_again(self):
        self.assertEqual(moves_of(scene(requirement="in-progress", plans=("open", "open"))), [])

    def test_a_project_does_not_go_back_when_its_requirements_are_open(self):
        self.assertEqual(moves_of(scene(project="in-progress", requirement="open", plans=("open",))), [])


class CancelledWorkTest(guard.GuardedTestCase):
    """REQ-143 criteria 1 to 4: cancelled work is never moved, never moves and never blocks a finish by itself."""

    def test_a_plan_running_under_a_cancelled_requirement_gives_no_move(self):
        self.assertEqual(moves_of(scene(requirement="cancelled", plans=("in-progress",))), [])

    def test_a_requirement_in_progress_under_a_cancelled_project_gives_no_move(self):
        board = scene(project="cancelled", requirement="in-progress", plans=("in-progress",))

        self.assertEqual(moves_of(board), [])

    def test_a_project_in_progress_under_a_cancelled_goal_gives_no_move(self):
        self.assertEqual(moves_of(scene(goal="cancelled", project="in-progress")), [])

    def test_a_requirement_open_with_a_plan_done_under_a_cancelled_project_is_not_finished_up_the_chain(self):
        board = scene(project="cancelled", requirement="open", plans=("done",))

        self.assertEqual([entry["level"] for entry in moves_of(board)], ["requirement"])

    def test_a_cancelled_requirement_or_project_or_goal_is_never_a_move_row_or_target(self):
        for board in (scene(requirement="cancelled", plans=("done",)),
                      scene(project="cancelled", requirement="done", plans=("done",)),
                      scene(goal="cancelled", project="done", requirement="done", plans=("done",), documented=True)):
            for entry in moves_of(board):
                self.assertNotEqual(entry["to"], "cancelled")
                self.assertNotEqual(entry["from"], "cancelled")

    def test_a_live_child_of_a_cancelled_parent_is_never_moved(self):
        under_project = scene("in-progress", "cancelled", "open", ("in-progress",))
        under_goal = scene("cancelled", "approved", "open", ("in-progress",))

        project_rows = {(entry["level"], entry["row"]) for entry in moves_of(under_project)}
        goal_rows = {(entry["level"], entry["row"]) for entry in moves_of(under_goal)}

        self.assertNotIn(("project", "P-ENG-1"), project_rows)
        self.assertNotIn(("goal", "Goal"), project_rows | goal_rows)
        self.assertNotIn(("goal", "Goal"), goal_rows)

    def test_cancelled_plans_count_as_finished_siblings(self):
        board = scene(requirement="in-progress", plans=("done", "cancelled", "cancelled"))

        self.assertEqual(moves_of(board)[0], move("ENG-1", "requirement", "in-progress", "done"))

    def test_a_requirement_whose_plans_are_all_cancelled_is_not_finished(self):
        self.assertEqual(moves_of(scene(requirement="in-progress", plans=("cancelled", "cancelled"))), [])

    def test_a_project_whose_requirements_are_all_cancelled_is_not_finished(self):
        self.assertEqual(moves_of(scene(requirement="cancelled", plans=("cancelled",))), [])

    def test_a_project_with_a_done_and_a_cancelled_requirement_is_done(self):
        board = scene(requirement="done", plans=("done",))
        cases.add_requirement(board, "ENG-10", "P-ENG-1")
        cases.set_guild_status(board, "ENG-10", "cancelled")
        cases.add_plan(board, "ENG-11", "ENG-10", "Canceled")

        self.assertEqual(moves_of(board), [move("P-ENG-1", "project", "in-progress", "done")])

    def test_a_cancelled_plan_that_is_reopened_is_open_work_again_and_stops_the_finish(self):
        board = scene(requirement="in-progress", plans=("done", "cancelled"))
        cases.set_guild_status(board, "ENG-3", "open")

        self.assertEqual(moves_of(board), [])

    def test_no_cancel_move_is_ever_printed(self):
        boards = [mixed_board(), cases.clean_board(), scene(requirement="cancelled", plans=("in-progress",)),
                  scene(project="cancelled", requirement="in-progress"), scene(goal="cancelled")]

        for board in boards:
            for entry in moves_of(board):
                self.assertNotEqual(entry["to"], "cancelled")


class GoalClosingTest(guard.GuardedTestCase):
    """REQ-143 criteria 5 to 9: when the roll-up closes a goal."""

    def test_a_complete_documented_goal_with_auto_close_is_moved_to_done(self):
        board = scene("in-progress", "done", "done", ("done",), documented=True)

        self.assertEqual(moves_of(board), [move("Goal", "goal", "in-progress", "done")])

    def test_an_open_complete_goal_is_closed_too(self):
        board = scene("open", "done", "done", ("done",), documented=True)

        self.assertEqual(moves_of(board), [move("Goal", "goal", "open", "done")])

    def test_a_standing_goal_is_not_moved_and_stays_in_the_complete_list(self):
        board = scene("in-progress", "done", "done", ("done",), documented=True, standing=True)

        result = cases.output(board)

        self.assertEqual(result["moves"], [])
        self.assertEqual([row["id"] for row in result["goals_complete"]], ["Goal"])
        self.assertFalse(result["goals_complete"][0]["auto_close"])

    def test_a_goal_whose_done_project_is_not_documented_is_not_moved(self):
        board = scene("in-progress", "done", "done", ("done",))

        self.assertEqual(moves_of(board), [])
        self.assertEqual(cases.output(board)["goals_complete"], [])

    def test_a_goal_with_no_project_or_only_cancelled_projects_is_not_moved(self):
        empty = cases.blank_board()
        cases.add_goal(empty, "Goal")
        only_cancelled = scene("in-progress", "cancelled", "cancelled", ("cancelled",))

        self.assertEqual(moves_of(empty), [])
        self.assertEqual(moves_of(only_cancelled), [])

    def test_a_goal_with_a_project_still_running_is_not_moved(self):
        board = scene("in-progress", "done", "done", ("done",), documented=True)
        second_project(board, "P-ENG-2", "in-progress")

        self.assertEqual(moves_of(board), [])

    def test_a_goal_with_a_draft_proposed_or_approved_project_is_not_moved(self):
        for status in ("draft", "proposed", "approved"):
            board = scene("in-progress", "done", "done", ("done",), documented=True)
            second_project(board, "P-ENG-2", status)
            with self.subTest(other=status):
                self.assertEqual(moves_of(board), [])

    def test_a_goal_with_a_project_for_human_review_or_sent_back_is_not_moved(self):
        waiting = scene("in-progress", "done", "done", ("done",), documented=True)
        second_project(waiting, "P-ENG-2", "for-human-review", documented=True)
        back = scene("in-progress", "done", "done", ("done",), documented=True)
        second_project(back, "P-ENG-2", "in-progress", documented=True)
        send_back(back, "P-ENG-2")

        self.assertEqual(moves_of(waiting), [])
        self.assertEqual(moves_of(back), [])

    def test_a_goal_that_is_cancelled_or_done_is_never_moved(self):
        for goal in ("cancelled", "done"):
            board = scene(goal, "done", "done", ("done",), documented=True)
            with self.subTest(goal=goal):
                self.assertEqual(moves_of(board), [])

    def test_a_goal_with_a_done_documented_project_and_a_cancelled_one_is_closed(self):
        board = scene("in-progress", "done", "done", ("done",), documented=True)
        second_project(board, "P-ENG-2", "cancelled")

        self.assertEqual(moves_of(board), [move("Goal", "goal", "in-progress", "done")])

    def test_a_project_done_in_this_run_closes_its_goal_only_when_it_is_documented(self):
        documented = scene("in-progress", "in-progress", "in-progress", ("done",), documented=True)
        undocumented = scene("in-progress", "in-progress", "in-progress", ("done",))
        standing = scene("in-progress", "in-progress", "in-progress", ("done",), documented=True, standing=True)

        self.assertEqual([entry["level"] for entry in moves_of(documented)], ["requirement", "project", "goal"])
        self.assertEqual([entry["level"] for entry in moves_of(undocumented)], ["requirement", "project"])
        self.assertEqual([entry["level"] for entry in moves_of(standing)], ["requirement", "project"])

    def test_a_goal_with_two_projects_that_finish_in_one_run_closes_in_that_run(self):
        board = scene("in-progress", "in-progress", "in-progress", ("done",), documented=True)
        second_project(board, "P-ENG-2", "in-progress", documented=True)
        cases.add_requirement(board, "ENG-10", "P-ENG-2")
        cases.set_guild_status(board, "ENG-10", "in-progress")
        cases.add_plan(board, "ENG-11", "ENG-10", "Done")

        self.assertEqual([(entry["level"], entry["row"]) for entry in moves_of(board)],
                         [("requirement", "ENG-1"), ("requirement", "ENG-10"), ("project", "P-ENG-1"),
                          ("project", "P-ENG-2"), ("goal", "Goal")])

    def test_the_goal_closes_by_the_same_rule_as_the_complete_list(self):
        for board in (scene("in-progress", "done", "done", ("done",), documented=True),
                      scene("in-progress", "done", "done", ("done",)),
                      scene("in-progress", "done", "done", ("done",), documented=True, standing=True),
                      scene("in-progress", "for-human-review", "done", ("done",), documented=True)):
            result = cases.output(board)
            closes = any(entry["level"] == "goal" for entry in result["moves"])
            standing = any(not row["auto_close"] for row in result["goals_complete"])
            self.assertEqual(closes, bool(result["goals_complete"]) and not standing)

    def test_the_moves_never_write_to_the_input(self):
        board = mixed_board()
        before = repr(board)

        moves_of(board)

        self.assertEqual(repr(board), before)


class GoalStartsWhenAProjectIsDoneTest(guard.GuardedTestCase):
    """ISSUE-134: a project can finish in one run without passing through `in-progress`, so an open goal that
    is not complete also starts when a child project is done. The move and the breach
    `goal-open-project-started` agree."""

    def started_breach(self, board):
        return [line["row"] for _check, line in cases.breach_lines(cases.output(board), "goal-open-project-started")]

    def test_a_project_done_in_one_run_starts_an_open_goal_that_is_not_complete(self):
        board = scene("open", "approved", "open", ("done",))
        second_project(board, "P-ENG-2", "approved")
        cases.add_requirement(board, "ENG-10", "P-ENG-2")
        cases.set_guild_status(board, "ENG-10", "open")
        cases.add_plan(board, "ENG-11", "ENG-10", "Todo")

        moves = moves_of(board)

        self.assertEqual(moves, [move("ENG-1", "requirement", "open", "done"),
                                 move("P-ENG-1", "project", "approved", "done"),
                                 move("Goal", "goal", "open", "in-progress")])

    def test_the_breach_is_there_before_the_goal_move_and_gone_after_it(self):
        board = scene("open", "approved", "open", ("done",))
        second_project(board, "P-ENG-2", "approved")
        cases.add_requirement(board, "ENG-10", "P-ENG-2")
        cases.set_guild_status(board, "ENG-10", "open")
        cases.add_plan(board, "ENG-11", "ENG-10", "Todo")
        moves = moves_of(board)

        cases.apply_moves(board, moves[:2])
        self.assertEqual(self.started_breach(board), ["Goal"])
        self.assertEqual(moves_of(board), [move("Goal", "goal", "open", "in-progress")])

        cases.apply_moves(board, moves[2:])
        self.assertEqual(self.started_breach(board), [])
        self.assertEqual(moves_of(board), [])

    def test_applying_the_whole_chain_clears_the_breach_and_settles(self):
        board = scene("open", "approved", "open", ("done",))
        second_project(board, "P-ENG-2", "approved")
        cases.add_requirement(board, "ENG-10", "P-ENG-2")
        cases.set_guild_status(board, "ENG-10", "open")
        cases.add_plan(board, "ENG-11", "ENG-10", "Todo")

        cases.apply_moves(board, moves_of(board))

        self.assertEqual(moves_of(board), [])
        self.assertEqual(self.started_breach(board), [])

    def test_a_done_project_that_is_not_documented_starts_its_open_goal(self):
        board = scene("open", "approved", "open", ("done",))

        moves = moves_of(board)

        self.assertEqual(moves, [move("ENG-1", "requirement", "open", "done"),
                                 move("P-ENG-1", "project", "approved", "done"),
                                 move("Goal", "goal", "open", "in-progress")])
        cases.apply_moves(board, moves)
        self.assertEqual(moves_of(board), [])
        self.assertEqual(self.started_breach(board), [])

    def test_a_done_project_that_was_already_done_starts_an_open_goal(self):
        board = scene("open", "done", "done", ("done",))

        self.assertEqual(self.started_breach(board), ["Goal"])
        self.assertEqual(moves_of(board), [move("Goal", "goal", "open", "in-progress")])

    def test_a_complete_documented_goal_with_auto_close_goes_to_done_with_no_start_move(self):
        board = scene("open", "approved", "open", ("done",), documented=True)

        goal_moves = [entry for entry in moves_of(board) if entry["level"] == "goal"]

        self.assertEqual(goal_moves, [move("Goal", "goal", "open", "done")])

    def test_a_standing_goal_that_is_complete_gets_no_goal_move_and_no_breach(self):
        board = scene("open", "done", "done", ("done",), documented=True, standing=True)

        result = cases.output(board)

        self.assertEqual([entry for entry in result["moves"] if entry["level"] == "goal"], [])
        self.assertEqual(self.started_breach(board), [])
        self.assertEqual([row["id"] for row in result["goals_complete"]], ["Goal"])

    def test_a_goal_whose_only_started_child_is_sent_back_gets_no_start_move(self):
        board = send_back(scene("open", "in-progress", "done", ("done",), documented=True))

        self.assertEqual([entry for entry in moves_of(board) if entry["level"] == "goal"], [])
        self.assertEqual(self.started_breach(board), [])


if __name__ == "__main__":
    unittest.main()
