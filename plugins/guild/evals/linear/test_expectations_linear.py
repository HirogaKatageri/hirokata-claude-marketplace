"""Consistency test of `docs/expectations-linear.md` against the board script `linear_board.py`
(REQ-108 criteria 1 to 7 and its edge cases).

The page `docs/expectations-linear.md` is the written contract of the Linear board. The script prints the
breaches. This test fails the day the two disagree: a breach name that is only in the page or only in the
script, a breach under the wrong id, a breach that no case can fire, a `Rows:` key that is not a key of the
script's input, or a coverage table that no longer lists exactly the ids of `docs/expectations.md`.

Where each side comes from
    The page      read as text and parsed by the rules of its section 4, "How this page is read by the
                  tests" (`parse_page`): headings `### <id> - <title>`, one bullet for each breach, the
                  coverage table under `## Coverage of docs/expectations.md`.
    The script    its documented constant `BREACHES` (and `NOT_CHECKED`, `CHECKS`), read from the module that
                  `linear_board_cases.load_script()` imports by path, cross-checked with the output of
                  `python3 -I linear_board.py --list-breaches`. The source text of the script is never read.
    The cases     the one-fault table `CASES` of `test_linear_board_breaches.py` (one board change for each
                  breach name) and the clean sample fixture. A documented name with no case fails loudly.
    The input     the top-level keys of the sample fixture `linear-board-sample.json`, the contract file of
                  the script input (`linear.md` 1.8).

The parsing and the comparisons are small functions that take TEXT, so the negative cases below feed them a
changed copy held in memory. The real page and the real `expectations.md` are only read, never written.
Nothing here calls Linear, Orca or an MCP tool.
"""
import json
import os
import re
import unittest

import linear_board_cases as cases
import linear_test_guard as guard
import test_linear_board_breaches as breach_cases

SCRIPT = cases.load_script()

# `EXPECTATIONS_LINEAR_TEST_PAGE` points at a scratch copy of the page, for the mutation check: edit the
# copy and see a real failure. The negative cases always read the real page, so they stay green then.
REAL_PAGE_PATH = os.path.join(guard.PLUGIN, "docs", "expectations-linear.md")
PAGE_PATH = os.environ.get("EXPECTATIONS_LINEAR_TEST_PAGE") or REAL_PAGE_PATH
EXPECTATIONS_PATH = os.environ.get("EXPECTATIONS_LINEAR_TEST_EXPECTATIONS") or cases.EXPECTATIONS

COVERAGE_HEADING = "## Coverage of docs/expectations.md"
COVERAGE_VALUES = ("helper script", "skill (file or git)", "not checked")
COVERAGE_HEADER = ["id", "on Linear", "reason"]

# An id that `expectations.md` names in its text but gives no heading: the clean-tree check of a shift.
# The page lists it in the coverage table, so the test adds it to the headings of sections 3 to 7, and
# `ids_of_expectations` checks that `expectations.md` still names it.
EXTRA_IDS = ("S.clean-tree",)

HEADING = re.compile(r"^### (\S+) - (\S.*)$")
BULLET_START = re.compile(r"^- `([^`]+)` \(level:")
BULLET = re.compile(
    r"^- `(?P<name>[^`]+)` \(level: (?P<level>breach|warning)\) — Means: (?P<means>\S.*?) "
    r"Closes: (?P<closes>\S.*?) Rows: (?P<rows>`[a-z_]+`(?:, `[a-z_]+`)*)$")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


# ---- the page side ----------------------------------------------------------------------------------

