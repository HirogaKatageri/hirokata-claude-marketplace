"""ISSUE-227: the Project statuses and the Initiative statuses that the second sandbox run proved.

The answers in `fixtures/mcp/` were read from the real run (with fake ids). These tests check the shapes the
fixtures keep and that `linear.md` states all of them as confirmed, with no 'unconfirmed' left next to them. The
test reads files only: nothing reaches the network.
"""
import json
import os
import re
import unittest

import linear_test_guard as guard

MCP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "mcp")
LINEAR_MD = os.path.join(guard.PLUGIN, "skills", "warehouse", "references", "linear.md")


def answer(name):
    with open(os.path.join(MCP, name), encoding="utf-8") as handle:
        return json.load(handle)["answer"]


def page():
    with open(LINEAR_MD, encoding="utf-8") as handle:
        return handle.read()


class ProjectStatusAnswersTest(guard.GuardedTestCase):
    def test_each_project_status_has_its_word_and_type(self):
        for name, word, kind in (("save_project.ok.json", "Backlog", "backlog"),
                                 ("save_project.planned.json", "Planned", "planned"),
                                 ("save_project.completed.json", "Completed", "completed"),
                                 ("save_project.canceled.json", "Canceled", "canceled")):
            with self.subTest(word=word):
                status = answer(name)["status"]
                self.assertEqual((status["name"], status["type"]), (word, kind))

    def test_the_dates_follow_the_status(self):
        completed, canceled, planned = (answer("save_project.%s.json" % n) for n in ("completed", "canceled", "planned"))
        self.assertIsNotNone(completed["completedAt"])
        self.assertIsNone(completed["canceledAt"])
        self.assertIsNotNone(canceled["canceledAt"])
        self.assertIsNone(canceled["completedAt"])
        self.assertIsNone(planned["completedAt"])
        self.assertIsNone(planned["canceledAt"])


class InitiativeStatusAnswersTest(guard.GuardedTestCase):
    def test_all_five_initiative_words_have_an_answer(self):
        words = {answer(n)["status"] for n in ("save_initiative.ok.json", "save_initiative.proposed.json",
                                                "save_initiative.active.json", "save_initiative.completed.json",
                                                "save_initiative.canceled.json")}
        self.assertEqual(words, {"Planned", "Proposed", "Active", "Completed", "Canceled"})


class PageStatesTheFactsTest(guard.GuardedTestCase):
    def test_the_page_says_all_six_project_statuses_are_confirmed(self):
        text = page()
        self.assertIn("**All six are confirmed.**", text)
        for word in ("Backlog", "Planned", "In Progress", "In Review", "Completed", "Canceled"):
            self.assertIn(word, text)

    def test_the_page_keeps_canceled_to_backlog_unconfirmed(self):
        self.assertRegex(page(), r"Canceled to Backlog, which the\s+reopen of 4\.25 writes, was not tried, so it is \*\*unconfirmed\*\*")

    def test_the_page_says_all_five_initiative_statuses_are_confirmed(self):
        self.assertIn("**All five are confirmed:**", page())

    def test_no_line_calls_planned_completed_or_canceled_unconfirmed(self):
        for number, line in enumerate(page().splitlines(), 1):
            if re.search(r"(Planned|Completed|Canceled)", line) and re.search(r"were not tried|stay\s+unconfirmed|status .{0,20}is \*\*unconfirmed\*\*", line):
                self.fail("linear.md line %d still calls a proven status unconfirmed: %s" % (number, line))


if __name__ == "__main__":
    unittest.main()
