"""Unit tests of the recipe consistency check: what it finds in a page (REQ-163 criteria 1 to 5, 8).

Each test takes the clean page `fixtures/recipe-check/linear-good.md`, plants one fault, runs `run()` of
`scripts/linear-recipe-check.py` in this process and reads the lines it prints. The answer of `orca
agent-context --json` and the MCP tool list are the mocked fixtures of the same folder, so no test runs
Orca, calls an MCP tool or reaches the network. The comment and title parsers are the ones of the helper
script `linear_board.py`, used as the check uses them; a stub parser stands in only where a test needs a
parser that reads a line differently.

Gap a mock cannot cover: the real shape of `orca agent-context --json` (the fixture is hand-made) and the
real list of Linear MCP tools. See `linear_recipe_check_cases.py`.
"""
import unittest

import linear_recipe_check_cases as cases
import linear_test_guard as guard


class CleanPage(guard.GuardedTestCase):
    """A page with no fault gives no defect."""

    def test_clean_page_has_no_defect_and_exit_zero(self):
        lines, code = cases.check(cases.good_text())
        self.assertEqual(code, 0)
        self.assertEqual(cases.defects(lines), [])
        self.assertEqual(cases.warnings(lines), [])

    def test_summary_counts_of_the_clean_page(self):
        lines, _code = cases.check(cases.good_text())
        self.assertEqual(
            cases.summary(lines),
            "checked: 7 orca commands, 21 flags, 4 MCP calls, 4 comment lines, 1 titles, 10 names; "
            "0 defects, 0 warnings")

    def test_recipes_with_no_call_are_listed(self):
        """Criterion 8: a recipe of prose only, and a recipe with an `sh` block only, are named."""
        lines, _code = cases.check(cases.good_text())
        self.assertIn("recipes with no call: 4.11, 4.12", lines)

    def test_every_recipe_has_a_call_prints_none(self):
        text = cases.plant(cases.good_text(), "Nothing is called here. The owner reads the dashboard and decides.",
                           "```bash\norca linear issue <PLAN> --json\n```\n\nReturns: the issue.")
        text = cases.plant(text, "```sh\npython3 -I scripts/linear_board.py < board.json\n```",
                           "```bash\norca linear issue <PLAN> --json\n```\n\nReturns: the issue.")
        lines, code = cases.check(text)
        self.assertEqual(code, 0)
        self.assertIn("recipes with no call: none", lines)

    def test_output_is_only_defects_warnings_notes_and_two_summary_lines(self):
        text = cases.plant(cases.good_text(), "orca linear status set <PLAN>", "orca linear status put <PLAN>")
        lines, _code = cases.check(text, context=None)
        for line in lines:
            self.assertRegex(line, r"^(defect |warning |skipped: |recipes with no call: |checked: )", line)
        self.assertTrue(lines[-1].startswith("checked: "))
        self.assertTrue(lines[-2].startswith("recipes with no call: "))


class ExtractReading(guard.GuardedTestCase):
    """How the page is cut into blocks (the check reads fenced blocks of sections 2 to 4 only)."""

    def test_blocks_carry_recipe_language_and_following_line(self):
        blocks, _prose = cases.load_script().extract(cases.good_text())
        by_recipe = {(block.recipe, block.lang): block for block in blocks}
        self.assertIn(("4.2", "bash"), by_recipe)
        self.assertTrue(by_recipe[("4.2", "bash")].after.startswith("Returns:"))
        self.assertIn(("4.8", "json"), by_recipe)
        self.assertIn(("4.12", "sh"), by_recipe)
        self.assertIn(("4.12", "text"), by_recipe)

    def test_blocks_outside_sections_2_to_4_are_not_read(self):
        blocks, _prose = cases.load_script().extract(cases.good_text())
        self.assertNotIn("regex", {block.lang for block in blocks})  # the 1.7 expression is section 1

    def test_a_longer_fence_holds_a_shorter_fence_inside(self):
        text = "## 4. Recipes\n\n### 4.1 A\n\n````text\n```bash\norca linear x\n```\n````\n"
        blocks, _prose = cases.load_script().extract(text)
        self.assertEqual([block.lang for block in blocks], ["text"])
        self.assertIn("orca linear x", blocks[0].text)

    def test_an_indented_fence_is_read_and_unindented(self):
        text = "## 4. Recipes\n\n### 4.1 A\n\n- an item\n\n  ```bash\n  orca linear issue <PLAN>\n  ```\n"
        blocks, _prose = cases.load_script().extract(text)
        self.assertEqual(len(blocks), 1)
        self.assertEqual(blocks[0].text, "orca linear issue <PLAN>")

    def test_recipe_headings_are_the_numbers_of_section_4(self):
        headings = cases.load_script().recipe_headings(cases.good_text())
        self.assertEqual(headings[0], "4.1")
        self.assertEqual(headings[-1], "4.16")
        self.assertEqual(len(headings), 13)


