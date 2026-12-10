"""Unit tests of the one parser of comments and Document titles of `linear_board.py` (REQ-169 criteria 1 to
7, and REQ-159 criterion 9).

The grammar is owned by `references/linear.md` (1.6 for comments, 1.7 for titles) and its reference sample
is `fixtures/grammar-sample.json`. The expressions of the page are read at test time and used as the
oracle, so a change of the grammar on the page fails a test here until the parser follows it.

When the grammar changes, the places to change are two, and no other: the table `COMMENT_KINDS` (and the
`DOC_KINDS` of the titles) in `skills/warehouse/scripts/linear_board.py`, and the sample fixture
`plugins/guild/evals/linear/fixtures/grammar-sample.json`. `test_the_two_places_to_change_are_named_in_the_
header_and_agree_with_the_page` is the test that holds them.

An unknown comment kind (`guild:nap ...`) is ignored by the reader: it is not a breach, because people may
comment on a row (REQ-169 criterion 3). The page, the fixture and the reader agree on it (ISSUE-132): only a
first token with a kind of the table and a first line that does not match is reported. The tests here follow
the documented behaviour of the script.
"""
import ast
import copy
import re
import unittest

import linear_board_cases as cases
import linear_test_guard as guard
from test_linear_config import section
from test_linear_grammar import (comment_regex, load_fixture, page_examples, page_kinds, regex_fences,
                                 title_regex)

SCRIPT = cases.load_script()


def as_comment(item):
    """A comment of the fixture, shaped like the input of the script (`created_at`, not `createdAt`)."""
    return {"id": item["id"], "created_at": item["createdAt"], "body": item["body"]}


def oracle(body):
    """What the page says a reader does with the first line of a comment: None (not a guild comment, or a
    kind the page does not list), "fault" (a listed kind that does not read) or the parsed fields."""
    first = body.split("\n")[0].rstrip()
    tokens = first.split(None, 1)
    if not tokens or not tokens[0].startswith("guild:"):
        return None
    if tokens[0][len("guild:"):] not in page_kinds():
        return None
    found = comment_regex().match(first)
    if not found:
        return "fault"
    kind, agent, time, text = found.groups()
    return (kind, agent, time, (text or "").strip())


def read(body, comment_id="c1", created_at="2026-12-10T09:00:00.000Z"):
    return SCRIPT.parse_comment({"id": comment_id, "created_at": created_at, "body": body})


def parsed_fields(parsed):
    return (parsed.kind, parsed.agent, parsed.time, parsed.text)


def board_with_plan_comments(*bodies):
    """A board with one running plan and these extra comment bodies on it: (id, created_at, body)."""
    board = cases.scenario(plans=("in-progress",))
    plan = cases.find(board, "ENG-2")
    plan["comments"] = []
    for number, (created_at, body) in enumerate(bodies, 1):
        plan["comments"].append({"id": "k%d" % number, "created_at": created_at, "body": body})
    return board


