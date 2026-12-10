# The warehouse on Linear: the same board, kept in Linear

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

This guide is written for the Linear counterpart of `kumiai.md` sections 0 and 1. Sections 2 to 4 (the
operation map, the reference and the recipes) are written by a later project.

Tools are written by bare name (`save_project`) or by their `orca linear` command. The callable prefix
of the Linear MCP tools depends on how the server is connected: section 0.2 lists the three prefixes.
Section 0.3 says which tool set does what.

This guide is one file on purpose: its section numbers are fixed and other files cite them. A section
that says "Written by the next part of this project." is filled by a later plan, and its number does not
move.

---

## 0. Preamble

### 0.1 Which backend, which team, and the linear: keys

```bash
# The tests extract this block: it is the FIRST fenced block under the 0.1 heading. Keep it first.
cfg=.guild/config.yaml
backend=local; team=
status_todo='Todo'; status_in_progress='In Progress'; status_done='Done'; status_canceled='Canceled'
label_review_finding='review-finding'; label_capability_prefix='capability-'
label_kind_build='kind-build'; label_kind_fix='kind-fix'
label_source_review='source-review'; label_source_execution='source-execution'
label_source_requirement='source-requirement'; label_source_discovered='source-discovered'
label_source_user='source-user'
label_severity_critical='severity-critical'; label_severity_major='severity-major'
label_severity_minor='severity-minor'; label_severity_nit='severity-nit'
label_project_proposed='proposed'; label_project_for_human_review='for-human-review'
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
    for key in team status_todo status_in_progress status_done status_canceled \
        label_review_finding label_capability_prefix label_kind_build label_kind_fix \
        label_source_review label_source_execution label_source_requirement \
        label_source_discovered label_source_user \
        label_severity_critical label_severity_major label_severity_minor label_severity_nit \
        label_project_proposed label_project_for_human_review label_goal_standing label_goal_cancelled \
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
from `.guild/config.yaml` `linear.team` and nowhere else. The plugin has no fixed team. Never guess it.

The `linear:` block is flat `key: value` lines. These are all the keys it accepts. A skill that needs a
status or a label name uses the variable of the key, never the default word:

| Key | Meaning | Default |
|---|---|---|
| `team` | the Linear team key (for example `IMA`), required | none, required |
| `status_todo` | name of the team status for open work | `Todo` |
| `status_in_progress` | name of the team status for work in progress | `In Progress` |
| `status_done` | name of the team status for finished work | `Done` |
| `status_canceled` | name of the team status for cancelled work | `Canceled` |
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
| `label_project_for_human_review` | workspace project label for a project that waits for human review | `for-human-review` |
| `label_goal_standing` | marker of a standing goal (`auto_close` false) on an Initiative | `goal-standing` |
| `label_goal_cancelled` | marker of a cancelled goal on an Initiative | `goal-cancelled` |
| `sandbox_initiative` | name of the Initiative that real-write checks use | `guild-linear-sandbox` |
| `sandbox_project` | name of the Linear Project that real-write checks use | `guild-linear-sandbox` |

An example of a config that sets one status name and nothing else but the team:

```yaml
backend: linear
linear:
  team: IMA
  status_todo: "To Do"
```

**Names that could collide with ordinary labels.** Words such as `fix`, `build`, `user` and `review`
are likely to exist already in a team as ordinary labels. The guild therefore qualifies each group with
a family prefix, once, in the defaults above: `capability-` for capabilities, `kind-` for the plan kind,
`source-` for the source of a finding, `severity-` for severity and `goal-` for the goal markers. The
three names the owner chose, `review-finding`, `proposed` and `for-human-review`, stay as they are. A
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
| the guild plugin's `.mcp.json`, server `linear` | `mcp__plugin_guild_linear__<tool>` | the form follows the Kumiai row of `kumiai.md` 0.1; unconfirmed, settled by the sandbox project (PROJ-020) |
| `claude mcp add --scope project --transport http linear https://mcp.linear.app/mcp` | `mcp__linear__<tool>` | the name follows from the server name `linear`, which the builder session listed as connected; its tool names and schemas were not listed there, so the full name is unconfirmed, settled by the sandbox project (PROJ-020) |
| the claude.ai connector | `mcp__claude_ai_Linear__<tool>` | unconfirmed: the connector was not present in the builder session, so this is the expected form; settled by the sandbox project (PROJ-020) |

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
  prefixes are added there by later projects of the same goal.

