"""Tests of the tool split of `references/linear.md` section 0.3 (REQ-127 criterion 5).

The rule: `orca linear` does everything it can. The Linear MCP tools are used only for what orca cannot do:
Projects, Initiatives, Documents, label creation, comments and status updates on a Project or an Initiative
(`projectId` or `initiativeId`), and the reads of the setup check and the recipes.

What is scanned: `references/linear.md`, `skills/check-in/references/board-linear.md`,
`skills/check-in/references/dispatch-prompts.md`, every `agents/*.md` and every `skills/*/SKILL.md`. Four kinds of
use are checked, and prose is never guessed:

    1. a prefixed name anywhere (`mcp__<server>__<tool>`): the server must be one of the three accepted prefixes
       of `fixtures/mcp-linear-tools.json`, and the tool must be an allowed MCP tool. A tool that orca can do, or a
       prefix that is none of the three, fails. A wildcard (`mcp__linear__*`) is allowed only on the
       `allowed-tools:` line of a skill, which grants a server and is not a call.
    2. a fenced MCP call (`tool {"param": ...}`): the tool must be allowed, and `save_comment`, `list_comments` and
       `save_status_update` must carry `projectId` or `initiativeId`.
    3. the bare word `save_issue` anywhere: it is never used (`orca linear save-issue` has a hyphen and is the orca
       command).
    4. every file that names a Linear tool is in the scan.

The checker is a function of a list of files, so the tests also plant faults in a temporary folder and read what it
says. Mutation check by hand: add `save_issue` to a scratch copy of `linear.md` and run with
`LINEAR_TEST_PAGE=<copy>`: the real-files test must fail.

Gap a mock cannot cover: the tool names were checked against the real tool list on 2026-12-10
(`test_linear_mcp_tool_tables.py`); the tools the run did not call, and the two other prefixes, stay unconfirmed.
"""
import glob
import os
import re
import shutil
import tempfile
import unittest

import linear_mock as mock

guard = mock.guard

TOOLS = mock.load_fixture("mcp-linear-tools.json")
PREFIXES = tuple(value for key, value in TOOLS["prefixes"].items() if not key.startswith("_"))
ALLOWED = set(TOOLS["tools"])
NOT_ALLOWED = set(TOOLS["not_allowed"]["tools"])
SCOPED = {tool: set(params) for tool, params in TOOLS["scoped_to_project_or_initiative"].items()}

TOKEN = re.compile(r"mcp__[A-Za-z0-9_*]+")
BARE_SAVE_ISSUE = re.compile(r"(?<![A-Za-z0-9_-])save_issue(?![A-Za-z0-9_-])")


def scanned_files(page=None):
    """The files the plan names, as {short name: path}. The page may be a scratch copy (LINEAR_TEST_PAGE)."""
    files = {"references/linear.md": page or mock.PAGE,
             "skills/check-in/references/board-linear.md": os.path.join(mock.SKILLS, "check-in", "references", "board-linear.md"),
             "skills/check-in/references/dispatch-prompts.md": os.path.join(mock.SKILLS, "check-in", "references", "dispatch-prompts.md")}
    for path in sorted(glob.glob(os.path.join(mock.AGENTS, "*.md"))):
        files["agents/" + os.path.basename(path)] = path
    for path in sorted(glob.glob(os.path.join(mock.SKILLS, "*", "SKILL.md"))):
        files["skills/%s/SKILL.md" % os.path.basename(os.path.dirname(path))] = path
    # The parts of the check-in skill kept in its references/ folder are read like its SKILL.md.
    for name in ("setup.md", "define-and-approve.md", "execute.md", "review.md", "goals-and-wrap-up.md", "cancel.md"):
        files["skills/check-in/references/" + name] = os.path.join(mock.SKILLS, "check-in", "references", name)
    return files


def server_of(token):
    """Split `mcp__<server>__<tool>` into (server prefix with trailing __, tool). The tool may be empty or `*`."""
    for prefix in PREFIXES:
        if token.startswith(prefix):
            return prefix, token[len(prefix):]
    return None, None


# Pages that are only about Linear: their fenced `tool {...}` blocks are Linear calls. The skills and the dispatch
# prompts also hold Kumiai calls of the same shape (`create_goal {...}`), so their fenced blocks are not read.
LINEAR_PAGES = {"references/linear.md", "skills/check-in/references/board-linear.md"}


