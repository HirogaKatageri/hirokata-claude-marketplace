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
agent may call. The prefix `mcp__linear__` and the Linear MCP tool names in the check were checked against the real run
of 2026-12-10 (`linear.md` sections 0.2 and 0.3); the other two prefixes were not seen and stay
unconfirmed. They must be edited in the check and in the nine agent files together. It is free: it makes no call, runs no `orca` and no MCP tool, and writes no file. It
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

## The mock harness of the Linear and Orca calls (PROJ-020)

`tests/` holds the harness that lets a test check the calls a recipe makes, with no Linear and no Orca. A
strict stub `fixtures/orca` stands in for `orca`. It answers only the 30 `orca linear` commands frozen in
`fixtures/orca-linear-commands.json` (taken from Orca 1.4.267), exits 2 on an unknown command, an unknown or
repeated flag, a missing value or a missing required flag, and logs every call (`ORCA_STUB_LOG`). The canned
answers are in `fixtures/orca-answers.json` and `fixtures/mcp/`; the MCP tools and their parameters are in
`fixtures/mcp-linear-tools.json`. `tests/linear_mock.py` is the shared helper. The shapes of every answer,
every MCP tool name and every parameter were UNCONFIRMED until the real run (PROJ-020). The real run of
2026-12-10 aligned the MCP answers and parameters (see `open-facts.md`); each fixture still says in
`_shape_source` what is unconfirmed. Linear is not connected in Orca, so every Orca answer here is hand-made.

```bash
python3 -B -I -m unittest discover -s plugins/guild/evals/linear/tests -t plugins/guild/evals/linear/tests -p 'test_*.py'
```

These two folders hold no `__init__.py`, so the command at the top of this page does not run them: use the
command above. No test makes a network call, runs the real `orca` or writes outside a temporary folder.

| File | Covers |
|---|---|
| `tests/test_stub.py` | The stub itself: the frozen command table, each refusal (unknown command or flag, missing value, repeated flag, positional after a flag, missing required flag, `--help`), the call log, the fail-first-create scenario and that the real `orca` is never reached. |
| `tests/test_setup_check.py` | The setup check (`linear-setup-check.py`, `linear.md` 0.6) played as a session over the stub: each of the six messages with its exit code, the order of the steps, and the six messages word for word in the files that carry them (`check-in` SKILL.md, the script and `linear.md` 0.6; the other pages only point to them). |
| `tests/test_tool_split.py` | The tool split of `linear.md` 0.2 and 0.3: `orca linear` first, MCP only for Projects, Initiatives, Documents, label creation and Project or Initiative comments and status updates, the three MCP prefixes, and the tools that are not allowed. |
| `tests/test_recipe_calls.py` | The calls of the claim, log, finish, create-plan, approve, cancel and close-issue recipes against the stub, in the order of the recipe, with the lost-response retry (a blind retry is the control). The seven calls that are prose only are listed in `fixtures/recipes/not-checkable.json`. |

## The life walk (PROJ-020)

`life-walk/test_life_walk.py` walks one project through its whole life over mocked Linear rows and runs
`linear_board.py` at every stage with a fixed `now`: draft, proposed, approved, a plan claimed, a plan done,
a requirement closed by the roll-up, the project done, review, documentation, then finished as done
(Completed) or waiting for human review (the Project status `In Review`, no label), and the owner's Mark done
or Send back. At each stage the whole output is compared with `life-walk/expected/<stage>.json`; the moves are
applied the way `linear.md` 3.7 says and a second run must list no move. The scenarios (cancelled work, a plan
claimed in a project that is not approved, a reviewer who built a plan) are in `life-walk/stages/scenarios.json`.
The In Review move is made by the test with mocks; the real run of 2026-12-10 made the real move once.

```bash
python3 -B -I -m unittest discover -s plugins/guild/evals/linear/life-walk -t plugins/guild/evals/linear/life-walk
```

| File | Covers |
|---|---|
| `life-walk/test_life_walk.py` | Each stage output against the stored whole output; no move left after the moves are applied; no breach on a settled stage; the roll-up never moves a project into or out of `In Review`; the lists of each stage; determinism (two walks equal byte for byte); the stage fixtures against the input shape of `linear.md` 1.8; the thirteen scenarios; the walk finishes in under 30 seconds. |

