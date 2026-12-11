"""Unit tests of `linear_board.py --list-breaches` (REQ-157 criteria 1 to 4, and REQ-159 criterion 5).

The option prints every breach name the script can report and every check it cannot make, as data, so that
the validate skill and a person can read the list without reading the script. The tests check the printed
shape, that it equals the script's own constants, that each name is fired by a case of
`test_linear_board_breaches.py`, that the script emits no name that is not listed, and that each `same_as` name
is in `docs/expectations.md`. No test calls Linear or any tool.
"""
import json
import re
import unittest

import linear_board_cases as cases
import linear_test_guard as guard
import test_linear_board_breaches as breaches

SCRIPT = cases.load_script()

ENTRY_KEYS = ["id", "breach", "meaning", "same_as"]
NOT_CHECKED_KEYS = ["id", "reason"]


def listed():
    code, out, err = cases.run(None, "--list-breaches")
    assert code == 0, err
    return json.loads(out)


def expectations_text():
    with open(cases.EXPECTATIONS, encoding="utf-8") as handle:
        return handle.read()


class PrintedShapeTest(guard.GuardedTestCase):
    """REQ-157 criterion 1 and REQ-159 criterion 5."""

    def test_the_option_alone_exits_0_and_prints_one_json_object_with_two_lists_and_nothing_on_stderr(self):
        code, out, err = cases.run(None, "--list-breaches")

        self.assertEqual((code, err), (0, ""))
        printed = json.loads(out)
        self.assertEqual(list(printed), ["breaches", "not_checked"])
        self.assertIsInstance(printed["breaches"], list)
        self.assertIsInstance(printed["not_checked"], list)

    def test_every_breach_entry_has_id_breach_meaning_and_same_as_in_that_order_and_all_text(self):
        for entry in listed()["breaches"]:
            self.assertEqual(list(entry), ENTRY_KEYS)
            for value in entry.values():
                self.assertIsInstance(value, str)
            self.assertTrue(entry["id"].strip())
            self.assertTrue(entry["breach"].strip())

    def test_every_meaning_is_one_line_of_text_and_no_two_entries_share_one(self):
        meanings = [entry["meaning"] for entry in listed()["breaches"]]

        for meaning in meanings:
            self.assertTrue(meaning.strip())
            self.assertNotIn("\n", meaning)
        self.assertEqual(len(meanings), len(set(meanings)))

    def test_the_for_human_review_breach_is_worded_for_the_project_status_in_review_and_no_label(self):
        entry = next(item for item in listed()["breaches"] if item["breach"] == "for-human-review-unsound")

        self.assertEqual(entry["id"], "G5")
        self.assertIn("In Review", entry["meaning"])
        self.assertNotIn("label", entry["meaning"].lower())

    def test_no_printed_text_of_the_list_names_a_label_for_human_review(self):
        text = json.dumps(listed())

        self.assertNotIn("label_project_for_human_review", text)
        self.assertNotIn("for-human-review label", text)
        self.assertNotIn("label for-human-review", text)

    def test_every_not_checked_entry_has_an_id_and_a_reason(self):
        for entry in listed()["not_checked"]:
            self.assertEqual(list(entry), NOT_CHECKED_KEYS)
            self.assertTrue(entry["id"].strip())
            self.assertTrue(entry["reason"].strip())

    def test_the_breaches_are_ordered_by_invariant_id_in_the_order_of_the_checks_then_by_name(self):
        order = {check_id: place for place, (check_id, _check) in enumerate(SCRIPT.CHECKS)}
        entries = listed()["breaches"]

        keys = [(order[entry["id"]], entry["breach"]) for entry in entries]

        self.assertEqual(keys, sorted(keys))

    def test_the_groups_come_in_the_order_g1_to_g10_then_c1a_c1b_and_c3a(self):
        seen = []
        for entry in listed()["breaches"]:
            if entry["id"] not in seen:
                seen.append(entry["id"])

        self.assertEqual(seen, ["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G10", "C1.a", "C1.b", "C3.a"])

    def test_two_runs_print_the_same_text(self):
        self.assertEqual(cases.run(None, "--list-breaches"), cases.run(None, "--list-breaches"))

    def test_the_option_does_not_read_standard_input(self):
        code, out, _err = cases.run(None, "--list-breaches", raw="this is not json at all")

        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), listed())

    def test_the_printed_text_equals_the_in_process_list_of_the_script(self):
        self.assertEqual(listed(), json.loads(json.dumps(SCRIPT.list_breaches())))