def parse_page(text):
    """Read the page by the rules of its section 4. Returns a dict:
        headings   [(id, title, line number)]           every `### ` line, in order
        bad_headings  [line]                            a `### ` line that is not `### <id> - <title>`
        breaches   [{name, id, level, rows, means, closes, line}]   id is the heading above the bullet
        bad_bullets   [line]                            a line that starts like a breach bullet but is not whole
        coverage   [(id, on_linear, reason)]            the rows of the table under the coverage heading
        coverage_problems [text]                        a table that is not the one table of three columns
    """
    headings, bad_headings, breaches, bad_bullets = [], [], [], []
    current = None
    for number, line in enumerate(text.split("\n"), 1):
        if line.startswith("### "):
            match = HEADING.match(line)
            if match:
                current = match.group(1)
                headings.append((match.group(1), match.group(2), number))
            else:
                bad_headings.append(line)
                current = None
        elif line.startswith("## "):
            current = None
        elif BULLET_START.match(line):
            match = BULLET.match(line)
            if not match:
                bad_bullets.append(line)
                continue
            breaches.append({"name": match.group("name"), "id": current, "level": match.group("level"),
                             "rows": re.findall(r"`([a-z_]+)`", match.group("rows")),
                             "means": match.group("means"), "closes": match.group("closes"), "line": number})
    coverage, problems = parse_coverage(text)
    return {"headings": headings, "bad_headings": bad_headings, "breaches": breaches,
            "bad_bullets": bad_bullets, "coverage": coverage, "coverage_problems": problems}


def coverage_section(text):
    """The lines under the coverage heading, up to the next `## ` heading. None when the heading is absent."""
    lines = text.split("\n")
    if COVERAGE_HEADING not in lines:
        return None
    start = lines.index(COVERAGE_HEADING) + 1
    end = next((i for i in range(start, len(lines)) if lines[i].startswith("## ")), len(lines))
    return lines[start:end]


def parse_coverage(text):
    """(rows, problems): the rows of the one table of the coverage section, as (id, on Linear, reason)."""
    section = coverage_section(text)
    if section is None:
        return [], ["the heading %r is missing" % COVERAGE_HEADING]
    table = [line for line in section if line.startswith("|")]
    # Every table line is one table only when the lines run together.
    first = next((i for i, line in enumerate(section) if line.startswith("|")), None)
    if first is None:
        return [], ["there is no table under the heading %r" % COVERAGE_HEADING]
    block = []
    for line in section[first:]:
        if not line.startswith("|"):
            break
        block.append(line)
    problems = []
    if len(block) != len(table):
        problems.append("more than one table under the heading %r" % COVERAGE_HEADING)
    cells = [[cell.strip() for cell in line.strip().strip("|").split("|")] for line in block]
    if not cells or cells[0] != COVERAGE_HEADER:
        problems.append("the table header is %r, not %r" % (cells[0] if cells else None, COVERAGE_HEADER))
    if len(cells) < 2 or not all(re.fullmatch(r"-+", cell) for cell in cells[1]):
        problems.append("the table has no separator line under its header")
    rows = []
    for row in cells[2:]:
        if len(row) != 3:
            problems.append("a table row does not have three columns: %r" % row)
        else:
            rows.append(tuple(row))
    return rows, problems


# ---- the script side ----------------------------------------------------------------------------------

def script_breaches():
    """The documented constant of the script as a list of (id, name) in its own order."""
    return [(entry["id"], entry["breach"]) for entry in SCRIPT.BREACHES]


def input_keys():
    """The keys of the input of the script: the top-level keys of the sample fixture."""
    return list(cases.read_sample().keys())


# ---- the comparisons (they take text or parsed data, so a negative case can feed a changed copy) -----

def compare_names(page, script):
    """Messages for every difference between the breach names of the page and the script list
    `script` = [(id, name)]. Empty when they agree, each name is there once and under the same id."""
    messages = []
    in_page = [item["name"] for item in page["breaches"]]
    in_script = [name for _id, name in script]
    only_page = sorted(set(in_page) - set(in_script))
    only_script = sorted(set(in_script) - set(in_page))
    if only_page:
        messages.append("only in document: " + ", ".join(only_page))
    if only_script:
        messages.append("only in script: " + ", ".join(only_script))
    repeated = sorted({name for name in in_page if in_page.count(name) > 1})
    if repeated:
        messages.append("more than once in the document: " + ", ".join(repeated))
    script_id = {name: check_id for check_id, name in script}
    for item in page["breaches"]:
        wanted = script_id.get(item["name"])
        if wanted is not None and item["id"] != wanted:
            messages.append("id of %s: the document has %s, the script has %s"
                            % (item["name"], item["id"], wanted))
    return messages


