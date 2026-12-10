"""Unit tests of the input contract, the run rules and the refusals of `linear_board.py` (REQ-119, and
REQ-159 criteria 6, 7, 8 second half, 10 and 11).

The sample fixture is the contract between the header of the script and the sessions that call it: the
header, the module constants, the fixture and section 1.8 of `references/linear.md` are compared both ways.
The script runs in a child process for the exit codes and the bytes it prints, and in this process (with
the standard streams replaced) where a test has to make it fail on purpose. Nothing here reaches the
network, runs a command line tool of Linear or calls an MCP tool: the rows are mocked.
"""
import ast
import contextlib
import copy
import io
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from unittest import mock

import linear_board_cases as cases
import linear_test_guard as guard
from test_linear_config import section
from test_linear_model import reverse_entries, tables

SCRIPT = cases.load_script()


# ---- reading the header of the script ------------------------------------------------------------------

def header_keys():
    """{block: {field: required or optional}} read from the module docstring (the header)."""
    blocks, current = {}, None
    for line in SCRIPT.__doc__.split("\n"):
        if line.startswith("Top-level keys:"):
            current = "top"
        elif re.match(r"^Rows of `(\w+)`", line):
            current = re.match(r"^Rows of `(\w+)`", line).group(1)
        elif line.startswith("Each comment of"):
            current = "comment"
        elif line.startswith("Each relation of"):
            current = "relation"
        elif line.startswith("Output") or line.startswith("Exit codes"):
            current = None
        found = re.match(r"^    `([a-z_]+)`\s+(required|optional)\b", line)
        if found and current:
            blocks.setdefault(current, {})[found.group(1)] = found.group(2)
    return blocks


def header_sections():
    """The output sections named in the header, in order."""
    lines = SCRIPT.__doc__.split("\n")
    start = lines.index("Output")
    end = lines.index("Exit codes")
    return [found.group(1) for found in (re.match(r"^    `([a-z_]+)`\s{2,}\S", line)
                                         for line in lines[start:end]) if found]


def fixture_fields():
    """{block: set of field names} used by the rows of the sample fixture."""
    data = cases.read_sample()
    used = {"top": set(data), "initiatives": set(), "projects": set(), "issues": set(), "documents": set(),
            "comment": set(), "relation": set()}
    for key in ("initiatives", "projects", "issues", "documents"):
        for row in data[key]:
            used[key] |= set(row)
            for comment in row.get("comments", []):
                used["comment"] |= set(comment)
            for relation in row.get("relations", []):
                used["relation"] |= set(relation)
    return used


def page_input_tables():
    """The two tables of 1.8 of the page: ({key: required}, {row kind: [fields]})."""
    found = tables(section(guard.read_page(), "1.8"))
    keys = {row[0].strip("`"): row[1] == "yes" for row in found[0][1:]}
    rows = {}
    for row in found[1][1:]:
        cell = re.sub(r"\([^)]*\)", "", row[1])
        rows[row[0]] = re.findall(r"`([a-z_]+)`", cell)
    return keys, rows


def page_sections():
    text = section(guard.read_page(), "1.8")
    found = re.search(r"Its sections, in order: (.*?)\. The lists", text, re.DOTALL)
    assert found, "1.8 lists the output sections"
    return [re.sub(r"\s*\(with `facts`\)", "", name.strip()).strip("`")
            for name in re.split(r",\s+|\s+and\s+", found.group(1).replace("\n", " ")) if name.strip()]


# ---- running in this process ---------------------------------------------------------------------------

def call_main(argv, stdin=b""):
    """Call `main` in this process with the three standard streams replaced: (code, stdout, stderr)."""
    out, err = io.BytesIO(), io.StringIO()
    fake_in = io.TextIOWrapper(io.BytesIO(stdin), encoding="utf-8")
    fake_out = io.TextIOWrapper(out, encoding="utf-8")
    with mock.patch.object(sys, "stdin", fake_in), mock.patch.object(sys, "stdout", fake_out), \
            contextlib.redirect_stderr(err):
        code = SCRIPT.main(argv)
    fake_out.flush()
    return code, out.getvalue().decode("utf-8"), err.getvalue()


def board_bytes(board):
    return json.dumps(board).encode("utf-8")


def one_line(text):
    return text.endswith("\n") and text.count("\n") == 1


# ---- the contract: header, constants, fixture and page --------------------------------------------------