class CommentSampleTest(guard.GuardedTestCase):
    """REQ-169 criteria 1 and 2: every sample comment gives the kind, agent, time and text it states."""

    def setUp(self):
        super().setUp()
        self.fixture = load_fixture()

    def test_every_valid_comment_of_the_sample_parses_to_the_kind_agent_time_and_text_it_states(self):
        for item in self.fixture["comments"]:
            with self.subTest(kind=item["expect"]["kind"]):
                parsed = SCRIPT.parse_comment(as_comment(item))

                expect = item["expect"]
                self.assertEqual(parsed_fields(parsed), (expect["kind"], expect["agent"], expect["time"],
                                                         expect["text"]))
                self.assertEqual(parsed.id, item["id"])
                self.assertEqual(parsed.created_at, item["createdAt"])

    def test_every_worked_example_line_of_the_page_parses_like_the_sample_of_its_kind(self):
        by_kind = {item["expect"]["kind"]: item for item in self.fixture["comments"]}

        for line in page_examples():
            with self.subTest(line=line[:40]):
                parsed = read(line)

                self.assertIsInstance(parsed, SCRIPT.Parsed)
                expect = by_kind[parsed.kind]["expect"]
                self.assertEqual(parsed_fields(parsed), (expect["kind"], expect["agent"], expect["time"],
                                                         expect["text"]))

    def test_the_sample_has_one_comment_of_each_kind_the_script_knows_and_no_other(self):
        kinds = [item["expect"]["kind"] for item in self.fixture["comments"]]

        self.assertEqual(sorted(kinds), sorted(SCRIPT.COMMENT_KINDS))

    def test_only_the_first_line_of_a_comment_is_read(self):
        item = next(c for c in self.fixture["comments"] if "\n" in c["body"])

        parsed = SCRIPT.parse_comment(as_comment(item))

        self.assertEqual(parsed.text, item["expect"]["text"])
        self.assertNotIn("\n", parsed.text)

    def test_a_trailing_newline_and_trailing_spaces_are_accepted_and_the_text_is_trimmed(self):
        for body in ("guild:claim developer 2026-12-10T09:00:00Z\n", "guild:claim developer 2026-12-10T09:00:00Z   ",
                     "guild:claim developer 2026-12-10T09:00:00Z \r\n"):
            with self.subTest(body=repr(body)):
                self.assertEqual(parsed_fields(read(body)), ("claim", "developer", "2026-12-10T09:00:00Z", ""))

    def test_the_text_may_hold_a_pipe_a_backtick_a_semicolon_and_markers_of_the_grammar(self):
        parsed = read("guild:log developer 2026-12-10T09:00:00Z a | b `c` ; guild:claim x 2026-12-10T09:00:00Z")

        self.assertEqual(parsed.text, "a | b `c` ; guild:claim x 2026-12-10T09:00:00Z")
        self.assertEqual(parsed.kind, "log")

    def test_a_fact_kind_is_read_with_its_second_colon(self):
        parsed = read("guild:fact:last-checkin orchestrator 2026-12-10T08:00:00Z plans done 4")

        self.assertEqual((parsed.kind, parsed.text), ("fact:last-checkin", "plans done 4"))

    def test_the_parser_never_changes_the_comment_it_reads(self):
        comment = {"id": "c1", "created_at": "2026-12-10T09:00:00.000Z", "body": "guild:claim Dev 2026-12-10"}
        before = copy.deepcopy(comment)

        SCRIPT.parse_comment(comment)

        self.assertEqual(comment, before)

    def test_what_is_not_a_comment_object_is_ignored(self):
        for value in (None, "guild:claim developer 2026-12-10T09:00:00Z", 7, [], {}, {"body": None},
                      {"body": 5}, {"id": "x"}):
            with self.subTest(value=repr(value)):
                self.assertIsNone(SCRIPT.parse_comment(value))