def compare_headings(page, checked_ids):
    """Messages for a heading that is not an assertion of the script, an id twice, or an assertion
    with no breach under it. `checked_ids` are the ids the script checks (its CHECKS)."""
    messages = []
    ids = [identifier for identifier, _title, _line in page["headings"]]
    for line in page["bad_headings"]:
        messages.append("heading not of the form '### <id> - <title>': %r" % line)
    twice = sorted({identifier for identifier in ids if ids.count(identifier) > 1})
    if twice:
        messages.append("heading twice: " + ", ".join(twice))
    only_page = sorted(set(ids) - set(checked_ids))
    only_script = sorted(set(checked_ids) - set(ids))
    if only_page:
        messages.append("heading of an id the script does not check: " + ", ".join(only_page))
    if only_script:
        messages.append("id the script checks has no heading: " + ", ".join(only_script))
    used = {item["id"] for item in page["breaches"]}
    empty = sorted(set(ids) - used)
    if empty:
        messages.append("heading with no breach under it: " + ", ".join(empty))
    nowhere = sorted({item["name"] for item in page["breaches"] if item["id"] is None})
    if nowhere:
        messages.append("breach before any heading: " + ", ".join(nowhere))
    return messages


def compare_format(page):
    """Messages for a bullet that is not whole, a level that is not `breach`, or a duplicated Rows key."""
    messages = ["bullet not of the form of section 4 rule 2: %r" % line for line in page["bad_bullets"]]
    for item in page["breaches"]:
        if item["level"] != "breach":
            messages.append("%s has level %s, and the script prints only breaches" % (item["name"], item["level"]))
        if len(set(item["rows"])) != len(item["rows"]):
            messages.append("%s names a Rows key twice" % item["name"])
    return messages


def compare_rows(page, allowed):
    """Messages for a `Rows:` key that is not a key of the input of the script."""
    messages = []
    for item in page["breaches"]:
        unknown = [key for key in item["rows"] if key not in allowed]
        if unknown:
            messages.append("%s names Rows %s, which are not input keys (%s)"
                            % (item["name"], ", ".join(unknown), ", ".join(allowed)))
    return messages


def expectation_ids(text):
    """The ids of the assertions of sections 3 to 7 of `expectations.md`: the `### <id> — <title>`
    headings between the section 3 heading and the section 8 heading, in order."""
    lines = text.split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith("## 3. "))
    end = next(i for i, line in enumerate(lines) if line.startswith("## 8. "))
    ids = []
    for line in lines[start:end]:
        match = re.match(r"^### (\S+) — ", line)
        if match:
            ids.append(match.group(1))
    return ids


def compare_coverage(page, expected_ids):
    """Messages for the coverage table against the ids of `expectations.md`: a missing id, an extra id,
    an id twice, a second column that is not one of the three words, an empty reason."""
    messages = list(page["coverage_problems"])
    listed = [row[0] for row in page["coverage"]]
    missing = [identifier for identifier in expected_ids if identifier not in listed]
    extra = [identifier for identifier in listed if identifier not in expected_ids]
    twice = sorted({identifier for identifier in listed if listed.count(identifier) > 1})
    if missing:
        messages.append("missing from the coverage table: " + ", ".join(missing))
    if extra:
        messages.append("in the coverage table but not an id of expectations.md: " + ", ".join(extra))
    if twice:
        messages.append("twice in the coverage table: " + ", ".join(twice))
    for identifier, value, reason in page["coverage"]:
        if value not in COVERAGE_VALUES:
            messages.append("%s: the second column is %r, not one of %s" % (identifier, value, COVERAGE_VALUES))
        if not reason:
            messages.append("%s: the reason column is empty" % identifier)
    return messages


