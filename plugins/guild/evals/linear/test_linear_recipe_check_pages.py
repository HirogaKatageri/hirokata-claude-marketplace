"""Unit tests of the extra pages of the recipe check (PROJ-020, REQ-128 criterion 10).

`linear-recipe-check.py` reads `references/linear.md`, and then `skills/check-in/references/board-linear.md`
(whole) and the Linear text of the `SKILL.md` of check-in, shift, new-goal, brief, dashboard, validate and
warehouse. Each case here writes one small page into a temporary folder, with at most one defect, and runs
`main()` in this process with the mocked answer of `orca agent-context --json` and the mocked MCP tool list
of `fixtures/recipe-check/`. No real page is changed, `orca` is never run, and no Linear tool is called.

What the cases prove
    - each part (orca, mcp, comments, names, quote) fails on an extra page with the defect, and the line
      names the page and the nearest heading: `defect <page> <heading>: <what>`;
    - a clean page passes;
    - a skill page is read only in its Linear text: a defect outside it is not reported (one case for each
      rule of the cut: heading, bold paragraph, list item, the closing sentence, the frontmatter, a fence);
    - the old label `for-human-review` is a defect on an extra page too;
    - a page that cannot be read is a usage error (exit 2) that names it; `--file` alone still reads one page;
    - the default run lists every extra page it read.

Gap a mock cannot cover: the answers of a real Orca and of the real Linear MCP server. The real pages are
read once, by the last class, only to see that every default page exists and is listed.
"""
import os
import re
import unittest
from unittest import mock

import linear_recipe_check_cases as cases
import linear_test_guard as guard
import test_linear_recipe_check_cli as cli

BOARD_PAGE = """# Board calls for the orchestrator, on Linear

## Roll up the status

The status of a requirement is set with the team's own word.

```bash
orca linear status set <PLAN> --to '<status_done>' --json
```

```json
save_project {"id": "<project>", "state": "In Review"}
```

```text
guild:claim developer-svelte 2026-12-10T09:00:00Z
```

## The helper script

```sh
python3 -I scripts/linear_board.py < board.json
```
"""

SKILL_PAGE = """---
name: demo
description: >
  On `backend: linear` the rows come from Linear.
---

# Demo

## Step 1

Read the local board.

```bash
tursodb .guild/guild.db "SELECT 1;"
```

**On `backend: linear`** a project is read through the helper script.

```bash
orca linear status set <PLAN> --to '<status_done>' --json
```

## Step 2

Local text again.
"""


def with_defect(page, old, new):
    """The page with one replacement that must match once."""
    return cases.plant(page, old, new)


class Pages(cli.Scratch):
    """A scratch folder with the good `linear.md`, and a way to add extra pages and run the check on them."""

    def extra(self, name, text):
        folder = os.path.join(self.work, os.path.dirname(name))
        os.makedirs(folder, exist_ok=True)
        return self.write(name, text)

    def run_pages(self, *paths):
        argv = self.args()
        for path in paths:
            argv += ["--page", path]
        return self.main(argv)

    def defect_lines(self, out):
        return [line for line in out.split("\n") if line.startswith("defect ")]

    def board(self, text=BOARD_PAGE):
        return self.extra("board-linear.md", text)

    def skill(self, text=SKILL_PAGE, name="demo/SKILL.md"):
        return self.extra(name, text)


class CleanPages(Pages):
    def test_a_clean_board_page_passes_and_is_listed(self):
        code, out, err = self.run_pages(self.board())
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.defect_lines(out), [])
        self.assertIn("page board-linear.md: ", out)
        self.assertIn("1 MCP calls", out)
        self.assertIn("1 orca commands", out)
        self.assertTrue(out.rstrip("\n").endswith("0 defects, 0 warnings"), out)

    def test_a_clean_skill_page_passes_and_reads_only_its_linear_text(self):
        code, out, _err = self.run_pages(self.skill())
        self.assertEqual(code, 0, out)
        page = [line for line in out.split("\n") if line.startswith("page demo/SKILL.md")]
        self.assertEqual(len(page), 1, out)
        self.assertIn("lines of Linear text read", page[0])
        self.assertIn("1 orca commands", page[0])

    def test_the_old_output_of_one_page_is_unchanged_when_no_page_is_given(self):
        code, out, _err = self.main(self.args())
        self.assertEqual(code, 0)
        self.assertEqual(out.rstrip("\n").split("\n"), ["recipes with no call: 4.11, 4.12", cli.CLEAN_SUMMARY])

    def test_a_bash_block_that_is_not_an_orca_call_is_not_a_defect_on_an_extra_page(self):
        page = BOARD_PAGE + "\n```bash\nrm -f \"$rows\"\n```\n"
        code, out, _err = self.run_pages(self.board(page))
        self.assertEqual((code, self.defect_lines(out)), (0, []), out)

    def test_no_returns_line_is_needed_on_an_extra_page(self):
        code, out, _err = self.run_pages(self.board())  # the calls above have no `Returns:` line
        self.assertEqual((code, self.defect_lines(out)), (0, []), out)


