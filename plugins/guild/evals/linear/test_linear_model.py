"""Unit tests of the written model of `references/linear.md`: the Guild record examples (1.5), the status
and priority tables (0.5) and the label names (0.1 and 1.3).

The tests parse the page at test time (fenced blocks and Markdown tables), so the page and the tests
cannot drift apart. Nothing here runs `orca` or reaches the network (`linear_test_guard`).

REQ-100 criteria 5 and 8, and the label agreement of REQ-096 criterion 5.

Gap a test cannot cover: whether Linear keeps a fenced block of a Project description as written, and
the real names of the Project statuses. Both are marked unconfirmed on the page and are settled by the
sandbox project (PROJ-020).
"""
import re
import unittest

import linear_test_guard as guard
from test_linear_config import keys_table, section

ORDER_OF_RECORD = ("approved_by", "approved_at", "shape", "reviewed_by", "reviewed_at", "review_rounds",
                   "documented_at", "pull_request_url", "depends_on", "priority")
ORDER_OF_GOAL_RECORD = ("markers", "priority")
TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


# ---- reading the page ----------------------------------------------------------------------------

def fenced_blocks(text):
    """[(info string, body)] for every fenced block, honouring the length of the opening fence."""
    blocks = []
    lines = text.split("\n")
    index = 0
    while index < len(lines):
        opening = re.match(r"^(`{3,})(.*)$", lines[index])
        if not opening:
            index += 1
            continue
        fence, info = opening.group(1), opening.group(2).strip()
        body = []
        index += 1
        while index < len(lines) and lines[index].rstrip() != fence:
            body.append(lines[index])
            index += 1
        blocks.append((info, "\n".join(body)))
        index += 1
    return blocks


def outside_fences(text):
    """The text with every fenced block removed, so a `#` line of a shell block is not a heading."""
    kept, fence = [], None
    for line in text.split("\n"):
        opening = re.match(r"^(`{3,})", line)
        if fence is None and opening:
            fence = opening.group(1)
        elif fence is not None and line.rstrip() == fence:
            fence = None
        elif fence is None:
            kept.append(line)
    return "\n".join(kept)


def heading_block(page, heading):
    """The text under a heading line that starts with `heading` (for example `#### Reverse table`),
    up to the next heading of the same level or a higher one."""
    level = len(heading) - len(heading.lstrip("#"))
    lines = outside_fences(page).split("\n")
    start = next(i for i, line in enumerate(lines) if line.startswith(heading))
    end = len(lines)
    for i in range(start + 1, len(lines)):
        found = re.match(r"^(#+) ", lines[i])
        if found and len(found.group(1)) <= level:
            end = i
            break
    return "\n".join(lines[start + 1:end])


def tables(text):
    """Every Markdown table of the text as a list of rows of cells (header first, no separator row)."""
    found, current = [], []
    for line in text.split("\n") + [""]:
        if line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if not all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
                current.append(cells)
        elif current:
            found.append(current)
            current = []
    return found


def strip_ticks(cell):
    return cell.strip("`")


def page_regexes():
    """FENCE and LINE, the two expressions of 1.5, read from the page and not copied."""
    block = next(body for info, body in fenced_blocks(section(guard.read_page(), "1.5")) if info == "text")
    fence = re.search(r'^FENCE = r"(.*)"$', block, re.MULTILINE).group(1)
    line = re.search(r'^LINE = r"(.*)"$', block, re.MULTILINE).group(1)
    return re.compile(fence, re.MULTILINE | re.DOTALL), re.compile(line)


def record_examples():
    """The `guild-record` fences of 1.5, in the order of the page: [draft, approved]."""
    return [body for info, body in fenced_blocks(section(guard.read_page(), "1.5")) if info == "guild-record"]


def goal_record_examples():
    return [body for info, body in fenced_blocks(section(guard.read_page(), "1.5")) if info == "guild-goal-record"]


def as_description(body, info="guild-record", above="The text of the project body."):
    return above + "\n\n```" + info + "\n" + body + "\n```\n"


# ---- the record parser: a small regex parser that follows the format as 1.5 states it ------------

class RecordFault(Exception):
    """The record is reported, never guessed (1.5, Faults)."""