### 0.3 The tool split: orca linear first, the Linear MCP tools only for the rest

This is the owner's decision of 2026-12-10, written down once. Every skill, agent and recipe cites it
and never picks a tool by itself.

**The rule: `orca linear` does everything it can.**
The Linear MCP tools are never used for something orca can do. The MCP tools do only what orca
cannot. When a need can be met by both, orca wins.

The rule holds only on `backend: linear`. On `local` and `kumiai` no skill calls `orca` or a Linear
tool.

The table below was checked on 2026-12-10 against `orca agent-context --json` (Orca 1.4.267, schema
version 1). A row marked **unconfirmed** could not be checked, and stays marked until the sandbox
project (PROJ-020) settles it. The MCP tool schemas were not readable in the session that wrote this
page (no Linear MCP tool was listed there), so every MCP row is **unconfirmed** as to its exact
arguments. The names of the MCP tools come from the owner's brief and from the instructions of the
Linear server.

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
| read one Linear Project with its description (the Guild record), status and labels | MCP | `get_project`, and `list_projects` to find it | **unconfirmed**: moved to the MCP side because orca's answer for a Project could not be read (Orca had no Linear connected in the session that wrote this page); if PROJ-020 finds that `orca linear project list` carries all three, this row moves to orca |
| create and edit a Linear Project: description with the Guild record, status, labels | MCP | `save_project` | **unconfirmed** (arguments); orca has no Project write |
| create and edit an Initiative: description, status; read Initiatives | MCP | `save_initiative`, `list_initiatives`, `get_initiative` | **unconfirmed** (arguments); orca has no Initiative command |
| comments on an Initiative or on a Project, and read them | MCP | `save_comment` with `initiativeId` or `projectId`; the comment read tool of the server | `save_comment` on both is an owner fact; the read tool is **unconfirmed** |
| status updates on a Project or an Initiative | MCP | `save_status_update` | owner fact (works on both); arguments **unconfirmed** |
| Documents: create, edit, read | MCP | `save_document`, `get_document`, `list_documents` | **unconfirmed** (arguments); orca has no Document command |
| create a label: team issue label, workspace project label | MCP | `create_issue_label`, `save_project_label` | **unconfirmed** (arguments); orca cannot create labels |
| read the workspace project labels | MCP | `list_project_labels` | **unconfirmed**; orca has no workspace project label command |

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
  list tool, until there is none left.
- **The guild writes to Linear only through these two tool sets.** It never edits Linear any other way:
  no browser, no raw call to the Linear API.
- **No real write is made while the model is built.** The calls in this page are named so a recipe can
  use them. The first real write is made in the sandbox project (PROJ-020).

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
| **Not found** | the issue, team, project, initiative, document or parent is not there | orca: exit 1, `"ok": false`; for a team, **seen**: code `linear_team_required`, message `No connected Linear team matched IMA.`; for an issue the code is **unconfirmed**. MCP: a tool error that says the entity was not found (**unconfirmed** text) | report it; never create the parent to make the call pass |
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
written by later projects. The guild words are the ones of the other backends. The Linear words are
read through the configured names, never hard-coded: a cell with a key such as `status_todo` means "the
name set by that key in 0.1" (default `Todo`). A team that renamed `Todo` to `To Do` changes one config
line and nothing in this section.

**The statuses of the team** (requirements, plans and review findings) are the four names of 0.1:
`status_todo`, `status_in_progress`, `status_done` and `status_canceled`. **`In Review` is not used.**
A team that has it leaves it alone, and a row found in it is reported (see the reverse reading below).
A review finding found in the team's Backlog status (a finding filed by a person) reads as `open`; the
guild never writes Backlog.

**The statuses of a Linear Project.** Read on 2026-12-10: the owner has seen Backlog, Planned and In
Progress. Completed and Canceled are **unconfirmed, settled by the sandbox project (PROJ-020)**, which
also reads the full list. The list of a Project is the workspace's, not the team's, and the guild does
not rename it: the words are fixed in the tables below. A Project status that is not in the tables is
reported, never guessed.