class EachPartFailsOnAnExtraPage(Pages):
    def one_defect(self, page, wanted, heading="Roll up the status", label="board-linear.md"):
        code, out, _err = self.run_pages(self.board(page))
        found = self.defect_lines(out)
        self.assertEqual(code, 1, out)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect %s %s: " % (label, heading)), found[0])
        self.assertIn(wanted, found[0])
        return found[0]

    def test_an_orca_flag_that_is_not_in_the_table(self):
        page = with_defect(BOARD_PAGE, "--to '<status_done>' --json", "--to '<status_done>' --bogus")
        self.one_defect(page, "has no flag --bogus")

    def test_an_orca_subcommand_that_is_not_in_the_table(self):
        page = with_defect(BOARD_PAGE, "orca linear status set <PLAN>", "orca linear status reset <PLAN>")
        self.one_defect(page, "unknown subcommand")

    def test_a_flag_that_may_not_repeat(self):
        page = with_defect(BOARD_PAGE, "--to '<status_done>' --json", "--to '<status_done>' --to 'x' --json")
        found = self.run_pages(self.board(page))[1]
        self.assertTrue(any("takes --to only once" in line for line in self.defect_lines(found)), found)

    def test_a_double_quoted_value_in_an_orca_call(self):
        page = with_defect(BOARD_PAGE, "--to '<status_done>'", '--to "<status_done>"')
        found = self.run_pages(self.board(page))[1]
        self.assertTrue(any(": quote:" in line for line in self.defect_lines(found)), found)

    def test_an_unquoted_placeholder_that_holds_a_name(self):
        page = with_defect(BOARD_PAGE, "--to '<status_done>'", "--to <status_done>")
        self.one_defect(page, "must be in single quotes")

    def test_an_mcp_tool_that_orca_can_do(self):
        page = with_defect(BOARD_PAGE, 'save_project {"id": "<project>", "state": "In Review"}',
                           'save_issue {"title": "x"}')
        self.one_defect(page, "is a tool that `orca linear` does")

    def test_an_mcp_tool_that_is_not_on_the_list(self):
        page = with_defect(BOARD_PAGE, "save_project {", "drop_everything {")
        self.one_defect(page, "is not on the list of Linear MCP tools")

    def test_an_mcp_call_that_is_not_one_json_object(self):
        page = with_defect(BOARD_PAGE, '{"id": "<project>", "state": "In Review"}', '{"id": ')
        self.one_defect(page, "the arguments are not one JSON object")

    def test_a_comment_line_the_parser_rejects(self):
        page = with_defect(BOARD_PAGE, "guild:claim developer-svelte 2026-12-10T09:00:00Z",
                           "guild:claim developer-svelte yesterday")
        self.one_defect(page, "the helper parser refuses the line")

    def test_a_comment_kind_that_is_not_a_kind(self):
        page = with_defect(BOARD_PAGE, "guild:claim developer-svelte 2026-12-10T09:00:00Z",
                           "guild:shout developer-svelte 2026-12-10T09:00:00Z")
        self.one_defect(page, "is not a kind of linear.md 1.6")

    def test_a_project_status_the_mapping_does_not_list(self):
        page = with_defect(BOARD_PAGE, '"state": "In Review"', '"state": "Zzz Not A Status"')
        self.one_defect(page, "`Zzz Not A Status` is not a status of the foundation's mapping")

    def test_a_placeholder_that_is_not_a_key_of_the_mapping(self):
        page = with_defect(BOARD_PAGE, "<status_done>", "<status_finished>")
        found = self.run_pages(self.board(page))[1]
        self.assertTrue(any("`<status_finished>` is not a key" in line for line in self.defect_lines(found)), found)

    def test_a_label_the_mapping_does_not_list(self):
        page = with_defect(BOARD_PAGE, "status set <PLAN> --to '<status_done>' --json", "label set <PLAN> --label zzz-mine --json")
        self.one_defect(page, "`zzz-mine` is not a label of the foundation's list")

    def test_a_default_team_status_word_written_out(self):
        page = with_defect(BOARD_PAGE, "--to '<status_done>'", "--to 'Done'")
        self.one_defect(page, "the default status word `Done` is written")

    def test_a_spelling_of_a_status_name_in_prose(self):
        page = with_defect(BOARD_PAGE, "with the team's own word.", "with the team's own word, not `In_Review`.")
        self.one_defect(page, "`In_Review` is another spelling of `In Review`")

    def test_a_message_key_or_a_phrase_in_prose_is_not_a_spelling(self):
        page = with_defect(BOARD_PAGE, "with the team's own word.",
                           "with the team's own word. Show the `in_review` message, or `-> in-progress`.")
        code, out, _err = self.run_pages(self.board(page))
        self.assertEqual((code, self.defect_lines(out)), (0, []), out)

    def test_an_orca_call_in_a_block_that_is_not_bash(self):
        page = with_defect(BOARD_PAGE, "python3 -I scripts/linear_board.py < board.json",
                           "orca linear issue <PLAN> --json")
        self.one_defect(page, "a call is a `bash` block", heading="The helper script")