class OrcaCommands(guard.GuardedTestCase):
    """Criterion 1: every `orca linear` line against agent-context."""

    def test_unknown_subcommand_is_one_defect_that_names_the_recipe(self):
        text = cases.plant(cases.good_text(), "orca linear status set <PLAN>", "orca linear status put <PLAN>")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith("defect 4.2: bash: unknown subcommand"), found[0])

    def test_unknown_flag_is_one_defect_that_names_the_recipe_and_the_flag(self):
        text = cases.plant(cases.good_text(), "--to '<status_done>' --json", "--into '<status_done>' --json")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith("defect 4.2: bash:"), found[0])
        self.assertIn("has no flag --into", found[0])

    def test_a_flag_written_with_equals_is_read_by_its_name(self):
        text = cases.plant(cases.good_text(), "--to '<status_done>'", "--to='<status_done>'")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        text = cases.plant(cases.good_text(), "--to '<status_done>'", "--into='<status_done>'")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("has no flag --into", cases.defects(lines)[0])

    def test_one_defect_for_each_fault_of_each_recipe(self):
        text = cases.plant(cases.good_text(), "orca linear status set <PLAN>", "orca linear status put <PLAN>")
        text = cases.plant(text, "--type blocks", "--kind blocks")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(line.split(":")[0] for line in found), ["defect 4.2", "defect 4.5"])

    def test_placeholders_are_read_as_plain_words(self):
        """`<team>`, `<PLAN>`, `<REQ>` and a placeholder inside a value make no defect."""
        text = cases.plant(cases.good_text(), "--title 'A plan'", "--title '<PLAN> and <a longer placeholder>'")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_repeated_flag_that_the_command_allows_is_not_a_defect(self):
        """`create` lists `label` in `repeatableFlags`; `label set` writes `--label <name>...` in its usage."""
        lines, code = cases.check(cases.good_text())
        self.assertEqual(code, 0)
        context = cases.context()
        create = next(entry for entry in context["commands"] if entry["path"] == ["linear", "create"])
        label_set = next(entry for entry in context["commands"] if entry["path"] == ["linear", "label", "set"])
        self.assertIn("label", create["repeatableFlags"])
        self.assertNotIn("repeatableFlags", label_set)
        self.assertEqual(cases.load_script().repeatable_flags(label_set), {"label"})

    def test_a_flag_repeated_where_the_command_takes_it_once_is_a_defect(self):
        text = cases.plant(cases.good_text(), "--to '<status_done>' --json", "--to '<status_done>' --to '<status_done>'")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("takes --to only once", found[0])

    def test_a_heredoc_that_feeds_body_file_makes_no_false_failure(self):
        """The recipe 4.3 is a heredoc after `--body-file -`; its body, even with `--` words, is not read."""
        text = cases.plant(cases.good_text(), "guild:log <agent> <time> <text>",
                           "guild:log <agent> <time> use --bogus and orca linear nothing here")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_heredoc_with_a_quoted_or_dashed_marker_is_skipped_too(self):
        script = cases.load_script()
        for marker in ("<<EOF", "<<'EOF'", '<<"EOF"', "<<-EOF"):
            commands, others = script.command_lines(
                "orca linear comment add <PLAN> --body-file - %s\n--bogus line\nEOF" % marker)
            self.assertEqual(len(commands), 1, marker)
            self.assertEqual(others, [], marker)
            self.assertNotIn("--bogus", commands[0])

    def test_two_orca_commands_in_one_pipeline_are_one_command_line(self):
        """The check reads the command line, not the shell around it: a pipe ends the command."""
        text = cases.plant(
            cases.good_text(),
            "orca linear issue <PLAN> --comments --relations --json | python3 -I scripts/linear_board.py",
            "orca linear issue <PLAN> --json | orca linear comment add <REQ> --body-file -")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        self.assertTrue(cases.summary(lines).startswith("checked: 7 orca commands, "), cases.summary(lines))

    def test_a_pipe_a_redirect_and_a_chain_end_the_flag_list(self):
        script = cases.load_script()
        for tail in ("| jq .", "> out.txt", "&& echo done", "; echo done"):
            words = script.tokens_of("orca linear issue <PLAN> --json " + tail)
            self.assertEqual(words, ["orca", "linear", "issue", script.HOLE, "--json"], tail)

    def test_a_line_continued_with_a_backslash_is_one_command(self):
        script = cases.load_script()
        commands, others = script.command_lines("orca linear create --team <team> \\\n  --title x \\\n  --json\n")
        self.assertEqual(len(commands), 1)
        self.assertIn("--title x", commands[0])
        self.assertIn("--json", commands[0])
        self.assertEqual(others, [])

    def test_a_bash_block_with_no_orca_command_is_a_defect(self):
        text = cases.plant(cases.good_text(), "orca linear relation add <PLAN> <REQ> --type blocks", "echo hello")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 4.5: bash:") and "no `orca linear` command" in line
                            for line in found), found)

    def test_a_bash_block_with_two_commands_is_a_defect(self):
        text = cases.plant(cases.good_text(), "orca linear relation add <PLAN> <REQ> --type blocks",
                           "orca linear relation add <PLAN> <REQ> --type blocks\n"
                           "orca linear relation add <REQ> <PLAN> --type blocks")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 4.5:") and "holds 2 commands" in line
                            for line in cases.defects(lines)))

    def test_a_bash_block_with_another_shell_line_is_a_defect(self):
        text = cases.plant(cases.good_text(), "orca linear relation add <PLAN> <REQ> --type blocks",
                           "export X=1\norca linear relation add <PLAN> <REQ> --type blocks")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any("not an orca call: export X=1" in line for line in cases.defects(lines)))

    def test_a_call_in_an_sh_block_is_a_layout_defect(self):
        text = cases.plant(cases.good_text(), "python3 -I scripts/linear_board.py < board.json",
                           "orca linear issue <PLAN> --json")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 4.12: layout:") and "`sh` block" in line
                            for line in cases.defects(lines)), cases.defects(lines))