def mentioned(text, identifier):
    """True when the page names an id: in backticks, or as the first cell of a table row."""
    return ("`%s`" % identifier) in text or re.search(r"^\| %s \|" % re.escape(identifier), text, re.MULTILINE) is not None


def compare_not_checked(text, not_checked):
    """Messages for an id of the script's `not_checked` list that the page does not name."""
    absent = [entry["id"] for entry in not_checked if not mentioned(text, entry["id"])]
    return ["the page does not name the not-checked id: " + ", ".join(absent)] if absent else []


# ---- helpers of the tests ---------------------------------------------------------------------------

def remove_bullet(text, name):
    kept = [line for line in text.split("\n") if not line.startswith("- `%s` (level:" % name)]
    assert len(kept) == len(text.split("\n")) - 1, "no single bullet of %s" % name
    return "\n".join(kept)


def add_bullet_after_heading(text, heading_id, name, rows="`projects`"):
    lines = text.split("\n")
    index = next(i for i, line in enumerate(lines) if line.startswith("### %s - " % heading_id))
    bullet = "- `%s` (level: breach) — Means: A made up breach. Closes: nothing. Rows: %s" % (name, rows)
    lines.insert(index + 3, bullet)
    return "\n".join(lines)


def drop_coverage_row(text, identifier):
    lines = text.split("\n")
    kept = [line for line in lines if not line.startswith("| %s |" % identifier)]
    assert len(kept) == len(lines) - 1, "no single coverage row for %s" % identifier
    return "\n".join(kept)


class ExpectationsLinearCase(guard.GuardedTestCase):
    """Reads the real page once for each test. The page is only read."""

    page_path = PAGE_PATH

    def setUp(self):
        super().setUp()
        self.text = read(self.page_path)
        self.page = parse_page(self.text)
        self.expectations = read(EXPECTATIONS_PATH)
        self.checked_ids = [check_id for check_id, _check in SCRIPT.CHECKS]

    def expected_coverage_ids(self):
        return expectation_ids(self.expectations) + list(EXTRA_IDS)


# ---- criteria 1 and 2: the names ---------------------------------------------------------------------

class TestNamesMatch(ExpectationsLinearCase):
    def test_names_match(self):
        self.assertEqual([], compare_names(self.page, script_breaches()))

    def test_every_name_of_the_script_is_on_the_page_and_the_counts_agree(self):
        self.assertEqual(len(SCRIPT.BREACHES), len(self.page["breaches"]))
        self.assertEqual(77, len(self.page["breaches"]))

    def test_the_page_agrees_with_the_printed_breach_list_of_the_script(self):
        code, out, err = cases.run(None, "--list-breaches")
        self.assertEqual((0, ""), (code, err))
        printed = json.loads(out)
        printed_pairs = [(entry["id"], entry["breach"]) for entry in printed["breaches"]]
        self.assertEqual(sorted(script_breaches()), sorted(printed_pairs), "the constant and the printed list")
        self.assertEqual([], compare_names(self.page, printed_pairs))
        self.assertEqual([], compare_not_checked(self.text, printed["not_checked"]))

    def test_headings_are_the_checked_ids_of_the_script_and_each_has_a_breach(self):
        self.assertEqual([], compare_headings(self.page, self.checked_ids))

    def test_the_headings_come_in_the_order_of_the_script_checks(self):
        self.assertEqual(self.checked_ids, [identifier for identifier, _t, _n in self.page["headings"]])

    def test_every_bullet_is_whole_and_every_level_is_breach(self):
        self.assertEqual([], compare_format(self.page))

    def test_every_breach_of_the_page_has_means_and_closes_text(self):
        for item in self.page["breaches"]:
            with self.subTest(breach=item["name"]):
                self.assertTrue(item["means"].strip())
                self.assertTrue(item["closes"].strip())

    def test_the_means_text_of_a_linear_only_breach_says_so_and_only_those(self):
        by_name = {entry["breach"]: entry for entry in SCRIPT.BREACHES}
        for item in self.page["breaches"]:
            with self.subTest(breach=item["name"]):
                if item["name"] not in by_name:
                    self.fail("only in document: " + item["name"])
                linear_only = item["means"].startswith("Linear only.")
                self.assertEqual(by_name[item["name"]]["same_as"] == "", linear_only,
                                 "Linear only. goes with an empty same_as of the script")

    def test_the_page_names_every_check_that_the_script_cannot_make(self):
        self.assertEqual([], compare_not_checked(self.text, SCRIPT.NOT_CHECKED))


