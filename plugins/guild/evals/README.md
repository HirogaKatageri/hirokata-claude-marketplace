# Guild evals and checks

This folder holds the checks of the guild plugin. Each folder has its own way to run.

| Folder | What it holds |
|---|---|
| `linear/` | The unit tests of the Linear backend. See `linear/README.md`. |
| `board/` | The checks of the local board and the Kumiai board. |
| `triggers/` | Prompts that test when a skill is chosen. |
| `behaviour/` | A planted-bug review that tests a reviewer. |

## The Linear recipe check

`skills/warehouse/scripts/linear-recipe-check.py` compares the recipes in sections 2 to 4 of
`skills/warehouse/references/linear.md` with what the tools really accept. It is one command, it makes
no network call, and it writes nothing. It never changes `linear.md`: it only reads it.

Run it from the repository root:

```bash
python3 -I plugins/guild/skills/warehouse/scripts/linear-recipe-check.py
```

It checks:

- every `orca linear` command and flag against `orca agent-context --json` (a positional name such as
  `query` of `search` is not a flag: `--query` is a defect);
- every Linear MCP tool name against `skills/warehouse/scripts/linear-mcp-tools.json`, and that the
  tool is not one that `orca linear` does. A tool named under `owner_decision_pending` in that file
  (today `get_user`, recipe 4.20) is a warning for each call, not a defect, because the owner has not
  decided yet;
- every `guild:` comment line and every worked Document title against the parsers of
  `skills/warehouse/scripts/linear_board.py`;
- every status and label name against the foundation's mapping;
- the quoting rule of `linear.md` section 4: no double quote in an `orca linear` line, and every free-text or
  configurable value in single quotes.

It prints one line for each defect, with the recipe number, then the warnings, then the recipes that carry no
call and a summary of the counts. The real page prints 0 defects and 1 warning (the `get_user` call of
recipe 4.20). The exit code is 0 when there is no defect, 1 when there is one, and 2 for a usage
error. Without Orca on the `PATH` it prints `skipped: orca is not installed`, skips the orca part only, and
runs the rest. A saved answer of `orca agent-context --json` can be given with `--agent-context <file>`.

When a recipe fails the check, correct the recipe. Do not relax the check.

The unit tests of this check live in `linear/` and run with the other Linear tests, from the repository
root:

```bash
python3 -I -m unittest discover -s plugins/guild/evals/linear -p 'test_*.py' -t plugins/guild/evals/linear
```
