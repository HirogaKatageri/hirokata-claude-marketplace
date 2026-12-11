# The warehouse on Linear: the same board, kept in Linear

**Contents**

- 0. Preamble
  - 0.1 Which backend, which team, and the linear: keys
  - 0.2 Which tools: the three prefixes and the one-prefix rule
  - 0.3 The tool split: orca linear first, the Linear MCP tools only for the rest
  - 0.4 Errors
  - 0.5 Status words and priority
  - 0.6 Setup check
- 1. Guild names against Linear names
  - 1.1 Where each guild object lives, and the key rule
  - 1.2 Goals: the Initiative on demand and the goal markers
  - 1.3 Labels and the label bootstrap
  - 1.4 What Linear cannot hold alone
  - 1.5 The Guild record
  - 1.6 The comment grammar
  - 1.7 The Document title grammar
  - 1.8 Helper input and output
- 2. Operation map
- 3. Reference
  - 3.1 Where each recipe writes which comment kind
  - 3.2 Attribution and time
  - 3.3 Reasons
  - 3.4 Failure paths
  - 3.5 Lost response after a create
  - 3.6 Read, check, write, read back
  - 3.7 Status roll-up: who rolls up, and applying the moves
  - 3.8 Recovery of a multi-write recipe
- 4. Recipes
  - 4.1 Goal
  - 4.2 Project
  - 4.3 Propose
  - 4.4 Approve
  - 4.5 Stop on a wrong requirement
  - 4.6 Shape of a run
  - 4.7 Requirement
  - 4.8 Plan
  - 4.9 Claim, log, finish: the builder's own calls
  - 4.10 A failed plan and a retry
  - 4.11 Issues by source
  - 4.12 Fix plans, closing and reopening an issue
  - 4.13 Record the review
  - 4.14 Record the documentation
  - 4.15 Tools the plugin no longer uses
  - 4.16 Doc write
  - 4.17 Links between docs
  - 4.18 Supersede a doc
  - 4.19 Move comments (the event feed)
  - 4.20 Last check-in
  - 4.21 Shift records
  - 4.22 Daily reads
  - 4.23 Breaches (the invariants)
  - 4.24 Cancel work, with a reason
  - 4.25 Reopen
  - 4.26 Goals that close, and standing goals
  - 4.27 Import a local board
- 5. Things not to do, and known limits

Load this page when `.guild/config.yaml` says `backend: linear`. With `backend: local`, or with no
`backend:` line and no `linear:` block (or no config file), nothing here applies: read `queries.md`
and write SQL. With `backend: kumiai`, read `kumiai.md`. A `linear:` block with no `backend:` line is a
stop, not a local board (section 0.1).

**Linear is the board. It is not a mirror.** The guild's goals, projects, requirements, plans, review
findings, work logs and library documents live in Linear, and the guild skills read and write them
there. Where Linear cannot hold a guild fact alone, section 1.4 names the gap and the one agreed way
the model closes it. Nothing is copied to another board.

The model is the same four levels as on the other backends: goal, project, requirement, plan. The user
approves a **project** once, in the check-in chat. A plan has no approval of its own. Builders move the
status of their own plans. Linear shows the status, and Linear enforces none of these rules (section
0.4).

This guide is the Linear counterpart of `kumiai.md`. Sections 0 and 1 are the preamble and the data model.
Sections 2 to 4 are the operation map, the reference and the recipes.

Tools are written by bare name (`save_project`) or by their `orca linear` command. The callable prefix
of the Linear MCP tools depends on how the server is connected: section 0.2 lists the three prefixes.
Section 0.3 says which tool set does what.

This guide is one file on purpose: its section numbers are fixed and other files cite them, and a number
does not move.

---

## 0. Preamble

### 0.1 Which backend, which team, and the linear: keys

```bash
# The tests extract this block: it is the FIRST fenced block under the 0.1 heading. Keep it first.
cfg=.guild/config.yaml
backend=local; team=
status_todo='Todo'; status_in_progress='In Progress'; status_done='Done'; status_canceled='Canceled'
status_project_in_review='In Review'
label_review_finding='review-finding'; label_capability_prefix='capability-'
label_kind_build='kind-build'; label_kind_fix='kind-fix'
label_source_review='source-review'; label_source_execution='source-execution'
label_source_requirement='source-requirement'; label_source_discovered='source-discovered'
label_source_user='source-user'
label_severity_critical='severity-critical'; label_severity_major='severity-major'
label_severity_minor='severity-minor'; label_severity_nit='severity-nit'
label_project_proposed='proposed'
label_goal_standing='goal-standing'; label_goal_cancelled='goal-cancelled'
sandbox_initiative='guild-linear-sandbox'; sandbox_project='guild-linear-sandbox'
if [ -e "$cfg" ]; then
  # Key line only: skip lines whose first non-blank character is #, accept indentation and no space
  # after the colon, strip the carriage return, a trailing comment and the quotes.
  line=$(awk '{ sub(/\r$/, "") } /^[ \t]*#/ { next }
    /^[ \t]*backend[ \t]*:/ { v = $0; sub(/^[^:]*:/, "", v)
      sub(/(^|[ \t]+)#.*$/, "", v); gsub(/^[ \t]+|[ \t]+$/, "", v); gsub(/["\047]/, "", v)
      print "found " v; exit }' "$cfg") || { echo "STOP: $cfg exists and cannot be read"; exit 1; }
  # One key of the linear: block. Only the ends are trimmed, so a name such as "In Progress" stays whole.
  linear_key() {
    awk -v k="$1" '{ sub(/\r$/, "") } /^[ \t]*#/ { next }
      /^linear[ \t]*:/ { b = 1; next } b && /^[^ \t]/ { b = 0 }
      b && $0 ~ ("^[ \t]*" k "[ \t]*:") { v = $0; sub(/^[^:]*:/, "", v)
        sub(/(^|[ \t]+)#.*$/, "", v); gsub(/^[ \t]+|[ \t]+$/, "", v); gsub(/["\047]/, "", v)
        print v; exit }' "$cfg"
  }
  case "$line" in
    "found local")  backend=local ;;
    "found kumiai") backend=kumiai ;;
    "found linear") backend=linear ;;
    "") if grep -q '^linear[[:space:]]*:' "$cfg"; then
          echo "STOP: $cfg has a linear: block but no backend: line. Which backend does this board use?"; exit 1; fi ;;
    *)  echo "STOP: backend is '${line#found }', not local, kumiai or linear"; exit 1 ;;
  esac
  if [ "$backend" = linear ]; then
    for key in team status_todo status_in_progress status_done status_canceled status_project_in_review \
        label_review_finding label_capability_prefix label_kind_build label_kind_fix \
        label_source_review label_source_execution label_source_requirement \
        label_source_discovered label_source_user \
        label_severity_critical label_severity_major label_severity_minor label_severity_nit \
        label_project_proposed label_goal_standing label_goal_cancelled \
        sandbox_initiative sandbox_project; do
      value=$(linear_key "$key") || { echo "STOP: $cfg exists and cannot be read"; exit 1; }
      # An empty value counts as absent: the default stays. Only team has no default.
      [ -n "$value" ] && printf -v "$key" '%s' "$value"
    done
    case "$team" in
      ""|*[[:space:]]*) echo "STOP: linear.team in $cfg is empty or has more than one word: fix .guild/config.yaml"; exit 1 ;;
    esac
  fi
fi
```

The rules the lines above carry:

- **A missing file, or a file with no `backend:` line and no `linear:` block, means `local`.** Nothing
  else is read, and nothing of this page applies. (A `kumiai:` block with no `backend:` line is a stop
  of the Kumiai guide and of step 0 of the warehouse skill, not of this reader.)
- **A file that exists and cannot be read is a stop.** Do not hide the read error (no
  redirect of the error output to the null device): a board chosen by a failed read is a board chosen by guessing.
- **The value is compared as written, case-sensitively.** `local`, `kumiai` and `linear` are the only
  three words. Any other value (`Linear`, `cloud`, an empty value) is a stop that names the value. The
  first `backend:` line wins when there are two.
- **A `linear:` block with no `backend:` line is a stop that asks the user** which backend the project
  uses. It never falls through to the local board.
- **`backend: linear` with a missing, empty or multi-word `linear.team` is a stop** that tells the user
  to fix `.guild/config.yaml`. The team key keeps the case it was written in (Linear matches keys
  itself, and the setup check of 0.6 names a team that is not found). Spaces at the ends are trimmed.
- **A `kumiai:` block together with `backend: linear` is ignored.** Nothing stops.
- **A key the reader does not know is ignored**, and a key with an empty value keeps its default.
- **The reader never writes the config.** Writing it for the user belongs to the first check-in.

The team key is the one value that decides whose Linear team the guild reads and writes, and it comes
from `.guild/config.yaml` `linear.team` of the repository (a setting of each repository) and nowhere else. The plugin has no fixed team. Never guess it.

The `linear:` block is flat `key: value` lines. These are all the keys it accepts. A skill that needs a
status or a label name uses the variable of the key, never the default word:

| Key | Meaning | Default |
|---|---|---|
| `team` | the Linear team key (for example `ENG`), required | none, required |
| `status_todo` | name of the team status for open work | `Todo` |
| `status_in_progress` | name of the team status for work in progress | `In Progress` |
| `status_done` | name of the team status for finished work | `Done` |
| `status_canceled` | name of the team status for cancelled work | `Canceled` |
| `status_project_in_review` | name of the Linear Project status of a project that waits for human review (exists in the test workspace of the real run, type started: seen on 2026-12-10) | `In Review` |
| `label_review_finding` | team label that marks an issue as a review finding | `review-finding` |
| `label_capability_prefix` | prefix of the capability labels; the label of a capability is the prefix and the capability word, for example `capability-rust` | `capability-` |
| `label_kind_build` | team label for a plan of kind `build` | `kind-build` |
| `label_kind_fix` | team label for a plan of kind `fix` | `kind-fix` |
| `label_source_review` | team label for a finding of source `review` | `source-review` |
| `label_source_execution` | team label for a finding of source `execution` | `source-execution` |
| `label_source_requirement` | team label for a finding of source `requirement` | `source-requirement` |
| `label_source_discovered` | team label for a finding of source `discovered` | `source-discovered` |
| `label_source_user` | team label for a finding of source `user` | `source-user` |
| `label_severity_critical` | team label for severity `critical` | `severity-critical` |
| `label_severity_major` | team label for severity `major` | `severity-major` |
| `label_severity_minor` | team label for severity `minor` | `severity-minor` |
| `label_severity_nit` | team label for severity `nit` | `severity-nit` |
| `label_project_proposed` | workspace project label for a proposed project | `proposed` |
| `label_goal_standing` | marker of a standing goal (`auto_close` false) on an Initiative | `goal-standing` |
| `label_goal_cancelled` | marker of a cancelled goal on an Initiative | `goal-cancelled` |
| `sandbox_initiative` | name of the Initiative that real-write checks use | `guild-linear-sandbox` |
| `sandbox_project` | name of the Linear Project that real-write checks use | `guild-linear-sandbox` |

An example of a config that sets one status name and nothing else but the team:

```yaml
backend: linear
linear:
  team: ENG
  status_todo: "To Do"
```

**Names that could collide with ordinary labels.** Words such as `fix`, `build`, `user` and `review`
are likely to exist already in a team as ordinary labels. The guild therefore qualifies each group with
a family prefix, once, in the defaults above: `capability-` for capabilities, `kind-` for the plan kind,
`source-` for the source of a finding, `severity-` for severity and `goal-` for the goal markers. The
two names the owner chose, `review-finding` and `proposed`, stay as they are. A
team may rename any of them with a key of the table. Section 1.3 copies these defaults exactly.

### 0.2 Which tools: the three prefixes and the one-prefix rule

The guild reaches Linear in two ways (the split is in 0.3): the `orca linear` commands, which need
Orca with Linear connected, and the Linear MCP tools, which need the hosted Linear MCP server. This
section is only about how the MCP server is connected and which name you call.

The plugin declares the hosted server in its `.mcp.json`, next to `kumiai`:

```json
"linear": {
  "type": "http",
  "url": "https://mcp.linear.app/mcp"
}
```

<!-- Source of the address and the transport: the official Linear plugin of the Claude plugins
marketplace (`external_plugins/linear/.mcp.json`) declares type `http` and url
`https://mcp.linear.app/mcp`. Confirmed on 2026-12-10. -->

How the server is connected decides the name you call:

| Connection | Callable name | Status of the name |
|---|---|---|
| the guild plugin's `.mcp.json`, server `linear` | `mcp__plugin_guild_linear__<tool>` | the form follows the Kumiai row of `kumiai.md` 0.1; still unconfirmed: the sandbox run of 2026-12-10 had no Linear tool under this prefix |
| `claude mcp add --scope project --transport http linear https://mcp.linear.app/mcp` | `mcp__linear__<tool>` | **confirmed on 2026-12-10**: the sandbox run made every call under this prefix, and it was the only prefix with Linear tools in that session |
| the claude.ai connector | `mcp__claude_ai_Linear__<tool>` | still unconfirmed: the connector was not present in the sandbox run, so this is the expected form |

The guide uses the bare name (`save_project`). Sign in like this:

- **The plugin server and the claude.ai connector:** run `/mcp`, pick the Linear server and sign in.
- **Project scope:** run the `claude mcp add --scope project --transport http linear https://mcp.linear.app/mcp`
  line of the table, then sign in with `/mcp`.
- **A user who is signed in on the claude.ai connector only** is connected: that prefix is a valid way
  to reach Linear. Nothing else is needed.

**The address lives in two places.** It is in `.mcp.json` once and in the `claude mcp add` line above
once. When Linear changes its address, change both and keep them equal.

**One prefix for the whole run.** Use one prefix for every Linear MCP call of the run and never mix
prefixes. One prefix is enough when only one has Linear tools. When two or three prefixes have tools
(for example the plugin and a project-scope server), choose by the team: call the list-teams tool
(`list_teams`) on each prefix, and use the prefix whose team list holds the configured team key
(`linear.team`, 0.1). **Stop when none holds it, and when more than one holds it**, and name the
prefixes you found, so the user can remove the one that does not belong.

**No Linear MCP tool under any prefix: stop and say so.** The fix is the user's: sign in with `/mcp`,
or add the server at project scope with the line above. Never fall back to another backend, and never
fall back to a local board: a write to a board nobody reads is a write that is lost.

Two notes:

- A user who works on `local` or `kumiai` sees one more unsigned server (`linear`) in `/mcp`. That is
  expected. No tool of it is called on those backends.
- This section does not change `allowed-tools` of any skill or the `tools` list of any agent. The new
  prefixes are named in the `allowed-tools` of the skills and the `tools` lists of the agents.

### 0.3 The tool split: orca linear first, the Linear MCP tools only for the rest

This is the owner's decision of 2026-12-10, written down once. Every skill, agent and recipe cites it
and never picks a tool by itself.

**The rule: `orca linear` does everything it can.**
The Linear MCP tools are never used for something orca can do. The MCP tools do only what orca
cannot. When a need can be met by both, orca wins.

The rule holds only on `backend: linear`. On `local` and `kumiai` no skill calls `orca` or a Linear
tool.

The table below was checked on 2026-12-10 against `orca agent-context --json` (Orca 1.4.267, schema
version 1). A row marked **unconfirmed** could not be checked. The MCP tool schemas were not readable in
the session that wrote this page (no Linear MCP tool was listed there). The sandbox run of 2026-12-10
(a test team, prefix `mcp__linear__`) then read the real schemas and answers of the tools it called, and the
rows below say what it settled. A row it did not reach stays **unconfirmed**. The names of the MCP tools
come from the owner's brief and from the instructions of the Linear server.

