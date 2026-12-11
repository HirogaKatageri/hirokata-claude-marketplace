<!-- Part of the guild:check-in skill. SKILL.md links here at the step that needs it. -->

# Check-in: Step 1.1, the board

**Contents**

- On `backend: kumiai`: checks a to d, finish-as and close-as
- On `backend: linear`: the setup check and its seven messages, labels, the first check-in
- On `backend: local`: the first check-in (config and `.gitignore`), the schema version check, the upgrades from 13, 12 and 11

Step 1.1 of the guild:check-in skill: connect to the board, set it up on a first check-in, and upgrade an old local board. The **Backend** section of the skill says which branch applies.

### 1.1 The board

**On `backend: kumiai`** there is no file to create and no schema to apply. Run these in order and
stop at the first failure (recipes in the warehouse's `references/kumiai.md`, sections 0.1 and
0.6):

a. A Kumiai tool is connected (the **Backend** section of the check-in skill), else stop with the `claude mcp add` line.
b. `whoami {}`: `contract` must be a 4.x contract (the rule, and the script that applies it, are the
   warehouse's `references/kumiai.md` section 0.6). Run
   `contract-gate.py` once: pass the whole `whoami` result on stdin (`kumiai.md` 0.6 shows the
   command), never inside a double-quoted argument. Keep the two words it prints after `accept` for the
   whole session. The first is the fact **finish-as**: `for-human-review` on contract 4.1 or later,
   `done` on a 4.0.x server or a minor it cannot read. The second is the fact **close-as**:
   `close-issue` on contract 4.2 or later (an issue is dropped with `close_issue` and a reason, and
   taken back with `reopen_issue`), `update-issue` on 4.0.x and 4.1.x or a minor it cannot read (the
   old way, and never the new tools). Never read them from the plugin version or a config key, and never write them to the config or the board. A `refuse`
   line stops with its message: any other major, or an unreadable value, stops with "this guild
   plugin needs a Kumiai 4.x server and the server reports {contract}", and a 3.x server also gets
   "use a Kumiai 4.x server, or install the guild plugin 11.2 line for a 3.x server". An
   `UNAUTHENTICATED` stops with "authenticate in `/mcp`". A shift runs through this step and keeps
   the same answer.
c. **No `.guild/config.yaml`, check-in only:** `AskUserQuestion` which backend holds the board
   (**local**, **kumiai** or **linear**). For `kumiai` call `list_workspaces`, let the user pick one (or
   create one with `create_workspace`, named by the user), then write the config with `backend:
   kumiai`, `kumiai:` `url` and `workspace`, and the `.gitignore` below minus the `guild.db`
   lines. Never write a workspace id the user did not pick. A shift never sets up a board.
d. **A config exists:** the `kumiai.workspace` id is the one `list_workspaces` holds. A workspace
   that holds guild 10 data (a plan with its own approval) is not converted: check-in asks the
   user to start a new workspace, a shift stops and reports it.

**On `backend: linear`** there is no file to create, no `schema.sql` to apply and no schema version to
read. Setup only reads. It stops at the first failure, except that checks 1, 2 and 3 are all made and
named together. **Run the script and show its stop line:** the session makes each read of the warehouse's
`references/linear.md` section 0.6, in order, gives the answers to `linear-setup-check.py` as that section
shows, and prints each `stop` line it answers, word for word, with the angle brackets filled in. The
script holds the rule. The words below are the same as its messages, and they are written here once:
`board-linear.md` and `guild:shift` point at them.

1. `orca` is not on the PATH: `Orca is not installed: the Linear backend needs the orca command.`
2. `orca linear team list` fails or returns no team: `Orca is installed but Linear is not connected: "orca linear team list" returned no team. Connect Linear in Orca.`
3. No Linear MCP tool exists under any prefix, or a tool answers that it is not signed in: `The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp.`
4. The configured team is not in the team list (compared as written, case-sensitively, by its key only): `Team "<KEY>" from .guild/config.yaml was not found in Linear. Teams found: <teams>.`
5. The team lacks a status the guild needs, one line for each missing status: `Team "<KEY>" has no status "<name>" that the guild needs.`
6. Initiatives are refused because the workspace plan has none: `Initiatives are not available in this Linear workspace: goals will be kept as a label instead.`
7. The Project status `In Review` is missing: `The workspace has no Project status named 'In Review'. Add it in Linear: Settings, Projects, Project statuses, add 'In Review' in the In Progress group. Then run again.`

The first five are stops. The sixth is not a stop and not a step of setup: the script does not read the
Initiatives, and a read that says the plan has none proves nothing. Say it to the user once, and keep
goals as a label, only when the create of an Initiative is refused because the workspace plan has none
(`linear.md` recipe 4.1). A refusal for another reason (rights, a rate limit, not signed in) is reported
in its own words and is never read as "no initiatives". Only a create proves it, so this check belongs to
the moment the first Initiative is made.

The seventh is not a step of setup either. No tool reads the Project statuses, so setup cannot check
`In Review` and says "not checked" for it. The first write that sets `In Review` (recipe 4.14) stops with
the seventh message when it is refused or the status is unknown. `In Review` was seen on 2026-12-10: the
run moved a Project to it and back once for real.

A check whose input failed (message 4 needs the team list, message 5 needs the team) is skipped, and the
script's `skip` line says so. When Orca and the MCP server are on different Linear workspaces, the team
check runs on the Orca list, and a team the MCP tools cannot find is reported by the first MCP call that
names it, in the error words of `linear.md`. Do not guess which side is wrong. Several teams with the
same name but different keys are told apart by the key only.

**Labels, check-in only.** When the checks pass, read the team's labels (`orca linear team labels`) and
the workspace project labels (`list_project_labels`), and create the labels the guild needs and the team
lacks with the label bootstrap of `linear.md` section 1.3 (label creation is an MCP call, and Orca may
use a label only after it exists). A label that exists under the same name in another case is used as
found and not created again. Say in one line which labels were created. **A shift never creates a
label:** it stops with a message that names each missing label. Setup creates nothing else.

Only `proposed` and the other labels of `linear.md` section 1.3 are created. No label marks a project
that waits for review: it waits as the Project status `In Review`. The workspace needs that status.
Setup cannot check it, because no tool reads Project statuses. If the first move into review is
refused, message 7 above is shown.

**No `.guild/config.yaml`, check-in only:** the backend question of 1.1c above has `linear` as its third
answer. For `linear` run `orca linear team list`, let the user pick the team, and write the config with
`backend: linear` and a `linear:` block with `team: <KEY>`, the picked team key (and any other key
`linear.md` section 0.1 marks as required). The `.gitignore` is the one of `backend: local` below minus the
`guild.db` lines. Never write a team key the user did not pick. A key the user gives that is not in the
list is asked again, and nothing is written. A shift never sets up a board. **A config exists:** its team
key is the one of message 4.

Then go to 1.2 (from the Kumiai branch and from the Linear branch). Everything below in 1.1 is for `backend: local`.

**No `.guild/config.yaml`** — a first check-in:

```bash
mkdir -p .guild
tursodb .guild/guild.db < "${CLAUDE_PLUGIN_ROOT}/schema.sql"
cat > .guild/config.yaml <<'YAML'
# guild configuration. Committed to git.
version: 7
backend: local
YAML
printf 'guild.db\nguild.db-*\nguild.db.*\nguild.v*\ndashboard.html\n' > .guild/.gitignore
```

**A config exists.** Check the board version:

```sql
SELECT version FROM schema_version WHERE id = 1;
```

- **14** → current. Re-apply the schema. It is idempotent, and re-applying is how a fixed view
  or trigger reaches the board: `tursodb .guild/guild.db < "${CLAUDE_PLUGIN_ROOT}/schema.sql"`.
- **13** → the board needs the upgrade to version 14 (`${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-5.md`). **Never
  re-apply `schema.sql` to a 13 board first**: the new triggers would be in place, but the issues
  already open on cancelled work would stay open and the version would stay at 13. Version 14 adds
  no table and no column. From now on a cancel closes the `open` and `in-progress` issues of the
  cancelled work as `wontfix`, with a `moved` and a `closed` event, and the upgrade closes the issues
  that are already open on work that was cancelled before (each with a reason that names the
  cancelled row, and the actor `upgrade`). It backs the board up to `.guild/guild.v13.db` (never
  overwriting a backup), moves no goal, project, requirement or plan, keeps every fix plan and
  `fix_ref`, and can be run again:

  ```bash
  bash "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-13-to-14.sh"
  ```

  **Check-in only:** `AskUserQuestion`: **Upgrade to version 14** (say what the paragraph above
  says, then run the script from the project root and show its output) or **Stop**. **A shift**
  runs the script without asking, because it works on a copy and swaps in only a verified one,
  and says so in its report. If the script exits with anything but 0, stop and show its message.
  Exit 4 means another process holds the board: nothing was changed. After a successful upgrade,
  re-apply the schema as for version 14 and go on. Tell the user how many issues it closed (the
  script prints the number) and that the counts of open issues drop by that many.
- **12** → the board needs the upgrade to version 13 (`${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-3.md`), then the one to
  14. **Never re-apply `schema.sql` to a 12 board first**: tursodb does not stop at an error, and
  the old tables would keep their old CHECK lists, so `cancelled` would be refused. The upgrade
  backs the board up to `.guild/guild.v12.db` (never overwriting a backup), adds the `cancelled`
  status and the goal switch `auto_close` (true on every goal), changes no row, closes no goal, and
  can be run again:

  ```bash
  bash "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-12-to-13.sh"
  ```

  **Check-in only:** `AskUserQuestion`: **Upgrade to version 13, then 14** (say what the
  paragraph above says, then run the script from the project root and show its output) or
  **Stop**. **A shift** runs the script without asking, because it works on a copy and swaps in
  only a verified one, and says so in its report. If the script exits with anything but 0, stop
  and show its message. Exit 4 means another process holds the board: nothing was changed. After
  a successful upgrade the board is at 13: do not re-apply `schema.sql`, go on as for a 13 board
  (the upgrade to 14 above). Tell the user that a goal meant to stay open forever (a standing
  goal) needs `auto_close` set to 0 (`board-sql.md` § *Standing goal*).
- **11** → **stop and report.** A version 11 board is upgraded to 12 **by hand**, then check-in
  upgrades it to 13 and then to 14: `bash "${CLAUDE_PLUGIN_ROOT}/skills/check-in/scripts/upgrade-11-to-12.sh"`
  (`${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-2.md`), then check in again. Do not run it, and never apply `schema.sql`
  to an 11 board.
- **Below 11, or no such table** → an older board. Version 11 is a fresh start and nothing
  converts it (`${CLAUDE_PLUGIN_ROOT}/docs/migration-v11.md`). **Check-in only:** `AskUserQuestion`: **Archive and
  start fresh** (rename `.guild/guild.db` to `.guild/guild.v10.db`, create a new board as
  above, set `version: 7`) or **Stop**. Never delete the old file. A shift stops and reports.
