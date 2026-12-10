"""Unit tests of the agent-file check `agent_files_check.py` (REQ-139 criteria 3, 4, 5, 8, 9 and 10).

The check reads the nine agent files of `plugins/guild/agents/` and `linear.md`. These tests feed it
strings, so no test needs a real file except one: `RealFiles` reads the nine real agent files and the real
page, and only reads them.

How a case is built: `Mock` makes a fully correct set of nine agent files and a correct page, all in the
test (the `tools` line of the Kumiai baseline plus exactly the Linear entries of the table, an "On
Kumiai" paragraph and step list, and a correct "On Linear" paragraph made from the shared sentences of
the check, naming recipes that the mocked page has). Each faulty case changes one thing in that set and
reads the messages. A message must start with the agent name and name the tool or the rule.

Nothing here reaches the network, starts a process or writes into the repository: the guard refuses
sockets, `subprocess.Popen` is patched to raise, and `Constraints` compares the folders before and after
a run. The whole module has a time limit of 5 seconds.

Gap a mock cannot cover: the real behaviour of an agent that reads its file. Only the text is checked.
"""
import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import time
import unittest
from unittest import mock

import linear_test_guard as guard

HERE = os.path.dirname(os.path.abspath(__file__))
CHECK_PATH = os.path.join(HERE, "agent_files_check.py")

_STARTED = time.monotonic()
TIME_LIMIT_SECONDS = 5


def _load_check():
    """Load the check from its path, writing no bytecode (the same way the other Linear tests load a script)."""
    spec = importlib.util.spec_from_file_location("agent_files_check_under_test", CHECK_PATH)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


CHECK = _load_check()
AGENTS = tuple(CHECK.LINEAR_TOOLS)
BUILDERS = ("developer", "developer-rust", "developer-svelte", "test-writer")
PREFIXES = CHECK.PREFIXES
EM_FAILED = "FAILED — no Linear tool connected"
GUILD_DB = ".guild/guild.db"


def tearDownModule():
    elapsed = time.monotonic() - _STARTED
    if elapsed >= TIME_LIMIT_SECONDS:
        raise AssertionError("the module took %.2f seconds, the limit is %d" % (elapsed, TIME_LIMIT_SECONDS))


# ---- the mocked page and the mocked agent files --------------------------------------------------------

# Recipes the mocked step lists name. Both are headings of the mocked page (and of the real one).
RECIPE_READS = "4.22 Daily reads"
RECIPE_BUILDER = "4.9 Claim, log, finish: the builder's own calls"

KUMIAI_PARAGRAPH = (
    "**On Kumiai.** When your prompt says the board is a Kumiai workspace (`backend: kumiai`), there\n"
    "is no SQL on this page that applies. If no Kumiai tool is available to you, end with\n"
    "`FAILED — no Kumiai tool connected`, and never open `.guild/guild.db`.\n"
    "\n"
    "What each SQL step of this page becomes:\n"
    "\n"
    "- read the project: `get` and `list`\n"
    "- finish a plan: `finish_plan {plan, entry}`\n"
)

REVIEWER_RULES = (
    "## Rules\n"
    "\n"
    "1. **Only the lenses you were given.**\n"
    "2. **Change nothing.** No edits.\n"
)


def page_text(without=(), extra=()):
    """The mocked `linear.md`: every heading the check needs, a code fence that hides one heading.

    `without` names headings to leave out, `extra` adds headings.
    """
    lines = ["# The Linear page", ""]
    for number in CHECK.SECTIONS:
        heading = "%s Section %s" % (number, number)
        if heading not in without:
            lines += ["## " + heading, ""]
    headings = list(CHECK.RECIPES.values()) + [RECIPE_READS, RECIPE_BUILDER] + list(extra)
    for heading in dict.fromkeys(headings):
        if heading not in without:
            lines += ["### " + heading, ""]
    lines += ["```", "# 4.99 A heading inside a code fence", "```", ""]
    return "\n".join(lines)


def linear_paragraph(agent, steps=None):
    """A correct On Linear paragraph: the shared sentences of the check, then a step list."""
    shared = " ".join([
        CHECK.OPENING,
        CHECK.TOOL_SPLIT_SENTENCE,
        CHECK.KEYS_SENTENCE,
        CHECK.attribution_sentence(agent),
        CHECK.REFUSAL_SENTENCE,
        CHECK.NEVER_MOVE_SENTENCE,
        CHECK.needs_sentence(agent),
        CHECK.LAST_SENTENCE,
    ])
    if steps is None:
        steps = [
            "- read the project: `get_project` (recipe `%s`)" % RECIPE_READS,
            "- start a plan: a claim comment (recipes `%s` and `%s`, \"Resume\")"
            % (RECIPE_BUILDER, CHECK.RECIPES["comments"]),
        ]
    return shared + "\n\n" + CHECK.LIST_MARKER + "\n\n" + "\n".join(steps) + "\n"


def tools_line(agent, extra=(), without=()):
    entries = [e for e in CHECK.KUMIAI_BASELINE[agent] + tuple(CHECK.linear_entries_for(agent)) + tuple(extra)
               if e not in without]
    return "tools: [" + ", ".join('"%s"' % e for e in entries) + "]"


def frontmatter(agent, line=None):
    return "---\nname: %s\nmodel: sonnet\n%s\ncapabilities: [x]\nserial: false\n---\n" % (
        agent, line if line is not None else tools_line(agent))