class McpCalls(guard.GuardedTestCase):
    """Criterion 2: every `json` block against the list of MCP tools."""

    def test_unknown_tool_is_a_defect_with_the_date_of_the_list(self):
        text = cases.plant(cases.good_text(), 'save_project {"name"', 'save_frobnicate {"name"')
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith("defect 4.8: json:"), found[0])
        self.assertIn("`save_frobnicate` is not on the list of Linear MCP tools", found[0])
        self.assertIn("read 2026-12-10", found[0])

    def test_a_tool_that_orca_can_do_is_a_defect(self):
        for tool in ("save_issue", "get_issue", "list_issues"):
            text = cases.plant(cases.good_text(), 'save_project {"name"', tool + ' {"name"')
            lines, code = cases.check(text)
            found = cases.defects(lines)
            self.assertEqual(code, 1, tool)
            self.assertEqual(len(found), 1, tool)
            self.assertIn("`%s` is a tool that `orca linear` does" % tool, found[0])

    def test_a_comment_with_a_project_id_or_an_initiative_id_passes(self):
        lines, code = cases.check(cases.good_text())  # 4.9 has projectId, 4.10 has initiativeId
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_comment_on_an_issue_is_a_defect(self):
        text = cases.plant(cases.good_text(), '{"projectId": "<project>", "body": "guild:approved',
                           '{"issueId": "ENG-1", "body": "guild:approved')
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 2)
        self.assertTrue(all(line.startswith("defect 4.9: json:") for line in found), found)
        self.assertTrue(any("allowed only on a Project or an Initiative" in line for line in found))
        self.assertTrue(any("on an issue is an `orca linear` job" in line for line in found))

    def test_a_status_update_on_a_project_passes_and_without_a_target_fails(self):
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           'save_status_update {"projectId": "<project>", "body": "ok"}')
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           'save_status_update {"body": "ok"}')
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("allowed only on a Project or an Initiative", cases.defects(lines)[0])

    def test_arguments_that_are_not_json_are_a_defect(self):
        text = cases.plant(cases.good_text(), '"state": "Planned"}', '"state": "Planned"')
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 4.8: json:") and "not one JSON object" in line
                            for line in cases.defects(lines)))

    def test_arguments_that_are_a_list_are_a_defect(self):
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           'save_project ["a"]')
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any("not one JSON object" in line for line in cases.defects(lines)))

    def test_a_block_with_no_tool_name_is_a_defect(self):
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           '{"name": "A project"}')
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any("does not start with a tool name" in line for line in cases.defects(lines)))

    def test_a_tool_with_no_arguments_passes(self):
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           "list_projects")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_the_mocked_lists_decide_not_the_real_list(self):
        """A tool of the real list is refused when the mocked list lacks it: the check reads its input."""
        text = cases.plant(cases.good_text(), 'save_project {"name"', 'get_user {"name"')
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("`get_user` is not on the list", cases.defects(lines)[0])
        extended = cases.tools()
        extended["tools"].append("get_user")
        lines, code = cases.check(text, tools=extended)
        self.assertEqual((code, cases.defects(lines)), (0, []))


class ReturnsLines(guard.GuardedTestCase):
    def test_a_call_block_with_no_returns_line_is_a_defect(self):
        text = cases.plant(cases.good_text(), "Returns: the new state.\n", "")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith("defect 4.2: layout:"), found[0])
        self.assertIn("no `Returns:` line", found[0])

    def test_blank_lines_before_the_returns_line_are_allowed(self):
        text = cases.plant(cases.good_text(), "```\n\nReturns: the new state.", "```\n\n\n\nReturns: the new state.")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_blocks_that_are_not_calls_need_no_returns_line(self):
        lines, code = cases.check(cases.good_text())  # the `sh` and `text` blocks of 4.12 have none
        self.assertEqual((code, cases.defects(lines)), (0, []))


class CommentLines(guard.GuardedTestCase):
    """Criterion 3: every `guild:` comment line against the helper's comment parser."""

    def test_a_line_the_parser_refuses_is_a_defect(self):
        text = cases.plant(cases.good_text(), "guild:claim developer-svelte 2026-12-10T09:00:00Z",
                           "guild:claim developer-svelte yesterday")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith("defect 4.12: comment:"), found[0])
        self.assertIn("refuses the line", found[0])

    def test_a_line_with_no_agent_is_refused(self):
        text = cases.plant(cases.good_text(), "guild:claim developer-svelte 2026-12-10T09:00:00Z",
                           "guild:claim 2026-12-10T09:00:00Z extra words")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("refuses the line", cases.defects(lines)[0])

    def test_an_unknown_kind_is_a_defect(self):
        text = cases.plant(cases.good_text(), "guild:claim developer-svelte 2026-12-10T09:00:00Z",
                           "guild:frobnicate developer-svelte 2026-12-10T09:00:00Z")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("the kind `frobnicate` is not a kind", found[0])

    def test_a_kind_the_fixture_does_not_define_is_a_defect(self):
        """The helper knows the kind, but the foundation's sample fixture has none of it."""
        sample = cases.fixture()
        sample["comments"] = [item for item in sample["comments"] if item["expect"]["kind"] != "approved"]
        lines, code = cases.check(cases.good_text(), fixture=sample)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 4.9:") and "the kind `approved`" in line for line in found), found)

    def test_a_line_the_parser_reads_as_another_kind_is_a_defect(self):
        real = cases.load_helper().parse_comment

        def other_kind(row):
            parsed = real(row)
            if hasattr(parsed, "kind") and parsed.kind == "claim":
                return parsed._replace(kind="log")
            return parsed

        helper = cases.helper_with(parse_comment=other_kind)
        sample = cases.fixture()
        sample["comments"] = []  # keep the fixture check out of this case
        lines, code = cases.check(cases.good_text(), helper=helper, fixture=sample)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("the helper parser reads kind `log`, not `claim`", found[0])

    def test_a_parser_that_no_longer_agrees_with_the_fixture_is_a_defect(self):
        sample = cases.fixture()
        sample["comments"][0]["expect"] = dict(sample["comments"][0]["expect"], agent="someone-else")
        lines, code = cases.check(cases.good_text(), fixture=sample)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith("defect fixture:"), found[0])

    def test_the_real_fixture_agrees_with_the_real_parser(self):
        lines, _code = cases.check(cases.good_text())
        self.assertFalse([line for line in lines if line.startswith("defect fixture")])

    def test_a_line_in_a_json_body_is_read(self):
        text = cases.plant(cases.good_text(), "guild:approved <agent> <time> user",
                           "guild:approved <agent> yesterday user")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 4.9: comment:") for line in cases.defects(lines)))

    def test_a_line_in_inline_code_is_read(self):
        text = cases.plant(cases.good_text(), "The recipes below follow the layout rule of section 4.",
                           "A sample is `guild:claim orchestrator yesterday` in a sentence.")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 3.1: comment:") for line in cases.defects(lines)))

    def test_a_mention_of_the_grammar_is_not_a_comment_line(self):
        text = cases.plant(cases.good_text(), "The recipes below follow the layout rule of section 4.",
                           "The form is `guild:<kind> <agent> <time> <text>` and the prefix is `guild:`.")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        self.assertTrue(cases.summary(lines).count("4 comment lines"), cases.summary(lines))

    def test_placeholders_in_a_comment_line_are_filled_with_plain_words(self):
        text = cases.insert_before(cases.good_text(), "### 4.16 Doc write",
                                   cases.text_block("guild:log <agent> <time> <text>",
                                                    "guild:release <agent> <time>"))
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_move_must_read_from_arrow_to(self):
        text = cases.insert_before(cases.good_text(), "### 4.16 Doc write",
                                   cases.text_block("guild:move orchestrator 2026-12-10T09:00:00Z open done"))
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any("a move reads `<from> -> <to>`" in line for line in cases.defects(lines)))

    def test_a_move_between_guild_status_words_passes_and_a_made_up_word_fails(self):
        good = cases.insert_before(cases.good_text(), "### 4.16 Doc write",
                                   cases.text_block("guild:move orchestrator 2026-12-10T09:00:00Z open -> in-progress",
                                                    "guild:move <agent> <time> <from> -> <to>"))
        lines, code = cases.check(good)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        bad = cases.insert_before(cases.good_text(), "### 4.16 Doc write",
                                  cases.text_block("guild:move orchestrator 2026-12-10T09:00:00Z open -> shipped"))
        lines, code = cases.check(bad)
        self.assertEqual(code, 1)
        self.assertTrue(any("`shipped` is not a guild status word" in line for line in cases.defects(lines)))

    def test_a_reopened_line_must_name_a_guild_status_word(self):
        bad = cases.insert_before(cases.good_text(), "### 4.16 Doc write",
                                  cases.text_block("guild:reopened orchestrator 2026-12-10T09:00:00Z shipped"))
        lines, code = cases.check(bad)
        self.assertEqual(code, 1)
        self.assertTrue(any("`shipped` is not a guild status word" in line for line in cases.defects(lines)))
        good = cases.insert_before(cases.good_text(), "### 4.16 Doc write",
                                   cases.text_block("guild:reopened orchestrator 2026-12-10T09:00:00Z done"))
        lines, code = cases.check(good)
        self.assertEqual((code, cases.defects(lines)), (0, []))


