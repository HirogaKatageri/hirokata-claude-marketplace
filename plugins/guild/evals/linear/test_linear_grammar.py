"""Unit tests of the comment grammar (1.6) and the Document title grammar (1.7) of `references/linear.md`
against the reference sample `fixtures/grammar-sample.json`.

The parser is the page's own: the `regex` fences of 1.6 and 1.7 are read from the page at test time, so
the test checks the expression the page gives and not a copy of it. Nothing here runs `orca` or reaches
the network (`linear_test_guard`).

REQ-168 criterion 9 (and criteria 1 to 7 as far as they can be checked on text): every valid example
parses to the fields the page states; a malformed example is refused or ignored as the page says; the
examples on the page and the fixture agree; the newest-comment rule picks the right comment when the
created times are equal and when the written time disagrees.

Gap a test cannot cover: the fixture was not read from a live Linear answer (its own `source` says so).
The field names `id`, `createdAt`, `body`, `title` and `content` are the ones the page documents and
are settled by the sandbox project (PROJ-020).
"""
import json
import os
import re
import unittest
from datetime import datetime

import linear_test_guard as guard
from test_linear_config import section
from test_linear_model import fenced_blocks, strip_ticks, tables

FIXTURE = os.path.join(guard.FIXTURES, "grammar-sample.json")
REASON_KINDS = ("cancelled", "closed")


# ---- reading the page and the fixture ------------------------------------------------------------

def load_fixture():
    with open(FIXTURE, encoding="utf-8") as handle:
        return json.load(handle)


def regex_fences(section_number):
    return [body for info, body in fenced_blocks(section(guard.read_page(), section_number)) if info == "regex"]


def comment_regex():
    fences = regex_fences("1.6")
    assert len(fences) == 1, "1.6 has one regex fence: the comment line"
    return re.compile(fences[0].strip())


def title_regex():
    fences = regex_fences("1.7")
    assert len(fences) == 2, "1.7 has two regex fences: the title and the supersede mark"
    return re.compile(fences[0].strip())


def supersede_regex():
    # The page says: read with the multi-line flag.
    return re.compile(regex_fences("1.7")[1].strip(), re.MULTILINE)


def move_text_regex():
    found = re.search(r"The text of a `move` reads with `([^`]+)`", section(guard.read_page(), "1.6"))
    assert found, "1.6 gives the expression of the text of a move"
    return re.compile(found.group(1))


def page_kinds():
    """The kinds table of 1.6: the kind words in the order of the page."""
    table = next(t for t in tables(section(guard.read_page(), "1.6")) if t[0][0] == "Kind")
    return [strip_ticks(row[0]) for row in table[1:]]


def page_examples():
    """The `guild-comments` fence of 1.6: the first lines of the worked examples."""
    blocks = [body for info, body in fenced_blocks(section(guard.read_page(), "1.6")) if info == "guild-comments"]
    assert len(blocks) == 1, "1.6 has exactly one guild-comments fence"
    return blocks[0].split("\n")


# ---- the reader: what the page says a reader does ------------------------------------------------

def parse_first_line(body):
    """(kind, agent, time, text) of the first line of a comment body, or None when it does not match."""
    matched = comment_regex().match(body.split("\n")[0])
    if not matched:
        return None
    kind, agent, time, text = matched.groups()
    return kind, agent, time, text or ""


def classify(body):
    """`ignored` (not a guild comment), `refused` (reported with its row) or `accepted`.

    The page: a first token that does not start with `guild:` is ignored and never an error; a first token
    `guild:` plus a kind that the kinds table does not name is ignored too, like any other comment; a first
    token with a kind of the table and a first line that does not match is reported; the reason of
    `cancelled` and `closed` is 1 to 500 characters after trimming."""
    tokens = body.split()
    if not tokens or not tokens[0].startswith("guild:"):
        return "ignored"
    if tokens[0][len("guild:"):] not in page_kinds():
        return "ignored"
    parsed = parse_first_line(body)
    if parsed is None:
        return "refused"
    kind, _agent, _time, text = parsed
    if kind in REASON_KINDS and not 1 <= len(text.strip()) <= 500:
        return "refused"
    return "accepted"


def created(comment):
    return datetime.strptime(comment["createdAt"], "%Y-%m-%dT%H:%M:%S.%fZ")


def newest_of_kind(comments, kind):
    """The newest guild comment of a kind: by createdAt, then by id as plain text; the written time is
    never used (1.6, Which comment is newest)."""
    of_kind = [c for c in comments if (parse_first_line(c["body"]) or (None,))[0] == kind]
    return max(of_kind, key=lambda c: (created(c), c["id"]), default=None)