def agent_text(agent, line=None, paragraph="", linear_first=False, between=""):
    """A correct agent file. `paragraph` is the On Linear text ('' means the correct one, None means none).

    `linear_first` puts the paragraph before the On Kumiai one (for the reviewer: before `## Rules`).
    `between` is text put between the Kumiai list (the reviewer: the rules) and the paragraph.
    """
    if paragraph == "":
        paragraph = linear_paragraph(agent)
    out = frontmatter(agent, line) + "\n# " + agent + "\n\n"
    if agent == "reviewer":
        if paragraph is not None and linear_first:
            out += paragraph + "\n"
        out += REVIEWER_RULES + "\n"
        if paragraph is not None and not linear_first:
            out += between + paragraph + "\n"
    else:
        out += "## The board\n\n"
        if paragraph is not None and linear_first:
            out += paragraph + "\n"
        out += KUMIAI_PARAGRAPH + "\n"
        if paragraph is not None and not linear_first:
            out += between + paragraph + "\n"
    return out + "## Best Practices\n\nRead it.\n"


def mock_set():
    return {agent: agent_text(agent) for agent in AGENTS}


def replace_in_linear(text, old, new, count=-1):
    """Replace inside the On Linear paragraph only (the On Kumiai paragraph keeps its words)."""
    head, marker, tail = text.partition(CHECK.PARAGRAPH_START)
    return head + marker + tail.replace(old, new, count)


def replace_tools_line(text, line):
    return re.sub(r"^tools:.*$", lambda _m: line, text, count=1, flags=re.M)


def cut_paragraph(text):
    """The file without its On Linear paragraph (up to the next `## ` heading)."""
    start = text.index(CHECK.PARAGRAPH_START)
    end = text.index("\n## ", start) + 1
    return text[:start] + text[end:]


def entry_for(agent, prefix, tool):
    assert tool in CHECK.LINEAR_TOOLS[agent]
    return prefix + tool


# ---- the base class ------------------------------------------------------------------------------------

class CheckCase(guard.GuardedTestCase):
    """A test case under the guard, with `subprocess.Popen` refused too."""

    def setUp(self):
        super().setUp()
        patcher = mock.patch("subprocess.Popen", side_effect=AssertionError("a process was started"))
        self.popen = patcher.start()
        self.addCleanup(patcher.stop)
        self.page = page_text()

    def tearDown(self):
        self.assertFalse(self.popen.called, "the check started a process")
        super().tearDown()

    def assertFailure(self, failures, agent, *fragments):
        """Some message starts with the agent name and holds every fragment."""
        for message in failures:
            if message.startswith(agent + ": ") and all(f in message for f in fragments):
                return
        self.fail("no failure of %s with %r in %r" % (agent, fragments, failures))

    def assertOnly(self, failures, agent, *fragments):
        """Exactly one message, and it is the wanted one."""
        self.assertEqual(len(failures), 1, failures)
        self.assertFailure(failures, agent, *fragments)

    def check_one(self, agent, text):
        return CHECK.check_agent(agent, text, self.page)


# ---- real files ----------------------------------------------------------------------------------------