class TheOldLabelOfHumanReview(Pages):
    def run_page(self, page):
        code, out, _err = self.run_pages(self.board(page))
        return code, self.defect_lines(out)

    def check_one(self, page):
        code, found = self.run_page(page)
        self.assertEqual(code, 1, found)
        self.assertEqual(len(found), 1, found)
        self.assertIn("board-linear.md Roll up the status: name: ", found[0])
        self.assertIn("old label of human review", found[0])
        self.assertIn("<status_project_in_review>", found[0])

    def test_in_a_labels_list_of_a_call(self):
        self.check_one(with_defect(BOARD_PAGE, '"state": "In Review"',
                                   '"state": "In Review", "labels": ["for-human-review"]'))

    def test_after_the_label_flag(self):
        self.check_one(with_defect(BOARD_PAGE, "status set <PLAN> --to '<status_done>' --json",
                                   "label set <PLAN> --label for-human-review --json"))

    def test_with_an_underscore_or_a_capital(self):
        self.check_one(with_defect(BOARD_PAGE, '"state": "In Review"',
                                   '"state": "In Review", "labels": ["For_Human_Review"]'))

    def test_as_the_old_placeholder(self):
        self.check_one(with_defect(BOARD_PAGE, "The status of a requirement is set",
                                   "Set the label <label_project_for_human_review>. The status is set"))

    def test_the_project_status_in_review_is_not_a_defect(self):
        code, found = self.run_page(BOARD_PAGE)
        self.assertEqual((code, found), (0, []))

    def test_in_the_linear_text_of_a_skill_page(self):
        page = with_defect(SKILL_PAGE, "--to '<status_done>' --json", "--label for-human-review --json")
        code, out, _err = self.run_pages(self.skill(page))
        found = self.defect_lines(out)
        self.assertEqual(code, 1, out)
        self.assertTrue(any("old label of human review" in line for line in found), found)

    def test_outside_the_linear_text_of_a_skill_page_it_is_not_read(self):
        page = with_defect(SKILL_PAGE, "Local text again.", "Local text again, with the label `for-human-review`.\n"
                           "\n```bash\norca linear create --team <team> --label for-human-review\n```")
        code, out, _err = self.run_pages(self.skill(page))
        self.assertEqual((code, self.defect_lines(out)), (0, []), out)