# ---- criterion 3: each documented breach fires ----------------------------------------------------------

class TestEachBreachFires(ExpectationsLinearCase):
    def cases_by_name(self):
        table = {}
        for check_id, name, row, change, _implied in breach_cases.CASES:
            table.setdefault(name, []).append((check_id, row, change))
        return table

    def test_every_documented_name_has_a_one_fault_case(self):
        table = self.cases_by_name()
        missing = [item["name"] for item in self.page["breaches"] if item["name"] not in table]
        self.assertEqual([], missing, "no one-fault case in test_linear_board_breaches.CASES for: "
                         + ", ".join(missing))

    def test_each_breach_fires(self):
        table = self.cases_by_name()
        for item in self.page["breaches"]:
            name = item["name"]
            with self.subTest(breach=name):
                self.assertTrue(name in table, "no one-fault case for the documented breach " + name)
                check_id, row, change = table[name][0]
                self.assertEqual(item["id"], check_id, "the case and the page file %s under different ids" % name)
                board = cases.clean_board()
                change(board)
                code, out, err = cases.run(board)
                self.assertEqual(0, code, err)
                result = json.loads(out)
                fired = {(group, line["breach"], line["row"])
                         for group, lines in result["breaches"].items() for line in lines}
                self.assertIn((item["id"], name, row), fired)
                self.assertFalse(result["ok"])

    def test_clean_board(self):
        code, out, err = cases.run(cases.clean_board())
        self.assertEqual(0, code, err)
        result = json.loads(out)
        self.assertTrue(result["ok"])
        for group, lines in result["breaches"].items():
            self.assertEqual([], lines, group)
        documented = {item["name"] for item in self.page["breaches"]}
        printed = {line["breach"] for lines in result["breaches"].values() for line in lines}
        self.assertEqual(set(), printed & documented)


# ---- criterion 4: the Rows keys exist ------------------------------------------------------------------

class TestRowSets(ExpectationsLinearCase):
    def test_row_sets_exist(self):
        self.assertEqual([], compare_rows(self.page, input_keys()))

    def test_every_breach_names_at_least_one_rows_key(self):
        for item in self.page["breaches"]:
            with self.subTest(breach=item["name"]):
                self.assertTrue(item["rows"])

    def test_the_input_keys_are_the_documented_five_plus_the_header_fields(self):
        keys = input_keys()
        for key in ("initiatives", "projects", "issues", "documents", "team"):
            self.assertIn(key, keys)

    def test_the_rows_keys_the_page_uses_are_among_the_five_row_sets(self):
        used = {key for item in self.page["breaches"] for key in item["rows"]}
        self.assertTrue(used <= {"initiatives", "projects", "issues", "documents", "team"}, used)


# ---- criterion 5: the coverage table ---------------------------------------------------------------------