def parse_record(description, order=ORDER_OF_RECORD, info="guild-record"):
    fence_pattern, line_pattern = page_regexes()
    opening = re.compile(r"^```" + re.escape(info) + r"$", re.MULTILINE)
    if len(opening.findall(description)) > 1:
        raise RecordFault("two records")
    if not opening.search(description):
        raise RecordFault("no record")
    # The page gives FENCE for `guild-record`; the goal record has "its own info string" and the same format.
    fence = fence_pattern.search(description.replace("```" + info, "```guild-record"))
    if not fence:
        raise RecordFault("the record is not the last thing, or cannot be read")
    fields = []
    for line in fence.group(1).split("\n"):
        if line.startswith("#"):
            continue
        matched = line_pattern.match(line)
        if not matched:
            raise RecordFault("a line that does not match: %r" % line)
        fields.append((matched.group(1), matched.group(2)))
    names = tuple(name for name, _value in fields)
    if names != order:
        raise RecordFault("unknown, missing or out of order field: %r" % (names,))
    record = dict(fields)
    check_values(record)
    return record


def check_values(record):
    def empty_or(value, pattern, name):
        if value != "" and not re.fullmatch(pattern, value):
            raise RecordFault("%s has a value of the wrong type: %r" % (name, value))

    if "markers" in record:
        for marker in filter(None, record["markers"].split(", ")):
            if marker not in ("goal-standing", "goal-cancelled"):
                raise RecordFault("unknown marker " + marker)
    else:
        empty_or(record["approved_by"], r"user|orchestrator", "approved_by")
        empty_or(record["shape"], r"single|parallel|workflow", "shape")
        empty_or(record["reviewed_by"], r"[a-z0-9-]+", "reviewed_by")
        for name in ("approved_at", "reviewed_at", "documented_at"):
            empty_or(record[name], TIME.pattern, name)
        if (record["reviewed_by"] == "") != (record["reviewed_at"] == ""):
            raise RecordFault("reviewed_by and reviewed_at are set or cleared together")
        if not re.fullmatch(r"\d+", record["review_rounds"]):
            raise RecordFault("review_rounds is a whole number")
        empty_or(record["pull_request_url"], r"https://\S+", "pull_request_url")
        empty_or(record["depends_on"],
                 r"(?:[A-Za-z0-9-]+|https://[^\s,]+)(?:, (?:[A-Za-z0-9-]+|https://[^\s,]+))*", "depends_on")
    if not re.fullmatch(r"[1-5]", record["priority"]):
        raise RecordFault("priority is 1 to 5 and never empty")


def replace_line(body, key, value):
    return re.sub(r"^" + key + r":.*$", key + ": " + value if value != "" else key + ":", body, flags=re.MULTILINE)