| Guild need | Tool set | Command or tool | Checked |
|---|---|---|---|
| create an issue or a sub-issue (a sub-issue has `--parent`) | orca | `orca linear create --title ... --team ... --parent <id> --label ... --state ... --priority ... --project ... --body-file -` | confirmed |
| update an issue (title, description, state, priority, labels, project, parent) | orca | `orca linear save-issue <id> ...` (labels replace the whole set) | confirmed |
| read an issue with its comments, children, relations, attachments and activity | orca | `orca linear issue <id> --comments --children --relations --attachments --activity` (`--full`, `--depth <n>`) | confirmed |
| list issues, with filters team, label, state, project, parent-id, updated-at and cursor | orca | `orca linear list-issues --team ... --label ... --state ... --project ... --parent-id ... --updated-at ... --cursor ...` | confirmed |
| relations: blocks, blocked-by, related, duplicate-of | orca | `orca linear relation add` and `orca linear relation remove` with `--related <issue> --type blocks\|blocked-by\|related\|duplicate-of` | confirmed |
| comments on an issue | orca | `orca linear comment add`, `orca linear comment edit`, `orca linear comment delete` | confirmed |
| set the status of an issue | orca | `orca linear status set --to <state>` | confirmed |
| add, remove or replace labels on an issue (labels that already exist only) | orca | `orca linear label add`, `orca linear label remove`, `orca linear label set` | confirmed |
| set or clear the priority of an issue | orca | `orca linear priority set --to none\|low\|medium\|high\|urgent`, `orca linear priority clear` | confirmed |
| attach a link to an issue | orca | `orca linear attach --url <url>` | confirmed |
| read the team: teams, workflow statuses, labels, members | orca | `orca linear team list`, `orca linear team states`, `orca linear team labels`, `orca linear team members` | confirmed |
| list the Linear Projects (read only) | orca | `orca linear project list` | confirmed that the command exists; **unconfirmed** whether its answer carries a Project's description, status and labels, see the next row |
| read one Linear Project with its description (the Guild record), status and labels | MCP | `get_project` (argument `query`: a name, an id, a key such as `P-ENG-36` or a slug), and `list_projects` to find it | **confirmed on 2026-12-10** for the MCP tools: the answer holds the description, the status and the labels (as names). It stays on the MCP side because orca's answer for a Project could not be read (Orca had no Linear connected); **unconfirmed** whether `orca linear project list` carries all three |
| create and edit a Linear Project: description with the Guild record, status, labels | MCP | `save_project` | **confirmed on 2026-12-10** (arguments in the list below); orca has no Project write |
| create and edit an Initiative: description, status; read Initiatives | MCP | `save_initiative`, `list_initiatives`, `get_initiative` | **confirmed on 2026-12-10** (arguments in the list below); orca has no Initiative command |
| comments on an Initiative or on a Project, and read them | MCP | `save_comment` with `initiativeId` or `projectId`; `list_comments` to read them (the Linear server's own instructions name it) | `save_comment` on both is an owner fact; **confirmed on 2026-12-10:** `save_comment` and `list_comments` both take `projectId` and `initiativeId`; the list answers newest first (1.6) |
| who is signed in (the author of a fact, 4.20) | MCP | `get_user` with the query `me` | **unconfirmed**; orca has no command for it (`orca linear team members` lists the team). A read outside the owner's list of MCP uses: the owner decides |
| status updates on a Project or an Initiative | MCP | `save_status_update` | **confirmed on 2026-12-10** (works on both; arguments in the list below) |
| Documents: create, edit, read | MCP | `save_document`, `get_document`, `list_documents` | **unconfirmed** (arguments); orca has no Document command |
| create a label: team issue label, workspace project label | MCP | `create_issue_label`, `save_project_label` | **confirmed on 2026-12-10** (arguments in the list below); orca cannot create labels |
| read the workspace project labels | MCP | `list_project_labels` | **confirmed on 2026-12-10**; orca has no workspace project label command |

Notes for the table:

- **A need that orca does not meet is on the MCP side, with the reason in its row.** Orca has no
  `orca linear` command for writing Projects, Initiatives or Documents, for creating labels, for
  comments on Projects and Initiatives, or for status updates. The read of one Project is on the MCP
  side only because orca's answer for a Project could not be read. The rule "MCP only for what orca
  cannot do" stays true.
- **`orca linear <two-word command> --help` is broken.** It prints the global help, not the help of the
  command. The real usage of every command (the flags, the usage line and the notes) is in
  `orca agent-context --json`: filter the commands whose `path` starts with `linear`. Never rely on the
  `--help` text of a Linear command.
- **A label must exist before orca may add it.** The label is created with MCP first
  (`create_issue_label` for a team issue label, `save_project_label` for a workspace project label),
  and orca cannot create labels. Section 1.3 lists every label and says how the bootstrap runs.
- **Paging.** A read that stopped at the first page is not the whole answer. Follow the cursor of
  `orca linear list-issues` (`--cursor`; JSON sets `result.truncated` when a cap held results back and
  `meta.limit` is null when no `--limit` was given), and follow `hasNextPage` and the cursor of an MCP
  list tool, until there is none left. Seen on 2026-12-10: the answer of an MCP list holds `hasNextPage`,
  and `cursor` only when `hasNextPage` is true (for `list_comments` it is the id of the last comment of the
  page). `list_projects` takes a `limit` of at most 50, `list_issue_labels` and `list_comments` at most 250
  (`list_comments` defaults to 50).
- **The guild writes to Linear only through these two tool sets.** It never edits Linear any other way:
  no browser, no raw call to the Linear API.
- **No real write is made while the model is built.** The calls in this page are named so a recipe can
  use them. The first real write is made in the sandbox project (PROJ-020).

**The MCP arguments and answers read for real on 2026-12-10** (sandbox run, a test team, prefix `mcp__linear__`;
the list is in `plugins/guild/evals/linear/open-facts.md`). Where an older line of this page says otherwise,
this list wins:

- `list_teams`: no argument names a team. `query` matches the team **name**, not the key (a search for the team key found
  nothing), so the setup check reads every team and compares the `key` field. The answer is
  `{teams: [{id, key, name, ...}], hasNextPage}`; the team `id` is a UUID.
- `get_project` and `get_initiative` take `query`, not `id` (a name, an id, a key or a slug). `save_project`,
  `save_initiative`, `save_comment` and `save_status_update` take `id` to update.
- `save_project`: `name`, `description`, `state` (a Project status name), `labels` (names; replaces the
  whole set), `priority`, `addTeams`, `setTeams` and `removeTeams`, `addInitiatives`, `setInitiatives` and
  `removeInitiatives` (arrays; there is no `team` or `initiative` argument), and `patch` (an update only).
  The answer is the Project: `id` (the key, for example `P-ENG-36`), `uuid`, `url`, `status {id, name, type}`,
  `labels` (names), `teams`, `initiatives {id, name}`. **The `description` of the answer is cut at about 300
  characters** and ends with `(truncated, use get_project for full description)`: a write is always read back
  with `get_project` (3.6).
- `list_projects`: `query`, `team`, `state`, `initiative`, `label`, `includeArchived`, `limit` (at most 50),
  `cursor`. `list_initiatives`: `query`, `includeArchived`, `status`, `limit`, `cursor`; no team filter. An
  Initiative answer holds `id` (the short key, `I-6`), `uuid`, `name`, `status`, `description`, `url`.
- `create_issue_label` takes `teamId` (the team UUID from `list_teams`; without it the label is a workspace
  label), not `team`. The server marks it deprecated in favour of `save_issue_label`, whose schema was not
  read. `save_project_label` takes `name` and answers `{id, name, color, isGroup}`. `list_project_labels`
  and `list_issue_labels` answer `{labels: [{id, name, ...}], hasNextPage}`.
- `save_comment` takes `body` and exactly one parent (`projectId`, `initiativeId`, ...). `list_comments`
  takes exactly one parent, `orderBy` (`updatedAt`, the default, or `createdAt`), `limit` and `cursor`. It
  answers **newest first** with both `orderBy` values.
- `save_status_update` takes `type` (`project` or `initiative`, required), `project` or `initiative`, `body`
  and `health` (`onTrack`, `atRisk`, `offTrack`). `get_status_updates` reads them (`type` is required).
- The Project statuses cannot be listed: no tool does it. The Initiative statuses cannot be read either.
- `list_issue_statuses {team}` answers a bare array of `{id, type, name}`. The test team has `In Review`
  (type `started`) and `Duplicate` (type `duplicate`) besides the four names of 0.1.

**Which Linear workspace orca reads.** `orca linear team list`, `orca linear team states` and `orca linear list-issues` take `--workspace <id>` (the two lists also take `--workspace all`), and a cursor orca hands out is bound to one workspace. The guild passes no `--workspace`, so every call reads orca's default workspace. Which workspace that is when more than one Linear workspace is connected in Orca is **unconfirmed**, settled by the sandbox project (PROJ-020). So with more than one connected Linear workspace, a setup check stop `team <KEY> not found` (step d) may mean the team is in another workspace: connect only the workspace that holds the team, or report it to the owner. Never page `list-issues` across workspaces.

### 0.4 Errors

One table serves both tool sets. An `orca linear` command that fails prints a JSON answer with
`"ok": false` and an `error` object (`code`, `message`, and sometimes `data.nextSteps`), and exits 1.
A Linear MCP tool that fails returns a tool error with a text. The shapes marked **seen** were read from
a real Orca on 2026-12-10 with reads only (Orca had no Linear connected there, so only the
not-connected, wrong-team and missing-argument answers could be seen). Every other shape is
**unconfirmed, settled by the sandbox project (PROJ-020)**.

| Class | Means | How it shows: orca, then MCP | The caller does |
|---|---|---|---|
| **Not found** | the issue, team, project, initiative, document or parent is not there | orca: exit 1, `"ok": false`; for a team, **seen**: code `linear_team_required`, message `No connected Linear team matched ENG.`; for an issue the code is **unconfirmed**. MCP: a tool error that says the entity was not found (**unconfirmed** text) | report it; never create the parent to make the call pass |
| **Validation** | the input is wrong: an argument the command does not take, a missing argument, a status or label the team does not have | orca: exit 1, **seen**: code `invalid_argument`, message `Missing required --team`; code `linear_issue_required`, message `Pass an issue id or use --current.`; a status or label the team lacks is **unconfirmed**. MCP: a tool error that names the argument (**unconfirmed** text) | your input is wrong: fix the word, do not widen it. A refusal of a guild rule (a status move the rule says no to) is reported, not retried |
| **Rate limit** | Linear refuses because too many calls were made | orca and MCP: the answer shape is **unconfirmed** (not seen) | wait and retry the same call at most 2 times: wait 30 seconds, or the reset time the answer gives when it gives one. Then report it. Never loop |
| **Not signed in or not connected** | the tool has no sign-in for Linear | orca without Linear: exit 1, **seen**: code `linear_not_connected`, message `Linear is not signed in on this computer.`, with a next step to connect Linear. `orca linear team list` is the exception: with no Linear connected it answered `"ok": true`, exit 0, and an empty `teams` list (**seen**). MCP not signed in: a tool error about authentication, or no Linear tool at all under any prefix (**unconfirmed** text) | stop. For orca: ask the user to connect Linear in Orca. For the MCP server: ask the user to sign in with `/mcp` (0.2). Never go on with the other tool set |
| **Lost response after a create** | a timeout, a dropped connection or an internal error on a create: you hold no identifier, and the row may or may not exist | orca: no JSON answer, or a failure after the write. MCP: a timeout or an internal error (**unconfirmed** text) | find the row by its parent and title before you try again: the Linear identifier is the guild key (1.1). If it is there, use it. Never create twice, and never retry a create blind: it makes a second row. For an update, read the row |
| **Unknown failure** | anything that is none of the above | orca: exit 1 with a code this page does not list. MCP: a tool error with any other text | read the whole body, report it whole, and stop that step. Do not guess a class |

The rules under the table:

- **A refusal is information.** It is reported, never worked around. Do not widen a word, create a
  missing parent, switch to the other tool set or retry with guesses to make a call pass. This is the
  same rule as in the Kumiai guide.
- **Linear does not enforce the guild's rules.** It has no guard on a status move and no compare-and-set.
  A `success` answer proves the write landed. It does not prove the move was allowed. Section 1.4 says
  how the model closes the gap (read, check, write, read back).
- **A partial failure inside a multi-step write** (the Project was created and its label was not): read
  back what exists, and finish the missing step. Never start over from the first step: it makes a
  second row.
- **Refusal texts seen on 2026-12-10 (MCP, sandbox run).** A Project status the workspace has not: `Error:
  Could not find project status "<name>". Project statuses are matched within the lead team's status scope`
  (it does not list the valid names). An Initiative status outside the enum: `{"error":"invalid_request",
  "message":"Variable \"$input\" got invalid value \"<name>\" at \"input.status\"; Value \"<name>\" does not
  exist in \"InitiativeStatus\" enum.","status":400,...}`. The words "Project statuses are matched within the lead
  team's status scope" are part of the first refusal text: they are what Linear said, and they do not settle whether
  the list of Project statuses belongs to the lead team or to the workspace (unconfirmed, 0.5). Neither is the `in_review` message of 0.6: a recipe
  that sets a Project status catches the refusal and says its own message. Nothing was written by either call.
- **An answer can carry an error inside a success status.** Read the body, not only the exit code: for
  orca read `ok` and `error` in the JSON, and for MCP read the returned content, not only that the call
  returned.
- **The commands that create (`create`, `save-issue`, `comment add`, `attach`) take a `--write-id
  <uuid>`.** Orca's own usage does not say what a replay with the same id does, so it is
  **unconfirmed** whether it can replace the lookup of the lost-response row. The lookup above stays
  the rule until the sandbox project (PROJ-020) settles it.
- **The orca help of a two-word command is broken** (0.3): do not read an error out of it.

### 0.5 Status words and priority

This section fixes the vocabulary only. What moves a parent when a child moves (the roll-up) is
written in 3.7. The guild words are the ones of the other backends. The Linear words are
read through the configured names, never hard-coded: a cell with a key such as `status_todo` means "the
name set by that key in 0.1" (default `Todo`). A team that renamed `Todo` to `To Do` changes one config
line and nothing in this section.

**The statuses of the team** (requirements, plans and review findings) are the four names of 0.1:
`status_todo`, `status_in_progress`, `status_done` and `status_canceled`. **`In Review` is not used for
the issues of the team.** A team that has it leaves it alone, and a row found in it is reported (see the
reverse reading below). The test team of the real run has it (type `started`), and also a status `Duplicate` (type
`duplicate`) that the tables do not list: the guild never writes either, and a row found in one is reported. `In Review` is used in one place only: as the Project status of a project that
waits for human review, written `status_project_in_review` (default `In Review`).
A review finding found in the team's Backlog status (a finding filed by a person) reads as `open`; the
guild never writes Backlog.

**The statuses of a Linear Project.** Seen on 2026-12-10, each set on the sandbox Project with `save_project {state}`
and read back: Backlog (type `backlog`), Planned (type `planned`), In Progress and In Review (type `started`),
Completed (type `completed`) and Canceled (type `canceled`). **All six are confirmed.** The second run moved the
Project from In Progress to Planned, Completed, Canceled, In Progress and Backlog, one write each, and no write was
refused, so none of the moves that were tried is refused (the other pairs were not tried). The answer holds the new
`status {id, name, type}` and the dates Linear keeps: `completedAt` is set by the move to Completed and cleared by
the next move, `canceledAt` is set by the move to Canceled and cleared by the next move, and a Project that was
Canceled goes back to In Progress with `save_project {state: "In Progress"}`. The move Canceled to Backlog, which the
reopen of 4.25 writes, was not tried, so it is **unconfirmed**. Moving to In Progress also set the start date by itself, once. No tool lists the Project statuses (there is
no such tool), so the full list cannot be read, and a workspace may have more statuses than these six. A status the
workspace lacks is refused with the text of 0.4. **Unconfirmed:** whether the list of Project statuses is the
workspace's or the lead team's (the refusal of 0.4 says the status is matched within the lead team's status scope;
no tool reads the list). The guild does not
rename it, except the one name of `status_project_in_review`: the words are fixed in the tables below. A Project status
that is not in the tables is reported, never guessed.

**The Project status `In Review` (confirmed in the sandbox workspace on 2026-12-10).** The owner decided on 2026-12-10 that a
finished project waits for human review as the Project status `In Review`, with no label. The workspace
must have this Project status (Settings, Projects, Project statuses; `In Review` goes in the In Progress
group). No tool can read the Project statuses, so setup cannot check it. The first write that sets it
gives the clear message of 0.6. The sandbox run of 2026-12-10 found the status (type `started`), set it on the
sandbox Project with `save_project {state}` and read it back with `get_project` and with `list_projects {state}`,
then moved the Project back to In Progress. (Its own refusal for a missing status is the text of 0.4; the
guild message of 0.6 is the guild's.) The move together with a description write in one call was not tried. The
owner marks the project done by setting Completed. The owner sends it back by setting In Progress and
writing a Project comment that starts with `Send back:` and gives the reason. The roll-up (3.7) never
moves a project into or out of `In Review`. A project in `In Review` is **frozen**: no plan is claimed,
logged or finished for it, and no requirement or plan is added or moved under it. It is **not done**: its
goal does not close, and what depends on it stays blocked. Only the owner takes it out of `In Review`
(Mark done or Send back). The guild never does.

**The statuses of an Initiative.** No tool reads the Initiative statuses. The write enum, from the tool text and from a refusal on
2026-12-10, is Proposed, Planned, Active, Completed and Canceled. **All five are confirmed:** `save_initiative
{status: "Planned"}` worked on create, and the second run set the sandbox Initiative to Proposed, Active,
Completed, Canceled and back to Planned, one write each, none refused, and each answer held the new `status` word
(an Initiative that was Canceled can be set to another status again). The words used here are Planned, Active
and Completed. **An Initiative does have a `Canceled` status**, so the old assumption that it has none is wrong. The design below is not
changed: a cancelled goal still has the marker `label_goal_cancelled` (1.2) and the Initiative keeps the
status it had. Whether the guild should write `Canceled` instead of, or besides, the marker is **an owner
decision, open** (`open-facts.md`).

#### Forward tables: the guild word to Linear

Project (the Linear Project):

| Guild word | Linear Project status | Marker (project label) | Read from |
|---|---|---|---|
| `draft` | Backlog | none | the status alone |
| `proposed` | Backlog | `label_project_proposed` | the status and the label |
| `approved` | Planned | none | the status alone |
| `in-progress` | In Progress | none | the status alone |
| `for-human-review` | `status_project_in_review` | none | the status alone |
| `done` | Completed | none | the status alone |
| `cancelled` | Canceled | none | the status; the reason is a `cancelled` comment (1.6) |

Requirement and plan (the Issue and the sub-issue):

| Guild word | Linear status | Marker |
|---|---|---|
| `open` | `status_todo` | none |
| `in-progress` | `status_in_progress` | none |
| `done` | `status_done` | none |
| `cancelled` | `status_canceled` | none; the reason is a `cancelled` comment (1.6) |

Review finding (an Issue labelled `label_review_finding`). A finding uses all four of its statuses:

| Guild word | Linear status | Marker |
|---|---|---|
| `open` | `status_todo` | none |
| `in-progress` | `status_in_progress` | none |
| `done` | `status_done` | none |
| `wontfix` | `status_canceled` | none; the reason is a `closed` comment (1.6) |

Goal (the Initiative):

| Guild word | Initiative status | Marker (record line `markers`, 1.2) |
|---|---|---|
| `open` | Planned | none |
| `in-progress` | Active | none |
| `done` | Completed | none |
| `cancelled` | the status it had | `label_goal_cancelled`; the reason is a `cancelled` comment (1.6) |

**`auto_close` is not a status.** It is held by the standing marker `label_goal_standing`, once, as 1.2
says: a goal with `auto_close` true has no standing marker, and a standing goal (`auto_close` false)
carries it. The standing marker does not change the status reading above. The two goal markers on one
Initiative at the same time are a data fault that the helper script reports.

**What the roll-up may write on an Initiative.** It may open a goal (Planned), put it in progress
(Active), and close it (Completed) **only when `auto_close` is not false**, that is, when the standing
marker is absent. A standing goal is never closed by the guild: only its owner closes it. The roll-up
never writes the cancelled marker: cancelling a goal is the orchestrator's or the user's act, with a
reason.

#### Reverse table: from Linear to the guild word

From a Linear status and the marker that changes the reading, exactly one guild word follows. A
combination that is not in the table (a status the table does not list, `In Review` on an issue, a
label on the wrong status, the Project label `proposed` on a Planned Project) is **reported with its row and never
guessed**. In the goal rows the marker is the cancelled marker only: the standing marker does not change
the reading.

| Row kind | Linear status | Marker that changes the reading | Guild word |
|---|---|---|---|
| project | Backlog | none | `draft` |
| project | Backlog | `label_project_proposed` | `proposed` |
| project | Planned | none | `approved` |
| project | In Progress | none | `in-progress` |
| project | `status_project_in_review` | none | `for-human-review` |
| project | Completed | none | `done` |
| project | Canceled | none | `cancelled` |
| requirement or plan | `status_todo` | none | `open` |
| requirement or plan | `status_in_progress` | none | `in-progress` |
| requirement or plan | `status_done` | none | `done` |
| requirement or plan | `status_canceled` | none | `cancelled` |
| review finding | `status_todo` | none | `open` |
| review finding | `status_in_progress` | none | `in-progress` |
| review finding | `status_done` | none | `done` |
| review finding | `status_canceled` | none | `wontfix` |
| review finding | Backlog | none | `open` |
| goal | Planned | none | `open` |
| goal | Active | none | `in-progress` |
| goal | Completed | none | `done` |
| goal | Planned, Active or Completed | `label_goal_cancelled` | `cancelled` |

**When the record and the status disagree.** The status wins for the status, and the Guild record wins
for its stamps (1.5). The reason is that the status is what Linear shows the owner, and the record is
the only place that holds the approval and review stamps. The helper script reports a mismatch that it
can check, and never repairs one by itself. For example, a project whose record has `reviewed_at` while
its status is not Completed, not `status_project_in_review` and not sent back is the breach
`reviewed-before-done`; a project past proposed whose record has no approval is the breach
`approved-without-who-or-when`.

#### Priority

The guild priority is 1 (highest) to 5 (lowest) on goals, projects, requirements and plans. Linear has
four priorities: 1 Urgent, 2 High, 3 Medium, 4 Low. Linear 0 (None) is **never written** by the guild.
Two guild values, 4 and 5, share Linear 4, so the exact guild value is kept where this table says.

| Guild priority | Linear priority written | Marker written on an issue | Recovered as |
|---|---|---|---|
| 1 | 1 Urgent | none | 1 |
| 2 | 2 High | none | 2 |
| 3 | 3 Medium | none | 3 |
| 4 | 4 Low | none | 4 |
| 5 | 4 Low | the line `guild-priority: 5` | 5 |

Where the exact guild value is kept, by kind of row:

- **A project:** the `priority` line of the Guild record (1.5). The Linear Project priority is set with
  the same table. If the two disagree, the record is the exact value.
- **A goal:** the `priority` line of the Initiative record (1.2, 1.5).
- **A requirement and a plan:** only when the guild priority is 5, the last line of the issue description
  is `guild-priority: 5`. For 1 to 4 there is no line and the Linear value is the guild value.

**The recovery rule.** Read the marker first: with `guild-priority: 5` on an issue whose Linear priority
is 4, the guild priority is 5. Without the marker, the guild priority is the Linear value. A marker on an
issue whose Linear priority is not 4, a marker of any other value, and a Linear priority of 0 (None) on a
guild row are data faults that the helper script reports.

**Severity of a review finding.** A finding has a severity, not a priority. The severity is written as a
Linear priority and as a severity label (1.3), so it can be recovered from either:

| Severity | Linear priority written | Severity label key |
|---|---|---|
| `critical` | 1 Urgent | `label_severity_critical` |
| `major` | 2 High | `label_severity_major` |
| `minor` | 3 Medium | `label_severity_minor` |
| `nit` | 4 Low | `label_severity_nit` |

The label is the exact value. The Linear priority alone also gives the severity (the four values do not
share a Linear value). A label and a priority that disagree are a data fault.

#### Who moves a status

- **A builder moves only its own plans.** It claims, logs and finishes its own plan. Nobody else claims or
  finishes a plan for it, so a crashed run resumes from the board.
- **The orchestrator moves every other status:** the proposal of a project, its shape, the review and
  documentation marks, issues, goals and requirements.
- **Only a check-in or a shift writes an approval.** In a check-in the user approves in the chat. In a
  shift the orchestrator approves under the shift's rules and signs it `orchestrator`. The approval is
  the `approved_by` and `approved_at` lines of the Guild record and an `approved` comment (1.5, 1.6).
- This is a convention that the helper script looks for afterwards. Linear refuses nothing (0.4).
- **A state no orca command can write goes through MCP** (0.3): the status of a Linear Project, the
  status and the marker of an Initiative, and the project labels. The status of a requirement, a plan or
  a finding is written with `orca linear status set`.

### 0.6 Setup check

A session on `backend: linear` runs this check **once, before any other Linear call**. It stops at the
first failure, except that checks a, b and c are all made and named together. It names exactly what is
missing and how to fix it. It is the Linear counterpart of the version check of `kumiai.md` 0.6.

- **It runs only on `backend: linear`.** On `local` and `kumiai` it is not run, and no `orca` command or
  Linear tool is called for it.
- **It only reads.** It writes nothing in Linear: no issue, no Project, no label, no Initiative, no
  comment and no status. It never creates anything to find something out.
- **It fixes nothing.** The user fixes what it names, and the check is run again.
- **Later pages quote its messages word for word and never paraphrase them.**

**The decision is one script, and the script makes no call.** The session makes each read the script
asks for, puts the answer into one JSON object, and runs the script again. The script holds the rule and
the messages of the table below, so that they live in one place and can be tested without Linear or
Orca, the way `contract-gate.py` holds the Kumiai version rule.

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear-setup-check.py" --json - <<'ANSWERS'
<the answers gathered so far, as JSON on one line>
ANSWERS
```

The heredoc delimiter is quoted, so the shell expands nothing in the answers. The answers have these
keys, added in this order. `config` is always there: `{"team": "<the team key of 0.1>"}`, and the status
and label names of 0.1 only when the config changed them.

| Key | The shape the session gives |
|---|---|
| `config` | `{"team": "ENG"}`, plus any of `status_todo`, `status_in_progress`, `status_done`, `status_canceled`, `status_project_in_review`, `label_project_proposed` |
| `orca` | `{"found": true, "team_list": {"ok": true, "teams": [{"key": "ENG", "name": "Engineering"}]}}`, or `{"found": false}`, or a `team_list` of `{"ok": false, "error": "..."}`. Add `"version"` when the session knows the Orca version |
| `mcp` | `{"prefixes": {"<prefix>": {"team_list": {"ok": true, "teams": [...]}}}}`, one entry for each prefix that has a Linear tool (0.2), and `{"prefixes": {}}` when none has |
| `initiatives` | not asked. An answer under this key is accepted and ignored (step e below) |
| `team_states` | the list of the names of the team statuses, or `{"ok": false, "error": "..."}` |
| `project_statuses` | the list of the names of the Linear Project statuses, or `null` when no tool reads them |
| `project_labels` | the list of the names of the workspace project labels, or `null` when no tool reads them |

The script prints one line, or several lines of one kind:

| Line | Exit | Meaning |
|---|---|---|
| `ask <step>` | 3 | make the read of that step (the table below), add its answer, run again |
| `stop <step> <message>` | 1 | a step that failed: print the message to the user and stop |
| `skip <step> <message>` | 1 | printed after the stop lines: a step that was not made, and why |
| `pass <line>` | 0 | the board is ready; the line names the team, the prefix in use and the points that are not proven or not checked |

Input that is not JSON, or has a key of the wrong shape, exits 2 and prints nothing on standard output.
The steps run in order, a to g. **The check stops at the first failure, except that checks a, b and c are
all made and named together.** They do not depend on each other's results: b needs the orca command of a,
and c is independent. So the script asks for every one of them that can run, and prints one `stop` line
for each failure, in the order a, b, c. A step whose input failed is not made, and a `skip` line says so:
b needs a, d needs the team lists of b and c, and f needs the team that d confirmed. **The script asks for
any other step only when every earlier step passed**, so a read is never made on a base that already
failed. Step f prints one `stop` line for each missing status. After a stop, the steps that follow are not
made. The user fixes what the lines name, and the check is run again.

**The steps.** Every read in the table is a read. The words in angle brackets are filled by the script.

| Step | The read | The message when it fails | The fix |
|---|---|---|---|
| a | `command -v orca` | `Orca is not installed: the Linear backend needs the orca command.` | install Orca |
| b | `orca linear team list --json`; the teams are in `result.teams`; an answer with `"ok": false`, or with no team, is a failure. Needs a | `` Orca is installed but Linear is not connected: "orca linear team list" returned no team. Connect Linear in Orca. `` | connect Linear in Orca |
| b, when the Orca version is known | the same read | the message of b, then `` Orca version: <version>. An Orca that is too old has no `orca linear`: update Orca. `` | connect Linear in Orca, or update it |
| c | `list_teams`, on every prefix of 0.2 that has a Linear tool. Does not need a or b | `The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp.` | sign in with `/mcp` |
| c, when prefixes answered with an error | the same read | the message of c, then ` Prefixes tried: <prefixes>.` | sign in with `/mcp` |
| d | none: it reads the answers of b and c. Needs b and c | `Team "<KEY>" from .guild/config.yaml was not found in Linear. Teams found: <teams>.` | fix `linear.team` |
| d, two accounts | none | `Team "<KEY>" is in the Orca team list but not in the Linear MCP team list, so Orca and the Linear MCP server may be signed in to different Linear accounts. Orca teams: <teams>. Linear MCP teams by prefix: <mcp teams>. Sign in to the same account in both.` | use one Linear account |
| d, two prefixes | none | `Team "<KEY>" is in the team list of more than one Linear MCP prefix: <prefixes>. Use one prefix: remove the server that does not belong.` | remove one server |
| e | not read at setup (see below) | `Initiatives are not available in this Linear workspace: goals will be kept as a label instead.` Not a stop | none |
| f | `orca linear team states --team <KEY> --json`; the names of the statuses. Needs d | one line for each missing status: `Team "<KEY>" has no status "<name>" that the guild needs.` | rename the status, or set its name in the config |
| f, when the read fails | the same read | `` Could not read the statuses of team "<KEY>": <error>. Run the check again when `orca linear team states --team <KEY>` works. `` | fix the read |
| g | `list_project_labels` for the labels (confirmed, 0.3); no tool reads the statuses of a Linear Project (checked on 2026-12-10: there is none), so the session gives `null` for them | `Linear Projects lack these statuses: <missing>. Add them in the Linear workspace settings.` (Backlog, Planned, In Progress, Completed and Canceled are compared) | add the status in Linear |
| g, `in_review` | the same read, when the statuses were read | `The workspace has no Project status named '<status>'. Add it in Linear: Settings, Projects, Project statuses, add '<status>' in the In Progress group. Then run again.` with `<status>` the name of `status_project_in_review` (default `In Review`) | add the Project status in Linear |

The `in_review` message is held here and in the `MESSAGES` of the script, and recipe 4.14 quotes it word for word. Setup cannot
read the Project statuses, so it usually cannot print it. The first write that sets the status (recipe
4.14) prints it, word for word, when that write is refused or the status is
unknown. **`In Review` exists in the sandbox workspace, and the move to it worked (2026-12-10).** The tool's
own refusal of a missing status is the text of 0.4, not this message: the recipe says this message itself.

The skip lines are `skip b Skipped: "orca linear team list" needs the orca command, which was not found.`,
`skip d Skipped: the team check needs the team list of Orca and of the Linear MCP server, and a check before it failed.`
and `skip f Skipped: the status check needs the team, and the team was not confirmed.`

**Step e is not a stop and is not read at setup.** Only a create proves that Initiatives work, so the
setup does not read the Initiatives list, and the script does not ask for it. An `initiatives` answer in
the input is accepted and ignored. The message of e is said once to the user, by the first-create recipe
(4.1), when the create of an Initiative is refused because the workspace plan has none. A refusal for
another reason (rights, a rate limit, not signed in) is reported in its own words and is never read as
"no Initiatives". The words of the refusal are **unconfirmed**, settled by the sandbox project (PROJ-020).

The passing line is built from these parts, joined with a semicolon. The last two are left out when they
have nothing to say:

| Part | Text |
|---|---|
| the team and the prefix in use | `team <KEY>; prefix <prefix>` |
| always | `not proven: initiatives (only a create proves them)` |
| when the Project statuses were not read | `` not proven: Project status '<status>' (only the first move into review proves it, recipe 4.14) `` |
| when a point was not read | `not checked: <points>` |
| when a project label is missing | `project labels to create: <labels>` |

**What each step proves, and what it does not.**

- **Step b and step d are two different messages.** "Orca is installed but Linear is not connected" is
  the answer when the list call fails or returns no team. A real Orca with no Linear connected was seen
  to answer the team list with success and an empty list: that is the same message. "Team ... was not
  found in Linear" is the answer when the list works and lacks the key.
- **Step e reads nothing and proves nothing at setup.** The owner's fact is that only a create proves that
  Initiatives work. The check never creates an Initiative to find out, and the pass line says that
  initiatives are "not proven" until the first create.
- **Step f compares names as written** with the four configured status names (0.1). The message names
  every missing status, one line for each.
- **Step g reads what a tool can read and prints "not checked" for the rest.** It never passes a status
  or a label it did not read. Because no tool reads the Project statuses, the usual pass line says that
  `In Review` is proven only by the first move into review (recipe 4.14). A missing project label is not a stop: the label bootstrap (1.3) creates
  it, and the passing line says which are still to create.
- **An old Orca** that lacks `orca linear` reads as "no Linear connected", with its version in the message
  when the session knows it.
- **The first failed step ends the check**, except that checks a, b and c are all made and named
  together. The message names the failed steps and the steps it skipped.

---

## 1. Guild names against Linear names

### 1.1 Where each guild object lives, and the key rule

This table is the single source. The helper script and the recipes cite it, and no skill invents its own
mapping. The tool of each row follows the split of 0.3. The team is the configured team (`linear.team`,
0.1): the guild reads and writes only the issues of that team.

| Guild object | Linear home | Written with | Where its guild fields are kept |
|---|---|---|---|
| goal | an **Initiative**, found by its title and created on demand (1.2) | MCP: `save_initiative`; its comments with `save_comment` and `initiativeId` | the title is the name; the body is the description; the standing and cancelled markers and the exact priority are lines of the Initiative record (1.2, 1.5); status per 0.5; facts as `fact:` comments (1.6) |
| project | a **Linear Project** | MCP: `save_project` | title is the name; body is the description above the Guild record; the Guild record is the last block of the description (1.5); status per 0.5 (and the project label `proposed`); the comments of 1.6 |
| requirement | an **Issue** of the team, in the Linear Project of its guild project | orca: `create`, `save-issue` | title, description, status and priority per 0.5; the exact priority marker when it is 5 (0.5) |
| plan | a **sub-issue** of its requirement's Issue, in the same Linear Project | orca: `create --parent`, `save-issue` | title, description (the plan body, with its files), status per 0.5; kind and capabilities are labels (1.3); who holds it and the work log are comments (1.6); `started_at` and `finished_at` are what Linear shows when the status moved (**unconfirmed**, settled by PROJ-020) |
| review finding | an **Issue** of the team labelled `review-finding` (the `label_review_finding` name), in the Linear Project it was found in | orca: `create`, `save-issue` | severity: the Linear priority and a severity label; source: a source label (1.3); status per 0.5; file, line, who found it and the fix plan: lines of the description; the reason of a close: a `closed` comment (1.6) |
| plan capability | a team **label** of the capability family: the prefix of `label_capability_prefix` and the capability word, for example `capability-rust` | label created with MCP (`create_issue_label`), added with orca `label add` | on the plan's sub-issue |
| plan kind (`build` or `fix`) | a team **label**, `label_kind_build` or `label_kind_fix` | created with MCP, added with orca | on the plan's sub-issue. A sub-issue with neither label reads as `build`, and the helper script reports it as a data fault. It is never guessed silently |
| plan dependency | a **"Blocked by" relation** between two sub-issues | orca: `relation add --type blocked-by` | the relation itself |
| work log | **comments** on the plan's sub-issue | orca: `comment add` | the comment grammar (1.6): `guild:log` |
| library doc | a Linear **Document** attached to the Linear Project it documents | MCP: `save_document` | kind and keywords are a title prefix (1.7) |

How the library is held, because a Document has no labels, no kind and no keywords of its own:

- **Kind and keywords are a title prefix**, for example `[decision][auth, sessions] Session store`. The
  exact grammar is in 1.7.
- **A link between two docs is a link in the text** of the Document.
- **A supersede is marked in the text of both Documents** (new and old) and linked. The mark is in 1.7.
- The librarian writes the Document. A Document is never described as "labelled".

**The header lines of a description.** Linear has no field for the links of a guild issue or for the
files of a plan, so they are lines at the top of the description, written by the recipes (4.7, 4.8, 4.11)
and read by the session, which passes them to the helper script in the fields of the same names (1.8).
The script never parses a description for them. The format is fixed:

- The lines come first, before any other text. Each is `key: value` on one line, the key in lowercase
  letters, one colon and one space. A blank line follows the last one, and then the body.
- They are written in this order, and a line with no value is left out: `requirement`, `plan`, `fix_plan`,
  `found_by`, `file`, `line` for a guild issue, and `files` for a plan.
- `requirement`, `plan` and `fix_plan` hold a Linear identifier. `found_by` holds a guild member name.
  `file` holds a path. `line` holds a whole number. `files` holds the paths the plan touches, on one line,
  separated by a comma and a space; a path that holds a comma and a space is not allowed.
- The reader takes lines from the top while each line matches
  `^(requirement|plan|fix_plan|found_by|file|line|files): (\S.*)$`, and stops at the first line that does
  not. The last line `guild-priority: 5` of 0.5 is not a header line: it stays the last line.

```text
requirement: <REQ>
plan: <PLAN>
found_by: reviewer
file: src/session.ts
line: 42

The body of the finding starts here.
```

**The key rule. A guild key is the Linear identifier. There is no separate key.**

- For a **requirement, a plan and a review finding** the key is the Linear issue identifier, for example
  `ENG-123`. Every tool takes it. A plan is found by its identifier, or as a child of its requirement
  (`orca linear list-issues --parent-id ENG-123`).
- For a **Linear Project** the key is the identifier the tools show for it (the Linear server's own
  instructions give `P-ENG-12` as the form of a project identifier). A skill finds the row with the MCP
  read of one Project (0.3) by that key, and finds a Project it has no key for by its exact name. Read the
  key off the answer of the create call: it is the field `id` (for example `P-ENG-36`; the answer also has a
  `uuid` and a `url`, seen on 2026-12-10). A key that no tool shows is replaced by the Project URL.
- For an **Initiative** the key is its exact title (the goal title), because the owner's rule is to look
  for the Initiative by title first (1.2). The Initiative id is read from the answer and may be used after
  that: it is the field `id` (a short key such as `I-6`; the answer also has a `uuid` and a `url`).
- **An issue of another team is not a guild row.** The guild only reads and writes the issues of the
  configured team. An issue of another team that is linked to a guild row is left alone.

### 1.2 Goals: the Initiative on demand and the goal markers

**A goal is an Initiative, created on demand.** This is the owner's decision of 2026-12-10.

1. A skill that needs the goal looks for an Initiative by its title first (`list_initiatives`, then
   compare the exact title).
2. When there is none, the guild creates one with MCP (`save_initiative`). It does not create it
   anywhere else, and the setup check of 0.6 neither creates one nor reads the list: only a create proves
   that Initiatives work.
3. **Two Initiatives with the same title: stop and ask the owner.** Never pick one.

**The fallback is a label, and it is untested.** (The sandbox workspace has Initiatives, so the fallback was
not needed there on 2026-12-10 and is still untried.) The owner decided that a label holds the goal only
when the workspace plan cannot have Initiatives at all. This fallback has never been run: it is untested,
and the sandbox project (PROJ-020) is where it is tried, only if the create of an Initiative is refused
because the workspace plan has none (the message `e` of 0.6, which is not a stop). Its form:

- The goal is a **workspace project label** named `goal-` and the goal title in lowercase, with the words
  joined by hyphens, put on each Linear Project of the goal.
- A label cannot hold a body, success criteria or comments. They go to a Linear Document of the kind
  `business` attached to the first Linear Project of the goal, whose title carries the same label word as
  its keyword (1.7). The facts of the goal (the `fact:` comments of 1.6) are comments on that first
  Linear Project. The goal markers and the exact priority are lines of the small record of 1.5, written at
  the end of that Document.
- A goal status is not held at all: it is read from its projects (no project started: `open`; any
  project in progress or done: `in-progress`), and the board cannot close the goal by itself. The owner
  closes it by hand.

**The goal's own fields are held on the Initiative, once, as follows.** The helper script and the
check-in read these three, so this is the one place that defines them.

| Goal field | Name | Carrier | Reading rule |
|---|---|---|---|
| a standing goal (`auto_close` false) | the `label_goal_standing` name (`goal-standing`) | a line of the Initiative record (1.5): `markers` lists it | present means `auto_close` false; absent means `auto_close` true |
| a cancelled goal | the `label_goal_cancelled` name (`goal-cancelled`) | the same `markers` line | present means the goal is `cancelled`, whatever the Initiative status says; the reason is a `cancelled` comment (1.6) |
| the exact guild priority | `priority` | a line of the Initiative record | the number 1 to 5 on that line; see 0.5 for the Linear value |

**The success criteria of a goal** are text of the Initiative description, above the record: a line
`## Success criteria`, then the criteria, up to the next line that starts with `## ` or to the record. The
description reads: the body, a blank line, the section, a blank line, the record (1.5). The reader takes
the text of the last `## Success criteria` section before the record, trimmed, and the session passes it to
the helper script in the input field `success_criteria` (1.8). A goal with no such section reads
`success_criteria` null. The criteria are never empty when the goal is written (4.1).

**Which carrier, and why.** The markers are lines of a small record at the end of the Initiative
description, not Initiative labels. The reason: it is **unconfirmed** whether an Initiative can carry
labels (the Initiative answer has a `labels` field, but the sandbox run did not try to write one, and the
owner's facts name labels only for Issues and Projects). A record line works whether or not Initiatives
take labels. If a later run finds that Initiatives take labels, the same two names
may become Initiative labels, and this section is then rewritten once. The record is written under the
same rewrite rule as the Project's (1.5): read the whole description, replace the record only, read
back.

**The one `auto_close` rule.** No standing marker means `auto_close` true. The standing marker means
`auto_close` false. A goal read with no record at all, or with a record that cannot be read, is
`auto_close` true, and the helper script reports the record that could not be read. The two markers on
one Initiative at the same time is a data fault, which the helper script reports. If a person removes the
standing marker by hand in Linear, the goal reads `auto_close` true: this is accepted, and the Initiative
comment of the last check-in does not override it.

**What the roll-up may write on an Initiative** (open, in progress, closed only when `auto_close` is not
false) is in 0.5.

### 1.3 Labels and the label bootstrap

Every label the guild uses is in this table, one config key per row. The key and the default are the ones
of the 0.1 table, copied exactly. A test compares the two tables.

| Key | Default | Scope | Meaning |
|---|---|---|---|
| `label_review_finding` | `review-finding` | team issue label | the Issue is a review finding |
| `label_capability_prefix` | `capability-` | team issue label family | one label per plan capability: the prefix and the capability word, for example `capability-rust`, `capability-svelte` |
| `label_kind_build` | `kind-build` | team issue label | the plan is of kind `build` |
| `label_kind_fix` | `kind-fix` | team issue label | the plan is of kind `fix` |
| `label_source_review` | `source-review` | team issue label | the finding was found by a review |
| `label_source_execution` | `source-execution` | team issue label | the finding is a failed run |
| `label_source_requirement` | `source-requirement` | team issue label | the finding says a requirement is wrong |
| `label_source_discovered` | `source-discovered` | team issue label | the finding was found outside the plan being built |
| `label_source_user` | `source-user` | team issue label | the finding was reported by the user |
| `label_severity_critical` | `severity-critical` | team issue label | severity `critical` |
| `label_severity_major` | `severity-major` | team issue label | severity `major` |
| `label_severity_minor` | `severity-minor` | team issue label | severity `minor` |
| `label_severity_nit` | `severity-nit` | team issue label | severity `nit` |
| `label_project_proposed` | `proposed` | workspace project label | the Linear Project is a proposed project, waiting for the owner |
| `label_goal_standing` | `goal-standing` | marker of the Initiative record (1.2), not a Linear label | the goal is a standing goal (`auto_close` false) |
| `label_goal_cancelled` | `goal-cancelled` | marker of the Initiative record (1.2), not a Linear label | the goal is cancelled |

The rules of the bootstrap:

- **The names come from the config** (0.1). A skill uses the variable of the key, never the default word.
- **Every label is created with MCP before orca may use it.** A team issue label is created with
  `create_issue_label` (it takes the team UUID as `teamId`, read from `list_teams`, never `team`: 0.3), a
  workspace project label with `save_project_label`. Orca cannot create a label,
  and orca refuses a label that does not exist (0.3). The two goal markers are not Linear labels, so they
  are never created.
- **Creating a label is safe to repeat.** Find it by its exact name first (`orca linear team labels` for a
  team label, `list_project_labels` for a project label), and create it only when it is absent. Creating
  one twice is a fault.
- **A capability label is made when its capability is first used.** The set is open: it follows the
  capabilities the plans name. The prefix is the one of the config.
- **A Document has no label.** The library uses the title prefix of 1.7. No row of this page says "label"
  for a Document.
- **A project that waits for human review has no label.** It waits as the Project status `In Review` (see
  0.5).

### 1.4 What Linear cannot hold alone

**Linear is the board. It is not a mirror.** Whatever Linear cannot hold alone is listed here, one line
each, with the one way the model closes it. Each line is a hybrid choice that the owner agreed when the
backend was decided. A part that Linear cannot hold and that is not on this list is a new gap: report it
to the owner, never close it quietly.

| What Linear lacks | How the model closes it |
|---|---|
| no event feed | a short `move` comment (and the other kinds of 1.6) on the row that moved; the recipes write them (PROJ-016) |
| no triggers, so no roll-up | the orchestrator applies the roll-up with the helper script (PROJ-015), never by hand and never by a guess |
| no compare-and-set for a claim | read the row, check it, write, read it back; a claim that does not read back is lost |
| no dependency from one Project to another | the `depends_on` line of the Guild record (1.5), which also gives the project order |
| no plan capability as a field | a label of the capability family (1.3) |
| no plan kind as a field | the kind label, `build` or `fix` (1.3) |
| no goal `auto_close` field | the standing marker of the Initiative record (1.2) |
| no graph of docs | links in the text of the Documents (1.1, 1.7) |
| no database checks | the helper script reports the breaches; Linear refuses nothing (0.4) |

Comments are held in two places, and 1.6 says which kind goes on which row: the comments about a Project
(`approved`, `stopped`, `reviewed`, `documented`, and the status moves of a project) are comments on the
Linear Project, and the comments about a goal (`fact:last-checkin`, `fact:shift-start`, `fact:shift-end`)
are comments on the Initiative. The "on which row" column of 1.6 is the rule.

### 1.5 The Guild record

Linear cannot hold the fields a guild project needs (the approval, the shape, the review, the
documentation, the pull request and the project order). They are kept in one fixed block at the **end of
the description of the Linear Project**: the Guild record. The helper script parses it and the recipes
write it. The format is plain text that a program reads with a regular expression and no Markdown
library, and that Linear shows as a readable code block (seen on 2026-12-10: see "Whether Linear keeps a fenced block" below).

**The format.** The record is one fenced code block whose info string is `guild-record`. It is the last
thing in the description: nothing follows the closing fence. Between the fences there is one `key: value`
line per field, in the order below, and nothing else. A line whose first character is `#` is a comment
and is ignored. A field with no value is written as the key, the colon and nothing after it.


A program finds the record with the first expression below (multi-line and dot-all), and reads each
line of it with the second:

````text
FENCE = r"^```guild-record\n(.*?)\n```\s*\Z"
LINE = r"^([a-z_]+):[ ]?(.*)$"
````

| Field | Type | Empty value | Who may write it |
|---|---|---|---|
| `approved_by` | `user` or `orchestrator` | nothing | the check-in (`user`) or a shift (`orchestrator`), only |
| `approved_at` | ISO-8601 UTC time ending in `Z` | nothing | the check-in or a shift, only |
| `shape` | `single`, `parallel` or `workflow` | nothing | the orchestrator |
| `reviewed_by` | a guild member name: lowercase letters, digits and hyphens | nothing | the orchestrator |
| `reviewed_at` | time, as `approved_at` | nothing | the orchestrator; set or cleared together with `reviewed_by` |
| `review_rounds` | a whole number, 0 or more | `0` | the orchestrator |
| `documented_at` | time, as `approved_at` | nothing | the orchestrator |
| `pull_request_url` | an `https` address | nothing | the orchestrator |
| `depends_on` | the keys of the projects that must be done first (1.1), on one line, separated by a comma and a space: `depends_on: P-ENG-1, P-ENG-2`. An entry never holds a comma, because the list is split on a comma and a space: when a key holds one, write the Project URL (1.1) instead. | nothing | the project-manager when it creates the project, the orchestrator later |
| `priority` | the exact guild priority, 1 to 5 (0.5) | not empty: written at create, `3` when nobody chose | the project-manager when it creates the project |

The field names are the guild's own column names, the same words as in `kumiai.md` section 1, so that
the helper script and the validate checks read the same words everywhere. **`depends_on` also gives the
project order**: Linear cannot hold a dependency from one Project to another, so the keys on this line
are the only place that does. The project-manager only creates the project with an empty record and its
`depends_on` and `priority`. A timestamp is always UTC and ends in `Z`.

The format is shown by the two examples. **These are the only two `guild-record` fences of this page**
(the tests read them). A draft project, where everything is empty but `review_rounds`, `depends_on` and `priority`:

```guild-record
# Guild record. Written by the guild: do not edit by hand.
approved_by:
approved_at:
shape:
reviewed_by:
reviewed_at:
review_rounds: 0
documented_at:
pull_request_url:
depends_on: P-ENG-1, P-ENG-2
priority: 2
```

An approved, reviewed and documented project, with every field set:

```guild-record
# Guild record. Written by the guild: do not edit by hand.
approved_by: user
approved_at: 2026-12-10T03:26:43Z
shape: single
reviewed_by: reviewer
reviewed_at: 2026-12-10T09:15:00Z
review_rounds: 1
documented_at: 2026-12-10T10:02:30Z
pull_request_url: https://github.com/example/repo/pull/42
depends_on: P-ENG-1
priority: 2
```

**The rewrite rule.** A write reads the whole description, replaces the record and nothing else (never
the text above it), writes the description back, and reads it back with `get_project` (the answer of
`save_project` cuts the description, 0.3) to check that the record says what was written and that the text
above it did not change. **The record comes back byte for byte, but Linear normalises the body above it**
(seen on 2026-12-10: `_under_score` came back as `\_under_score`, `[link](https://example.com)` as
`[link](<https://example.com>)`, and a `- ` list line as `* `). So the check compares the **bytes of the
record**, and compares the body only after the same normalisation: the reference is the body Linear gave
back before the write (it is already normalised), never the text the guild meant to write. Whether a
second write of an already normalised body leaves it unchanged was not tried. The safe write of **one
record field** is `save_project` with `patch` (`op: replace`, `old_string: "review_rounds: 0"`,
`new_string: "review_rounds: 1"`): seen to change only that line and leave the body and the rest of the record
alone. The text above the record is the body of the
project. A person may edit it in Linear, and the rewrite leaves it alone. The record is never edited by
hand outside the guild.

**Faults.** The reader reports each of these with the project, and never repairs one silently:

- **No record:** every stamp reads empty. That is fine for a draft. A project past draft or proposed
  without a record has no approval stamps, so the helper script reports it as
  `approved-without-who-or-when` (G4).
- **Two records, or a record that cannot be read** (a line that does not match, an unknown field, a
  field out of order, a value of the wrong type, a time that does not end in `Z`): reported, and the
  guild never guesses a missing field.
- **A person edits the record by hand and breaks the format:** the same fault, reported.

**The record is the source of truth for the approval and review stamps.** The helper script compares the
Linear status with the record's stamps (G4: `approved-without-who-or-when`, `reviewed-before-done`,
`documented-before-reviewed`) and reports a disagreement; it never repairs one. It does **not** compare the
`approved` comment (1.6) with `approved_by` or `approved_at`: the comment is read only to excuse a done
plan of a project that was sent back to draft or proposed (G6). (The status wins for the status, and the
record for the stamps: 0.5.)

**Size.** The description size limit of Linear is **still unconfirmed**: the sandbox run wrote only short
descriptions and did not hit a limit. The record
is always last, so the rewrite touches the end of the text and never the body. The read-back after
every write is what catches a description that was cut or refused. A record that is missing after a
write is a failed write, and is reported.

**Linear keeps a fenced block in a Project description as written (confirmed on 2026-12-10).** The block
read back byte for byte: the markers, the line breaks, the `#` comment line, the empty values such as
`reviewed_by:` and a `depends_on: P-ENG-1, P-ENG-2` line. A fenced block with an info string was chosen over
a hidden comment because Linear shows it readably and does not hide it.

The record holds no secret and no personal data beyond the guild member names.

**The record of a goal.** The same format, with its own info string, is written at the end of the
description of the Initiative (1.2): a fenced block whose info string is `guild-goal-record`, with two
fields in this order. It follows the same rewrite rule, the same faults and the same "last thing in the
description" rule as the project record.

| Field | Type | Empty value | Who may write it |
|---|---|---|---|
| `markers` | the goal markers that apply, by their names from 0.1 (`label_goal_standing` and `label_goal_cancelled`), separated by a comma and a space | nothing (no marker: `auto_close` true, not cancelled) | the standing marker: the project-manager or the user, when the goal is made a standing goal; the cancelled marker: the orchestrator or the user, with a `cancelled` comment |
| `priority` | the exact guild priority, 1 to 5 (0.5) | not empty: written at create, `3` when nobody chose | the project-manager when it creates the goal |

```guild-goal-record
# Guild record of a goal. Written by the guild: do not edit by hand.
markers: goal-standing
priority: 3
```

(The `markers` line of the example shows the default name of the standing marker. This fence has its own
info string, so the page still holds only two `guild-record` fences.)

### 1.6 The comment grammar

Every comment the guild writes on Linear (a claim, a log line, a move, an approval, a cancel reason, a
fact) follows one grammar, so that the helper script reads exactly what the recipes write. The recipes
point at this section and never restate it. The helper script and the recipes must use exactly this
grammar and the reference sample of 1.7 (`plugins/guild/evals/linear/fixtures/grammar-sample.json`).

**The first line of the comment body** is the whole grammar:

```text
guild:<kind> <agent> <time> <text>
```

- `guild:<kind>` is the first token of the first line. `<kind>` is one of the kinds of the table below.
- `<agent>` is one word: lowercase letters, digits and hyphens (the guild member names, for example
  `developer-svelte`). A name with a space, a slash or a capital is not allowed.
- `<time>` is an ISO-8601 UTC time, `YYYY-MM-DDTHH:MM:SSZ`, ending in `Z`.
- `<text>` is the rest of the line. It may be empty.

The expression that reads the first line (the one reader of the page; apply it to the first line only):

```regex
^guild:(claim|release|log|finish|move|approved|cancelled|reopened|stopped|failed|reviewed|documented|closed|fact:last-checkin|fact:shift-start|fact:shift-end) ([a-z0-9-]+) (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)(?: (.*))?$
```

Its groups are the kind, the agent, the time and the text (the text group is missing when the text is
empty). The expressions of this page are written for the Python `re` module.

**What is and is not a guild comment.**

- A comment whose first token does not start with `guild:` is **not a guild comment**. Readers ignore it.
  It is never an error.
- A comment whose first token is `guild:` followed by a kind that the table below does not name (an
  unknown kind such as `guild:nap`, `guild:fact:other`, `guild:Claim`, or `guild:` alone) is **ignored by
  readers**, like any other comment: it is not a breach, because people may comment on a row. Writers never
  write one: the recipes use only the kinds of the table.
- A comment whose first token is `guild:<kind>` with a kind of the table, but whose first line does not
  match the expression (a bad time, a missing agent, a name with a space, a slash or a capital), is
  **reported with its row and never guessed** (the helper script's breach `comment-grammar`). This holds
  for a comment typed by hand in Linear too.

**The kinds.** No kind is written anywhere that this table does not name, and this part of the guild adds
none of its own: every recipe uses only these.

| Kind | Written by | On which row | What `<text>` holds |
|---|---|---|---|
| `claim` | the builder | plan sub-issue | empty |
| `release` | the builder or the orchestrator | plan sub-issue | why a claim is given up |
| `log` | the builder | plan sub-issue | the work-log line |
| `finish` | the builder | plan sub-issue | the finish entry |
| `move` | the orchestrator | any row | `<from> -> <to>` in guild status words (0.5), then an optional reason after a space. A status that 0.5 does not list is reported |
| `approved` | the check-in or a shift | Linear Project | who approved: `user` or `orchestrator` |
| `cancelled` | the orchestrator or the user | any row | the reason (the reason rule below) |
| `reopened` | the orchestrator or the user | any row | the status it goes back to, as a guild word |
| `stopped` | the orchestrator | Linear Project | the requirement key and why |
| `failed` | the orchestrator | plan sub-issue | why the run failed |
| `reviewed` | the orchestrator | Linear Project | the reviewer name and the round number |
| `documented` | the orchestrator | Linear Project | the Document titles written |
| `closed` | the orchestrator or the user | review-finding issue | the reason (the reason rule below) |
| `fact:last-checkin` | the orchestrator | Initiative | the facts of that mark |
| `fact:shift-start` | the orchestrator | Initiative | the facts of that mark |
| `fact:shift-end` | the orchestrator | Initiative | the facts of that mark, and the stop reason |

The status words inside `move` and `reopened` are the guild words of 0.5 (`open`, `in-progress`, `done`,
`cancelled`, and the project and finding words), never the Linear names. That way the helper script reads
the same words everywhere. The text of a `move` reads with `^(\S+) -> (\S+)(?: (.+))?$`.

**One worked example of each kind**, one per line. These are the examples of the page. The fixture holds
the same first lines:

```guild-comments
guild:claim developer-svelte 2026-12-10T09:00:00Z
guild:release orchestrator 2026-12-10T09:30:00Z the builder stopped, the plan is open again
guild:log developer-svelte 2026-12-10T09:12:44Z Wrote src/lib/session.ts with createSession
guild:finish developer-svelte 2026-12-10T09:40:10Z Done: ENG-117 criteria 1 to 3 met
guild:move orchestrator 2026-12-10T09:41:00Z in-progress -> done
guild:approved orchestrator 2026-12-10T03:26:43Z user
guild:cancelled orchestrator 2026-12-10T10:05:00Z the owner dropped the export feature
guild:reopened user 2026-12-10T10:20:00Z open
guild:stopped orchestrator 2026-12-10T09:50:00Z ENG-117 contradicts ENG-120 on session length
guild:failed orchestrator 2026-12-10T09:55:00Z the tests fail on the second run
guild:reviewed orchestrator 2026-12-10T09:15:00Z reviewer round 1
guild:documented orchestrator 2026-12-10T10:02:30Z [technical][auth, sessions] Session store
guild:closed orchestrator 2026-12-10T10:30:00Z duplicate of ENG-131
guild:fact:last-checkin orchestrator 2026-12-10T08:00:00Z plans done 4, issues open 2
guild:fact:shift-start orchestrator 2026-12-10T22:00:00Z projects approved 2
guild:fact:shift-end orchestrator 2026-12-11T01:30:00Z stop reason: every approved project is done
```

(This is the only `guild-comments` fence of the page. Each line is the first line of a comment body.)

**Which comment is newest.** By the Linear **created time** of the comment, then by the comment id when two
created times are equal (the ids are compared as plain text, and the larger one is newer). The time
written inside the line is **never** used to order comments: a clock can be wrong, so the written time is
read for display only. To find the newest comment of a kind on a row, read the comments of the row (page
through all of them, 0.3), keep the guild comments of that kind, and take the newest by this rule. **The
order of the list is never the rule:** `list_comments` answers newest first (seen on 2026-12-10, with both
`orderBy` values), so the newest is the first match, not the last element of a page or of the last page;
send `orderBy: "createdAt"` so an edited comment does not move (every fenced `list_comments` call of the
recipes sends it). The
newest `fact:last-checkin` and the newest `fact:shift-end` are found this way on the Initiative.

**The reason rule for `cancelled` and `closed`.** The reason is 1 to 500 characters after trimming, on one
line. A cancel or a close without a reason is refused by the recipe, and the helper script reports one it
finds as a breach. It is the same limit as the Kumiai guild's. A newline in a reason is replaced by a
space before the comment is written.

**Long or unsafe text.** One comment is always exactly one parsable first line. The first line holds the
grammar and a one-line summary. Any further lines are free text that readers do not parse. A pipe or a
backtick inside `<text>` is allowed and needs no care, because only the first line is read by the
expression and the rest of it is taken as it is. A `<text>` that holds a newline is cut at the first line
for the grammar, and the rest goes on the lines below.

### 1.7 The Document title grammar

Every library Document has a title of the form `[kind][keyword, keyword] Title`, because a Linear Document
has no labels, so the kind and the keywords of the doc go in the title. An example:
`[decision][auth, sessions] Session store`.

- `kind` is one of `business`, `technical`, `decision`, `research`, `runbook` and `reference`.
- The keywords are one or more words of lowercase letters, digits and hyphens, separated by a comma and a
  space. There is at least one.
- The title after the keywords is free text, with one space after the closing bracket.

The expression that reads a title:

```regex
^\[(business|technical|decision|research|runbook|reference)\]\[([a-z0-9-]+(?:, [a-z0-9-]+)*)\] (\S.*)$
```

A Document whose title does not match is a **library breach**. The helper script reports it with the
Document, and nothing repairs it silently.

**The supersede mark.** When a Document replaces another, both carry a fixed line in their text, each
with the address of the other Document, so that a script finds it with an expression. The new Document
holds `Supersedes: <address of the old one>`, and the old Document holds `Superseded by: <address of the
new one>`, each on a line of its own:

```regex
^(Supersedes|Superseded by): (https://\S+)$
```

(Read with the multi-line flag. The address is the Linear address of the other Document.)

**The reference sample.** `plugins/guild/evals/linear/fixtures/grammar-sample.json` holds one valid
example of each comment kind and of the title grammar, shaped like the answers of the tools (an `id`, a
`createdAt` and a `body` for a comment, an `id`, a `title` and a `content` for a Document), the malformed
cases with the outcome each must have, and the cases of the newest-comment rule. It is the one reference
sample. The helper script and the recipes use exactly this grammar and this sample. The shape of the
answers in it was not read from a live answer, so it is **unconfirmed**, settled by the sandbox project
(PROJ-020); the file says so in its `source`.

### 1.8 Helper input and output

Linear has no views, triggers or checks, so one helper script holds them: the lists, the roll-up moves
and the validate checks of the other backends (1.4, "no database checks"). It is
`${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py`, standard library only, and it makes no call. The session
reads the rows from Linear, puts them in one JSON document, and runs

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py" < rows.json
```

The script header is the full description of the input and the output. This section is the same
description in short. If the two ever differ, the header and the sample fixture win, and a unit test
compares the header with the fixture.

**The input** is one JSON object. Times are `YYYY-MM-DDTHH:MM:SSZ` (a row time may carry fractional
seconds: unconfirmed, settled by PROJ-020). Keys and fields that are not named here are ignored.

| Key | Required | Meaning |
|---|---|---|
| `schema` | yes | the integer `1` |
| `team` | yes | the team key (`linear.team`, 0.1) |
| `now` | no | the time of the run; without it the script reads the clock |
| `last_checkin` | no | the time of the newest `fact:last-checkin` comment, or null |
| `names` | no | the `linear:` keys of 0.1 that the team changed, for example `{"status_todo": "To Do"}`; the key `status_project_in_review` renames the Project status of human review (default `In Review`) |
| `initiatives` | yes | the goals: Initiative rows |
| `projects` | yes | the Linear Projects |
| `issues` | yes | requirements, plans and guild issues (a row with the `label_review_finding` label is a guild issue; else a row with a `parent` is a plan; else a requirement) |
| `documents` | yes | the library Documents |

The fields of each row type are:

| Row | Fields (`id` is the only required one) |
|---|---|
| Initiative | `id` (the exact title), `title`, `status`, `description`, `priority`, `success_criteria`, `url`, `created_at`, `updated_at`, `comments` |
| Project | `id`, `title`, `status`, `labels`, `description`, `initiative`, `priority`, `url`, `created_at`, `updated_at`, `completed_at`, `comments` |
| Issue | `id`, `title`, `status`, `labels`, `description`, `priority`, `url`, `created_at`, `updated_at`, `parent`, `project`, `requirement`, `plan`, `fix_plan`, `found_by`, `file`, `line`, `files`, `relations`, `comments` |
| Document | `id`, `title`, `content`, `url`, `project`, `author`, `status`, `created_at`, `updated_at` |
| comment | `id`, `created_at`, `body` |
| relation | `type` (`blocks`, `blocked-by`, `related`, `duplicate`), `issue` |

Keys are snake_case as named here: the session turns a tool's `createdAt` into `created_at`. A guild
comment with no `created_at` is reported (`bad-timestamp`). Every `id` is unique within its list; a
repeated id is reported (`duplicate-id`, G1). C1.a counts live children only: a project whose
requirements are all cancelled, or a requirement whose plans are all cancelled, is not fully written.
This is stricter than the SQL of `${CLAUDE_PLUGIN_ROOT}/docs/expectations.md`.

**Human review is read from the Project status.** A Project whose `status` is the word of
`status_project_in_review` (default `In Review`) reads as the guild status `for-human-review`, with no label
(the reverse table of 0.5). The old label `for-human-review` is gone: on a project it is only an unknown label
that the script ignores. `In Review` exists as a Project status in the sandbox workspace (2026-12-10). A
`proposed` label on an `In Review` Project reads as `unknown:In Review+proposed`. The `comments` of a Project
must hold every Project comment, because the owner's Send back (below) is a plain comment, not a guild
comment (1.6).

**Sent back.** The script lists a project in `projects_sent_back` when all three hold: its status is
`In Progress` (a project in `In Review` is in `projects_for_human_review`, never here), its record still holds
`reviewed_by` and `reviewed_at`, and its newest `move` comment is the move into `for-human-review`. The owner
sends a project back by setting `In Progress` and writing a Project comment that starts with `Send back:`.
That comment is read only as the reason: the row has `reason`, the text after `Send back:` of the newest such
comment that was created after the move into review, and an empty text when there is none. The comment is
read by its own small reader and not by the comment parser, so the grammar of 1.6 is unchanged. A project is
in at most one of the two lists.

The session reads the `requirement`, `plan`, `fix_plan`, `found_by`, `file` and `line` of a guild issue
from the lines of its description (1.1) and passes them in those fields. The script never parses a
description for them. The text of the Guild record (1.5) and of the goal record (1.2) it does parse.

**The output** is one JSON object. Its sections, in order: `generated_at`, `plans_ready`,
`plans_blocked`, `plans_running`, `plans_stuck`, `goals_without_projects`,
`projects_without_requirements`, `requirements_without_plans`, `plans_without_capabilities`,
`projects_to_propose`, `projects_proposed`, `projects_ready`, `projects_to_review`,
`projects_to_document`, `projects_for_human_review`, `projects_sent_back`, `goals_complete`,
`goal_progress`, `project_progress`, `requirement_progress`, `open_issues`, `issues_without_fix`,
`issues_open_on_cancelled_work`, `docs_current`, `brief` (with `facts`), `recent_changes`,
`recent_changes_truncated`, `moves`, `breaches`, `checked`, `not_checked`, `ok` and `rows`. The lists
follow the views of the same name in `schema.sql`. `moves` is the roll-up the orchestrator applies.

**The exit codes.** 0: a result. 1: a refusal (the input is empty, not JSON, nested too deeply to read,
not an object, has an unknown `schema`, lacks a required key, or has a row that cannot be read); nothing is printed on standard
output and one line on standard error. 2: a usage error (the only option is `--list-breaches`). 3: an
internal error, one line on standard error.

**The sample fixture** is `${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/fixtures/linear-board-sample.json`: a small clean
board that holds every key and field above.

**The grammar.** The script parses only the comment grammar of 1.6 and the Document title grammar of 1.7,
and no other.

- The statement of the rules the database enforced is in the script header, section "Rules the database enforced".
- The breach list is printed by `python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py" --list-breaches`.
- The Linear expectations are written once, in `${CLAUDE_PLUGIN_ROOT}/docs/expectations-linear.md`.

---

## 2. Operation map

This is the Linear counterpart of the map of `kumiai.md` section 2: one row for each operation of that map, in
the same order, with the Linear call, the tool set of 0.3, who calls it and the recipe. One row is added for the
roll-up (the row after "finish a plan"), because Kumiai does that with triggers and Linear has none. The tool
column is `orca` (an `orca linear` command), `MCP` (a Linear MCP tool) or `orca + MCP` (a recipe that uses both,
by the split of 0.3). Every MCP tool name and argument is **unconfirmed** (0.3).

| Local operation | Linear call | Tool | Who | Recipe |
|---|---|---|---|---|
| `INSERT INTO goal` | `list_initiatives`, then `save_initiative` (the goal record and the success criteria in the description) | MCP | project-manager, with the orchestrator writing | 4.1 |
| `INSERT INTO project` (status `draft`) | `list_projects`, `get_project`, then `save_project` (the description with the Guild record, status `Backlog`) | MCP | project-manager | 4.2 |
| a draft that is fully written moves to `proposed` | `get_project`, `save_project` (the `proposed` label), `save_comment` | MCP | orchestrator | 4.3 |
| the user approves a project | `get_project`, `save_project` (the record), `save_project` (the status), `save_comment` (`approved`, `move`) | MCP | user (check-in), orchestrator (shift) | 4.4 |
| a requirement is wrong, the run stops | `save_project` (the record cleared first, then back to `proposed`), `orca linear comment add` and `orca linear status set` (each running plan back to Todo), `save_comment` (`stopped`, `move`) | orca + MCP | orchestrator | 4.5 |
| choose how a run is staffed | `save_project` (the `shape` line of the record) | MCP | orchestrator | 4.6 |
| `INSERT INTO requirement` | `orca linear list-issues`, `orca linear create`, `orca linear save-issue` | orca | project-manager | 4.7 |
| `INSERT INTO plan` with capabilities and dependencies | `orca linear create` (with a parent), `orca linear label set`, `orca linear relation add` (blocked-by); `create_issue_label` only when a capability label is missing | orca + MCP | strategist | 4.8 |
| claim a plan | `orca linear issue`, `orca linear comment add` (`claim`), `orca linear status set`, then a read back | orca | the builder | 4.9 |
| log a plan | `orca linear comment add` (`log`) | orca | the builder | 4.9 |
| finish a plan | `orca linear comment add` (`finish`), `orca linear status set` | orca | the builder | 4.9 |
| apply the roll-up moves (Kumiai does this with triggers) | the helper script (no call), then `orca linear status set` for a requirement, `save_project` or `save_initiative` for a project or a goal, and one move comment for each | orca + MCP | orchestrator | 3.7 |
| retry a failed plan | `orca linear comment add` (`failed`, then `release`), `orca linear create` (the execution issue), `orca linear status set` | orca | orchestrator | 4.10 |
| file an issue | `orca linear list-issues`, `orca linear create`, `orca linear relation add` | orca | reviewer through the orchestrator, builder, user | 4.11 |
| link a fix plan and close an issue | `orca linear create` (the fix plan, 4.8), `orca linear relation add`, `orca linear save-issue`, `orca linear status set`; `save_project` only to put a done project back to In Progress | orca + MCP | orchestrator | 4.12 |
| drop an issue with a reason, and take it back | `orca linear comment add` (`closed`), then `orca linear status set` to Canceled; the take back is `orca linear status set` | orca | orchestrator, user | 4.12 |
| record the review | `get_project`, `save_project` (`reviewed_by`, `reviewed_at`, `review_rounds`), `save_comment` (`reviewed`) | MCP | orchestrator | 4.13 |
| record the documentation | `save_project` (`documented_at`, and for finish-as `for-human-review` the status `<status_project_in_review>` in the same call; no label), `save_comment` (`documented`, `move`) | MCP | orchestrator | 4.14 |
| write a doc with tags | `list_documents`, then `save_document` (the title prefix holds the kind and the keywords) | MCP | librarian | 4.16 |
| link and unlink docs | `get_document`, then `save_document` (the `## Links` lines) | MCP | librarian | 4.17 |
| supersede a doc | `save_document` for the new Document and for the old one | MCP | librarian (the orchestrator writes nothing) | 4.18 |
| `INSERT INTO event` by hand | the move comment: `orca linear comment add`, or `save_comment` for a Project or an Initiative | orca + MCP | orchestrator | 4.19 |
| the last check-in mark | `list_initiatives`, `list_comments`, `get_user` (owner decision pending, 0.3), `save_comment` (`fact:last-checkin`) | MCP | orchestrator | 4.20 |
| shift events | `save_comment` (`fact:shift-start`, `fact:shift-end`) | MCP | orchestrator | 4.21 |
| the daily reads, and the validate read | `orca linear list-issues` (for each kept Project), `orca linear issue`, `orca linear search`, `list_initiatives`, `get_initiative`, `list_projects`, `get_project`, `list_documents`, `get_document`, and for the validate read `list_comments`, then the helper script | orca + MCP | everyone | 4.22 |
| the invariants of `${CLAUDE_PLUGIN_ROOT}/docs/expectations.md` | the helper script (no call): its `breaches`, `checked`, `not_checked` and `ok` | the helper script | validate | 4.23 |
| cancel work, with a reason | a `cancelled` comment, then the status: `orca linear comment add` and `orca linear status set` for a requirement, a plan and an issue; `save_comment` and `save_project` or `save_initiative` for a project and a goal | orca + MCP | orchestrator, user | 4.24 |
| bring cancelled work back | the same writes with the reopen word, and `orca linear relation remove` for a cancelled dependency | orca + MCP | orchestrator, user | 4.25 |
| a standing goal, a goal the board closes | `save_initiative` (the standing marker), the helper's `goals_complete`, `save_initiative` (the status) | MCP | orchestrator | 4.26 |
| a local board into an empty workspace | not supported on Linear | none | the user | 4.27 |

**Why each MCP row is not an orca row.** The command that was checked against `orca agent-context --json`
(Orca 1.4.267) on 2026-12-10, and what it cannot do:

- **Projects** (`save_project`, `get_project`, `list_projects`): `orca linear project list` is the only orca
  command about Projects. It is read only, so it cannot write a description, a status or a label of a Project. Its
  answer for one Project could not be read, so the read of a Project is MCP too (0.3).
- **Initiatives** (`save_initiative`, `list_initiatives`, `get_initiative`): orca has no command about
  Initiatives at all.
- **Documents** (`save_document`, `get_document`, `list_documents`): orca has no command about Documents.
- **Comments on a Project or an Initiative** (`save_comment` with `projectId` or `initiativeId`, and `list_comments`):
  `orca linear comment add`, `comment edit` and `comment delete` take an issue only.
- **Labels** (`create_issue_label`, `save_project_label`): `orca linear label add`, `label remove` and
  `label set` use a label that exists, and no orca command creates one (1.3).
- **Who is signed in** (`get_user`, 4.20): `orca linear team members` lists the team and does not say who is
  signed in.

**Gaps closed.** The gaps of 1.4, each with the recipe that holds its `Gap closed:` sentence:

| Gap | Recipe |
|---|---|
| no event feed | 4.19 |
| no triggers, so no roll-up | 3.7 |
| no compare-and-set on a claim, and on the approval | 4.9 and 4.4 |
| no dependency from one Project to another | 4.2 |
| no plan capability, no plan kind | 4.8 |
| no goal `auto_close` field | 4.1 |
| no graph of docs | 4.17 |
| no database checks | 4.23 |
| no cascade and no cancel reason | 4.24 |

---

## 3. Reference

The rules that every recipe of section 4 leans on. A recipe points to a number here and never repeats the
rule. The comment grammar, the kinds and the rule for "newest" are in 1.6, and this section does not
restate them.

### 3.1 Where each recipe writes which comment kind

Every comment a recipe writes has one kind of the table of 1.6, spelled as 1.6 spells it. The format of the
line, the list of kinds and the rule for "newest" are in 1.6 and are not repeated here. A recipe never
writes a kind that 1.6 does not name. The table says which recipe writes which kind, on which row, with
which tool: a comment on a plan, a requirement or a finding is written with the orca `comment add` command,
and a comment on a Linear Project or an Initiative with the MCP tool `save_comment` and its `projectId` or
`initiativeId` (0.3).

| What is recorded | Kind (1.6) | Row it is written on | Recipe | Tool |
|---|---|---|---|---|
| a builder claims a plan | `claim` | plan sub-issue | 4.9 | orca `comment add` |
| a claim is given up: the builder lost the tie, a claim was half written, or the plan is reset | `release` | plan sub-issue | 4.9, 4.5, 4.10, 4.25 | orca `comment add` |
| a reset of a plan (a stop, a retry, a reopen) | `release` (see the note) | plan sub-issue | 4.5, 4.10, 4.25 | orca `comment add` |
| a builder logs a step | `log` | plan sub-issue | 4.9 | orca `comment add` |
| a builder finishes a plan | `finish` | plan sub-issue | 4.9 | orca `comment add` |
| a status move the orchestrator makes or applies | `move` | the row that moved | 4.19, 3.7 and every recipe that moves a status | orca `comment add` for a plan, a requirement and a finding; `save_comment` for a project and an Initiative |
| the user approves a project | `approved` | Linear Project | 4.4 | `save_comment` |
| work is cancelled | `cancelled` | every row cancelled | 4.24 | orca `comment add`, or `save_comment` |
| work is brought back | `reopened` | the row reopened | 4.12, 4.25 | orca `comment add`, or `save_comment` |
| a review is recorded | `reviewed` | Linear Project | 4.13 | `save_comment` |
| the documentation is recorded | `documented` | Linear Project | 4.14 | `save_comment` |
| the run stops on a wrong requirement | `stopped` | Linear Project | 4.5 | `save_comment` |
| a plan fails | `failed` | plan sub-issue | 4.10 | orca `comment add` |
| an issue is dropped | `closed` | the finding | 4.12 | orca `comment add` |
| the last check-in | `fact:last-checkin` | Initiative | 4.20 | `save_comment` |
| a shift starts | `fact:shift-start` | Initiative | 4.21 | `save_comment` |
| a shift resumes | kind missing in the foundation | none | 4.21 | none |
| a shift ends | `fact:shift-end` | Initiative | 4.21 | `save_comment` |

**Two gaps in the kinds, reported to the owner and not closed here.**

- **A reset has no kind of its own.** The kinds of 1.6 have no `reset`. A reset of a plan is written as
  `release`, because the kind is already "a claim is given up" and its text says why. The claim rule of 4.9
  reads a `release` as a reset. If the owner adds a `reset` kind, 1.6, the helper script and 4.9 change
  together.
- **A shift that resumes has no kind.** 1.6 has `fact:shift-start` and `fact:shift-end` only. A resumed
  shift writes no comment of its own (4.21).

**Examples are copied in form from the sample fixture.** Every worked example line in a recipe has the form
of `evals/linear/fixtures/grammar-sample.json` (1.7): the same marker, the same order of fields and the same
time format. When a recipe and the fixture differ, the fixture wins and the recipe is corrected. The check
of REQ-163 reads every example line of sections 2 to 4 with the helper script's parser.

**Edge cases are decided by 1.6.** A body that holds marker text on a later line, two agents that write in
the same second, and a comment longer than Linear accepts are all decided by the rules of 1.6 ("Which
comment is newest" and "Long or unsafe text"). 1.6 is silent on the length that Linear accepts: a write that
Linear refuses for its length is a validation failure (3.4.2), and the writer shortens the free lines below
the first line, never the first line.

### 3.2 Attribution and time

**The agent name in the line is the only attribution the board keeps.** A Linear comment is authored by the
account behind the tool, not by the guild agent, so the guild agent writes its own name as `<agent>` in the
line (1.6). This name is not enforced: Linear cannot tell a true name from a false one, and the helper
script only reads it. The account that wrote a comment is kept by Linear and read by 4.20.

**The time in the line comes from one source: the machine clock, in UTC.** Read it once for each call, in
the time format of 1.6:

```sh
date -u +%Y-%m-%dT%H:%M:%SZ
```

Returns: the one time to write as `<time>` in every line of that call.

- **Read it once for each call.** A recipe with two writes reads the clock once and uses that time in both
  lines.
- **A time later than now is never written.** A time is only ever the clock just read. A time the user or
  another agent states is not copied into a line, except as text.
- **The clock looks wrong** when it is earlier than the Linear created time of the newest comment of the
  row (read for the claim or the "newest" rule), or plainly off (a year that is not this year, a date far
  from the dates of the rows). Stop and report the clock and the comment it disagrees with. Do not write a
  time you doubt.
- **The time in a line is for display only.** The order of comments is the Linear created time, then the
  comment id (1.6), so a late clock never changes which comment is newest.

### 3.3 Reasons

A reason is written for a cancel (4.24), for a close (4.12), for a release (4.9) and for a stop (4.5).

- **The rule is the same as on the other backends:** 1 to 500 characters after trimming, on one line. 1.6
  says the same and says that a newline in a reason is replaced by a space before the comment is written.
- **The recipe checks it before the write,** because Linear does not. Count the characters of the trimmed
  reason. A blank reason or a reason longer than 500 characters is refused by the recipe: nothing is
  written, and the reason is reported back to the person who gave it.
- **The reason is never shortened.** Only text that a recipe builds itself may be cut to 500 characters
  (the reason `<KEY> was cancelled: <reason>` of 4.24 is the one case).

### 3.4 Failure paths

Every recipe points here and does not repeat these steps. The classes and how each one shows are in the
error table of 0.4. The steps below say what a recipe does.

**3.4.1 Not found.** The issue, project, initiative, document or parent is not there. Report it with the
identifier you used. Never create the missing parent to make the call pass, and never look in another
team. A project key that no tool shows is replaced by the Project URL (1.1) before the read is called
"not found".

**3.4.2 Validation.** The input is wrong: a flag the command does not take, a missing argument, a word the
team does not have, or text that Linear refuses. Fix the word and call again once, and never widen it (a
status or a label that is close is not the one you were told). A refusal of a guild rule (a status move that
a recipe says no to) is reported and not retried.

**3.4.3 A status or a label the team lacks.** The setup check (0.6, step f) read the statuses of the team, so a
miss of a team status here means the team changed after the check. **The statuses of a Linear Project are not
checked at setup** (step g reads no Project status: no tool is known that does), so a Project status that
Linear lacks, `Completed` and `Canceled` above all (0.5), is first met at the write. Stop and name the exact
status or label, with the key of 0.1 that holds its name. Never write another status in its place. A capability label that does not exist
yet is not a miss: it is created first, as 1.3 says, and then the call is made.

**3.4.4 Rate limit.** Wait 30 seconds, or the time the answer gives, and call the same call again, at most
two times, as 0.4 says. A read that was paging continues from the last cursor it got and does not start
again. After two waits, report it and stop that step.

**3.4.5 Not signed in or not connected.** Stop. For orca, ask the user to connect Linear in Orca. For the
MCP server, ask the user to sign in with `/mcp` (0.2). Print the message of the setup check (0.6) word for
word when the check is the one that found it. Never go on with the other tool set.

**3.4.6 Lost response after a create.** A timeout, a dropped connection or an internal error on a create:
the row may or may not exist. Do not call the create again. Find the row first (3.5).

**Anything else** is an unknown failure (0.4): read the whole body, report it whole and stop that step.

### 3.5 Lost response after a create

**The rule: find the row first, create only when it is not there, and never create twice.** The key of the
lookup is the parent (or the project, or the Initiative) and the exact title. A create that was sent once
and gave no answer is never sent again before the lookup has been made. Each recipe that creates a row
names its lookup key and points here.

The read call for each kind of row:

1. **An Initiative:** `list_initiatives`, then compare the exact title (1.2).

   ```json
   list_initiatives {"query": "<title>"}
   ```

   Returns: the Initiatives with `id` (a short key such as `I-6`), `uuid`, `name` (the title), `status`,
   `description` and `url`, and `hasNextPage` (seen on 2026-12-10). `query` is a name search, so compare the
   exact title yourself. Take the rows whose title equals `<title>` exactly. Two such rows are a stop (1.2).

2. **A Linear Project:** `list_projects`, then compare the exact name.

   ```json
   list_projects {"query": "<title>"}
   ```

   Returns: the Projects with `id` (the key, for example `P-ENG-36`), `uuid`, `name`, `status {name, type}`,
   `labels` (names), `initiatives {id, name}` and `teams` (seen on 2026-12-10), and `hasNextPage`; at most 50
   rows a page. Take the rows whose name equals `<title>` exactly and whose Initiative is `<initiative>`.

3. **An Issue (a requirement or a guild issue):** the issues of the Linear Project, then compare the exact
   title. A finding is compared by its title, its label and its `file` and `line` lines (4.11).

   ```bash
   orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json
   ```

   Returns: the issues with their identifier, title, state, labels and parent (unconfirmed), and a cursor
   when more follow. Page to the end (4.22) before you decide that the row is not there.

4. **A sub-issue (a plan):** the children of its requirement, then compare the exact title.

   ```bash
   orca linear list-issues --parent-id <REQ> --limit 100 --json
   ```

   Returns: the plans of the requirement, with the same fields as above.

5. **A Document:** the Documents of the Linear Project, then compare the exact title (4.16).

   ```json
   list_documents {"project": "<project>"}
   ```

   Returns: the Documents with their id, title, address and text (unconfirmed).

6. **A comment:** read the comments of its row and take the newest guild comment of the kind (1.6). A comment
   write is not idempotent: read before you write a second one.

   ```bash
   orca linear issue <PLAN> --comments --json
   ```

   Returns: the comments of the issue with their id, created time and body (unconfirmed). On a Linear Project
   or an Initiative the read of 4.19 does the same.

**`--write-id`.** `orca agent-context --json` shows `--write-id <uuid>` on `create`, `save-issue`, `comment
add` and `attach`. Its text does not say what a repeat with the same identifier does, and this section was
written with no write made, so **the behaviour of a repeat is not verified (unconfirmed, settled by
PROJ-020)**. The recipes send a fresh `<uuid>` with each intended write on those four commands and use the
same `<uuid>` when they repeat that same write. **The lookup above stays the rule**: nothing relies on
`--write-id` until the sandbox project has seen what it does.

### 3.6 Read, check, write, read back

Linear has no compare-and-set, so a row another agent may change is written in four steps:

1. **Read** the row (its status, its labels, its comments).
2. **Check** the guard the recipe names (a status, a stamp, a comment). A guard that fails writes nothing and
   reports which check failed.
3. **Write.**
4. **Read back** the row and compare it with what you meant to write.

**A Project is read back with `get_project`, never from the answer of `save_project`:** that answer cuts the
description at about 300 characters (0.3).

A failed read-back (the row does not say what was written, or says that another writer was first) means
**stop and report**. Never retry the write blind: a second write may land on top of the first one. Read the
row, say what you found, and let 3.8 decide the next step. The read-back of a comment is the newest matching
comment of the row (3.5, item 6).

The recipes that use the rule: the approval (4.4), the stop on a wrong requirement (4.5), the claim (4.9),
the retry of a failed plan (4.10), the fix plans and the close and reopen of an issue (4.12), the roll-up
moves (3.7), the cancel (4.24), the reopen (4.25) and the record of the review and the documentation (4.13,
4.14). Kumiai refuses a move that the row is not ready for (`expect_status`, CONFLICT); Linear refuses
nothing, so each of these recipes names the status it expects and checks it after the read.

### 3.7 Status roll-up: who rolls up, and applying the moves

Kumiai rolls the status up with triggers. Linear has none (1.4), so **the helper script lists the moves, the
orchestrator applies them, and a builder never does.** The script works out each move from the rows you
give it (1.8, the output section `moves`, each entry `{row, level, from, to}` in guild words) and never
writes. The orchestrator applies the list in order (the recipe below).

| When | Then the helper lists |
|---|---|
| a plan goes `in-progress` | its requirement goes `in-progress`; its project goes from `approved` to `in-progress` (never from `draft` or `proposed`); its goal goes from `open` to `in-progress` |
| a plan goes `done` or `cancelled` | its requirement goes `done` when at least one plan is done and every plan is done or cancelled |
| a requirement goes `done` or `cancelled` | its project goes `done` (from `approved` or `in-progress`) when at least one requirement is done and every requirement is done or cancelled |
| a project goes `done` or `cancelled`, or gets `documented_at` | its goal goes `done` when the goal is complete and `auto_close` is true (4.26) |

Two rules hold for every row of the table:

- **Cancelled work never rolls up and never finishes a parent.** A move never cancels a row and never moves
  a cancelled one. A requirement whose plans are all cancelled, and a project whose requirements are all
  cancelled, do not go `done`: the owner cancels the parent (4.24).
- **The roll-up never moves a project into or out of `In Review`.** It ends a project at `done`. Only the
  guild's finishing call puts a project in `In Review` (4.14), and only the owner takes it out (Mark done
  or Send back). A project in `In Review` is frozen: its goal is not complete.

#### Applying the moves

The orchestrator applies the list that the helper script prints in `moves`, and nothing else. **It never
works a roll-up out by itself:** the list is read, not re-derived.

**When it runs.** After every result the orchestrator records (a plan `<status_done>`, an issue closed, a
cancel, a review or a documentation) and at the start of a session. **A cancel is a recorded result:** it is
the first of the six points of `board-linear.md` § *Roll up the status*, so there are not more than six
points. The last live child that is cancelled can let the helper list a move for its parent, because a
cancelled child counts as finished. A reopen of cancelled work is not a recorded result of this kind: it
waits for the next point. **The rows come from the daily read of
4.22, which includes the Project comments of every candidate Send back.** Those comments are what let the
helper see a project the owner sent back. **A roll-up made from a read without them must not apply the move of
a project whose record has `reviewed_at` set:** skip that move and report that the Project comments were not
read, and read again. When the full read is over 40 calls (4.22, "A large board"), the roll-up after a
recorded result reads only the Project of that result and its goal, and says so in one line; the full read is
still made at the start of a session and for the validate read. Fetch the rows (4.22) and run the helper, with
the input in a temporary file that is deleted after the run:

```sh
rows=$(mktemp)
# write the one input document of 1.8 to "$rows"
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py" < "$rows"
rm -f "$rows"
```

Returns: the output section `moves`, a list of `{row, level, from, to}` in guild words, child first (a
requirement, then a project, then a goal), then by identifier (1.8). The two moves of one row stay in the
order in which they happen. A plan and an issue never appear in it. Apply the entries in the order printed,
so a stop halfway can only leave a parent behind, never ahead.

**For each entry: read the row, check, write, read back** (3.6).

1. **Read the row** by its level:

   ```bash
   orca linear issue <REQ> --json
   ```

   Returns: the state of the requirement (unconfirmed). For a `project` the read is `get_project` (4.2), and
   for a `goal` it is `get_initiative`:

   ```json
   get_initiative {"query": "<initiative>"}
   ```

   Returns: the status and the description of the Initiative (unconfirmed).

2. **Check.** Read the status as a guild word with the reverse table of 0.5. Write only if it still equals
   `from`. A row whose status has changed is **skipped and reported**, and the helper is run again.
3. **Write the status of `to`,** with the tool of the level (0.5, "Who moves a status"). The words are the
   forward tables of 0.5. A requirement is written with orca:

   ```bash
   orca linear status set <REQ> --to '<status_done>' --json
   ```

   Returns: the requirement with its new state (unconfirmed). A project and a goal are written with MCP,
   and `to` `in-progress` is `In Progress` for a project and `Active` for a goal, and `done` is `Completed`:

   ```json
   save_project {"id": "<project>", "state": "Completed"}
   ```

   Returns: the Project as saved (unconfirmed). The Project status `Completed` is confirmed (0.5). A goal is
   written the same way:

   ```json
   save_initiative {"id": "<initiative>", "status": "Completed"}
   ```

   Returns: the Initiative as saved (unconfirmed). The helper never lists a move into or out of `In Review`
   (the guild word `for-human-review`), and a move that would put a label on or take one off is never listed. A `to` status that the team or
   the workspace lacks is a stop that names it (3.4.3).
4. **Read the row back** and check that its status is `to`.
5. **Write one move comment** on the row, with the row key, `from`, `to` and the actor (4.19). On a
   requirement, with orca; on a project or an Initiative, with `save_comment`:

   ```bash
   orca linear comment add <REQ> --body-file - --write-id <uuid> --json <<'BODY'
   guild:move orchestrator <time> in-progress -> done
   BODY
   ```

   Returns: the id of the comment (unconfirmed).

   ```text
   guild:move orchestrator 2026-12-10T09:41:00Z in-progress -> done
   ```

**Run the helper again until it prints no move.** A move applied once is not listed again. **If the same move
is listed again after it was applied,** the write did not take or the row is held by something the list does
not see: report it, and do not apply it a third time.

**Three limits, one line each.**
- Cancelled work never rolls up and never finishes a parent.
- The roll-up never moves a project into or out of `In Review`.
- A builder never applies a move.

**Edge cases.** A move listed for a project in `In Review` is skipped and reported: the guild never moves
it (4.14). A move whose `to` status the team lacks stops with the exact name.

**Gap closed:** no triggers, so no roll-up on Linear: the helper script lists the moves, and the
orchestrator applies them one by one with a guard before and a read-back after each write.

### 3.8 Recovery of a multi-write recipe

A recipe with more than one write (the approval, 4.4, the stop, 4.5, the cancel, 4.24, the fix round,
4.12, and the closing write of human review, 4.14) can stop between two writes. The rule is always the same:

1. **Re-read every row the recipe touches** (the status, the Guild record, the labels, the newest comment of
   the kind the recipe writes).
2. **Finish the missing writes,** in the order the recipe gives. Each write that the read shows as done is
   skipped.
3. **Never repeat the first write.** A comment is not idempotent (3.5), so the newest comment of the kind is
   read before it is written again.
4. If the rows say something the recipe cannot explain (two different stops, a status that is neither the
   old nor the new one), stop and report what you read.

Each multi-write recipe points here and gives the one sentence that says which write a repeat finishes.

---

## 4. Recipes

This section is the Linear counterpart of `kumiai.md` section 4. A recipe shows the calls of one guild
operation and what comes back. The tool of each call follows the owner's split of 0.3: `orca linear` for
everything it can do, and the Linear MCP tools only for the rest. A recipe never picks a tool by itself.

**The layout of every recipe.** The calls of sections 3 and 4 are written in one fixed layout, so that a
script can read them (the check of REQ-163, `scripts/linear-recipe-check.py`):

1. **Every call is in its own fenced block.** A call is never written in running prose.
2. **A block fenced `bash` holds one `orca linear` command line.** A heredoc that feeds
   `--body-file -` may stand around it. The flags are the ones of `orca agent-context --json`, never the
   ones of `--help` (0.3).
3. **A block fenced `json` holds one Linear MCP call:** the tool name first, then its arguments as JSON,
   the same shape as `kumiai.md`.
4. **After each call block, one line starts with `Returns:`.** It names the fields the next step reads.
5. **Any other fenced block is not a call.** It uses another language: `sh` for a shell line that is not an
   `orca linear` call (for example the pipe into the helper script), and `text` for an example comment
   line, title, Document text or input document.
6. **A comment line of the grammar of 1.6 is always written in a `text` block or in the heredoc of the
   `comment add` call.** A line may hold `<agent>`, `<time>` and `<text>` as placeholders. It is then a
   template, and the check reads it with each placeholder filled by a plain word.
7. **One quoting rule for every `orca linear` line.** Review findings and Linear text come from outside, so
   a value must never reach the shell unquoted.
   - Every free-text or configurable value is written in **single quotes**: `--title '<title>'`,
     `--project '<project>'`, `--team '<team>'`, `--to '<status_in_progress>'`, `--state '<status_todo>'`,
     `--label '<label_kind_build>'`, `--label '<capability-label>'` and a search query `'<words>'`. Inside
     single quotes the shell expands nothing.
   - A single quote inside a value is written `'\''` (close the quotes, an escaped quote, open them again).
   - Double quotes are never used in an `orca linear` line.
   - Identifiers and machine values may stand bare: `<PLAN>`, `<REQ>`, `<ISSUE>`, `<FIXPLAN>`, `<BLOCKER>`,
     `<KEY>`, `<uuid>`, `<cursor>`, `<priority>`, `<mark>` and `<doc>`.
   - A heredoc that feeds `--body-file -` uses a quoted word (`<<'BODY'`). The word must not occur as a line
     of the body. When a body (for example a review finding) holds a line `BODY`, pick another word.

**What is confirmed and what is not.** The names of the `orca linear` commands and flags were read from
`orca agent-context --json` (Orca 1.4.267, schema version 1) on 2026-12-10 and are **confirmed**. Orca had
no Linear connected and no Linear MCP tool was listed in the session that wrote this section, so no answer
was read from Linear. The sandbox run of 2026-12-10 then read the real schemas and answers of the MCP tools
it called (0.3 lists them, and where a recipe below differs, 0.3 wins). Therefore **every field name of an
answer of an `orca linear` command run with `--json` (Orca had no Linear connected), and every argument name
or answer field of an MCP call that the sandbox run did not make, is still unconfirmed**. A `Returns:` line names the meaning of a field in plain words, and the
helper input name of 1.8 when there is one. A recipe never hides a guess: where it depends on one, it says
so.

**The placeholders.** A placeholder is a word between `<` and `>`. It is replaced when the call is made.
No team key, workspace id, identifier or object name of a real workspace is written in a recipe.

| Placeholder | What it stands for | Where it comes from |
|---|---|---|
| `<team>` | the Linear team key | `linear.team` of `.guild/config.yaml` (0.1) |
| `<team-id>` | the UUID of the team, for `create_issue_label` | the field `id` of the row of `list_teams` whose `key` is `<team>` (0.3) |
| `<project>` | a Linear Project: its exact name for the `--project` flag of orca, and its key (1.1) for an MCP `id` (the read `get_project` takes it as `query`) | the answer of the create call (the field `id`), or the read of 4.22 |
| `<initiative>` | an Initiative: its exact title, which is the key of the goal (1.1), or its id | the answer of `save_initiative` or `list_initiatives` |
| `<REQ>` | the identifier of a requirement Issue | the answer of the create call |
| `<PLAN>`, `<FIXPLAN>` | the identifier of a plan sub-issue, and of a fix plan | the answer of the create call |
| `<BLOCKER>` | the identifier of a plan that another plan waits for | the answer of the create call of that plan |
| `<priority>` | the priority word of orca: `urgent`, `high`, `medium` or `low` | the guild priority, by the table of 0.5 |
| `<ISSUE>` | the identifier of a guild issue (a review finding or another source) | the answer of the create call |
| `<doc>`, `<doc-url>` | the id and the address of a library Document | the answer of `save_document` or `list_documents` |
| `<new-doc>`, `<old-doc>` | the id of the Document that replaces another, and of the one it replaces (4.18) | the answer of `save_document` or `list_documents` |
| `<KEY>` | the identifier of any issue row (a requirement, a plan or a guild issue), when the recipe does not care which | the answer of the create call, or the list of 4.22 |
| `<mark>` | the time of the last check-in, for a read of what moved since (4.22) | the newest `fact:last-checkin` comment (4.20) |
| `<words>` | search words, or a keyword of a lookup | the person's question |
| `<keyword>` | one keyword of the Document title prefix (1.7) | the title the librarian is writing or looking for |
| `<winner>` | the agent name of the claim that won a tie | the earliest live claim read in 4.9 |
| `<text>` | the rest of a comment line after the agent and the time (1.6) | the text the recipe writes: a log line, a finish entry |
| `<from>`, `<to>` | the old and the new guild status word of a move (0.5) | the move the orchestrator made |
| `<why>`, `<facts>`, `<titles>` | the free text of a comment: a stop or failure reason, the facts of a mark, the Document titles written | the orchestrator, from the run |
| `<reviewer>`, `<n>` | the guild name of the reviewer and the round number of a review (4.13) | the reviewer that ran and `review_rounds` of the record |
| `<id>` | the id of a shift, in `shift <id>` (4.21) | the orchestrator, one for each shift |
| `<description>` | the whole text of a description, as it is to be saved | the description read, with the one change the recipe makes |
| `<path>` | a file path of a plan, in its `files:` line (1.1) | the strategist's plan |
| `<agent>` | the guild member name that writes the line | the name of the agent that makes the call (3.2) |
| `<time>` | an ISO-8601 UTC time ending in `Z` | the clock, read once per call (3.2) |
| `<reason>` | a cancel or close reason, 1 to 500 characters | the user or the orchestrator (3.3) |
| `<uuid>` | a fresh identifier for `--write-id` | `uuidgen`, one for each intended write (3.5) |
| `<title>` | an exact title, for a lookup or a create | the row or the text you are writing |
| `<cursor>` | the cursor of the last page of a list | the answer of the previous page (4.22) |
| `<label>`, `<state>` | a label name and a status name, as the key of 0.1 gives them | the `linear:` keys of 0.1 |
| `<status_todo>`, `<status_in_progress>`, `<status_done>`, `<status_canceled>` | the team status names | the `linear:` keys of 0.1, never the default word |
| `<status_project_in_review>` | the name of the Project status of a project that waits for human review (default `In Review`, seen in the sandbox workspace on 2026-12-10) | the `linear:` key `status_project_in_review` of 0.1 |
| `<label_...>` | a label name | the `linear:` key of the same name in 0.1 and 1.3 |
| `<capability-label>` | the capability label of one capability | the prefix `label_capability_prefix` and the capability word (1.3) |

**The Linear Project statuses and the Initiative statuses are written as words** (`Backlog`, `Planned`,
`In Progress`, `Completed`, `Canceled`; `Planned`, `Active`, `Completed`) because no tool reads them and they
are not the issue statuses of the team (whether the list belongs to the workspace or to the lead team is
unconfirmed, 0.5). The one exception is the Project status of human review, written
`<status_project_in_review>` (default `In Review`, seen on 2026-12-10), because the owner may rename it. An
Initiative also has a `Canceled` status (0.5), which the guild does not write.

**Gaps.** A recipe that closes one of the owner's gaps of 1.4 (the event feed, plan capabilities, the doc
graph, the validate checks, compare-and-set, the roll-up triggers, project dependencies, goal
`auto_close`) names it in one sentence that starts with `Gap closed:`.

**Failures and lost responses.** A recipe does not repeat what 3.4 and 3.5 say. It points to them and gives
the lookup key of the row it creates.

**Daily reads never write.** The recipes of 4.22 and 4.23 only read.

### 4.1 Goal

A goal is an Initiative, created on demand (1.2). Its guild key is its exact title (1.1). The project-manager
writes it, with the orchestrator writing the first one.

**Step 1: look for the Initiative by its exact title, always first.** This is the lookup of 3.5, item 1.

```json
list_initiatives {"query": "<title>"}
```

Returns: the Initiatives with `id`, `uuid`, `name` (the title), `status`, `description` and `url` (0.3). Use the row whose
title equals `<title>` exactly. Two such rows are a stop: ask the owner and never pick one (1.2). One row is
the goal: go to 4.2. No row: go to step 2.

**Step 2: create the Initiative, only when step 1 found none.** The goal is made with MCP, because orca has
no Initiative command (0.3). A new goal gets the status `Planned` (guild `open`, 0.5). The description holds
the body, the success criteria and the goal record, in this order (1.2):

````text
<body: why the goal matters and who it is for>

## Success criteria

<the success criteria: never empty>

```guild-goal-record
# Guild record of a goal. Written by the guild: do not edit by hand.
markers:
priority: 2
```
````

```json
save_initiative {"name": "<title>", "description": "<description>", "status": "Planned"}
```

Returns: the new Initiative: `id` (a short key such as `I-6`), `uuid`, `url` and `status` (`Planned` was seen). Its guild key stays the exact title. A
later recipe finds the goal again with `list_initiatives` and the exact title, and may then use the id.
The exact guild priority is the `priority` line of the record (0.5); no `priority` argument is sent unless
the sandbox shows that the tool has one (unconfirmed). Read the Initiative back and check that its
description ends with the record you wrote (3.6).

**When the create is refused because the workspace plan has no Initiatives,** say message e of 0.6 to the
user once, word for word, and use the label fallback below:

```text
Initiatives are not available in this Linear workspace: goals will be kept as a label instead.
```

A refusal for any other reason (rights, a rate limit, not signed in, service unavailable) is reported in its
own words and is never read as "no Initiatives". The words of the refusal are **unconfirmed**, settled by the
sandbox project (PROJ-020).

**A lost response after the create:** see 3.5. The lookup key is the exact title of the Initiative.

**A standing goal (`auto_close` false).** The goal is made standing by one `markers` line in the record
(1.2, 1.5): the line holds the name of `label_goal_standing`. It is written at create, in the record of
step 2, or later by rewriting the record under the rule of 1.5: read the whole description, replace the
record only, write it back and read it back (3.6).

````text
```guild-goal-record
# Guild record of a goal. Written by the guild: do not edit by hand.
markers: <label_goal_standing>
priority: 3
```
````

```json
save_initiative {"id": "<initiative>", "description": "<description with the new record>"}
```

Returns: the Initiative as saved. Read it back and compare the record (3.6). Setting the marker closes
nothing and reopens nothing. Who closes a goal is in 4.26.

**A workspace with no Initiatives (the label fallback, untested).** Only when the create of an Initiative in
step 2 was refused because the workspace plan has no Initiatives (above). The goal is a workspace project label named as 1.2 says. Create it once,
after reading the labels in use (1.3):

```json
save_project_label {"name": "goal-<title in lowercase, words joined by hyphens>"}
```

Returns: the id of the label (unconfirmed). Put it on each Linear Project of the goal in 4.2. The body, the
success criteria and the record of the goal go in a Document of the kind `business` on the first project (1.2,
4.16). A goal that is a label has no status, no standing marker in a record on an Initiative, and facts on the
first project (4.20). This form has never been run (1.2).

**Gap closed:** no goal `auto_close` field on Linear: the standing marker line of the goal record holds it,
and the helper script reads it.

### 4.2 Project

A guild project is a Linear Project in the status `Backlog` (guild `draft`, 0.5), attached to the Initiative
of its goal. Its description is the body, then the Guild record as the last block (1.5). The project-manager
writes it.

**The tool that reads a project and its description is MCP: `get_project`** (0.3). `orca linear project list`
is read only, and its answer for a Project could not be read (Orca had no Linear connected), so it is not
known to carry the description or the labels. If the sandbox shows that it does, 0.3 and this recipe move
to orca together. The recipes 4.4, 4.9 and 4.22 use the same read.

**Step 1: look for the Project by its exact name under the Initiative, always first** (3.5, item 2). A Project
with the same name is the answer: do not make a second one.

```json
list_projects {"query": "<title>"}
```

Returns: the Projects with `id` (the key), `uuid`, `name`, `status`, `labels` (names), `description` and `initiatives` (0.3). At most 50 rows a page: follow `hasNextPage`.

**Step 2: check the order before you write it.** `depends_on` lists the keys of the projects that must be done
first. Before it is written, check three things, and write nothing if one fails:

1. **No self link.** The key of the project is not on its own line.
2. **Every key exists.** Read each key with `get_project` (below). A key that is not found is a stop (3.4.1).
3. **No loop of any length.** Follow the `depends_on` line of each listed project, and of the projects those
   name, and so on. The project you write must not be reached again. The helper script reports a loop of
   any length afterwards as a breach (1.8, C1.b), and this check stops one from being written.

```json
get_project {"query": "<project>"}
```

Returns: the key, name, status, labels and description of the Project, with the Guild record at the end of
the description (unconfirmed). The record is cut from the description by the fence of 1.5 (the first
expression of 1.5, applied to the description), and nothing above it is parsed.

**Step 3: create the Project.** The description is the body, a blank line and the record of 1.5, in this
form (a draft: no approval, no shape, no review, no documentation):

````text
<body: what this piece is, in one paragraph>

```guild-record
# Guild record. Written by the guild: do not edit by hand.
approved_by:
approved_at:
shape:
reviewed_by:
reviewed_at:
review_rounds: 0
documented_at:
pull_request_url:
depends_on: <project>, <project>
priority: 3
```
````

```json
save_project {"name": "<title>", "description": "<description>", "state": "Backlog", "priority": 3, "addInitiatives": ["<initiative>"], "addTeams": ["<team>"]}
```

Returns: the Project: the key (the field `id`, the guild key, 1.1), the `uuid` and the `url`. Read the key off
this answer; its `description` is cut at about 300 characters (0.3). `"priority"` is the Linear value of the
guild priority (0.5); the exact value is the `priority` line of the record. The names `addInitiatives` and
`addTeams` were read from the real tool (2026-12-10); `priority` was not sent in the sandbox run. Read the
Project back with `get_project` and check that the record is the last thing of the description (3.6).

**A lost response after the create:** see 3.5. The lookup key is the Initiative and the exact name.

**Changing a draft.** Only a project in the status `Backlog` with no label `proposed` is rewritten, and only
by the project-manager. Read it first with `get_project`. If it is anything else, stop: its requirements and
plans are what the owner approved, and nothing here changes them. Rewrite the description under the rule of
1.5: replace the body or the record line you mean to change, keep every other line of the record byte for
byte, write it back and read it back.

```json
save_project {"id": "<project>", "description": "<description with the new body or the new depends_on line>"}
```

Returns: the Project as saved (its description is cut: read it back with `get_project`). Compare the description with what you wrote (3.6; the body comes back normalised, 1.5). To change one record line only, send `patch` (1.5) in place of the whole description. No status is changed in
this recipe: the status moves belong to 4.3 and 4.4.

**Gap closed:** no dependency from one Project to another on Linear: the `depends_on` line of the Guild
record holds the keys and the project order, and the helper script reads it.

### 4.3 Propose

A draft that is fully written moves to `proposed`: the status `Backlog` stays and the project label
`<label_project_proposed>` is added (0.5). The orchestrator does it. The label exists from the bootstrap (1.3).

**Step 1: read which drafts are fully written. The test is the helper script's, and no second rule is
written here.** Fetch the rows (4.22), run the helper (1.8), and read the output section
`projects_to_propose`: the draft projects with at least one requirement, a plan under every requirement and
a capability on every plan. Do not work out "fully written" yourself.

**Step 2: for each project of the list, read it, check it, write, read back** (3.6). Read the Project and its
labels:

```json
get_project {"query": "<project>"}
```

Returns: the status, the labels and the description of the Project (unconfirmed). **The check:** the status is
`Backlog` and the label `<label_project_proposed>` is not on it (a `draft`, 0.5). A project that is not a
draft is not proposed: report it, read it again, and go on to the next project. Never force a status.

**Step 3: write the status and the label.** The `labels` argument replaces the whole set of project
labels (seen on 2026-12-10; it takes label names), so send the labels you read, with `<label_project_proposed>` added.

```json
save_project {"id": "<project>", "state": "Backlog", "labels": ["<labels read>", "<label_project_proposed>"]}
```

Returns: the Project as saved, with its status and labels (unconfirmed). Read it back and check that the
label is there and the status is still `Backlog` (3.6).

**Step 4: write the move comment on the Project** (4.19). The time is the clock of 3.2.

```json
save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> draft -> proposed"}
```

Returns: the id and the created time of the comment (unconfirmed). The line, with its fields filled:

```text
guild:move orchestrator 2026-12-10T09:20:00Z draft -> proposed
```

**Failures:** see 3.4. A stop between the label and the comment is finished by 3.8: the label is read, the
comment is read, and only the missing one is written. The project is `proposed` as soon as the label is on it.

### 4.4 Approve

**The owner's yes is the trigger, and the recipe makes no call before it.** Only a check-in, with the user's
yes in this session, writes `approved_by` `user`. A shift writes `orchestrator` only where the rules of the
shift skill allow it. No builder, strategist, project-manager or reviewer ever writes the approval fields or
the status `Planned`. Nothing here is run on a guess, a habit or an old answer.

**Show the project first.** Run the helper (4.22) and read `projects_proposed`: each project with its
requirements, its plans and its `stop_issues`. Show each project with its requirements and plans. When
`stop_issues` is above 0, show those issues first: the owner answers them by approving (4.5).

**The approval is three writes in this order, with a read first.** The order has a reason, below.

**The guard: read, check, refuse** (3.6). Read the Project.

```json
get_project {"query": "<project>"}
```

Returns: the status, the labels and the description with the Guild record at the end (unconfirmed). **The
check:** the status is `Backlog`, the label `<label_project_proposed>` is on it, and the record has no
`approved_by` and no `approved_at`. A project that is not `proposed` (a draft, one already approved, one
running, one in `<status_project_in_review>`) is not approved here: stop and report what you read. Never force a status.
Two states are the half of an earlier run of this recipe, and each one continues instead of stopping (3.8).
The stop of 4.5 can no longer leave either of them, because it clears the stamps before it changes the status:

- **`Backlog`, the label `<label_project_proposed>` on it, and the stamps set** (`approved_by` and `approved_at`
  both written, and `approved_at` not later than now): the run stopped after step (a). Do not write the record
  again. Continue at step (b). A record with only one of the two stamps, or with an `approved_at` later than now,
  is not a half of this recipe: stop and report what you read.
- **`Planned` with the stamps set:** the run stopped after step (b). Write only the comments that are missing.

The half of an approval is always a project with its stamps **set**. A project that is `Planned` or
`In Progress` with `approved_by` **empty** is the other thing: a stop (4.5) that died after its first write. It
is never a half approval. Do not approve it: finish the stop with 4.5. The same holds for a `Backlog` project
with the label and no stamps that still has a plan `In Progress`: it is a stop that died after its second write.

1. **(a) Write the Guild record.** Rewrite the whole description under the rule of 1.5: keep the body and
   every line of the record byte for byte, and change only `approved_by`, `approved_at` and `shape`. The
   time is the clock of 3.2. `shape` is `single` unless the owner chose another (4.6).

   ```json
   save_project {"id": "<project>", "description": "<description with approved_by, approved_at and shape set>"}
   ```

   Returns: the Project as saved. Read it back and check that the record says what you wrote and that the
   text above it did not change. **This is the record write: 4.5, 4.6, 4.13 and 4.14 use it too.**

2. **(b) Set the status and take the label off.** `Planned` is the status of an approved project (0.5).
   Send the labels you read, without `<label_project_proposed>`.

   ```json
   save_project {"id": "<project>", "state": "Planned", "labels": ["<labels read, without proposed>"]}
   ```

   Returns: the Project as saved, with its status and labels (unconfirmed). Read it back and check that the
   status is `Planned` and the label is gone. `labels` holds every label read in the guard except
   `<label_project_proposed>`, and no other (an empty list would take off a label that is not ours).

3. **(c) Write the approval comment and the move comment.** The first line is the `approved` kind, whose
   text is who approved (1.6). The second line of the body is free text and reads as a sentence.

   ```json
   save_comment {"projectId": "<project>", "body": "guild:approved orchestrator <time> user\nApproved by user, <time>"}
   ```

   Returns: the id and the created time of the comment (unconfirmed). The comment, with its fields filled:

   ```text
   guild:approved orchestrator 2026-12-10T03:26:43Z user
   Approved by user, 2026-12-10T03:26:43Z
   ```

   Then the move comment of 4.19, with the same clock time:

   ```text
   guild:move orchestrator 2026-12-10T03:26:44Z proposed -> approved
   ```

   ```json
   save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> proposed -> approved"}
   ```

   Returns: the id of the comment (unconfirmed).

**Why this order.** The helper script reads a project as approved only when the status and the record say so
(0.5, 1.5). With the record first, a stop after (a) leaves a project that still reads `proposed`, with stamps
the owner gave: it reads as "not approved yet", and a repeat of the recipe finishes it (3.8). With the status
first, a stop after it would leave a `Planned` project with no stamps, which the helper reports as the breach
`approved-without-who-or-when`, and a builder could claim a plan of it (4.9 checks `approved_by`). The comment
comes last because it is only the note.

**Edge cases.**
- **The team has no status `Planned`.** The Project statuses are not checked at setup (0.6, step g reads
  none), so a miss is first met at this write. It is a stop that names `Planned` (3.4.3). Never write another
  status. `Backlog`, `Planned`, `In Progress`, `In Review`, `Completed` and `Canceled` were all set on the sandbox
  Project of a Linear workspace (0.5).
- **The record is written and the status write fails.** The project is not approved. Run the recipe again:
  the guard reads the half state above and continues at (b).
- **The record is patched or rewritten whole?** It is rewritten whole, the description in one write, with
  every other field and the project order kept byte for byte, because the helper reads them (1.5).

**Failures:** see 3.4. **Gap closed:** no compare-and-set on the approval: ordered writes, a guard before and
a read-back after each one (3.6).

### 4.5 Stop on a wrong requirement

A builder that finds a requirement wrong writes no code that depends on it and reports to the orchestrator
the requirement key and what is wrong (4.9). The orchestrator then runs this recipe. On Kumiai one call does
all of it. On Linear nothing refuses a stop that Kumiai would refuse, so the recipe reads and checks first
(3.6), and then it is these writes, in this order.

**Read and check first.** Kumiai stops a project only when it is approved or in progress, and a project that
waits for human review is refused. On Linear that is a project in the status `<status_project_in_review>`.
Read the Project:

```json
get_project {"query": "<project>"}
```

Returns: the status, the labels and the description with the Guild record (unconfirmed, 4.2). **The check:**
the project is in one of three states. The first is a stop that has not begun. The other two are a stop that
an earlier run began and did not finish (3.8), and each continues instead of stopping:

- **`Planned` or `In Progress`, and `approved_by` set.** Start at (a).
- **`Planned` or `In Progress`, `approved_by` empty, and no `stopped` comment for this requirement yet.** The
  run stopped after (a). Continue at (b). The claim of 4.9 already refuses a plan of it, because its check (a)
  needs `approved_by`.
- **`Backlog`, the label `<label_project_proposed>` on it, `approved_by` empty, and a plan of the project still
  `In Progress`, or the `stopped` comment or its move comment for this requirement not written yet.** The run
  stopped after (b), or later and before the end of (e). Continue at (c).

In the two continue states, read the comments of the Project too, to see whether the `stopped` comment is there:

```json
list_comments {"projectId": "<project>", "orderBy": "createdAt"}
```

Returns: the comments of the Project, newest first (0.3), and the newest by the rule of 1.6. Take the newest `stopped` comment
and the newest `move` comment, and compare the requirement key of the first (1.6).

A project in any other state (a draft, a proposed one with no stop to finish, a finished one, one that waits
for human review) is not stopped here: a failed check writes nothing, and the orchestrator reports what it
read. Never force a status.

**The order of the writes is (a) the record, (b) the status, (c) the plan resets, (d) the issue, (e) the
comments.** The reason is below the list.

1. **(a) The approval is cleared in the record.** This is the record write of 4.4 step (a), with
   `approved_by`, `approved_at` and `shape` left empty and every other line kept byte for byte. It goes first
   because it alone stops a new claim at once: the claim of 4.9 needs `approved_by`.

   ```json
   save_project {"id": "<project>", "description": "<description with approved_by, approved_at and shape empty>"}
   ```

   Returns: the Project as saved (unconfirmed). Read it back and check the empty record fields (3.6).

2. **(b) The project goes back to `proposed`.** The status is `Backlog` and the label
   `<label_project_proposed>` is added to the labels read.

   ```json
   save_project {"id": "<project>", "state": "Backlog", "labels": ["<labels read>", "<label_project_proposed>"]}
   ```

   Returns: the Project as saved, with its status and labels (unconfirmed). Read it back and check the status
   and the label (3.6).

3. **(c) Every plan of the project that is `In Progress` is reset to `<status_todo>`.** Plans that are
   `<status_done>` are left alone. For each plan, write the reset comment first, and the status second, so a
   stop between them leaves a plan that is still `In Progress` with a released claim, which a repeat
   finishes (3.8). The reset is a `release` comment (3.1, the note on the reset):

   ```bash
   orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
   guild:release orchestrator <time> reset: the run stopped on <REQ>
   BODY
   ```

   Returns: the id and the created time of the comment (unconfirmed). The line, filled:

   ```text
   guild:release orchestrator 2026-12-10T09:50:30Z reset: the run stopped on ABC-117
   ```

   ```bash
   orca linear status set <PLAN> --to '<status_todo>' --json
   ```

   Returns: the plan with its new state (unconfirmed). The move comment of 4.19 comes last, because every move
   of the orchestrator has one:

   ```bash
   orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
   guild:move orchestrator <time> in-progress -> open
   BODY
   ```

   Returns: the id of the comment (unconfirmed). The line, filled:

   ```text
   guild:move orchestrator 2026-12-10T09:50:32Z in-progress -> open
   ```

   The `release` of the orchestrator ends every claim before it (4.9, check (e)), so an old claim no longer
   counts when a builder claims the plan again.

4. **(d) One issue for the wrong requirement,** with the source `requirement`, linked to the requirement,
   with its severity and `found_by` (the builder that found it). The form is the issue form of 4.11.
   The issue is filed on the same project and stays `open` until the owner has answered it.

5. **(e) The comments on the Project:** the `stopped` comment, whose text is the requirement key and why,
   and the move comment (4.19). The time is the clock of 3.2. Read the newest `stopped` comment first (3.5,
   item 6), and write only the one that is missing.

   ```json
   save_comment {"projectId": "<project>", "body": "guild:stopped orchestrator <time> <REQ> <why>"}
   ```

   Returns: the id of the comment (unconfirmed).

   ```text
   guild:stopped orchestrator 2026-12-10T09:50:00Z ABC-117 contradicts ABC-120 on session length
   ```

   ```json
   save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> in-progress -> proposed stopped: <REQ> is wrong"}
   ```

   Returns: the id of the comment (unconfirmed). The text after the move is the reason: `stopped:` and the
   requirement key, then `is wrong` (1.6 allows a reason after the move). Use `approved -> proposed` when no
   plan had started.

   ```text
   guild:move orchestrator 2026-12-10T09:50:30Z in-progress -> proposed stopped: ABC-117 is wrong
   ```

**Why this order.** The helper reads a project as approved only when the record and the status both say so
(0.5, 1.5), and the claim of 4.9 needs the status `Planned` or `In Progress` and `approved_by` set. So:

- **(a) comes first because it stops every new claim at once** (4.9, check (a)). After it nothing reads the
  project as approved.
- **(b) comes second so that a crash never leaves a project that looks half approved.** If the status went
  first, a crash would leave `Backlog`, the label `<label_project_proposed>`, and `approved_by` and
  `approved_at` still set. That is exactly the half of an approval that 4.4 finishes by moving the project to
  `Planned`, without asking the owner again. With the record first, that state cannot happen.
- **(c) to (e) come after.** A stop that dies there can leave plans to reset or a comment to write, but it can
  never let a claim start, and it never leaves a project that looks approved.

**A stop at any point is finished with 3.8:** read the project, every `In Progress` plan, the issue and the
comments, and write only what is missing. What each crash leaves, and who refuses it:

- **After (a):** `Planned` or `In Progress` with `approved_by` empty. The claim of 4.9 refuses it. The helper
  reports it as `approved-without-who-or-when` (0.5). It is the second continue state above. **4.4 never takes it
  as a half approval:** its guard needs `Backlog` and the label, and says to finish the stop with this recipe.
- **After (b):** `Backlog`, the label, `approved_by` empty. It is the third continue state above. **4.4 does not
  take it as a half approval either,** because that needs both stamps set. A plan of it that is still
  `In Progress` is a stop to finish before the project is approved again.
- **After (c), (d) or the first comment of (e):** the same state, with the plans reset, the issue filed or the
  `stopped` comment written. A repeat finds each plan already `<status_todo>`, the issue already filed (3.5)
  and the comment already there, and writes only what is missing. The issue is what tells the owner of the
  stop, so it is written before the owner can be asked to approve again.

**After the stop.** The project reads `proposed` again. The owner approves it again in the chat (4.4). The
requirement issues that the owner has just answered are closed in 4.12 with the reference `user approved`.

**Failures:** see 3.4.

### 4.6 Shape of a run

The orchestrator picks the shape when it starts a project, and records it in one write: the `shape` field of
the Guild record (1.5). It is the record write of 4.4 step (a), with only the `shape` line changed:

```json
save_project {"id": "<project>", "description": "<description with the shape line set>"}
```

Returns: the Project as saved. Read it back and check the record (3.6). The status is not changed.

| Shape | Meaning |
|---|---|
| `single` | one builder, one plan at a time (the default) |
| `parallel` | at most four builders at once, each on its own files |
| `workflow` | a large project, run as a workflow |

Only the orchestrator writes `shape`. The approval already writes it (4.4); this recipe changes it later.
**Failures:** see 3.4.

### 4.7 Requirement

A requirement is an Issue of the team, in the Linear Project of its guild project (1.1). It starts in the
status `<status_todo>`. The project-manager writes it, while the project is a draft.

**Step 1: look for it first** (3.5, item 3). If an Issue of the project has the exact same title, that Issue
is the answer: do not make a second one.

```bash
orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json
```

Returns: the issues of the project with their identifier, title and parent (unconfirmed). Page to the end
before you decide there is no such Issue (4.22).

**Step 2: create it.** The body holds the requirement and its acceptance criteria. `<priority>` is the word
of 0.5: `urgent` for guild 1, `high` for 2, `medium` for 3, and `low` for 4 and 5. For guild 5 the last
line of the body is `guild-priority: 5` (0.5).

```bash
orca linear create --team '<team>' --project '<project>' --title '<title>' --body-file - --priority <priority> --state '<status_todo>' --write-id <uuid> --json <<'BODY'
<the requirement, with its acceptance criteria>
BODY
```

Returns: the identifier of the new Issue and its address (unconfirmed). **The identifier is the guild key
`<REQ>`** (1.1). A requirement has no label and no sub-issue of its own kind: a plan is its sub-issue (4.8).

**A lost response after the create:** see 3.5. The lookup key is the project and the exact title.

**A requirement is never deleted.** A wrong one is rewritten while its project is a draft, with
`save-issue`, or it stops the run (4.5). Any other status of the project: do not rewrite it.

```bash
orca linear save-issue <REQ> --title '<title>' --body-file - --json <<'BODY'
<the requirement, rewritten>
BODY
```

Returns: the Issue as saved. Read it back and compare the text (3.6).

### 4.8 Plan

A plan is a sub-issue of its requirement, in the same Linear Project (1.1). It starts in the status
`<status_todo>`, with no agent pin and no approval of its own. It carries one kind label and one label for
each capability (1.3). The strategist writes it, while the project is a draft.

**Step 1: look for it first** (3.5, item 4). A plan of the requirement with the exact same title is the
answer: do not make a second one.

```bash
orca linear list-issues --parent-id <REQ> --limit 100 --json
```

Returns: the plans of the requirement with their identifier, title and labels (unconfirmed).

**Step 2: every label must exist before orca may send it** (1.3, the bootstrap). Read the labels of the
team, then create each capability label that is missing. The kind labels `<label_kind_build>` and
`<label_kind_fix>` exist from the bootstrap. Orca cannot create a label, and a label that does not exist is
never sent through orca.

```bash
orca linear team labels --team '<team>' --json
```

Returns: the names of the labels of the team (unconfirmed).

```json
create_issue_label {"name": "<capability-label>", "teamId": "<team-id>"}
```

Returns: the new label: `id`, `name`, `color`, `isGroup` and `teamId` (seen on 2026-12-10; a label made without `teamId` would be a workspace label). The capability label is the prefix `label_capability_prefix`
and the capability word.

**Step 3: create the sub-issue.** The body starts with the header line `files:` (1.1), then a blank line, then
the plan text in this form. `<priority>` is the word of 0.5, as in 4.7: `urgent` for guild 1, `high` for 2,
`medium` for 3, and `low` for 4 and 5. **For guild 5 the last line of the body is `guild-priority: 5`** (0.5),
as for a requirement (4.7). A fix plan is made as in this recipe (4.12), so it ends with the same line when its guild priority is 5.

```text
files: <path>, <path>

# <title>

## Goal
...
## Approach
...
## Steps
1. [ ] ...

## Verify
...

guild-priority: 5   (only when the guild priority is 5; else leave this line out)
```

```bash
orca linear create --team '<team>' --project '<project>' --parent <REQ> --title '<title>' --body-file - --priority <priority> --state '<status_todo>' --label '<label_kind_build>' --label '<capability-label>' --label '<capability-label>' --write-id <uuid> --json <<'BODY'
<the plan text above>
BODY
```

Returns: the identifier of the new sub-issue (unconfirmed). **The identifier is the guild key `<PLAN>`**. Use
`<label_kind_fix>` instead of `<label_kind_build>` for a fix plan (4.12). A plan has one label for each
capability and all are required: an agent matches them for equality with the `capabilities:` of its agent
file.

**A lost response after the create:** see 3.5. The lookup key is the parent requirement and the exact title.

**Step 4: write the dependencies,** one relation for each plan this plan waits for. `<BLOCKER>` is a plan
that must be `done` first.

```bash
orca linear relation add <PLAN> --related <BLOCKER> --type blocked-by --json
```

Returns: the relation as saved (unconfirmed). **The direction of this call is unconfirmed, settled by PROJ-020:**
the read-back below shows which plan holds the `blocked-by` and which holds the `blocks`, and a relation that
reads the wrong way round is a stop and a report, never a guess. Read the plan back and check that the blocker
is listed (3.6):

```bash
orca linear issue <PLAN> --relations --json
```

Returns: the relations of the plan, each with its type and the other issue (unconfirmed).

- **A blocker in another requirement of the same project is allowed,** and is written the same way.
- **A blocker in another project is refused by the recipe.** The guild never wrote one. Read the blocker
  and compare its Linear Project with the project of the plan before you write the relation. The helper
  script reports one as a breach (C1.b).
- **No loop.** A plan never waits for itself, directly or through other plans.

**Changing a plan, only while its project is a draft.** To replace the capability set, use `label set`. **It
replaces the whole label set, so send the kind label and every capability label again,** or they are lost:

```bash
orca linear label set <PLAN> --label '<label_kind_build>' --label '<capability-label>' --json
```

Returns: the labels of the plan as saved (unconfirmed). Read them back and compare (3.6). To change one
dependency, add one relation as in step 4, or remove one:

```bash
orca linear relation remove <PLAN> --related <BLOCKER> --type blocked-by --json
```

Returns: the relation removed (unconfirmed). To change the text, use `save-issue <PLAN>` as in 4.7 and keep
the `files:` header line. A plan of a project that is not a draft is never changed here.

**A plan with no capability label is not complete.** The helper script lists it in
`plans_without_capabilities`, and its project is not in `projects_to_propose` (4.3), so the project cannot be
proposed.

**Gap closed:** no plan capability and no plan dependency as a field on Linear: the capability labels hold
the first, and the blocked-by relations hold the second.

### 4.9 Claim, log, finish: the builder's own calls

A builder moves only its own plans (0.5). On Kumiai `claim_plan` checks everything in one transaction. On
Linear there is no compare-and-set (1.4), so the builder reads, checks, writes and reads back (3.6), and a
tie rule decides when two builders claimed the same plan. `<agent>` is the builder's guild member name.

**What the builder never does.** It never moves a requirement, a project, an issue or an Initiative. It
never writes the Guild record. It never rolls a status up. It never writes an approval. The orchestrator
applies the roll-up (3.7) after it has recorded the result.

#### Reads

The builder reads the project and its record **once per run, and again only after a stop message from the
orchestrator** (4.5). The plan is read at every claim.

```json
get_project {"query": "<project>"}
```

Returns: the status of the Project and the Guild record at the end of its description, in which the
builder reads `approved_by` (unconfirmed, 4.2). The tool is the one that 4.2 names.

```bash
orca linear issue <PLAN> --comments --relations --json
```

Returns: the state of the plan, its Linear Project, its parent requirement, its relations (the type and the
other issue) and its comments (id, created time, body) (unconfirmed). The comments are read in full, paged
to the end (3.5).

```bash
orca linear issue <REQ> --json
```

Returns: the state of the requirement (unconfirmed).

```bash
orca linear issue <BLOCKER> --json
```

Returns: the state of one blocking plan (unconfirmed). This call is made once for each `blocked-by` relation
of the plan. A blocker that is not found (3.4.1) is reported and the plan is never claimed.

#### The checks, in order

Run them in this order. **A check that fails writes nothing at all.** The builder reports which check failed
(the report is below).

1. **(a) The project is `Planned` or `In Progress`, and its record has `approved_by`.** Read from the first
   call above. A project that waits for human review has the status `<status_project_in_review>` (4.14), which
   is neither `Planned` nor `In Progress`, so this check refuses a plan of it. No label is read. No recipe
   claims a plan of such a project: a hit is a stop and a report.
2. **(b) Neither the requirement nor the project is `Canceled`.** The requirement is read with the third call,
   the project with the first.
3. **(c) The plan is `<status_todo>`.** Read from the plan call. A plan that is `<status_in_progress>` is not
   claimed again (see "Resume").
4. **(d) Every plan it is blocked by is `<status_done>`.** Read with the blocker calls. A blocker that is
   `<status_canceled>` is not done: the report names it. A blocker that no longer exists is reported and the
   plan is never claimed.
5. **(e) No live claim comment.** The comments were read with the plan. A claim is **live** when it is a
   `claim` comment and it is not ended. A claim is **ended** by a `release` comment written by the same agent
   or by `orchestrator`, or by a `move` comment of the plan whose text ends in `-> open`, when that comment
   is newer than the claim. "Newer" is the rule of 1.6: the Linear created time, then the comment id, and
   never the time written in the line. An orchestrator `release` is the reset of 4.5, 4.10 and 4.25: it
   ends every claim before it, so an old claim does not count after a reset.

If the only live claim is the builder's own (a claim from a run that stopped before the status moved), do not
write a second claim: go on to "Write the status".

#### The claim: two writes and two read-backs

**The claim comment is written first, then the status.** The comment is the lock: it is the one thing a second
builder can see, and the tie rule is read from it. Nobody sets `<status_in_progress>` before it has read back
that its own claim is the earliest. The text of a `claim` is empty (1.6): the agent is already in the line.

1. **Write the claim comment.** The time is the clock of 3.2.

   ```bash
   orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
   guild:claim <agent> <time>
   BODY
   ```

   Returns: the id and the created time of the comment (unconfirmed). The line, with its fields filled:

   ```text
   guild:claim developer-svelte 2026-12-10T09:00:00Z
   ```

2. **Read back and apply the tie rule.** Read the comments again:

   ```bash
   orca linear issue <PLAN> --comments --json
   ```

   Returns: the comments of the plan (unconfirmed). **The tie rule, written once:** take the live `claim`
   comments, and the earliest of them wins: the oldest Linear created time, then the smaller comment id
   (1.6 read the other way). The time written in the line is never used, so a clock that is behind
   changes nothing. If the earliest live claim is the builder's own, go on. **If it is not,** the builder
   lost: it writes one `release` comment, stops, writes nothing else and reports a conflict.

   ```bash
   orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
   guild:release <agent> <time> lost the claim to <winner>
   BODY
   ```

   Returns: the id of the comment (unconfirmed).

   ```text
   guild:release developer-svelte 2026-12-10T09:00:02Z lost the claim to developer-rust
   ```

3. **Write the status.**

   ```bash
   orca linear status set <PLAN> --to '<status_in_progress>' --json
   ```

   Returns: the plan with its new state (unconfirmed).

4. **Read back.** Read the plan with its comments once more (the call of step 2). The state must be
   `<status_in_progress>` and the earliest live claim must still be the builder's own. If the state is
   different, stop and report: never write the status again (3.6). **If an earlier live claim is there now** (the
   builder read back too early in step 2 and did not see it), the builder lost the tie: it writes the same
   `release` comment as in step 2 (`lost the claim to <winner>`), so that its claim does not stay live, then
   stops and reports. Its report says in `Written:` that the one comment was the `release`.

**One write succeeded and the other failed.** Read the plan again, then:

- *The comment is there and the status is still `<status_todo>`:* if the claim is the earliest live one, write
  the status. If it is not, write the `release` comment above and stop.
- *The status moved and no claim comment of the builder exists:* write the claim comment, read back, and
  apply the tie rule. If another builder holds the earliest claim, write the `release` comment and stop.

A plan is never left `<status_in_progress>` with no claim line, or `<status_todo>` with a live claim line.

#### Resume

A plan that is `<status_in_progress>` and whose earliest live claim is the builder's own is not claimed
again. Read the `log` comments of the plan (they are in the plan call), find the last finished step, and
continue from the next one. A plan that is `<status_in_progress>` and held by another agent is a stop: report
it and write nothing.

#### Log

**One comment for each finished step.** The log is how an interrupted run resumes. A log line is never edited
and never deleted.

```bash
orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
guild:log <agent> <time> <text>
BODY
```

Returns: the id of the comment (unconfirmed).

```text
guild:log developer-svelte 2026-12-10T09:12:44Z Wrote src/lib/session.ts with createSession
```

#### Finish

When the work is done and the checks pass: the finish comment first, then the status, then the read back.
**The comment comes first** because a plan that is `<status_done>` with no finish comment would show as
finished with no record, and a stop between the two writes leaves a finished record on a plan that is still
`<status_in_progress>`, which a repeat of the recipe finishes. The helper script reports a done plan with no
`log` comment (C3.a), so a plan has at least one log line before it is finished.

```bash
orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
guild:finish <agent> <time> <text>
BODY
```

Returns: the id of the comment (unconfirmed).

```text
guild:finish developer-svelte 2026-12-10T09:40:10Z Done: ABC-117 criteria 1 to 3 met
```

```bash
orca linear status set <PLAN> --to '<status_done>' --json
```

Returns: the plan with its new state (unconfirmed). Read the plan back and check that the state is
`<status_done>` (3.6):

```bash
orca linear issue <PLAN> --json
```

Returns: the state of the plan (unconfirmed).

#### When a check fails or a read-back is wrong

The builder writes nothing more, does not retry the write (3.6, 3.4) and sends this report to the
orchestrator:

```text
STOP <PLAN>: check <letter or read-back> failed.
Found: <what the read showed: the state, the claim, the blocker>.
Written: <nothing, or the one comment that was written: the `release` of a lost tie>.
```

If a read shows the plan `Canceled` while the builder runs it, the builder stops and reports it the same way.

#### What a claim costs

Two reads of orca for the plan and the requirement, one more for each blocker, two read-backs and two
writes: six calls plus one for each blocker, and the project record once for the whole run. The reads are the
price of having no compare-and-set.

**Known limit, reported to the owner.** The helper script reads the builder of a plan as the agent of its
**earliest live claim**, the same tie rule as above (a claim is ended by a newer `release` of the same agent or
of `orchestrator`, or by a newer move back to `open`). A builder that lost the tie and wrote its `release` is
therefore no longer read as the builder, and the old limit, that the script read the newest claim, is gone.
**One limit is left, and it is the owner's to decide.** The text of a `claim` is empty (1.6), so the claim carries
no id of the run, only the agent name. In the parallel shape (4.6) two builders that share one agent name
write two claims that look the same, and the earliest live claim is "the builder's own" for both of them.
**The parallel shape must give each builder a distinct agent name** (for example a number in the name); the
recipe cannot tell two runs of one name apart. The comment grammar of 1.6 is not changed here. Whether a
claim should carry a run id is an owner decision, noted in section 5.

**Gap closed:** no compare-and-set on a claim: read, check, write and read back, with the tie rule on the
created time of the claim comments.

### 4.10 A failed plan and a retry

A plan that fails stays `<status_in_progress>`. The orchestrator records the failure and files an execution
issue. It never moves the plan on its own.

1. **Write the `failed` comment on the plan.** The text is why the run failed. The time is the clock of 3.2.

   ```bash
   orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
   guild:failed orchestrator <time> <why>
   BODY
   ```

   Returns: the id of the comment (unconfirmed).

   ```text
   guild:failed orchestrator 2026-12-10T09:55:00Z the tests fail on the second run
   ```

2. **File the execution issue** with the form of 4.11: the source `execution`, the header line `plan: <PLAN>`
   and the header line `requirement: <REQ>`, `found_by` the builder, and a relation `related` to the plan.
   The title starts with the plan key and says what failed. Then the helper script lists the plan in
   `plans_stuck`, with that issue, for as long as the issue is open and names the plan (1.8).

**A `discovered` issue never makes a plan stuck.** A builder files one outside its own plan (4.11) and the
plan goes on. Only an `execution` issue that names the plan does.

**The retry, in this order,** when the cause is fixed. **First read the plan and check it** (3.6): Kumiai
refuses a reset of a plan that does not run, and Linear does not.

```bash
orca linear issue <PLAN> --comments --json
```

Returns: the plan with its status and its comments (unconfirmed). **The check:** the status is
`<status_in_progress>`. A plan in any other state is not reset: nothing is written, and the orchestrator
reports what it read. Then:

1. **Close the execution issue** with its reason, by the close form of 4.12.
2. **Write the reset comment on the plan,** a `release` by the orchestrator (3.1). It ends every claim before
   it, so the old claim does not count in 4.9:

   ```bash
   orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
   guild:release orchestrator <time> reset: <why the plan runs again>
   BODY
   ```

   Returns: the id of the comment (unconfirmed).

   ```text
   guild:release orchestrator 2026-12-10T10:10:00Z reset: the cause of the failed run is fixed
   ```

3. **Set the plan back to `<status_todo>`,** and write the move comment (4.19):

   ```bash
   orca linear status set <PLAN> --to '<status_todo>' --json
   ```

   Returns: the plan with its new state (unconfirmed).

   ```bash
   orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
   guild:move orchestrator <time> in-progress -> open
   BODY
   ```

   Returns: the id of the comment (unconfirmed).

A builder then claims the plan again under 4.9. The comment comes before the status so that a stop between
the two leaves a plan that is still `<status_in_progress>` with a released claim, and a repeat finishes it
(3.8). **Failures:** see 3.4.

### 4.11 Issues by source

A guild issue is an Issue of the team in the Linear Project it was found in (1.1). **It is told from a
requirement Issue by its label alone:** every guild issue carries `<label_review_finding>`, and a requirement
Issue never does. The labels, the priority and the header lines are the ones of 1.1, 1.3 and 0.5, and are not
repeated. All the labels exist already (the bootstrap of 1.3).

| Source | Labels it carries | Who files it | Extra links (header lines of 1.1) |
|---|---|---|---|
| `review` | `<label_review_finding>`, `<label_source_review>`, one severity label | the orchestrator, with `found_by` the reviewer | `requirement:` when it is about one; `file:` and `line:` |
| `execution` | `<label_review_finding>`, `<label_source_execution>`, one severity label | the orchestrator (4.10) | `plan:` is required, and `requirement:` |
| `discovered` | `<label_review_finding>`, `<label_source_discovered>`, one severity label | the builder itself, outside its plan | `plan:` and `requirement:` of the plan it was building |
| `requirement` | `<label_review_finding>`, `<label_source_requirement>`, one severity label | only the stop of 4.5 | `requirement:` is required |
| `user` | `<label_review_finding>`, `<label_source_user>`, one severity label | the orchestrator for the user, with `found_by` `user` | `requirement:` or `plan:` when it is about one |

**Severity.** The Linear priority and the severity label are both written, so that nothing is lost: the
priority from the table of 0.5 (`critical` is `urgent`, `major` is `high`, `minor` is `medium`, `nit` is
`low`), and the label `<label_severity_critical>`, `<label_severity_major>`, `<label_severity_minor>` or
`<label_severity_nit>`. The label is the exact value.

**The body.** The first lines are the header lines of 1.1, in their order, then a blank line, then the text.
`found_by` is the guild member that found it.

**Step 1: look for it first** (3.5, item 3). A finding is already filed when an Issue of the project has the
same exact title, the label `<label_review_finding>` and the same `file` and `line`. Two findings with one
title in different places are both filed.

```bash
orca linear list-issues --team '<team>' --project '<project>' --label '<label_review_finding>' --limit 100 --json
```

Returns: the guild issues of the project with their identifier, title, state, labels and description
(unconfirmed). Read the header lines of the description (1.1). Page to the end (4.22).

**Step 2: create it.** It is not a sub-issue, so no roll-up counts it (3.7). The status is `<status_todo>`
(guild `open`, 0.5).

```bash
orca linear create --team '<team>' --project '<project>' --title '<title>' --body-file - --priority <priority> --label '<label_review_finding>' --label '<label_source_review>' --label '<label_severity_major>' --state '<status_todo>' --write-id <uuid> --json <<'BODY'
requirement: <REQ>
found_by: reviewer
file: src/session.ts
line: 42

<why it is wrong and how to see it>
BODY
```

Returns: the identifier of the new Issue (unconfirmed). **The identifier is the guild key `<ISSUE>`.** Use the
source label and the severity label of the row of the table.

**Step 3: link it to the requirement or the plan it is about.** Only the relation `related` is used: the
issue does not block the work and is not blocked by it, so `blocks` and `blocked-by` would turn it into a
dependency, and `duplicate-of` says it is the same issue as another. The helper script reads only `blocks`
and `blocked-by` as dependencies (1.8), so a `related` relation never holds a plan back.

```bash
orca linear relation add <ISSUE> --related <PLAN> --type related --json
```

Returns: the relation as saved (unconfirmed). The helper reads the plan, the requirement and the fix plan of
the issue from its header lines, not from this relation; the relation is for the people who read Linear.

**A lost response after the create:** see 3.5. The lookup key is the project, the exact title, the label and
the `file` and `line` lines.

**An issue filed on work that is already cancelled stays `open`.** The helper script lists it in
`issues_open_on_cancelled_work`, and the orchestrator closes it with a reason (4.12).

**Gap closed:** no issue table on Linear: the labels of the table above hold the source and the severity,
and the header lines hold the links.

### 4.12 Fix plans, closing and reopening an issue

The orchestrator makes every move of an issue. Each move is followed by a move comment on the issue (4.19).

#### A fix plan

A fix plan is a plan of the kind `fix` under a requirement of the issue's project. It runs without a new
approval.

0. **Read and check before anything is written** (3.6). The requirement and the project must not be
   `Canceled`; 4.25 asks the same only for a reopen, and a cancelled parent must never get a new live child.

   ```bash
   orca linear issue <REQ> --json
   ```

   Returns: the requirement with its status (unconfirmed).

   ```json
   get_project {"query": "<project>"}
   ```

   Returns: the status, the labels and the Guild record of the Project (unconfirmed, 4.2). **The check:** neither
   the requirement nor the project is `Canceled`. If one is, stop, write nothing, and report the row to
   reopen first (4.25).

1. **Create the plan** as in 4.8, with `<label_kind_fix>` in place of `<label_kind_build>`.
2. **Link the issue to it.** Rewrite the description of the issue with the header line `fix_plan: <FIXPLAN>`
   added in its place (1.1), and keep every other line. The header lines are the ones that were read, in their
   order (`requirement`, `plan`, `fix_plan`, `found_by`, `file` and `line`, as the issue has them), with
   `fix_plan` added. An issue of a review has them all:

   ```bash
   orca linear save-issue <ISSUE> --body-file - --json <<'BODY'
   requirement: <REQ>
   fix_plan: <FIXPLAN>
   found_by: reviewer
   file: src/session.ts
   line: 42

   <the text of the issue, unchanged>
   BODY
   ```

   Returns: the Issue as saved (unconfirmed). Read it back and compare the description (3.6).

   ```bash
   orca linear relation add <ISSUE> --related <FIXPLAN> --type related --json
   ```

   Returns: the relation as saved (unconfirmed).

3. **Move the issue to `<status_in_progress>`** and write the move comment `open -> in-progress`. First read
   the issue and check that it is `open` (`<status_todo>`): Kumiai refuses the move from any other status, and
   Linear does not.

   ```bash
   orca linear issue <ISSUE> --json
   ```

   Returns: the issue with its status (unconfirmed). **The check:** the status is `<status_todo>`. Another status
   is a stop and a report; nothing is written.

   ```bash
   orca linear status set <ISSUE> --to '<status_in_progress>' --json
   ```

   Returns: the issue with its new state (unconfirmed).

4. **When the fix plan is `<status_done>`, move the issue to `<status_done>`** and write the move comment
   `in-progress -> done`. First read the issue and check that it is `in-progress`, and that the fix plan is
   `<status_done>`:

   ```bash
   orca linear issue <ISSUE> --json
   ```

   Returns: the issue with its status (unconfirmed). **The check:** the status is `<status_in_progress>`. A
   `done` issue also needs a fix plan link or a reference (below), so a move to `<status_done>` without one is
   a stop and a report.

   ```bash
   orca linear status set <ISSUE> --to '<status_done>' --json
   ```

   Returns: the issue with its new state (unconfirmed).

A `done` issue needs a fix plan link (the `fix_plan` line) or a reference in the text of its move comment:
a commit, a pull request, a release, or `user approved` for a `requirement` issue. The reference goes after
the two status words:

```text
guild:move orchestrator 2026-12-10T10:40:00Z open -> done user approved
```

A `<status_canceled>` issue needs no reference.

#### Drop an issue with a reason, and take it back

**This is the one form of closing an issue,** and the cancel of 4.24 calls it for each issue. The reason is
1 to 500 characters (3.3): check it first, and refuse a blank or longer one.

1. **Write the `closed` comment first,** with the reason in its text.

   ```bash
   orca linear comment add <ISSUE> --body-file - --write-id <uuid> --json <<'BODY'
   guild:closed orchestrator <time> <reason>
   BODY
   ```

   Returns: the id of the comment (unconfirmed).

   ```text
   guild:closed orchestrator 2026-12-10T10:30:00Z duplicate of ABC-131
   ```

2. **Then set the status** and write the move comment `open -> wontfix`:

   ```bash
   orca linear status set <ISSUE> --to '<status_canceled>' --json
   ```

   Returns: the issue with its new state (unconfirmed). Read it back (3.6).

A closed issue never gets a fix plan. Only an issue that is `open` or `in-progress` is closed: a `done` or
a `wontfix` one is reported. Read the issue first, with the read of step 3 above, and check its status before
the `closed` comment is written.

**Reopen** an issue that is `done` or `wontfix`. First read its own project, its requirement and its plan: if
one of them is `Canceled`, stop and report the row to reopen first (4.25). Then write the `reopened` comment
and set the status:

```bash
orca linear comment add <ISSUE> --body-file - --write-id <uuid> --json <<'BODY'
guild:reopened orchestrator <time> open
BODY
```

Returns: the id of the comment (unconfirmed).

```text
guild:reopened orchestrator 2026-12-10T10:20:00Z open
```

```bash
orca linear status set <ISSUE> --to '<status_todo>' --json
```

Returns: the issue with its new state (unconfirmed). Write the move comment `wontfix -> open` or
`done -> open`. Reopening the work alone never reopens an issue that a cancel closed.

An `open` issue that waits on a fix: the helper lists it in `issues_without_fix` (not the `requirement`
ones).

#### A fix plan in a project that is already `Completed`

The claim of 4.9 refuses a plan while its project is `Completed`, so the orchestrator reopens the work first,
in these ordered writes (3.8 finishes a stop halfway). **Read the project first and check that it is
`Completed`** (3.6): the writes below are for that state only, and a project in another state is reported and
left alone. One exception: a project that is `In Progress`, still holds the review stamps and has a requirement that is
`<status_todo>` is a reopen that stopped after write 2, so a repeat resumes at write 3.

```json
get_project {"query": "<project>"}
```

Returns: the status, the labels and the Guild record of the Project (unconfirmed, 4.2). **The check:** the
status is `Completed` (or the half state above).

1. **Each fix plan's requirement goes back to `<status_todo>` first.** The requirement is moved before the
   project, so that a stop after this write cannot let the roll-up finish the project again (see the reason
   below).

   ```bash
   orca linear status set <REQ> --to '<status_todo>' --json
   ```

   Returns: the requirement with its new state (unconfirmed).

2. **The project goes back to `In Progress`.** Only the status is written here. `labels` holds the labels read
   by the check above, unchanged: no label is removed here (a project that waits for human review is never
   reopened here, below). Read the project first: when a repeat finds it already `In Progress`, skip this write.

   ```json
   save_project {"id": "<project>", "state": "In Progress", "labels": ["<labels read>"]}
   ```

   Returns: the Project as saved (unconfirmed). Read it back and check the status (3.6).

3. **Clear the stamps in the Guild record:** `reviewed_by`, `reviewed_at` and `documented_at` are cleared and
   `review_rounds` is kept, so the next review knows it is the second. This is the record write of 4.4 step
   (a), and it writes nothing else.

   ```json
   save_project {"id": "<project>", "description": "<description with the three stamps cleared>"}
   ```

   Returns: the Project as saved (unconfirmed). Read it back and check the cleared stamps (3.6).

4. **Write the move comments last:** `done -> open` on each requirement (above) and `done -> in-progress` on
   the project, with `save_comment` as in 4.3.

**Why this order.** The requirement goes first on purpose. (A stop after write 2 leaves an `In Progress` project that
still holds its stamps, with a `<status_todo>` requirement: the roll-up lists no move for it, and the helper reports
the breach `reviewed-before-done` (G4). A repeat resumes at write 3.) A stop after write 1 leaves a `Completed` project
that still holds its review stamps, with a requirement that is `<status_todo>` and an open fix plan. The roll-up
lists no move for it (a project with a requirement that is not done is never finished), and the helper reports
that half state as the breach `project-done-requirement-not-done` (G5). A repeat reads the project, the
requirements and the record (3.8) and writes only what is missing. The other order is unsafe: a stop after the
project moves to `In Progress` leaves an `In Progress` project whose requirements are all `Done`, and the next
roll-up finishes it again (`in-progress -> done`), with its stamps and an open fix plan. No roll-up is applied
between the writes, and a repeat finishes the reopen first. The move comments come last, because a comment is
not idempotent (3.5): a repeat reads the newest comment of its kind before it writes it again.

A project that waits for human review (4.14) is never reopened here: the owner's Send back is the owner's.
4.13 and 4.14 write the review and the documentation again after the fix round.

**Failures:** see 3.4. Each create names its lookup key (3.5): the fix plan by its requirement and exact
title.

### 4.13 Record the review

The orchestrator records the review once the reviewer's findings are filed as issues (4.11). The reviewer
writes nothing: it returns findings. `review_rounds` counts the reviews that finished. A second review, after
the fix plans ran (4.12), uses a different or fresh reviewer, never a builder, and records `review_rounds`
2. What is left after it goes to the user.

**Step 1: check the reviewer first, because Linear will not refuse.** The reviewer must have built no plan of
the project. Read the claim comments of every plan of the project (the validate read of 4.22 carries them; read
a plan with its comments when they are missing, as in 4.9) and look for a `claim` comment whose agent is the
reviewer name. **A hit is a stop and a report:** nothing is written. The helper script names the same fault
as the breach `reviewer-built-a-plan` on the next validate read (4.23, G7).

**Step 2: read the project** and check that it is `Completed` and has no `reviewed_at`. A project that the owner
sent back has no `reviewed_at` once the orchestrator has taken the Send back in (4.14, "Sent back"), and a fix
round has made it `Completed` again.

```json
get_project {"query": "<project>"}
```

Returns: the status and the Guild record (unconfirmed, 4.2).

**Step 3: write the record.** The record write of 4.4 step (a), with `reviewed_by`, `reviewed_at` and
`review_rounds` changed, and every other field and the project order kept byte for byte. `reviewed_by` and
`reviewed_at` are set together. The time is the clock of 3.2. `review_rounds` is the old value plus one.

```json
save_project {"id": "<project>", "description": "<description with reviewed_by, reviewed_at and review_rounds set>"}
```

Returns: the Project as saved. Read it back and check the record (3.6).

**Step 4: write the `reviewed` comment on the project.** Its text is the reviewer name and the round number.

```json
save_comment {"projectId": "<project>", "body": "guild:reviewed orchestrator <time> <reviewer> round <n>"}
```

Returns: the id of the comment (unconfirmed).

```text
guild:reviewed orchestrator 2026-12-10T09:15:00Z reviewer round 1
```

A stop between step 3 and step 4 is finished by 3.8: the record is read, and only the comment is written.
**Failures:** see 3.4.

### 4.14 Record the documentation

The librarian writes the Documents (4.16) and reports. The orchestrator then marks the project. Only the
orchestrator does it: never the librarian, a builder or a reviewer.

**The check first.** Read the project and its Documents. A project that was not reviewed cannot be documented:
the status must be `Completed`, the record must hold `reviewed_by` and `reviewed_at`, and `documented_at`
must be empty. (On the repeat of "Finished as `for-human-review`" below, the status is
`<status_project_in_review>` and `documented_at` is already set: that is the one continue state of that
recipe, and it is finished, not refused.) No Document at all means the documentation did not happen: do not write `documented_at`, and
report it.

```json
get_project {"query": "<project>"}
```

Returns: the status and the Guild record (unconfirmed, 4.2). The Documents of the project come from
`list_documents` (4.16).

**The librarian is skipped only under the rule of `check-in/references/board-kumiai.md`, § *Close the
documentation*,** and the rule is not copied here. On Linear the clock of a Document is its updated time
(the field is **unconfirmed, settled by PROJ-020**, as the `Returns:` line of `list_documents` in 4.22 says):
the librarian is skipped only when every Document of the project has an updated time at or after the
`reviewed_at` of the project. A project the owner sent back always gets its Documents refreshed.

**Which form depends on how the project is finished.** The check-in decides it (`board-linear.md`, § *Close the
documentation*: on Linear a project finishes into human review), and this recipe shows both.

#### Finished as `done`

1. **Write `documented_at`** in the record: the record write of 4.4 step (a), with the clock of 3.2, every
   other field kept byte for byte.

   ```json
   save_project {"id": "<project>", "description": "<description with documented_at set>"}
   ```

   Returns: the Project as saved. Read it back and check the record (3.6). The status stays `Completed`: the
   roll-up put it there (3.7). If it is not `Completed`, run the roll-up first and never write `Completed`
   by hand here.

2. **Write the `documented` comment.** Its text is the titles of the Documents written. No status moved, so
   there is no move comment.

   ```json
   save_comment {"projectId": "<project>", "body": "guild:documented orchestrator <time> <titles>"}
   ```

   Returns: the id of the comment (unconfirmed).

   ```text
   guild:documented orchestrator 2026-12-10T10:02:30Z [technical][auth, sessions] Session store
   ```

   Then run the roll-up (3.7): a documented project may close its goal (4.26).

#### Finished as `for-human-review`

One ordered recipe: one project write, then the comments. The project waits for its owner after it. **The
status and the record are one write.** Reason: a project that is `Completed` and has `documented_at` makes its
goal complete, and the roll-up of the next session would list the close move of the goal (3.7, 4.26). A
project in `<status_project_in_review>` with no `documented_at` is unsound (the helper names it
`for-human-review-unsound`, G5). One call that sets both leaves neither half state.

**The Project status `<status_project_in_review>` exists in the sandbox workspace (seen on 2026-12-10).** Its
default name is `In Review` (type `started`). No tool reads the Project statuses of the workspace, so the setup
check cannot see whether it exists (0.6). The write below is the first proof in any other workspace. The sandbox
run moved a Project to it and back to `In Progress` with `save_project {state}` alone; the one call that sets
the status and the description together was not tried.

1. **Write the status and the record together.** The status is `<status_project_in_review>` (0.5). The
   description is the record write of 4.4 step (a): `documented_at` set, and `pull_request_url` only when it
   is known (the address rule below), every other field kept byte for byte. The time is the clock of 3.2. No
   label is sent and none is changed: `labels` is left out.

   ```json
   save_project {"id": "<project>", "state": "<status_project_in_review>", "description": "<description with documented_at set>"}
   ```

   Returns: the Project as saved, with its status and description (unconfirmed). Read it back and check both:
   the status is `<status_project_in_review>` and the record holds `documented_at` (3.6).

   **When this write is refused, or the status is unknown, stop.** Write nothing else. The tool's own refusal is
   the text of 0.4 (`Could not find project status ...`); do not pass it on. Say this message, word
   for word. It is the message of 0.6, step g, with the configured name in place of `In Review`:

   ```text
   The workspace has no Project status named 'In Review'. Add it in Linear: Settings, Projects, Project statuses, add 'In Review' in the In Progress group. Then run again.
   ```

   Never write another status in its place, and never use a label instead.

2. **Write the `documented` comment** (as above) **and the move comment.** The words of a move comment are
   guild words (4.19), so the status `<status_project_in_review>` is written `for-human-review` here:

   ```text
   guild:move orchestrator 2026-12-10T10:03:00Z done -> for-human-review
   ```

   ```json
   save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> done -> for-human-review"}
   ```

   Returns: the id of the comment (unconfirmed).

**A stop after write 1.** Nothing is half written: the status and the record landed in one call. The project
reads `<status_project_in_review>` with `documented_at` set, and the `documented` comment, the move comment or
both are missing. **This is the one continue state of this recipe.** A repeat reads the project and its
comments (3.8, 3.5 item 6), makes no second project write, and writes only the comment that is missing. If the
answer of the project write was lost, read the project first: when it already reads `<status_project_in_review>`
with `documented_at` set, go on to the comments.

**A lost move comment, found at recovery before any Send back is looked for.** A project that is
`<status_project_in_review>` (a row of `projects_for_human_review`) and whose newest `move` comment is not the
`done -> for-human-review` one lost only its comments. The orchestrator writes the missing
`done -> for-human-review` move comment, and the `documented` comment when that is missing too, and nothing
else. It reads the comments first and never writes one twice (3.5). **This check runs at recovery (Step 1.3)
before the Send backs are looked for,** because a lost move comment hides a later Send back: the helper reads
the newest `move` comment (`is_sent_back`, 1.8), and without the move into review it cannot match a Send back.
No script changes: this recovery rule is the fix.

**The address rule, written once.** `pull_request_url` is sent only when the owner gave an address that
passes every part of this rule, and the same rule is the one of `check-in/references/board-kumiai.md`:

- it is an `https` address with a host;
- it has no space and no control character anywhere, and no `@` in the host;
- it is at most 500 characters.

An address that fails any part is left out, and the report says "the pull request address was not used" and
why. The field is never sent empty to clear it, and the guild never builds, guesses or opens an address.

**A project that waits for human review** (the Project status `<status_project_in_review>`) **is frozen. The
guild never moves it, and nothing is written under it.** No recipe of this section moves it, adds a
requirement or a plan to it, claims or finishes a plan of it, or sends the owner's Mark done or Send back.
The recipes only read it. The roll-up never moves it (3.7). It counts as not done: what depends on it stays
blocked, and its goal does not close. The owner has two ways out, both in Linear:

- **Mark done:** the owner sets the Project to `Completed`. The guild writes nothing for it. The roll-up
  then reads a done and documented project, and its goal may close (3.7, 4.26).
- **Send back:** the owner sets the Project to `In Progress` and writes a Project comment that starts with
  `Send back:` and gives the reason. The guild then takes it in (below).

#### Sent back (the owner's Send back)

**What it means.** The owner of a project that waits for human review can **Send back** the project: the
project goes back to `In Progress` to be fixed, and the review and the documentation are to be done again.
On Kumiai it is one call, `update_project` with the status `in-progress` and a reason of 1 to 500 characters:
the board clears `reviewed_by`, `reviewed_at` and `documented_at`, keeps the approval and `review_rounds`, and
one `sent-back` event keeps the reason (`kumiai.md` 3.5). Linear has no such call and the comment grammar of
1.6 has no `sent-back` kind, so on Linear it is done in two parts. **The guild never makes the Send back
itself:** it only reads it and takes it in.

1. **The owner's part, in Linear.** The owner sets the project to `In Progress` and writes a Project comment
   that starts with `Send back:` and gives the reason. That comment is a plain comment, not a guild comment,
   and the grammar of 1.6 is not changed. Nothing else changes: the record and the guild comments are as
   4.14 left them.
2. **The helper reads it.** The helper lists the project in `projects_sent_back` (1.8) while all three hold:
   the status is `In Progress` (a project in `<status_project_in_review>` is in `projects_for_human_review`,
   never here), the record still holds `reviewed_by` and `reviewed_at`, and its newest `move` comment is the
   move into `for-human-review` (the one written above). The `reason` of the row is the text after `Send
   back:` of the newest such comment written after that move, and it is empty when there is none. The helper
   sees this only when its input holds the Project comments (4.22). While the project is in the list, the
   roll-up never moves it, and G4 does not count its review stamps as a breach.
3. **The orchestrator takes it in**, in the check-in or the shift that finds it in the list, and only then.
   This is what the Kumiai board does inside the call, but on Linear it is **one write at once and three
   writes later.** First read the project (`get_project`, 4.2) and its comments, and check that it is still in
   that state. The reason is the `reason` of the row, **from a `Send back:` comment of a member of the team
   or of the signed-in user.** The helper does not read the author, so the skill applies this rule: a
   `Send back:` comment from any other author is reported as "not from the owner" and is not used. When no
   accepted comment is left, do not make a reason up and do not stop: the project is still taken in, with
   the reason "no reason written". The check-in tells the user, and a shift takes it in the same way and
   lists it for the owner.

   **Write 1 is made at once.** The take-in never makes the fix plan: the strategist makes it later, in the
   fix round. Writes 2 to 4 are made only when a fix plan exists and `review_rounds` is below 2.

   1. **File the issue from the reason** (4.11, source `user`, `found_by` `user`). Look for it first, by its
      exact title (3.5, item 3), so that a repeat never files it twice.

   The three writes that wait for the fix plan, in this order:

   2. **Reset the requirement of each fix plan.** A plan made under a requirement that is `<status_done>` is
      checked as 4.12 says: read the requirement, and when it is `<status_done>`, set it back to
      `<status_todo>` and write its `done -> open` move comment (4.12, "A fix plan in a project that is
      already `Completed`", the write of the requirement). Without this, the roll-up would list the project `in-progress ->
      done` again once the stamps are cleared, because its requirement is done.
   3. **Write the move comment** on the project, with the reason after the move, as `sent back by owner:`
      and the reason (1.6, a reason of 1 to 500 characters; no new kind is written):

      ```text
      guild:move orchestrator 2026-12-10T11:00:00Z for-human-review -> in-progress sent back by owner: the login page needs a change
      ```

      ```json
      save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> for-human-review -> in-progress sent back by owner: <reason>"}
      ```

      Returns: the id of the comment (unconfirmed).

   4. **Write the record** (the record write of 4.4 step (a)), with `reviewed_by`, `reviewed_at` and
      `documented_at` cleared, and `review_rounds` and the approval kept byte for byte.

   **The fix plan and the cap.** The project stays in `projects_sent_back` until write 4, so no roll-up moves
   it in between. With `review_rounds` 0 or 1 the strategist makes the fix plan, and then writes 2 to 4
   follow. With `review_rounds` 2 there is no fix round and no third review, so writes 2 to 4 are **not
   made**: clearing the stamps with no live fix plan would let the roll-up complete the project and its
   goal. The orchestrator then lists the project, its open issues and the reason for the owner, and never
   closes an issue to get past the cap.

   **Why this order.** Until write 3, the newest `move` comment is the move into review and the stamps are
   held, so the project stays in `projects_sent_back` and the roll-up leaves it alone. Writes 1 and 2 are made
   while it is still listed, so a stop in them is found again by the next session, and a repeat finds the
   issue and files nothing twice. The requirement is reset before write 3, so that the roll-up never sees a
   project with every requirement done and no live plan. The move comment comes before the record, because
   the record is the write that takes the project out of the list: if it were cleared first, the project
   would leave the list while the move comment was still unwritten, and no later session would find it.

   After write 4 the project is an ordinary `In Progress` project with no review stamps and a live fix plan:
   the helper no longer lists it as sent back. The roll-up puts it `Completed` again when the fix plans are
   done, and then the review (4.13) and the documentation (4.14) are written again, with the Documents
   refreshed, because the clock of every Document is older than the new `reviewed_at`.

A stop between write 3 and write 4 leaves an `In Progress` project that still holds its review stamps, with
its newest `move` out of review: the helper reports the breach `reviewed-before-done` (G4), which names the
half state, and a repeat reads the project (3.8) and writes only the record. A project that is **not** `In
Progress`, in particular one still in `<status_project_in_review>`, is never taken in.

**Failures:** see 3.4.

### 4.15 Tools the plugin no longer uses

Not applicable on Linear: the Kumiai tools the plugin no longer uses have no Linear form.

### 4.16 Doc write

The librarian writes the library. A library doc is a Linear **Document** attached to the Linear Project it
documents (1.1). **Documents are MCP only:** orca has no Document command (0.3). The Document has no labels, no
kind, no keywords and no status of its own, so the recipe puts each of them in a place that the helper script
reads (1.7, 1.8).

**Where each part of a doc lives.**

| Part | Place | Read by |
|---|---|---|
| kind and keywords | the title prefix `[kind][keyword, keyword] Title` (1.7) | the helper, with the title expression of 1.7 |
| status | the first line of the text, `Status: current` | the session, which passes it in the input field `status` (1.8) |
| author | the second line of the text, `Author: <agent>` | the session, which passes it in `author` |
| links to other docs | the section `## Links` of the text (4.17) | the helper, by the addresses in the text |
| supersede | the line `Supersedes:` or `Superseded by:` (1.7) | the helper |

**The status place, chosen once.** The foundation fixed no place for a doc status, and a Linear Document has none.
So a new Document starts with the line `Status: current` (or `Status: draft`), and the session passes that word in
the input field `status`, as it passes the header lines of a plan (1.1). A Document with no such line reads as
`current`, which is also the helper's default. **The word `superseded` is never passed as the status:** the
helper reads it from the `Superseded by:` line (4.18). The word `rejected` is set only by the owner. The header
lines come first, then a blank line, then the body:

```text
Status: current
Author: librarian

How sessions are stored: one row per sign-in, in the database, with an expiry time.
```

**The title, from the grammar of 1.7, never built by guess.** Build `[kind][keyword, keyword] Title`, and check it
against the expression of 1.7 before the write. **A title that the grammar refuses is never written,** and the
fix is to the keyword or the kind: a keyword is lowercase letters, digits and hyphens only, there is at least
one, and the kind is one of the six. A title that is too long for the tool is shortened after the prefix, never in
the prefix.

```text
[technical][auth, sessions] Session store
```

**Reuse the keywords already in use.** Read the Documents of the project and of the team, split each title with the
expression of 1.7, count the keywords, and reuse a word before you make a new one (paged, 4.22):

```json
list_documents {"project": "<project>"}
```

Returns: the Documents of the Project with their id, title, address and text (unconfirmed).

```json
list_documents {}
```

Returns: every Document of the workspace, paged (4.22), to count the keywords of the other projects too
(unconfirmed).

**Step 1: look for the Document first, always.** Take the Documents of the Project (the read above) and compare
the exact title (3.5, item 5). **Two Documents with the same title: stop and report, and never pick one.**

**Step 2: find the Project.** The Document is attached to the Linear Project of the guild project it documents.
**If no Project fits, stop and report.** Never attach a Document to the team or to a wrong Project. The overview
text of a Project belongs to the Guild record (1.5), so it is never used for a doc.

**Step 3: write it.** With no Document of that title, create one. With one, update it by id (a patch for a long
text) and keep the lines you do not change.

```json
save_document {"title": "<title>", "content": "<Status line, Author line, blank line, body>", "project": "<project>"}
```

Returns: the id and the address of the Document, with its title and text (unconfirmed). Read the address off
this answer: other Documents name it (4.17).

```json
save_document {"id": "<doc>", "content": "<the new text>"}
```

Returns: the Document as saved (unconfirmed). Read it back and check the title and the first two lines (3.6).

**A rewrite keeps no revision copy of its own.** Linear is expected to keep the earlier text as the history of the Document
(**unconfirmed, settled by PROJ-020**). A
change of the title goes with a pass over the `## Links` lines of the Documents that name it (4.17): the address
is read back after the write, and the lines are rewritten if it changed.

**The librarian only writes Documents.** It never moves a status and never sets `documented_at`: the
orchestrator does that after the review, once the Documents exist (4.14). A Document written before the review is
the helper's breach `doc-before-review` (G10).

**A lost response after the create:** see 3.5. The lookup key is the exact title under the Project, which is the
read of step 1.

**Failures:** see 3.4.

**Gap closed:** no doc kinds and no tags on a Linear Document: the kind and the keywords are the title prefix of
1.7, and the helper script reads them.

### 4.17 Links between docs

A link between two library docs is a **line in the text** of the Document, in one section called `## Links`. It is
the only kind of link of the library: a Document never links to a plan or an issue here. The helper finds a link
by the Linear address of another Document in the text (1.8), so the address is what counts, and the title is
there for people.

**The line.** One line for each link: the relation, a colon, the address of the other Document, and its title in
brackets. The relation is `relates-to`, `refines`, `depends-on` or `contradicts`. **`supersedes` is not written
here:** a supersede is the mark of 1.7, and 4.18 writes it.

```text
## Links

refines: https://linear.app/example/document/session-store-0001 (Session store)
relates-to: https://linear.app/example/document/auth-overview-0003 (Auth overview)
```

The line form is `^(relates-to|refines|depends-on|contradicts): (https://\S+)(?: \((.*)\))?$`, one line each. The helper reads only the address in it.

**Which Documents get the line.** A symmetric relation (`relates-to`, `contradicts`) is written on both Documents.
A directed one (`refines`, `depends-on`) is written on the source only. Write the source first, then the other,
and read each back (3.6). A line that is already in the text is not written again, which makes a repeat harmless.
A stop between the two writes is finished by 3.8: read both texts, and write the line that is missing.

**Add a link.** Read the Document, add the line under `## Links` (make the section at the end when it is missing),
and write it back with the lines above it unchanged:

```json
get_document {"id": "<doc>"}
```

Returns: the title and the text of the Document (unconfirmed).

```json
save_document {"id": "<doc>", "content": "<the text with the new line under ## Links>"}
```

Returns: the Document as saved (unconfirmed).

**Remove a link** the same way: write the text back without the line. Nothing else changes.

**Finding what to link to.** The reads below only find. The caller loops and **caps the loop**: no traversal, and one
hop is the limit.

- **Orphans.** A Document of a project with no `## Links` line and that no other Document names. The helper counts
  it: the row of `rows.docs` with `link_count` 0 (1.8, 4.22).
- **Neighbours.** The `## Links` lines of the Document, and every Document whose text holds its address.
  Read the texts of the Documents of the project and search them for the address.
- **Related.** The Documents that share a keyword in their titles, by the grammar of 1.7. The reads are the
  Documents of the project and a search:

  ```json
  list_documents {"query": "<keyword>"}
  ```

  Returns: the Documents whose title or text holds the word (unconfirmed). Count the keywords shared with the
  Document in hand, with the expression of 1.7, and offer the highest.

**Failures:** see 3.4.

**Gap closed:** no doc graph on Linear: the links are the `## Links` lines and the supersede marks in the text,
and the helper counts them.

### 4.18 Supersede a doc

A Document that is replaced by a newer one is **superseded**, never deleted. The old Document stays. **The
librarian writes both Documents** (the new one and the superseded mark on the old one), and the orchestrator
writes nothing for a supersede. A Document has no status move on Linear, so the supersede is two writes in
text, in this order. The mark is the one of 1.7.

1. **The new Document carries `Supersedes:`** with the address of the old one, on a line of its own. The new
   Document is written first (4.16), or, when the librarian already wrote it, only this line is added:

   ```text
   Supersedes: https://linear.app/example/document/session-store-0001
   ```

   ```json
   save_document {"id": "<new-doc>", "content": "<the new text with the Supersedes line>"}
   ```

   Returns: the Document as saved (unconfirmed). Read it back and check the line (3.6).
2. **The old Document carries `Superseded by:`** with the address of the new one, and its status line changes to
   `Status: superseded`. The helper reads the status of the old Document from the `Superseded by:` line, so the
   session never passes `superseded` as a status (4.16).

   ```text
   Status: superseded
   Author: librarian

   Superseded by: https://linear.app/example/document/session-store-v2-0002
   ```

   ```json
   save_document {"id": "<old-doc>", "content": "<the old text with the new status line and the Superseded by line>"}
   ```

   Returns: the Document as saved (unconfirmed). Read it back and check both lines.

**No comment on the old Document.** It is not known whether the comment tool takes a Document (0.3 lists only an
Initiative and a Project), so the supersede is a line in the text only. If the sandbox project (PROJ-020) finds
that it does, a short comment may be added. **That is a gap for the owner and it is not closed here.**

**A stop between the two writes.** The new Document then claims the old one while the old one is still live. The
helper reports it as the breach `superseded-doc-still-live` (G10). It is finished by 3.8: read both texts and write
the missing old-side line. The other half-state, a `Superseded by:` line whose partner does not claim it, is the
breach `superseded-without-edge`, and is finished by writing the `Supersedes:` line of the new Document.

**Failures:** see 3.4. A lost response: the lookup key is the exact title under the Project (3.5).

### 4.19 Move comments (the event feed)

Kumiai writes an event for every move. Linear has no event feed (1.4), so **every status move that the
orchestrator makes or applies gets one short `move` comment on the row that moved.** The text is the guild
word it came from, ` -> `, the guild word it went to, and an optional reason (1.6). The time is the clock of
3.2.

**What gets one:** every move the orchestrator makes or applies, the roll-up moves (3.7) and the cancels
(4.24) included. **What does not:** a builder's claim, log and finish, which have their own kinds (4.9).

On a plan, a requirement or a finding, the comment is written with orca:

```bash
orca linear comment add <REQ> --body-file - --write-id <uuid> --json <<'BODY'
guild:move orchestrator <time> <from> -> <to>
BODY
```

Returns: the id and the created time of the comment (unconfirmed).

On a Linear Project it is written with MCP and `projectId`, and on an Initiative with `initiativeId`:

```json
save_comment {"projectId": "<project>", "body": "guild:move orchestrator <time> <from> -> <to>"}
```

Returns: the id and the created time of the comment (unconfirmed).

```text
guild:move orchestrator 2026-12-10T09:41:00Z in-progress -> done
guild:move orchestrator 2026-12-10T09:42:00Z open -> wontfix duplicate of ABC-131
```

**A lost response, or a repeat.** A comment write is not idempotent. Before a second comment is written, read
the comments of the row and look for the newest `move` comment with the same text (3.5, item 6). If it is
there, the move was recorded: do not write it again. `--write-id` is sent as 3.5 says.

**How "recent activity" is built.** It is the move comments of the rows plus Linear's updated time of each
row, newest first (the helper's `recent_changes`, 1.8). It is **not a full history:** nothing checks who made
a move, and a status that a person moved by hand in Linear has no move comment, so it shows only by its
updated time. Section 5 lists this among the known limits.

**Gap closed:** no event feed on Linear: a short `move` comment on the row that moved, and the updated time of
the row, are the feed.

### 4.20 Last check-in

Kumiai keeps the last check-in in `guild_state`. On Linear it is a comment on an Initiative, and **nothing is
kept in `.guild/` for it: the facts of 4.20 and 4.21 live only in Linear comments.** Read it at the start,
write it last.

**Which Initiative holds the fact.** One rule, which gives the same answer on every run and works with one
goal, with several goals and with none:

- **Write** on the Initiative of the goal the session worked on. When the session worked on several goals,
  it is the goal with the highest guild priority (the lowest number), and then the first exact title in
  alphabetical order. When it worked on none, it is the first live goal of the helper's `goal_progress`.
  **With no Initiative at all there is no last check-in, and nothing is written until a goal exists.**
- **Read** the newest matching comment over all the Initiatives of the guild. The cost is one comment read for
  each Initiative, paged to the end.
- **A goal that is a label** (1.2, the fallback) has no Initiative. Its facts are comments on the first
  Linear Project of the goal, written and read with `projectId`.

**Per person.** Two people on one Initiative never read each other's mark. The comment has two names: the
agent in the line (`orchestrator`, 3.2) and the Linear author, which is the person signed in. **A fact is
read only when its kind matches, its agent is `orchestrator` and its author is the signed-in user.** No orca
command tells who is signed in (`team members` lists the team, not the person), so this one read is MCP:

```json
get_user {"query": "me"}
```

Returns: the id and the name of the signed-in user (unconfirmed). If it cannot be told, **stop and ask the
user, and never guess.**

**The newest one.** Take the comments of the Initiative, keep the guild comments of the kind that match the
person, apply the rule of 1.6 ("Which comment is newest": the Linear created time, then the comment id),
page to the end, and take the newest by that rule (the list answers newest first, so it is the first match, not the last
element, 1.6). A decision made on the first page is never trusted.

```json
list_initiatives {}
```

Returns: the Initiatives with their id and exact title, and a cursor when more follow (unconfirmed).

```json
list_comments {"initiativeId": "<initiative>", "orderBy": "createdAt", "cursor": "<cursor>"}
```

Returns: the comments of the Initiative with their `id`, `createdAt`, `body` and `author`, newest first, and `hasNextPage` with a
`cursor` (seen on 2026-12-10: the tool takes an Initiative). Page until `hasNextPage` is false.

**The mark.** Its value is the time of its line. **A missing comment, a comment with no ISO time, and a time
later than now all mean "no last check-in": read everything.** Compare with the clock of 3.2. A mark later
than now is reported to the user, and it is not written over without the user's word.

**Write the mark last,** once the summary has been reported, and record nothing after it. The text holds the
facts of the check-in.

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:fact:last-checkin orchestrator <time> <facts>"}
```

Returns: the id and the created time of the comment (unconfirmed).

```text
guild:fact:last-checkin orchestrator 2026-12-10T08:00:00Z plans done 4, issues open 2
```

The session passes the time of the mark to the helper script as `last_checkin` (1.8).

**A lost response:** read the newest matching comment first (3.5, item 6), and write a second one only when it
is not there. **Edge cases.** Two check-ins in the same second: the rule of 1.6 decides, and both lines are
kept. Comments a person deleted: the fact is gone, and the read treats it as no last check-in.

### 4.21 Shift records

A shift is the orchestrator's unattended run. Kumiai keeps its events. On Linear the shift writes two facts as
comments on an Initiative, with the kinds of 1.6: `fact:shift-start` and `fact:shift-end`. The Initiative,
the per-person rule, the newest rule and the cost are those of 4.20. **Nothing is kept in `.guild/`.**

**The shift id** is `SHIFT-` and the compact UTC time of the start, for example `SHIFT-20261210T220000Z`: the
time has no colons, so the same id is valid in the shift branch `guild/shift-20261210T220000Z`, and it is the
form the local and Kumiai backends use. Each of the two lines carries it, as the first words of its text:
`shift <id>`. The time stamp of the comment itself (`<time>`) keeps its ISO form (1.6).

**Start.** Before it, run the open-shift test below. **A shift is open when a start record has no end record
of the same shift id.** Read every `fact:shift-start` and `fact:shift-end` comment that matches the person
(4.20), over the Initiatives, paged to the end, and pair them by the id after `shift `. **Never start a
second shift while one is open.** Report the open one.

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:fact:shift-start orchestrator <time> shift <id> initiative \"<title>\" max_projects <n> max_minutes <n> branch guild/shift-<compact time>"}
```

Returns: the id and the created time of the comment (unconfirmed).

The text after the shift id has four fields, in this order: `initiative` and the exact title of the Initiative in
double quotes, `max_projects` and `max_minutes` (whole numbers, the budget of the shift), and `branch` and the
shift branch. They are the fields that `board-linear.md` and the shift skill write. The branch is `guild/shift-`
and the compact time of the id, so the same time is in both.

```text
guild:fact:shift-start orchestrator 2026-12-10T22:00:00Z shift SHIFT-20261210T220000Z initiative "Session store" max_projects 3 max_minutes 120 branch guild/shift-20261210T220000Z
```

**A resumed shift reads its budget from these fields** of the start record of the open shift: `max_projects`
and `max_minutes`. It never asks for the budget again.

**Resume.** The foundation has no kind for a shift that resumes (3.1). **A resumed shift writes no comment of
its own:** it continues under the id of the open shift and carries that id on its end line. This is a gap for
the owner, and it is not closed here.

**End.** The text is the shift id and the stop reason.

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:fact:shift-end orchestrator <time> shift <id> stop reason: <reason>"}
```

Returns: the id and the created time of the comment (unconfirmed).

```text
guild:fact:shift-end orchestrator 2026-12-11T01:30:00Z shift SHIFT-20261210T220000Z stop reason: every approved project is done
```

**The stall counter** (**unconfirmed**: no real run has used it yet, settled by PROJ-020). A shift that stops
making progress counts its stalls. The one allowed form is a `log` comment on the Initiative, written by the
orchestrator:

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:log orchestrator <time> shift <id> stall <n>"}
```

Returns: the id and the created time of the comment (unconfirmed).

```text
guild:log orchestrator 2026-12-10T22:40:00Z shift SHIFT-20261210T220000Z stall 2
```

`<n>` is the count after this stall. **It is read** as the newest `log` comment of the Initiative whose text
starts with `shift <id> stall`, for the id of the open shift; no such comment means the count is 0. A stall
count is written as a new comment each time and never edited. **This is the one addition to the comment use of
1.6:** that table lists `log` for a plan sub-issue, and 1.6 is not edited. The helper script reads the comment
without a breach, because it parses the kind and not the row it sits on.

**A lost response, or a repeat:** read the newest matching comment of the Initiative before a second one is
written (3.5, item 6). A comment write is not idempotent, so a start that is already there is not written
again. The same holds for a stall count: read the newest one first.

### 4.22 Daily reads

The daily reads **never write.** Kumiai answers each daily question with a view. On Linear the session reads the
live rows, puts them in one JSON document, and the helper script (1.8) prints the lists. **The skill reads the
list and never works a rule out by itself.** A brief or a dashboard that only reads can use the same reads as
they are.

**The questions and their answers.** Every question of the Kumiai recipe has a row. The names in the second
column are the output sections of the helper (1.8), spelled as the script prints them.

| Question | Answer |
|---|---|
| the numbers | `brief.facts` (the counts, with `generated_at`, `last_checkin` and `work_cancelled`) |
| goals with no project | `goals_without_projects` |
| drafts that wait for a requirement or a plan | `projects_without_requirements`, `requirements_without_plans`, `plans_without_capabilities` |
| drafts ready to propose | `projects_to_propose` |
| waiting for the user | `projects_proposed` |
| what to build now | `projects_ready`, then `plans_ready` |
| waiting, running, stuck | `plans_blocked`, `plans_running`, `plans_stuck` |
| to review, to document | `projects_to_review`, `projects_to_document` |
| waiting for human review | `projects_for_human_review` (oldest first; a Project is read as waiting from its Project status `<status_project_in_review>` alone, with no label and no comment), `projects_sent_back` (needs the Project comments of a candidate Send back, "The daily read and the validate read" below), and the fact `projects_for_human_review` of `brief.facts` |
| goals that look complete | `goals_complete` (a row with `auto_close` false is left to a person) |
| standing goals | the rows of `rows.goals` with `auto_close` false |
| progress | `goal_progress`, `project_progress`, `requirement_progress` (their totals leave cancelled work out; the count of cancelled work is the fact `work_cancelled`) |
| cancelled work and why | the rows of `rows` with status `cancelled`, then the newest `cancelled` comment of each (a direct read, below; the validate read has them already) |
| open issues | `open_issues`, `issues_without_fix`, `issues_open_on_cancelled_work` |
| what moved since the last check-in | `recent_changes` (and `recent_changes_truncated`), with the fact `changes_since_checkin` |
| the library | `docs_current` |
| search goals and projects | no combined search: the two reads of "Search" below |
| search docs | the Document read of "Search" below |
| one row | the direct read of "One row" below, or the row in `rows` |
| the breaches | `breaches`, `ok` and `not_checked` (4.23), from the validate read only |

**Only the guild's rows, never a row of another team.** The helper reports a breach for every row it is given, so
a row that is not the guild's must never reach it (1.1: the guild reads and writes only the configured team, and
a Project of another team, for example another team of the workspace, is never touched). The session keeps a row only by the
rules below. **A row that is not kept is never passed to the helper, never written and never reported.**

- **Initiatives.** `list_initiatives` has no team filter (seen on 2026-12-10: an Initiative belongs to the workspace),
  so every Initiative is read, paged to the end. Keep an Initiative only when its description holds the goal
  record of 1.2 (the fence `guild-goal-record`). Drop every other one before the helper runs. In the label
  fallback of 1.2 there is no Initiative to keep: the goal is a project label, and its markers are lines of the
  Document of 1.2 (untested).
- **Projects.** Read the Projects of each kept Initiative (`list_projects` with the Initiative as its filter),
  and, in the label fallback of 1.2, the Projects of the configured team (`list_projects` with the team as its
  filter). The two filter arguments are `initiative` and `team` (seen on 2026-12-10). Keep a Project only when its description ends
  with a Guild record (1.5). A Project that has none is not a guild project, whatever its team.
- **Issues.** One chained read for each kept Project, `--project` with the Project name, and never a read of the
  whole team. A `Completed` Project is kept too, because the roll-up and the review lists need its rows. Every
  requirement, plan and guild issue is in the Linear Project of its guild project (1.1), so no guild row is
  missed, and an ordinary issue of the team that is in no kept Project is never read.
- **Documents.** Keep a Document when its Project is a kept Project (its title is then checked by the helper,
  and a title that does not read by the grammar of 1.7 is a library breach that is reported). Keep a Document
  that has no Project only when its title reads by the grammar of 1.7. Drop a Document of any other Project.
- **What moved since the last check-in** is scoped the same way: the read below runs for each kept Project, and
  any row it returns that is not in a kept Project is dropped.

**The daily read and the validate read.** There are two reads, and the second holds the first.

- **The daily read** is the rows above, with the comments and relations of every plan that is not `Done` and
  not `Canceled`, **the comments of every candidate Send back** (a kept Project that is `In Progress` and whose
  record has a `reviewed_at`, below), and the descriptions that are missing. It answers every question of the
  table except the last one. **On a daily read the session never reports `breaches` or `ok`,** because the comments they depend
  on were not read.
- **The validate read** is the daily read plus the comments that the checks of `${CLAUDE_PLUGIN_ROOT}/docs/expectations.md` need: the
  comments of every `Done` plan (the `claim`, `log` and `finish` lines: the plan checks C3.a, and the reviewer
  rule G7), the comments of every cancelled row (the `cancelled` comment: G9), and the comments of every kept
  Project (`reviewed`, `documented`, `approved` and the move comments; the daily read already has those of a
  candidate Send back). The breaches of 4.23 are read from the
  output of the validate read only. The validate read is run before a review is recorded (4.13), after the
  last move of a shift, and when the owner asks for the breaches.

| Input key | The call | The key of each row it fills |
|---|---|---|
| `initiatives` | `list_initiatives` (paged), `get_initiative` for a kept Initiative whose list row has no description | `id` is the exact title, `status`, `description`, `url`, times |
| `projects` | `list_projects` (paged) for each kept Initiative, and `get_project` for a Project whose list row has no description; `list_comments` for a candidate Send back (below) | `id` is the identifier the tools show, `status` (the Project status as Linear shows it: `<status_project_in_review>` reads as human review, 1.8), `labels`, `description` (the Guild record), `initiative`, and `comments` for a candidate Send back |
| `issues` | `orca linear list-issues` (paged) for each kept Project, then the reads of "Plans, cheapest first" | `id` is the identifier, `status`, `labels`, `parent`, `project`, `description`, `relations`, `comments` |
| `documents` | `list_documents` (paged), and `get_document` for a Document whose list row has no text | `id`, `title`, `content`, `url`, `project`, `status`, times |

Every answer is turned into snake_case keys (`createdAt` becomes `created_at`). **No answer shape of `orca linear`
could be read** (Orca had no Linear connected), so each "Returns" line of an orca call below is unconfirmed. The
MCP answers of 0.3 were read for real on 2026-12-10.

**Paging, shown once.** A read that stopped at the first page is not the whole answer: the loop runs until there
is no next page, and "none" is never decided from the first page (3.4). For orca the page ends when the answer
has no cursor, and for MCP when `hasNextPage` is false:

```bash
orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json
```

Returns: a page of the issues of one Project and a cursor when more follow (unconfirmed). Repeat with the cursor
until none:

```bash
orca linear list-issues --team '<team>' --project '<project>' --limit 100 --cursor <cursor> --json
```

Returns: the next page (unconfirmed). One cursor is bound to one orca workspace, so a cursor is never reused on
another (0.3). An MCP list is paged the same way:

```json
list_initiatives {"cursor": "<cursor>"}
```

Returns: the next page of Initiatives, with `hasNextPage` and a cursor (unconfirmed).

**The lists that fill the rest of the input.**

```json
list_projects {"initiative": "<initiative>", "cursor": "<cursor>"}
```

Returns: the Projects of one kept Initiative, with their key (`id`), name, status, labels, description and Initiative
(seen on 2026-12-10, at most 50 rows a page). An answer with no description, or whose description does not end with the
record, is read again for that Project with `get_project` (4.2): whether a list row cuts the description was not tried. In the label fallback of 1.2 the Projects of the team are read
with the team as the filter instead:

```json
list_projects {"team": "<team>", "cursor": "<cursor>"}
```

Returns: the Projects of the configured team (the `team` argument was seen on 2026-12-10). Keep
only the ones that have a Guild record.

```json
list_documents {"cursor": "<cursor>"}
```

Returns: the Documents with their id, title, address, Project and updated time (unconfirmed; the updated time is
the clock of a Document in 4.14). The text of a Document, which the helper needs for supersede marks and links
(1.7), comes from `get_document` for each kept one:

```json
get_document {"id": "<doc>"}
```

Returns: the title and the text of the Document (unconfirmed).

**The Guild record is cut in one place.** The description of a Project, from `list_projects` or `get_project`,
goes to the helper whole, in the field `description`. The helper cuts the record from it with the fence of 1.5
and reads no other text of the description. The session never parses the record by itself, except to see whether
its `reviewed_at` line has a value (a candidate Send back, above). The goal record
of an Initiative is cut the same way (1.2). **The success criteria of a goal** are the one other thing the
session cuts, by the rule of 1.2, and passes in `success_criteria`.

**Plans, cheapest first.** One paged `list-issues` read for each kept Project gives its requirements, its plans
and its guild issues (a plan is a sub-issue in the same Linear Project, 1.1). It is the base of the `issues`
list, and it costs one call per page. Its rows hold no comments and no relations, and they may hold no
description (unconfirmed). The rest is read per row, and only where the answer needs it:

- **Comments and relations: for every plan that is not `Done` and not `Canceled`.** The comments carry the claim
  (`claimed_by`, the stuck and running lists), and the relations carry the dependencies (ready and blocked):

  ```bash
  orca linear issue <PLAN> --comments --relations --json
  ```

  Returns: the plan with its comments and its relations (unconfirmed). The rows fill `comments` and
  `relations` of the plan.
- **The validate read only: the comments of a plan that is `Done` and of every cancelled issue row** (a
  requirement, a plan or a guild issue). A `Done` plan with no comment reads as built by nobody and with no
  log (C3.a: `plan-done-no-log`, `plan-moved-no-builder`), and a cancelled row with no comment reads as
  cancelled without a reason (G9: `cancelled-no-reason`). Read one row at a time:

  ```bash
  orca linear issue <KEY> --comments --json
  ```

  Returns: the row and its comments (unconfirmed). The rows fill `comments`.
- **The daily read too: the comments of every candidate Send back.** A **candidate Send back** is a kept
  Project whose status is `In Progress` and whose record has a value in its `reviewed_at` line. The owner
  sends a project back by setting `In Progress` and writing a plain Project comment that starts with `Send
  back:` (4.14). The helper sees a Send back only through the newest `move` comment of the Project (the move
  into `for-human-review`) and that `Send back:` comment (1.8). **Without these comments the helper cannot
  tell a sent-back project from a finished one:** when its requirements are done, it lists the move
  `in-progress -> done` for it, and the roll-up (3.7) would put it `Completed` and then close its goal before the check-in sees the Send back. So
  these comments are read on every daily read, with the same call as below, and the rows fill `comments` of
  the Project. The session looks at one thing in the record to find a candidate: whether the `reviewed_at` line
  has a value. The helper does all the reading of it. A Project in `<status_project_in_review>` is read from its
  status alone: its comments are not needed on a daily read, and `waiting_since` then falls back to its updated
  time.
- **The validate read only: the comments of every kept Project, and of every cancelled goal.** They carry the
  `reviewed` and `documented` lines, the approval, the stops and the cancel reason of a Project or a goal.
  Orca reads issue comments only, so these are MCP reads:

  ```json
  list_comments {"projectId": "<project>", "orderBy": "createdAt"}
  ```

  Returns: the comments of the Project, newest first (0.3; the newest by the rule of 1.6). The rows fill `comments` of the
  Project. Pass every comment, the owner's `Send back:` comments too: they are plain comments and not guild
  comments, so the helper reads them by their own small reader (1.8). Page to the end (3.4).

  Two comments of a Project the owner sent back, as they fill `comments`:

  ```text
  {"id": "c7", "created_at": "2026-12-10T10:03:00Z", "body": "guild:move orchestrator 2026-12-10T10:03:00Z done -> for-human-review"}
  {"id": "c8", "created_at": "2026-12-10T11:00:00Z", "body": "Send back: the login page needs a change"}
  ```

  With both, the helper lists the project in `projects_sent_back` with the `reason` `the login page needs a
  change` and lists no move for it. With neither (the comments were not read) and every requirement done, it lists `in-progress -> done`.

  ```json
  list_comments {"initiativeId": "<initiative>", "orderBy": "createdAt"}
  ```

  Returns: the comments of the Initiative (unconfirmed). The rows fill `comments` of the goal.
- **The description of a row:** only when the list row holds none, and always for a guild issue. A plan needs it
  for its `files` line, a guild issue for its header lines (1.1), and any row for the `guild-priority: 5` line
  (0.5). Read it with the call below, and pass it in `description`, with the header lines in their fields
  (`files`, `requirement`, `plan`, `fix_plan`, `found_by`, `file`, `line`):

  ```bash
  orca linear issue <KEY> --json
  ```

  Returns: the row with its description (unconfirmed).
- **The comments of a goal, of a project and of a requirement** are read on a daily read only when the answer
  needs them: the facts of a goal (4.20), the cancel reason of a row, and the move comments of rows that changed.
  The one exception is the Project comments of a candidate Send back, which are always read (above).

**The call count.** Every call of a read is counted, so the session can say how long the read will take before it
starts.

- **The daily read:** one call for each page of Initiatives, plus one for each page of the Projects of each kept
  Initiative, plus one for each page of the issue list of each kept Project, plus one read of a plan with its
  comments and relations for each plan that is not done or cancelled, plus one description read for each guild
  issue and for each row whose list answer has no description, plus one `get_initiative` or `get_project` for
  each Initiative or Project whose list row has no description, plus one `list_comments` for each candidate
  Send back, plus one for each page of Documents, plus one `get_document` for each kept Document.
- **The validate read** adds one read of the comments of a row for each `Done` plan and for each cancelled issue
  row, one `list_comments` for each kept Project that is not a candidate Send back (this one also gives the
  reason of a cancelled Project), and one `list_comments` for each cancelled goal.
- **A worked count.** A board has 1 kept Initiative, 3 kept Projects, 40 live plans, 12 `Done` plans, 5 guild
  issues, 6 kept Documents, 1 page of Initiatives, 1 page of Projects, 4 pages of issues in all, 1 page of
  Documents, and every list row holds its description. One of the 3 Projects is `In Progress` with a
  `reviewed_at` (a candidate Send back). The daily read is 1 + 1 + 4 + 40 + 5 + 1 (the candidate) + 1 + 6 = 59
  calls. The board also has 2 cancelled issue rows and 1 cancelled goal, so the validate read adds 12 + 2 + 2
  (the other kept Projects) + 1 = 17 calls, which is 76 calls before the helper runs.
- **The size limit is 40 calls.** See "A large board" below.

**What moved since the last check-in.** The helper builds `recent_changes` from the move and cancel comments and
from the updated time (4.19), cut at the mark of the last check-in (4.20), which the session passes as
`last_checkin`. To keep the read small, list only the rows changed since the mark, for each kept Project (one
more call for each kept Project and page):

```bash
orca linear list-issues --team '<team>' --project '<project>' --updated-at <mark> --json
```

Returns: the issues of that Project updated since the mark (unconfirmed, and so is the form that `--updated-at`
takes). Then read the comments of those rows only, as 4.19 describes. **A status that a person moved by hand
shows only by its updated time,** because it has no move comment.

**The pipe into the helper.** It is not an `orca linear` call, so it is a `sh` block. The rows go to a
temporary file made with `mktemp`, outside the repository, which is deleted after the run (the input of a
shift is never kept in the working tree):

```sh
rows=$(mktemp)
# write the one input document of 1.8 to "$rows"
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py" < "$rows"
rm -f "$rows"
```

Returns: the one JSON document of 1.8, and exit 0. A refusal (exit 1) prints one line on standard error that
names the list and the position of the row it could not read; fix the input and run again. Two worked inputs are
below. They are not calls, so each is a `text` block, and each runs as it stands.

The first is a daily read. It holds one goal, one project, one requirement and one plan that is being built:
the helper answers with `ok` true and the plan in `plans_running`.

```text
{
  "schema": 1,
  "team": "ABC",
  "now": "2026-12-10T09:00:00Z",
  "last_checkin": "2026-12-09T18:00:00Z",
  "initiatives": [
    {
      "id": "Faster sign in",
      "status": "Active",
      "success_criteria": "Sign in takes under one second.",
      "description": "Make sign in quick.\n\n```guild-goal-record\nmarkers:\npriority: 3\n```"
    }
  ],
  "projects": [
    {
      "id": "P-ABC-1",
      "title": "Session store",
      "status": "In Progress",
      "initiative": "Faster sign in",
      "labels": [],
      "description": "Keep sessions in one place.\n\n```guild-record\n# Guild record. Written by the guild: do not edit by hand.\napproved_by: user\napproved_at: 2026-12-09T09:00:00Z\nshape: single\nreviewed_by:\nreviewed_at:\nreview_rounds: 0\ndocumented_at:\npull_request_url:\ndepends_on:\npriority: 3\n```"
    }
  ],
  "issues": [
    {
      "id": "ABC-10",
      "title": "Store sessions",
      "status": "In Progress",
      "project": "P-ABC-1",
      "description": "Sessions live in one store."
    },
    {
      "id": "ABC-11",
      "title": "Write the store",
      "status": "In Progress",
      "parent": "ABC-10",
      "project": "P-ABC-1",
      "labels": [
        "capability-rust",
        "kind-build"
      ],
      "files": [
        "src/store.rs"
      ],
      "comments": [
        {
          "id": "c1",
          "created_at": "2026-12-10T08:00:00Z",
          "body": "guild:claim developer 2026-12-10T08:00:00Z"
        }
      ],
      "description": "files: src/store.rs\n\nWrite the store."
    }
  ],
  "documents": []
}
```

The second is a validate read. It holds a `Done` plan with its `claim`, `log` and `finish` comments, a cancelled
requirement with its `cancelled` comment, and a plan that waits to be built: the helper answers with `ok` true
and the waiting plan in `plans_ready`. Take the comments of the `Done` plan away, or the comment of the cancelled
requirement, and the helper reports `plan-done-no-log` and `plan-moved-no-builder` (C3.a), or
`cancelled-no-reason` (G9): this is why the validate read reads those comments.

```text
{
  "schema": 1,
  "team": "ABC",
  "now": "2026-12-10T09:00:00Z",
  "last_checkin": "2026-12-09T18:00:00Z",
  "initiatives": [
    {
      "id": "Faster sign in",
      "status": "Active",
      "success_criteria": "Sign in takes under one second.",
      "description": "Make sign in quick.\n\n```guild-goal-record\nmarkers:\npriority: 3\n```"
    }
  ],
  "projects": [
    {
      "id": "P-ABC-1",
      "title": "Session store",
      "status": "In Progress",
      "initiative": "Faster sign in",
      "labels": [],
      "description": "Keep sessions in one place.\n\n```guild-record\n# Guild record. Written by the guild: do not edit by hand.\napproved_by: user\napproved_at: 2026-12-09T09:00:00Z\nshape: single\nreviewed_by:\nreviewed_at:\nreview_rounds: 0\ndocumented_at:\npull_request_url:\ndepends_on:\npriority: 3\n```"
    }
  ],
  "issues": [
    {
      "id": "ABC-10",
      "title": "Store sessions",
      "status": "Done",
      "project": "P-ABC-1",
      "description": "Sessions live in one store."
    },
    {
      "id": "ABC-11",
      "title": "Write the store",
      "status": "Done",
      "parent": "ABC-10",
      "project": "P-ABC-1",
      "labels": [
        "capability-rust",
        "kind-build"
      ],
      "files": [
        "src/store.rs"
      ],
      "comments": [
        {
          "id": "c1",
          "created_at": "2026-12-10T08:00:00Z",
          "body": "guild:claim developer 2026-12-10T08:00:00Z"
        },
        {
          "id": "c2",
          "created_at": "2026-12-10T08:30:00Z",
          "body": "guild:log developer 2026-12-10T08:30:00Z Wrote src/store.rs"
        },
        {
          "id": "c3",
          "created_at": "2026-12-10T08:50:00Z",
          "body": "guild:finish developer 2026-12-10T08:50:00Z Done: criteria 1 met"
        }
      ],
      "description": "files: src/store.rs\n\nWrite the store."
    },
    {
      "id": "ABC-12",
      "title": "Add an export",
      "status": "Canceled",
      "project": "P-ABC-1",
      "description": "Export the sessions.",
      "comments": [
        {
          "id": "c4",
          "created_at": "2026-12-10T08:55:00Z",
          "body": "guild:cancelled orchestrator 2026-12-10T08:55:00Z the owner dropped the export"
        }
      ]
    },
    {
      "id": "ABC-13",
      "title": "Read the store",
      "status": "Todo",
      "project": "P-ABC-1",
      "description": "Sessions can be read back."
    },
    {
      "id": "ABC-14",
      "title": "Write the reader",
      "status": "Todo",
      "parent": "ABC-13",
      "project": "P-ABC-1",
      "labels": [
        "capability-rust",
        "kind-build"
      ],
      "files": [
        "src/reader.rs"
      ],
      "comments": [],
      "description": "files: src/reader.rs\n\nWrite the reader."
    }
  ],
  "documents": []
}
```

**Direct reads.** These are for the questions the lists cannot answer.

*Search.* There is no combined search of goals and projects, so each has its own read:

```json
list_initiatives {"query": "<words>"}
```

Returns: the Initiatives whose title matches (unconfirmed).

```json
list_projects {"query": "<words>"}
```

Returns: the Projects whose name matches (unconfirmed). Issues are searched with orca:

```bash
orca linear search '<words>' --json
```

Returns: the matching issues (unconfirmed). Documents are searched with `list_documents` and `query`, and the kind
is filtered on the title prefix `[kind]` (1.7), because a Document has no kind of its own:

```json
list_documents {"query": "<words>"}
```

Returns: the Documents whose title or text matches (unconfirmed).

*One row.* A requirement, a plan or a finding is read by its identifier, with its comments when the question
needs them:

```bash
orca linear issue <KEY> --comments --json
```

Returns: the row and its comments (unconfirmed). A Project is read with `get_project` (4.2), a goal with
`get_initiative` (3.7), and a Document with `get_document`.

*Cancelled work and why.* The reason of a cancelled row is the text of its newest `cancelled` comment (1.6), so
read the comments of each row that `rows` lists as cancelled, and take the newest by the rule of 1.6.

**Edge cases.**

- **A project with no requirement yet** is an empty list of requirements, not an error. The helper lists it in
  `projects_without_requirements`.
- **Archived rows.** `orca linear list-issues` has `--include-archived`. Do not use it for a daily read: an
  archived row is outside the board, and putting it in the input would make a live row wait on it. Use it only to
  settle a lookup that found nothing (3.5), and report that you did.
- **A large board.** The read is already one chain for each kept Project, so a large board adds pages, not a
  new method. No Project is dropped, a `Completed` one included, because the roll-up and the review lists need
  its rows. **The limit is 40 calls for one read** (the count above). Above it, a full read after every
  recorded result is too much. Then the roll-up after a recorded result (3.7) reads only the Project of that
  result: its issue list (`--project`), the plans of it that are not `Done` and not `Canceled` with their
  comments and relations, its description and, when it is a candidate Send back, its comments, and with them
  the goal of that Project and the other Projects of the goal (only their list rows, with no plan read). The
  session says so in one line: `Read only <project>: the full read is over 40 calls.` The helper is given only
  those rows, so the session reads only `moves` and `projects_sent_back` from it, and reports no `breaches` or
  `ok`. **The full
  read is still made at the start of a session and for the validate read** (4.23).
- **A rate limit** is waited out and the read continues from the last cursor (3.4).

**Failures:** see 3.4. A read that fails halfway is repeated from its last cursor, and the helper is run only
on a complete input.

### 4.23 Breaches (the invariants)

The invariants of `${CLAUDE_PLUGIN_ROOT}/docs/expectations.md` are not run by Linear: Linear has no database checks and refuses
no write (0.4). They are run by the helper script of 1.8, which reports each rule as a breach with its row.
The script is the same one that answers the daily reads, but **its breaches are complete only on the input of
the validate read of 4.22**: the daily read plus the comments of every `Done` plan, of every cancelled row and
of every kept Project. Without them the helper reports faults that are not there (a `Done` plan with no log, a
cancelled row with no reason) and misses one that is (a reviewer who built a plan). So the session reports
`breaches` and `ok` from the validate read only, and from no other. A project that waits for human review is
read from its Project status `<status_project_in_review>` and from nothing else: no label is read or sent, and
the Project comments of the validate read give the helper the move into review and the owner's `Send back:`
comments (1.8).

**Gap closed:** no database checks on Linear: the helper script lists the breaches of the fetched rows, and
the orchestrator reports each one with its row and never works around it.

```sh
rows=$(mktemp)
# write the one input document of the validate read (4.22) to "$rows"
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/linear_board.py" < "$rows"
rm -f "$rows"
```

Returns: the output sections `breaches` (a list for each invariant id), `checked`, `not_checked` and `ok`
(1.8). `ok` is false when any breach exists. `python3 -I .../linear_board.py --list-breaches` prints the
names of every breach. The Linear text of each assertion is written once, in `${CLAUDE_PLUGIN_ROOT}/docs/expectations-linear.md`.
There is no fingerprint on Linear: no tool counts the rows of a board, so a
before-and-after comparison is made on the helper's own output.

### 4.24 Cancel work, with a reason

Work that will not be built is **cancelled, with a reason.** It is never renamed (no "[DROPPED] ..." titles)
and never left open. The history stays. **Only the orchestrator or the user cancels.** A builder, a
strategist or a project-manager reports that work is not needed and cancels nothing. On Kumiai one call
cascades to the children and closes their issues. On Linear every row is a separate write, so this recipe
fixes the order, the reason on each row, and how an interrupted cancel is finished.

**The reason** is the rule of 3.3: 1 to 500 characters after trimming. Check it first. **A reason longer than
500 characters is refused, and the owner's reason is never cut.** Only the text that this recipe builds itself
(the reason `<KEY> was cancelled: <reason>` of the issues, below) is cut to 500 characters.

**The order, for every level: the reason comment first, then the status.** No cascade is atomic, so the
comment is the record that the cancel was intended: a stop after it is read and finished (3.8), and a status
that was moved with no comment would have lost the reason.

1. **The highest row first.** Write the `cancelled` comment on it, with the reason, then set it to
   `Canceled`. The cancelled row is the one named `<KEY>` below.
2. **Then the rows below it, top down.** A goal takes its projects that are not `Completed` or `Canceled`, and
   what is below them. A project takes its requirements and their plans. A requirement takes its plans. **A
   child that is `<status_done>` stays done,** and what is below it is not touched. Each row cancelled with
   the first one gets its own comment that names the row cancelled directly, so the reason of any row is its
   newest `cancelled` comment.
3. **Every row that moves gets a move comment** (4.19), with the guild word it came from.

For a plan or a requirement:

```bash
orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
guild:cancelled orchestrator <time> <reason>
BODY
```

Returns: the id of the comment (unconfirmed).

```text
guild:cancelled orchestrator 2026-12-10T10:05:00Z the owner dropped the export feature
```

```bash
orca linear status set <PLAN> --to '<status_canceled>' --json
```

Returns: the plan with its new state (unconfirmed). Read it back (3.6). Then the move comment, for example
`guild:move orchestrator <time> in-progress -> cancelled`. A row cancelled with another carries the name of
the first in its text:

```text
guild:cancelled orchestrator 2026-12-10T10:05:20Z by ABC-12: the owner dropped the export feature
```

For a project, with MCP. **Read the project first,** as 4.3 does, because a project that is proposed is the
usual one to cancel, and the label it carries must go with the cancel: the helper reads `Canceled` with a
project label as a status that no table knows (`unknown:Canceled+proposed`, the breach `project.status`, G2),
and then the project is not read as cancelled. A project that waits for human review has no label to remove:
it is the Project status `<status_project_in_review>` (1.3), and `Canceled` replaces it.

```json
get_project {"query": "<project>"}
```

Returns: the status, the labels and the Guild record of the Project (unconfirmed, 4.2).

```json
save_comment {"projectId": "<project>", "body": "guild:cancelled orchestrator <time> <reason>"}
```

Returns: the id of the comment (unconfirmed). Then the status and the labels in **one** write: the labels read,
without `<label_project_proposed>` (0.1, 1.3), and every other label kept:

```json
save_project {"id": "<project>", "state": "Canceled", "labels": ["<labels read, without proposed>"]}
```

Returns: the Project as saved (unconfirmed). Read it back (3.6) and check the status and that the project
label `proposed` is not on it. The Project status `Canceled` is confirmed (0.5): a refusal of
the word, in a workspace that lacks it, is a stop that names it (3.4.3).

For a goal, the Initiative **has** a `Canceled` status (0.5, an owner decision is open), but the design keeps the marker: the goal is cancelled by the marker
`<label_goal_cancelled>` in the `markers` line of its record (1.2), and the Initiative keeps the status it
had. First the comment on the Initiative, then the record write (4.4 step (a), with the same rule for the
description of an Initiative), then the projects below:

```json
save_comment {"initiativeId": "<initiative>", "body": "guild:cancelled orchestrator <time> <reason>"}
```

Returns: the id of the comment (unconfirmed).

```json
save_initiative {"id": "<initiative>", "description": "<description with the record markers line set to the cancelled marker>"}
```

Returns: the Initiative as saved (unconfirmed). Read it back and check the record (3.6). **The two goal
markers are never on one Initiative at once** (0.5): when the goal was a standing goal, the standing marker is
replaced by the cancelled marker, and a second line of the cancel comment says so, for the reopen (4.25):
`Standing goal: restore <label_goal_standing> on reopen`.

**The issues of the cancelled work.** After the rows are cancelled, run the helper (4.22) and read the output
section `issues_open_on_cancelled_work`. Close each issue of it through the one form of 4.12 ("Drop an issue
with a reason"), with the reason `<KEY> was cancelled: <reason>`, **cut to 500 characters.** Report how many
were closed. Left alone: an issue on a project that is `Completed`, an issue that is `done` or `wontfix`,
and an issue linked to a cancelled plan only as its fix plan.

**Refusals.** A row that is `Done` or already `Canceled` is not cancelled: stop and report. A goal that is
`Completed` cannot be cancelled. **A plan that is `<status_in_progress>` may be cancelled, and it keeps its
claim comment.** A builder that reads `Canceled` on its plan at the next read stops and reports it (4.9).
**A project that waits for human review** (its status is `<status_project_in_review>`, 4.14) is cancelled
only in a check-in, when the user is present and says to drop it. **In a shift it is never cancelled:** the
check of this recipe stops, the shift reports the project as waiting for the user, and nothing is written. The
same holds for a project the owner sent back. The guild never cancels or reopens either on its own.

**A cancel that stops halfway** is finished by 3.8: read the rows again, finish from the top down, and read
the newest `cancelled` comment of a row before writing it again, so the first comment is never written
twice. The helper script reports a cancelled row that still has a live child as the breach
`cancelled-parent-live-child` while the cancel is unfinished.

**What waits on the cancelled row.** A cancel never removes a dependency. Report the rows that are blocked by
it: the plans that have a `blocked-by` relation to a cancelled plan (read the relations of the plan, below),
and the projects whose `depends_on` line names a cancelled project (read from the Guild records fetched in
4.22). The owner decides: remove the relation or the entry, reopen the cancelled row, or cancel the waiting
row.

```bash
orca linear issue <PLAN> --relations --json
```

Returns: the relations of the plan, each with its type and the other issue (unconfirmed).

**After the cancel,** run the roll-up (3.7; a cancel is a recorded result): a cancelled child counts as finished for its parent, so the last
live child cancelled can finish the row above it, and the goal can then close (4.26).

**Gap closed:** no cascade and no cancel reason on Linear: the reason is a `cancelled` comment on each row
written before its status, and the cascade is done by hand, top down, with a read-back.

### 4.25 Reopen

A cancelled row is brought back with the write of its level, and only that one. The orchestrator or the user
does it. A reopen writes the status first (a plan first gets the orchestrator's `release` comment, so that its
old claim cannot count the moment the plan is open again, 4.9), and then the `reopened` comment (its text is
the guild word it goes back to) and the move comment (4.19). The status is the write that matters, and a stop
before the two comments is finished by writing only the comments (3.8); a comment written before the status
would say "reopened" about a row that is still cancelled. **The project row is the one exception:** it writes
the record first, then the status. A project that is `Backlog` and still holds its old approval and review
stamps would read as an approved project that was never proposed, so the stamps are cleared before the
status moves. A stop between the two is finished by writing the status (3.8). A reopen reopens nothing below
the row.

| Level | The write | What it clears or keeps |
|---|---|---|
| goal | the record write: take the marker `<label_goal_cancelled>` off the `markers` line, and put `<label_goal_standing>` back when the cancel comment says it was a standing goal (4.24) | the Initiative keeps the status it had, so it reads `open` or `in-progress` again; `auto_close` is kept |
| project | read the project first (below), then the record write that clears `approved_by`, `approved_at`, `reviewed_by`, `reviewed_at` and `documented_at`, then `save_project` with `"state": "Backlog"` and the labels read, without `<label_project_proposed>` | it is a `draft`: it is proposed (4.3) and approved (4.4) again |
| goal that was closed (the Initiative is `Completed`) | `save_initiative` with the status `Active` when a project of it is `In Progress` or `Completed`, else `Planned` (0.5) | the record is untouched, so the markers and `auto_close` are kept; the roll-up closes it again when it is complete (3.7, 4.26) |
| requirement | `orca linear status set` to `<status_todo>` | its plans stay `Canceled` until each is reopened |
| plan | a `release` comment by the orchestrator, then `orca linear status set` to `<status_todo>` | the old claim no longer counts (4.9) |

**The order is from the top.** A plan waits for its requirement, a requirement for its project, and a project
for its goal. **A live row is never put under a cancelled parent.** Before each write read the parent and
check its status. **The reopen is refused** while the parent is `Canceled`, and while the parent is done: a
requirement under a `Completed` project, or a plan under a requirement that is `<status_done>`, because a live
row under a finished parent breaks the rule that a done parent has no live child (G5, as Kumiai refuses it).
A goal parent is refused when it is `Completed` too. Stop and name the parent. A parent that is `Canceled` is
reopened first. For a `Completed` project the way back is a fix round (4.12), not a reopen of its children.

```bash
orca linear issue <REQ> --json
```

Returns: the state of the parent requirement (unconfirmed). A project parent is read with `get_project`
(4.2), and a goal parent with `get_initiative` (3.7).

**The reopen of a project reads it first,** as the cancel does (4.24), because a project cancelled before that
fix may still carry the project label `proposed`, and `Backlog` with `<label_project_proposed>` would read as a
proposed project, not as a draft:

```json
get_project {"query": "<project>"}
```

Returns: the status, the labels and the Guild record of the Project (unconfirmed, 4.2). **The check:** the
status is `Canceled`. Then the record write, and then the status with the labels read, without the project
label `proposed`:

```json
save_project {"id": "<project>", "state": "Backlog", "labels": ["<labels read, without proposed>"]}
```

Returns: the Project as saved (unconfirmed). Read it back and check the status and the labels (3.6).

**The reopen of a closed goal** (the Initiative is `Completed`; the roll-up closed it, or the owner did, 4.26)
reads it first with `get_initiative` (3.7), checks that it is `Completed`, and writes the status of the row
above:

```json
save_initiative {"id": "<initiative>", "status": "Active"}
```

Returns: the Initiative as saved (unconfirmed). Use `Planned` instead of `Active` when no project of the
goal is running or done. The `reopened` comment holds `open` for `Planned` and `in-progress` for `Active`, and
the move comment is `done -> open` or `done -> in-progress`.

**The reopen of a plan:**

```bash
orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
guild:release orchestrator <time> reset: the plan was reopened
BODY
```

Returns: the id of the comment (unconfirmed).

```bash
orca linear status set <PLAN> --to '<status_todo>' --json
```

Returns: the plan with its new state (unconfirmed). Then the `reopened` comment and the move comment (the order
of this recipe: the status first, the two comments after it):

```bash
orca linear comment add <PLAN> --body-file - --write-id <uuid> --json <<'BODY'
guild:reopened orchestrator <time> open
BODY
```

Returns: the id of the comment (unconfirmed).

```text
guild:reopened user 2026-12-10T10:20:00Z open
guild:move orchestrator 2026-12-10T10:20:30Z cancelled -> open
```

The same comments are written on a requirement (`reopened` text `open`), on a goal (`open`) and on a project
(`draft`, with `cancelled -> draft`), with `orca linear comment add` for a requirement and `save_comment` for
a project and an Initiative.

**The issues that the cancel closed stay `Canceled`** until each is reopened through 4.12, which is refused
while its work is still cancelled. Reopening the work alone never reopens an issue.

**A project the owner sent back, and a project that waits for human review (the status
`<status_project_in_review>`),** is never reopened or cancelled by the guild on its own (4.14, 4.24).

**Failures:** see 3.4. A reopen that stops halfway is finished by 3.8.

### 4.26 Goals that close, and standing goals

A goal is **complete** when the helper script says so (`goals_complete`, 1.8): it has at least one project
that is `done`, every project is `done` or `cancelled`, and every done project is documented. A goal with
no project, and a goal whose projects are all cancelled, are not complete.

- **Who closes a goal.** Linear has no trigger, so the board does not close a goal by itself. The helper
  script lists the close move when the goal is complete and `auto_close` is true, and **the orchestrator
  applies it** as any other roll-up move (3.7). A move that closes a goal with `auto_close` false is never
  listed.
- **A standing goal** has `auto_close` false: the standing marker is in the record of the Initiative (4.1).
  The guild never closes it. `goals_complete` still lists it, so a check-in or a brief can say "this looks
  complete, close it by hand if you agree".
- **The owner closes any goal by hand,** whatever the marker says, by setting the Initiative to `Completed`.
- **Reopening** a closed or cancelled goal keeps its marker (4.25).
- **Find the standing goals** in the helper output: the goals with `auto_close` false in `rows` (1.8).
- Read the goal before you close it by hand: the roll-up may have closed it already (3.7).

### 4.27 Import a local board

Not applicable on Linear: importing a local or Kumiai board into Linear is not supported.

---

## 5. Things not to do, and known limits

- Do not edit `kumiai.md`, `queries.md` or any local or Kumiai text for the sake of Linear: this page is
  the only place that speaks of the Linear backend.
- Initiatives are proven only by a create. The setup check (0.6) does not read the Initiatives list at all
  (step e): only the first create proves them, so it prints "not proven" and never creates one to find out.
- Human review needs the Project status `<status_project_in_review>` (default `In Review`) in the workspace.
  No tool reads the Project statuses, so setup cannot check it, and the first write that sets it (4.14) is
  the first proof. When that write is refused or the status is unknown, the recipe stops with the message
  of 0.6. The status exists and the move to it worked in the sandbox workspace (2026-12-10); in another
  workspace the first write is the first proof. There is no label for human review and no fallback to one.
- The owner's Mark done and Send back are done in Linear and are not guild writes (4.14). A Send back is
  seen only when the daily read holds the Project comments (4.22). A project in `<status_project_in_review>`
  is frozen: no recipe moves it, writes under it or lets the roll-up move it.
- Recent activity is not a full history (4.19): nothing checks who made a move, and a status that a person
  moved by hand in Linear has no move comment, so it shows only by its updated time.
- No write is atomic and Linear refuses no write (0.4). A recipe that writes more than one thing is finished
  by reading and writing again (3.8), and the helper script reports what an interrupted write left behind.
- A shift that resumes writes no comment, because the comment grammar has no kind for it (4.21).
- The stall counter of a shift is a `log` comment on the Initiative (4.21). That form is **unconfirmed**: no
  real run has written or read it yet (PROJ-020).
- Two builders with the same agent name cannot be told apart by their claims (4.9): a claim has no text, so
  both read the earliest live claim as their own. The parallel shape must give each builder a distinct agent
  name. Whether the claim should carry a run id is an owner decision, not made here.
- A Document has no status, no kind and no comments of its own that the guild may rely on: the status is the
  first line of its text and the kind and keywords are its title prefix (4.16).
- Every field of every `orca linear` answer, and every argument and answer field of an MCP call that the
  sandbox run of 2026-12-10 did not make, is still unconfirmed. Not tried for real: Documents, issues,
  sub-issues, relations, issue comments, project milestones, the size limit of a description, the Project
  statuses Planned, Completed and Canceled, and the Initiative statuses beyond Planned. The Orca steps are
  untested: Linear is not connected in Orca.
- No tool lists the Project statuses or the Initiative statuses, so the guild cannot check them at setup.
