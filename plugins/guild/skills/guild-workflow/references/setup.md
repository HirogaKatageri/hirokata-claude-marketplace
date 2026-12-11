<!-- Part of the guild:guild-workflow skill. planning.md links here at the step that needs it. -->

# Planning: Step 1, the board

**Contents**

- On `backend: kumiai`: checks a to d, close-as
- On `backend: linear`: the setup check and its six messages, labels, the first use
- On `backend: local`: the first use (config and `.gitignore`), the schema version check, the stop for a board at 11, 12 or 13

Step 1 of the planning steps (`planning.md`) of the guild:guild-workflow skill: connect to the board, set it up on first use, and stop on a local board too old to use. The **Backend** section of `planning.md` says which branch applies.

### The board

**On `backend: kumiai`** there is no file to create and no schema to apply. Run these in order and
stop at the first failure (recipes in the warehouse's `references/kumiai.md`, sections 0.1 and
0.6):

a. A Kumiai tool is connected (the **Backend** section of `planning.md`), else stop with the `claude mcp add` line.
b. `whoami {}`: `contract` must be a 4.x contract (the rule is the warehouse's
   `references/kumiai.md` section 0.6). Apply that rule once. Keep its **close-as** for
   the whole session. It is
   `close-issue` on contract 4.2 or later (an issue is dropped with `close_issue` and a reason, and
   taken back with `reopen_issue`), `update-issue` on 4.0.x and 4.1.x or a minor it cannot read (the
   old way, and never the new tools). Never read it from the plugin version or a config key, and never write it to the config or the board. A `refuse`
   line stops with its message: any other major, or an unreadable value, stops with "this guild
   plugin needs a Kumiai 4.x server and the server reports {contract}", and a 3.x server also gets
   "use a Kumiai 4.x server, or install the guild plugin 11.2 line for a 3.x server". An
   `UNAUTHENTICATED` stops with "authenticate in `/mcp`".
c. **No `.guild/config.yaml`:** `AskUserQuestion` which backend holds the board
   (**local**, **kumiai** or **linear**). For `kumiai` call `list_workspaces`, let the user pick one (or
   create one with `create_workspace`, named by the user), then write the config with `backend:
   kumiai`, `kumiai:` `url` and `workspace`, and the `.gitignore` below minus the `guild.db`
   lines. Never write a workspace id the user did not pick.
d. **A config exists:** the `kumiai.workspace` id is the one `list_workspaces` holds. A workspace
   that holds guild 10 data (a plan with its own approval) is not converted: ask the user to start
   a new workspace.

**On `backend: linear`** there is no file to create, no `schema.sql` to apply and no schema version to
read. Setup only reads. It stops at the first failure, except that checks 1, 2 and 3 are all made and
named together. **Run the setup check yourself and show its stop line:** make each read of steps a to g of the
warehouse's `references/linear.md` section 0.6, in its order, decide each step by its table, and print
each `stop <step> <message>`, `skip <step> ...` or `pass ...` line, word for word, with the angle brackets
filled in. Section 0.6 holds the rule and every message. The main messages are below, in the same words,
so that they can be named by number.

1. `orca` is not on the PATH: `Orca is not installed: the Linear backend needs the orca command.`
2. `orca linear team list` fails or returns no team: `Orca is installed but Linear is not connected: "orca linear team list" returned no team. Connect Linear in Orca.`
3. No Linear MCP tool exists under any prefix, or a tool answers that it is not signed in: `The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp.`
4. The configured team is not in the team list (compared as written, case-sensitively, by its key only): `Team "<KEY>" from .guild/config.yaml was not found in Linear. Teams found: <teams>.`
5. The team lacks a status the guild needs, one line for each missing status: `Team "<KEY>" has no status "<name>" that the guild needs.`
6. Initiatives are refused because the workspace plan has none: `Initiatives are not available in this Linear workspace: goals will be kept as a label instead.`