To write the expected files again, run once with `LIFE_WALK_UPDATE_EXPECTED=1` and read every changed file by
eye. To see a real failure, copy `stages/` to a scratch folder, break one row (for example drop a reason
comment), and run with `LIFE_WALK_STAGES=<copy>`; or copy `linear_board.py` and run with
`LINEAR_TEST_BOARD_SCRIPT=<copy>`.

## The two Linear trigger cases (PROJ-020)

`../triggers/linear-check-in/` and `../triggers/linear-brief/` are trigger cases on a board that lives in
Linear. Each scaffold writes only `.guild/config.yaml` (`backend: linear`, the made-up example team `ENG`) into the scratch folder
of the eval. They are model driven and paid: never run them without the owner's permission. Whether the
grader key `tool` takes a pattern (`mcp__linear.*`) is unconfirmed until the first paid run; `allowed_tools`
already keeps the Linear tools out.

## The free runner `check.sh` (PROJ-020)

`check.sh` runs every free Linear check in one command. It needs no model, no server, no network and no
call to Linear, and it writes nothing in the repository. It prints one `PASS`, `FAIL` or `SKIP` line for each
check and ends with `N checks run, M passed`. A `SKIP` counts as run and not passed, so a skipped check never
looks like a pass. The exit code is 0 only when every check ran and passed. It never edits an existing eval.

From the repository root:

```bash
bash plugins/guild/evals/linear/check.sh          # the Linear checks
bash plugins/guild/evals/linear/check.sh --all    # and the four free local and Kumiai checks of evals/board
bash plugins/guild/evals/linear/check.sh --guards # only the three guards (under a second)
```

It takes about 45 seconds without `--all`. The four checks of `--all` are slow: about 25 minutes together on a busy computer. The checks run in this order:

1. The tests of the board script (`test_linear_board_*.py`), then every `test_*.py` of this folder. If the
   board script or its tests cannot be found, the line is `SKIP helper tests: <reason>`.
2. The mocked integration tests (`tests/`) and the life walk (`life-walk/`). The stub `orca` of
   `fixtures/orca` is first on `PATH` for every test run, and a check shows that `orca` on that `PATH` is the
   stub.
3. The agent-file check, the recipe check and the static trigger check.
4. The three guards.
5. With `--all`: `evals/board/schema-check.sh`, `issue-close-check.sh`, `upgrade-check.sh` and
   `kumiai-42-check.sh`. If `tursodb` is missing, each line is `SKIP <name>: tursodb not found`.

`LINEAR_EVALS_DIR` points the guards and the tests at a copy of this folder. This is how a guard is proven:
copy `plugins/guild/evals` to a scratch folder, add one fault (a second team key, a second object name, a
directory named `e2e`, a network import), and run `LINEAR_EVALS_DIR=<copy>/linear bash check.sh --guards`.
The run must fail.

### Every Linear check