class GuildRecordTest(guard.GuardedTestCase):
    def test_the_page_holds_exactly_two_guild_record_fences_and_one_goal_record_fence(self):
        self.assertEqual(len(record_examples()), 2)
        self.assertEqual(len(goal_record_examples()), 1)

    def test_the_draft_example_has_every_field_empty_but_the_three_the_page_names(self):
        record = parse_record(as_description(record_examples()[0]))

        self.assertEqual(tuple(record), ORDER_OF_RECORD)
        empty = {name for name, value in record.items() if value == ""}
        self.assertEqual(empty, {"approved_by", "approved_at", "shape", "reviewed_by", "reviewed_at",
                                 "documented_at", "pull_request_url"})
        self.assertEqual(record["review_rounds"], "0")
        self.assertEqual(record["depends_on"].split(", "), ["P-ENG-1", "P-ENG-2"])
        self.assertEqual(record["priority"], "2")

    def test_the_approved_example_has_every_field_set(self):
        record = parse_record(as_description(record_examples()[1]))

        self.assertEqual(tuple(record), ORDER_OF_RECORD)
        self.assertEqual([name for name, value in record.items() if value == ""], [])
        self.assertEqual(record["approved_by"], "user")
        self.assertEqual(record["review_rounds"], "1")
        self.assertTrue(record["pull_request_url"].startswith("https://"))

    def test_every_time_of_the_approved_example_ends_in_z(self):
        record = parse_record(as_description(record_examples()[1]))

        times = [record[name] for name in ("approved_at", "reviewed_at", "documented_at")]
        self.assertTrue(all(TIME.match(value) for value in times), times)

    def test_the_shape_of_the_approved_example_is_one_of_the_three_words(self):
        record = parse_record(as_description(record_examples()[1]))

        self.assertIn(record["shape"], ("single", "parallel", "workflow"))

    def test_the_text_above_the_record_is_not_part_of_it(self):
        description = as_description(record_examples()[0], above="Body line one.\n\n```python\nprint(1)\n```\n\nBody line two.")

        self.assertEqual(parse_record(description)["priority"], "2")

    def test_the_comment_line_of_the_record_is_not_a_field(self):
        block = record_examples()[0]

        self.assertTrue(block.startswith("#"))
        self.assertEqual(list(parse_record(as_description(block))), list(ORDER_OF_RECORD))

    def test_the_goal_record_example_parses_with_its_two_fields(self):
        record = parse_record(as_description(goal_record_examples()[0], info="guild-goal-record"),
                              order=ORDER_OF_GOAL_RECORD, info="guild-goal-record")

        self.assertEqual(record, {"markers": "goal-standing", "priority": "3"})

    def test_the_goal_record_markers_are_the_two_names_of_the_label_defaults(self):
        defaults = keys_table()

        self.assertEqual((defaults["label_goal_standing"], defaults["label_goal_cancelled"]),
                         ("goal-standing", "goal-cancelled"))

    # ---- a record the parser must refuse (the page says each is reported) -------------------------

    def test_a_record_that_appears_twice_is_refused(self):
        draft, approved = record_examples()
        description = as_description(draft) + "\n" + as_description(approved, above="more text")

        with self.assertRaisesRegex(RecordFault, "two records"):
            parse_record(description)

    def test_a_description_with_no_record_is_refused(self):
        with self.assertRaisesRegex(RecordFault, "no record"):
            parse_record("Only a body, no record.\n")

    def test_a_record_with_text_after_its_closing_fence_is_refused(self):
        description = as_description(record_examples()[0]) + "\nA line after the record.\n"

        with self.assertRaisesRegex(RecordFault, "not the last thing"):
            parse_record(description)

    def test_a_record_with_a_broken_line_is_refused(self):
        for broken in ("approved_by user", "Approved_by: user", "approved_by = user", ""):
            with self.subTest(line=broken):
                body = record_examples()[1].replace("approved_by: user", broken)

                with self.assertRaisesRegex(RecordFault, "does not match"):
                    parse_record(as_description(body))

    def test_a_record_with_an_unknown_missing_or_out_of_order_field_is_refused(self):
        body = record_examples()[1]
        lines = body.split("\n")
        first, second = lines.index(next(l for l in lines if l.startswith("approved_by:"))), \
            lines.index(next(l for l in lines if l.startswith("approved_at:")))
        swapped = list(lines)
        swapped[first], swapped[second] = lines[second], lines[first]
        unknown = body + "\nextra_field: 1"
        missing = "\n".join(l for l in lines if not l.startswith("documented_at:"))
        out_of_order = "\n".join(swapped)

        for name, text in (("unknown", unknown), ("missing", missing), ("out of order", out_of_order)):
            with self.subTest(case=name):
                with self.assertRaisesRegex(RecordFault, "out of order"):
                    parse_record(as_description(text))

    def test_a_value_of_the_wrong_type_is_refused(self):
        approved = record_examples()[1]
        cases = (
            ("a time that does not end in Z", "approved_at", "2026-12-10T03:26:43+00:00"),
            ("a time with no time zone mark", "documented_at", "2026-12-10"),
            ("an approver that is neither word", "approved_by", "admin"),
            ("a shape that is not one of the three", "shape", "serial"),
            ("review_rounds that is not a number", "review_rounds", "many"),
            ("a negative review_rounds", "review_rounds", "-1"),
            ("a pull request address that is not https", "pull_request_url", "http://example.com/pull/1"),
            ("a reviewer name with a capital", "reviewed_by", "Reviewer"),
            ("depends_on with no space after the comma", "depends_on", "P-ENG-1,P-ENG-2"),
            ("a priority of 0", "priority", "0"),
            ("a priority of 6", "priority", "6"),
            ("an empty priority", "priority", ""),
        )

        for name, key, value in cases:
            with self.subTest(case=name):
                with self.assertRaises(RecordFault):
                    parse_record(as_description(replace_line(approved, key, value)))

    def test_depends_on_may_hold_a_project_key_and_a_project_url_split_on_comma_and_space(self):
        draft = record_examples()[0]
        value = "P-ENG-1, https://linear.app/x/project/abc"

        record = parse_record(as_description(replace_line(draft, "depends_on", value)))

        self.assertEqual(record["depends_on"].split(", "), ["P-ENG-1", "https://linear.app/x/project/abc"])

    def test_a_depends_on_url_that_holds_a_space_is_refused(self):
        draft = record_examples()[0]

        with self.assertRaises(RecordFault):
            parse_record(as_description(replace_line(draft, "depends_on", "P-ENG-1, https://linear.app/x/a b")))

    def test_reviewed_by_without_reviewed_at_is_refused(self):
        body = replace_line(record_examples()[1], "reviewed_at", "")

        with self.assertRaisesRegex(RecordFault, "set or cleared together"):
            parse_record(as_description(body))

    def test_a_goal_record_with_an_unknown_marker_is_refused(self):
        body = goal_record_examples()[0].replace("goal-standing", "goal-pending")

        with self.assertRaisesRegex(RecordFault, "unknown marker"):
            parse_record(as_description(body, info="guild-goal-record"), order=ORDER_OF_GOAL_RECORD,
                         info="guild-goal-record")