class CutOfASkillPage(Pages):
    """The cut rule of the docstring: what is Linear text, and what is not."""

    BAD_CALL = "```bash\norca linear status set <PLAN> --to '<status_done>' --bogus\n```"

    def defects_of(self, page):
        code, out, _err = self.run_pages(self.skill(page))
        return code, self.defect_lines(out)

    def test_a_defect_outside_the_linear_text_is_not_reported(self):
        page = with_defect(SKILL_PAGE, "Local text again.", "Local text again.\n\n" + self.BAD_CALL)
        code, found = self.defects_of(page)
        self.assertEqual((code, found), (0, []))

    def test_the_same_defect_in_the_linear_text_is_reported_with_the_heading(self):
        page = with_defect(SKILL_PAGE, "Read the local board.", "Read the local board.\n\n" + self.BAD_CALL)
        _code, found = self.defects_of(page)
        self.assertEqual(found, [])  # the local part is not read
        page = with_defect(SKILL_PAGE, "## Step 2", self.BAD_CALL + "\n\n## Step 2")
        # a fence after the Linear paragraph and before the next heading is part of that paragraph
        code, found = self.defects_of(page)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect demo/SKILL.md Step 1: bash: "), found[0])
        self.assertIn("has no flag --bogus", found[0])

    def test_a_heading_section_on_linear_is_read_to_the_next_heading_of_its_level(self):
        page = ("# Demo\n\n## On Linear\n\n### Step 2 on Linear\n\n" + self.BAD_CALL + "\n\n## Rules\n\n"
                + self.BAD_CALL + "\n")
        code, found = self.defects_of(page)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith("defect demo/SKILL.md Step 2 on Linear: "), found[0])

    def test_a_bold_paragraph_on_linear_is_read_to_the_next_heading(self):
        page = "# Demo\n\n## Step 1\n\n**On Linear** do this.\n\n" + self.BAD_CALL + "\n\n## Step 2\n\n" + self.BAD_CALL + "\n"
        code, found = self.defects_of(page)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertIn("demo/SKILL.md Step 1: ", found[0])

    def test_a_paragraph_ends_where_another_backend_begins(self):
        page = ("# Demo\n\n## Step 1\n\n**On `backend: linear`** do this.\n\n**On `backend: kumiai`** do that.\n\n"
                + self.BAD_CALL + "\n")
        code, found = self.defects_of(page)
        self.assertEqual((code, found), (0, []))

    def test_a_paragraph_ends_through_the_closing_sentence(self):
        page = ("# Demo\n\n## Step 1\n\n**On `backend: linear`** do this.\n\nThen go on. Everything below in 1.1 is for "
                "`backend: local`.\n\n" + self.BAD_CALL + "\n")
        code, found = self.defects_of(page)
        self.assertEqual((code, found), (0, []))

    def test_a_list_item_on_linear_ends_with_the_item(self):
        page = ("# Demo\n\n## Rules\n\n- **On Linear** a rule.\n  more of the rule `<status_zzz>`\n\n"
                "- A local rule `<status_yyy>`.\n")
        code, found = self.defects_of(page)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertIn("`<status_zzz>` is not a key", found[0])

    def test_the_frontmatter_is_not_read(self):
        page = ("---\nname: demo\ndescription: >\n  On `backend: linear` see `<status_zzz>`.\n---\n\n# Demo\n")
        code, found = self.defects_of(page)
        self.assertEqual((code, found), (0, []))

    def test_a_heading_inside_a_fence_does_not_end_or_start_a_section(self):
        page = ("# Demo\n\n## On Linear\n\n```text\n## Not a heading\n```\n\n" + self.BAD_CALL + "\n")
        code, found = self.defects_of(page)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)

    def test_the_bullets_of_the_warehouse_skill_are_linear_text(self):
        page = ("# Demo\n\n- **`linear`** the board is Linear `<status_zzz>`.\n- **`kumiai`** the board is Kumiai "
                "`<status_yyy>`.\n")
        code, found = self.defects_of(page)
        self.assertEqual(code, 1)
        self.assertEqual(len(found), 1, found)
        self.assertIn("`<status_zzz>`", found[0])

    def test_a_board_page_is_read_whole_with_no_cut(self):
        page = BOARD_PAGE + "\n## Local text\n\n" + self.BAD_CALL + "\n"
        code, out, _err = self.run_pages(self.board(page))
        self.assertEqual(code, 1)
        self.assertEqual(len(self.defect_lines(out)), 1, out)