**The statuses of an Initiative.** The schema of `save_initiative` was not readable in the session that
wrote this page, so the list is **unconfirmed, settled by PROJ-020**. The words used here are Planned,
Active and Completed, and the page assumes that an Initiative has no cancelled status of its own. That is
why a cancelled goal has the marker `label_goal_cancelled` (1.2). If the sandbox shows a cancelled status,
the marker is dropped in a rewrite of this section.

#### Forward tables: the guild word to Linear

Project (the Linear Project):

| Guild word | Linear Project status | Marker (project label) | Read from |
|---|---|---|---|
| `draft` | Backlog | none | the status alone |
| `proposed` | Backlog | `label_project_proposed` | the status and the label |
| `approved` | Planned | none | the status alone |
| `in-progress` | In Progress | none | the status alone |
| `for-human-review` | In Progress | `label_project_for_human_review` | the status and the label |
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
combination that is not in the table (a status the table does not list, `In Review`, a label on the
wrong status, the Project label `proposed` on a Planned Project) is **reported with its row and never
guessed**. In the goal rows the marker is the cancelled marker only: the standing marker does not change
the reading.

| Row kind | Linear status | Marker that changes the reading | Guild word |
|---|---|---|---|
| project | Backlog | none | `draft` |
| project | Backlog | `label_project_proposed` | `proposed` |
| project | Planned | none | `approved` |
| project | In Progress | none | `in-progress` |
| project | In Progress | `label_project_for_human_review` | `for-human-review` |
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
its status is not Completed, not In Progress with the human review label and not sent back is the breach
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
first problem, and names exactly what is missing and how to fix it. It is the Linear counterpart of the
version check of `kumiai.md` 0.6.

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
| `config` | `{"team": "IMA"}`, plus any of `status_todo`, `status_in_progress`, `status_done`, `status_canceled`, `label_project_proposed`, `label_project_for_human_review` |
| `orca` | `{"found": true, "team_list": {"ok": true, "teams": [{"key": "IMA", "name": "Humans"}]}}`, or `{"found": false}`, or a `team_list` of `{"ok": false, "error": "..."}`. Add `"version"` when the session knows the Orca version |
| `mcp` | `{"prefixes": {"<prefix>": {"team_list": {"ok": true, "teams": [...]}}}}`, one entry for each prefix that has a Linear tool (0.2), and `{"prefixes": {}}` when none has |
| `initiatives` | `{"ok": true}` or `{"ok": false, "error": "..."}` |
| `team_states` | the list of the names of the team statuses, or `{"ok": false, "error": "..."}` |
| `project_statuses` | the list of the names of the Linear Project statuses, or `null` when no tool reads them |
| `project_labels` | the list of the names of the workspace project labels, or `null` when no tool reads them |

The script prints one line:

| Line | Exit | Meaning |
|---|---|---|
| `ask <step>` | 3 | make the read of that step (the table below), add its answer, run again |
| `stop <step> <message>` | 1 | the first step that failed: print the message to the user and stop |
| `pass <line>` | 0 | the board is ready; the line names the team, the prefix in use and the points that are not proven or not checked |

Input that is not JSON, or has a key of the wrong shape, exits 2 and prints nothing on standard output.
The steps run in order, a to g. **The script asks for a step only when every earlier step passed**, so a
read is never made on a base that already failed, and a stop names only the step that failed.

**The steps.** Every read in the table is a read. The words in angle brackets are filled by the script.