# ---- the status tables of 0.5 --------------------------------------------------------------------

def status_tables():
    block = heading_block(guard.read_page(), "### 0.5")
    forward_text = block[block.index("#### Forward tables"):block.index("#### Reverse table")]
    reverse_text = block[block.index("#### Reverse table"):block.index("#### Priority")]
    forward = tables(forward_text)
    reverse = tables(reverse_text)
    assert len(forward) == 4, "the page has four forward tables: project, requirement and plan, finding, goal"
    assert len(reverse) == 1
    return forward, reverse[0]


def reverse_entries():
    """{(row kind, Linear status, marker): [guild words]} with the status cell split on `, ` and ` or `."""
    _forward, reverse = status_tables()
    entries = {}
    for kind, statuses, marker, word in reverse[1:]:
        for status in re.split(r", | or ", strip_ticks(statuses)):
            key = (kind, strip_ticks(status), strip_ticks(marker))
            entries.setdefault(key, []).append(strip_ticks(word))
    return entries


class StatusTableTest(guard.GuardedTestCase):
    def test_each_linear_status_and_marker_pair_of_the_reverse_table_gives_exactly_one_guild_word(self):
        entries = reverse_entries()

        self.assertGreater(len(entries), 0)
        ambiguous = {key: words for key, words in entries.items() if len(words) != 1}
        self.assertEqual(ambiguous, {})

    def test_every_row_of_every_forward_table_reads_back_to_its_own_guild_word(self):
        forward, _reverse = status_tables()
        entries = reverse_entries()
        project, requirement_or_plan, finding, goal = forward
        # (row kind of the reverse table, forward rows) with the marker column at the position given.
        for kind, rows in (("project", project[1:]), ("requirement or plan", requirement_or_plan[1:]),
                           ("review finding", finding[1:])):
            for row in rows:
                with self.subTest(kind=kind, row=row[0]):
                    word, status = strip_ticks(row[0]), strip_ticks(row[1])
                    marker = strip_ticks(row[2]) if kind == "project" else strip_ticks(row[2]).split(";")[0]
                    self.assertEqual(entries[(kind, status, marker)], [word])
        for row in goal[1:]:
            with self.subTest(kind="goal", row=row[0]):
                word, status = strip_ticks(row[0]), row[1]
                if word == "cancelled":
                    for initiative_status in ("Planned", "Active", "Completed"):
                        self.assertEqual(entries[("goal", initiative_status, "label_goal_cancelled")], [word])
                else:
                    self.assertEqual(entries[("goal", status, "none")], [word])

    def test_each_guild_word_of_the_forward_tables_appears_in_the_reverse_table(self):
        forward, reverse = status_tables()
        words_by_kind = {"project": set(), "requirement or plan": set(), "review finding": set(), "goal": set()}
        for kind, table in zip(words_by_kind, forward):
            words_by_kind[kind] = {strip_ticks(row[0]) for row in table[1:]}
        reverse_words = {kind: set() for kind in words_by_kind}
        for kind, _status, _marker, word in reverse[1:]:
            reverse_words[kind].add(strip_ticks(word))

        self.assertEqual(reverse_words, words_by_kind)

    def test_in_review_is_not_mapped_to_any_guild_word_of_an_issue(self):
        _forward, reverse = status_tables()
        issue_rows = [row for row in reverse[1:] if row[0] != "project"]

        self.assertEqual([row for row in issue_rows if "In Review" in row[1] or "in_review" in row[1]], [])
        block = " ".join(heading_block(guard.read_page(), "### 0.5").split())
        self.assertIn("`In Review` is not used for the issues of the team.", block)

    def test_the_project_status_in_review_is_the_guild_word_for_human_review_and_has_no_label(self):
        forward, reverse = status_tables()
        project_forward = {strip_ticks(row[0]): (strip_ticks(row[1]), strip_ticks(row[2])) for row in forward[0][1:]}
        project_reverse = {(strip_ticks(row[1]), strip_ticks(row[2])): strip_ticks(row[3])
                           for row in reverse[1:] if row[0] == "project"}

        self.assertEqual(project_forward["for-human-review"], ("status_project_in_review", "none"))
        self.assertEqual(project_reverse[("status_project_in_review", "none")], "for-human-review")
        self.assertNotIn("label_project_for_human_review", guard.read_page().split("\n## 2. ")[0])
        self.assertIn("status_project_in_review", keys_table())
        self.assertEqual(keys_table()["status_project_in_review"], "In Review")

    def test_a_status_the_table_does_not_list_is_not_mapped(self):
        entries = reverse_entries()

        for combination in (("project", "Planned", "label_project_proposed"),
                            ("project", "In Progress", "label_project_proposed"),
                            ("project", "In Progress", "label_project_for_human_review"),
                            ("project", "Completed", "label_project_for_human_review"),
                            ("project", "In Review", "none"),
                            ("requirement or plan", "In Review", "none"),
                            ("goal", "Canceled", "none")):
            with self.subTest(combination=combination):
                self.assertNotIn(combination, entries)

    def test_the_team_statuses_of_the_tables_are_the_four_keys_of_the_config(self):
        _forward, reverse = status_tables()
        keys = {"status_todo", "status_in_progress", "status_done", "status_canceled"}
        work_cells = {strip_ticks(row[1]) for row in reverse[1:] if row[0] == "requirement or plan"}
        finding_cells = {strip_ticks(row[1]) for row in reverse[1:] if row[0] == "review finding"}

        self.assertEqual(work_cells, keys)
        self.assertEqual(finding_cells, keys | {"Backlog"})
        self.assertTrue(work_cells <= set(keys_table()))

    def test_every_marker_of_the_tables_is_a_key_of_the_config(self):
        _forward, reverse = status_tables()
        markers = {strip_ticks(row[2]) for row in reverse[1:]} - {"none"}

        self.assertEqual(markers, {"label_project_proposed", "label_goal_cancelled"})
        self.assertTrue(markers <= set(keys_table()))

    def test_the_project_statuses_of_the_tables_are_the_five_the_setup_check_reads_and_the_in_review_key(self):
        _forward, reverse = status_tables()
        project_statuses = {strip_ticks(row[1]) for row in reverse[1:] if row[0] == "project"}

        self.assertEqual(project_statuses,
                         {"Backlog", "Planned", "In Progress", "Completed", "Canceled", "status_project_in_review"})