class MalformedCommentTest(guard.GuardedTestCase):
    """REQ-169 criterion 3: ignored, or one breach `comment-grammar` that holds the first 40 characters."""

    def test_the_parser_agrees_with_the_expression_of_the_page_on_every_malformed_line_of_the_sample(self):
        for item in load_fixture()["invalid"]["comments"]:
            comment = as_comment(item["comment"])
            expected = oracle(comment["body"])
            with self.subTest(name=item["name"]):
                parsed = SCRIPT.parse_comment(comment)

                if expected is None:
                    self.assertIsNone(parsed)
                elif expected == "fault":
                    self.assertIsInstance(parsed, SCRIPT.CommentFault)
                else:
                    self.assertEqual(parsed_fields(parsed), expected)

    def test_the_ignored_and_refused_cases_of_the_sample_read_as_the_sample_says(self):
        for item in load_fixture()["invalid"]["comments"]:
            comment = as_comment(item["comment"])
            kind = comment["body"].split(None, 1)[0][len("guild:"):] if comment["body"].startswith("guild:") else None
            with self.subTest(name=item["name"], outcome=item["outcome"]):
                parsed = SCRIPT.parse_comment(comment)

                if item["outcome"] == "ignored":
                    self.assertIsNone(parsed)
                elif item["outcome"] == "refused":
                    self.assertIn(kind, page_kinds())
                    if isinstance(parsed, SCRIPT.CommentFault):
                        continue
                    # the reason rule is a matter of G9, not of the grammar: the comment reads, and its text
                    # is blank or longer than 500 characters
                    self.assertIsInstance(parsed, SCRIPT.Parsed)
                    self.assertIn(parsed.kind, ("cancelled", "closed"))
                    self.assertTrue(not parsed.text.strip() or len(parsed.text.strip()) > 500)

    def test_a_comment_that_does_not_start_with_the_prefix_is_ignored(self):
        for body in ("Looks good to me, please merge.", "see guild:claim developer 2026-12-10T09:00:00Z",
                     "**guild:claim** developer 2026-12-10T09:00:00Z", "", "   ", "GUILD:claim developer 2026-12-10T09:00:00Z",
                     "Hello\nguild:claim developer 2026-12-10T09:00:00Z"):
            with self.subTest(body=body[:30]):
                self.assertIsNone(read(body))

    def test_a_comment_with_a_kind_the_page_does_not_list_is_ignored_and_never_a_breach(self):
        for body in ("guild:nap developer 2026-12-10T09:00:00Z sleeping",
                     "guild:fact:other orchestrator 2026-12-10T09:00:00Z x", "guild: developer 2026-12-10T09:00:00Z",
                     "guild:Claim developer 2026-12-10T09:00:00Z", "guild:claims developer 2026-12-10T09:00:00Z"):
            with self.subTest(body=body[:30]):
                self.assertIsNone(read(body))
                board = board_with_plan_comments(("2026-12-10T09:00:00.000Z", body))
                result = cases.output(board)
                self.assertEqual([c for c in cases.breach_names(result) if c == "comment-grammar"], [])

    def test_a_known_kind_with_an_agent_or_a_time_that_cannot_be_read_is_a_fault(self):
        for body in ("guild:claim developer 2026-12-10T09:00:00", "guild:claim developer 2026-12-10",
                     "guild:claim 2026-12-10T09:00:00Z", "guild:claim dev eloper 2026-12-10T09:00:00Z",
                     "guild:claim dev/eloper 2026-12-10T09:00:00Z", "guild:claim Developer 2026-12-10T09:00:00Z",
                     "guild:claim developer 2026-12-10T09:00:00+01:00", "guild:claim developer 2026-13-45T09:00:00Z",
                     "guild:claim  developer 2026-12-10T09:00:00Z", "guild:claim developer 2026-12-10T09:00:00.5Z",
                     "guild:claim", "guild:fact:last-checkin orchestrator soon"):
            with self.subTest(body=body):
                self.assertIsInstance(read(body), SCRIPT.CommentFault)

    def test_a_fault_is_one_breach_of_g2_on_the_row_with_the_first_40_characters_as_the_detail(self):
        body = "guild:claim developer-with-a-long-name 2026-12-10T09:00 and then a lot of text\nsecond line"
        board = board_with_plan_comments(("2026-12-10T09:00:00.000Z", body))

        lines = cases.breach_lines(cases.output(board), "comment-grammar")

        self.assertEqual(len(lines), 1)
        check_id, line = lines[0]
        self.assertEqual(check_id, "G2")
        self.assertEqual(line["row"], "ENG-2")
        self.assertEqual(line["detail"], body.split("\n")[0][:40])
        self.assertEqual(len(line["detail"]), 40)

    def test_a_short_line_is_the_whole_detail(self):
        board = board_with_plan_comments(("2026-12-10T09:00:00.000Z", "guild:log dev eloper"))

        lines = cases.breach_lines(cases.output(board), "comment-grammar")

        self.assertEqual([line["detail"] for _id, line in lines], ["guild:log dev eloper"])

    def test_two_faults_on_two_rows_give_two_lines_one_for_each_row(self):
        board = cases.clean_board()
        cases.add_raw_comment(board, "ENG-14", body="guild:claim Bad 2026-12-10T09:00:00Z")
        cases.add_raw_comment(board, "P-ENG-4", body="guild:move orchestrator 2026-12-10")

        lines = cases.breach_lines(cases.output(board), "comment-grammar")

        self.assertEqual(sorted(line["row"] for _id, line in lines), ["ENG-14", "P-ENG-4"])

    def test_an_ignored_comment_changes_no_list_and_no_breach(self):
        plain = cases.clean_board()
        noisy = cases.clean_board()
        cases.add_raw_comment(noisy, "ENG-14", body="Please look at this when you can.")
        cases.add_raw_comment(noisy, "P-ENG-4", body="guild:nap orchestrator 2026-12-10T09:00:00Z")

        self.assertEqual(cases.output(noisy)["breaches"], cases.output(plain)["breaches"])
        self.assertEqual(cases.output(noisy)["plans_running"], cases.output(plain)["plans_running"])

    def test_a_comment_that_is_a_fault_counts_for_nothing_else(self):
        board = cases.clean_board()
        plan = cases.find(board, "ENG-17")
        plan["comments"] = [{"id": "x", "created_at": "2026-12-10T09:00:00.000Z",
                             "body": "guild:claim Developer 2026-12-10T09:00:00Z"}]

        result = cases.output(board)

        self.assertIn(("C3.a", "plan-moved-no-builder", "ENG-17"), cases.breach_pairs(result))
        self.assertIn(("G2", "comment-grammar", "ENG-17"), cases.breach_pairs(result))


