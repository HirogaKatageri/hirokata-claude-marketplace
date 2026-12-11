"""ISSUE-196: the reopen for fixes writes the requirement before the project.

A project that is Completed goes back to work in ordered writes. If the session stops after one write, the next
roll-up must not finish the project again. This file tests the two half states with the real roll-up of
`linear_board.py`, and tests that `linear.md` (4.12) and `board-linear.md` (Reopen for fixes) write the
requirement first. The rows are mocked: nothing reaches the network.
"""
import os
import re
import unittest

import linear_board_cases as cases
import linear_test_guard as guard

LINEAR_MD = os.path.join(guard.PLUGIN, "skills", "warehouse", "references", "linear.md")
BOARD_MD = os.path.join(guard.PLUGIN, "skills", "check-in", "references", "board-linear.md")


def reviewed_not_documented(project, requirement):
    """A project with a requirement and one open fix plan. It holds the review stamps and has no documentation yet,
    which is the state of a project at the start of its fix round."""
    board = cases.scenario(goal="in-progress", project=project, requirement=requirement, plans=("open",),
                           documented=True)
    cases.set_record_field(cases.find(board, "P-ENG-1"), "documented_at", None)
    return board


class HalfStateAfterTheFirstWriteTest(guard.GuardedTestCase):
    def test_requirement_first_leaves_a_completed_project_that_the_roll_up_leaves_alone(self):
        result = cases.output(reviewed_not_documented(project="done", requirement="open"))
        self.assertEqual(result["moves"], [])

    def test_requirement_first_is_named_by_the_script_so_a_repeat_can_finish_it(self):
        result = cases.output(reviewed_not_documented(project="done", requirement="open"))
        self.assertIn(("G5", "project-done-requirement-not-done", "P-ENG-1"), cases.breach_pairs(result))

    def test_project_first_would_let_the_roll_up_finish_the_project_again(self):
        # This is the old order, kept as a test of why it was changed: an In Progress project with Done
        # requirements is moved to Completed by the roll-up.
        result = cases.output(reviewed_not_documented(project="in-progress", requirement="done"))
        self.assertIn({"row": "P-ENG-1", "level": "project", "from": "in-progress", "to": "done"}, result["moves"])

    def test_the_state_after_write_two_is_named_by_the_script_and_finishes_nothing(self):
        # Write 2 done, the stamps not yet cleared: In Progress, stamps held, requirement Todo.
        result = cases.output(reviewed_not_documented(project="in-progress", requirement="open"))
        self.assertEqual(result["moves"], [])
        self.assertIn(("G4", "reviewed-before-done", "P-ENG-1"), cases.breach_pairs(result))

    def test_after_both_writes_nothing_is_finished(self):
        result = cases.output(reviewed_not_documented(project="in-progress", requirement="open"))
        self.assertEqual(result["moves"], [])


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def section(path, start, end):
    text = read(path)
    a = text.index(start)
    return text[a:text.index(end, a)]


class RecipeOrderTest(guard.GuardedTestCase):
    def check_order(self, text):
        requirement = text.index("status set <REQ> --to '<status_todo>'")
        project = text.index('"state": "In Progress"')
        record = text.index("<description with the three stamps cleared>")
        comments = text.index("done -> in-progress")
        self.assertLess(requirement, project, "the requirement must be written before the project")
        self.assertLess(project, record)
        self.assertLess(record, comments)

    def test_linear_md_writes_the_requirement_before_the_project(self):
        self.check_order(section(LINEAR_MD, "#### A fix plan in a project that is already `Completed`",
                                 "**Failures:** see 3.4. Each create names its lookup key"))

    def test_board_linear_md_writes_the_requirement_before_the_project(self):
        self.check_order(section(BOARD_MD, "## Reopen for fixes", "## Close or reopen an issue"))

    def test_both_pages_say_a_repeat_resumes_at_write_three(self):
        for path in (LINEAR_MD, BOARD_MD):
            self.assertIn("resumes at write 3", read(path), path)

    def test_the_shift_skill_sends_a_linear_board_to_the_new_order(self):
        shift = os.path.join(guard.PLUGIN, "skills", "shift", "SKILL.md")
        line = [l for l in read(shift).splitlines() if l.startswith("| 5.4 fix round")][0]
        self.assertIn("on Linear the requirement of each fix plan goes first", line)

    def test_both_pages_explain_why_the_requirement_goes_first(self):
        for path in (LINEAR_MD, BOARD_MD):
            text = read(path)
            self.assertIsNotNone(re.search(r"requirement goes first on purpose", text), path)
            self.assertNotIn("project goes back to `In Progress` first", text, path)
            self.assertNotIn("project goes back to In Progress first", text, path)


if __name__ == "__main__":
    unittest.main()