class AgreesWithTheConstantsTest(guard.GuardedTestCase):
    """REQ-157 criterion 2: the printed lists are the script's own constants."""

    def test_the_breaches_equal_the_breach_constant_as_a_set_of_entries(self):
        printed = {tuple(entry.items()) for entry in listed()["breaches"]}

        self.assertEqual(printed, {tuple(entry.items()) for entry in SCRIPT.BREACHES})

    def test_the_not_checked_list_equals_the_constant_in_its_order(self):
        self.assertEqual(listed()["not_checked"], [dict(entry) for entry in SCRIPT.NOT_CHECKED])

    def test_the_counts_are_77_breach_names_and_20_checks_that_cannot_be_made(self):
        printed = listed()

        self.assertEqual((len(printed["breaches"]), len(printed["not_checked"])), (77, 20))
        self.assertEqual((len(SCRIPT.BREACHES), len(SCRIPT.NOT_CHECKED)), (77, 20))

    def test_no_name_is_listed_twice(self):
        keys = [(entry["id"], entry["breach"]) for entry in listed()["breaches"]]

        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(len({entry["id"] for entry in listed()["not_checked"]}), 20)

    def test_every_invariant_id_of_a_breach_is_a_checked_group(self):
        checked = {check_id for check_id, _check in SCRIPT.CHECKS}

        self.assertEqual({entry["id"] for entry in listed()["breaches"]}, checked)

    def test_the_only_not_checked_id_that_is_also_a_checked_group_is_g9_which_is_checked_in_part(self):
        checked = {check_id for check_id, _check in SCRIPT.CHECKS}
        printed = {entry["id"]: entry["reason"] for entry in listed()["not_checked"]}

        self.assertEqual(set(printed) & checked, {"G9"})
        self.assertIn("only the cancel reason is read", printed["G9"])

    def test_the_not_checked_list_of_a_run_is_the_printed_not_checked_list(self):
        self.assertEqual(cases.output(cases.clean_board())["not_checked"], listed()["not_checked"])


class EveryNameIsFiredTest(guard.GuardedTestCase):
    """REQ-157 criterion 3: every listed name has a case, and the script emits no name that is not listed."""

    def test_every_listed_name_is_fired_by_a_case_of_the_breach_tests(self):
        fired = breaches.fired_names()

        missing = [(entry["id"], entry["breach"]) for entry in listed()["breaches"]
                   if (entry["id"], entry["breach"]) not in fired]

        self.assertEqual(missing, [])

    def test_every_name_a_case_fires_is_a_listed_name(self):
        listed_names = {(entry["id"], entry["breach"]) for entry in listed()["breaches"]}

        self.assertEqual(breaches.fired_names() - listed_names, set())

    def test_the_names_emitted_on_a_board_that_breaks_many_rules_are_all_listed(self):
        board = cases.clean_board()
        for _check_id, _name, _row, change, _implied in breaches.CASES[::3]:
            try:
                change(board)
            except KeyError:
                pass
        result = cases.output(board)
        listed_names = {(entry["id"], entry["breach"]) for entry in listed()["breaches"]}

        self.assertTrue(breaches.names_of(result))
        self.assertEqual(breaches.names_of(result) - listed_names, set())

    def test_the_sample_emits_no_name_and_the_empty_board_emits_no_name(self):
        for board in (cases.clean_board(), cases.blank_board()):
            self.assertEqual(breaches.names_of(cases.output(board)), set())

    def test_the_table_of_cases_has_one_row_for_each_listed_name_and_no_other(self):
        table = {(check_id, name) for check_id, name, _row, _change, _implied in breaches.CASES}

        self.assertEqual(table, {(entry["id"], entry["breach"]) for entry in listed()["breaches"]})

    def test_a_name_that_is_not_listed_is_refused_by_the_report(self):
        report = SCRIPT.Report()

        with self.assertRaises(AssertionError):
            report.add("G1", "not-a-breach", "row")
        with self.assertRaises(AssertionError):
            report.add("G7", "project.goal_id", "row")