def newest_by_written_time(comments, kind):
    of_kind = [c for c in comments if (parse_first_line(c["body"]) or (None,))[0] == kind]
    return max(of_kind, key=lambda c: parse_first_line(c["body"])[2], default=None)


def parse_title(title):
    matched = title_regex().match(title)
    if not matched:
        return None
    kind, keywords, text = matched.groups()
    return {"kind": kind, "keywords": keywords.split(", "), "title": text}


def comment_with_reason(kind, reason):
    return "guild:%s orchestrator 2026-12-10T10:05:00Z %s" % (kind, reason)


# ---- the tests -----------------------------------------------------------------------------------

class CommentGrammarTest(guard.GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.fixture = load_fixture()

    def test_every_valid_comment_of_the_fixture_parses_to_the_fields_it_expects(self):
        for comment in self.fixture["comments"]:
            with self.subTest(id=comment["id"]):
                expect = comment["expect"]

                self.assertEqual(parse_first_line(comment["body"]),
                                 (expect["kind"], expect["agent"], expect["time"], expect["text"]))
                self.assertEqual(classify(comment["body"]), "accepted")

    def test_the_fixture_has_one_valid_example_of_each_kind_of_the_page_and_no_other_kind(self):
        kinds = [comment["expect"]["kind"] for comment in self.fixture["comments"]]

        self.assertEqual(sorted(kinds), sorted(page_kinds()))
        self.assertEqual(len(kinds), len(set(kinds)))
        self.assertEqual(len(kinds), 16)

    def test_the_kinds_of_the_expression_are_the_kinds_of_the_table(self):
        alternation = re.match(r"\^guild:\(([^)]*)\)", comment_regex().pattern).group(1)

        self.assertEqual(sorted(alternation.split("|")), sorted(page_kinds()))

    def test_each_fixture_comment_is_shaped_like_a_tool_answer(self):
        for comment in self.fixture["comments"]:
            with self.subTest(id=comment["id"]):
                self.assertTrue(comment["id"])
                self.assertRegex(comment["createdAt"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")
                self.assertTrue(comment["body"].startswith("guild:"))

    def test_the_fixture_says_it_was_not_read_from_a_live_answer(self):
        self.assertIn("NOT read from a live answer", self.fixture["source"])
        self.assertIn("unconfirmed", self.fixture["source"])

    # ---- the page and the fixture agree ------------------------------------------------------------

    def test_the_page_has_one_worked_example_for_each_kind(self):
        parsed = [parse_first_line(line) for line in page_examples()]

        self.assertNotIn(None, parsed)
        self.assertEqual(sorted(example[0] for example in parsed), sorted(page_kinds()))

    def test_each_worked_example_of_the_page_parses_like_the_fixture_example_of_its_kind(self):
        by_kind = {c["expect"]["kind"]: c["body"] for c in self.fixture["comments"]}

        for line in page_examples():
            kind = parse_first_line(line)[0]
            with self.subTest(kind=kind):
                self.assertEqual(parse_first_line(line), parse_first_line(by_kind[kind]))

    def test_the_first_line_of_each_fixture_comment_is_the_worked_example_of_the_page(self):
        first_lines = [c["body"].split("\n")[0] for c in self.fixture["comments"]]

        self.assertEqual(sorted(first_lines), sorted(page_examples()))

    def test_the_text_of_a_move_reads_as_from_to_and_an_optional_reason(self):
        moves = {c["expect"]["kind"]: c["expect"]["text"] for c in self.fixture["comments"]}["move"]

        self.assertEqual(move_text_regex().match(moves).groups(), ("in-progress", "done", None))
        self.assertEqual(move_text_regex().match("open -> cancelled the owner changed course").groups(),
                         ("open", "cancelled", "the owner changed course"))
        self.assertIsNone(move_text_regex().match("open to done"))

    # ---- malformed and foreign comments ------------------------------------------------------------

    def test_every_malformed_comment_of_the_fixture_gets_the_outcome_it_names(self):
        for case in self.fixture["invalid"]["comments"]:
            with self.subTest(name=case["name"]):
                self.assertEqual(classify(case["comment"]["body"]), case["outcome"])

    def test_the_fixture_covers_each_malformed_case_the_requirement_names(self):
        names = " | ".join(case["name"] for case in self.fixture["invalid"]["comments"])

        for wanted in ("wrong time", "missing agent", "unknown kind", "not a guild comment", "agent with a space",
                       "agent with a slash", "cancelled with an empty reason", "501 characters"):
            with self.subTest(wanted=wanted):
                self.assertIn(wanted, names)

    def test_a_refused_reason_case_of_the_fixture_is_refused_for_its_reason_and_not_for_its_shape(self):
        for case in self.fixture["invalid"]["comments"]:
            if not case.get("reasonRule"):
                continue
            with self.subTest(name=case["name"]):
                self.assertIsNotNone(parse_first_line(case["comment"]["body"]), "the line itself is well formed")
                self.assertEqual(classify(case["comment"]["body"]), "refused")

    def test_the_boundary_comments_of_the_fixture_are_accepted(self):
        for case in self.fixture["invalid"]["comment_boundaries"]:
            with self.subTest(name=case["name"]):
                self.assertEqual(case["outcome"], "accepted")
                self.assertEqual(classify(case["comment"]["body"]), "accepted")

    def test_a_reason_of_1_or_500_characters_is_accepted_and_of_0_or_501_is_refused(self):
        for kind in REASON_KINDS:
            for length, outcome in ((0, "refused"), (1, "accepted"), (500, "accepted"), (501, "refused")):
                with self.subTest(kind=kind, length=length):
                    self.assertEqual(classify(comment_with_reason(kind, "r" * length)), outcome)

    def test_the_length_of_a_reason_counts_after_trimming(self):
        self.assertEqual(classify(comment_with_reason("cancelled", "  " + "r" * 500 + "   ")), "accepted")
        self.assertEqual(classify(comment_with_reason("closed", "   ")), "refused")

    def test_the_reason_rule_holds_only_for_cancelled_and_closed(self):
        self.assertEqual(classify("guild:claim developer 2026-12-10T09:00:00Z"), "accepted")
        self.assertEqual(classify("guild:release developer 2026-12-10T09:00:00Z"), "accepted")

    def test_a_time_that_is_not_utc_with_a_z_is_refused(self):
        for time in ("2026-12-10T09:00:00", "2026-12-10T09:00:00+00:00", "2026-12-10T09:00:00z",
                     "2026-12-10T09:00Z", "2026-12-10 09:00:00Z", "2026-12-10T09:00:00.000Z", "2026-12-10"):
            with self.subTest(time=time):
                self.assertEqual(classify("guild:claim developer %s" % time), "refused")

    def test_an_agent_must_be_one_word_of_lowercase_letters_digits_and_hyphens(self):
        for agent in ("dev eloper", "dev/eloper", "Developer", "dev_eloper", "dev.eloper", ""):
            with self.subTest(agent=agent):
                self.assertEqual(classify("guild:claim %s 2026-12-10T09:00:00Z" % agent), "refused")
        for agent in ("developer-svelte", "test-writer", "a1", "x"):
            with self.subTest(agent=agent):
                self.assertEqual(classify("guild:claim %s 2026-12-10T09:00:00Z" % agent), "accepted")

    def test_an_unknown_kind_is_ignored_and_a_kind_with_a_capital_too(self):
        for kind in ("nap", "Claim", "fact:other", "fact:", "claims", ""):
            with self.subTest(kind=kind):
                self.assertEqual(classify("guild:%s developer 2026-12-10T09:00:00Z" % kind), "ignored")

    def test_the_page_says_an_unknown_kind_is_ignored_by_readers_and_a_known_kind_with_a_bad_shape_is_reported(self):
        text = section(guard.read_page(), "1.6")
        bullets = [part for part in re.split(r"\n(?=- )", text)
                   if part.startswith("- A comment whose first token is `guild:")]

        self.assertEqual(len(bullets), 2)
        unknown, known = " ".join(bullets[0].split()), " ".join(bullets[1].split())
        self.assertIn("kind that the table below does not name", unknown)
        self.assertIn("ignored by readers", unknown)
        self.assertIn("not a breach", unknown)
        self.assertIn("reported with its row and never guessed", known)
        self.assertIn("comment-grammar", known)

    def test_a_comment_that_does_not_start_with_guild_is_ignored_and_never_an_error(self):
        for body in ("Looks good to me.", "", "   ", "Guild:claim developer 2026-12-10T09:00:00Z",
                     "see guild:claim developer 2026-12-10T09:00:00Z", "guild claim developer 2026-12-10T09:00:00Z"):
            with self.subTest(body=body):
                self.assertEqual(classify(body), "ignored")

    def test_only_the_first_line_is_read(self):
        valid_then_junk = "guild:log developer 2026-12-10T09:00:00Z summary | with a pipe and `ticks`\nnot parsed: guild:nap x"
        junk_then_valid = "guild:nap developer 2026-12-10T09:00:00Z x\nguild:claim developer 2026-12-10T09:00:00Z"
        bad_shape_then_valid = ("guild:claim Developer 2026-12-10T09:00:00Z x\n"
                                "guild:claim developer 2026-12-10T09:00:00Z")

        self.assertEqual(parse_first_line(valid_then_junk),
                         ("log", "developer", "2026-12-10T09:00:00Z", "summary | with a pipe and `ticks`"))
        self.assertEqual(classify(junk_then_valid), "ignored")
        self.assertEqual(classify(bad_shape_then_valid), "refused")

    def test_an_empty_text_is_allowed_and_a_trailing_space_gives_an_empty_text(self):
        self.assertEqual(parse_first_line("guild:claim developer 2026-12-10T09:00:00Z"),
                         ("claim", "developer", "2026-12-10T09:00:00Z", ""))
        self.assertEqual(parse_first_line("guild:claim developer 2026-12-10T09:00:00Z "),
                         ("claim", "developer", "2026-12-10T09:00:00Z", ""))

    def test_a_fact_kind_is_read_with_its_second_colon(self):
        parsed = parse_first_line("guild:fact:shift-end orchestrator 2026-12-11T01:30:00Z stop reason: done")

        self.assertEqual(parsed, ("fact:shift-end", "orchestrator", "2026-12-11T01:30:00Z", "stop reason: done"))


class NewestCommentTest(guard.GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.cases = {case["name"]: case for case in load_fixture()["ordering"]}

    def test_every_ordering_case_of_the_fixture_picks_the_newest_id_it_names(self):
        for name, case in self.cases.items():
            with self.subTest(case=name):
                self.assertEqual(newest_of_kind(case["comments"], case["kind"])["id"], case["newest_id"])

    def test_with_equal_created_times_the_larger_id_is_newer(self):
        case = self.cases["equal createdAt: the larger id is newer"]

        self.assertEqual(case["comments"][0]["createdAt"], case["comments"][1]["createdAt"])
        self.assertEqual(newest_of_kind(case["comments"], "log")["id"], case["comments"][1]["id"])

    def test_the_order_does_not_depend_on_the_order_the_comments_are_listed_in(self):
        case = self.cases["equal createdAt: the larger id is newer"]

        self.assertEqual(newest_of_kind(list(reversed(case["comments"])), "log")["id"], case["newest_id"])

    def test_the_written_time_is_never_used_to_order_comments(self):
        case = self.cases["the written time is not used: clock skew"]

        by_rule = newest_of_kind(case["comments"], "log")
        by_written_time = newest_by_written_time(case["comments"], "log")
        self.assertNotEqual(by_rule["id"], by_written_time["id"], "the case must make the two rules disagree")
        self.assertEqual(by_rule["id"], case["newest_id"])

    def test_ids_are_compared_as_plain_text(self):
        comments = [
            {"id": "c-9", "createdAt": "2026-12-10T09:00:00.000Z", "body": "guild:claim a 2026-12-10T09:00:00Z"},
            {"id": "c-10", "createdAt": "2026-12-10T09:00:00.000Z", "body": "guild:claim a 2026-12-10T09:00:00Z"},
        ]

        self.assertEqual(newest_of_kind(comments, "claim")["id"], "c-9")

    def test_only_comments_of_the_kind_are_considered(self):
        case = self.cases["newest of its kind among other kinds"]

        self.assertEqual(newest_of_kind(case["comments"], "fact:last-checkin")["id"], case["newest_id"])
        self.assertEqual(newest_of_kind(case["comments"], "fact:shift-end")["id"], case["comments"][1]["id"])

    def test_the_newest_last_checkin_and_shift_end_of_an_initiative_are_found_the_same_way(self):
        case = self.cases["newest of its kind among other kinds"]

        newest = {kind: newest_of_kind(case["comments"], kind) for kind in ("fact:last-checkin", "fact:shift-end")}

        self.assertEqual(newest["fact:last-checkin"]["createdAt"], "2026-12-10T08:00:00.000Z")
        self.assertEqual(newest["fact:shift-end"]["createdAt"], "2026-12-11T08:00:00.000Z")

    def test_a_comment_that_is_not_a_guild_comment_is_never_the_newest(self):
        comments = [
            {"id": "a", "createdAt": "2026-12-10T09:00:00.000Z", "body": "guild:log dev 2026-12-10T09:00:00Z one"},
            {"id": "b", "createdAt": "2026-12-10T10:00:00.000Z", "body": "a person wrote this later"},
        ]

        self.assertEqual(newest_of_kind(comments, "log")["id"], "a")

    def test_no_comment_of_the_kind_gives_none(self):
        self.assertIsNone(newest_of_kind([], "log"))


class TitleGrammarTest(guard.GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.fixture = load_fixture()

    def test_every_valid_document_title_parses_to_kind_keywords_and_title(self):
        for document in self.fixture["documents"]:
            with self.subTest(id=document["id"]):
                self.assertEqual(parse_title(document["title"]), document["expect"])

    def test_the_fixture_has_a_valid_title_for_each_of_the_six_kinds(self):
        kinds = {document["expect"]["kind"] for document in self.fixture["documents"]}

        self.assertEqual(kinds, {"business", "technical", "decision", "research", "runbook", "reference"})

    def test_the_example_title_of_the_page_parses(self):
        self.assertEqual(parse_title("[decision][auth, sessions] Session store"),
                         {"kind": "decision", "keywords": ["auth", "sessions"], "title": "Session store"})

    def test_the_title_in_the_documented_comment_example_is_a_valid_title(self):
        example = next(line for line in page_examples() if line.startswith("guild:documented "))
        text = parse_first_line(example)[3]

        self.assertIsNotNone(parse_title(text))

    def test_every_bad_title_of_the_fixture_is_refused(self):
        for case in self.fixture["invalid"]["titles"]:
            with self.subTest(name=case["name"]):
                self.assertIsNone(parse_title(case["title"]))

    def test_the_fixture_covers_each_bad_title_the_requirement_names(self):
        names = " | ".join(case["name"] for case in self.fixture["invalid"]["titles"])

        for wanted in ("unknown kind", "no keyword", "uppercase keyword", "missing closing bracket"):
            with self.subTest(wanted=wanted):
                self.assertIn(wanted, names)

    def test_more_bad_titles_are_refused(self):
        for title in ("[Decision][auth] x", "[decision][auth_sessions] x", "[decision][auth, ] x",
                      "[decision][, auth] x", "[decision][auth,  sessions] x", "[decision][auth]x",
                      "[decision][auth]  x", "[decision] [auth] x", "", "Session store"):
            with self.subTest(title=title):
                self.assertIsNone(parse_title(title))

    def test_digits_and_hyphens_are_allowed_in_a_keyword_and_the_title_is_free_text(self):
        self.assertEqual(parse_title("[research][mcp-2, oauth2] Why: a | b, `c` [d]"),
                         {"kind": "research", "keywords": ["mcp-2", "oauth2"], "title": "Why: a | b, `c` [d]"})

    def test_the_kinds_of_the_title_expression_are_the_six_kinds_of_the_page(self):
        alternation = re.match(r"\^\\\[\(([^)]*)\)", title_regex().pattern).group(1)

        self.assertEqual(alternation.split("|"),
                         ["business", "technical", "decision", "research", "runbook", "reference"])


class SupersedeMarkTest(guard.GuardedTestCase):
    def setUp(self):
        super().setUp()
        self.documents = load_fixture()["documents"]

    def marks(self, document):
        return supersede_regex().findall(document["content"])

    def test_the_marks_of_the_fixture_are_found_with_the_page_expression(self):
        found = {document["id"]: self.marks(document) for document in self.documents if self.marks(document)}

        self.assertEqual(sorted(found), ["d0c00003-0000-4000-8000-000000000003", "d0c00004-0000-4000-8000-000000000004"])

    def test_the_new_document_names_the_old_one_and_the_old_one_names_the_new_one(self):
        old = next(d for d in self.documents if d["id"].endswith("0003"))
        new = next(d for d in self.documents if d["id"].endswith("0004"))

        self.assertEqual(self.marks(new), [("Supersedes", old["url"])])
        self.assertEqual(self.marks(old), [("Superseded by", new["url"])])

    def test_a_document_with_no_mark_has_none(self):
        plain = next(d for d in self.documents if d["id"].endswith("0001"))

        self.assertEqual(self.marks(plain), [])

    def test_the_mark_is_found_only_on_a_line_of_its_own_with_an_https_address(self):
        for content in ("see Supersedes: https://linear.app/x/doc-1", "Supersedes: http://linear.app/x/doc-1",
                        "Supersedes: https://linear.app/x/doc-1 trailing", "supersedes: https://linear.app/x/doc-1",
                        "Supersedes:https://linear.app/x/doc-1"):
            with self.subTest(content=content):
                self.assertEqual(supersede_regex().findall(content), [])

    def test_the_mark_is_found_on_any_line_of_the_text_only_with_the_multi_line_flag(self):
        content = "First line.\nSupersedes: https://linear.app/x/doc-1\nLast line."

        self.assertEqual(supersede_regex().findall(content), [("Supersedes", "https://linear.app/x/doc-1")])
        self.assertEqual(re.findall(supersede_regex().pattern, content), [])


if __name__ == "__main__":
    unittest.main()