class HeaderAndFixtureAgreeTest(guard.GuardedTestCase):
    """REQ-119 criteria 1 and 2, REQ-159 criterion 8 (second half): the fixture is the contract."""

    def test_every_key_of_the_header_is_in_the_fixture_and_every_key_of_the_fixture_is_in_the_header(self):
        header, used = header_keys(), fixture_fields()

        self.assertEqual(set(header["top"]), used["top"])

    def test_the_fields_of_each_row_type_of_the_header_are_the_fields_the_fixture_uses(self):
        header, used = header_keys(), fixture_fields()

        for block in ("initiatives", "projects", "issues", "documents", "comment", "relation"):
            with self.subTest(block=block):
                self.assertEqual(set(header[block]), used[block])

    def test_the_header_the_constants_of_the_script_and_the_fixture_name_the_same_keys(self):
        header = header_keys()

        self.assertEqual(tuple(header["top"]), SCRIPT.INPUT_KEYS)
        for key in ("initiatives", "projects", "issues", "documents"):
            self.assertEqual(tuple(header[key]), SCRIPT.ROW_KEYS[key])
        self.assertEqual(tuple(header["comment"]), SCRIPT.COMMENT_KEYS)
        self.assertEqual(tuple(header["relation"]), SCRIPT.RELATION_KEYS)

    def test_the_required_keys_of_the_header_are_the_required_keys_of_the_constants(self):
        header = header_keys()

        required = {key for key, need in header["top"].items() if need == "required"}
        self.assertEqual(required, set(SCRIPT.REQUIRED_KEYS))
        for key in ("initiatives", "projects", "issues", "documents"):
            self.assertEqual({field for field, need in header[key].items() if need == "required"}, {"id"})

    def test_the_output_sections_of_the_header_are_the_constant_and_the_keys_printed_on_the_sample(self):
        printed = cases.run_json(cases.clean_board())

        self.assertEqual(header_sections(), list(SCRIPT.OUTPUT_SECTIONS))
        self.assertEqual(list(printed), list(SCRIPT.OUTPUT_SECTIONS))

    def test_section_1_8_of_the_page_names_the_same_input_keys_and_fields_as_the_header(self):
        header = header_keys()
        keys, rows = page_input_tables()

        self.assertEqual(set(keys), set(header["top"]))
        self.assertEqual({key for key, required in keys.items() if required}, set(SCRIPT.REQUIRED_KEYS))
        by_block = {"Initiative": "initiatives", "Project": "projects", "Issue": "issues",
                    "Document": "documents", "comment": "comment", "relation": "relation"}
        self.assertEqual(set(rows), set(by_block))
        for kind, block in by_block.items():
            with self.subTest(row=kind):
                self.assertEqual(set(rows[kind]), set(header[block]))
                self.assertEqual(len(rows[kind]), len(set(rows[kind])))

    def test_section_1_8_of_the_page_names_the_same_output_sections_as_the_header(self):
        self.assertEqual(page_sections(), list(SCRIPT.OUTPUT_SECTIONS))

    def test_the_header_names_the_path_of_the_sample_fixture_and_the_page_names_it_too(self):
        self.assertIn("skills/warehouse/scripts/fixtures/linear-board-sample.json", SCRIPT.__doc__)
        self.assertIn("skills/warehouse/scripts/fixtures/linear-board-sample.json",
                      section(guard.read_page(), "1.8"))
        self.assertTrue(os.path.isfile(cases.SAMPLE))

    def test_the_header_gives_the_four_exit_codes(self):
        text = SCRIPT.__doc__.split("Exit codes", 1)[1].split("Grammar", 1)[0]

        for code in "0123":
            self.assertRegex(text, r"(?m)^    %s " % code)

    def test_the_header_names_the_time_form_and_where_the_grammar_is_owned(self):
        self.assertIn("YYYY-MM-DDTHH:MM:SSZ", SCRIPT.__doc__)
        self.assertIn("references/linear.md", SCRIPT.__doc__)


# ---- running on the sample ----------------------------------------------------------------------------