class OrderOfCommentsTest(guard.GuardedTestCase):
    """REQ-169 edge cases and the newest rule of 1.6: by the Linear created time, then by the comment id as
    text, and never by the time written in the line."""

    def test_every_ordering_case_of_the_sample_picks_the_newest_comment_it_names(self):
        for case in load_fixture()["ordering"]:
            parsed = [SCRIPT.parse_comment(as_comment(item)) for item in case["comments"]]
            for label, items in (("as listed", parsed), ("reversed", list(reversed(parsed)))):
                with self.subTest(case=case["name"], order=label):
                    found = SCRIPT.newest([p for p in items if p is not None], case["kind"])

                    self.assertEqual(found.id, case["newest_id"])

    def test_with_equal_created_times_the_larger_comment_id_is_newer(self):
        first = read("guild:log developer 2026-12-10T09:12:44Z one", "a", "2026-12-10T09:12:44.000Z")
        second = read("guild:log developer 2026-12-10T09:12:44Z two", "b", "2026-12-10T09:12:44.000Z")

        self.assertEqual(SCRIPT.newest([first, second], "log").text, "two")
        self.assertEqual(SCRIPT.newest([second, first], "log").text, "two")

    def test_ids_are_compared_as_plain_text(self):
        low = read("guild:log developer 2026-12-10T09:00:00Z low", "9", "2026-12-10T09:00:00.000Z")
        high = read("guild:log developer 2026-12-10T09:00:00Z high", "10", "2026-12-10T09:00:00.000Z")

        self.assertEqual(SCRIPT.newest([low, high], "log").text, "low")

    def test_the_time_written_in_the_line_never_decides(self):
        early = read("guild:log developer 2026-12-10T23:59:59Z written by a fast clock", "a",
                     "2026-12-10T09:10:00.000Z")
        late = read("guild:log developer 2026-12-10T08:00:00Z written by a slow clock", "b",
                    "2026-12-10T09:20:00.000Z")

        self.assertEqual(SCRIPT.newest([early, late], "log").agent, "developer")
        self.assertEqual(SCRIPT.newest([early, late], "log").text, "written by a slow clock")

    def test_the_newest_of_a_kind_ignores_the_other_kinds_and_none_gives_none(self):
        log = read("guild:log developer 2026-12-10T09:00:00Z x", "a", "2026-12-11T09:00:00.000Z")
        claim = read("guild:claim developer 2026-12-10T09:00:00Z", "b", "2026-12-10T09:00:00.000Z")

        self.assertEqual(SCRIPT.newest([log, claim], "claim").id, "b")
        self.assertIsNone(SCRIPT.newest([log], "claim"))
        self.assertIsNone(SCRIPT.newest([], "claim"))

    def test_a_created_time_that_cannot_be_read_counts_as_the_oldest(self):
        broken = read("guild:log developer 2026-12-10T09:00:00Z broken", "z", "yesterday")
        fine = read("guild:log developer 2026-12-10T09:00:00Z fine", "a", "2026-12-10T09:00:00.000Z")

        self.assertEqual(SCRIPT.newest([broken, fine], "log").text, "fine")

    def test_the_builder_of_a_plan_is_the_agent_of_the_earliest_live_claim_by_created_time_not_by_written_time(self):
        board = board_with_plan_comments(
            ("2026-12-10T09:10:00.000Z", "guild:claim first-agent 2026-12-10T23:00:00Z"),
            ("2026-12-10T09:20:00.000Z", "guild:claim second-agent 2026-12-10T01:00:00Z"))

        plan = cases.output(board)["rows"]["plans"][0]

        self.assertEqual(plan["claimed_by"], "first-agent")
        self.assertEqual(plan["started_at"], "2026-12-10T23:00:00Z")

    def test_with_equal_created_times_on_a_plan_the_smaller_comment_id_gives_the_builder(self):
        board = board_with_plan_comments(
            ("2026-12-10T09:10:00.000Z", "guild:claim agent-b 2026-12-10T09:10:00Z"),
            ("2026-12-10T09:10:00.000Z", "guild:claim agent-a 2026-12-10T09:10:00Z"))
        plan = cases.find(board, "ENG-2")
        plan["comments"][0]["id"], plan["comments"][1]["id"] = "b-later-id", "a-earlier-id"

        self.assertEqual(cases.output(board)["rows"]["plans"][0]["claimed_by"], "agent-a")

    def test_the_order_in_which_comments_arrive_does_not_matter(self):
        bodies = [("2026-12-10T09:10:00.000Z", "guild:claim agent-a 2026-12-10T09:10:00Z"),
                  ("2026-12-10T09:20:00.000Z", "guild:claim agent-b 2026-12-10T09:20:00Z"),
                  ("2026-12-10T09:30:00.000Z", "guild:claim agent-c 2026-12-10T09:30:00Z")]

        for order in (bodies, list(reversed(bodies)), [bodies[1], bodies[2], bodies[0]]):
            with self.subTest(order=[b[1][12:19] for b in order]):
                found = cases.output(board_with_plan_comments(*order))["rows"]["plans"][0]["claimed_by"]

                self.assertEqual(found, "agent-a")