def violations(files, fenced=None):
    """Every break of the split in {short name: path}. Each is a line `name:line: what`.

    `fenced` names the files whose fenced MCP calls are read (default: LINEAR_PAGES)."""
    fenced = LINEAR_PAGES if fenced is None else fenced
    found = []
    for name, path in files.items():
        text = mock.read(path)
        for number, line in enumerate(text.split("\n"), start=1):
            if BARE_SAVE_ISSUE.search(line):
                found.append("%s:%d: save_issue is never used (orca linear save-issue does it)" % (name, number))
            for token in TOKEN.findall(line):
                if "inear" not in token:
                    continue                                         # a Kumiai or other server
                prefix, tool = server_of(token)
                if prefix is None:
                    found.append("%s:%d: a Linear prefix that is none of the three accepted ones: %s" % (name, number, token))
                    continue
                if tool == "" or tool.startswith("<"):
                    continue                                         # the bare prefix, as 0.2 writes it
                if tool == "*":
                    if not line.startswith("allowed-tools:") and not line.startswith("tools:"):
                        found.append("%s:%d: a whole-server wildcard outside allowed-tools: %s" % (name, number, token))
                    elif line.startswith("tools:"):
                        found.append("%s:%d: a whole-server wildcard in the tools of an agent: %s" % (name, number, token))
                    continue
                if tool in NOT_ALLOWED:
                    found.append("%s:%d: the MCP tool %s does what orca linear does, so orca must be used: %s" % (name, number, tool, token))
                elif tool not in ALLOWED:
                    found.append("%s:%d: the MCP tool %s is not in the list of allowed tools: %s" % (name, number, tool, token))
        if name in fenced:
            for block in mock.fenced_blocks(path):
                for call in mock.mcp_calls(block):
                    where = "%s:%d" % (name, call.line)
                    if call.tool in NOT_ALLOWED:
                        found.append("%s: the fenced MCP call %s does what orca linear does" % (where, call.tool))
                    elif call.tool not in ALLOWED:
                        found.append("%s: the fenced MCP call %s is not an allowed tool" % (where, call.tool))
                    elif call.tool in SCOPED and not (set(call.params) & {"projectId", "initiativeId"}):
                        found.append("%s: %s without projectId or initiativeId" % (where, call.tool))
    return found


class TestToolSplitOnTheRealFiles(guard.GuardedTestCase):
    def test_no_file_uses_an_mcp_tool_for_what_orca_can_do(self):
        self.assertEqual(violations(scanned_files()), [])

    def test_the_scan_holds_the_pages_the_nine_agents_and_the_skills_that_name_a_linear_tool(self):
        files = scanned_files()
        named = [name for name, path in files.items()
                 if re.search(r"mcp__[A-Za-z0-9_]*[Ll]inear|save_issue|save_comment|orca linear", mock.read(path))]
        for expected in ("references/linear.md", "skills/check-in/references/board-linear.md",
                         "skills/check-in/references/dispatch-prompts.md", "skills/check-in/SKILL.md",
                         "skills/shift/SKILL.md", "skills/warehouse/SKILL.md"):
            self.assertIn(expected, named)
        agents = [name for name in named if name.startswith("agents/")]
        self.assertEqual(len(agents), 9, "the nine agent files each name a Linear tool: %s" % agents)

    def test_the_three_prefixes_of_the_table_are_the_three_of_linear_md_0_2(self):
        text = mock.section_text(mock.PAGE, "0.2")
        self.assertEqual(sorted(PREFIXES), ["mcp__claude_ai_Linear__", "mcp__linear__", "mcp__plugin_guild_linear__"])
        for prefix in PREFIXES:
            self.assertIn(prefix + "<tool>", text)

    def test_every_allowed_tool_is_used_in_the_files_or_is_a_known_read(self):
        # A tool in the table that nothing names would be a table that drifted from the page.
        used = set()
        for path in scanned_files().values():
            used |= set(re.findall(r"\b(" + "|".join(sorted(ALLOWED)) + r")\b", mock.read(path)))
        self.assertEqual(sorted(ALLOWED - used), [], "tools in mcp-linear-tools.json that no file names")

    def test_every_orca_command_the_recipes_use_is_in_the_frozen_table(self):
        table = {c["command"] for c in mock.load_fixture("orca-linear-commands.json")["commands"]}
        for block in mock.fenced_blocks(mock.PAGE):
            for call in mock.orca_calls(block):
                command = " ".join(call.argv[:3]) if " ".join(call.argv[:3]) in table else " ".join(call.argv[:2])
                self.assertIn(command, table)