class TestCoverageTable(ExpectationsLinearCase):
    def test_the_expectations_reader_finds_the_assertions_of_sections_3_to_7(self):
        ids = expectation_ids(self.expectations)
        self.assertEqual(["G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8", "G9", "G10", "G11"], ids[:11])
        self.assertEqual(["C1.a", "C1.b", "C2.a", "C3.a", "C3.b", "C3.c", "C3.d", "C4", "C5.a", "C5.b", "C6"],
                         ids[11:22])
        self.assertEqual(["S1", "S2", "S3", "S4", "S5", "S6", "B1", "B2", "D1", "D2"], ids[22:])
        self.assertEqual(len(ids), len(set(ids)))

    def test_the_extra_ids_are_still_named_by_expectations_md(self):
        for identifier in EXTRA_IDS:
            self.assertIn(identifier, self.expectations)

    def test_coverage_table(self):
        self.assertEqual([], compare_coverage(self.page, self.expected_coverage_ids()))

    def test_the_second_column_is_one_of_the_three_words_and_all_three_are_used(self):
        used = {row[1] for row in self.page["coverage"]}
        self.assertEqual(set(COVERAGE_VALUES), used)

    def test_an_id_the_script_checks_is_covered_as_helper_script(self):
        values = {row[0]: row[1] for row in self.page["coverage"]}
        for identifier in self.checked_ids:
            with self.subTest(id=identifier):
                self.assertEqual("helper script", values.get(identifier))

    def test_an_id_the_script_lists_as_not_checked_is_not_covered_as_helper_script(self):
        values = {row[0]: row[1] for row in self.page["coverage"]}
        for entry in SCRIPT.NOT_CHECKED:
            if entry["id"] in values and entry["id"] not in self.checked_ids:
                self.assertNotEqual("helper script", values[entry["id"]], entry["id"])


# ---- criterion 6: the negative cases -----------------------------------------------------------------