class SameAsTest(guard.GuardedTestCase):
    """REQ-157 criterion 4: each `same_as` names the rule of docs/expectations.md."""

    def test_every_non_empty_same_as_is_found_in_the_expectations_document(self):
        text = expectations_text()

        missing = [entry for entry in listed()["breaches"] if entry["same_as"] and entry["same_as"] not in text]

        self.assertEqual(missing, [])

    def test_most_names_have_a_same_as_and_the_ones_that_have_none_are_the_script_only_names(self):
        empty = {(entry["id"], entry["breach"]) for entry in listed()["breaches"] if not entry["same_as"]}

        self.assertEqual(empty, {("G1", "duplicate-id"), ("G2", "review_rounds"), ("G2", "record-unreadable"),
                                 ("G2", "comment-grammar"), ("G3", "identifier"),
                                 ("G10", "doc-prefix-unreadable")})

    def test_the_expectations_document_is_the_one_of_this_plugin(self):
        self.assertTrue(cases.EXPECTATIONS.endswith("plugins/guild/docs/expectations.md"))
        self.assertIn("G1", expectations_text())

    def test_an_invariant_id_of_a_check_that_cannot_be_made_is_in_the_expectations_document(self):
        text = expectations_text()
        named = [entry["id"] for entry in listed()["not_checked"] if re.match(r"^[A-Z][0-9]*(\.[a-z])?$", entry["id"])]

        self.assertTrue(named)
        for check_id in named:
            self.assertIn(check_id, text, check_id)

    def test_the_names_of_the_two_groups_that_the_script_renames_keep_their_local_word(self):
        by_name = {(entry["id"], entry["breach"]): entry["same_as"] for entry in listed()["breaches"]}

        self.assertEqual(by_name[("G9", "cancelled-no-reason")], "cancelled-no-event")
        self.assertEqual(by_name[("C1.b", "plan-dependency-cycle")], "plan-dependency-two-cycle")
        self.assertEqual(by_name[("C1.b", "project-dependency-cycle")], "project-dependency-two-cycle")


class OtherArgumentsTest(guard.GuardedTestCase):
    """REQ-157 criterion 1 and REQ-159 criterion 6: the one option stands alone."""

    def test_the_option_with_another_argument_exits_2_and_prints_a_usage_line_and_no_list(self):
        for args in (("--list-breaches", "extra"), ("extra", "--list-breaches"), ("--list-breaches", "--list-breaches"),
                     ("--list-breaches", "--nope")):
            with self.subTest(args=args):
                code, out, err = cases.run(None, *args)

                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertTrue(err.strip())

    def test_an_option_that_is_not_the_one_option_exits_2(self):
        for args in (("--breaches",), ("--list",), ("list-breaches",), ("-l",)):
            with self.subTest(args=args):
                self.assertEqual(cases.run(cases.clean_board(), *args)[0], 2)

    def test_with_no_argument_the_script_still_reads_the_board_and_prints_a_report(self):
        code, out, _err = cases.run(cases.clean_board())

        self.assertEqual(code, 0)
        self.assertIn("breaches", json.loads(out))
        self.assertIn("checked", json.loads(out))
        self.assertNotIn("not_checked", {key for key in json.loads(out)["breaches"]})


if __name__ == "__main__":
    unittest.main()