| Step | The read | The message when it fails | The fix |
|---|---|---|---|
| a | `command -v orca` | `` Orca is not installed: `orca` was not found on the path. Install Orca and connect Linear in it, then run the check again. `` | install Orca |
| b | `orca linear team list --json`; the teams are in `result.teams`; an answer with `"ok": false` is a failure | `` Orca has no Linear connected: `orca linear team list` failed. Connect Linear in Orca, then run the check again. `` | connect Linear in Orca |
| b, when the Orca version is known | the same read | the message of b, then ` Orca version: <version>. An Orca that is too old has no `orca linear`: update Orca.` | connect Linear in Orca, or update it |
| b, when the list is empty | the same read | `` Orca has Linear connected but no teams. Orca also answers an empty list when Linear is not connected in it: connect Linear in Orca and check that the account has teams, then run the check again. `` | connect Linear in Orca |
| c | `list_teams`, on every prefix of 0.2 that has a Linear tool | `The Linear MCP server is not signed in: no Linear MCP tool answered under any prefix of section 0.2. Sign in with /mcp, or add the server at project scope, then run the check again.` | sign in with `/mcp` |
| c, when prefixes answered with an error | the same read | the message of c, then ` Prefixes tried: <prefixes>.` | sign in with `/mcp` |
| d | none: it reads the answers of b and c | `team <KEY> not found, these teams exist: <teams>. Set linear.team in .guild/config.yaml to one of them, then run the check again.` | fix `linear.team` |
| d, two accounts | none | `team <KEY> is in the Orca team list but not in the Linear MCP team list, so Orca and the Linear MCP server may be signed in to different Linear accounts. Orca teams: <teams>. Linear MCP teams by prefix: <mcp teams>. Sign in to the same account in both, then run the check again.` | use one Linear account |
| d, two prefixes | none | `team <KEY> is in the team list of more than one Linear MCP prefix: <prefixes>. Use one prefix: remove the server that does not belong, then run the check again.` | remove one server |
| e | `list_initiatives` (a read) | `initiatives are not available in this Linear workspace: the Initiatives list answered that they are not available on its plan. The goal then falls back to a label (section 1.2, untested). Ask the owner before you go on.` | ask the owner |
| f | `orca linear team states --team <KEY> --json`; the names of the statuses | `team <KEY> lacks these statuses: <missing>. Rename the status in Linear, or set its name in .guild/config.yaml under linear, then run the check again.` | rename the status, or set its name in the config |
| f, when the read fails | the same read | `` could not read the statuses of team <KEY>: <error>. Run the check again when `orca linear team states --team <KEY>` works. `` | fix the read |
| g | `list_project_labels` for the labels (**unconfirmed**, as in 0.3); no tool is known that reads the statuses of a Linear Project, so the session gives `null` for them | `Linear Projects lack these statuses: <missing>. Add them in the Linear workspace settings, then run the check again.` | add the status in Linear |

Step e stops only when the failed read answers in words that say the workspace plan has no Initiatives (for example "not available on your plan"). The script matches a few plan-limit phrases; those phrases are **unconfirmed**, settled by the sandbox project (PROJ-020). A rate limit or a server error is never a stop at e: retry it as section 0.4 says before you give the answer, and when it still fails, give the failed answer and the check goes on to step f.

The passing line is built from these parts, joined with a semicolon. The last two are left out when they
have nothing to say:

| Part | Text |
|---|---|
| the team and the prefix in use | `team <KEY>; prefix <prefix>` |
| always | `not proven: initiatives (only a create proves them)` |
| when a point was not read | `not checked: <points>` |
| when a project label is missing | `project labels to create: <labels>` |

**What each step proves, and what it does not.**

- **Step b and step d are two different messages.** "Orca has no Linear connected" is the answer when the
  list call fails. "team <KEY> not found, these teams exist" is the answer when the list works and lacks
  the key. A real Orca with no Linear connected was seen to answer the team list with success and an
  empty list: that is the "no teams" message of step b.
- **Step e reads and cannot prove.** The owner's fact is that only a create proves that Initiatives work.
  The check therefore reads the Initiatives list, treats a plan-limit or not-available answer as
  "initiatives are not available" (the stop above), and otherwise reports initiatives as "not proven
  until the first create". Any other failure of that read does not stop the check. It never creates an
  Initiative to find out.
- **Step f compares names as written** with the four configured status names (0.1). The message names
  every missing status, not only the first.
- **Step g reads what a tool can read and prints "not checked" for the rest.** It never passes a status
  or a label it did not read. A missing project label is not a stop: the label bootstrap (1.3) creates
  it, and the passing line says which are still to create.
- **An old Orca** that lacks `orca linear` reads as "no Linear connected", with its version in the message
  when the session knows it.
- **The first failed step ends the check.** The message names only that step.

---

## 1. Guild names against Linear names

### 1.1 Where each guild object lives, and the key rule

This table is the single source. The helper script and the recipes cite it, and no skill invents its own
mapping. The tool of each row follows the split of 0.3. The team is the configured team (`linear.team`,
0.1): the guild reads and writes only the issues of that team.