class SampleRunTest(guard.GuardedTestCase):
    """REQ-119 criteria 2 and 3."""

    def test_the_sample_runs_with_exit_0_one_json_object_and_nothing_on_standard_error(self):
        code, out, err = cases.run(cases.clean_board())

        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIsInstance(json.loads(out), dict)

    def test_the_sample_prints_every_output_section_of_the_header(self):
        printed = cases.run_json(cases.clean_board())

        for name in header_sections():
            self.assertIn(name, printed)

    def test_the_same_input_and_the_same_now_give_the_same_bytes(self):
        board = cases.clean_board()

        first, second = cases.run(board), cases.run(board)

        self.assertEqual(first, second)

    def test_generated_at_is_the_now_of_the_input(self):
        board = cases.clean_board()
        board["now"] = "2030-01-02T03:04:05Z"

        printed = cases.run_json(board)

        self.assertEqual(printed["generated_at"], "2030-01-02T03:04:05Z")
        self.assertEqual(printed["brief"]["facts"][0], {"ord": 1, "fact": "generated_at",
                                                         "value": "2030-01-02T03:04:05Z"})

    def test_without_now_the_script_reads_the_clock_and_says_so_in_generated_at(self):
        board = cases.clean_board()
        del board["now"]
        before = datetime.now(timezone.utc).replace(microsecond=0)

        printed = cases.run_json(board)

        stamp = datetime.strptime(printed["generated_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        self.assertRegex(printed["generated_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertLess(abs((stamp - before).total_seconds()), 120)

    def test_a_null_now_reads_the_clock_too(self):
        board = cases.clean_board()
        board["now"] = None

        printed = cases.run_json(board)

        self.assertNotEqual(printed["generated_at"], cases.NOW)

    def test_a_different_now_changes_only_what_depends_on_the_time(self):
        later = cases.clean_board()
        later["now"] = "2026-12-10T13:00:00Z"

        first, second = cases.output(cases.clean_board()), cases.output(later)

        self.assertEqual(second["plans_running"][0]["minutes"], first["plans_running"][0]["minutes"] + 60)
        self.assertEqual(second["plans_ready"], first["plans_ready"])


# ---- the refusals ------------------------------------------------------------------------------------

def refusal_cases():
    """(name, raw input, a word the one line must hold)."""
    sample = cases.clean_board()
    out = []

    def without(key):
        board = cases.clean_board()
        del board[key]
        return json.dumps(board)

    def with_value(key, value):
        board = cases.clean_board()
        board[key] = value
        return json.dumps(board)

    out += [("empty input", "", "empty"), ("only spaces", "  \n \t\n", "empty"),
            ("not JSON", "this is not json", "not JSON"), ("a truncated object", '{"schema": 1,', "not JSON"),
            ("a JSON list", "[1, 2, 3]", "not an object"), ("a JSON string", '"text"', "not an object"),
            ("a JSON number", "7", "not an object"), ("null", "null", "not an object")]
    out += [("unknown schema 2", with_value("schema", 2), "schema"),
            ("schema as text", with_value("schema", "1"), "schema"),
            ("schema true", with_value("schema", True), "schema"),
            ("schema null", with_value("schema", None), "schema")]
    for key in SCRIPT.REQUIRED_KEYS:
        out.append(("missing key " + key, without(key), key))
    out += [("blank team", with_value("team", "  "), "team"), ("team is a number", with_value("team", 5), "team"),
            ("now is not a time", with_value("now", "yesterday"), "now"),
            ("now has fractions", with_value("now", "2026-12-10T12:00:00.000Z"), "now"),
            ("now is not a date", with_value("now", "2026-13-45T00:00:00Z"), "now"),
            ("last_checkin is not a time", with_value("last_checkin", "soon"), "last_checkin"),
            ("names is a list", with_value("names", ["Ready"]), "names"),
            ("initiatives is an object", with_value("initiatives", {}), "initiatives"),
            ("projects is null", with_value("projects", None), "projects"),
            ("issues is a string", with_value("issues", "x"), "issues"),
            ("documents is a number", with_value("documents", 1), "documents")]
    for key in ("initiatives", "projects", "issues", "documents"):
        board = cases.clean_board()
        board[key].insert(1, "not an object")
        out.append(("%s row that is not an object" % key, json.dumps(board), "%s[1]" % key))
        board = cases.clean_board()
        del board[key][2]["id"]
        out.append(("%s row with no id" % key, json.dumps(board), "%s[2]" % key))
        board = cases.clean_board()
        board[key][0]["id"] = "   "
        out.append(("%s row with a blank id" % key, json.dumps(board), "%s[0]" % key))
        board = cases.clean_board()
        board[key][3]["id"] = 17
        out.append(("%s row with a number for an id" % key, json.dumps(board), "%s[3]" % key))
    del sample
    return out


class RefusalTest(guard.GuardedTestCase):
    """REQ-119 criteria 4, 5 and 6, REQ-159 criterion 6: exit 1, nothing on standard output, one line on
    standard error that names the problem."""

    def test_every_input_that_cannot_be_read_exits_1_with_one_line_and_no_output(self):
        for name, raw, word in refusal_cases():
            with self.subTest(case=name):
                code, out, err = call_main([], raw.encode("utf-8"))

                self.assertEqual(code, 1)
                self.assertEqual(out, "")
                self.assertTrue(one_line(err), repr(err))
                self.assertIn(word, err)

    def test_the_same_refusals_hold_for_the_real_command_in_a_child_process(self):
        for name, raw, word in refusal_cases():
            if name not in ("empty input", "not JSON", "a JSON list", "unknown schema 2",
                            "missing key team", "issues row with no id"):
                continue
            with self.subTest(case=name):
                code, out, err = cases.run(None, raw=raw)

                self.assertEqual((code, out), (1, ""))
                self.assertTrue(one_line(err), repr(err))
                self.assertIn(word, err)

    def test_the_line_of_an_unreadable_row_names_the_list_and_the_position(self):
        board = cases.clean_board()
        board["issues"][5] = ["a", "list"]

        code, out, err = cases.run(board)

        self.assertEqual((code, out), (1, ""))
        self.assertIn("issues[5]", err)

    def test_input_that_is_not_utf_8_is_refused_with_one_line(self):
        code, out, err = cases.run(None, raw=b'{"schema": 1, "team": "\xff\xfe"}')

        self.assertEqual((code, out), (1, ""))
        self.assertTrue(one_line(err))
        self.assertIn("UTF-8", err)

    def test_a_row_that_is_readable_but_wrong_in_meaning_is_kept_and_is_a_breach_not_a_refusal(self):
        board = cases.clean_board()
        cases.find(board, "IMA-19")["parent"] = "IMA-999"
        cases.set_status(board, "IMA-16", "In Review")

        code, out, err = cases.run(board)

        self.assertEqual((code, err), (0, ""))
        printed = json.loads(out)
        self.assertIn(("G1", "plan.requirement_id", "IMA-19"), cases.breach_pairs(printed))
        self.assertIn(("G2", "plan.status", "IMA-16"), cases.breach_pairs(printed))
        self.assertFalse(printed["ok"])

    def test_a_row_time_that_cannot_be_read_is_a_breach_and_the_row_sorts_last(self):
        board = cases.clean_board()
        cases.find(board, "IMA-16")["created_at"] = "the other day"

        printed = cases.run_json(board)

        self.assertIn(("G4", "bad-timestamp", "IMA-16"), cases.breach_pairs(printed))
        priority_three = [row["id"] for row in printed["plans_ready"] if row["priority"] == 3]
        self.assertEqual(priority_three, ["IMA-19", "IMA-16"])

    def test_a_refusal_is_not_a_usage_error_and_not_an_internal_error(self):
        code, _out, _err = cases.run(None, raw="[]")

        self.assertNotIn(code, (2, 3))


class DeepInputAndSchemaTest(guard.GuardedTestCase):
    """ISSUE-141: very deep JSON and a `schema` that is not the integer 1 are refusals (exit 1), never an
    internal error."""

    def assert_refused_in_one_line(self, result):
        code, out, err = result

        self.assertEqual((code, out), (1, ""))
        self.assertEqual(len(err.splitlines()), 1, repr(err))
        self.assertTrue(err.startswith("linear_board: refused:"), repr(err))

    def test_input_nested_two_hundred_thousand_deep_is_a_refusal_with_one_line(self):
        self.assert_refused_in_one_line(cases.run(None, raw="[" * 200000))

    def test_a_schema_that_is_a_float_text_true_or_two_is_refused_and_the_integer_one_is_read(self):
        for value in (1.0, "1", True, 2):
            board = cases.clean_board()
            board["schema"] = value
            with self.subTest(schema=value):
                self.assert_refused_in_one_line(cases.run(board))
        code, _out, err = cases.run(cases.clean_board())
        self.assertEqual((code, err), (0, ""))


class OneDefinitionTest(guard.GuardedTestCase):
    """ISSUE-143: one status helper, one reading of the move into review, and a script that can be run."""

    def functions(self):
        return {node.name: node for node in ast.parse(cases.script_source()).body if isinstance(node, ast.FunctionDef)}

    def test_the_script_has_the_execute_bits_of_its_two_siblings(self):
        folder = os.path.dirname(cases.SCRIPT_PATH)
        executable = lambda path: stat.S_IMODE(os.stat(path).st_mode) & 0o111
        siblings = {executable(os.path.join(folder, name)) for name in ("contract-gate.py", "linear-setup-check.py")}

        self.assertEqual(len(siblings), 1)
        self.assertEqual(executable(cases.SCRIPT_PATH), siblings.pop())
        self.assertEqual(executable(cases.SCRIPT_PATH), 0o111)

    def test_the_source_defines_known_once_and_no_unknown_status(self):
        source = cases.script_source()

        self.assertEqual(len(re.findall(r"^def known\(", source, re.MULTILINE)), 1)
        self.assertNotIn("unknown_status", source)

    def test_is_sent_back_is_defined_once_and_calls_newest_move_into_review(self):
        source = cases.script_source()
        calls = [node.func.id for node in ast.walk(self.functions()["is_sent_back"])
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)]

        self.assertEqual(len(re.findall(r"^def is_sent_back\(", source, re.MULTILINE)), 1)
        self.assertIn("newest_move_into_review", calls)
        self.assertLess(list(self.functions()).index("newest_move_into_review"),
                        list(self.functions()).index("is_sent_back"))


class HeaderAndPageStatementsTest(guard.GuardedTestCase):
    """ISSUE-137 and ISSUE-142: the header marks a Linear fact that was not read from a live answer, and the
    status table of the script has a row on the page for each of its review-finding statuses."""

    def test_the_header_marks_the_linear_facts_it_states_as_unconfirmed_at_least_four_times(self):
        self.assertGreaterEqual(SCRIPT.__doc__.count("unconfirmed"), 4)
        for statement in ("the form Linear gives", "Proposed, Planned, Active, Completed or Canceled",
                          "Planned, Completed and\n                             Canceled are unconfirmed", "A Linear Document has no status"):
            with self.subTest(statement=statement):
                at = SCRIPT.__doc__.index(statement)
                self.assertIn("unconfirmed", SCRIPT.__doc__[at:at + 200])

    def test_every_status_and_word_of_the_issue_table_has_a_review_finding_row_on_the_page(self):
        rows = {(status, words[0]) for (kind, status, marker), words in reverse_entries().items()
                if kind == "review finding" and marker == "none"}
        shown = {(SCRIPT.DEFAULT_NAMES.get(status, status), word) for status, word in rows}

        self.assertEqual(set(SCRIPT.ISSUE_STATUS.items()), shown)


class UsageTest(guard.GuardedTestCase):
    """REQ-119 criterion 8 and REQ-159 criterion 6: the only option is `--list-breaches`."""

    def test_an_unknown_argument_exits_2_with_one_usage_line_and_no_output(self):
        for args in (("--nope",), ("-h",), ("--help",), ("list-breaches",), ("--list-breaches=1",), ("x", "y")):
            with self.subTest(args=args):
                code, out, err = cases.run(cases.clean_board(), *args)

                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertTrue(one_line(err))
                self.assertIn("usage", err)

    def test_list_breaches_with_another_argument_exits_2(self):
        for args in (("--list-breaches", "extra"), ("extra", "--list-breaches"),
                     ("--list-breaches", "--list-breaches")):
            with self.subTest(args=args):
                code, out, err = cases.run(None, *args)

                self.assertEqual((code, out), (2, ""))
                self.assertTrue(one_line(err))

    def test_list_breaches_alone_exits_0_and_does_not_read_standard_input(self):
        code, out, err = cases.run(None, "--list-breaches", raw="this is not json at all")

        self.assertEqual((code, err), (0, ""))
        self.assertEqual(sorted(json.loads(out)), ["breaches", "not_checked"])


class InternalErrorTest(guard.GuardedTestCase):
    """REQ-119 criterion 8: an unexpected error exits 3 with one line and never prints a traceback."""

    def test_an_error_inside_a_list_exits_3_with_one_line_and_no_traceback(self):
        with mock.patch.object(SCRIPT, "plan_lists", side_effect=RuntimeError("boom")):
            code, out, err = call_main([], board_bytes(cases.clean_board()))

        self.assertEqual(code, 3)
        self.assertEqual(out, "")
        self.assertTrue(one_line(err))
        self.assertIn("boom", err)
        self.assertNotIn("Traceback", err)

    def test_an_error_with_a_message_of_many_lines_is_still_one_line(self):
        with mock.patch.object(SCRIPT, "build_output", side_effect=ValueError("one\ntwo\r\nthree")):
            code, out, err = call_main([], board_bytes(cases.clean_board()))

        self.assertEqual((code, out), (3, ""))
        self.assertTrue(one_line(err))
        self.assertNotIn("Traceback", err)

    def test_a_breach_name_that_is_not_in_the_list_is_a_bug_and_exits_3(self):
        def bad_check(board, report):
            report.add("G1", "a-name-that-is-not-in-the-list", "IMA-1")

        with mock.patch.object(SCRIPT, "CHECKS", (("G1", bad_check),)):
            code, out, err = call_main([], board_bytes(cases.clean_board()))

        self.assertEqual((code, out), (3, ""))
        self.assertIn("not in BREACHES", err)
        self.assertTrue(one_line(err))

    def test_an_error_while_listing_breaches_exits_3_too(self):
        with mock.patch.object(SCRIPT, "list_breaches", side_effect=KeyError("x")):
            code, out, err = call_main(["--list-breaches"])

        self.assertEqual((code, out), (3, ""))
        self.assertNotIn("Traceback", err)

    def test_the_same_input_without_the_patch_is_fine(self):
        code, out, err = call_main([], board_bytes(cases.clean_board()))

        self.assertEqual((code, err), (0, ""))
        self.assertEqual(json.loads(out)["generated_at"], cases.NOW)


# ---- unknown keys, a byte-order mark and the empty board ----------------------------------------------

class InputToleranceTest(guard.GuardedTestCase):
    """REQ-119 criterion 7 and the edge cases."""

    def test_keys_and_fields_the_header_does_not_know_change_nothing(self):
        plain = cases.clean_board()
        noisy = cases.clean_board()
        noisy["something_new"] = {"a": [1, 2]}
        noisy["names"]["a_future_key"] = "Value"
        for key in ("initiatives", "projects", "issues", "documents"):
            for row in noisy[key]:
                row["a_future_field"] = "x"
                row["trick"] = {"status": "Canceled"}
                for comment in row.get("comments", []):
                    comment["author"] = "somebody"
                for relation in row.get("relations", []):
                    relation["created_at"] = "2026-01-01T00:00:00Z"

        self.assertEqual(cases.run(noisy), cases.run(plain))

    def test_a_byte_order_mark_and_trailing_whitespace_are_accepted(self):
        text = json.dumps(cases.clean_board())
        plain = cases.run(None, raw=text)
        marked = cases.run(None, raw=b"\xef\xbb\xbf" + text.encode("utf-8") + b"  \n\n\t \n")

        self.assertEqual(plain[0], 0)
        self.assertEqual(marked, plain)

    def test_leading_whitespace_and_a_pretty_printed_document_are_accepted(self):
        text = json.dumps(cases.clean_board(), indent=4)

        self.assertEqual(cases.run(None, raw="\n\n  " + text), cases.run(cases.clean_board()))

    def test_each_optional_key_may_be_left_out_and_each_required_key_may_not(self):
        for key in SCRIPT.INPUT_KEYS:
            board = cases.clean_board()
            del board[key]
            with self.subTest(key=key):
                code, _out, _err = cases.run(board)

                self.assertEqual(code, 1 if key in SCRIPT.REQUIRED_KEYS else 0)

    def test_each_optional_field_may_be_left_out_of_every_row(self):
        board = cases.blank_board()
        board["initiatives"].append({"id": "G"})
        board["projects"].append({"id": "P-IMA-1"})
        board["issues"] += [{"id": "IMA-1"}, {"id": "IMA-2", "parent": "IMA-1"},
                            {"id": "IMA-3", "labels": ["review-finding"]}]
        board["documents"].append({"id": "doc-1"})

        code, out, err = cases.run(board)

        self.assertEqual((code, err), (0, ""))
        self.assertEqual(len(json.loads(out)["rows"]["plans"]), 1)

    def test_labels_may_be_given_as_objects_with_a_name(self):
        board = cases.clean_board()
        cases.find(board, "IMA-16")["labels"] = [{"name": "capability-test-authoring"}, {"name": "kind-build"}]

        self.assertEqual(cases.output(board), cases.output(cases.clean_board()))


class EmptyBoardTest(guard.GuardedTestCase):
    """REQ-119 criterion 9."""

    def setUp(self):
        super().setUp()
        self.printed = cases.run_json(cases.blank_board())

    def test_every_section_is_there_in_order(self):
        self.assertEqual(list(self.printed), list(SCRIPT.OUTPUT_SECTIONS))

    def test_every_list_is_empty(self):
        # `checked` and `not_checked` say what ran and what rows cannot prove: they never depend on the rows
        for name in SCRIPT.OUTPUT_SECTIONS:
            value = self.printed[name]
            if isinstance(value, list) and name not in ("checked", "not_checked"):
                with self.subTest(section=name):
                    self.assertEqual(value, [])

    def test_every_count_is_0_and_there_is_no_breach(self):
        facts = {fact["fact"]: fact["value"] for fact in self.printed["brief"]["facts"]}

        for name, value in facts.items():
            if name not in ("generated_at", "last_checkin"):
                with self.subTest(fact=name):
                    self.assertEqual(value, "0")
        self.assertEqual(facts["last_checkin"], "null")
        self.assertTrue(self.printed["ok"])
        self.assertFalse(any(self.printed["breaches"].values()))
        self.assertEqual(self.printed["checked"], [check_id for check_id, _check in SCRIPT.CHECKS])
        self.assertFalse(self.printed["recent_changes_truncated"])

    def test_the_rows_are_empty_too(self):
        for name, rows in self.printed["rows"].items():
            if name == "brief_facts":
                continue  # the brief facts are always there: every count in them is 0 (tested above)
            with self.subTest(rows=name):
                self.assertEqual(rows, [])
        self.assertEqual(self.printed["rows"]["brief_facts"], self.printed["brief"]["facts"])

    def test_a_board_with_only_the_team_key_and_empty_lists_is_not_a_refusal(self):
        board = {"schema": 1, "team": "IMA", "initiatives": [], "projects": [], "issues": [], "documents": []}

        code, out, _err = cases.run(board)

        self.assertEqual(code, 0)
        self.assertTrue(json.loads(out)["ok"])


# ---- no network, no files, no environment, and a large board ---------------------------------------------

FORBIDDEN_IMPORTS = {"socket", "urllib", "http", "ssl", "ftplib", "smtplib", "requests", "subprocess"}


def script_tree():
    return ast.parse(cases.script_source())


def imported_roots(tree):
    roots = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    return roots


class IsolationTest(guard.GuardedTestCase):
    """REQ-119 criterion 10 and REQ-159 criterion 7: no network, no file, no environment, nothing written."""

    def test_the_script_imports_no_network_module_and_no_process_module(self):
        self.assertEqual(imported_roots(script_tree()) & FORBIDDEN_IMPORTS, set())

    def test_the_script_imports_only_a_few_modules_of_the_standard_library(self):
        self.assertEqual(imported_roots(script_tree()), {"json", "re", "sys", "collections", "datetime"})

    def test_the_script_loads_no_module_by_name_at_run_time(self):
        names = {node.func.id for node in ast.walk(script_tree())
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}

        self.assertEqual(names & {"__import__", "exec", "eval", "compile"}, set())

    def test_the_script_never_calls_open_and_never_reads_the_environment(self):
        tree = script_tree()
        calls = [node.func.id for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)]
        attributes = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}

        self.assertNotIn("open", calls)
        self.assertEqual(attributes & {"environ", "getenv", "putenv", "system", "popen", "write_text",
                                       "read_text"}, set())
        self.assertIn("opens no file", SCRIPT.__doc__)

    def test_the_script_writes_only_to_standard_output_and_standard_error(self):
        tree = script_tree()
        writes = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                  and isinstance(node.func, ast.Attribute) and node.func.attr == "write"]

        for node in writes:
            self.assertIn(ast.unparse(node.func.value), {"buffer", "sys.stdout"})

    def test_with_every_socket_call_refused_and_a_read_only_folder_the_result_is_the_normal_one(self):
        expected = cases.run(cases.clean_board())
        folder = tempfile.mkdtemp(prefix="linear-board-readonly-")
        self.addCleanup(shutil.rmtree, folder, True)
        os.chmod(folder, 0o555)
        self.addCleanup(os.chmod, folder, 0o755)
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(folder)
        with mock.patch("socket.socket", side_effect=OSError("no sockets")) as sock, \
                mock.patch("socket.create_connection", side_effect=OSError("no sockets")) as connect:
            code, out, err = call_main([], board_bytes(cases.clean_board()))

        self.assertEqual((code, err), (0, ""))
        self.assertEqual((code, out, err), expected)
        sock.assert_not_called()
        connect.assert_not_called()
        self.assertEqual(os.listdir(folder), [])

    def test_a_child_run_in_a_read_only_folder_gives_the_normal_result_and_writes_nothing(self):
        expected = cases.run(cases.clean_board())
        folder = tempfile.mkdtemp(prefix="linear-board-readonly-")
        self.addCleanup(shutil.rmtree, folder, True)
        os.chmod(folder, 0o555)
        self.addCleanup(os.chmod, folder, 0o755)

        result = cases.run(cases.clean_board(), cwd=folder)

        self.assertEqual(result, expected)
        self.assertEqual(os.listdir(folder), [])
        self.assertEqual(stat.S_IMODE(os.stat(folder).st_mode), 0o555)

    def test_the_result_does_not_depend_on_the_environment(self):
        expected = cases.run(cases.clean_board())
        for env in ({"PATH": "/usr/bin:/bin", "TZ": "Pacific/Auckland", "LANG": "ja_JP.UTF-8"},
                    {"PATH": "/usr/bin:/bin", "LINEAR_API_KEY": "not-a-key", "NOW": "2000-01-01T00:00:00Z"},
                    {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "PYTHONHASHSEED": "7"}):
            with self.subTest(env=sorted(env)):
                self.assertEqual(cases.run(cases.clean_board(), env=env), expected)

    def test_the_run_does_not_change_the_input_it_was_given(self):
        board = cases.clean_board()
        before = copy.deepcopy(board)

        cases.output(board)

        self.assertEqual(board, before)