| Check | What it covers | Free or paid | Command | Files it needs |
|---|---|---|---|---|
| Helper tests | `linear_board.py`: contract, parser, reading, lists, roll-up, breaches | Free | `python3 -I -m unittest discover -s plugins/guild/evals/linear -p 'test_linear_board_*.py' -t plugins/guild/evals/linear` | `skills/warehouse/scripts/linear_board.py`, `test_linear_board_*.py` |
| Unit suite | Every `test_*.py` of this folder: config reader, setup check, model, grammar, recipe check, agent files, dashboard, expectations | Free | `python3 -I -m unittest discover -s plugins/guild/evals/linear -p 'test_*.py' -t plugins/guild/evals/linear` | The pages and scripts the tests read, `fixtures/` |
| Mocked integration tests | The stub, the setup check as a session, the tool split, the calls of seven recipes | Free | `python3 -B -I -m unittest discover -s plugins/guild/evals/linear/tests -t plugins/guild/evals/linear/tests` | `tests/`, `fixtures/orca`, `fixtures/mcp/`, `fixtures/recipes/` |
| Life walk | One project from draft to done, to waiting for human review, to sent back, and the cancel and breach scenarios | Free | `python3 -B -I -m unittest discover -s plugins/guild/evals/linear/life-walk -t plugins/guild/evals/linear/life-walk` | `life-walk/`, `linear_board.py` |
| Agent-file check | The nine agent files against `linear.md` | Free | `python3 -I plugins/guild/evals/linear/agent_files_check.py` | `agent_files_check.py`, `plugins/guild/agents/` |
| Recipe check | The recipes of `linear.md` against the tools; it reads `orca agent-context --json` (a local read) when `orca` is installed | Free | `python3 -I plugins/guild/skills/warehouse/scripts/linear-recipe-check.py` | `linear-recipe-check.py`, `linear-mcp-tools.json` |
| Static trigger check | Every `case.yaml` under `evals/triggers/` parses; the two Linear cases have every key, the tool list `[Skill, Read, Glob, Grep]`, the graders with `max: 0` for `mcp__linear` and `orca linear`, and a prompt with no word of another skill; the eight old cases are `unchanged` | Free | `python3 -I plugins/guild/evals/linear/trigger-check.py` | `trigger-check.py`, `fixtures/trigger-cases.sha256`, `../triggers/` |
| Guard, no browser test | No browser driver is named in `evals/linear/` or `evals/triggers/linear-*`, and no directory named `e2e` exists | Free | `bash plugins/guild/evals/linear/check.sh --guards` | `check.sh` |
| Guard, no network | No test or script imports a network library or runs a download program. `socket` is imported only by the four earlier files that prove it is blocked | Free | `bash plugins/guild/evals/linear/check.sh --guards` | `check.sh` |
| Guard, no write outside the sandbox | The sandbox config holds exactly one team key, and `sandbox-setup.md` names the team only as `<team>` (the key comes from the config, or from the private copy named by `GUILD_SANDBOX_CONFIG`). Every Initiative and Project name is `guild-linear-sandbox`, and the closed list has one heading. In the four files of the run, no real id (a uuid that is not a fixture id, a short id prefix, a 32 character id, a sandbox address slug), no Linear address with a workspace name, and no home path appear in any text file of the plugin, and the shipped sandbox config holds the example key `ENG` | Free | `bash plugins/guild/evals/linear/check.sh --guards` | `sandbox-setup.md`, `sandbox-config.yaml`, `sandbox-report.md`, `open-facts.md` |
| The runner | All of the above, in one run, with a count | Free | `bash plugins/guild/evals/linear/check.sh` | All of the above |
| The four local and Kumiai checks | `schema-check.sh`, `issue-close-check.sh`, `upgrade-check.sh`, `kumiai-42-check.sh` | Free (needs `tursodb`) | `bash plugins/guild/evals/linear/check.sh --all` | `evals/board/`, `tursodb` |
| The two Linear trigger cases | `linear-check-in` and `linear-brief` still fire on a board that lives in Linear | **Paid. Not run without the owner's permission.** | `claude plugin eval plugins/guild/evals/triggers/linear-check-in` and `.../linear-brief` | `../triggers/linear-check-in/`, `../triggers/linear-brief/`, a signed-in `claude` |
| The board scenarios | The model-driven scenarios of the local and Kumiai boards | **Paid. Not run without the owner's permission.** | `evals/board/run.sh` | `evals/board/` |
| The plugin eval | All trigger and behaviour cases of the plugin | **Paid. Not run without the owner's permission.** | `claude plugin eval` | A signed-in `claude` |

The paid checks are never run by `check.sh`. If `claude` is not installed, or the eval needs a key, they are
listed as not run, and the free runner is not affected. If the owner allows the two trigger cases, the result
goes in the results section below, with the date. The first paid run also settles whether the grader key
`tool` takes a pattern (`mcp__linear.*`). If a case fires another skill (for example the one that handles an
issue tracker) the case failed, and the failure is a defect of the skill description for the owner. The prompt
is not changed to hide it.

### The sandbox setup

`sandbox-setup.md` is the one place where the guild writes to Linear for real. It creates a closed list of
objects in the one sandbox team (the `team` key of the sandbox config, `ENG` in the shipped example) only (the team labels, the project label, one Initiative and one Project, both named
`guild-linear-sandbox`), looks each one up by name first, and can be run twice without making a second copy.
It reads its names from `sandbox-config.yaml`. The repository's own `.guild/config.yaml` is never used and
never changed. The builder who follows it writes the report to `sandbox-report.md`, and the facts the run
settles go in `open-facts.md`, both in this folder. Both files were written by the real run of 2026-12-10,
not by the runner. The sandbox guard above must pass before any real write, and runs again
after the run's corrections.

### The version pin of `kumiai-42-check.sh`