class TestNegativeCases(ExpectationsLinearCase):
    """Each case changes a copy of the text in memory and shows the comparison reports the difference."""

    page_path = REAL_PAGE_PATH

    def messages_for(self, changed):
        page = parse_page(changed)
        return (compare_names(page, script_breaches()) + compare_headings(page, self.checked_ids)
                + compare_format(page) + compare_rows(page, input_keys())
                + compare_coverage(page, self.expected_coverage_ids()))

    def test_the_real_page_gives_no_message(self):
        self.assertEqual([], self.messages_for(self.text))

    def test_a_removed_breach_bullet_is_reported_as_only_in_script(self):
        messages = compare_names(parse_page(remove_bullet(self.text, "duplicate-id")), script_breaches())
        self.assertEqual(["only in script: duplicate-id"], messages)

    def test_a_made_up_breach_is_reported_as_only_in_document(self):
        changed = add_bullet_after_heading(self.text, "G1", "made-up-breach")
        self.assertEqual(["only in document: made-up-breach"],
                         compare_names(parse_page(changed), script_breaches()))

    def test_a_renamed_breach_is_reported_on_both_sides(self):
        changed = self.text.replace("- `duplicate-id` (level:", "- `duplicate-ident` (level:")
        messages = compare_names(parse_page(changed), script_breaches())
        self.assertEqual(["only in document: duplicate-ident", "only in script: duplicate-id"], messages)

    def test_a_breach_twice_is_reported(self):
        changed = add_bullet_after_heading(self.text, "G1", "duplicate-id", "`issues`")
        self.assertEqual(["more than once in the document: duplicate-id"],
                         compare_names(parse_page(changed), script_breaches()))

    def test_a_breach_under_the_wrong_id_is_reported_with_both_ids(self):
        lines = self.text.split("\n")
        bullet = next(line for line in lines if line.startswith("- `duplicate-id` (level:"))
        lines.remove(bullet)
        heading = next(i for i, line in enumerate(lines) if line.startswith("### G2 - "))
        lines.insert(heading + 3, bullet)
        self.assertEqual(["id of duplicate-id: the document has G2, the script has G1"],
                         compare_names(parse_page("\n".join(lines)), script_breaches()))

    def test_a_dropped_coverage_row_is_reported(self):
        changed = drop_coverage_row(self.text, "G3")
        self.assertEqual(["missing from the coverage table: G3"],
                         compare_coverage(parse_page(changed), self.expected_coverage_ids()))

    def test_an_extra_coverage_row_is_reported(self):
        changed = self.text.replace("| G3 | helper script |", "| G99 | helper script | made up |\n| G3 | helper script |")
        self.assertEqual(["in the coverage table but not an id of expectations.md: G99"],
                         compare_coverage(parse_page(changed), self.expected_coverage_ids()))

    def test_a_coverage_row_twice_is_reported(self):
        row = next(line for line in self.text.split("\n") if line.startswith("| G3 |"))
        changed = self.text.replace(row, row + "\n" + row)
        self.assertEqual(["twice in the coverage table: G3"],
                         compare_coverage(parse_page(changed), self.expected_coverage_ids()))

    def test_a_second_column_that_is_not_one_of_the_three_words_is_reported(self):
        changed = self.text.replace("| G3 | helper script |", "| G3 | by hand |")
        messages = compare_coverage(parse_page(changed), self.expected_coverage_ids())
        self.assertEqual(1, len(messages))
        self.assertIn("G3: the second column is 'by hand'", messages[0])

    def test_a_new_id_in_expectations_md_is_reported_until_the_table_lists_it(self):
        changed = self.expectations.replace("## 8. ", "### G12 — A new rule\n\nText.\n\n## 8. ", 1)
        self.assertIn("G12", expectation_ids(changed))
        self.assertEqual(["missing from the coverage table: G12"],
                         compare_coverage(self.page, expectation_ids(changed) + list(EXTRA_IDS)))

    def test_a_removed_id_in_expectations_md_is_reported_as_an_extra_row(self):
        changed = self.expectations.replace("### D2 — ", "#### D2 — ", 1)
        self.assertNotIn("D2", expectation_ids(changed))
        self.assertEqual(["in the coverage table but not an id of expectations.md: D2"],
                         compare_coverage(self.page, expectation_ids(changed) + list(EXTRA_IDS)))

    def test_an_id_outside_sections_3_to_7_is_not_read(self):
        changed = self.expectations + "\n### Z9 — After the release section\n"
        self.assertNotIn("Z9", expectation_ids(changed))

    def test_a_unknown_rows_key_is_reported(self):
        changed = self.text.replace("Rows: `documents`, `projects`\n", "Rows: `documents`, `teams`\n", 1)
        messages = compare_rows(parse_page(changed), input_keys())
        self.assertEqual(1, len(messages))
        self.assertIn("doc.project_id names Rows teams", messages[0])

    def test_a_bullet_that_lost_a_label_is_reported_as_not_whole(self):
        changed = self.text.replace(" Rows: `documents`, `projects`\n", "\n", 1)
        page = parse_page(changed)
        self.assertEqual(1, len(page["bad_bullets"]))
        self.assertEqual(1, len(compare_format(page)))
        self.assertIn("doc.project_id", compare_format(page)[0])

    def test_a_warning_level_is_reported(self):
        changed = self.text.replace("- `duplicate-id` (level: breach)", "- `duplicate-id` (level: warning)")
        self.assertEqual(["duplicate-id has level warning, and the script prints only breaches"],
                         compare_format(parse_page(changed)))

    def test_a_heading_that_is_not_in_the_form_is_reported(self):
        changed = self.text.replace("### G3 - Id format", "### G3 — Id format")
        messages = compare_headings(parse_page(changed), self.checked_ids)
        self.assertTrue(any("heading not of the form" in m for m in messages), messages)
        self.assertTrue(any("G3 has no heading" in m or "no heading: G3" in m for m in messages), messages)

    def test_a_heading_for_an_id_the_script_does_not_check_is_reported(self):
        changed = self.text.replace("### G3 - Id format", "### G13 - Id format")
        messages = compare_headings(parse_page(changed), self.checked_ids)
        self.assertIn("heading of an id the script does not check: G13", messages)
        self.assertIn("id the script checks has no heading: G3", messages)

    def test_a_missing_coverage_heading_is_reported(self):
        changed = self.text.replace(COVERAGE_HEADING, "## Coverage")
        self.assertEqual(["the heading %r is missing" % COVERAGE_HEADING],
                         compare_coverage(parse_page(changed), self.expected_coverage_ids())[:1])

    def test_a_second_table_under_the_coverage_heading_is_reported(self):
        changed = self.text.replace("\n## What the helper script cannot prove",
                                    "\n| a | b | c |\n|---|---|---|\n| 1 | 2 | 3 |\n\n## What the helper script cannot prove")
        # A second table after the first one, separated by a text line.
        changed = changed.replace("| D2 | skill (file or git) | file check, run by the skill from the project directory |\n",
                                  "| D2 | skill (file or git) | file check, run by the skill from the project directory |\n\nText.\n\n"
                                  "| x | y | z |\n|---|---|---|\n", 1)
        messages = compare_coverage(parse_page(changed), self.expected_coverage_ids())
        self.assertTrue(any("more than one table" in m for m in messages), messages)

    def test_a_not_checked_id_that_the_page_does_not_name_is_reported(self):
        changed = self.text.replace("`who-moved-a-status`", "`who-moved`")
        self.assertEqual(["the page does not name the not-checked id: who-moved-a-status"],
                         compare_not_checked(changed, SCRIPT.NOT_CHECKED))

    def test_a_script_name_missing_from_a_copy_of_the_script_list_is_reported(self):
        shorter = [pair for pair in script_breaches() if pair[1] != "plan-out-of-turn"]
        self.assertEqual(["only in document: plan-out-of-turn"], compare_names(self.page, shorter))

    def test_the_real_files_are_not_written_by_these_tests(self):
        before = (read(REAL_PAGE_PATH), read(EXPECTATIONS_PATH))
        self.messages_for(remove_bullet(self.text, "duplicate-id"))
        self.assertEqual(before, (read(REAL_PAGE_PATH), read(EXPECTATIONS_PATH)))