| Guild object | Linear home | Written with | Where its guild fields are kept |
|---|---|---|---|
| goal | an **Initiative**, found by its title and created on demand (1.2) | MCP: `save_initiative`; its comments with `save_comment` and `initiativeId` | the title is the name; the body is the description; the standing and cancelled markers and the exact priority are lines of the Initiative record (1.2, 1.5); status per 0.5; facts as `fact:` comments (1.6) |
| project | a **Linear Project** | MCP: `save_project` | title is the name; body is the description above the Guild record; the Guild record is the last block of the description (1.5); status and the two project labels per 0.5; the comments of 1.6 |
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

**The key rule. A guild key is the Linear identifier. There is no separate key.**

- For a **requirement, a plan and a review finding** the key is the Linear issue identifier, for example
  `IMA-123`. Every tool takes it. A plan is found by its identifier, or as a child of its requirement
  (`orca linear list-issues --parent-id IMA-123`).
- For a **Linear Project** the key is the identifier the tools show for it (the Linear server's own
  instructions give `P-ENG-12` as the form of a project identifier). A skill finds the row with the MCP
  read of one Project (0.3) by that key, and finds a Project it has no key for by its exact name. Read the
  key off the answer of the create call. The name of the field is **unconfirmed**, settled by the sandbox
  project (PROJ-020). A key that no tool shows is replaced by the Project URL, which every tool accepts.
- For an **Initiative** the key is its exact title (the goal title), because the owner's rule is to look
  for the Initiative by title first (1.2). The Initiative id is read from the answer and may be used after
  that.
- **An issue of another team is not a guild row.** The guild only reads and writes the issues of the
  configured team. An issue of another team that is linked to a guild row is left alone.

### 1.2 Goals: the Initiative on demand and the goal markers

**A goal is an Initiative, created on demand.** This is the owner's decision of 2026-12-10.

1. A skill that needs the goal looks for an Initiative by its title first (`list_initiatives`, then
   compare the exact title).
2. When there is none, the guild creates one with MCP (`save_initiative`). It does not create it
   anywhere else, and the setup check of 0.6 never creates one: it only reads.
3. **Two Initiatives with the same title: stop and ask the owner.** Never pick one.

**The fallback is a label, and it is untested.** The owner decided that a label holds the goal only
when the workspace plan cannot have Initiatives at all. This fallback has never been run: it is untested,
and the sandbox project (PROJ-020) is where it is tried, only if the setup check finds Initiatives not
available. Its form:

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