`evals/board/kumiai-42-check.sh` pins the plugin version at `11.5.0` (the line `plugin.json version is 11.5.0`,
and several lines about version text). The release project (PROJ-021) moves the version to 11.6.0 and updates
that pin in the same commit. A failure of that check after the bump is therefore not a regression of the Linear
work. Before the bump it passes at 11.5.0. This project does not edit that script.

### Files that this project may add

PROJ-020 adds files only under `plugins/guild/evals/linear/` and `plugins/guild/evals/triggers/linear-*/`.
To check, with `<start>` the commit before the project (the commit of PROJ-019):

```bash
git status --porcelain -- plugins/guild/evals
git diff --stat <start> -- plugins/guild/evals
```

Every path must start with `plugins/guild/evals/linear/` or `plugins/guild/evals/triggers/linear-`. The eight
old trigger cases, the behaviour case and `evals/board/` have no changed line. The static trigger check proves
the eight cases with their `sha256` sums.

### Results

**After the real run and the fix round (PLAN-333 to PLAN-336).** Run on 2026-12-10 from the repository root, on
the branch `feat/guild-linear-backend`, after `linear.md` and the fixtures were aligned with the real answers and
after the one fix round of the review. Nothing here is a paid run. The slow board checks (`check.sh --all`) were
not run in this pass, and `kumiai-42-check.sh` was not run again: the fix round changed no line about the local
or the Kumiai board.

| Check | Exit code |
|---|---|
| `python3 -I -m unittest discover -s plugins/guild/evals/linear -p 'test_*.py' -t plugins/guild/evals/linear` (1273 tests) | 0 |
| `bash plugins/guild/evals/linear/check.sh` (15 checks, 15 passed) | 0 |
| mocked integration tests, `tests/` (93 tests) | 0 |
| life walk (35 tests) | 0 |
| `python3 -I plugins/guild/evals/linear/agent_files_check.py` | 0 |
| `python3 -I plugins/guild/skills/warehouse/scripts/linear-recipe-check.py` (0 defects, 4 warnings: `get_user` three times, one `orca linear` call in prose) | 0 |

Before the fix round the same runner exited 1: 14 of 15 checks passed, and `tests/` had 3 failures. Two tests
held the old signature `mcp get_project {id}` in the table `MUST_COME_BEFORE` of `tests/test_recipe_calls.py`,
and one failed on 15 calls of `skills/check-in/references/board-linear.md` that wrote `get_project {"id": ...}` or
`get_initiative {"id": ...}`. `get_project` and `get_initiative` take `query`, so the page and the two test lines
were changed (PLAN-333). The unit suite runs 1273 tests (the first record of this run said 1203); the new test of the two
tool tables (`test_linear_mcp_tool_tables.py`) adds 4 of them.

**The real run.** On 2026-12-10 the orchestrator made one real run on Linear, in the owner's own team (shown in this folder as the example key `ENG`), with `sandbox-setup.md`
and `sandbox-config.yaml`. It made 17 team issue labels, one workspace project label (`proposed`), one
Initiative and one Linear Project (both `guild-linear-sandbox`), then wrote on those two only: a Project status
move to In Review and back, a Guild record, a project label, a patch, six comments and two status updates.
The report is `sandbox-report.md` and the facts are in `open-facts.md`. The second pass created nothing. Orca for
Linear is not connected, so every Orca step is untested (it ran with the stub only).

**Before the real run (2026-12-10).** The results below are the earlier run of 2026-12-10, at the commit of
PROJ-019 (2344d48), before the release project.

| Check | Exit code |
|---|---|
| `bash plugins/guild/evals/linear/check.sh` (15 checks, 15 passed) | 0 |
| `bash plugins/guild/evals/linear/check.sh --all` (19 checks, 19 passed) | 0 |
| `evals/board/schema-check.sh` | 0 |
| `evals/board/issue-close-check.sh` | 0 |
| `evals/board/upgrade-check.sh` | 0 |
| `evals/board/kumiai-42-check.sh` (at plugin version 11.5.0) | 0 |

The four last checks were also run one by one, each with exit code 0. `tursodb` was installed, so none was
skipped. The static trigger check reported the eight old cases as `unchanged` and the two Linear cases as
passing. The two Linear trigger cases, `evals/board/run.sh` and `claude plugin eval`: **not run**. They are
paid and need the owner's permission.