class LargeBoardTest(guard.GuardedTestCase):
    """REQ-119 edge case and REQ-159: a few thousand rows run in well under the limit of the suite."""

    def test_a_board_of_a_few_thousand_rows_runs_in_well_under_five_seconds(self):
        board = cases.big_board(3000)
        rows = sum(len(board[key]) for key in cases.LISTS)
        started = time.monotonic()

        code, out, err = cases.run(board)

        took = time.monotonic() - started
        self.assertGreater(rows, 3000)
        self.assertEqual((code, err), (0, ""))
        self.assertLess(took, 5.0, "took %.2f seconds" % took)
        printed = json.loads(out)
        self.assertTrue(printed["ok"], printed["breaches"])
        self.assertEqual(len(printed["rows"]["plans"]), 3000)

    def test_a_loop_of_many_plans_is_found_without_deep_recursion(self):
        board = cases.blank_board()
        cases.add_goal(board, "Goal")
        cases.add_project(board, "P-IMA-1", "Goal", "Planned")
        cases.add_requirement(board, "IMA-1", "P-IMA-1")
        size = 1500
        for number in range(size):
            cases.add_plan(board, "IMA-%d" % (number + 2), "IMA-1",
                           blocked_by=("IMA-%d" % ((number + 1) % size + 2),))

        code, out, err = cases.run(board)

        self.assertEqual((code, err), (0, ""))
        found = [line for line in json.loads(out)["breaches"]["C1.b"] if line["breach"] == "plan-dependency-cycle"]
        self.assertEqual(len(found), 1)


class NoCallsTest(guard.GuardedTestCase):
    """REQ-159 criterion 11: no test calls Linear, the Orca command line or an MCP tool, and none is a
    browser test. The patterns are written in pieces so this file does not match its own scan."""

    def test_no_test_file_of_this_project_reaches_linear_orca_an_mcp_tool_or_a_browser(self):
        patterns = [re.compile("linear" + r"\.app"), re.compile("mcp" + "__"), re.compile("or" + "ca "),
                    re.compile("sele" + "nium|play" + "wright|web" + "driver|pupp" + "eteer"),
                    re.compile(r"^\s*(import|from)\s+(socket|urllib|http|requests|ssl)\b", re.MULTILINE)]
        files = sorted(name for name in os.listdir(cases.HERE)
                       if name.startswith("test_linear_board_") or name == "linear_board_cases.py")

        self.assertGreaterEqual(len(files), 4)
        for name in files:
            with open(os.path.join(cases.HERE, name), encoding="utf-8") as handle:
                text = handle.read()
            for pattern in patterns:
                with self.subTest(file=name, pattern=pattern.pattern):
                    self.assertIsNone(pattern.search(text))


if __name__ == "__main__":
    unittest.main()
