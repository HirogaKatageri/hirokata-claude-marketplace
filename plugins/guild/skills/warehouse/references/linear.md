# The warehouse on Linear: the same board, kept in Linear

Load this page when `.guild/config.yaml` says `backend: linear`. With `backend: local` (or no `backend:` line
and no `linear:` block, or no config file) read `queries.md`. With `backend: kumiai` read `kumiai.md`.

**Linear is the board, not a mirror.** Goals, projects, requirements, plans, findings, work logs and library
documents live in Linear. Where Linear cannot hold a guild fact, 1.4 names the one way it is closed. The model
is the four levels of the other backends. The user approves a **project** once; a plan has no approval of its
own; builders move only their own plans. Linear enforces none of these rules (0.4).

How to read this page:

- Tools are named by bare name (`save_project`) or by `orca linear` command. The MCP prefix is in 0.2; which
  tool does what is in 0.3. No skill picks a tool by itself.
- `<status_todo>`, `<label_kind_build>` and the like are the values of the keys of 0.1 and 1.3, never the
  default word. Other words in angle brackets are values filled at the call.
- Project statuses (`Backlog`, `Planned`, `In Progress`, `Completed`, `Canceled`) and Initiative statuses
  (`Planned`, `Active`, `Completed`) are written as words; only `<status_project_in_review>` is configurable.
- The views, triggers and checks of the other backends are worked out by Claude from the rows read (1.8, 3.7,
  4.22, 4.23). No script does it.
- Section numbers are fixed: other files cite them.

---

## 0. Preamble

### 0.1 Which backend, which team, and the linear: keys

Read `.guild/config.yaml` with the Read tool. Never write it here (the first check-in does).

| Case | Result |
|---|---|
| no file, or no `backend:` line and no `linear:` block | `local`; this page does not apply. (A `kumiai:` block with no `backend:` line is a stop of `kumiai.md`.) |
| the file exists and cannot be read | `STOP: .guild/config.yaml exists and cannot be read`. Never hide the read error |
| `backend:` is `local`, `kumiai` or `linear` | that backend, compared as written, case-sensitive; the first `backend:` line wins |
| any other value (`Linear`, `cloud`, empty) | `STOP: backend is '<value>', not local, kumiai or linear` |
| a `linear:` block and no `backend:` line | ask: `STOP: .guild/config.yaml has a linear: block but no backend: line. Which backend does this board use?` Never fall through to local |
| `backend: linear` and `linear.team` missing, empty or several words | `STOP: linear.team in .guild/config.yaml is empty or has more than one word: fix .guild/config.yaml` |
| a `kumiai:` block with `backend: linear` | ignored |

Reading a line: skip lines whose first non-blank character is `#`; accept indentation and no space after the
colon; drop a carriage return, a trailing ` #` comment and quotes; trim only the ends. The `linear:` block is
the flat `key: value` lines indented under it. Unknown keys are ignored; an empty value keeps the default; the
team key keeps its case. `linear.team` comes from this file only. Never guess it.

| Key | Meaning | Default |
|---|---|---|
| `team` | the Linear team key | required |
| `status_todo`, `status_in_progress`, `status_done`, `status_canceled` | team statuses for open, running, finished, cancelled work | `Todo`, `In Progress`, `Done`, `Canceled` |
| `status_project_in_review` | Project status of a project waiting for human review | `In Review` |
| the `label_...` keys | labels and goal markers (1.3) | as 1.3 |
| `sandbox_initiative`, `sandbox_project` | the Initiative and Project of real-write checks | `guild-linear-sandbox` |

Label groups carry a family prefix (`capability-`, `kind-`, `source-`, `severity-`, `goal-`) so they do not
collide with ordinary labels. A team may rename any label with its key.

### 0.2 Which tools: the three prefixes and the one-prefix rule

The plugin's `.mcp.json` declares server `linear`, type `http`, url `https://mcp.linear.app/mcp`.

| Connection | Callable name |
|---|---|
| the guild plugin's server | `mcp__plugin_guild_linear__<tool>` |
| project scope (`claude mcp add --scope project --transport http linear https://mcp.linear.app/mcp`) | `mcp__linear__<tool>` |
| the claude.ai connector | `mcp__claude_ai_Linear__<tool>` |

- Sign in with `/mcp`. The address lives in `.mcp.json` and in the `claude mcp add` line: change both together.
- **One prefix for the whole run.** When several prefixes have Linear tools, call `list_teams` on each and use
  the one whose teams hold `linear.team`. **Stop when none or more than one holds it**, naming the prefixes.
- **No Linear MCP tool under any prefix: stop.** Never fall back to another backend or a local board.
- On `local` and `kumiai` the unsigned `linear` server is expected and never called.

### 0.3 The tool split: orca linear first, the Linear MCP tools only for the rest

**Owner's rule: `orca linear` does everything it can; the MCP tools do only what orca cannot.** Only on
`backend: linear`. Never touch Linear another way (no browser, no raw API).

| Need | `orca linear` command and fields |
|---|---|
| create an issue or sub-issue | `create` with `--team`, `--project`, `--title`, `--body-file -`, `--priority`, `--state`, `--label` (once per label), `--parent <id>`, `--write-id <uuid>`, `--json` |
| update an issue | `save-issue <id>` with `--title`, `--body-file -`, state, priority, labels (replace the whole set), project, parent |
| read an issue | `issue <id>` with `--comments`, `--children`, `--relations`, `--attachments`, `--activity`, `--json` |
| list issues | `list-issues` with `--team`, `--project`, `--label`, `--state`, `--parent-id`, `--updated-at`, `--limit`, `--cursor`, `--include-archived` |
| search issues | `search '<words>'` |
| relations | `relation add` or `relation remove <id> --related <other> --type blocks\|blocked-by\|related\|duplicate-of` |
| issue comments | `comment add <id> --body-file - --write-id <uuid>`, `comment edit`, `comment delete` |
| issue status | `status set <id> --to '<status>'` |
| issue labels (existing only) | `label add`, `label remove`, `label set` (replaces the set) |
| issue priority | `priority set --to none\|low\|medium\|high\|urgent`, `priority clear` |
| attach a link | `attach <id> --url <url>` |
| the team | `team list`, `team states --team`, `team labels --team`, `team members` |
| list Projects | `project list` exists but is not used to read a Project (unconfirmed whether it carries description, status, labels) |

| MCP tool | Use | Arguments | Answer fields |
|---|---|---|---|
| `get_project` | read one Project | `query` (name, key, id or slug; not `id`) | full description, `status`, `labels` |
| `list_projects` | find Projects | `query`, `team`, `state`, `initiative`, `label`, `includeArchived`, `limit` (at most 50), `cursor` | rows, `hasNextPage` |
| `save_project` | create or edit a Project | `id` to update; `name`, `description`, `state`, `labels` (names, replaces the set), `priority`, `addTeams`/`setTeams`/`removeTeams`, `addInitiatives`/`setInitiatives`/`removeInitiatives` (arrays; no `team` or `initiative`), `patch` (update only) | `id` (the key, form `P-<TEAM>-<n>`), `uuid`, `url`, `status {id, name, type}`, `labels`. **The description is cut at about 300 characters: read back with `get_project`** |
| `get_initiative` | read one Initiative | `query` | `status`, `description` |
| `list_initiatives` | find Initiatives | `query` (name search), `includeArchived`, `status`, `limit`, `cursor`; no team filter | `id` (short key such as `I-6`), `uuid`, `name`, `status`, `description`, `url`, `hasNextPage` |
| `save_initiative` | create or edit an Initiative | `id` to update; `name`, `description`, `status` | `id`, `uuid`, `url`, `status` |
| `save_comment` | comment on a Project or Initiative | `body` and exactly one of `projectId`, `initiativeId`; `id` to update | `id`, `createdAt` |
| `list_comments` | read those comments | exactly one parent, `orderBy` (always `createdAt`), `limit` (at most 250), `cursor` | **newest first**; `id`, `createdAt`, `body`, `author`; `cursor` only when `hasNextPage` |
| `save_document`, `get_document`, `list_documents` | library Documents | create: `title`, `content`, `project`; update: `id`, `content`; read: `id`; list: `project`, `query`, `cursor` (unconfirmed) | `id`, `title`, `content`, `url`, project, updated time (unconfirmed) |
| `create_issue_label` | create a team label | `name`, `teamId` (the team UUID from `list_teams`; never `team`, without it the label is a workspace label) | `id`, `name` |
| `save_project_label`, `list_project_labels` | create, read workspace project labels | `name` | `labels [{id, name}]` |
| `list_teams` | setup, prefix choice, team UUID | `query` matches names, not keys: read all and compare `key` | `teams [{id, key, name}]` |
| `get_user` | who is signed in (4.20) | `query` `me` | `id`, name. Unconfirmed; outside the owner's MCP list: the owner decides |
| `save_status_update`, `get_status_updates` | status updates | `type` (`project` or `initiative`, required), `project` or `initiative`, `body`, `health` (`onTrack`, `atRisk`, `offTrack`) | |
| `list_issue_statuses` | read team statuses | `team` | `{id, type, name}` list |

No tool lists Project or Initiative statuses. `create_issue_label` is marked deprecated for `save_issue_label`,
whose schema was not read.

| Note | Rule |
|---|---|
| broken help | `orca linear <command> --help` prints the global help: read usage from `orca agent-context --json` (commands whose `path` starts with `linear`) |
| labels | a label must exist before orca adds it; create it with MCP (1.3) |
| paging | never decide from the first page. Follow `--cursor` until none (`result.truncated` is set when a cap held rows back), and `hasNextPage` until false |
| workspace | orca reads its default workspace (no `--workspace` is passed); an orca cursor is bound to one workspace. With several connected workspaces, setup stop d may mean the team is elsewhere: connect only the team's workspace, or report it |

