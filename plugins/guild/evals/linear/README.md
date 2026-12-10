# Linear backend tests

These are the unit and integration tests of the Linear backend of the guild. They check the written
model in `skills/warehouse/references/linear.md` and the helper scripts that belong to it. They use the
Python standard library only (`unittest`).

**The tests make no call and write nothing.** They do not run `orca`, they do not reach the network and
they never write to Linear. Orca and the Linear MCP server are replaced by answer fixtures. There is no
end-to-end test here.

## How to run them

From the repository root:

```bash
python3 -I -m unittest discover -s plugins/guild/evals/linear -p 'test_*.py' -t plugins/guild/evals/linear
```

`-I` (isolated mode) works with `discover`: the `-t` option puts the folder of the tests on the import
path, so the shared helper `linear_test_guard.py` is found. One file runs alone with its name as the
pattern, for example `-p 'test_linear_config.py'`. The tests do not depend on the folder they are run
from. `python3 -m unittest` from the plugin directory finds the same tests only with the same `-s` and
`-t` options.

## What is covered

| File | Covers |
|---|---|
| `test_linear_config.py` | The config reader of `linear.md` 0.1. The test extracts the first `bash` block under the `### 0.1` heading and runs it on the files of `fixtures/config/`. |
| `test_linear_setup_check.py` | `skills/warehouse/scripts/linear-setup-check.py` and `linear.md` 0.6: the exact line and exit code for every failure, a good board, the order of the steps, garbage input, every message found word for word on the page, and no write call. It also tests the guard. |
| `test_linear_model.py` | The written model of `linear.md`: the Guild record examples, the status and priority tables and the label names (sections 0.1, 0.5, 1.3 and 1.5). |
| `test_linear_grammar.py` | The comment grammar (1.6) and the Document title grammar (1.7), against `fixtures/grammar-sample.json`. |
| `test_linear_recipe_check.py` | What the recipe check (`skills/warehouse/scripts/linear-recipe-check.py`) finds in a page: each test plants one fault in the clean page `fixtures/recipe-check/linear-good.md` (an unknown command or flag, a wrong MCP tool, a missing `Returns:` line, a bad comment line or title, a wrong status or label name, a bad quote) and reads the lines the check prints. |
| `test_linear_recipe_check_cli.py` | The command line of the recipe check: its options, exit codes, the lookup of Orca, usage errors, that it makes no network call and writes no file, and the shape of its output. |
| `test_agent_files_check.py` | The agent-file check (`agent_files_check.py`): the nine real agent files and the real page pass, and each planted fault fails with a message that names the agent and the tool or rule (a missing tool, a write tool on the reviewer, a whole-server wildcard (a Linear prefix with `*`, and the bare `mcp__*`), a Project or Initiative write, a removed Kumiai entry, a missing or misplaced "On Linear" paragraph, a missing word or shared sentence (including the researcher's own needs sentence), a stale recipe name, a `tools` line that is not a flat array, an agent not in the table). It also tests that the check starts no process, makes no network call and writes no file. |
| `linear_recipe_check_cases.py` | The helper of the two recipe-check test files, with no test in it: it loads the check and the board script, gives the clean page and the mocked answers, plants one fault in a page, and runs the check in this process. |
| `fixtures/recipe-check/` | The data of the recipe-check tests: the clean page `linear-good.md`, a mocked `orca agent-context --json` answer (`agent-context.json`) and a mocked list of Linear MCP tools (`mcp-tools.json`). Both mocks are hand-made, and their `source` note says so. |

The tests read the page, not a copy of it, so the page and the tests cannot drift apart without a test
failing.

## The agent-file check

`agent_files_check.py` reads the nine agent files of `plugins/guild/agents/` and `linear.md`. It fails
when an agent file lacks a Linear tool it needs, grants a Linear tool it should not have (a
whole-server wildcard counts as granting everything, and so does any pattern that matches a whole
Linear prefix, such as `mcp__*`), has lost one of its 11.5.0 `tools` entries, or
lacks its "On Linear" paragraph or a part of it (the shared sentences, the step list, a recipe name
that is not a heading of `linear.md`). Its table `LINEAR_TOOLS` is the one place that says what each
agent may call. The three tool prefixes and every Linear MCP tool name in the check are unconfirmed
until PROJ-020 tests them for real (`linear.md` sections 0.2 and 0.3), and they must be edited in the
check and in the nine agent files together. It is free: it makes no call, runs no `orca` and no MCP tool, and writes no file. It
runs in a fraction of a second.

From the repository root:

```bash
python3 -I plugins/guild/evals/linear/agent_files_check.py
python3 -I plugins/guild/evals/linear/agent_files_check.py --agent reviewer --agent librarian
python3 -I plugins/guild/evals/linear/agent_files_check.py --show-tools librarian
```

The first line checks every agent. `--agent` checks only the agents named, and may be repeated.
`--show-tools` prints the Linear `tools` entries of one agent and checks nothing. The output is one
`PASS <agent>` or `FAIL <agent>: <message>` line for each result, and the exit code is 0 only when
everything passes. The unit tests of the check run with the Linear tests above, with
`-p 'test_agent_files_check.py'` to run them alone.

## The guard

`linear_test_guard.py` is imported by every test. It makes a test fail if the code under test runs
`orca` or reaches the network:

- In the test process, `socket.socket` and `socket.create_connection` raise.
- Child processes get a `PATH` of a temporary folder (holding a stub `orca` that writes a marker file
  and exits 99) plus `/usr/bin:/bin`. After each test the marker file must not exist.

The comment at the top of the file lists what a mock cannot cover.

To check that a test notices a change, copy `linear.md` or `linear-setup-check.py` to a scratch folder,
break one thing in the copy, and run the tests with `LINEAR_TEST_PAGE=<copy of the page>` or
`LINEAR_TEST_SCRIPT=<copy of the script>`. The right test must fail. Without these variables the tests
read the files of the plugin.

## Fixtures

The `fixtures/` folder holds the data the tests read.

- `fixtures/config/`: one config file for each case of the config reader. The first line of each file is
  a comment `# case: ...` that names the case.
- `fixtures/setup/`: one JSON file for each case of the setup check, with `answers` (or `stdin` for
  garbage input) and the `expect`ed `exit` code and `stdout` line.
- `fixtures/grammar-sample.json`: the reference sample of the comment and Document title grammars.
- `fixtures/recipe-check/`: the clean page and the two mocked lists that the tests of the recipe check read.

**The `source` rule.** Every answer fixture has a `source` note. It says where the shape of the answer
was read from (a real answer, with the date), or that it is hand-made. A fixture is never presented as
a recorded answer when it is not. When a real answer differs from a fixture, the `source` note tells you
where to look first.

## The unchanged-files check of PROJ-014

PROJ-014 (the Linear backend foundation) must change no file of the local or Kumiai text of the
plugin. Run this from the repository root, where `<base>` is the commit before PROJ-014:

```bash
git diff --name-status <base>...HEAD -- plugins/guild
```

The list must hold only these lines:

- `M  plugins/guild/.mcp.json` (only the `linear` server was added; `kumiai` is unchanged)
- `A  plugins/guild/skills/warehouse/references/linear.md`
- `A  plugins/guild/skills/warehouse/scripts/linear-setup-check.py`
- `A  plugins/guild/evals/linear/...` (every file under this folder)

When nothing is committed yet, use `git status --porcelain -- plugins/guild` together with
`git diff --name-status -- plugins/guild`.

Later projects of GOAL-006 change more files, so this list is the check of the foundation only. It does
not hold for the branch once those projects land.

## The tests of the board script (PROJ-015)

These tests check `skills/warehouse/scripts/linear_board.py`, the script that turns the rows of a Linear
board into the lists, the roll-up moves and the breach report of the guild. They use mocked rows only.
**No test calls Linear, Orca or an MCP tool, and none is a browser or end-to-end test.** The script reads
one JSON document on standard input and writes JSON on standard output; the tests build that document in
memory (a copy of `skills/warehouse/scripts/fixtures/linear-board-sample.json`, or a small board built in
code) and make one change for each case.

Run only these tests, from the repository root:

```bash
python3 -I -m unittest discover -s plugins/guild/evals/linear -p 'test_linear_board_*.py' -t plugins/guild/evals/linear
```

The whole folder (the foundation tests too) runs with the command at the top of this page. Both finish in
well under 30 seconds.

| File | Covers |
|---|---|
| `linear_board_cases.py` | The helper of these tests, with no test in it: it loads the script, copies the sample fixture, adds and changes rows, and runs the script in this process or in a child process. |
| `test_linear_board_contract.py` | The input and output contract: the exit codes, the header of the script against the fixture and against section 1.8 of `linear.md`, refusals, usage errors, internal errors, empty and large boards, and that nothing is called. |
| `test_linear_board_parser.py` | The comment grammar and the Document title grammar as the script reads them, with malformed lines and the order of comments. |
| `test_linear_board_reading.py` | How rows are read: statuses and the names table (the Project status `In Review` and its renamed word read as `for-human-review`; the old label of that name is an unknown label and is ignored), the Guild record, priority, plan fields, cancel reasons, parents and Document status. |
| `test_linear_board_lists.py` | Every list, the brief facts (against `v_brief` in `schema.sql`), the recent changes and the dashboard rows. `projects_for_human_review` is read from the Project status `In Review`; `projects_sent_back` is read by its rule and carries the `reason` of the newest `Send back:` Project comment made after the move into review. |
| `test_linear_board_rollup.py` | The roll-up moves: start, finish, chains, order, idempotence, projects that wait for their owner (a project in the status `In Review` and a sent-back project are never moved, and the roll-up never moves a project into or out of `In Review`), and cancelled work. |
| `test_linear_board_breaches.py` | One case for each breach name of the script (the table `CASES`), each with its clean twin, and the cases the requirements name (among them `for-human-review-unsound` for a project in the status `In Review`, and `reviewed-before-done`). |
| `test_linear_board_breach_list.py` | `--list-breaches`: its shape and order, that it equals the constants of the script, that every name is fired by a case, and that every `same_as` is in `docs/expectations.md`. |

### The changed-files check of PROJ-015

PROJ-015 may change only these paths under `plugins/guild`:

- `skills/warehouse/scripts/linear_board.py` (the script)
- `skills/warehouse/scripts/fixtures/linear-board-sample.json` (its sample fixture)
- `skills/warehouse/references/linear.md` (only the section of the helper input and output, 1.8)
- `evals/linear/*` (the tests, the helper and this page)

Run this from the repository root:

```bash
git diff --stat main -- plugins/guild
git status --porcelain -- plugins/guild
```

The first command shows changes to files that git already knows; the second also shows new files. When the
branch sits on other work that is not in `main` yet, use the commit before PROJ-015 in place of `main`. Every
path that belongs to PROJ-015 must be in the list above. A path of a local or Kumiai file (for example `.guild/` or a file of the
`kumiai` text) means the project went outside its scope.

### The changed-files check of PROJ-016

PROJ-016 (the Linear recipes) may change only these paths under `plugins/guild`:

- `skills/warehouse/references/linear.md` (sections 2 to 5, the layout of section 4, and the few lines of
  sections 0 and 1 that name them or settle a carrier)
- `skills/warehouse/scripts/linear-recipe-check.py` (the recipe check)
- `skills/warehouse/scripts/linear-mcp-tools.json` (the list of Linear MCP tools that the check reads)
- `evals/README.md` (the page that says how to run the check)
- `evals/linear/test_linear_recipe_check.py`, `evals/linear/test_linear_recipe_check_cli.py`,
  `evals/linear/linear_recipe_check_cases.py` and `evals/linear/fixtures/recipe-check/` (the tests of the
  check, their helper and their fixtures)
- `evals/linear/README.md` (this page)
- by its fix plans only: `skills/warehouse/scripts/linear_board.py` (ISSUE-149: the builder of a plan is
  read from the earliest live claim, and one sentence of the script header about the success criteria,
  ISSUE-165) and its tests `evals/linear/test_linear_board_reading.py`,
  `evals/linear/test_linear_board_breaches.py` and `evals/linear/test_linear_board_parser.py`

Run `git status --porcelain -- plugins/guild` and `git diff --stat -- plugins/guild` from the repository root.
Every path of the work of PROJ-016 must be in the list above. A path of a local or Kumiai file means the project
went outside its scope.

## The tests of the dashboard converter (PROJ-019)

These tests check `skills/dashboard/scripts/dashboard-linear.py`, the converter that turns the saved output of
the board script into the data island of the dashboard. The input is mocked: the board script runs in this
process on the sample fixture (through `linear_board_cases.py`), its output is saved as `helper.json` in a
temporary folder, and each test changes one thing of it. **No test calls Linear, Orca or an MCP tool, and
none is a browser or end-to-end test.**

Run only these tests, from the repository root:

```bash
python3 -I -m unittest discover -s plugins/guild/evals/linear -p 'test_dashboard_linear.py' -t plugins/guild/evals/linear
```

| File | Covers |
|---|---|
| `test_dashboard_linear.py` | The keys of the island against the keys of `dashboard.sql` (in order) and the field names of every section against the same file; `for_review` as the last key and the last field of every goal, only when a project waits for human review; no `<`, `>` or `&` in the output and no section that is not a list; a hostile title on a goal, project, requirement, plan, issue and Document that comes out escaped and decodes back; a pull request address that is not https that comes out empty; an input file that is not JSON, or an object where a list of rows belongs, that stops the build with a non-zero exit and an empty standard output; no Initiative at all, a Guild record that cannot be read, the cap of 200 activity rows, a project in the Project status `In Review` that is never shown as done or running, and a cancelled item that carries its reason. |

To check that a test notices a change, copy `dashboard-linear.py` (or `dashboard.sql`) to a scratch folder,
break one thing in the copy, and run the tests with `DASHBOARD_LINEAR_TEST_SCRIPT=<copy of the converter>`
(or `DASHBOARD_LINEAR_TEST_SQL=<copy of the SQL>`). The right test must fail. Without these variables the
tests read the files of the plugin.

## The consistency test of `docs/expectations-linear.md` (PROJ-019)

`test_expectations_linear.py` fails the day `docs/expectations-linear.md` and the board script
`linear_board.py` disagree. The page is read by the rules of its section 4 ("How this page is read by the
tests"). The script side is its constant `BREACHES` (imported by path, never read as text), cross-checked
with `--list-breaches`. The one-fault boards are the table `CASES` of `test_linear_board_breaches.py`, and
the input keys are the top-level keys of the sample fixture. The test makes no call, runs no `orca` and
writes no file; the real page and `docs/expectations.md` are only read.

```bash
python3 -I -m unittest discover -s plugins/guild/evals/linear -p 'test_expectations_linear.py' -t plugins/guild/evals/linear
```

| File | Covers |
|---|---|
| `test_expectations_linear.py` | The breach names of the page against the script (`only in document: ...` and `only in script: ...`, each name once, under the same id as the script); the headings against the checks of the script; that each documented breach fires on its one-fault board and that the clean board has none; that every `Rows:` key is a key of the script input; the coverage table against the ids of sections 3 to 7 of `docs/expectations.md` (each id once, no extra id, the second column one of `helper script`, `skill (file or git)` or `not checked`); that the page names every check the script cannot make; and the negative cases (a removed bullet, a made-up breach, a dropped or extra coverage row, a wrong id, a bad heading or bullet) on copies held in memory. |

To see a real failure, copy `docs/expectations-linear.md` to a scratch folder, edit the copy, and run the
test with `EXPECTATIONS_LINEAR_TEST_PAGE=<copy>`. The negative cases always read the real page.