class UsageAndTheDefaultRun(Pages):
    def test_a_page_that_is_missing_is_a_usage_error_that_names_it(self):
        gone = os.path.join(self.work, "no-such-page.md")
        code, out, err = self.run_pages(gone)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("cannot read the page", err)
        self.assertIn(gone, err)

    def test_a_page_that_is_not_text_is_a_usage_error(self):
        path = os.path.join(self.work, "binary.md")
        with open(path, "wb") as handle:
            handle.write(b"\xff\xfe\x00bad")
        code, out, err = self.run_pages(path)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("binary.md", err)

    def test_a_missing_page_is_found_before_any_other_work(self):
        code, out, err = self.main(["--file", self.page, "--page", os.path.join(self.work, "x.md"),
                                    "--agent-context", os.path.join(self.work, "no-answer.json")])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("x.md", err)

    def test_the_summary_line_counts_the_defects_of_every_page(self):
        bad = with_defect(BOARD_PAGE, "--to '<status_done>' --json", "--to '<status_done>' --bogus")
        code, out, _err = self.run_pages(self.board(bad), self.skill())
        last = out.rstrip("\n").split("\n")[-1]
        self.assertEqual(code, 1)
        self.assertTrue(last.startswith("pages: 3 read, linear.md, board-linear.md, demo/SKILL.md; 1 defects"), last)

    def test_a_defect_of_an_extra_page_makes_the_exit_code_one_though_linear_md_is_clean(self):
        bad = with_defect(BOARD_PAGE, "<status_done>", "<status_zzz>")
        code, _out, _err = self.run_pages(self.board(bad))
        self.assertEqual(code, 1)

    def test_the_orca_part_is_skipped_on_an_extra_page_when_orca_is_not_installed(self):
        bad = with_defect(BOARD_PAGE, "--to '<status_done>' --json", "--to <status_done> --json")
        # no --agent-context, and `shutil.which` finds no orca
        with mock.patch("shutil.which", return_value=None):
            code, out, _err = self.main(["--file", self.page, "--page", self.board(bad), "--mcp-tools", self.tools])
        self.assertEqual(code, 1, out)
        self.assertIn("orca part skipped: orca is not installed", out)
        self.assertTrue(any("must be in single quotes" in line for line in self.defect_lines(out)), out)

    def test_the_default_run_lists_every_extra_page_it_read(self):
        script = cases.load_script()
        code, out, err = self.main(["--agent-context", self.context, "--mcp-tools", self.tools])
        self.assertIn(code, (0, 1))
        self.assertEqual(err, "")
        listed = re.findall(r"^page (\S+): ", out, re.M)
        wanted = [os.path.relpath(os.path.join(guard.PLUGIN, path), os.path.join(guard.PLUGIN, "skills"))
                  for path in script.DEFAULT_EXTRA_PAGES]
        self.assertEqual(listed, wanted)
        self.assertEqual(len(listed), 14)
        last = out.rstrip("\n").split("\n")[-1]
        self.assertTrue(last.startswith("pages: 15 read, linear.md, " + ", ".join(wanted)), last)

    def test_the_default_extra_pages_are_the_ones_of_the_plan_and_all_exist(self):
        script = cases.load_script()
        parts = ["skills/check-in/references/%s" % name for name in
                 ("setup.md", "define-and-approve.md", "execute.md", "review.md", "goals-and-wrap-up.md", "cancel.md")]
        names = (["skills/check-in/references/board-linear.md", "skills/check-in/SKILL.md"] + parts
                 + ["skills/%s/SKILL.md" % skill for skill in
                    ("shift", "new-goal", "brief", "dashboard", "validate", "warehouse")])
        self.assertEqual(list(script.DEFAULT_EXTRA_PAGES), names)
        for name in names:
            self.assertTrue(os.path.isfile(os.path.join(guard.PLUGIN, name)), name)

    def test_page_names_replace_the_default_list(self):
        code, out, _err = self.run_pages(self.board())
        self.assertEqual(len(re.findall(r"^page ", out, re.M)), 1, out)

    def test_a_child_process_lists_the_pages_too(self):
        done = self.child(self.args("--page", self.board()))
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn("page board-linear.md: ", done.stdout)
        self.assertEqual(done.stderr, "")


class TheScriptStaysSmall(Pages):
    def test_the_script_still_writes_no_file_and_makes_no_network_call_with_extra_pages(self):
        path = self.board()
        with open(path, encoding="utf-8") as handle:
            before = handle.read()
        code, _out, _err = self.run_pages(path)
        self.assertEqual(code, 0)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(handle.read(), before)
        self.assertEqual(sorted(os.listdir(self.work)), sorted(["agent-context.json", "board-linear.md",
                                                               "linear.md", "mcp-tools.json"]))


if __name__ == "__main__":
    unittest.main()