class TitleLines(guard.GuardedTestCase):
    """Criterion 4: every worked Document title of 4.16 to 4.18 against the helper's title parser."""

    TITLE = "[decision][auth, sessions] Session store"

    def test_a_title_the_parser_refuses_is_a_defect(self):
        for bad in ("[decision][Auth Sessions] Session store", "[note][auth] Session store",
                    "[decision][auth,sessions] Session store"):
            text = cases.plant(cases.good_text(), self.TITLE, bad)
            lines, code = cases.check(text)
            found = cases.defects(lines)
            self.assertEqual(code, 1, bad)
            self.assertEqual(len(found), 1, bad)
            self.assertTrue(found[0].startswith("defect 4.16: title:"), found[0])
            self.assertIn("refuses the title", found[0])

    def test_a_title_the_parser_reads_differently_is_a_defect(self):
        def other_keywords(title):
            return {"ok": True, "kind": "decision", "keywords": ["auth"], "title": "Session store"}

        helper = cases.helper_with(parse_title=other_keywords)
        lines, code = cases.check(cases.good_text(), helper=helper)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("the helper reads the title as [decision][auth] Session store", found[0])

    def test_a_title_with_a_different_kind_is_read_differently(self):
        def other_kind(title):
            return {"ok": True, "kind": "reference", "keywords": ["auth", "sessions"], "title": "Session store"}

        lines, code = cases.check(cases.good_text(), helper=cases.helper_with(parse_title=other_kind))
        self.assertEqual(code, 1)
        self.assertIn("reads the title as [reference]", cases.defects(lines)[0])

    def test_the_template_is_not_a_worked_example(self):
        text = cases.insert_before(cases.good_text(), "A worked example title:",
                                   "The form is `[kind][keyword, keyword] Title`.")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        self.assertIn("1 titles", cases.summary(lines))

    def test_a_title_outside_4_16_to_4_18_is_not_checked(self):
        text = cases.insert_before(cases.good_text(), "### 4.16 Doc write",
                                   cases.text_block("[decision][Auth Sessions] Not a recipe title"))
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_title_in_inline_code_of_4_16_is_checked(self):
        text = cases.plant(cases.good_text(), "A worked example title:",
                           "A bad one is `[decision][Auth Sessions] Bad`. A worked example title:")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("refuses the title", cases.defects(lines)[0])

    def test_a_placeholder_in_a_title_is_filled_with_a_plain_word(self):
        text = cases.plant(cases.good_text(), self.TITLE, "[decision][<keyword>, sessions] <Title>")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_title_expression_of_the_page_that_differs_from_the_helper_is_a_defect(self):
        text = cases.plant(cases.good_text(), "|runbook|reference)", "|runbook)")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 1.7:") and "differ" in line for line in cases.defects(lines)))