class MissingCreatedAtTest(guard.GuardedTestCase):
    """ISSUE-138: the newest comment of a kind is decided by the Linear created time, so a guild comment with no
    `created_at` is the G4 breach `bad-timestamp`; a comment that is not a guild comment is left alone."""

    def board_with(self, body, key=None):
        board = board_with_plan_comments(("2026-12-10T09:00:00.000Z", body))
        comment = cases.find(board, "ENG-2")["comments"][0]
        del comment["created_at"]
        if key:
            comment[key] = "2026-12-10T09:00:00.000Z"
        return board

    def stamps(self, result):
        return [(check_id, line["row"], line["detail"])
                for check_id, line in cases.breach_lines(result, "bad-timestamp")]

    def test_a_guild_comment_with_no_created_at_is_one_line_and_the_board_is_not_ok(self):
        result = cases.output(self.board_with("guild:claim developer 2026-12-10T09:00:00Z"))

        self.assertEqual(self.stamps(result), [("G4", "ENG-2", "comment created_at missing")])
        self.assertFalse(result["ok"])

    def test_the_tool_key_created_at_in_camel_case_is_ignored_and_the_same_line_is_reported(self):
        result = cases.output(self.board_with("guild:claim developer 2026-12-10T09:00:00Z", key="createdAt"))

        self.assertEqual(self.stamps(result), [("G4", "ENG-2", "comment created_at missing")])
        self.assertFalse(result["ok"])

    def test_a_comment_that_is_not_a_guild_comment_with_no_created_at_is_no_breach(self):
        result = cases.output(self.board_with("Looks good to me."))

        self.assertEqual(self.stamps(result), [])
        self.assertEqual(cases.breach_lines(result, "comment-grammar"), [])

    def test_a_comment_with_an_unknown_kind_and_no_created_at_is_no_breach(self):
        result = cases.output(self.board_with("guild:nap developer 2026-12-10T09:00:00Z sleeping"))

        self.assertEqual(self.stamps(result), [])
        self.assertEqual(cases.breach_lines(result, "comment-grammar"), [])

    def test_a_known_kind_with_a_bad_shape_and_no_created_at_gives_both_breaches(self):
        result = cases.output(self.board_with("guild:claim Developer 2026-12-10T09:00:00Z"))

        self.assertEqual(self.stamps(result), [("G4", "ENG-2", "comment created_at missing")])
        self.assertIn(("G2", "comment-grammar", "ENG-2"), cases.breach_pairs(result))

    def test_a_comment_with_a_created_at_gives_no_line(self):
        board = board_with_plan_comments(("2026-12-10T09:00:00.000Z", "guild:claim developer 2026-12-10T09:00:00Z"))

        self.assertEqual(self.stamps(cases.output(board)), [])