class TestTheCheckerNoticesEachFault(guard.GuardedTestCase):
    """Plant one fault in a temporary folder and read what the checker says."""

    def setUp(self):
        super().setUp()
        self.work = tempfile.mkdtemp(prefix="linear-split-")
        self.addCleanup(shutil.rmtree, self.work, True)

    def file(self, name, text):
        path = os.path.join(self.work, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return {name: path}

    def violations_of(self, text, name="page.md"):
        files = self.file(name, text)
        return violations(files, fenced=set(files))

    def test_a_clean_page_has_no_violation(self):
        clean = "Use `mcp__plugin_guild_linear__get_project`.\n\n```json\nsave_comment {\"projectId\": \"p\", \"body\": \"b\"}\n```\n"
        self.assertEqual(self.violations_of(clean), [])

    def test_save_issue_anywhere_fails_and_the_orca_command_does_not(self):
        self.assertEqual(self.violations_of("Never call `orca linear save-issue` with an MCP tool.\n"), [])
        found = self.violations_of("Then call `save_issue` to move the plan.\n")
        self.assertEqual(len(found), 1)
        self.assertIn("save_issue is never used", found[0])

    def test_a_save_comment_without_project_or_initiative_fails(self):
        found = self.violations_of("```json\nsave_comment {\"issueId\": \"ENG-1\", \"body\": \"b\"}\n```\n")
        self.assertEqual(len(found), 1)
        self.assertIn("without projectId or initiativeId", found[0])

    def test_a_status_update_on_an_initiative_passes_and_without_a_target_fails(self):
        ok = "```json\nsave_status_update {\"initiativeId\": \"i\", \"body\": \"b\"}\n```\n"
        self.assertEqual(self.violations_of(ok), [])
        bad = "```json\nsave_status_update {\"body\": \"b\"}\n```\n"
        self.assertEqual(len(self.violations_of(bad)), 1)

    def test_an_mcp_tool_that_orca_can_do_fails_in_a_fenced_call_and_in_a_prefixed_name(self):
        fenced = self.violations_of("```json\nlist_issue_statuses {\"team\": \"ENG\"}\n```\n")
        self.assertEqual(len(fenced), 1)
        self.assertIn("does what orca linear does", fenced[0])
        prefixed = self.violations_of("tools: [\"mcp__linear__list_issues\"]\n", name="agent.md")
        self.assertEqual(len(prefixed), 1)
        self.assertIn("orca must be used", prefixed[0])

    def test_each_issue_level_need_is_refused_when_planted_as_an_mcp_tool(self):
        for tool in ("get_issue", "list_issues", "create_issue", "create_issue_relation", "list_issue_labels",
                     "create_attachment", "get_attachment"):
            found = self.violations_of("Use mcp__plugin_guild_linear__%s now.\n" % tool)
            self.assertEqual(len(found), 1, tool)
            self.assertIn("orca must be used", found[0])

    def test_a_fourth_prefix_fails_and_the_three_accepted_ones_pass(self):
        for prefix in PREFIXES:
            self.assertEqual(self.violations_of("`%sget_project`\n" % prefix), [], prefix)
        for bad in ("mcp__other_linear__get_project", "mcp__claude_ai_linear__get_project", "mcp__linear_server__get_project"):
            found = self.violations_of("`%s`\n" % bad)
            self.assertEqual(len(found), 1, bad)
            self.assertIn("none of the three accepted", found[0])

    def test_a_kumiai_server_is_not_a_linear_prefix(self):
        self.assertEqual(self.violations_of("`mcp__plugin_guild_kumiai__create_issue`\n"), [])

    def test_a_wildcard_is_allowed_only_on_the_allowed_tools_line_of_a_skill(self):
        self.assertEqual(self.violations_of("allowed-tools: Bash(orca linear *), mcp__linear__*\n"), [])
        agent = self.violations_of("tools: [\"Read\", \"mcp__linear__*\"]\n", name="agent.md")
        self.assertEqual(len(agent), 1)
        self.assertIn("wildcard in the tools of an agent", agent[0])
        prose = self.violations_of("Grant mcp__linear__* to everyone.\n")
        self.assertEqual(len(prose), 1)

    def test_an_unknown_tool_name_under_an_accepted_prefix_fails(self):
        found = self.violations_of("`mcp__linear__make_coffee`\n")
        self.assertEqual(len(found), 1)
        self.assertIn("not in the list of allowed tools", found[0])


if __name__ == "__main__":
    unittest.main()