class RealFiles(CheckCase):
    """Criterion 9: the nine real files and the real page pass."""

    def real_texts(self):
        texts = {}
        for agent in AGENTS:
            with open(os.path.join(str(CHECK.AGENTS_DIR), agent + ".md"), encoding="utf-8") as handle:
                texts[agent] = handle.read()
        return texts

    def real_page(self):
        with open(str(CHECK.LINEAR_MD), encoding="utf-8") as handle:
            return handle.read()

    def test_the_nine_real_files_pass_with_the_real_page(self):
        self.assertEqual(CHECK.check_all(self.real_texts(), self.real_page()), [])

    def test_the_recipe_table_of_the_module_matches_the_real_page(self):
        self.assertEqual(CHECK.check_recipe_table(self.real_page()), [])

    def test_the_agents_folder_holds_exactly_the_nine_agents_of_the_table(self):
        names = sorted(n[:-3] for n in os.listdir(str(CHECK.AGENTS_DIR)) if n.endswith(".md"))
        self.assertEqual(names, sorted(AGENTS))
        self.assertEqual(len(AGENTS), 9)

    def test_the_command_line_passes_on_the_real_files(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = CHECK.main([])
        self.assertEqual(code, 0, out.getvalue())
        lines = out.getvalue().splitlines()
        self.assertEqual(sorted(lines), sorted("PASS " + a for a in AGENTS))


# ---- the mocked set ------------------------------------------------------------------------------------

class GoodSet(CheckCase):
    """Criterion 8: a fully correct mocked set passes, so a failure below comes from the one change."""

    def test_the_mocked_set_passes(self):
        self.assertEqual(CHECK.check_all(mock_set(), self.page), [])

    def test_each_mocked_file_passes_on_its_own(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                self.assertEqual(self.check_one(agent, agent_text(agent)), [])

    def test_the_mocked_page_passes_the_recipe_table(self):
        self.assertEqual(CHECK.check_recipe_table(self.page), [])

    def test_a_part_of_a_recipe_in_quotes_and_two_recipes_in_one_item_are_read(self):
        item = "(recipes `%s` and `%s`, \"Resume\")" % (RECIPE_BUILDER, RECIPE_READS)
        self.assertEqual(CHECK.recipe_references(item), [RECIPE_BUILDER, RECIPE_READS])
        self.assertEqual(CHECK.recipe_references("(recipe `%s`, \"Reads\")" % RECIPE_READS), [RECIPE_READS])

    def test_a_wrapped_paragraph_still_passes(self):
        """White space does not count, so an agent file may wrap its lines as it likes."""
        for agent in AGENTS:
            with self.subTest(agent=agent):
                text = agent_text(agent)
                head, marker, tail = text.partition(CHECK.OPENING[:20])
                self.assertTrue(marker)
                wrapped = head + marker + tail.replace(" the ", "\nthe ", 1)
                self.assertEqual(self.check_one(agent, wrapped), [])

    def test_the_strategist_may_create_an_issue_label(self):
        self.assertIn("create_issue_label", CHECK.LINEAR_TOOLS["strategist"])
        self.assertEqual(self.check_one("strategist", agent_text("strategist")), [])


# ---- the tools line ------------------------------------------------------------------------------------

class MissingTool(CheckCase):
    def test_a_needed_tool_missing_for_one_prefix_fails_and_names_the_tool(self):
        for agent in AGENTS:
            for prefix in PREFIXES:
                for tool in CHECK.LINEAR_TOOLS[agent]:
                    with self.subTest(agent=agent, prefix=prefix, tool=tool):
                        entry = entry_for(agent, prefix, tool)
                        text = agent_text(agent, tools_line(agent, without=(entry,)))
                        self.assertOnly(self.check_one(agent, text), agent, "missing tool", entry)

    def test_a_tool_missing_for_every_prefix_names_each_one(self):
        text = agent_text("librarian", tools_line("librarian", without=[p + "get_document" for p in PREFIXES]))
        failures = self.check_one("librarian", text)
        self.assertEqual(len(failures), 3, failures)
        for prefix in PREFIXES:
            self.assertFailure(failures, "librarian", "missing tool", prefix + "get_document")

    def test_the_tool_of_another_prefix_does_not_cover_it(self):
        """A tool granted twice under one prefix does not stand in for the other prefixes."""
        line = tools_line("developer", without=["mcp__linear__get_project"])
        self.assertFailure(self.check_one("developer", agent_text("developer", line)),
                           "developer", "missing tool", "mcp__linear__get_project")


class ExtraTool(CheckCase):
    def test_the_reviewer_with_save_comment_fails(self):
        for prefix in PREFIXES:
            with self.subTest(prefix=prefix):
                text = agent_text("reviewer", tools_line("reviewer", extra=(prefix + "save_comment",)))
                self.assertOnly(self.check_one("reviewer", text), "reviewer", prefix + "save_comment", "write tool")

    def test_the_reviewer_with_a_create_tool_fails(self):
        text = agent_text("reviewer", tools_line("reviewer", extra=("mcp__linear__create_issue_label",)))
        self.assertOnly(self.check_one("reviewer", text), "reviewer", "mcp__linear__create_issue_label", "write tool")

    def test_the_reviewer_with_a_delete_tool_fails(self):
        """No `delete_` tool is known to the guild, so the message calls it unknown: still a failure that names it."""
        text = agent_text("reviewer", tools_line("reviewer", extra=("mcp__linear__delete_comment",)))
        self.assertOnly(self.check_one("reviewer", text), "reviewer", "mcp__linear__delete_comment")

    def test_the_reviewer_with_a_write_pattern_fails(self):
        for pattern in ("save_*", "create_*", "delete_*", "save_comment*"):
            with self.subTest(pattern=pattern):
                text = agent_text("reviewer", tools_line("reviewer", extra=("mcp__linear__" + pattern,)))
                failures = self.check_one("reviewer", text)
                self.assertTrue(failures, "a write pattern passed")
                self.assertTrue(all(m.startswith("reviewer: ") for m in failures), failures)

    def test_the_reviewer_with_a_read_pattern_that_reaches_only_a_row_tool_passes(self):
        text = agent_text("reviewer", tools_line("reviewer", extra=("mcp__linear__list_c*",)))
        self.assertEqual(self.check_one("reviewer", text), [])

    def test_an_unknown_linear_tool_fails_on_any_agent(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                text = agent_text(agent, tools_line(agent, extra=("mcp__linear__made_up_tool",)))
                self.assertOnly(self.check_one(agent, text), agent, "made_up_tool", "not a known Linear tool")

    def test_a_linear_server_with_an_unknown_prefix_fails(self):
        text = agent_text("developer", tools_line("developer", extra=("mcp__other_linear__get_project",)))
        self.assertOnly(self.check_one("developer", text), "developer", "unknown prefix")

    def test_a_known_tool_outside_the_row_fails(self):
        text = agent_text("developer", tools_line("developer", extra=("mcp__linear__list_comments",)))
        self.assertOnly(self.check_one("developer", text), "developer", "list_comments", "outside the table")

    def test_a_read_pattern_that_reaches_a_tool_outside_the_row_fails(self):
        text = agent_text("developer", tools_line("developer", extra=("mcp__linear__list_*",)))
        self.assertFailure(self.check_one("developer", text), "developer", "outside the table")


class Wildcard(CheckCase):
    def test_a_whole_server_wildcard_fails_for_every_agent_and_prefix(self):
        for agent in AGENTS:
            for prefix in PREFIXES:
                with self.subTest(agent=agent, prefix=prefix):
                    text = agent_text(agent, tools_line(agent, extra=(prefix + "*",)))
                    self.assertOnly(self.check_one(agent, text), agent, "whole-server wildcard", prefix + "*")

    def test_the_example_of_the_plan_names_the_agent_and_the_entry(self):
        text = agent_text("project-manager", tools_line("project-manager", extra=("mcp__linear__*",)))
        self.assertOnly(self.check_one("project-manager", text), "project-manager", "`mcp__linear__*`")

    def test_a_bare_server_name_and_a_server_with_star_fail_too(self):
        for entry in ("mcp__linear", "mcp__linear*", "mcp__plugin_guild_linear*", "mcp__claude_ai_Linear"):
            with self.subTest(entry=entry):
                text = agent_text("librarian", tools_line("librarian", extra=(entry,)))
                self.assertFailure(self.check_one("librarian", text), "librarian", "whole-server wildcard")

    def test_a_wildcard_that_matches_a_whole_linear_prefix_fails(self):
        for entry in ("*", "mcp__*", "mcp__l*", "mcp__plugin_guild_*", "mcp__claude_ai_*"):
            with self.subTest(entry=entry):
                text = agent_text("reviewer", tools_line("reviewer", extra=(entry,)))
                self.assertOnly(self.check_one("reviewer", text), "reviewer", "whole-server wildcard", entry)

    def test_the_bare_mcp_wildcard_names_the_reviewer_and_the_entry(self):
        text = agent_text("reviewer", tools_line("reviewer", extra=("mcp__*",)))
        self.assertFailure(self.check_one("reviewer", text), "reviewer", "whole-server wildcard `mcp__*`")

    def test_the_kumiai_wildcards_are_not_linear_wildcards(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                self.assertEqual(self.check_one(agent, agent_text(agent)), [])
                self.assertIn("mcp__kumiai__*", CHECK.KUMIAI_BASELINE[agent])


class ProjectAndInitiativeWrite(CheckCase):
    def test_a_project_or_initiative_write_fails_on_builders_the_librarian_and_the_researcher(self):
        for agent in BUILDERS + ("librarian", "researcher"):
            for tool in ("save_project", "save_initiative"):
                with self.subTest(agent=agent, tool=tool):
                    text = agent_text(agent, tools_line(agent, extra=("mcp__linear__" + tool,)))
                    self.assertOnly(self.check_one(agent, text), agent, "mcp__linear__" + tool,
                                    "Project or Initiative write")

    def test_the_strategist_may_not_write_a_project_or_an_initiative(self):
        for tool in ("save_project", "save_initiative"):
            with self.subTest(tool=tool):
                text = agent_text("strategist", tools_line("strategist", extra=("mcp__claude_ai_Linear__" + tool,)))
                self.assertOnly(self.check_one("strategist", text), "strategist", tool)

    def test_the_project_manager_holds_the_writes_and_passes(self):
        for tool in ("save_project", "save_initiative", "save_document"):
            self.assertIn(tool, CHECK.LINEAR_TOOLS["project-manager"])
        self.assertEqual(self.check_one("project-manager", agent_text("project-manager")), [])

    def test_the_project_manager_without_a_write_fails(self):
        entry = "mcp__plugin_guild_linear__save_initiative"
        text = agent_text("project-manager", tools_line("project-manager", without=(entry,)))
        self.assertOnly(self.check_one("project-manager", text), "project-manager", "missing tool", entry)

    def test_the_researcher_and_the_librarian_may_save_a_document(self):
        for agent in ("researcher", "librarian"):
            with self.subTest(agent=agent):
                self.assertIn("save_document", CHECK.LINEAR_TOOLS[agent])
                self.assertEqual(self.check_one(agent, agent_text(agent)), [])

    def test_a_builder_may_not_save_a_document(self):
        text = agent_text("developer", tools_line("developer", extra=("mcp__linear__save_document",)))
        self.assertOnly(self.check_one("developer", text), "developer", "save_document", "outside the table")


class RemovedEntry(CheckCase):
    def test_every_kumiai_entry_removed_fails_for_every_agent(self):
        for agent in AGENTS:
            for entry in CHECK.KUMIAI_BASELINE[agent]:
                with self.subTest(agent=agent, entry=entry):
                    text = agent_text(agent, tools_line(agent, without=(entry,)))
                    self.assertOnly(self.check_one(agent, text), agent, "removed entry", entry)

    def test_a_removed_kumiai_wildcard_is_named(self):
        text = agent_text("reviewer", tools_line("reviewer", without=("mcp__kumiai__*",)))
        self.assertOnly(self.check_one("reviewer", text), "reviewer", "`mcp__kumiai__*`")

    def test_a_removed_skill_on_the_rust_and_svelte_builders_fails(self):
        for agent in ("developer-rust", "developer-svelte"):
            with self.subTest(agent=agent):
                self.assertIn("Skill", CHECK.KUMIAI_BASELINE[agent])
                text = agent_text(agent, tools_line(agent, without=("Skill",)))
                self.assertOnly(self.check_one(agent, text), agent, "removed entry", "`Skill`")

    def test_a_skill_the_agent_never_had_is_not_required(self):
        self.assertNotIn("Skill", CHECK.KUMIAI_BASELINE["developer"])
        self.assertEqual(self.check_one("developer", agent_text("developer")), [])


class TheToolsLineMustParse(CheckCase):
    def test_a_block_list_fails(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                entries = CHECK.KUMIAI_BASELINE[agent] + tuple(CHECK.linear_entries_for(agent))
                block = "tools:\n" + "\n".join('  - "%s"' % e for e in entries)
                failures = self.check_one(agent, replace_tools_line(agent_text(agent), block))
                self.assertFailure(failures, agent, "not a flat one-line array", "roster.py")

    def test_a_block_list_is_still_parsed_by_the_roster_so_the_check_is_what_catches_it(self):
        """The roster reads the block list as a list. Only the check says the file must be flat."""
        entries = CHECK.KUMIAI_BASELINE["developer"]
        text = frontmatter("developer", "tools:\n" + "\n".join('  - "%s"' % e for e in entries))
        self.assertEqual(CHECK.parse_frontmatter(text)["tools"], list(entries))
        self.assertTrue(CHECK.check_tools("developer", text))

    def test_a_comma_string_fails(self):
        text = replace_tools_line(agent_text("developer"), "tools: Read, Grep, Bash")
        self.assertFailure(self.check_one("developer", text), "developer", "not a flat one-line array")

    def test_an_empty_value_fails(self):
        text = replace_tools_line(agent_text("developer"), "tools:")
        self.assertFailure(self.check_one("developer", text), "developer", "not a flat one-line array")

    def test_no_tools_line_fails(self):
        text = replace_tools_line(agent_text("developer"), "color: blue")
        self.assertFailure(self.check_one("developer", text), "developer", "not a flat one-line array")

    def test_no_frontmatter_fails(self):
        text = agent_text("developer")
        text = text[text.index("# developer"):]
        self.assertOnly(CHECK.check_tools("developer", text), "developer", "no frontmatter")


class NewAgent(CheckCase):
    def test_a_tenth_agent_not_in_the_table_fails(self):
        texts = mock_set()
        texts["new-agent"] = agent_text("developer")
        failures = CHECK.check_all(texts, self.page)
        self.assertFailure(failures, "new-agent", "not in the LINEAR_TOOLS table")
        self.assertEqual(len(failures), 2, failures)  # the tools line and the paragraph each say it

    def test_the_tenth_agent_does_not_hide_behind_a_good_nine(self):
        texts = mock_set()
        texts["tenth"] = ""
        self.assertTrue(CHECK.check_all(texts, self.page))

    def test_an_agent_of_the_table_with_no_file_fails(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                texts = mock_set()
                del texts[agent]
                self.assertOnly(CHECK.check_all(texts, self.page), agent, "agent file is missing")

    def test_the_command_line_names_a_new_agent_file(self):
        folder = self.write_files(dict(mock_set(), **{"new-agent": agent_text("developer")}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = CHECK.main(["--agents-dir", folder, "--linear-md", self.write_page()])
        self.assertEqual(code, 1)
        self.assertIn("FAIL new-agent: agent is not in the LINEAR_TOOLS table", out.getvalue())

    def write_files(self, texts):
        folder = os.path.join(self.guard_dir, "agents")
        os.makedirs(folder, exist_ok=True)
        for agent, text in texts.items():
            with open(os.path.join(folder, agent + ".md"), "w", encoding="utf-8") as handle:
                handle.write(text)
        return folder

    def write_page(self):
        path = os.path.join(self.guard_dir, "linear.md")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(self.page)
        return path


# ---- the paragraph -------------------------------------------------------------------------------------

class ParagraphMissing(CheckCase):
    def test_a_missing_paragraph_fails_for_every_agent(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                text = cut_paragraph(agent_text(agent))
                self.assertNotIn(CHECK.PARAGRAPH_START, text)
                self.assertOnly(self.check_one(agent, text), agent, "On Linear paragraph missing")

    def test_a_paragraph_written_twice_fails(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                text = agent_text(agent)
                text = text.replace("## Best Practices", "**On Linear.** A second one.\n\n## Best Practices")
                self.assertFailure(self.check_one(agent, text), agent, "2 lines start with")


class ParagraphPlace(CheckCase):
    def test_the_paragraph_before_on_kumiai_fails(self):
        for agent in AGENTS:
            if agent == "reviewer":
                continue
            with self.subTest(agent=agent):
                text = agent_text(agent, linear_first=True)
                # The Kumiai list now sits inside the Linear paragraph, so its items name no recipe too.
                self.assertFailure(self.check_one(agent, text), agent, "before the end of the On Kumiai step list")

    def test_the_reviewer_paragraph_before_rules_fails(self):
        text = agent_text("reviewer", linear_first=True)
        self.assertOnly(self.check_one("reviewer", text), "reviewer", "before `## Rules`")

    def test_the_reviewer_paragraph_after_another_section_fails(self):
        text = agent_text("reviewer", between="## Another section\n\nText.\n\n")
        self.assertOnly(self.check_one("reviewer", text), "reviewer", "not in or directly after `## Rules`")

    def test_the_reviewer_without_a_rules_heading_fails(self):
        text = agent_text("reviewer").replace("## Rules", "## Laws")
        self.assertOnly(self.check_one("reviewer", text), "reviewer", "no `## Rules` heading")

    def test_text_between_the_kumiai_list_and_the_paragraph_fails(self):
        text = agent_text("developer", between="Some other text.\n\n")
        self.assertOnly(self.check_one("developer", text), "developer", "not directly after the On Kumiai step list")

    def test_a_file_with_no_on_kumiai_paragraph_fails_for_a_builder(self):
        text = agent_text("developer").replace("**On Kumiai.**", "**On Something.**")
        self.assertOnly(self.check_one("developer", text), "developer", "no `**On Kumiai.**` paragraph")

    def test_the_paragraph_in_a_later_position_in_the_reviewer_rules_passes(self):
        text = agent_text("reviewer", between="3. **Another rule.**\n\n")
        self.assertEqual(self.check_one("reviewer", text), [])


class ParagraphWords(CheckCase):
    WORDS = (
        ("backend: linear", "backend: linear", "backend: other"),
        ("references/linear.md", "references/linear.md", "references/other.md"),
        ("FAILED — no Linear tool connected", EM_FAILED, "FAILED - no Linear tool connected"),
        (".guild/guild.db", GUILD_DB, ".guild/other.db"),
    )

    def test_a_paragraph_lacking_one_word_fails(self):
        for word, old, new in self.WORDS:
            for agent in AGENTS:
                with self.subTest(word=word, agent=agent):
                    text = replace_in_linear(agent_text(agent), old, new)
                    self.assertNotEqual(text, agent_text(agent))
                    self.assertFailure(self.check_one(agent, text), agent, "lacks `%s`" % word)

    def test_the_failed_line_uses_an_em_dash(self):
        """A plain hyphen is a different line (the design notes: stop lines use an em dash)."""
        text = replace_in_linear(agent_text("librarian"), EM_FAILED, "FAILED - no Linear tool connected")
        self.assertFailure(self.check_one("librarian", text), "librarian", "lacks `FAILED — no Linear tool connected`")

    def test_a_word_only_in_the_kumiai_paragraph_does_not_count(self):
        """`.guild/guild.db` is in the Kumiai paragraph too: the Linear paragraph must have its own."""
        text = replace_in_linear(agent_text("researcher"), GUILD_DB, "the local database")
        self.assertTrue(CHECK.PARAGRAPH_START in text and GUILD_DB in text)
        self.assertFailure(self.check_one("researcher", text), "researcher", "lacks `.guild/guild.db`")


class SharedSentences(CheckCase):
    SENTENCES = (
        ("opening", "OPENING"),
        ("tool split", "TOOL_SPLIT_SENTENCE"),
        ("keys", "KEYS_SENTENCE"),
        ("refusal", "REFUSAL_SENTENCE"),
        ("never-move", "NEVER_MOVE_SENTENCE"),
        ("last", "LAST_SENTENCE"),
    )

    def test_a_shared_sentence_removed_fails(self):
        for name, constant in self.SENTENCES:
            sentence = getattr(CHECK, constant)
            if constant == "OPENING":
                sentence = sentence[len("**On Linear.** "):]
            for agent in AGENTS:
                with self.subTest(sentence=name, agent=agent):
                    text = replace_in_linear(agent_text(agent), sentence, "", 1)
                    self.assertFailure(self.check_one(agent, text), agent, "shared %s sentence" % name)

    def test_the_needs_sentence_differs_for_the_reviewer(self):
        self.assertNotEqual(CHECK.needs_sentence("reviewer"), CHECK.needs_sentence("developer"))
        text = agent_text("reviewer")
        wrong = replace_in_linear(text, CHECK.needs_sentence("reviewer"), CHECK.NEEDS_SENTENCE)
        self.assertFailure(self.check_one("reviewer", wrong), "reviewer", "shared needs sentence")

    def test_the_needs_sentence_differs_for_the_researcher(self):
        self.assertNotEqual(CHECK.needs_sentence("researcher"), CHECK.needs_sentence("developer"))
        self.assertEqual(CHECK.needs_sentence("researcher"), CHECK.NEEDS_SENTENCE_RESEARCHER)
        text = agent_text("researcher")
        wrong = replace_in_linear(text, CHECK.needs_sentence("researcher"), CHECK.NEEDS_SENTENCE)
        self.assertFailure(self.check_one("researcher", wrong), "researcher", "shared needs sentence")

    def test_the_attribution_names_the_agent(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                self.assertIn(agent, CHECK.attribution_sentence(agent))
                other = "librarian" if agent != "librarian" else "researcher"
                text = replace_in_linear(agent_text(agent), CHECK.attribution_sentence(agent),
                                         CHECK.attribution_sentence(other))
                self.assertFailure(self.check_one(agent, text), agent, "shared attribution sentence")

    def test_the_reviewer_says_it_writes_nothing(self):
        self.assertIn("You write nothing to Linear", CHECK.attribution_sentence("reviewer"))
        for agent in AGENTS:
            if agent != "reviewer":
                self.assertNotIn("You write nothing to Linear", CHECK.attribution_sentence(agent))

    def test_the_text_before_the_step_list_must_end_with_the_failed_sentence(self):
        text = replace_in_linear(agent_text("developer"), CHECK.LIST_MARKER,
                                 "An extra line.\n\n" + CHECK.LIST_MARKER)
        self.assertOnly(self.check_one("developer", text), "developer", "does not end with the FAILED sentence")

    def test_a_key_of_the_other_backends_fails(self):
        for key in ("PROJ-123", "PLAN-4", "REQ-12", "GOAL-1", "ISSUE-9"):
            with self.subTest(key=key):
                text = replace_in_linear(agent_text("developer"), "(for example `ENG-12`)",
                                         "(for example `%s`)" % key)
                self.assertFailure(self.check_one("developer", text), "developer", "other backends", key)

    def test_a_linear_key_passes(self):
        self.assertIn("`ENG-12`", agent_text("developer"))
        self.assertEqual(self.check_one("developer", agent_text("developer")), [])


class StepList(CheckCase):
    def test_a_stale_recipe_name_fails_and_names_the_recipe(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                text = replace_in_linear(agent_text(agent), RECIPE_READS, "4.22 Daily reading")
                self.assertOnly(self.check_one(agent, text), agent, "recipe `4.22 Daily reading`",
                                "not a heading of linear.md")

    def test_a_heading_gone_from_the_page_fails_every_agent_that_names_it(self):
        self.page = page_text(without=(RECIPE_READS,))
        failures = CHECK.check_all(mock_set(), self.page)
        for agent in AGENTS:
            with self.subTest(agent=agent):
                self.assertFailure(failures, agent, "`%s`" % RECIPE_READS, "not a heading")

    def test_a_renamed_recipe_in_a_part_after_the_heading_is_still_checked(self):
        text = replace_in_linear(agent_text("developer"), RECIPE_BUILDER, "4.9 Claim and finish")
        self.assertFailure(self.check_one("developer", text), "developer", "`4.9 Claim and finish`")

    def test_a_heading_inside_a_code_fence_is_not_a_heading(self):
        self.assertNotIn("4.99 A heading inside a code fence", CHECK.recipe_headings(self.page))
        text = replace_in_linear(agent_text("developer"), RECIPE_READS, "4.99 A heading inside a code fence")
        self.assertFailure(self.check_one("developer", text), "developer", "not a heading of linear.md")

    def test_a_second_recipe_in_one_item_is_checked_too(self):
        text = replace_in_linear(agent_text("developer"), CHECK.RECIPES["comments"], "1.6 The comment grammer")
        self.assertFailure(self.check_one("developer", text), "developer", "`1.6 The comment grammer`")

    def test_an_item_that_names_no_recipe_fails(self):
        steps = ["- read the project: `get_project`", "- start (recipe `%s`)" % RECIPE_READS]
        text = replace_in_linear(agent_text("developer"), "- read the project: `get_project` (recipe `%s`)" % RECIPE_READS,
                                 steps[0])
        self.assertOnly(self.check_one("developer", text), "developer", "names no recipe")

    def test_a_recipe_not_in_the_fixed_form_names_none(self):
        text = replace_in_linear(agent_text("developer"), "(recipe `%s`)" % RECIPE_READS, "(see `%s`)" % RECIPE_READS)
        self.assertFailure(self.check_one("developer", text), "developer", "names no recipe")

    def test_a_wrapped_step_item_is_read_as_one_item(self):
        text = replace_in_linear(agent_text("developer"), "(recipe `%s`)" % RECIPE_READS,
                                 "\n  (recipe `%s`)" % RECIPE_READS)
        self.assertEqual(self.check_one("developer", text), [])

    def test_a_list_with_no_items_fails(self):
        text = agent_text("developer", paragraph=linear_paragraph("developer", steps=[]))
        self.assertFailure(self.check_one("developer", text), "developer", "step list has no items")

    def test_a_paragraph_with_no_step_list_fails(self):
        intro = linear_paragraph("developer").split(CHECK.LIST_MARKER)[0]
        text = agent_text("developer", paragraph=intro)
        self.assertFailure(self.check_one("developer", text), "developer", "has no `%s` list" % CHECK.LIST_MARKER)


class RecipeTable(CheckCase):
    def test_a_heading_gone_from_the_page_fails_the_table(self):
        for word, heading in CHECK.RECIPES.items():
            with self.subTest(recipe=word):
                failures = CHECK.check_recipe_table(page_text(without=(heading,)))
                self.assertEqual(len(failures), 1, failures)
                self.assertTrue(failures[0].startswith("module: "))
                self.assertIn(heading, failures[0])

    def test_a_section_number_gone_from_the_page_fails_the_table(self):
        for number in CHECK.SECTIONS:
            with self.subTest(section=number):
                gone = ["%s Section %s" % (number, number)]
                gone += [h for h in CHECK.RECIPES.values() if h.startswith(number + " ")]  # 1.6 is a recipe too
                failures = [m for m in CHECK.check_recipe_table(page_text(without=gone)) if "section" in m]
                self.assertEqual(len(failures), 1, failures)
                self.assertIn("section " + number, failures[0])

    def test_a_stale_recipe_in_the_module_table_is_found_by_the_command_line(self):
        page = os.path.join(self.guard_dir, "linear.md")
        with open(page, "w", encoding="utf-8") as handle:
            handle.write(page_text(without=(CHECK.RECIPES["stop"],)))
        folder = os.path.join(self.guard_dir, "agents")
        os.mkdir(folder)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = CHECK.main(["--agents-dir", folder, "--linear-md", page, "--agent", "none"])
        self.assertEqual(code, 1)
        self.assertIn("FAIL module: RECIPES['stop']", out.getvalue())


# ---- the command line ----------------------------------------------------------------------------------

class CommandLine(CheckCase):
    def setUp(self):
        super().setUp()
        self.folder = os.path.join(self.guard_dir, "agents")
        os.mkdir(self.folder)
        self.page_path = os.path.join(self.guard_dir, "linear.md")
        with open(self.page_path, "w", encoding="utf-8") as handle:
            handle.write(self.page)

    def put(self, agent, text):
        with open(os.path.join(self.folder, agent + ".md"), "w", encoding="utf-8") as handle:
            handle.write(text)

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = CHECK.main(["--agents-dir", self.folder, "--linear-md", self.page_path] + list(args))
        return code, out.getvalue().splitlines()

    def test_a_good_set_prints_nine_pass_lines_and_exits_zero(self):
        for agent, text in mock_set().items():
            self.put(agent, text)
        code, lines = self.run_main()
        self.assertEqual(code, 0, lines)
        self.assertEqual(sorted(lines), sorted("PASS " + a for a in AGENTS))

    def test_one_fault_prints_one_fail_line_for_that_agent_and_exits_one(self):
        for agent, text in mock_set().items():
            self.put(agent, text)
        entry = "mcp__linear__get_project"
        self.put("developer", agent_text("developer", tools_line("developer", without=(entry,))))
        code, lines = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual([l for l in lines if l.startswith("FAIL")],
                         ["FAIL developer: missing tool `%s` in tools" % entry])
        self.assertEqual(len([l for l in lines if l.startswith("PASS")]), 8)

    def test_agent_option_checks_only_the_named_agents(self):
        self.put("reviewer", agent_text("reviewer"))
        self.put("librarian", agent_text("librarian"))
        code, lines = self.run_main("--agent", "reviewer", "--agent", "librarian")
        self.assertEqual(code, 0, lines)
        self.assertEqual(lines, ["PASS reviewer", "PASS librarian"])

    def test_agent_option_with_no_file_fails(self):
        code, lines = self.run_main("--agent", "reviewer")
        self.assertEqual(code, 1)
        self.assertTrue(lines[0].startswith("FAIL reviewer: agent file is missing"), lines)

    def test_without_the_agent_option_a_missing_file_of_the_table_fails(self):
        for agent, text in mock_set().items():
            if agent != "strategist":
                self.put(agent, text)
        code, lines = self.run_main()
        self.assertEqual(code, 1)
        self.assertTrue(any(l.startswith("FAIL strategist: agent file is missing") for l in lines), lines)

    def test_show_tools_prints_the_entries_of_one_agent_and_checks_nothing(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                code, lines = self.run_main("--show-tools", agent)
                self.assertEqual(code, 0)
                self.assertEqual(len(lines), 1)
                entries = json.loads("[" + lines[0] + "]")
                self.assertEqual(entries, CHECK.linear_entries_for(agent))
                self.assertEqual(len(entries), 3 * len(CHECK.LINEAR_TOOLS[agent]))

    def test_show_tools_of_an_unknown_agent_fails(self):
        code, lines = self.run_main("--show-tools", "new-agent")
        self.assertEqual(code, 1)
        self.assertEqual(lines, ["FAIL new-agent: agent is not in the LINEAR_TOOLS table"])

    def test_an_unreadable_page_fails(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = CHECK.main(["--agents-dir", self.folder, "--linear-md", os.path.join(self.guard_dir, "none.md")])
        self.assertEqual(code, 1)
        self.assertIn("FAIL linear.md: cannot read", out.getvalue())

    def test_the_tools_pasted_by_show_tools_make_a_correct_tools_line(self):
        """The entries --show-tools prints, added after the old ones, give a line the check accepts."""
        for agent in AGENTS:
            with self.subTest(agent=agent):
                _code, lines = self.run_main("--show-tools", agent)
                old = ", ".join('"%s"' % e for e in CHECK.KUMIAI_BASELINE[agent])
                line = "tools: [%s, %s]" % (old, lines[0])
                self.assertEqual(CHECK.check_tools(agent, agent_text(agent, line)), [])


# ---- constraints ---------------------------------------------------------------------------------------

def listing(folder):
    """Every path under a folder with its size and modified time."""
    rows = []
    for root, _dirs, files in os.walk(folder):
        for name in sorted(files):
            path = os.path.join(root, name)
            info = os.stat(path)
            rows.append((path, info.st_size, info.st_mtime_ns))
        rows.append((root, 0, os.stat(root).st_mtime_ns))
    return sorted(rows)


class Constraints(CheckCase):
    """Criterion 10: no network, no process, no write, and fast."""

    def test_the_guard_refuses_a_socket_and_a_process_in_this_test(self):
        import socket
        import subprocess
        with self.assertRaises(guard.NetworkReached):
            socket.socket()
        with self.assertRaises(AssertionError):
            subprocess.Popen(["true"])
        self.popen.reset_mock()  # the refusal above is on purpose

    def test_a_full_run_of_the_real_files_writes_nothing(self):
        plugin = str(CHECK.PLUGIN_ROOT)
        before = {p: listing(os.path.join(plugin, p)) for p in ("agents", "evals/linear", "skills/check-in/scripts",
                                                                 "skills/warehouse/references")}
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(CHECK.main([]), 0)
            CHECK.main(["--show-tools", "librarian"])
            CHECK.main(["--agent", "reviewer"])
        CHECK._load_roster()  # a fresh load of roster.py must leave no bytecode behind
        after = {p: listing(os.path.join(plugin, p)) for p in before}
        self.assertEqual(before, after)

    def test_the_module_source_has_no_network_process_or_write_call(self):
        with open(CHECK_PATH, encoding="utf-8") as handle:
            code = handle.read()
        code = code.split('"""', 2)[2]  # leave the docstring out
        for word in ("import socket", "import subprocess", "urllib", "requests", "os.system", "Popen",
                     "write_text", "write_bytes", "open(", "mkdir", "unlink", "os.rename", "shutil"):
            with self.subTest(word=word):
                self.assertNotIn(word, code.replace("Path(path).read_text", ""))

    def test_the_module_takes_no_write_mode_open(self):
        with open(CHECK_PATH, encoding="utf-8") as handle:
            code = handle.read()
        self.assertIsNone(re.search(r"""open\([^)]*['"][wax+]""", code))

    def test_the_whole_check_over_the_real_and_mocked_files_is_fast(self):
        start = time.monotonic()
        for _ in range(5):
            CHECK.check_all(mock_set(), self.page)
            for agent in AGENTS:
                with open(os.path.join(str(CHECK.AGENTS_DIR), agent + ".md"), encoding="utf-8") as handle:
                    CHECK.check_agent(agent, handle.read(), self.page)
        self.assertLess(time.monotonic() - start, TIME_LIMIT_SECONDS)

    def test_this_test_module_makes_no_network_call_of_its_own(self):
        with open(os.path.abspath(__file__), encoding="utf-8") as handle:
            source = handle.read()
        for word in ("urllib", "requests", "curl", "socket.connect", "create_connection(", "http://", "https://"):
            with self.subTest(word=word):
                self.assertNotIn(word, source.replace('"%s"' % word, ""))


if __name__ == "__main__":
    unittest.main()