### 0.4 Errors

orca fails with JSON `"ok": false` and `error {code, message}`, exit 1. An MCP tool returns an error text.
Read the body, not only the exit code: an answer can carry an error inside a success.

| Class | Shows as | Do |
|---|---|---|
| not found | orca code `linear_team_required` for a team; MCP "not found" | report (3.4.1); never create the parent |
| validation | orca `invalid_argument`, `linear_issue_required`; MCP names the argument | fix the word once, never widen it (3.4.2) |
| rate limit | unconfirmed | wait 30 seconds or the given time, retry at most twice, then report (3.4.4) |
| not signed in | orca `linear_not_connected` (but `team list` answers ok with no teams); MCP auth error or no tool | stop (3.4.5); never switch tool set |
| lost response after a create | no answer, timeout, internal error | look the row up first (3.5); never create twice |
| unknown | anything else | report the whole body, stop that step |

A refusal is information: never work around it. Linear has no guard and no compare-and-set: success proves the
write landed, not that it was allowed (3.6). After a partial failure finish the missing step, never start over
(3.8). A missing Project status is refused with `Could not find project status "<name>" ...`; a bad Initiative
status with an `InitiativeStatus` error. Neither is the guild's message: a recipe catches it and says its own.

### 0.5 Status words and priority

Team statuses are `<status_todo>`, `<status_in_progress>`, `<status_done>`, `<status_canceled>`. The guild never
writes `In Review`, `Duplicate` or Backlog on an issue. The Project statuses used are Backlog, Planned,
In Progress, `<status_project_in_review>`, Completed, Canceled (Linear sets `completedAt` and `canceledAt` and
clears them at the next move). The Initiative statuses written are Planned, Active, Completed (Proposed and
Canceled exist; a cancelled goal still uses its marker, and whether to write `Canceled` is an open owner
decision).

| Row | Guild word | Linear status | Marker |
|---|---|---|---|
| project | `draft` / `proposed` | Backlog | none / project label `<label_project_proposed>` |
| project | `approved`, `in-progress`, `for-human-review`, `done`, `cancelled` | Planned, In Progress, `<status_project_in_review>`, Completed, Canceled | none |
| requirement, plan | `open`, `in-progress`, `done`, `cancelled` | the four team statuses | none |
| review finding | `open`, `in-progress`, `done`, `wontfix` | the four team statuses (Backlog also reads `open`) | none |
| goal | `open`, `in-progress`, `done` | Planned, Active, Completed | none |
| goal | `cancelled` | the status it had | `<label_goal_cancelled>` in the goal record |

The table reads both ways. **Any other combination** (unknown status, `In Review` on an issue, `proposed` on a
Planned Project, both goal markers) **is reported, never guessed.** The cancel reason of a row is its
`cancelled` comment; a `wontfix` reason is its `closed` comment. The status wins for the status, the Guild
record wins for its stamps (1.5).

**Human review.** A finished project waits as `<status_project_in_review>`, with no label. The workspace must
have it (Settings, Projects, Project statuses, In Progress group); no tool can check it, so the first write
(4.14) proves it. Such a project is **frozen** (no claim, log, finish, new requirement or plan, no roll-up
move) and **not done** (its goal does not close; dependants stay blocked). Only the owner takes it out: Mark
done (Completed) or Send back (In Progress plus a Project comment starting `Send back:` with the reason).

**`auto_close`** is the standing marker `<label_goal_standing>` (1.2): absent is true. The roll-up may open
(Planned), start (Active) and close (Completed) a goal, the last only when `auto_close` is true. It never
writes the cancelled marker.

**Priority.** Guild 1 to 5; Linear 1 Urgent, 2 High, 3 Medium, 4 Low (orca words `urgent`, `high`, `medium`,
`low`). Linear 0 is never written. Guild 5 is written as Linear 4, with the exact value kept: on a project or
goal in the record's `priority` line (the record wins over the Linear value), on a requirement or plan as the
last description line `guild-priority: 5`. Read the record or marker first, else the Linear value, else 3. A
marker on a row whose Linear priority is not 4, another marker value, a record value outside 1 to 5, or Linear
0 on a guild row is the breach `priority`.

**Severity** of a finding is both a Linear priority and a label: `critical` 1 `<label_severity_critical>`,
`major` 2 `<label_severity_major>`, `minor` 3 `<label_severity_minor>`, `nit` 4 `<label_severity_nit>`. The
label is exact; disagreement or two labels is `issue.severity`; neither reads `major`.