The first five are stops. The sixth is not a stop and not a step of setup: the check does not read the
Initiatives, and a read that says the plan has none proves nothing. Say it to the user once, and keep
goals as a label, only when the create of an Initiative is refused because the workspace plan has none
(`linear.md` recipe 4.1). A refusal for another reason (rights, a rate limit, not signed in) is reported
in its own words and is never read as "no initiatives". Only a create proves it, so this check belongs to
the moment the first Initiative is made.

A check whose input failed (message 4 needs the team list, message 5 needs the team) is skipped, with its
`skip` line of 0.6. A team that is in the Orca list but in no Linear MCP list, or in the list of more than
one prefix, is a stop with the other step d messages of 0.6 (Orca and the MCP server may be signed in to
different accounts). Do not guess which side is wrong. Several teams with the
same name but different keys are told apart by the key only.

**Labels.** When the checks pass, read the team's labels (`orca linear team labels`) and
the workspace project labels (`list_project_labels`), and create the labels the guild needs and the team
lacks with the label bootstrap of `linear.md` section 1.3 (label creation is an MCP call, and Orca may
use a label only after it exists). A label that exists under the same name in another case is used as
found and not created again. Say in one line which labels were created. Setup creates nothing else.

Only `proposed` and the other labels of `linear.md` section 1.3 are created.

**No `.guild/config.yaml`:** the backend question of check c above has `linear` as its third
answer. For `linear` run `orca linear team list`, let the user pick the team, and write the config with
`backend: linear` and a `linear:` block with `team: <KEY>`, the picked team key (and any other key
`linear.md` section 0.1 marks as required). The `.gitignore` is the one of `backend: local` below minus the
`guild.db` lines. Never write a team key the user did not pick. A key the user gives that is not in the
list is asked again, and nothing is written. **A config exists:** its team
key is the one of message 4.

Then read the roster, the rest of Step 1 (from the Kumiai branch and from the Linear branch). Everything below is for `backend: local`.

**The schema is not in the plugin.** It is `guild/schema.sql` in the guild's GitHub repository. Download
it into a scratch file before each apply, and apply that file:

```bash
SCHEMA=$(mktemp -d)/schema.sql
curl -fsSL https://raw.githubusercontent.com/HirogaKatageri/hirokata-claude-marketplace/main/guild/schema.sql -o "$SCHEMA" || echo "SCHEMA DOWNLOAD FAILED"
```

A failed download stops the setup: report it and apply nothing.

**No `.guild/config.yaml`** — first use. Download the schema as above, then:

```bash
mkdir -p .guild
tursodb .guild/guild.db < "$SCHEMA"
cat > .guild/config.yaml <<'YAML'
# guild configuration. Committed to git.
version: 7
backend: local
YAML
printf 'guild.db\nguild.db-*\nguild.db.*\nguild.v*\n' > .guild/.gitignore
```

**A config exists.** Check the board version:

```sql
SELECT version FROM schema_version WHERE id = 1;
```

- **14** → current. Re-apply the schema. It is idempotent, and re-applying is how a fixed view
  or trigger reaches the board: download the schema as above, then `tursodb .guild/guild.db < "$SCHEMA"`.
- **11, 12 or 13** → **stop and report.** This plugin no longer ships the upgrade scripts. Say:
  "This board is at version {n}. Upgrade it to version 14 with guild plugin 11.6.1, then run this
  skill again." Never apply `schema.sql` to an 11, 12 or 13 board: tursodb does not stop at an
  error, so the old tables would keep their old rules and the board would be left half changed.
- **Below 11, or no such table** → an older board. Version 11 is a fresh start and nothing
  converts it (the migration guide ships with guild plugin 11.6.1). `AskUserQuestion`: **Archive and
  start fresh** (rename `.guild/guild.db` to `.guild/guild.v10.db`, create a new board as
  above, set `version: 7`) or **Stop**. Never delete the old file.