class Names(guard.GuardedTestCase):
    """Criterion 5: every status and label name against the foundation's mapping."""

    def test_a_status_placeholder_that_is_not_a_key_is_a_defect(self):
        text = cases.plant(cases.good_text(), "<status_done>", "<status_bogus>")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("`<status_bogus>` is not a key of the linear: block", found[0])

    def test_a_label_placeholder_that_is_not_a_key_is_a_defect(self):
        text = cases.plant(cases.good_text(), "<label_kind_build>", "<label_kind_made_up>")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("`<label_kind_made_up>` is not a key", cases.defects(lines)[0])

    def test_a_default_status_word_in_a_call_is_a_defect(self):
        text = cases.plant(cases.good_text(), "--to '<status_done>'", "--to Done")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("the default status word `Done` is written", found[0])

    def test_a_status_that_is_not_in_the_mapping_is_a_defect(self):
        text = cases.plant(cases.good_text(), "--to '<status_done>'", "--to Shipped")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("`Shipped` is not a status of the foundation's mapping", cases.defects(lines)[0])

    def test_a_project_status_in_a_json_call_must_be_in_the_mapping(self):
        text = cases.plant(cases.good_text(), '"state": "Planned"', '"state": "Shipped"')
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertTrue(cases.defects(lines)[0].startswith("defect 4.8: name:"), cases.defects(lines))
        text = cases.plant(cases.good_text(), '"state": "Planned"', '"state": "Completed"')
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_label_that_is_not_in_the_list_is_a_defect(self):
        text = cases.plant(cases.good_text(), "--label review-finding", "--label made-up-label")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("`made-up-label` is not a label of the foundation's list", found[0])

    def test_a_capability_label_with_any_name_after_the_prefix_passes(self):
        text = cases.plant(cases.good_text(), "--label capability-svelte", "--label capability-anything-at-all")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_labels_in_a_json_call_are_checked(self):
        good = cases.plant(cases.good_text(), '"state": "Planned"', '"state": "Backlog", "labels": ["proposed"]')
        lines, code = cases.check(good)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        bad = cases.plant(cases.good_text(), '"state": "Planned"', '"labels": ["proposed", "bogus-label"]')
        lines, code = cases.check(bad)
        self.assertEqual(code, 1)
        self.assertIn("`bogus-label` is not a label", cases.defects(lines)[0])

    def test_the_project_status_in_review_is_a_state_of_a_save_project_call(self):
        for state in ("In Review", "<status_project_in_review>"):
            text = cases.plant(cases.good_text(), '"state": "Planned"', '"state": "%s"' % state)
            lines, code = cases.check(text)
            self.assertEqual((code, cases.defects(lines)), (0, []), state)

    def test_the_old_label_for_human_review_in_a_labels_list_is_a_defect(self):
        # the old label of human review: it is removed, with no fallback (the Project status In Review replaces it)
        for spelling in ("for-human-review", "For-Human-Review", "FOR_HUMAN_REVIEW"):
            text = cases.plant(cases.good_text(), '"state": "Planned"',
                               '"labels": ["proposed", "%s"]' % spelling)
            lines, code = cases.check(text)
            found = cases.defects(lines)
            self.assertEqual(code, 1, spelling)
            self.assertEqual(len(found), 1, spelling)
            self.assertIn("`%s` is the old label of human review" % spelling, found[0])
            self.assertIn("`<status_project_in_review>`", found[0])

    def test_the_old_label_for_human_review_after_a_label_flag_is_a_defect(self):
        text = cases.plant(cases.good_text(), "--label review-finding", "--label for-human-review")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("is the old label of human review", cases.defects(lines)[0])

    def test_the_old_label_placeholder_for_human_review_is_a_defect(self):
        text = cases.plant(cases.good_text(), "<label_kind_build>", "<label_project_for_human_review>")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1)
        self.assertIn("`<label_project_for_human_review>` is the old label of human review", found[0])

    def test_the_status_in_review_is_not_a_team_status_for_orca(self):
        text = cases.plant(cases.good_text(), "--to '<status_done>'", "--to 'In Review'")
        lines, code = cases.check(text)
        self.assertEqual(code, 1)
        self.assertIn("`In Review` is not a status of the foundation's mapping", cases.defects(lines)[0])

    def test_a_name_spelled_two_ways_is_a_defect(self):
        for spelling, wanted in (("Cancelled", "Canceled"), ("In-Progress", "In Progress"),
                                 ("In_Review", "In Review")):
            text = cases.plant(cases.good_text(), "The states are `Planned`, `Done` and `Canceled`.",
                               "The states are `Planned`, `Done` and `%s`." % spelling)
            lines, code = cases.check(text)
            found = cases.defects(lines)
            self.assertEqual(code, 1, spelling)
            self.assertEqual(len(found), 1, spelling)
            self.assertIn("`%s` is another spelling of `%s`" % (spelling, wanted), found[0])

    def test_the_names_of_the_foundation_are_not_flagged_in_prose(self):
        text = cases.plant(cases.good_text(), "The states are `Planned`, `Done` and `Canceled`.",
                           "The words are `Planned`, `Done`, `Canceled`, `In Progress`, `in-progress`, "
                           "`for-human-review`, `review-finding` and `capability-svelte`.")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))


class InlineCalls(guard.GuardedTestCase):
    """The edge case: a call written in prose is a warning, not a failure."""

    def test_an_inline_call_with_flags_is_a_warning_and_the_exit_is_zero(self):
        text = cases.plant(cases.good_text(), "The recipes below follow the layout rule of section 4.",
                           "Run `orca linear status set <PLAN> --to <status_done>` by hand.")
        lines, code = cases.check(text)
        found = cases.warnings(lines)
        self.assertEqual(code, 0)
        self.assertEqual(cases.defects(lines), [])
        self.assertEqual(len(found), 1)
        self.assertTrue(found[0].startswith("warning 3.1: an `orca linear` call stands in prose"), found[0])
        self.assertIn("0 defects, 1 warnings", cases.summary(lines))

    def test_an_inline_call_with_a_placeholder_is_a_warning(self):
        text = cases.plant(cases.good_text(), "The recipes below follow the layout rule of section 4.",
                           "Run `orca linear issue <PLAN>` by hand.")
        lines, code = cases.check(text)
        self.assertEqual(code, 0)
        self.assertEqual(len(cases.warnings(lines)), 1)

    def test_the_name_of_a_command_in_prose_is_no_warning(self):
        lines, code = cases.check(cases.good_text())  # section 2 names `orca linear create` with no flag
        self.assertEqual((code, cases.warnings(lines)), (0, []))

    def test_an_inline_call_is_not_checked_against_agent_context(self):
        text = cases.plant(cases.good_text(), "The recipes below follow the layout rule of section 4.",
                           "Run `orca linear nothing --nothing` by hand.")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        self.assertEqual(len(cases.warnings(lines)), 1)