class CrlfSupersedeMarkTest(guard.GuardedTestCase):
    """ISSUE-140: a Document text with CRLF line ends reads the same as one with LF line ends, as the record does."""

    def test_the_marks_of_a_crlf_text_are_the_marks_of_the_lf_text(self):
        crlf = SCRIPT.supersede_marks("Supersedes: https://x/a\r\nSuperseded by: https://x/b\r\n")
        lf = SCRIPT.supersede_marks("Supersedes: https://x/a\nSuperseded by: https://x/b\n")

        self.assertEqual(crlf, [("Supersedes", "https://x/a"), ("Superseded by", "https://x/b")])
        self.assertEqual(crlf, lf)

    def test_two_documents_written_with_crlf_read_the_old_one_as_superseded_and_give_no_g10_line(self):
        board = cases.blank_board()
        old_url, new_url = cases.doc_url("old"), cases.doc_url("new")
        cases.add_doc(board, "old", "[decision][x] Old", "Text.\r\n\r\nSuperseded by: " + new_url + "\r\n",
                      url=old_url)
        cases.add_doc(board, "new", "[decision][x] New", "Text.\r\n\r\nSupersedes: " + old_url + "\r\n",
                      url=new_url)

        result = cases.output(board)

        status = {row["id"]: row["status"] for row in result["rows"]["docs"]}
        self.assertEqual(status["old"], "superseded")
        self.assertEqual([row["id"] for row in result["docs_current"]], ["new"])
        self.assertEqual(cases.breach_lines(result, "superseded-doc-still-live"), [])
        self.assertEqual(cases.breach_lines(result, "superseded-without-edge"), [])