# ---- edge cases of the parser ---------------------------------------------------------------------------

class TestParser(unittest.TestCase):
    GOOD = ("### G1 - Referential health\n\nText.\n\n"
            "- `a.b` (level: breach) — Means: Something. Closes: do it. Rows: `projects`, `issues`\n")

    def test_a_good_bullet_is_read_with_its_id_level_and_rows(self):
        page = parse_page(self.GOOD)
        self.assertEqual([("G1", "Referential health", 1)], page["headings"])
        self.assertEqual([("a.b", "G1", "breach", ["projects", "issues"])],
                         [(b["name"], b["id"], b["level"], b["rows"]) for b in page["breaches"]])

    def test_a_dash_line_that_does_not_start_with_a_backticked_name_and_level_is_not_a_breach(self):
        page = parse_page(self.GOOD + "- Who moved a status (`who-moved-a-status`).\n- `x` is a word.\n")
        self.assertEqual(1, len(page["breaches"]))
        self.assertEqual([], page["bad_bullets"])

    def test_a_bullet_before_any_heading_has_no_id(self):
        page = parse_page("- `a` (level: breach) — Means: M. Closes: C. Rows: `projects`\n")
        self.assertIsNone(page["breaches"][0]["id"])
        self.assertEqual(["breach before any heading: a"], compare_headings(page, []))

    def test_a_heading_with_an_en_dash_or_a_missing_space_is_a_bad_heading(self):
        for line in ("### G1 – Title", "### G1- Title", "### G1 -Title", "### G1 -  "):
            with self.subTest(line=line):
                self.assertEqual([line], parse_page(line + "\n")["bad_headings"])

    def test_no_coverage_heading_gives_a_problem_and_no_rows(self):
        rows, problems = parse_coverage("# Page\n")
        self.assertEqual(([], 1), (rows, len(problems)))

    def test_a_table_with_a_wrong_header_or_row_width_is_a_problem(self):
        text = COVERAGE_HEADING + "\n\n| id | where | reason |\n|---|---|---|\n| G1 | helper script |\n"
        rows, problems = parse_coverage(text)
        self.assertEqual([], rows)
        self.assertEqual(2, len(problems))

    def test_the_section_ends_at_the_next_second_level_heading(self):
        text = (COVERAGE_HEADING + "\n\n| id | on Linear | reason |\n|---|---|---|\n| G1 | helper script | r |\n\n"
                "## Next\n\n| not | in | it |\n")
        rows, problems = parse_coverage(text)
        self.assertEqual([("G1", "helper script", "r")], rows)
        self.assertEqual([], problems)


if __name__ == "__main__":
    unittest.main()