# ---- the priority table of 0.5 -------------------------------------------------------------------

def priority_rows():
    block = heading_block(guard.read_page(), "#### Priority")
    table = next(t for t in tables(block) if t[0][0] == "Guild priority")
    rows = []
    for guild, linear, marker, recovered in table[1:]:
        rows.append({"guild": int(guild), "linear": int(linear.split()[0]), "marker": marker,
                     "recovered": int(recovered)})
    return rows


def recover(linear, description):
    """The recovery rule of 0.5: read the marker first; a marker needs Linear 4; 0 is a data fault."""
    if linear == 0:
        raise ValueError("Linear priority 0 on a guild row")
    marker = re.search(r"^guild-priority: (\S+)$", description, re.MULTILINE)
    if marker:
        if marker.group(1) != "5" or linear != 4:
            raise ValueError("a marker of another value, or on a Linear priority that is not 4")
        return 5
    return linear


class PriorityTest(guard.GuardedTestCase):
    def test_every_guild_priority_from_1_to_5_has_one_row(self):
        self.assertEqual(sorted(row["guild"] for row in priority_rows()), [1, 2, 3, 4, 5])

    def test_every_guild_priority_maps_to_a_linear_value_from_1_to_4_and_never_to_0(self):
        linear = [row["linear"] for row in priority_rows()]

        self.assertTrue(all(1 <= value <= 4 for value in linear), linear)
        self.assertNotIn(0, linear)

    def test_the_priority_is_never_written_as_none(self):
        page = heading_block(guard.read_page(), "#### Priority")

        self.assertIn("Linear 0 (None) is **never written**", page)

    def test_only_the_value_that_shares_a_linear_value_carries_a_marker(self):
        rows = priority_rows()

        linear_values = [row["linear"] for row in rows]
        shared = {value for value in linear_values if linear_values.count(value) > 1}
        with_marker = {row["guild"]: row["marker"] for row in rows if row["marker"] != "none"}
        self.assertEqual(shared, {4})
        self.assertEqual(with_marker, {5: "the line `guild-priority: 5`"})

    def test_the_recovery_rule_returns_the_exact_guild_value_of_every_row(self):
        for row in priority_rows():
            with self.subTest(guild=row["guild"]):
                description = "Plan text.\n\nguild-priority: 5" if row["marker"] != "none" else "Plan text."

                self.assertEqual(recover(row["linear"], description), row["guild"])
                self.assertEqual(row["recovered"], row["guild"])

    def test_the_recovery_rule_refuses_what_the_page_calls_a_data_fault(self):
        for linear, description in ((0, "text"), (3, "text\nguild-priority: 5"), (4, "text\nguild-priority: 4")):
            with self.subTest(linear=linear, description=description):
                with self.assertRaises(ValueError):
                    recover(linear, description)

    def test_the_severity_table_uses_four_different_linear_values_and_four_config_labels(self):
        block = heading_block(guard.read_page(), "#### Priority")
        table = next(t for t in tables(block) if t[0][0] == "Severity")
        linear = [int(row[1].split()[0]) for row in table[1:]]
        label_keys = [strip_ticks(row[2]) for row in table[1:]]

        self.assertEqual(sorted(linear), [1, 2, 3, 4])
        self.assertEqual(sorted(label_keys), ["label_severity_critical", "label_severity_major",
                                              "label_severity_minor", "label_severity_nit"])
        self.assertTrue(set(label_keys) <= set(keys_table()))


