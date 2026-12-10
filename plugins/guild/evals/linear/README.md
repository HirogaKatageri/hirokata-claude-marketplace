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

The tests read the page, not a copy of it, so the page and the tests cannot drift apart without a test
failing.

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