**Who moves a status.** A builder: only its own plans (4.9). The orchestrator: everything else, roll-up moves
included. The approval: only a check-in (the user's yes) or a shift (`orchestrator`). Linear refuses nothing;
the checks of 1.8 look afterwards. Project status, labels and Initiative records go through MCP; issue status
through `orca linear status set`.

### 0.6 Setup check

Run **once per session, before any other Linear call**, only on `backend: linear`. Claude makes each read and
decides each step. It only reads, creates nothing, fixes nothing. **Its messages are quoted word for word
everywhere.**

| Step | Read | Fails when | Message |
|---|---|---|---|
| a | the shell line `command -v orca` | not found | `Orca is not installed: the Linear backend needs the orca command.` |
| b (needs a) | `orca linear team list --json`, teams in `result.teams` | `"ok": false` or no team | `` Orca is installed but Linear is not connected: "orca linear team list" returned no team. Connect Linear in Orca. `` and, when the Orca version is known, `` Orca version: <version>. An Orca that is too old has no `orca linear`: update Orca. `` |
| c | `list_teams` on every prefix with Linear tools | no prefix answers | `The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp.` and, when prefixes answered with an error, ` Prefixes tried: <prefixes>.` |
| d (needs b, c) | the lists of b and c | team not in the Orca list | `Team "<KEY>" from .guild/config.yaml was not found in Linear. Teams found: <teams>.` |
| d | | in Orca, in no MCP list | `Team "<KEY>" is in the Orca team list but not in the Linear MCP team list, so Orca and the Linear MCP server may be signed in to different Linear accounts. Orca teams: <teams>. Linear MCP teams by prefix: <mcp teams>. Sign in to the same account in both.` (`<mcp teams>` is `<prefix>: <keys>` joined by `; `) |
| d | | in several MCP lists | `Team "<KEY>" is in the team list of more than one Linear MCP prefix: <prefixes>. Use one prefix: remove the server that does not belong.` |
| e | not read | never a stop | `Initiatives are not available in this Linear workspace: goals will be kept as a label instead.` (said once by 4.1 when an Initiative create is refused for the workspace plan) |
| f (needs d) | `orca linear team states --team <KEY> --json` | one line per missing configured status, compared as written | `Team "<KEY>" has no status "<name>" that the guild needs.` |
| f | | the read fails | `` Could not read the statuses of team "<KEY>": <error>. Run the check again when `orca linear team states --team <KEY>` works. `` |
| g | `list_project_labels`; Project statuses cannot be read | only if statuses could be read: Backlog, Planned, In Progress, Completed or Canceled missing | `Linear Projects lack these statuses: <missing>. Add them in the Linear workspace settings.` |
| g, `in_review` | | only if statuses could be read: `<status_project_in_review>` missing | `The workspace has no Project status named '<status>'. Add it in Linear: Settings, Projects, Project statuses, add '<status>' in the In Progress group. Then run again.` |

**Order.** a, b, c are made together; say `stop <step> <message>` for each failure in that order. Then stop at
the first failure. A step whose input failed is skipped with its line:
`skip b Skipped: "orca linear team list" needs the orca command, which was not found.` (a failed),
`skip d Skipped: the team check needs the team list of Orca and of the Linear MCP server, and a check before it failed.`
(a, b or c failed), `skip f Skipped: the status check needs the team, and the team was not confirmed.` (a to d
failed).

**Pass:** `pass ` and these parts joined by `; `: `team <KEY>; prefix <prefix>`;
`not proven: initiatives (only a create proves them)`; when Project statuses were not read,
`not proven: Project status '<status>' (only the first move into review proves it, recipe 4.14)`; when points
were not read, `not checked: <points>`; when `<label_project_proposed>` is missing,
`project labels to create: <labels>` (not a stop: 1.3 creates it).

---

## 1. Guild names against Linear names

### 1.1 Where each guild object lives, and the key rule

The single source; the guild touches only issues of the configured team.

| Guild object | Linear home | Written with | Guild fields |
|---|---|---|---|
| goal | Initiative, found by title, created on demand (1.2) | `save_initiative`; `save_comment` `initiativeId` | description: body, success criteria, goal record (1.2, 1.5); facts as comments |
| project | Linear Project attached to the goal's Initiative | `save_project` | description: body, then the Guild record last (1.5); status and `proposed` label (0.5) |
| requirement | Issue in the project's Linear Project | orca `create`, `save-issue` | title, body, status, priority, `guild-priority: 5` |
| plan | sub-issue of its requirement, same Project | orca `create --parent`, `save-issue` | body with a `files:` line; kind and capability labels (1.3); builder and log as comments |
| guild issue (finding) | Issue labelled `<label_review_finding>`, in the Project it was found in | orca `create`, `save-issue` | severity (priority and label), source label, header lines, `closed` reason |
| capability, kind | team labels (1.3) | `create_issue_label`, then orca | on the sub-issue. No kind label reads `build` and is `plan.kind` |
| plan dependency | blocked-by relation between sub-issues | orca `relation add --type blocked-by` | the relation |
| work log | comments on the sub-issue | orca `comment add` | `guild:log` |
| library doc | Document attached to the Project it documents | `save_document` | title prefix (1.7); status, author, links, supersede marks as text lines |

**Header lines** sit at the top of a description, one `<key>: <value>` per line, then a blank line, then the
body. Order, leaving out empty ones: `requirement`, `plan`, `fix_plan`, `found_by`, `file`, `line` (guild
issue); `files` (plan, paths joined by `, `; a path holding `, ` is not allowed). Identifiers in the first
three, a member name in `found_by`, a whole number in `line`. Read lines from the top while each matches
`^(requirement|plan|fix_plan|found_by|file|line|files): (\S.*)$`.

**The key rule: a guild key is the Linear identifier.** Issues: the issue identifier (a plan also as a child,
`list-issues --parent-id <REQ>`). Projects: the `id` of the `save_project` answer (a key no tool shows is
replaced by the Project URL; with no key, find by exact name). Initiatives: the exact title (the `id` may be
used once read). An issue of another team is never a guild row.

### 1.2 Goals: the Initiative on demand and the goal markers

**A goal is an Initiative, created on demand.** Look for it by exact title first (`list_initiatives`); create
it with `save_initiative` only when absent. **Two with one title: stop and ask the owner.**

| Field | Carrier | Rule |
|---|---|---|
| standing (`auto_close` false) | `<label_goal_standing>` on the record's `markers` line | absent, no record, or an unreadable record: true |
| cancelled | `<label_goal_cancelled>` on the same line | present: `cancelled` whatever the status |
| exact priority | the record's `priority` line | 1 to 5 |
| success criteria | the text under the last `## Success criteria` line before the record, up to the next `## ` line, trimmed | never empty when written |

**Description format:** body, blank line, `## Success criteria` and the criteria, blank line, the goal record.
Markers are record lines, not labels, because Initiative labels are unconfirmed; if they are proven, this
section is rewritten once. Both markers at once is `goal.status`. A standing marker removed by hand reads true.

**Label fallback (never run).** Only when an Initiative create is refused for the workspace plan (message e):
the goal is a workspace project label `goal-<title lowercased, words joined by hyphens>` on each of its
Projects; its body, criteria and record go in a `business` Document on its first Project, keyword the label
word; its facts are comments on that Project; it has no status (`open` until a project runs, then
`in-progress`) and only the owner closes it.

### 1.3 Labels and the label bootstrap

| Key | Default | Scope |
|---|---|---|
| `label_review_finding` | `review-finding` | team: the issue is a guild issue |
| `label_capability_prefix` | `capability-` | team family: prefix plus capability word |
| `label_kind_build`, `label_kind_fix` | `kind-build`, `kind-fix` | team: plan kind |
| `label_source_review`, `label_source_execution`, `label_source_requirement`, `label_source_discovered`, `label_source_user` | `source-review`, `source-execution`, `source-requirement`, `source-discovered`, `source-user` | team: issue source |
| `label_severity_critical`, `label_severity_major`, `label_severity_minor`, `label_severity_nit` | `severity-critical`, `severity-major`, `severity-minor`, `severity-nit` | team: severity |
| `label_project_proposed` | `proposed` | workspace project label |
| `label_goal_standing`, `label_goal_cancelled` | `goal-standing`, `goal-cancelled` | goal record markers, never created as labels |

Bootstrap: find each label by exact name (`orca linear team labels --team`, `list_project_labels`); create it
only when absent (`create_issue_label` with `name` and `teamId`; `save_project_label` with `name`); never
twice. Capability labels are made when first used. A Document has no label (1.7). Human review has no label.

### 1.4 What Linear cannot hold alone

A gap not listed here is new: report it to the owner, never close it quietly.

| Linear lacks | Closed by | Recipe |
|---|---|---|
| an event feed | `move` comments on the row that moved | 4.19 |
| triggers (roll-up) | moves worked out and applied by the orchestrator | 3.7 |
| compare-and-set | read, check, write, read back | 3.6, 4.9, 4.4 |
| Project dependencies | the record's `depends_on` line (also the project order) | 4.2 |
| capability and kind fields | labels | 4.8 |
| goal `auto_close` | the standing marker | 4.1 |
| a doc graph | link and supersede lines in Document text | 4.17 |
| database checks | the breaches of 1.8.4 | 4.23 |
| cascade and cancel reason | a `cancelled` comment on each row before its status, top down | 4.24 |

Project comments (`approved`, `stopped`, `reviewed`, `documented`, project moves) go on the Project; goal
facts on the Initiative (1.6).

### 1.5 The Guild record

The fields Linear cannot hold for a project live in one block at the **end of the Project description**.

**Format:** one fenced block with info string `guild-record`, the last thing in the description. Inside, first
the comment line `# Guild record. Written by the guild: do not edit by hand.`, then one `key: value` line per
field in the table order (an empty field is the key and colon). Lines starting `#` are comments. Find it with
`^```guild-record\n(.*?)\n```\s*\Z` (multi-line, dot-all) and read lines with `^([a-z_]+):[ ]?(.*)$`. Linear
keeps the block byte for byte.

| Field | Value | Written by |
|---|---|---|
| `approved_by` | `user` or `orchestrator` | a check-in or a shift only |
| `approved_at` | UTC `YYYY-MM-DDTHH:MM:SSZ` | a check-in or a shift only |
| `shape` | `single`, `parallel`, `workflow` | the orchestrator |
| `reviewed_by`, `reviewed_at` | a member name; a time; set and cleared together | the orchestrator |
| `review_rounds` | whole number, `0` when empty | the orchestrator |
| `documented_at` | time | the orchestrator |
| `pull_request_url` | `https` address (rule in 4.14) | the orchestrator |
| `depends_on` | keys of projects to finish first, joined by `, ` (a key holding a comma is written as its URL) | the project-manager at create, the orchestrator later |
| `priority` | 1 to 5, never empty (`3` by default) | the project-manager at create |

**The rewrite rule.** Read the description with `get_project`, replace only the record, write it with
`save_project`, read it back with `get_project`. Compare the record byte for byte; compare the body with the
body Linear returned before the write (Linear normalises the body: escaped underscores, link addresses in angle
brackets, `- ` lists as `* `). To change one line, send `save_project` `patch` (`op: replace`, `old_string`,
`new_string`). The body may be edited by people and is left alone; the record is never edited by hand.

**Faults:** no record reads empty stamps (fine for a draft); two records, not last, a bad line, an unknown,
repeated or misplaced field is `record-unreadable` with empty stamps; a bad stamp is `bad-timestamp`; a record
missing after a write is a failed write. The record is the truth for the stamps; the `approved` comment is read
only to excuse a done plan of a project sent back to draft (G6).

**The goal record:** the same format and rules at the end of the Initiative description, info string
`guild-goal-record`, comment line `# Guild record of a goal. Written by the guild: do not edit by hand.`, fields
`markers` (the markers that apply, joined by `, `; the standing marker written by the project-manager or user,
the cancelled one by the orchestrator or user with a `cancelled` comment) and `priority` (1 to 5, never empty).

### 1.6 The comment grammar

**First line of every guild comment:** `guild:<kind> <agent> <time> <text>`. `<agent>` is lowercase letters,
digits and hyphens; `<time>` is UTC `YYYY-MM-DDTHH:MM:SSZ` (3.2); `<text>` may be empty. Read the first line only
with:
`^guild:(claim|release|log|finish|move|approved|cancelled|reopened|stopped|failed|reviewed|documented|closed|fact:last-checkin|fact:shift-start|fact:shift-end) ([a-z0-9-]+) (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)(?: (.*))?$`

A comment not starting `guild:`, or with a kind not listed (`guild:nap`, `guild:Claim`), is ignored. A listed
kind whose line does not match is the breach `comment-grammar`, never guessed.

| Kind | By | On | `<text>` |
|---|---|---|---|
| `claim` | builder | plan | empty |
| `release` | builder or orchestrator | plan | why; a reset is `reset: <why>` |
| `log`, `finish` | builder | plan | the log line; the finish entry |
| `move` | orchestrator | any row | `<from> -> <to>` in guild words, optional ` <reason>`; read with `^(\S+) -> (\S+)(?: (.+))?$` |
| `approved` | check-in or shift | Project | `user` or `orchestrator` |
| `cancelled` | orchestrator or user | any row | the reason |
| `reopened` | orchestrator or user | any row | the guild word it goes back to |
| `stopped` | orchestrator | Project | `<REQ> <why>` |
| `failed` | orchestrator | plan | why |
| `reviewed` | orchestrator | Project | `<reviewer> round <n>` |
| `documented` | orchestrator | Project | the Document titles |
| `closed` | orchestrator or user | finding | the reason |
| `fact:last-checkin` | orchestrator | Initiative | the facts |
| `fact:shift-start` | orchestrator | Initiative | `shift <id> initiative "<title>" max_projects <n> max_minutes <n> branch guild/shift-<compact time>` |
| `fact:shift-end` | orchestrator | Initiative | `shift <id> stop reason: <reason>` |

No other kind is ever written. Status words in `move` and `reopened` are guild words.

**Newest:** the Linear created time, then the comment id as plain text (larger is newer). **Never the time in
the line.** Read every comment of the row (all pages) and take the newest of the kind; `list_comments` is newest
first, so it is the first match. Always send `orderBy: "createdAt"`.

**Reasons** for `cancelled` and `closed`: 1 to 500 characters after trimming, one line, newlines turned into
spaces (3.3). **Long text:** the first line is the grammar and a one-line summary; further lines are free text.

### 1.7 The Document title grammar

Title: `[<kind>][<keyword>, <keyword>] <Title>`. Kind is `business`, `technical`, `decision`, `research`,
`runbook` or `reference`; at least one keyword of lowercase letters, digits, hyphens. Read with
`^\[(business|technical|decision|research|runbook|reference)\]\[([a-z0-9-]+(?:, [a-z0-9-]+)*)\] (\S.*)$`. A
title that fails reads kind `reference`, no keywords, and is `doc-prefix-unreadable` (a kind word outside the six
is also `doc.kind`).

| Text line | Format |
|---|---|
| status, first line | `Status: <draft\|current\|rejected\|superseded>` |
| author, second line | `Author: <agent>` (then a blank line and the body) |
| supersede marks | `Supersedes: <address>` on the new Document, `Superseded by: <address>` on the old; read with `^(Supersedes\|Superseded by): (https://\S+)$` (multi-line) |
| link, under `## Links` | `<relation>: <address> (<title>)`, read with `^(relates-to\|refines\|depends-on\|contradicts): (https://\S+)(?: \((.*)\))?$` |

### 1.8 The lists and the checks

Linear has no views, triggers or checks. Claude works out the lists, the moves (3.7), the brief facts and the
breaches from the rows read in 4.22, by the rules below. **The names are fixed**: other files and
`docs/expectations-linear.md` use them. Nothing here writes.

#### 1.8.1 Reading the rows in guild words

"The rows as read" are the rows of 4.22 in guild words:

- An issue row labelled `<label_review_finding>` is a guild issue; else one with a parent is a plan; else a
  requirement. A plan takes its requirement's project and goal.
- Status by 0.5. An unknown status is kept, never ready, never rolled up, and is `<level>.status`.
- Records by 1.5; priority by 0.5.
- Plan capabilities: labels starting with `<label_capability_prefix>` (and longer), prefix removed, sorted;
  shown as `needs` joined by `+`, or `-`. Kind: `fix` with only `<label_kind_fix>`, else `build`.
- Plan dependencies: `blocks` and `blocked-by` relations between plans, once each. `related` and `duplicate-of`
  are not dependencies. A missing or non-plan target still blocks and is a dangling link (G1).
- **Builder** of a plan past open: the agent of its earliest live claim (4.9); its start time is that claim's
  created time.
- Cancel reason: the newest `cancelled` comment's text; blank is none.
- Guild issue: source from its one source label; severity by 0.5; links from header lines (1.1).
- Document: kind and keywords by 1.7; status from its `Status:` line (`current` when none), `superseded` when it
  holds `Superseded by:`; it supersedes the Documents at its `Supersedes:` addresses; `link_count` counts the
  Documents it names in its text and those that name it.
- **Sent back** (the one definition): status `in-progress`, record holds `reviewed_by` and `reviewed_at`, and
  the newest `move` comment is the move into `for-human-review`. Its reason: the text after `Send back:` of the
  newest such Project comment created after that move, else empty.
- **Complete goal** (the one definition): `open` or `in-progress`, at least one `done` project, every project
  `done` or `cancelled`, every done project has `documented_at`.
- **Finished** (the one rule): at least one child `done`, every child `done` or `cancelled`.
- **Live**: not cancelled. Cancelled work is never missing work and never progress.
- Default order: priority, created time, identifier.

#### 1.8.2 The lists

| List | Condition | Order and fields |
|---|---|---|
| `plans_ready` | plan `open`; project `approved` or `in-progress`; requirement known and not cancelled; every blocker `done` (cancelled or missing still blocks); every project in its project's `depends_on` `done` | kind, priority, `needs`, files |
| `plans_blocked` | as above, with a blocker not done | `wait`: `plan-deps:<ids>`, else `project-deps:<keys>` |
| `plans_running` | plan `in-progress` with no open or in-progress `execution` issue naming it | `claimed_by` (`-`), `since` (claim time, else updated time), minutes |
| `plans_stuck` | plan `in-progress`, one row per open or in-progress `execution` issue whose `plan` line names it | issue, severity, issue status |
| `goals_without_projects` | goal `open` or `in-progress` with no live project | success criteria |
| `projects_without_requirements` | `draft` project with no live requirement | |
| `requirements_without_plans` | live requirement of a `draft` project with no live plan | |
| `plans_without_capabilities` | live plan of a live requirement of a `draft` project, no capability | |
| `projects_to_propose` | `draft`, at least one live requirement, each with a live plan, each live plan with a capability | live requirement and plan counts |
| `projects_proposed` | `proposed` | counts; `stop_issues` (open or in-progress `requirement`-source issues) |
| `projects_ready` | `approved` or `in-progress`, every `depends_on` project `done` | shape, plans open, running, done |
| `projects_to_review` | `done`, no `reviewed_at` | priority, done time (`completedAt`, else updated); `review_rounds` |
| `projects_to_document` | `done`, `reviewed_at` set, no `documented_at` | priority, `reviewed_at`; open issues |
| `projects_for_human_review` | status `<status_project_in_review>` (status alone) | oldest `reviewed_at` first; `documented_at`, `pull_request_url`, `waiting_since` (time in the newest move comment when it is the move into review, else updated time) |
| `projects_sent_back` | sent back (1.8.1); needs the Project comments | oldest `reviewed_at` first; `review_rounds`, `moved_at`, `reason`, open issues, `fix_plans` (live `fix` plans) |
| `goals_complete` | complete goal | `auto_close` (false is left to a person) |
| standing goals | record holds `<label_goal_standing>` | |
| `goal_progress`, `project_progress`, `requirement_progress` | every row | live total, done, cancelled count of children; project adds open issues, shape, `after_done` (`documented`, `reviewed`, `-`); running first, cancelled last |
| `open_issues` | guild issue `open` or `in-progress`, not on cancelled work | severity, created time |
| `issues_without_fix` | in `open_issues`, `open`, no `fix_plan`, source not `requirement` | |
| `issues_open_on_cancelled_work` | guild issue `open` or `in-progress` whose own plan, requirement or project is cancelled (a fix plan does not count) | most specific level and row |
| `docs_current` | Document `draft` or `current` that no `current` Document supersedes (two that claim each other both stay) | kind; keywords, `link_count` |
| cancelled work | rows reading `cancelled`, with their newest `cancelled` comment | |
| `recent_changes` | since the last check-in mark (4.20; all when none): each `move` and `cancelled` comment whose written time is at or after it, plus one `updated` entry for a row with neither whose updated time is at or after it | newest first, at most 100; `recent_changes_truncated` when more |

**`brief.facts`**, in order (a count of the list of the same name unless said): `generated_at` (time of the
read), `last_checkin` (the mark or null), `goals_open` (not done or cancelled), `goals_without_projects`,
`goals_complete`, `projects_open` (not done or cancelled), `projects_draft`, `projects_to_propose`,
`projects_proposed`, `projects_stopped` (proposed with `stop_issues` above 0), `projects_ready`,
`projects_to_review`, `projects_to_document`, `projects_for_human_review`, `requirements_open`,
`requirements_without_plans`, `plans_ready`, `plans_blocked`, `plans_running`, `plans_stuck`, `plans_done`,
`issues_open` (of `open_issues`), `issues_critical`, `issues_without_fix`, `docs_current`,
`changes_since_checkin` (before the cut to 100), `work_cancelled` (cancelled goals, projects, requirements,
plans). Counts leave cancelled work out.

#### 1.8.3 The moves

`moves`: `{row, level, from, to}` in guild words, worked out and applied by 3.7.

#### 1.8.4 The breaches

Each breach is `[breach, row, detail]` under its group. **The condition of each breach is its `Means:` line in
`docs/expectations-linear.md`**, applied to the rows as read. `checked` lists the groups; `ok` is true when no
group has a line. **Complete only on the validate read (4.22).**

| Group | Breaches |
|---|---|
| G1 | `project.goal_id`, `requirement.project_id`, `plan.requirement_id`, `project_dependency.depends_on`, `plan_dependency.depends_on`, `issue.project_id`, `issue.requirement_id`, `issue.plan_id`, `issue.fix_plan_id`, `doc.project_id`, `duplicate-id` |
| G2 | `goal.status`, `project.status`, `project.shape`, `requirement.status`, `plan.status`, `plan.kind`, `issue.status`, `issue.source`, `issue.severity`, `doc.kind`, `doc.status`, `priority`, `review_rounds`, `record-unreadable`, `comment-grammar` |
| G3 | `identifier` (not `<team key>-<digits>`, compared as written; issue rows only) |
| G4 | `approved-without-who-or-when`, `approval-half-written`, `approver-unknown`, `review-half-written`, `reviewed-before-done`, `reviewed-without-a-round`, `more-than-two-rounds`, `documented-before-reviewed`, `bad-timestamp` |
| G5 | `requirement-done-plan-not-done`, `requirement-done-no-plans`, `requirement-open-plan-running`, `requirement-not-closed`, `project-done-requirement-not-done`, `project-done-no-requirements`, `project-not-closed`, `goal-open-project-started`, `goal-done-project-not-done`, `cancelled-parent-live-child`, `issue-open-on-cancelled-work`, `for-human-review-unsound` |
| G6 | `plan-out-of-turn`, `plan-moved-in-unapproved-project` |
| G7 | `reviewer-built-a-plan`, `reviewer-is-not-a-reviewer`, `builder-named-reviewer` |
| G8 | `issue-outside-project`, `fix-plan-outside-project`, `fix-plan-not-a-fix`, `fix-plan-without-issue`, `issue-open-fix-done`, `issue-done-fix-not-done` |
| G9 | `cancelled-no-reason` |
| G10 | `doc-before-review`, `doc-without-tag`, `doc-empty-body`, `superseded-doc-still-live`, `superseded-without-edge`, `doc-prefix-unreadable` |
| C1.a | `project-without-requirement`, `requirement-without-plan`, `plan-without-capability`, `requirement-without-body`, `plan-without-body` |
| C1.b | `plan-dependency-crosses-project`, `plan-dependency-cycle`, `project-dependency-cycle` |
| C3.a | `plan-moved-no-builder`, `plan-open-with-claim`, `plan-done-no-log` |

Rules the `Means:` lines leave implicit:

- One fault, one line. Rows are named by their key (Initiative title, Document id).
- A row with an unknown status fires only its `<level>.status`: it is skipped by the status checks of G4, G5,
  G6, C1.a and C3.a.
- G4: a cancelled project is never `approved-without-who-or-when`; a sent-back project keeps its review stamps
  without `reviewed-before-done`. `bad-timestamp` also covers a row or comment time that cannot be read and a
  guild comment with no created time.
- G5: "finished" is the one rule of 1.8.1. `project-not-closed` skips a sent-back project.
  `goal-open-project-started` skips a complete goal and sent-back projects. A complete goal still open is not a
  breach. An unapplied roll-up shows here and in the moves; applying the moves clears it.
- G6: cancelled plans never fire; a done plan of a project that holds an `approved` comment is excused.
- G7: the builder is the agent of the earliest live claim.
- C1.a counts live children only (stricter than the SQL) and skips draft and cancelled projects. C1.b ignores
  cancelled rows; each loop of any length is one line named by its first identifier, listing all members. G8
  and G10 hold cancelled rows too.
- C3.a `plan-open-with-claim`: the newest claim is newer than the newest `release` or move back to `open`.

**`not_checked`** (a clean result never proves these; reasons in `docs/expectations-linear.md`):
`who-moved-a-status`, `owner-decision`, `move-order` (a cancelled row moves only to reopen; a done project is
not cancelled), `G9` (events), `G11`, `G5.progress-counts-cancelled`, `G5.cancelled-work-listed`, `C2.a`,
`C3.b`, `C3.c`, `C3.d`, `C4`, `C5.a`, `C5.b`, `C6`, `S`, `B1`, `B2`.

---

## 2. Operation map

The Linear counterpart of `kumiai.md` section 2.

| Local operation | Recipe | Who |
|---|---|---|
| insert a goal | 4.1 | project-manager (the orchestrator writes the first) |
| insert a draft project | 4.2 | project-manager |
| propose, approve | 4.3, 4.4 | orchestrator; user in a check-in, orchestrator in a shift |
| stop on a wrong requirement, shape | 4.5, 4.6 | orchestrator |
| insert a requirement, a plan | 4.7, 4.8 | project-manager, strategist |
| claim, log, finish | 4.9 | the builder |
| the roll-up (triggers on Kumiai) | 3.7 | orchestrator |
| retry, file an issue, fix and close issues | 4.10, 4.11, 4.12 | orchestrator, builder, user |
| record review, documentation | 4.13, 4.14 | orchestrator |
| write, link, supersede docs | 4.16, 4.17, 4.18 | librarian |
| events, last check-in, shift records | 4.19, 4.20, 4.21 | orchestrator |
| daily reads, invariants | 4.22, 4.23 | everyone, validate |
| cancel, reopen, close goals | 4.24, 4.25, 4.26 | orchestrator, user |
| import a local board | 4.27 (not supported) | |

---

## 3. Reference

### 3.1 Where each recipe writes which comment kind

On a plan, requirement or finding: `orca linear comment add`. On a Project or Initiative: `save_comment` with
`projectId` or `initiativeId`. The kind, row and writer are in 1.6. A plan reset (stop 4.5, retry 4.10, reopen
4.25) is an orchestrator `release` with `reset: <why>`. A move made or applied by the orchestrator always gets a
`move` comment (4.19). Two gaps stay with the owner: no `reset` kind, no kind for a resumed shift (4.21). A
comment refused for length: shorten the free lines, never the first line.

### 3.2 Attribution and time

- A comment's Linear author is the tool's account; the agent writes its own name as `<agent>`. Nothing enforces
  it.
- `<time>` is the machine clock in UTC, read with the shell line `date -u +%Y-%m-%dT%H:%M:%SZ`, **once per
  call** (all writes of the call share it). Never write a later time, or a time someone states.
- A clock earlier than the newest comment of the row, or plainly off: stop and report it.
- The written time is for display; order is by created time (1.6).

### 3.3 Reasons

A cancel, close, release or stop reason is 1 to 500 characters after trimming, on one line. **Check it before
the write**; refuse a blank or longer one and hand it back. **Never shorten a reason.** Only text a recipe builds
may be cut to 500 (`<KEY> was cancelled: <reason>` of 4.24).

### 3.4 Failure paths

| | Case | Do |
|---|---|---|
| 3.4.1 | not found | report the identifier used. Never create the parent or look in another team. Try the Project URL for a key no tool shows |
| 3.4.2 | validation | fix the word, call once more, never widen it. A refused guild rule is reported |
| 3.4.3 | a status or label the team or workspace lacks | stop and name it with its 0.1 key; never write another. Project statuses are first met at the write. A missing capability label is created first (1.3) |
| 3.4.4 | rate limit | wait 30 seconds or the given time, at most twice; a paged read resumes from its cursor; then report |
| 3.4.5 | not signed in | stop; ask to connect Linear in Orca or sign in with `/mcp`; quote the setup message; never switch tool set |
| 3.4.6 | lost response after a create | never create again before the lookup (3.5) |
| | anything else | report the whole body and stop that step |

### 3.5 Lost response after a create

**Find the row first, create only when absent, never twice.** The key is the parent and the exact title.

| Row | Lookup |
|---|---|
| Initiative | `list_initiatives` `query` `<title>`, compare `name` exactly; two matches stop |
| Project | `list_projects` `query` `<title>`, compare name and Initiative |
| requirement, guild issue | `orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json`, all pages; a finding also by label, `file`, `line` |
| plan | `orca linear list-issues --parent-id <REQ> --limit 100 --json` |
| Document | `list_documents` `project`, exact title |
| comment | the row's comments (`orca linear issue <id> --comments`, or `list_comments`), newest of the kind. Comments are not idempotent |

Send a fresh UUID (`uuidgen`) as `--write-id` with each intended `create`, `save-issue`, `comment add` or
`attach`, the same one on a repeat of that write. Its replay behaviour is unconfirmed, so the lookup stays the
rule. `--include-archived` only settles a lookup that found nothing; say so.

### 3.6 Read, check, write, read back

1. **Read** the row. 2. **Check** the guard the recipe names (a failed guard writes nothing and says which).
3. **Write.** 4. **Read back** (a Project with `get_project`, a comment as its newest match).

A wrong read-back: **stop and report**; never retry blind. Each recipe names the status it expects where Kumiai
would refuse.

### 3.7 Status roll-up: who rolls up, and applying the moves

**Claude works out the moves, the orchestrator applies them, a builder never does.**

**Working them out.** From the rows of 4.22, repeat rounds, each judged on the statuses after the moves already
found, until a round finds none. Plans never move.

| Level | To `in-progress` when | To `done` when |
|---|---|---|
| requirement | `open` and a plan is `in-progress` | `open` or `in-progress` and its plans are finished |
| project (never `for-human-review`, never sent back) | `approved` and a requirement is `in-progress` | `approved` or `in-progress` and its requirements are finished |
| goal | `open`, and a project is `in-progress` (not sent back), or a project is `done` and the goal is not complete | complete and `auto_close` true |

- **Cancelled work never rolls up and never finishes a parent**; a move never cancels or moves a cancelled row.
  A cancelled child counts as finished beside a done one; a parent with only cancelled children is the owner's
  to cancel.
- Never into or out of `for-human-review`; never back to `draft`, `proposed`, `approved`. Unknown statuses never
  move and never move a parent. A standing goal gets no close move. A missed close move shows every time until
  applied.
- Order: requirements, projects, goals, then identifier; one row's two moves keep their order.

**When.** After every recorded result (plan done, issue closed, cancel, review, documentation; a cancel is the
first of the six points of `board-linear.md` § *Roll up the status*) and at session start; a reopen waits for the
next point. **The rows must hold the comments of every candidate Send back** (4.22); otherwise skip any move of a
project with `reviewed_at`, report it, and read again. Over 40 calls (4.22), the roll-up after a result reads only
that Project and its goal, and says so.

**Applying a move** (3.6): read the row (`orca linear issue <REQ>`, `get_project` or `get_initiative`); write only
if it still reads `from`, else skip, report and work the moves out again; write `to` (`orca linear status set`;
`save_project` `state`; `save_initiative` `status`; project `in-progress` is In Progress, goal `in-progress` is
Active, `done` is Completed; a missing status stops, 3.4.3); read back; write the `move` comment (4.19). Repeat
until no move is left. A move listed again after it was applied is reported, never applied a third time. A move
for a project in review is skipped and reported.

### 3.8 Recovery of a multi-write recipe

For 4.4, 4.5, 4.12, 4.14, 4.24: re-read every row the recipe touches (status, record, labels, newest comment of
each kind); finish the missing writes in order, skipping done ones; never repeat the first write (read the newest
comment before writing one again); stop and report anything the recipe cannot explain.

---

## 4. Recipes

| Rule | Detail |
|---|---|
| quoting | every free-text or configurable value in an `orca linear` line is in single quotes (`--title`, `--project`, `--team`, `--to`, `--state`, `--label`, search words); a quote inside is `'\''`; never double quotes. Identifiers, UUIDs, cursors and priority words may stand bare |
| bodies | through `--body-file -` from a heredoc with a quoted word (`<<'BODY'`) that is not a line of the body |
| no real names | no real team key, identifier or name in a recipe |
| answers | orca `--json` answer fields are unconfirmed: name a field by its meaning, never hide a guess |
| failures | 3.4; a create names its lookup (3.5) |

### 4.1 Goal

| Step | Tool and fields | Rules |
|---|---|---|
| look first | `list_initiatives` `query` | exact title: one is the goal (go to 4.2), two stop and ask, none go on |
| create | `save_initiative` `name`, `description` (format of 1.2), `status` `Planned` | no `priority` argument; read back that the record ends the description |
| refused for the workspace plan | | say message e once, then the label fallback of 1.2 (`save_project_label` `name`). Another refusal is reported in its own words, never read as "no Initiatives" |
| make it standing | `save_initiative` `id`, `description` with `markers: <label_goal_standing>` | at create or by the rewrite rule; closes nothing (4.26) |

### 4.2 Project

Read a project with `get_project` (if orca's project answer is proven to carry the description, 0.3 and this
recipe move to orca together).

| Step | Tool and fields | Rules |
|---|---|---|
| look first | `list_projects` `query` | exact name under the Initiative is the answer |
| check the order | `get_project` for each `depends_on` key | write nothing on a self link, a key not found, or a loop of any length (follow the lines project by project) |
| create | `save_project` `name`, `description` (body, blank line, Guild record with empty stamps, `review_rounds: 0`, `depends_on`, `priority`), `state` `Backlog`, `priority`, `addInitiatives`, `addTeams` | key is the answer's `id`; read back; lookup by Initiative and name. Add the goal label in the fallback |
| change a draft | `get_project`, then `save_project` `description` or `patch` | only `Backlog` without the proposed label, only by the project-manager; else stop. No status change |

### 4.3 Propose

| Step | Tool and fields | Rules |
|---|---|---|
| which | `projects_to_propose` (4.22) | never judge "fully written" another way |
| guard | `get_project` | `Backlog` and no `<label_project_proposed>`; otherwise report and go on |
| write | `save_project` `id`, `state` `Backlog`, `labels` (the labels read plus `<label_project_proposed>`) | read back |
| comment | `save_comment` `projectId`, `guild:move orchestrator <time> draft -> proposed` | 3.8 finishes a stop; the label alone makes it `proposed` |

### 4.4 Approve

**The owner's yes is the trigger; no call before it.** Only a check-in with the user's yes this session writes
`user`; a shift writes `orchestrator` where the shift skill allows. Nobody else writes the stamps or `Planned`.
First show `projects_proposed` with requirements and plans, and the `stop_issues` first when above 0.

| Step | Tool and fields | Rules |
|---|---|---|
| guard | `get_project` | `Backlog`, label on, no stamps. Continue states: label on and both stamps set (`approved_at` not later than now) continue at (b); `Planned` with both stamps writes only missing comments. One stamp, or a later `approved_at`, is a stop |
| (a) record | `save_project` `description` with `approved_by`, `approved_at`, `shape` (`single` unless chosen) | the whole description in one write. **"The record write"**, reused by 4.5, 4.6, 4.12, 4.13, 4.14, 4.24, 4.25 |
| (b) status | `save_project` `state` `Planned`, `labels` all read except `<label_project_proposed>` | never an empty list that drops a foreign label |
| (c) comments | `save_comment` twice | line 1 `guild:approved orchestrator <time> <approver>`, line 2 `Approved by <approver>, <time>`; then `guild:move orchestrator <time> proposed -> approved` |

Record first: a stop after it still reads `proposed`; status first would leave an unstamped `Planned` project a
builder could claim. A `Planned` or `In Progress` project with empty `approved_by`, or `Backlog` with the label,
no stamps and a running plan, is an unfinished stop: finish it with 4.5, never approve it.

### 4.5 Stop on a wrong requirement

A builder that finds a requirement wrong builds nothing on it and reports the key and why. The orchestrator then:

| Read state (`get_project`; `list_comments` in continue states) | Start |
|---|---|
| `Planned` or `In Progress`, `approved_by` set | (a) |
| same, `approved_by` empty, no `stopped` comment for this requirement | (b) |
| `Backlog`, label on, no stamps, a plan still running or the `stopped` or move comment missing | (c) |
| anything else | write nothing, report |

| Step | Tool and fields | Rules |
|---|---|---|
| (a) | the record write, `approved_by`, `approved_at`, `shape` empty | first: it stops new claims (4.9 needs `approved_by`) |
| (b) | `save_project` `state` `Backlog`, labels read plus `<label_project_proposed>` | second, so no crash leaves an approval-looking half state |
| (c) | per `In Progress` plan: orca `comment add` `guild:release orchestrator <time> reset: the run stopped on <REQ>`, `status set --to '<status_todo>'`, `guild:move orchestrator <time> in-progress -> open` | done plans stay |
| (d) | one issue by 4.11, source `requirement`, linked to the requirement, `found_by` the builder | stays `open` until the owner answers |
| (e) | `save_comment` `guild:stopped orchestrator <time> <REQ> <why>`, then `guild:move orchestrator <time> in-progress -> proposed stopped: <REQ> is wrong` (`approved -> proposed` when nothing ran) | write only what is missing |

After it, the owner approves again (4.4) and the answered issues close in 4.12 with `user approved`.

### 4.6 Shape of a run

The record write with only `shape` (or a `patch`), by the orchestrator; read back; no status change. `single`:
one builder, one plan at a time (default). `parallel`: at most four builders, each on its own files, each with a
distinct agent name (4.9). `workflow`: a large project run as a workflow.

### 4.7 Requirement

| Step | Tool and fields | Rules |
|---|---|---|
| look first | `orca linear list-issues` `--team`, `--project`, `--limit 100`, all pages | exact title |
| create | `orca linear create` `--team`, `--project`, `--title`, `--body-file -` (requirement and acceptance criteria; `guild-priority: 5` last for guild 5), `--priority` (`urgent`, `high`, `medium`, `low` for 4 and 5), `--state '<status_todo>'`, `--write-id` | no label; the identifier is `<REQ>` |
| rewrite | `orca linear save-issue <REQ>` `--title`, `--body-file -` | only while the project is a draft, else 4.5. Never deleted |

### 4.8 Plan

**Plan body format:** `files: <path>, <path>`, blank line, `# <title>`, then `## Goal`, `## Approach`,
`## Steps` (`1. [ ] <step>` items), `## Verify`, and `guild-priority: 5` last for guild 5.

| Step | Tool and fields | Rules |
|---|---|---|
| look first | `orca linear list-issues --parent-id <REQ>` | exact title |
| labels | `orca linear team labels --team`; `create_issue_label` `name`, `teamId` for each missing capability | never send a missing label |
| create | `orca linear create` `--team`, `--project`, `--parent <REQ>`, `--title`, `--body-file -`, `--priority`, `--state '<status_todo>'`, `--label '<label_kind_build>'` (or fix), one `--label` per capability, `--write-id` | identifier `<PLAN>`; all capabilities required (agents match them for equality) |
| dependencies | `orca linear relation add <PLAN> --related <BLOCKER> --type blocked-by`, read back with `orca linear issue <PLAN> --relations` | direction unconfirmed: the wrong way round is a stop. Same project only (read the blocker's project first); no loop |
| changes (draft only) | `label set` (kind and every capability: it replaces the set), `relation add` or `relation remove`, `save-issue` keeping `files:` | |

### 4.9 Claim, log, finish: the builder's own calls

A builder never moves a requirement, project, issue or Initiative, never writes the record, never rolls up, never
approves.

**Reads.** `get_project` once per run (again only after a stop message). At each claim:
`orca linear issue <PLAN> --comments --relations --json` (all comments), `orca linear issue <REQ> --json`, and
`orca linear issue <BLOCKER> --json` for each blocker.

**Checks in order; a failed check writes nothing.** (a) project `Planned` or `In Progress` with `approved_by` (in
review fails: stop and report). (b) requirement and project not `Canceled`. (c) plan `<status_todo>`. (d) every
blocker `<status_done>` (cancelled is not done; a missing blocker is reported). (e) no live claim: a claim is
**live** unless a newer `release` of the same agent or of `orchestrator`, or a newer `move` ending `-> open`,
ends it (newer by 1.6). If the only live claim is its own, skip to the status write.

| Step | Tool | Rule |
|---|---|---|
| claim | orca `comment add` `guild:claim <agent> <time>` | the comment is the lock, so it goes first |
| tie rule | `orca linear issue <PLAN> --comments` | earliest live claim wins (oldest created time, then smaller id). Lost: `guild:release <agent> <time> lost the claim to <winner>`, stop, report |
| status | `orca linear status set <PLAN> --to '<status_in_progress>'` | |
| read back | same read | `<status_in_progress>` and still its claim; otherwise stop (an earlier claim now seen: write the same `release`) |

Half done: comment there and status open, write the status if earliest, else `release`; status moved and no claim,
write the claim and apply the tie rule. **Never a running plan with no claim, or an open plan with a live claim.**

**Resume:** its own running plan is not re-claimed; continue after the last `log` step. Held by another: stop.
**Log:** one `guild:log <agent> <time> <text>` per finished step, never edited. **Finish:**
`guild:finish <agent> <time> <text>`, then `status set --to '<status_done>'`, then read back; at least one `log`
first. **On a failed check or read-back**, write nothing more and report three lines: `STOP <PLAN>: check <letter
or read-back> failed.`, `Found: <what the read showed>.`, `Written: <nothing, or the one release comment>.` A plan
seen `Canceled` mid-run is reported the same way.

A claim carries no run id, so **the parallel shape must give each builder a distinct agent name** (a run id is an
owner decision).

### 4.10 A failed plan and a retry

A failed plan stays `<status_in_progress>`. The orchestrator writes `guild:failed orchestrator <time> <why>` on it
and files an `execution` issue (4.11) with `plan:` and `requirement:` lines, `found_by` the builder, a `related`
relation, and a title starting with the plan key; the plan is in `plans_stuck` while it is open.

**Retry** when fixed: read the plan (`--comments`), check `<status_in_progress>` (else report); close the issue
(4.12); write `guild:release orchestrator <time> reset: <why>`; `status set --to '<status_todo>'`; then
`guild:move orchestrator <time> in-progress -> open`. A builder claims it again (4.9).

### 4.11 Issues by source

A guild issue is told from a requirement only by `<label_review_finding>`. No roll-up counts it.

| Source | Source label | Filed by | Header lines |
|---|---|---|---|
| `review` | `<label_source_review>` | orchestrator, `found_by` the reviewer | `requirement` if any, `file`, `line` |
| `execution` | `<label_source_execution>` | orchestrator (4.10) | `plan` required, `requirement` |
| `discovered` | `<label_source_discovered>` | the builder, outside its plan | `plan`, `requirement` of its plan |
| `requirement` | `<label_source_requirement>` | only 4.5 | `requirement` required |
| `user` | `<label_source_user>` | orchestrator, `found_by` `user` | `requirement` or `plan` if any |

| Step | Tool and fields | Rules |
|---|---|---|
| look first | `orca linear list-issues` `--team`, `--project`, `--label '<label_review_finding>'`, all pages | filed when title, label, `file` and `line` match |
| create | `orca linear create` `--team`, `--project`, `--title`, `--body-file -` (header lines, blank line, why and how to see it), `--priority` (by severity), `--label` finding, source and severity, `--state '<status_todo>'`, `--write-id` | identifier `<ISSUE>` |
| link | `orca linear relation add <ISSUE> --related <PLAN or REQ> --type related` | only `related`; the header lines are the links that count |

An issue on cancelled work stays `open` and is closed by the orchestrator (`issues_open_on_cancelled_work`).

### 4.12 Fix plans, closing and reopening an issue

Every issue move gets a move comment (4.19).

| Fix plan step | Tool | Rules |
|---|---|---|
| check | `orca linear issue <REQ>`, `get_project` | neither `Canceled`; else report the row to reopen first |
| create | 4.8 with `<label_kind_fix>` | |
| link | `orca linear save-issue <ISSUE> --body-file -` (header lines in order with `fix_plan: <FIXPLAN>` added, text unchanged), `relation add --type related` | read back |
| start | read; `status set --to '<status_in_progress>'`; `open -> in-progress` | must be `<status_todo>` |
| done | read; `status set --to '<status_done>'`; `in-progress -> done` | must be `<status_in_progress>`, fix plan `<status_done>`. A done issue needs `fix_plan` or a reference after the move words (commit, pull request, release, or `user approved` for a `requirement` issue) |

**Drop with a reason** (the one closing form): check the reason; only `open` or `in-progress`; write
`guild:closed orchestrator <time> <reason>`, then `status set --to '<status_canceled>'`, read back, move
`<from> -> wontfix`. A closed issue never gets a fix plan.

**Reopen** a `done` or `wontfix` issue: its project, requirement and plan must not be `Canceled`; write
`guild:reopened orchestrator <time> open`, `status set --to '<status_todo>'`, move `<from> -> open`. Reopening work
never reopens an issue.

**Fix plan in a `Completed` project.** `get_project` must read `Completed` (or `In Progress` with stamps and a
`<status_todo>` requirement: resume at 3). Writes: 1 each fix plan's requirement to `<status_todo>` (first, so the
roll-up cannot finish the project again); 2 `save_project` `state` `In Progress`, labels unchanged (skip if done);
3 the record write clearing `reviewed_by`, `reviewed_at`, `documented_at`, keeping `review_rounds`; 4 move comments
`done -> open` on requirements and `done -> in-progress` on the project. No roll-up between them. A project in
review is never reopened here.

### 4.13 Record the review

Findings are filed first (4.11); the reviewer writes nothing. A second review uses a fresh reviewer, never a
builder, and is round 2; what remains goes to the user.

| Step | Tool | Rules |
|---|---|---|
| reviewer check | plan comments of the validate read | no `claim` by the reviewer's name, else stop (`reviewer-built-a-plan`) |
| read | `get_project` | `Completed`, no `reviewed_at` |
| record | the record write | `reviewed_by`, `reviewed_at` together; `review_rounds` plus one |
| comment | `save_comment` `guild:reviewed orchestrator <time> <reviewer> round <n>` | |

### 4.14 Record the documentation

The librarian writes Documents (4.16); only the orchestrator marks the project. **Check** with `get_project` and
`list_documents`: `Completed`, review stamps set, no `documented_at`, at least one Document (none: report, write
nothing). Skip the librarian only under `board-kumiai.md` § *Close the documentation*, i.e. when every Document was
updated at or after `reviewed_at` (updated time unconfirmed); a sent-back project always gets fresh Documents.
`board-linear.md` § *Close the documentation* picks the form.

**As `done`:** the record write with `documented_at` (the status stays `Completed`; if not, run the roll-up, never
write it by hand); then `guild:documented orchestrator <time> <titles>`; then the roll-up.

**As `for-human-review`:** one `save_project` with `state` `<status_project_in_review>` and `description` with
`documented_at` (and `pull_request_url` if it passes the address rule), no `labels`; read back both. **Refused or
unknown: stop** and say the `in_review` message of 0.6, word for word, with the configured name; never pass on the
tool text, write another status or use a label. Then `save_comment` the `documented` comment and
`guild:move orchestrator <time> done -> for-human-review`. A repeat that finds the status and stamp set writes only
missing comments. **At recovery, before looking for Send backs**, a project in `projects_for_human_review` whose
newest move is not `done -> for-human-review` gets that comment (and `documented` if missing), reading first.

**Address rule** (as `board-kumiai.md`): an `https` address with a host, no space or control character, no `@` in
the host, at most 500 characters. Otherwise leave it out and report why. Never send it empty; never build, guess or
open one.

#### Sent back (the owner's Send back)

The owner sets `In Progress` and writes a `Send back:` comment; **the guild never sends back itself.** The project
is then in `projects_sent_back` (needs Project comments) and the roll-up leaves it. The take-in, only in the
check-in or shift that finds it: read the project and comments, check it is still sent back. The reason must come
from a team member or the signed-in user; another author is reported "not from the owner" and ignored. With no
accepted reason, take it in with "no reason written" and tell the user (a shift lists it).

| Write | When | Rule |
|---|---|---|
| 1 issue | at once | 4.11, source `user`, `found_by` `user`, lookup by title first. The strategist makes the fix plan later |
| 2 requirement | a fix plan exists and `review_rounds` below 2 | each fix plan's `<status_done>` requirement to `<status_todo>`, move `done -> open` |
| 3 move comment | same | `guild:move orchestrator <time> for-human-review -> in-progress sent back by owner: <reason>` |
| 4 record | same | clear `reviewed_by`, `reviewed_at`, `documented_at`; keep rounds and approval |

With `review_rounds` 2, writes 2 to 4 are not made: list the project, its issues and the reason for the owner, and
never close an issue to pass the cap. The record comes last because it takes the project out of the list; a stop
between 3 and 4 shows as `reviewed-before-done` and a repeat writes only the record. A project not `In Progress` is
never taken in.

### 4.15 Tools the plugin no longer uses

Not applicable on Linear.

### 4.16 Doc write

The librarian writes Documents with MCP; it never moves a status or sets `documented_at`. A Document written
before the review is `doc-before-review`.

| Step | Tool and fields | Rules |
|---|---|---|
| title | | build by 1.7 and check it before writing; never write a refused title; shorten only after the prefix |
| keywords | `list_documents` with `project` and with no filter | count existing keywords; reuse before inventing |
| look first | the Project's Documents | exact title; **two matches: stop** |
| Project | | the Linear Project of the documented project; none fits: stop. Never the team, a wrong Project, or a Project description |
| write | `save_document` create `title`, `content` (Status line, Author line, blank line, body), `project`; update `id`, `content` keeping unchanged lines | read back title and first two lines; keep the returned address; a title change updates the `## Links` lines naming it |

Status words: `current` or `draft` (no line reads `current`); `superseded` comes from the `Superseded by:` line;
`rejected` only by the owner. Linear history keeps earlier text (unconfirmed).

### 4.17 Links between docs

A link is a `## Links` line (1.7) with `relates-to`, `refines`, `depends-on` or `contradicts`; never `supersedes`,
and never to a plan or issue. Symmetric relations go on both Documents, directed ones on the source; source first.
Add or remove with `get_document` then `save_document` (`id`, `content`), lines above unchanged, the section made at
the end when missing, an existing line not written twice; 3.8 finishes a stop. Finding: orphans have `link_count`
0; neighbours are its link lines and Documents holding its address; related ones share title keywords
(`list_documents` `query` `<keyword>`). One hop, no traversal.

### 4.18 Supersede a doc

Never delete. The librarian writes both: (1) the new Document gets `Supersedes: <old address>`; (2) the old gets
`Superseded by: <new address>` and `Status: superseded`. Read back each. No comment on Documents (unknown support; a
gap for the owner). A stop between is `superseded-doc-still-live` (finish the old side); an unclaimed
`Superseded by:` is `superseded-without-edge` (write the new side).

### 4.19 Move comments (the event feed)

**Every move the orchestrator makes or applies** (roll-up and cancels included) gets
`guild:move orchestrator <time> <from> -> <to>` (optional reason) on the row: orca `comment add` on an issue,
`save_comment` with `projectId` or `initiativeId` otherwise. Builder claims, logs and finishes have their own kinds.
Read the newest `move` first: an identical one means it is recorded. Recent activity (`recent_changes`) is not a
full history: hand moves in Linear show only by updated time.

### 4.20 Last check-in

A comment on an Initiative; **nothing in `.guild/`.** Read at the start, write last.

| Rule | Detail |
|---|---|
| write on | the Initiative of the goal worked on; several: highest priority, then first title alphabetically; none: the first live goal of `goal_progress`. **No Initiative: nothing written** |
| read | newest match over all guild Initiatives (`list_initiatives`, then `list_comments` `initiativeId`, all pages) |
| label fallback | comments on the goal's first Project (`projectId`) |
| per person | kind matches, agent `orchestrator`, author is the signed-in user (`get_user` `me`). Cannot tell: **stop and ask** |
| the mark | the time in its line. None, no ISO time, or later than now: no mark, read everything; a future mark is reported and kept without the user's word |
| write | `save_comment` `initiativeId`, `guild:fact:last-checkin orchestrator <time> <facts>`, after the summary; nothing after it. Read first on a repeat |

### 4.21 Shift records

Two facts on an Initiative, with the rules of 4.20.

| Rule | Detail |
|---|---|
| id | `SHIFT-<YYYYMMDDTHHMMSSZ>` of the start, the same compact time as the branch `guild/shift-<compact time>` |
| open shift | a start with no end of the same id (read all, paired by id). **Never start a second**: report it |
| start, end | the `fact:shift-start` and `fact:shift-end` formats of 1.6 |
| resume | reads `max_projects` and `max_minutes` from the open start; writes no comment; ends with the open id |
| stall counter (unconfirmed) | a new orchestrator `log` comment on the Initiative, text `shift <id> stall <n>`; read the newest for the open id, none is 0 |
| repeat | read the newest match before writing again |

### 4.22 Daily reads

Never write. Read the rows, work out the lists of 1.8. The question to list table:

| Question | Answer |
|---|---|
| numbers | `brief.facts` |
| missing work on drafts | `goals_without_projects`, `projects_without_requirements`, `requirements_without_plans`, `plans_without_capabilities` |
| to propose, waiting for the user | `projects_to_propose`, `projects_proposed` |
| build now, waiting, running, stuck | `projects_ready`, `plans_ready`, `plans_blocked`, `plans_running`, `plans_stuck` |
| review, document, human review | `projects_to_review`, `projects_to_document`, `projects_for_human_review`, `projects_sent_back` |
| goals | `goals_complete`, standing goals, `goal_progress` |
| progress, cancelled | `project_progress`, `requirement_progress`, the cancelled work list |
| issues | `open_issues`, `issues_without_fix`, `issues_open_on_cancelled_work` |
| what moved | `recent_changes` |
| library | `docs_current` |
| breaches | 4.23, validate read only |

**Only the guild's rows.** A row not kept is never listed, written or reported.

| Rows | Read | Keep |
|---|---|---|
| Initiatives | `list_initiatives`, all pages; `get_initiative` if no description | description holds a `guild-goal-record` fence |
| Projects | `list_projects` `initiative` per kept Initiative (fallback: `team`), all pages; `get_project` if the description is missing or lacks a record at the end | description ends with a Guild record; `Completed` ones too |
| Issues | `orca linear list-issues --team '<team>' --project '<project>' --limit 100 --json` per kept Project, all pages; never the whole team | all |
| Documents | `list_documents`, all pages; `get_document` `id` for each kept one's text | its Project is kept; with no Project, only if its title reads by 1.7 |

| Read | Adds | Answers |
|---|---|---|
| daily | comments and relations of each plan not `Done` or `Canceled` (`orca linear issue <PLAN> --comments --relations`); Project comments of each **candidate Send back** (`list_comments` `projectId`, `orderBy` `createdAt`); the description of each guild issue and of rows listed without one (`orca linear issue <KEY>`) | everything but breaches. **Never report `breaches` or `ok`** |
| validate | the comments of each `Done` plan and cancelled issue row, of each kept Project, and of each cancelled goal | breaches too. Run before 4.13, after a shift's last move, and on request |

A **candidate Send back** is a kept Project in `In Progress` with a value on its `reviewed_at` line (the only record
read the session makes for choosing). Pass all Project comments, plain `Send back:` ones included. A Project in
review needs no comments on a daily read. Other comments are read only when a question needs them.

**What moved:** per kept Project, `orca linear list-issues --team --project --updated-at <mark> --json` (form
unconfirmed), then those rows' comments.

**Call count:** count before reading (one per page, plan read, missing description, candidate, Document; the
validate read adds one per `Done` plan, cancelled row, other Project, cancelled goal) and say how long it takes.
**Over 40 calls**, the roll-up after a result reads only that Project (issues, open plans with comments and
relations, description, comments if a candidate), its goal and the goal's other Project list rows, says
`Read only <project>: the full read is over 40 calls.`, and uses only `moves` and `projects_sent_back`. The full
read still runs at session start and for validate.

**Direct reads:** `list_initiatives` / `list_projects` / `list_documents` with `query` (no combined search; filter
doc kind by title prefix); `orca linear search '<words>'`; `orca linear issue <KEY> --comments`; `get_project`,
`get_initiative`, `get_document`. Never `--include-archived` on a daily read. A failed read resumes from its cursor;
lists are worked out only on a complete read.

### 4.23 Breaches (the invariants)

Work out the breaches of 1.8.4 and report `breaches`, `checked`, `not_checked`, `ok` **from the validate read only**
(without its comments the checks invent faults and miss a reviewer who built a plan). Human review is read from the
status alone. Report each breach with its row; never work around one. Assertion texts are in
`docs/expectations-linear.md`. No fingerprint exists: compare two results of these checks.

### 4.24 Cancel work, with a reason

Cancelled, never renamed or left open; **only the orchestrator or the user cancels.** The reason is checked first
(3.3) and never cut.

| Rule | Detail |
|---|---|
| per row | `cancelled` comment, then the status, then a `<from> -> cancelled` move comment |
| rows | top down: the row, then its live children (a goal's projects not `Completed` or `Canceled`, a project's requirements and plans, a requirement's plans). **Done children stay done** with what is below |
| children's comment | `guild:cancelled orchestrator <time> by <KEY>: <reason>` |
| plan, requirement | orca `comment add`, `status set --to '<status_canceled>'`, read back |
| project | `get_project`; `save_comment`; **one** `save_project` `state` `Canceled`, labels without `<label_project_proposed>`; read back (with the label it would read unknown) |
| goal | `save_comment` `initiativeId`; the record write with `<label_goal_cancelled>` in `markers` (replacing a standing marker, noted on a second comment line `Standing goal: restore <label_goal_standing> on reopen`); then its projects. The status stays |

Then work out `issues_open_on_cancelled_work` and close each by 4.12 with `<KEY> was cancelled: <reason>` cut to
500; report the count. Left alone: issues on `Completed` projects, `done` or `wontfix` issues, and issues tied to a
cancelled plan only as its fix plan.

Refused: a row `Done` or `Canceled`, a `Completed` goal. A running plan may be cancelled and keeps its claim. A
project in review or sent back: only in a check-in on the user's word; **never in a shift**. A halfway cancel shows
as `cancelled-parent-live-child`; finish by 3.8. A cancel never removes a dependency: report blocked plans
(`--relations`) and projects whose `depends_on` names the cancelled one; the owner decides. Then run the roll-up.

### 4.25 Reopen

Only the row's own level; the orchestrator or the user. Status first, then `reopened` and move comments (a plan
first gets the `release`). **A project writes its record first**, so a `Backlog` project never holds old stamps.
Nothing below reopens.

| Level | Writes | Result |
|---|---|---|
| cancelled goal | the record write: remove `<label_goal_cancelled>`, restore `<label_goal_standing>` if the cancel comment says so | its status reads again |
| closed goal | `get_initiative` (must be `Completed`), `save_initiative` `status` `Active` if a project runs or is done, else `Planned` | `reopened` `in-progress` or `open`, move `done -> ...`; may close again |
| project | `get_project` (must be `Canceled`), the record write clearing approval, review and documentation stamps, `save_project` `state` `Backlog` with labels minus the proposed label | a `draft`; `reopened` `draft`, move `cancelled -> draft` |
| requirement | `status set --to '<status_todo>'` | plans stay cancelled |
| plan | `guild:release orchestrator <time> reset: the plan was reopened`, `status set --to '<status_todo>'` | old claim ends |

Read the parent first: refused while it is `Canceled` (reopen it first) or done (a `Completed` project or goal, a
`<status_done>` requirement); name it and stop. A `Completed` project returns by a fix round (4.12). Closed issues
reopen only by 4.12. Projects in review or sent back are never reopened by the guild.

### 4.26 Goals that close, and standing goals

A goal is complete by 1.8.1. The orchestrator applies its close move (3.7) only with `auto_close` true. A standing
goal is never closed by the guild but stays in `goals_complete` ("this looks complete, close it by hand if you
agree"). The owner may close any goal by setting `Completed`; read it first. Reopening keeps the marker.

### 4.27 Import a local board

Not applicable on Linear: not supported.

---

## 5. Things not to do, and known limits

- Do not edit `kumiai.md`, `queries.md` or any local or Kumiai text for Linear: this page is the only Linear text.
- Initiatives are proven only by a create; `<status_project_in_review>` only by the first write into it (4.14).
  No tool lists Project or Initiative statuses.
- Mark done and Send back are the owner's acts in Linear; a Send back is seen only with Project comments.
- Recent activity is not a full history. No write is atomic and Linear refuses none: 3.8 finishes, 1.8.4 shows
  leftovers.
- No kind for a resumed shift; the stall counter is unconfirmed.
- Builders sharing an agent name cannot be told apart (4.9).
- Documents have no status, kind or usable comments: text lines and the title prefix carry them.
- Unconfirmed: every `orca linear` answer field (Orca had no Linear connected; the Orca steps are untested); MCP
  Documents, `get_user`, issue comments, relations, milestones, and the description size limit.