class TitleSampleTest(guard.GuardedTestCase):
    """REQ-169 criterion 4: the title grammar of 1.7, on the sample titles of the page."""

    def test_every_valid_sample_title_parses_to_the_kind_keywords_and_title_it_states(self):
        for item in load_fixture()["documents"]:
            with self.subTest(title=item["title"]):
                parsed = SCRIPT.parse_title(item["title"])

                self.assertTrue(parsed["ok"])
                self.assertEqual((parsed["kind"], parsed["keywords"], parsed["title"]),
                                 (item["expect"]["kind"], item["expect"]["keywords"], item["expect"]["title"]))

    def test_the_example_of_the_page_parses(self):
        parsed = SCRIPT.parse_title("[decision][auth, sessions] Session store")

        self.assertEqual((parsed["kind"], parsed["keywords"], parsed["title"]),
                         ("decision", ["auth", "sessions"], "Session store"))

    def test_every_bad_title_of_the_sample_reads_as_reference_with_no_keywords(self):
        for item in load_fixture()["invalid"]["titles"]:
            with self.subTest(name=item["name"]):
                parsed = SCRIPT.parse_title(item["title"])

                self.assertFalse(parsed["ok"])
                self.assertEqual(parsed["kind"], "reference")
                self.assertEqual(parsed["keywords"], [])

    def test_every_bad_title_of_the_sample_gives_the_breach_doc_prefix_unreadable(self):
        titles = load_fixture()["invalid"]["titles"]
        board = cases.blank_board()
        for number, item in enumerate(titles):
            cases.add_doc(board, "doc-%d" % number, item["title"])

        result = cases.output(board)

        flagged = {line["row"] for _id, line in cases.breach_lines(result, "doc-prefix-unreadable")}
        self.assertEqual(flagged, {"doc-%d" % number for number in range(len(titles))})
        for row in result["rows"]["docs"]:
            self.assertEqual((row["kind"], row["keywords"]), ("reference", []))

    def test_a_valid_title_gives_no_prefix_breach(self):
        board = cases.blank_board()
        for number, item in enumerate(load_fixture()["documents"]):
            cases.add_doc(board, "doc-%d" % number, item["title"])

        self.assertEqual(cases.breach_lines(cases.output(board), "doc-prefix-unreadable"), [])

    def test_a_kind_outside_the_six_is_also_a_vocabulary_breach_of_g2(self):
        board = cases.blank_board()
        cases.add_doc(board, "doc-1", "[memo][auth] Session store")

        result = cases.output(board)

        self.assertIn(("G2", "doc.kind", "doc-1"), cases.breach_pairs(result))
        self.assertIn(("G10", "doc-prefix-unreadable", "doc-1"), cases.breach_pairs(result))

    def test_a_title_with_no_prefix_at_all_reads_as_reference_and_is_not_a_kind_breach(self):
        board = cases.blank_board()
        cases.add_doc(board, "doc-1", "Session store")

        result = cases.output(board)

        self.assertIn(("G10", "doc-prefix-unreadable", "doc-1"), cases.breach_pairs(result))
        self.assertNotIn("doc.kind", cases.breach_names(result))

    def test_a_title_that_is_not_text_reads_as_reference_and_does_not_crash(self):
        for title in (None, 7, ["x"]):
            with self.subTest(title=repr(title)):
                self.assertFalse(SCRIPT.parse_title(title)["ok"])