class OrcaMissing(guard.GuardedTestCase):
    """Criterion 6: a machine without Orca skips the orca part and still runs the rest."""

    def test_skipped_note_and_exit_zero_on_a_clean_page(self):
        lines, code = cases.check(cases.good_text(), context=None)
        self.assertEqual(code, 0)
        self.assertIn("skipped: orca is not installed", lines)
        self.assertEqual(cases.defects(lines), [])

    def test_the_orca_part_checks_nothing_when_skipped(self):
        text = cases.plant(cases.good_text(), "orca linear status set <PLAN> --to '<status_done>'",
                           "orca linear nothing <PLAN> --nothing")
        lines, code = cases.check(text, context=None)
        self.assertEqual(code, 0)
        self.assertIn("skipped: orca is not installed", lines)
        self.assertTrue(cases.summary(lines).startswith("checked: 0 orca commands, 0 flags, "), cases.summary(lines))
        _lines, code = cases.check(text)  # the same page with Orca present fails
        self.assertEqual(code, 1)

    def test_the_other_parts_still_run_and_fail_when_they_should(self):
        text = cases.plant(cases.good_text(), 'save_project {"name"', 'save_issue {"name"')
        text = cases.plant(text, "guild:claim developer-svelte 2026-12-10T09:00:00Z",
                           "guild:claim developer-svelte yesterday")
        text = cases.plant(text, "--label review-finding", "--label made-up-label")
        text = cases.plant(text, "[decision][auth, sessions] Session store", "[note][auth] Session store")
        text = cases.plant(text, "Returns: the new state.\n", "")
        lines, code = cases.check(text, context=None)
        kinds = {line.split(": ")[1] for line in cases.defects(lines)}
        self.assertEqual(code, 1)
        self.assertIn("skipped: orca is not installed", lines)
        self.assertEqual(kinds, {"json", "comment", "name", "title", "layout"})

    def test_a_call_in_a_wrong_block_is_still_found_without_orca(self):
        text = cases.plant(cases.good_text(), "python3 -I scripts/linear_board.py < board.json",
                           "orca linear issue <PLAN> --json")
        lines, code = cases.check(text, context=None)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("defect 4.12: layout:") for line in cases.defects(lines)))

    def test_orca_present_does_not_print_the_skipped_note(self):
        lines, _code = cases.check(cases.good_text())
        self.assertNotIn("skipped: orca is not installed", lines)


class EveryKindOnOnePage(guard.GuardedTestCase):
    """One run, one planted fault of each kind: every kind is found and names its recipe."""

    def test_each_kind_of_defect_names_its_recipe(self):
        text = cases.good_text()
        for old, new in (
                ("orca linear status set <PLAN>", "orca linear status put <PLAN>"),      # 4.2 subcommand
                ("--type blocks", "--kind blocks"),                                        # 4.5 flag
                ("Returns: the labels now on the issue.\n", ""),                          # 4.4 layout
                ('save_project {"name"', 'save_issue {"name"'),                           # 4.8 mcp
                ("guild:approved <agent> <time> user", "guild:approved <agent> never user"),  # 4.9 comment
                ("guild:claim developer-svelte 2026-12-10T09:00:00Z",
                 "guild:frobnicate developer-svelte 2026-12-10T09:00:00Z"),               # 4.12 comment
                ("[decision][auth, sessions] Session store", "[note][auth] Session store"),  # 4.16 title
                ("--label source-review", "--label made-up-label"),                       # 4.6 name
        ):
            text = cases.plant(text, old, new)
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(sorted({line.split(":")[0] for line in found}),
                         ["defect 4.12", "defect 4.16", "defect 4.2", "defect 4.4", "defect 4.5", "defect 4.6",
                          "defect 4.8", "defect 4.9"])
        self.assertIn("8 defects", cases.summary(lines))


class SmallParts(guard.GuardedTestCase):
    """The small functions the check is built from."""

    def test_split_call_reads_a_name_and_one_object(self):
        script = cases.load_script()
        self.assertEqual(script.split_call('save_project {"a": 1}'), ("save_project", {"a": 1}, None))
        self.assertEqual(script.split_call("list_projects"), ("list_projects", {}, None))
        self.assertEqual(script.split_call('save_project {"a": 1}\n')[1], {"a": 1})
        self.assertIsNotNone(script.split_call("save_project {")[2])

    def test_normal_makes_two_spellings_equal(self):
        script = cases.load_script()
        self.assertEqual(script.normal("Cancelled"), script.normal("Canceled"))
        self.assertEqual(script.normal("In-Progress"), script.normal("In Progress"))
        self.assertNotEqual(script.normal("Done"), script.normal("Todo"))

    def test_fill_replaces_each_placeholder_by_a_plain_word(self):
        script = cases.load_script()
        self.assertEqual(script.fill("guild:log <agent> <time> <text>"),
                         "guild:log %s %s %s" % (script.FILL_AGENT, script.FILL_TIME, script.FILL_WORD))
        self.assertEqual(script.fill("guild:claim someone 2026-12-10T09:00:00Z"),
                         "guild:claim someone 2026-12-10T09:00:00Z")

    def test_repeatable_flags_from_the_key_and_from_both_usage_forms(self):
        script = cases.load_script()
        self.assertEqual(script.repeatable_flags({"repeatableFlags": ["label"]}), {"label"})
        self.assertEqual(script.repeatable_flags({"usage": "x [--label <name>]... [--json]"}), {"label"})
        self.assertEqual(script.repeatable_flags({"usage": "x --label <name>... --json"}), {"label"})
        self.assertEqual(script.repeatable_flags({"usage": "x --label <name> --json"}), set())
        self.assertEqual(script.repeatable_flags({}), set())

    def test_command_index_is_by_the_path_words(self):
        index = cases.load_script().command_index(cases.context())
        self.assertIn(("linear", "status", "set"), index)
        self.assertNotIn(("linear",), index)
        self.assertEqual(cases.load_script().command_index({}), {})

    def test_the_longest_path_wins(self):
        context = {"commands": [{"path": ["linear", "issue"], "flags": ["json"]},
                                {"path": ["linear", "issue", "close"], "flags": ["reason"]}]}
        defects, checked = cases.load_script().check_orca_command(
            "4.1", "orca linear issue close <PLAN> --reason x", cases.load_script().command_index(context))
        self.assertEqual((defects, checked), ([], 1))