# ---- the labels: 1.3 against the 0.1 defaults ----------------------------------------------------

def label_rows():
    """{key: (default, scope)} from the table of 1.3."""
    table = tables(section(guard.read_page(), "1.3"))[0]
    assert table[0][0] == "Key"
    return {strip_ticks(key): (strip_ticks(default), scope) for key, default, scope, _meaning in table[1:]}


class LabelTest(guard.GuardedTestCase):
    def test_the_label_keys_of_1_3_are_the_label_keys_of_the_0_1_table_one_to_one(self):
        config_labels = {key for key in keys_table() if key.startswith("label_")}

        self.assertEqual(len(label_rows()), len(config_labels))
        self.assertEqual(set(label_rows()), config_labels)
        self.assertEqual(len(config_labels), 16)

    def test_every_label_default_of_1_3_equals_the_default_of_the_0_1_table(self):
        defaults = keys_table()

        mismatched = {key: (default, defaults[key]) for key, (default, _scope) in label_rows().items()
                      if default != defaults[key]}
        self.assertEqual(mismatched, {})

    def test_no_two_labels_share_a_default_name(self):
        names = [default for default, _scope in label_rows().values()]

        self.assertEqual(len(names), len(set(names)))

    def test_every_row_has_a_scope_and_none_of_them_is_a_document(self):
        for key, (_default, scope) in label_rows().items():
            with self.subTest(key=key):
                self.assertNotEqual(scope.strip(), "")
                self.assertNotIn("document", scope.lower())

    def test_the_scope_of_each_label_is_one_of_the_four_the_bootstrap_knows(self):
        scopes = {scope for _default, scope in label_rows().values()}

        self.assertEqual(scopes, {"team issue label", "team issue label family", "workspace project label",
                                  "marker of the Initiative record (1.2), not a Linear label"})

    def test_the_one_project_label_key_is_the_one_the_setup_check_reads(self):
        projects = {key for key, (_default, scope) in label_rows().items() if scope == "workspace project label"}

        self.assertEqual(projects, {"label_project_proposed"})


if __name__ == "__main__":
    unittest.main()