**Which carrier, and why.** The markers are lines of a small record at the end of the Initiative
description, not Initiative labels. The reason: it is **unconfirmed** whether an Initiative can carry
labels (the schema of `save_initiative` was not readable in the session that wrote this page, and the
owner's facts name labels only for Issues and Projects). A record line works whether or not Initiatives
take labels. If the sandbox project (PROJ-020) finds that Initiatives take labels, the same two names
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
| `label_project_for_human_review` | `for-human-review` | workspace project label | the Linear Project is finished and waits for its owner to review |
| `label_goal_standing` | `goal-standing` | marker of the Initiative record (1.2), not a Linear label | the goal is a standing goal (`auto_close` false) |
| `label_goal_cancelled` | `goal-cancelled` | marker of the Initiative record (1.2), not a Linear label | the goal is cancelled |

The rules of the bootstrap:

- **The names come from the config** (0.1). A skill uses the variable of the key, never the default word.
- **Every label is created with MCP before orca may use it.** A team issue label is created with
  `create_issue_label`, a workspace project label with `save_project_label`. Orca cannot create a label,
  and orca refuses a label that does not exist (0.3). The two goal markers are not Linear labels, so they
  are never created.
- **Creating a label is safe to repeat.** Find it by its exact name first (`orca linear team labels` for a
  team label, `list_project_labels` for a project label), and create it only when it is absent. Creating
  one twice is a fault.
- **A capability label is made when its capability is first used.** The set is open: it follows the
  capabilities the plans name. The prefix is the one of the config.
- **A Document has no label.** The library uses the title prefix of 1.7. No row of this page says "label"
  for a Document.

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
library, and that Linear is expected to show as a readable code block (**unconfirmed**: see "Whether Linear keeps a fenced block" below).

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
| `depends_on` | the keys of the projects that must be done first (1.1), on one line, separated by a comma and a space: `depends_on: P-IMA-1, P-IMA-2`. An entry never holds a comma, because the list is split on a comma and a space: when a key holds one, write the Project URL (1.1) instead. | nothing | the project-manager when it creates the project, the orchestrator later |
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
depends_on: P-IMA-1, P-IMA-2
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
depends_on: P-IMA-1
priority: 2
```

**The rewrite rule.** A write reads the whole description, replaces the record and nothing else (never
the text above it), writes the description back, and reads it back to check that the record says what
was written and that the text above it did not change. The text above the record is the body of the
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

**Size.** The description size limit of Linear is **unconfirmed**: the schema of `save_project` was not
readable in the session that wrote this page, and PROJ-020 records the limit if there is one. The record
is always last, so the rewrite touches the end of the text and never the body. The read-back after
every write is what catches a description that was cut or refused. A record that is missing after a
write is a failed write, and is reported.

**Whether Linear keeps a fenced block in a Project description as written is also unconfirmed.** A
fenced block with an info string was chosen over a hidden comment because Linear shows it readably and
does not hide it. If the sandbox project (PROJ-020) shows another behaviour, this section is rewritten
once.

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
none of its own: the later projects of the goal use only these.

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
guild:finish developer-svelte 2026-12-10T09:40:10Z Done: IMA-117 criteria 1 to 3 met
guild:move orchestrator 2026-12-10T09:41:00Z in-progress -> done
guild:approved orchestrator 2026-12-10T03:26:43Z user
guild:cancelled orchestrator 2026-12-10T10:05:00Z the owner dropped the export feature
guild:reopened user 2026-12-10T10:20:00Z open
guild:stopped orchestrator 2026-12-10T09:50:00Z IMA-117 contradicts IMA-120 on session length
guild:failed orchestrator 2026-12-10T09:55:00Z the tests fail on the second run
guild:reviewed orchestrator 2026-12-10T09:15:00Z reviewer round 1
guild:documented orchestrator 2026-12-10T10:02:30Z [technical][auth, sessions] Session store
guild:closed orchestrator 2026-12-10T10:30:00Z duplicate of IMA-131
guild:fact:last-checkin orchestrator 2026-12-10T08:00:00Z plans done 4, issues open 2
guild:fact:shift-start orchestrator 2026-12-10T22:00:00Z projects approved 2
guild:fact:shift-end orchestrator 2026-12-11T01:30:00Z stop reason: every approved project is done
```

(This is the only `guild-comments` fence of the page. Each line is the first line of a comment body.)

**Which comment is newest.** By the Linear **created time** of the comment, then by the comment id when two
created times are equal (the ids are compared as plain text, and the larger one is newer). The time
written inside the line is **never** used to order comments: a clock can be wrong, so the written time is
read for display only. To find the newest comment of a kind on a row, read the comments of the row (page
through all of them, 0.3), keep the guild comments of that kind, and take the newest by this rule. The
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
`skills/warehouse/scripts/linear_board.py`, standard library only, and it makes no call. The session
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
| `names` | no | the `linear:` keys of 0.1 that the team changed, for example `{"status_todo": "To Do"}` |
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
This is stricter than the SQL of `docs/expectations.md`.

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

**The sample fixture** is `skills/warehouse/scripts/fixtures/linear-board-sample.json`: a small clean
board that holds every key and field above.

**The grammar.** The script parses only the comment grammar of 1.6 and the Document title grammar of 1.7,
and no other.

- The statement of the rules the database enforced is in the script header, section "Rules the database enforced".
- The breach list is printed by `python3 -I skills/warehouse/scripts/linear_board.py --list-breaches`.
- The Linear expectations are written once, in `docs/expectations-linear.md`, by a later project.

---

## 2. Operation map

Written by a later project (the recipes).

---

## 3. Reference

Written by a later project (the recipes).

---

## 4. Recipes

Written by a later project (the recipes).

---

## 5. Things not to do, and known limits

- Do not edit `kumiai.md`, `queries.md` or any local or Kumiai text for the sake of Linear: this page is
  the only place that speaks of the Linear backend.
- Initiatives are proven only by a create. The setup check (0.6) can read the Initiatives list and see
  that they are not available, but it cannot see that they work, so it prints "not proven" and never
  creates one to find out.