DOUBLE_QUOTE_TEXT = ("quote: a double-quoted value in an orca call, use single quotes "
                     "(linear.md 4 layout): ")


def quote_defects(lines):
    """The `quote` defects among the lines the check prints."""
    return [line for line in cases.defects(lines) if ": quote: " in line]


class QuoteRule(guard.GuardedTestCase):
    """ISSUE-153: in an `orca linear` line a double quote is a defect, and a free-text or configurable
    placeholder (`<title>`, `<project>`, `<status_...>`, ...) must stand directly inside single quotes."""

    def test_clean_page_has_no_quote_defect(self):
        lines, code = cases.check(cases.good_text())
        self.assertEqual(quote_defects(lines), [])
        self.assertEqual(code, 0)

    def test_a_double_quoted_free_text_value_is_one_defect_that_names_the_recipe(self):
        text = cases.plant(cases.good_text(), "--title 'A plan'", '--title "A plan"')
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect 4.1: " + DOUBLE_QUOTE_TEXT), found[0])
        self.assertIn('--title "A plan"', found[0])

    def test_two_double_quoted_values_on_one_line_are_one_defect(self):
        text = cases.plant(cases.good_text(), "--title 'A plan'", '--title "A plan" --body "Some text"')
        lines, _code = cases.check(text)
        self.assertEqual(len(quote_defects(lines)), 1, quote_defects(lines))

    def test_a_double_quoted_placeholder_gets_only_the_double_quote_defect(self):
        text = cases.plant(cases.good_text(), "--title 'A plan'", '--title "<title>"')
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect 4.1: " + DOUBLE_QUOTE_TEXT), found[0])
        self.assertNotIn("must be in single quotes", found[0])

    def test_a_bare_status_placeholder_is_a_defect_and_a_quoted_one_passes(self):
        text = cases.plant(cases.good_text(), "--to '<status_done>'", "--to <status_done>")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect 4.2: quote: <status_done> must be in single quotes: "), found[0])
        self.assertIn("--to <status_done>", found[0])
        lines, code = cases.check(cases.good_text())  # the good page has `--to '<status_done>'`
        self.assertEqual((code, quote_defects(lines)), (0, []))

    def test_a_bare_project_placeholder_is_a_defect(self):
        text = cases.plant(cases.good_text(), "--label '<label_kind_fix>' --json",
                           "--label '<label_kind_fix>' --project <project> --json")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect 4.1: quote: <project> must be in single quotes: "), found[0])

    def test_a_quoted_project_placeholder_passes(self):
        text = cases.plant(cases.good_text(), "--label '<label_kind_fix>' --json",
                           "--label '<label_kind_fix>' --project '<project>' --json")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_bare_label_placeholder_is_a_defect_and_a_literal_label_passes_bare(self):
        text = cases.plant(cases.good_text(), "--label '<label_kind_build>'", "--label <label_kind_build>")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect 4.4: quote: <label_kind_build> must be in single quotes: "),
                        found[0])
        # `--label kind-build`, `--label review-finding` and `--label severity-major` stand bare on the good page
        lines, code = cases.check(cases.good_text())
        self.assertEqual((code, quote_defects(lines)), (0, []))
        text = cases.plant(cases.good_text(), "--label review-finding", "--label kind-build")
        lines, code = cases.check(text)
        self.assertEqual((code, quote_defects(lines)), (0, []))

    def test_each_bare_placeholder_of_one_line_is_its_own_defect(self):
        text = cases.plant(cases.good_text(), "--label '<label_kind_fix>' --json",
                           "--label <label_kind_fix> --project <project> --json")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 2, found)
        self.assertIn("<label_kind_fix> must be in single quotes", found[0])
        self.assertIn("<project> must be in single quotes", found[1])

    def test_a_placeholder_inside_a_longer_single_quoted_value_is_a_defect(self):
        """The rule is `directly inside` single quotes: `'Fix <title>'` is not `'<title>'`."""
        text = cases.plant(cases.good_text(), "--title 'A plan'", "--title 'Fix <title>'")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertIn("<title> must be in single quotes", found[0])

    def test_identifiers_stand_bare_and_pass(self):
        text = cases.plant(cases.good_text(), "orca linear issue <PLAN> --comments",
                           "orca linear issue <PLAN> <REQ> <uuid> <cursor> <priority> --comments")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        script = cases.load_script()
        for name in ("<PLAN>", "<REQ>", "<uuid>", "<cursor>", "<priority>"):
            self.assertEqual(script.check_quote("4.7", "orca linear issue %s --json" % name), [], name)

    def test_every_must_quote_placeholder_is_a_defect_bare_and_passes_in_single_quotes(self):
        script = cases.load_script()
        names = ["<title>", "<words>", "<project>", "<team>", "<state>", "<label>", "<capability-label>",
                 "<status_todo>", "<status_in_review>", "<label_kind_fix>", "<label_source_review>"]
        for name in names:
            with self.subTest(name=name):
                bare = script.check_quote("4.1", "orca linear create --flag %s --json" % name)
                self.assertEqual(len(bare), 1, bare)
                self.assertIn("quote: %s must be in single quotes" % name, bare[0])
                self.assertEqual(script.check_quote("4.1", "orca linear create --flag '%s' --json" % name), [])

    def test_a_double_quote_inside_a_heredoc_body_is_not_a_defect(self):
        """The body that feeds `--body-file -` is not the command line."""
        text = cases.plant(cases.good_text(), "guild:log <agent> <time> <text>",
                           'guild:log <agent> <time> he said "hello" and <title>')
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))
        lines, code = cases.check(text, context=None)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_a_double_quote_in_a_sh_block_or_a_text_block_is_not_a_defect(self):
        text = cases.plant(cases.good_text(), "python3 -I scripts/linear_board.py < board.json",
                           'python3 -I scripts/linear_board.py --note "a note" < board.json')
        text = cases.insert_before(text, "A sample comment line:", cases.text_block('He said "hello" to <title>'))
        for context in (cases.CONTEXT, None):
            lines, code = cases.check(text, context=context)
            self.assertEqual((code, quote_defects(lines)), (0, []), context is None)

    def test_a_value_with_an_escaped_single_quote_passes(self):
        text = cases.plant(cases.good_text(), "--title 'A plan'", "--title 'it'\\''s'")
        lines, code = cases.check(text)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_the_quote_check_runs_when_orca_is_not_installed(self):
        text = cases.plant(cases.good_text(), "--title 'A plan'", '--title "A plan"')
        lines, code = cases.check(text, context=None)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertIn("skipped: orca is not installed", lines)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect 4.1: " + DOUBLE_QUOTE_TEXT), found[0])

    def test_a_bare_placeholder_is_found_when_orca_is_not_installed(self):
        text = cases.plant(cases.good_text(), "--to '<status_done>'", "--to <status_done>")
        lines, code = cases.check(text, context=None)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect 4.2: quote: <status_done> must be in single quotes: "), found[0])

    def test_two_faults_in_two_recipes_are_two_defects_one_per_recipe(self):
        text = cases.plant(cases.good_text(), "--title 'A plan'", '--title "A plan"')
        text = cases.plant(text, "--to '<status_done>'", "--to <status_done>")
        lines, code = cases.check(text)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 2, found)
        self.assertEqual([line.split(":")[0] for line in found], ["defect 4.1", "defect 4.2"])
        self.assertIn("2 defects", cases.summary(lines))
        self.assertEqual(len(quote_defects(lines)), 2)