class GrammarOwnershipTest(guard.GuardedTestCase):
    """REQ-169 criteria 1, 5, 6 and 7 and REQ-119 criterion 11: the script holds the grammar of the page and
    no other, in one place."""

    def test_the_kinds_of_the_script_are_the_kinds_of_the_page_in_the_order_of_its_table(self):
        self.assertEqual(list(SCRIPT.COMMENT_KINDS), page_kinds())

    def test_the_document_kinds_of_the_script_are_the_six_kinds_of_the_page(self):
        expression = title_regex().pattern
        kinds = re.match(r"\^\\\[\(([^)]*)\)\\\]", expression).group(1).split("|")

        self.assertEqual(list(SCRIPT.DOC_KINDS), kinds)
        self.assertEqual(len(kinds), 6)

    def test_the_comment_expression_of_the_script_is_the_expression_of_the_page(self):
        page = regex_fences("1.6")[0].strip()

        self.assertEqual(SCRIPT.COMMENT_LINE.pattern.replace("\\-", "-"), page)

    def test_the_title_expression_and_the_supersede_mark_of_the_script_are_those_of_the_page(self):
        title, mark = (fence.strip() for fence in regex_fences("1.7"))

        self.assertEqual(SCRIPT.TITLE_PATTERN.pattern, title)
        self.assertEqual(SCRIPT.SUPERSEDE_MARK.pattern, mark)
        self.assertTrue(SCRIPT.SUPERSEDE_MARK.flags & re.MULTILINE)

    def test_the_prefix_constant_is_the_prefix_of_the_page(self):
        self.assertEqual(SCRIPT.GUILD_PREFIX, "guild:")
        self.assertIn("The first line of the comment body", section(guard.read_page(), "1.6"))

    def test_the_text_of_the_prefix_is_in_the_script_only_in_the_one_constant_and_the_header(self):
        """Criterion 5: no second pattern for the prefix. The header (module docstring) may name it."""
        source = cases.script_source()
        tree = ast.parse(source)
        docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                      if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
                      and node.body and isinstance(node.body[0], ast.Expr)
                      and isinstance(node.body[0].value, ast.Constant)}
        found = [node for node in ast.walk(tree) if isinstance(node, ast.Constant)
                 and isinstance(node.value, str) and "guild:" in node.value and id(node) not in docstrings]
        comments = [line for line in source.split("\n")
                    if "#" in line and "guild:" in line.split("#", 1)[1]]

        self.assertEqual([(node.value, node.lineno) for node in found],
                         [("guild:", found[0].lineno)] if found else [])
        self.assertEqual(len(found), 1)
        self.assertEqual(comments, [])
        self.assertIn("GUILD_PREFIX = \"guild:\"", source)

    def test_there_is_one_comment_expression_and_one_title_expression_and_one_supersede_expression(self):
        compiled = [node for node in ast.walk(ast.parse(cases.script_source()))
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "compile" and ast.unparse(node.func.value) == "re"]
        names = []
        for node in compiled:
            text = ast.unparse(node)
            names.append("GUILD_PREFIX" in text or "COMMENT_KINDS" in text)

        self.assertEqual(sum(names), 1, "one expression is built from the prefix and the kinds")

    def test_the_two_places_to_change_are_named_in_the_header_and_agree_with_the_page(self):
        """Criterion 7. When the grammar of `linear.md` changes, change `COMMENT_KINDS` (and `DOC_KINDS`) in
        `linear_board.py` and the sample fixture `evals/linear/fixtures/grammar-sample.json`, and nothing
        else. This test holds both: the header names them, and the table matches the kind list of the page."""
        header = SCRIPT.__doc__

        self.assertIn("COMMENT_KINDS", header)
        self.assertIn("DOC_KINDS", header)
        self.assertIn("evals/linear/fixtures/grammar-sample.json", header)
        self.assertIn("When the grammar of `linear.md` changes, change two places and no other", header)
        self.assertEqual(list(SCRIPT.COMMENT_KINDS), page_kinds())
        self.assertIn("plugins/guild/evals/linear/fixtures/grammar-sample.json", guard.read_page())

    def test_the_header_names_the_two_sections_of_the_page_that_own_the_grammar(self):
        header = SCRIPT.__doc__

        self.assertIn("references/linear.md", header)
        self.assertIn("section 1.6", header)
        self.assertIn("section 1.7", header)
        self.assertIn("It reads no other", header)

    def test_every_reader_of_a_comment_goes_through_the_parser(self):
        """The functions that read a comment text (claim, move, cancel reason, facts, recent changes) call
        `parse_comment`, `newest` or `of_kind`: no function reads `body` of a comment except the parser,
        and `send_back_comments`, which reads the owner's plain `Send back:` Project comments (they are not
        guild comments and have no grammar)."""
        tree = ast.parse(cases.script_source())
        readers = set()
        for function in (node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)):
            for node in ast.walk(function):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                        and node.func.attr == "get" and node.args \
                        and isinstance(node.args[0], ast.Constant) and node.args[0].value == "body":
                    readers.add(function.name)

        self.assertIn("parse_comment", readers)
        self.assertLessEqual(readers, {"parse_comment", "send_back_comments", "supersedes", "doc_links"})


if __name__ == "__main__":
    unittest.main()