class PositionalNamesAndPendingTools(guard.GuardedTestCase):
    """ISSUE-154 and ISSUE-162: orca lists a positional name (`query`, `id`) among the flags, and it is
    not a flag; a tool that waits for an owner decision is a warning, not a defect."""

    SEARCH = "orca linear list-issues --team '<team>' --state '<status_todo>' --label source-review --json"

    def with_search(self, line):
        return cases.plant(cases.good_text(), self.SEARCH, line)

    def test_search_with_the_query_as_a_flag_is_a_defect_that_names_the_flag(self):
        lines, code = cases.check(self.with_search("orca linear search --query 'x' --json"))
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect 4.6: bash:"), found[0])
        self.assertIn("`orca linear search` has no flag --query", found[0])

    def test_search_with_the_query_as_a_positional_passes(self):
        lines, code = cases.check(self.with_search("orca linear search 'x' --limit 5 --json"))
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_the_id_as_a_flag_is_a_defect_when_the_entry_lists_it_as_a_positional(self):
        context = cases.context()
        issue = next(entry for entry in context["commands"] if entry["path"] == ["linear", "issue"])
        issue["flags"].append("id")
        issue["positionalArgs"] = ["id"]
        text = cases.plant(cases.good_text(), "orca linear issue <PLAN> --comments --relations --json",
                           "orca linear issue --id <PLAN> --comments --relations --json")
        lines, code = cases.check(text, context=context)
        found = cases.defects(lines)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertIn("`orca linear issue` has no flag --id", found[0])
        lines, code = cases.check(cases.good_text(), context=context)  # the positional itself passes
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def test_an_entry_with_no_positional_args_keeps_all_its_flags(self):
        context = cases.context()
        issue = next(entry for entry in context["commands"] if entry["path"] == ["linear", "issue"])
        self.assertNotIn("positionalArgs", issue)
        issue["flags"].append("id")
        text = cases.plant(cases.good_text(), "orca linear issue <PLAN> --comments --relations --json",
                           "orca linear issue --id <PLAN> --comments --relations --json")
        lines, code = cases.check(text, context=context)
        self.assertEqual((code, cases.defects(lines)), (0, []))

    def pending_tools(self):
        tools = cases.tools()
        tools["tools"].append("get_user")
        tools["owner_decision_pending"] = {"get_user": "outside the owner's list (0.3)"}
        return tools

    def test_a_pending_tool_is_one_warning_per_call_and_no_defect(self):
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           'get_user {"query": "me"}')
        lines, code = cases.check(text, tools=self.pending_tools())
        self.assertEqual((code, cases.defects(lines)), (0, []))
        found = cases.warnings(lines)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("warning 4.8: json: `get_user` waits for an owner decision "
                                            "(linear-mcp-tools.json): outside the owner's list (0.3) (line "),
                        found[0])
        self.assertIn("0 defects, 1 warnings", cases.summary(lines))

    def test_a_pending_tool_called_twice_is_two_warnings(self):
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           'get_user {"query": "me"}\n```\n\nReturns: the user.\n\n```json\nget_user {"query": "me"}')
        lines, code = cases.check(text, tools=self.pending_tools())
        self.assertEqual((code, cases.defects(lines)), (0, []))
        self.assertEqual(len(cases.warnings(lines)), 2, cases.warnings(lines))

    def test_a_tool_that_is_not_on_the_list_is_still_a_defect_beside_a_pending_one(self):
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           'get_user_profile {"query": "me"}')
        lines, code = cases.check(text, tools=self.pending_tools())
        self.assertEqual(code, 1)
        self.assertEqual(len(cases.defects(lines)), 1, cases.defects(lines))
        self.assertIn("`get_user_profile` is not on the list", cases.defects(lines)[0])
        self.assertEqual(cases.warnings(lines), [])

    def test_a_pending_name_that_is_not_a_listed_tool_is_still_a_defect(self):
        tools = cases.tools()
        tools["owner_decision_pending"] = {"get_user": "reason"}  # not in `tools`
        text = cases.plant(cases.good_text(), 'save_project {"name": "A project", "state": "Planned"}',
                           'get_user {"query": "me"}')
        lines, code = cases.check(text, tools=tools)
        self.assertEqual(code, 1)
        self.assertIn("`get_user` is not on the list", cases.defects(lines)[0])
        self.assertEqual(cases.warnings(lines), [])


if __name__ == "__main__":
    unittest.main()
