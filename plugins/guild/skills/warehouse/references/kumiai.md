# The warehouse on Kumiai: the same board, served as tools

Load this page when `.guild/config.yaml` says `backend: kumiai` (0.1); otherwise read `queries.md`
and write SQL. Section numbers are fixed: other files cite them. This page mirrors `queries.md` by
operation, not by number.

Kumiai serves the guild model (goal, project, requirement, plan; cancelled work; goals that close by
themselves) as MCP tools on a server named `kumiai`, speaking **contract 4.x**
(the guild contract document of the Kumiai server repository). Its Postgres enforces the local rules. The
user approves a **project** once; a plan has no approval; builders move their own plans. Contract
4.1 adds the project status `for-human-review` (3.5); 4.2.0 adds `close_issue`, `reopen_issue` and
issues closed by a cancel (4.24). The workspace needs no upgrade from the plugin. The
migration guides ship with guild plugin 11.6.1.

Tools are written by bare name. Every call takes `workspace` except `whoami`, `list_workspaces` and
`create_workspace`; every write takes `actor`. The tables below leave both out. Never call a tool
this page does not name; never call the board and card tools of Kumiai's web app.

---

## 0. Preamble

### 0.1 Which backend and which workspace

Read `.guild/config.yaml` by key line: skip lines whose first non-blank character is `#`, accept
indentation and no space after the colon, strip the carriage return, a trailing comment and quotes.
`backend:` is top level; `workspace:` sits in the top-level `kumiai:` block.

| Config | Result |
|---|---|
| no file, or neither `backend:` nor a `kumiai:` block | `local`; nothing here applies |
| file exists but cannot be read | stop; never hide the read error (no `2>/dev/null`) |
| `backend:` `local` or `kumiai`, exactly, case-sensitive | that backend |
| any other value (`Kumiai`, `cloud`, empty) | stop, naming the value |
| a `kumiai:` block with no `backend:` line | stop and ask the user; never fall through to local |
| `kumiai` with `kumiai.workspace` empty or more than one word | stop; the user fixes the config |

The workspace id comes from `kumiai.workspace` only. Never guess it.

| Connection | Callable name |
|---|---|
| the guild plugin's `.mcp.json` | `mcp__plugin_guild_kumiai__<tool>` |
| `claude mcp add --scope project kumiai ...` | `mcp__kumiai__<tool>` |
| the claude.ai connector | `mcp__claude_ai_kumiai__<tool>` |

- No tool under any prefix: stop and say so. Never fall back to `tursodb` (a local write lands on a
  board nobody reads). The user installs the plugin and signs in with `/mcp`, or adds the server at
  project scope.
- One prefix for the whole run, never mixed. If several prefixes have tools, call `whoami` (the team)
  and `list_workspaces` on each and use the one whose list holds the workspace id. None, or more than
  one: stop and name the prefixes.

### 0.2 The rules that replace the local ones

| Rule | Detail |
|---|---|
| no hex, no SQL, no `PRAGMA` | free text is a plain JSON string, written as is; references are enforced (a missing parent is `NOT_FOUND`); results are JSON, read by field name; every `v_*` view is `read_view` |
| one call is one transaction | it lands whole or not at all, including `create_plan`, `supersede_doc`, `stop_project` |
| `actor` on every write | your member name (`orchestrator`, `strategist`, `developer-svelte`, `user`), at most 64 characters; a label, not a permission. A builder claims and finishes with its own name |
| keys come from the server | `GOAL-`, `PROJ-`, `REQ-`, `PLAN-`, `ISSUE-` plus three digits, per workspace; a doc uses its `slug`. Read the key off the create result. Foreign-key fields take keys |
| a lost response is not a failed write | after a timeout or `INTERNAL` on a create, `list` by parent and title first. Never retry a create blind |
| unknown arguments | `VALIDATION`, never dropped |
| patch semantics | `update_*` and `upsert_*` keep left-out fields; `null` clears a nullable one |
| timestamps | ISO-8601 UTC, ending in `Z` |
| errors | MCP tool errors whose text is JSON with `code` and `message` (0.4) |

### 0.3 Reading: read_view, get, list

| Tool | Needs | Optional | Returns |
|---|---|---|---|
| `read_view` | `view` | `where`, `order_by`, `limit`, `offset` | `rows`, `next_offset` |
| `list` | `type` (section 1) | `where`, `order_by`, `limit`, `offset` | `rows`, `next_offset` |
| `get` | `type`, `key` | | the row; a plan adds `capabilities` and `depends_on`, a project adds `depends_on` |

- `where`: column to a scalar (equals), an array (in), or an object with `op` (`=`, `<>`, `<`, `<=`,
  `>`, `>=`, `like`, `is_null`, `not_null`) and `value`; ANDed. Match empty with `is_null`; a `null`
  value is `VALIDATION`.
- `order_by`: list of objects with `col` and `dir` (`asc` default, `desc`).
- `limit` at most 500 (default 200). **Page until `next_offset` is `null`**: one page is not the
  whole answer.
- Writes and `get` return the row, with the guild key repeated as `key`. Flags read `0` or `1`.

### 0.4 Errors and guarded moves

| Code | Means | Do |
|---|---|---|
| `NOT_FOUND` | key, slug or parent missing | report; never create the parent to make it pass |
| `VALIDATION` | a check, an enum, an unknown column or argument, or a schema rule (a plan starting in an unapproved project, a reviewer who built a plan) | fix the input, never widen the word; report a schema rule as a refusal |
| `CONFLICT` | `expect_status` mismatch, uniqueness clash, a refused move (done row cancelled, live row under a cancelled parent, reopen under a cancelled parent, in-progress goal back to `open`), or a deadlock (message says nothing was written, retry) | nothing written. Re-read the row and decide; a deadlock is retried once or twice, then reported |
| `FORBIDDEN` | workspace not your team's | stop: wrong board in the config |
| `UNAUTHENTICATED` | sign-in missing or expired | stop; the user logs in with `/mcp` |
| `INTERNAL` | server failed | look before retrying: `get` for an update, `list` by parent and title for a create |

A guarded move is one call with `expect_status` (expected) and `status` (new); `CONFLICT` means
someone moved it first. `propose_project` and `approve_project` guard themselves. `update_goal`
with `status` `open` on an open goal is a no-op.

### 0.5 Status words and priority

| Level | Statuses | Notes |
|---|---|---|
| goal, requirement, plan | `open`, `in-progress`, `done`, `cancelled` | stored `todo` reads `open`; `update_plan` accepts `todo`. Never create a row `cancelled` (4.24). What each level cancels from and reopens to: local `references/schema.md`, *Statuses* |
| project | `draft`, `proposed`, `approved`, `in-progress`, `done`, `cancelled`; 4.1 or later `for-human-review` | `for-human-review` is not done, not ready, not in `v_projects_to_review` or `v_projects_to_document`, not lost. Web app words: `backlog` and `todo` read `draft`, `blocked` reads `in-progress` |
| issue | `open`, `in-progress`, `done`, `wontfix` | drop an issue only as 4.12 says |

- A builder moves only its own plans (`claim_plan`, `log_plan`, `finish_plan`). The orchestrator
  moves everything else. Only the user approves. `check_invariants` checks this afterwards; the server refuses only a plan leaving `open`
  in an unapproved project and a reviewer who built a plan.
- Priority 1 (highest) to 5 on goals, projects, requirements, plans. An issue has `severity`.

### 0.6 Version check

The first skill of a session calls `whoami` (no `workspace`, no `actor`) before any other call; the
answer holds `user`, `team`, `contract`. **Then apply the version rule once, by reading the value.**
Never pass the server's text to a shell command. This section is the one place that holds the rule.
Skills state the short form ("needs a Kumiai 4.x server") and point here.

**Reading `contract`.** It must be a string. The major is the run of digits before the first dot (or
the whole value); a value that does not start that way is unreadable. The minor is the run of digits
after the first dot, read only when the whole value is `major`, `major.minor` or
`major.minor.patch`, optionally followed by a suffix that starts with `-` or `+` (`4.2.0-rc.1`).
Otherwise the minor cannot be read (`4.x`). Compare numbers as numbers, never as text: 4.10.0 is later
than 4.2.0.

| `contract` | Result | finish-as, close-as |
|---|---|---|
| major 4, minor 2 or higher | accept | `for-human-review`, `close-issue` |
| major 4, minor 1 | accept | `for-human-review`, `update-issue` |
| major 4, minor 0, or a minor that cannot be read | accept (the safe side) | `done`, `update-issue` |
| any other value | refuse: stop and show the message below; never guess | |

Refusal messages (`{c}` is the value as the server sent it):

- Major 3: "This guild plugin needs a Kumiai 4.x server and the server reports `{c}`: use a Kumiai
  4.x server, or install the guild plugin 11.2 line for a 3.x server."
- Major 1 or 2: "This guild plugin needs a Kumiai 4.x server and the server reports `{c}`, the older
  model where a plan needs its own approval (and, before 2, tasks). Upgrade the server."
- Major 5 or higher: "This guild plugin needs a Kumiai 4.x server and the server reports `{c}`, which
  is newer than this plugin understands. Update the guild plugin."
- Major 0, missing, not a string, or unreadable: "The Kumiai server returned a contract version I
  cannot read (`{c}`). This guild plugin needs a Kumiai 4.x server."

- **finish-as** is how a reviewed, documented project is finished (4.14). **close-as** is how an
  issue is dropped (4.12). A page that closes no issue reads only finish-as.
- Report the contract once: "Kumiai contract 4.2.0: finished projects wait for human review, issues
  are closed with a reason", "Kumiai contract 4.1.0: finished projects wait for human review" or
  "Kumiai contract 4.0.0: finished projects end done".
- The first answer holds for the session; a later `whoami` changes nothing. A skill started by another
  takes its answer; validate runs the gate after its own `whoami`.
- The facts come only from this session's `whoami`: never the plugin version, a config key or a guess,
  and never written to `.guild/config.yaml` or `guild_state`. A refused call that used the status is
  reported (4.14), never retried with guesses.
- A minor above 0 may add tools: use only those named here.
- A local board never calls `whoami`: finish-as is `done`, and issues close with `board-sql.md`
  § *Close or reopen an issue*.
- `UNAUTHENTICATED`: stop, `/mcp`. A board with guild 10 data is not converted: new workspace, or
  import a local board into an empty one (4.27).

---

## 1. Kumiai names against local names

| Table (`type`) | Key | Notes |
|---|---|---|
| `goal` | `GOAL-001` | `success_criteria`, `auto_close` (default true) |
| `project` | `PROJ-001` | `approved_by`, `approved_at`, `shape`, `reviewed_by`, `reviewed_at`, `review_rounds`, `documented_at`, `depends_on`; 4.1 or later `pull_request_url` |
| `requirement` | `REQ-001` | `project` required |
| `plan` | `PLAN-001` | `kind` `build` or `fix`; no approval, no agent |
| `plan_capability`, `plan_dependency` | (plan, capability), (plan, depends_on) | |
| `project_dependency` | (project, depends_on) | written through `depends_on` of the project tools |
| `plan_log`, `event` | integer `id` | append only |
| `issue` | `ISSUE-001` | `project` required |
| `doc`, `doc_tag`, `doc_revision` | `slug` | |
| `knowledge_edge` (local `doc_edge`) | (rel, from, to) | the guild links docs only |
| `guild_state` | `key` | |

Foreign-key columns (`project_id`, `requirement_id`, `plan_id`, `fix_plan_id`) hold guild keys.

---

## 2. Operation map

| Operation | Call | Who | Recipe |
|---|---|---|---|
| insert a goal | `create_goal` | project-manager, written by the orchestrator | 4.1 |
| insert a project (`draft`) | `create_project` | project-manager | 4.2 |
| a fully written draft moves to `proposed` | `propose_project` | orchestrator | 4.3 |
| the user approves a project | `approve_project` | user | 4.4 |
| a requirement is wrong, the run stops | `stop_project` | orchestrator | 4.5 |
| choose how a run is staffed | `update_project` with `shape` | orchestrator | 4.6 |
| insert a requirement | `create_requirement` | project-manager | 4.7 |
| insert a plan with capabilities and dependencies | `create_plan` | strategist | 4.8 |
| claim a plan | `claim_plan` | the builder | 4.9 |
| log a plan | `log_plan` | the builder | 4.9 |
| finish a plan | `finish_plan` | the builder | 4.9 |
| retry a failed plan | `create_issue` (execution), later `update_plan` | orchestrator | 4.10 |
| file an issue | `create_issue` | orchestrator for the reviewer, builder, user | 4.11 |
| link a fix plan and close an issue | `create_plan` (fix), `update_issue` | orchestrator | 4.12 |
| drop an issue with a reason, take it back | `close_issue`, `reopen_issue` (close-as `close-issue`), else `update_issue` | orchestrator, user | 4.12 |
| record the review | `update_project` with the review fields | orchestrator | 4.13 |
| record the documentation | `update_project` with `documented_at`, and `status` `for-human-review` when finish-as says so | orchestrator | 4.14 |
| write a doc with tags | `upsert_doc` | librarian | 4.16 |
| link and unlink docs | `link`, `unlink` | librarian | 4.17 |
| supersede a doc | `supersede_doc` | orchestrator | 4.18 |
| an event by hand | `record_event` | orchestrator | 4.19 |
| the last check-in mark | `get_state`, `set_state` | orchestrator | 4.20 |
| the daily reads | `read_view`, `list`, `get`, `search` | everyone | 4.22 |
| the invariants of `guild/expectations.md` (guild repository) | `check_invariants`, `fingerprint` | validate | 4.23 |
| cancel work, with a reason | the four `update_*` calls with `status` `cancelled` and `reason` | orchestrator, user | 4.24 |
| bring cancelled work back | the same calls with the reopen word; `remove_plan_dependency` | orchestrator, user | 4.25 |
| a standing goal, a goal the board closes | `create_goal`, `update_goal` with `auto_close`; `v_goals_complete` | orchestrator | 4.26 |
| a local board into an empty workspace | `import_guild` | the user | 4.27 |

---

## 3. Reference

### 3.1 Status roll-up

Triggers roll status up and write the events. Never write these moves by hand.

| When | Then |
|---|---|
| a plan goes `in-progress` | requirement `in-progress`; project `approved` to `in-progress` (never from `draft` or `proposed`); goal `open` to `in-progress` |
| a plan goes `done` or `cancelled` | requirement `done` when at least one plan is done and all are done or cancelled |
| a requirement goes `done` or `cancelled` | project `done` (from `approved` or `in-progress`) by the same rule |
| a project goes `done` or `cancelled`, or gets `documented_at` | goal `done` when complete and `auto_close` is true (4.26) |

- A roll-up never cancels a row or moves a cancelled one; children all cancelled finish nothing (the
  owner cancels the parent). Progress totals leave cancelled work out (3.4).
- A roll-up never moves a project into `for-human-review` (only 4.14 does).
- `claim_plan` is `CONFLICT` (nothing written) unless the plan is `open`, the project is `approved`
  or `in-progress`, neither requirement nor project is cancelled, and every dependency is `done`.

### 3.2 plan_log

Append-only notes (`id`, `plan_id`, `ts`, `agent`, `entry`): how an interrupted run resumes. Read
with `list` type `plan_log`, ordered by `ts` then `id`.

### 3.3 issue

| Field | Values |
|---|---|
| `source` | `review`; `execution` (a plan failed; it stays `in-progress`, in `v_plans_stuck`); `discovered` (outside a plan; not stuck); `requirement` (a requirement is wrong; project back to `proposed`); `user` |
| `severity` | `critical`, `major`, `minor`, `nit` |
| `status` | `open`, `in-progress`, `done`, `wontfix` |

Enforced: `project` required; `execution` names its `plan`, `requirement` its `requirement`; a named
requirement or plan sits under the project; `done` needs `fix_plan` or a non-blank `fix_ref`
(`user approved` for a requirement issue). A `wontfix` issue is never open, never counted as open,
never gets a fix plan. On 4.2.0 or later a cancel also closes issues (4.24); below it, a `wontfix`
issue was closed by hand.

### 3.4 Views

Every view has the columns of the local view of the same name, in the guild's status words.

| Group | Views |
|---|---|
| define | `v_goals_without_projects`, `v_projects_without_requirements`, `v_requirements_without_plans`, `v_plans_without_capabilities`, `v_projects_to_propose` |
| approve | `v_projects_proposed` (`stop_issues` above 0: a builder stopped the run) |
| execute | `v_projects_ready`, `v_plans_ready`, `v_plans_blocked`, `v_plans_running`, `v_plans_stuck`, `v_plan_waits`, `v_unfinished_deps` |
| after the work | `v_projects_to_review`, `v_projects_to_document`, `v_goals_complete` (last column `auto_close`) |
| progress | `v_goal_progress` (+`projects_cancelled`), `v_project_progress` (+`requirements_cancelled`), `v_requirement_progress` (+`plans_cancelled`) |
| records | `v_open_issues`, `v_issues_without_fix`, `v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn` |
| library | `v_doc_current`, `v_doc_neighbors`, `v_doc_related`, `v_doc_tags` |
| feed | `v_recent_activity`, `v_brief` |

- Always empty: `v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn`.
- `v_plans_ready` is the dispatch set (open plans of an approved or running project, own and project
  dependencies done). Cancelled work is never in it or `v_plans_blocked`, and leaves the counts of
  `v_brief` and the open, ready and `without` views. `v_brief` has no `work_cancelled` fact.
- Gone: `v_plans_pending_approval`, `v_coverage_due`, every 1.x view.

**4.1 or later only** (read only when finish-as is `for-human-review`; 4.0.0 answers `VALIDATION`):

| What | Detail |
|---|---|
| `v_projects_for_human_review` | oldest first; `id`, `goal_id`, `priority`, `reviewed_at`, `documented_at`, `pull_request_url`, `waiting_since` (latest `moved` to the status), `title` |
| `v_goal_progress.projects_for_review` | a waiting project counts in `projects_total`, not `projects_done`; missing reads 0 |
| `v_project_progress` | a waiting project sorts between running and done |
| `v_unfinished_deps.dep_status` | `for-human-review`: dependents stay blocked |
| `v_brief` fact `projects_for_human_review` | 27 facts on 4.1+, 26 on 4.0.0: never quote a fixed count |
| `v_goals_complete` | never lists a goal holding a waiting project |

### 3.5 A project that waits for human review (Kumiai 4.1 and later)

Projects only. Use only when finish-as is `for-human-review`. The local board has none of it.

| Rule | Detail |
|---|---|
| Entry | `update_project` `status` `for-human-review`, only from `done`, with `reviewed_by`, `reviewed_at`, `documented_at` set once applied; made once, in the call that stamps `documented_at` (4.14). `CONFLICT` when the goal is `done` or `cancelled` or a requirement or plan is live. A `reason` is `VALIDATION`. The board never enters it alone |
| Frozen | nothing under it is added, moved, claimed, finished, cancelled or reopened; `stop_project` is `CONFLICT`; stamps cannot be cleared. The guild writes nothing to it and spawns no agent |
| Owner's exits | Mark done (`status` `done`); Send back (`status` `in-progress` with a `reason` of 1 to 500 characters: stamps cleared, `review_rounds` and approval kept, one `sent-back` event); cancel with a `reason`. The guild never makes the first two, never sends the stamps as `null` (ISSUE-096), and cancels only on the word of the user present |
| `sent-back` event | subject `project`, payload `reason` (object or JSON string). Only the board writes it. Newest: `list` type `event`, `where` `subject_type`, `subject_id`, `verb` `sent-back`, `order_by` `id` `desc`, `limit` 1. Detected by event ids only |
| Not done | not complete for its goal; dependents stay blocked (`claim_plan` names it) |
| `pull_request_url` | https, a host, no space or control character, no `@` in the host, at most 500 characters. Sent only when the owner gave one, never `null`, never built; an address failing any part is left out. `null` clears, omitted keeps |

---

## 4. Recipes

"Needs" are required fields; "Optional" the others the guild uses.

### 4.1 Goal

| Action | Tool | Needs | Optional | Rules |
|---|---|---|---|---|
| create | `create_goal` | `title`, `success_criteria` (never empty) | `body`, `priority`, `auto_close` | |
| close by hand | `update_goal` | `key`, `status` `done`, `expect_status` `in-progress` | | for `auto_close` false, after `v_goals_complete` lists it; read the goal first (4.26) |

### 4.2 Project

| Action | Tool | Needs | Optional | Rules |
|---|---|---|---|---|
| create | `create_project` | `goal`, `title` | `body`, `priority`, `depends_on` | starts `draft`; `depends_on` must be `done` first; loop or self link refused |
| edit a draft | `update_project` | `key`, `expect_status` `draft` | any field | `depends_on` replaces the list; omitted keeps. Only a `draft` is ever rewritten. `reason` is only for a cancel or a Send back |

### 4.3 Propose

`read_view` `v_projects_to_propose` (a requirement, a plan under each, a capability on each), then
`propose_project` with `key`. `CONFLICT` when not `draft` or not fully written: re-read, move on.

### 4.4 Approve

| Action | Tool | Needs | Optional | Rules |
|---|---|---|---|---|
| read | `read_view` | `view` `v_projects_proposed` | | show requirements and plans (`list`); show `stop_issues` first when above 0 |
| approve | `approve_project` | `key` | `approved_by` (default `actor`), `shape` (default `single`) | `actor` and `approved_by` `user`, only on the user's yes. Sets `approved`, `approved_by`, `approved_at`, event `approved`. `CONFLICT` unless `proposed` |

After a stop, close the answered requirement issues (4.12, `fix_ref` `user approved`).
`update_project` refuses `status` `approved` and a move back to `proposed` (only 4.5 does that).

### 4.5 Stop on a wrong requirement

The builder writes no dependent code and reports the requirement key and what is wrong.

| Tool | Needs | Optional | Rules |
|---|---|---|---|
| `stop_project` | `key`, `requirement`, `title`, `body` | `severity` (default `major`), `found_by` (default `actor`) | one transaction: `in-progress` plans back to `open` (claim and times cleared, done plans stay), a `requirement` issue filed, project to `proposed`, event `stopped`. Returns `project`, `issue`. `CONFLICT` unless `approved` or `in-progress` |

### 4.6 Shape of a run

`update_project` with `key`, `shape`: `single` (default), `parallel` (at most 4 builders, separate
files) or `workflow` (large).

### 4.7 Requirement

`create_requirement` needs `project`, `title`; optional `body` (with acceptance criteria),
`priority`. `update_requirement` takes `expect_status`. Never deleted: rewritten while `draft`, or
stops the run (4.5).

### 4.8 Plan

| Tool | Needs | Optional | Rules |
|---|---|---|---|
| `create_plan` | `requirement`, `title`, `body`, `kind`, `capabilities` | `files`, `priority`, `depends_on` | one transaction. `capabilities` is a list of objects with `capability`: lowercase letters, digits, `-`, starting with a letter; all required, matched exactly against an agent file's `capabilities:`. Starts `open` |
| `set_plan_capabilities` | `plan`, `capabilities` | | replaces the set |
| `add_plan_dependency`, `remove_plan_dependency` | `plan`, `depends_on` | | one edge |

A strategist changes a plan only while its project is `draft`.

### 4.9 Claim, log, finish: the builder's own calls

| Tool | Needs | Optional | Rules |
|---|---|---|---|
| `claim_plan` | `plan` | `agent` (default `actor`) | to `in-progress`, sets `claimed_by`, `started_at`. `CONFLICT` (3.1): stop and report. Not called again for a plan already yours |
| `log_plan` | `plan`, `entry` | | every step as it ends; read it to resume (3.2) |
| `finish_plan` | `plan` | `entry` | to `done`, sets `finished_at` |

A builder never moves a project, requirement or issue.

### 4.10 A failed plan, and a retry

The plan stays `in-progress`. `create_issue` with `source` `execution`, `project`, `requirement`,
`plan`, `severity`, `found_by` (the agent), `title`, `body` (what happened, last log line, what was
tried). Retry once fixed: close the issue (4.12), then `update_plan` with `key`, `expect_status`
`in-progress`, `status` `open`.

### 4.11 Issues by source

`create_issue` needs `source`, `project`, `severity`, `found_by`, `title`, `body`; optional
`requirement`, `plan` (both under `project`), `file`, `line`. One call per issue.

| Source | Rules |
|---|---|
| `review` | the reviewer writes nothing; the orchestrator files with `found_by` the reviewer |
| `execution` | 4.10 |
| `discovered` | the builder files it, outside its plan; not stuck |
| `requirement` | only `stop_project` |
| `user` | `found_by` `user` |

### 4.12 Fix plans, and closing an issue

| Action | Tool | Needs | Rules |
|---|---|---|---|
| fix plan | `create_plan` | 4.8 with `kind` `fix`, under the issue's project | no new approval |
| link | `update_issue` | `key`, `expect_status` `open`, `status` `in-progress`, `fix_plan` | |
| close | `update_issue` | `key`, `expect_status` `in-progress`, `status` `done` | needs `fix_plan` or `fix_ref` (commit, pull request, release, `user approved`) |
| drop (close-as `close-issue`) | `close_issue` | `key`, `reason`; `expect_status` as guard | `open` or `in-progress` to `wontfix`; reason 1 to 500 characters trimmed, no NUL, never in the body; `closed` event `via` `hand`; keeps `fix_plan_id`, `fix_ref`; works on cancelled work. Bad reason `VALIDATION`; `done` or `wontfix` `CONFLICT` |
| take back (close-as `close-issue`) | `reopen_issue` | `key`; `expect_status` as guard | `done` or `wontfix` to `open`, no reason. `CONFLICT` when `open`, `in-progress`, or its own work is cancelled (reopen that first). Reopening work never reopens issues |
| drop (close-as `update-issue`) | `update_issue` | `key`, `status` `wontfix`, reason in `body` | never call `close_issue` or `reopen_issue` |

- A plain `update_issue` to `wontfix` on 4.2.0 writes a `closed` event without a reason: never use it
  to drop an issue there. Report a `CONFLICT`, never work around it.
- `v_issues_without_fix` lists open issues still needing a fix plan (not requirement issues).
- **Fix plans in a `done` project** (`claim_plan` is refused there): first `update_requirement`
  (`key`, `expect_status` `done`, `status` `open`) for each fix plan's requirement, then one
  `update_project` (`key`, `expect_status` `done`, `status` `in-progress`, `reviewed_by`,
  `reviewed_at`, `documented_at` all `null`). `review_rounds` is kept. Never for a waiting project.

### 4.13 Record the review

`update_project` with `key`, `reviewed_by`, `reviewed_at` (`generated_at` of `v_brief`),
`review_rounds` (finished reviews: current value plus one). A reviewer who built a plan in the project
is `VALIDATION`; `v_review_conflicts` stays empty. After fixes, one more review by a fresh reviewer,
never a builder, records round 2; what is left goes to the user.

### 4.14 Record the documentation

The orchestrator marks the project after the librarian (4.16). `documented_at` on an unreviewed
project is refused.

| finish-as | Call |
|---|---|
| `done` | `update_project` with `key`, `documented_at` only; stays `done` |
| `for-human-review` | one call with `status` `for-human-review` and `documented_at`, plus `pull_request_url` only when it passes 3.5. |

The librarian is skipped only when every doc's `updated_at` is at or after `reviewed_at`; a project
sent back always gets fresh docs (same section).

### 4.15 Tools the plugin no longer uses

Gone since server 4.0.0: `upsert_coverage`, `create_inspection`, `update_inspection`,
`set_inspection_verdict`, `v_coverage_due`, issue source `qa`.

### 4.16 Doc write

`upsert_doc` needs `slug`; optional `title`, `body`, `kind` (`business`, `technical`, `decision`,
`research`, `runbook`, `reference` default), `status` (`draft`, `current` default, `superseded`,
`rejected`), `project`, `author`, `tags`. An update keeps left-out fields and saves the old body as a
revision. `tags` replaces the whole set; a tag is lowercase letters, digits, `-`; reuse words from
`v_doc_tags`.

### 4.17 Edges: link and unlink

`link` needs `rel`, `from`, `to` (objects with `type` `doc` and `id` the slug); optional `note`.
`unlink` takes the same without `note`. `rel`: `relates-to`, `refines`, `depends-on`, `supersedes`,
`contradicts`. Missing end: `NOT_FOUND`; a repeat is harmless. Find targets with `v_doc_related` and
`doc_neighbors` (`type` `doc`, `id`, optional `rel`; one hop, both ways; loop in the caller, capped).

### 4.18 Supersede a doc

`supersede_doc` needs `old_slug`, `new` (object with `slug`); optional `note`. Writes the
`supersedes` edge and sets the old doc `superseded`. Leave `title` and `body` out when the new doc
exists; give both inside `new` to create it.

### 4.19 Event record

`record_event` needs `verb`, `subject_type`, `subject_id`; optional `payload`. Only for what no move
writes (`released`). The board owns `created`, `moved`, `approved`, `stopped`,
`claimed`, `logged`, `reviewed`, `documented`, `linked`, `unlinked`, `tagged`, `cancelled`,
`sent-back` and (4.2.0) `closed`, and `record_event` refuses them. `closed` (subject `issue`) follows
the `moved` to `wontfix`; payload `reason` (absent for a plain `update_issue`), `from`, `via` (`hand`
or `cancel`), `by` (with `cancel`). Not idempotent: after a timeout, read `event` first.

### 4.20 Last check-in state

| Tool | Needs | Rules |
|---|---|---|
| `get_state` | `key` `last-checkin` | read first. No row, `null`, or not an ISO-8601 time: read everything. A mark later than `generated_at` of `v_brief` is refused: report it, read as no mark, never overwrite without the user |
| `set_state` | `key` `last-checkin`, `value` | write last, after the summary; nothing after it. Its `actor` writes nothing |

A release is stored under `release:<version>` as a JSON string.

### 4.21 Shift events

Used only by the removed shift skill, which wrote `record_event` with `subject_type` `shift` and
`verb` `started`, `resumed` or `ended`. Nothing writes them now. An old board may still hold them.

### 4.22 Daily reads

| Question | Call |
|---|---|
| numbers | `v_brief` (`generated_at`, `actor`, counts) |
| what to define | `v_goals_without_projects`, `v_projects_without_requirements`, `v_requirements_without_plans`, `v_plans_without_capabilities`, `v_projects_to_propose` |
| waiting for the user | `v_projects_proposed`; 4.1+ `v_projects_for_human_review` |
| what to build | `v_projects_ready`, then `v_plans_ready`; `v_plans_blocked`, `v_plans_running`, `v_plans_stuck` |
| review, document | `v_projects_to_review`, `v_projects_to_document` |
| complete goals | `v_goals_complete` (`auto_close` false rows are left to a person) |
| standing goals | `list` type `goal`, `where` `auto_close` false |
| progress | the three progress views |
| cancelled work and why | `list` type `event`, `verb` `cancelled`; reason in `payload.reason` |
| issues | `v_open_issues`, `v_issues_without_fix` |
| since the last check-in | `list` type `event`, `ts` `>` the mark, or `v_recent_activity` |
| search | `search` (`query`); `search_docs` (`query`, optional `kind`) |
| one row, text, plan body | `get` (`type`, `key`) |

### 4.23 Invariants and the fingerprint

| Tool | Optional | Returns |
|---|---|---|
| `check_invariants` | `process`: `check-in` (globals, then `C1.a` to `C6`). The guild calls only `check-in`; the server still accepts `shift`, which only the removed shift skill used | `ok`, `failures` (`id`, `description`, `rows`), `checked`, `skipped` (`id`, `reason`) |
| `fingerprint` | | per table count, highest key, digest; event count |

- Default: globals `G1` to `G11` of `guild/expectations.md` (guild repository). `brief` and
  `dashboard` are accepted but unused; `qa`, `release` and others are `VALIDATION`.
- Always skipped: `G2.version`, `G4.bad-timestamp`, `G11.id-gap`. `ok` is false on any failure.
- G5 breaches: 4.1+ `for-human-review-unsound` (a stamp missing, goal `done` or `cancelled`, live
  work under it); 4.2.0+ `issue-open-on-cancelled-work` (rows: breach, issue key, detail naming the
  cancelled row; close it with a reason, 4.12). The local board has the second only.
- Report every breach with its rows; never work around it. Compare `fingerprint` whole entries
  before and after a step that must not change the board.

### 4.24 Cancel work, with a reason

Never rename ("[DROPPED] ...") or leave open. Only the orchestrator or the user cancels; others
report. One call per level: `update_plan`, `update_requirement`, `update_project`, `update_goal`
with `key`, `status` `cancelled`, `reason`; optional `expect_status`.

| Rule | Detail |
|---|---|
| reason | 1 to 500 characters trimmed, no NUL; else `VALIDATION`. A `reason` with any other status is `VALIDATION` |
| from | `schema.md` *Statuses*. Done or already cancelled: `CONFLICT`. A running plan keeps its claim |
| cascade | one transaction: goal to its projects not done, project to requirements and plans, requirement to plans. Done children and below are untouched |
| result | `cancel` with `cascade` (counts: `projects`, `requirements`, `plans`, 4.2.0+ `issues`) and `waiting` (open plans and projects depending on a cancelled row: tell the user, then remove the dependency, reopen, or cancel them too) |
| event | each cancelled row: `cancelled` after `moved`, payload `reason`, `from`; `cascaded` counts (zeros left out) on the direct row, `by` on the others. Only the board writes it. A row's reason: newest `cancelled` event (`list` type `event`, `verb`, `subject_type`, `subject_id`, `id` `desc`, `limit` 1) |
| issues (4.2.0+) | every `open` or `in-progress` issue whose own project, requirement or plan is cancelled goes `wontfix` in the same transaction: `closed` `via` `cancel`, `by` the direct row, reason `<KEY> was cancelled: <reason>` (500 characters at most). A goal closes none itself; left alone: issues on `done` projects, `done` or `wontfix` issues, issues tied only by `fix_plan_id`, issues with no work of their own; `fix_plan_id` and `fix_ref` stay. Never close those again or plan fixes for them. An issue filed later stays `open` (4.23 names it). Below 4.2.0 no issue is closed and there is no `issues` count |
| roll-up | a cancelled child counts as finished (3.1), so the parent and goal may finish (4.26) |

### 4.25 Reopen, live children and cancelled dependencies

| Level | Call | From | Effect |
|---|---|---|---|
| goal | `update_goal` `status` `open` | `cancelled`, `done` | `open`, or `in-progress` when a project runs or is done; keeps `auto_close` |
| project | `update_project` `status` `draft` | `cancelled` | clears approval and the three stamps: propose and approve again |
| requirement | `update_requirement` `status` `open` | `cancelled` | its plans stay cancelled |
| plan | `update_plan` `status` `open` | `cancelled` | clears `claimed_by`, `started_at`, `finished_at` |

- Only the `moved` event; nothing below reopens; no issue reopens (4.12). Any other move of a
  cancelled row, or reopen of a non-cancelled row, is `CONFLICT`.
- Refused while the parent is cancelled or done: reopen from the top; the message names the parent.
- No live row (not done or cancelled) under a cancelled parent, by create, status or new parent:
  `CONFLICT` from `create_project`, `create_requirement`, `create_plan` and the `update_*` calls.
- Plans under cancelled work cannot be claimed and are not in `v_plans_ready` or `v_plans_blocked`.
- A cancelled dependency is not done: dependents stay held (`v_unfinished_deps` `dep_status`
  `cancelled`, `v_plan_waits`, `v_plans_blocked`, `claim_plan` names it). A cancel never removes a
  dependency; the owner removes it (`remove_plan_dependency`, `depends_on`) or reopens the row.
- `import_guild` refuses a live child under a cancelled parent (4.27).

### 4.26 Goals that close by themselves, and standing goals

A goal is **complete** with at least one `done` project, every project `done` or `cancelled`, every
done project documented. When a project becomes `done`, `cancelled` or documented, the board closes
a complete goal whose `auto_close` is true. `v_goals_complete` is the same rule. Read a goal before
closing it: the board may have done it.

- **Standing goal:** `auto_close` false, set by `create_goal` or `update_goal` (`key`, `auto_close`),
  alone or with other fields. Not a boolean: `VALIDATION`. Setting it closes, reopens and records
  nothing; a complete goal waits for the next project change.
- The board never closes a standing goal; `v_goals_complete` lists it so a person can close it with
  `update_goal` (`key`, `status` `done`). Any goal may be closed by hand.
- Reopening keeps `auto_close`; the board closes again on the next project change.
- An import into a 4.1 or later server keeps the switch. A 4.0.0 server loses it and sets every goal to true (4.27): there, list the standing goals afterwards and switch them off.

### 4.27 Import a local board

`import_guild` needs `source` (the exported board), optional `dry_run`; `actor` `user`. Once, into an
empty workspace (`CONFLICT` otherwise). The plugin has no export helper: the Kumiai repository's
`pnpm guild:import <project> --export board.json` writes the file, or `--workspace <id>` imports
directly; whoever owns the server checkout runs it.

- Run with `dry_run` true first (all done, then rolled back). Read `warnings` and `issues_closed` of
  the result (`workspace`, `dry_run`, `counts`, `goals_auto_close_off`, `issues_closed`, `warnings`),
  tell the user, then run without it.
- Afterwards: `check_invariants` (expect `ok`), `fingerprint`, list the standing goals.

| File | Server |
|---|---|
| `schema_version` 12 | every 4.x server |
| 13 (adds `goal.auto_close`) | 4.1+ keeps the switch (1, 0, missing true; counted in `goals_auto_close_off`). 4.0.0: `VALIDATION`; report it, never edit the number, import a version 12 board (`.guild/guild.v12.db`, the backup the 12-to-13 upgrade of guild plugin 11.6.1 made, or an earlier export) and switch standing goals off before any project changes |
| a schema 14 board | same tables as 13. 4.2.0 reads only 12 and 13, so send it **marked 13**, the one case the number is written. The server closes open issues on cancelled work (actor `import`, `moved` and `closed` each, counted in `issues_closed`, also on `dry_run`; `counts` stays the file's) |
| schema 11, guild 9 or 10 | `VALIDATION`: upgrade the plugin and board first |
| coverage, inspection tables, source `qa` | `VALIDATION` |
| cancelled rows | as the file has them; one without its event is a warning, no event invented |
| live row under a cancelled parent | `VALIDATION`, nothing written; run `guild:validate` locally (`cancelled-parent-live-child`) |
| `for-human-review` project | imported `done`, then moved and checked (`VALIDATION` names it); `pull_request_url` never imported |
| keys, ids | keys kept; integer ids renumbered with their references; `guild_state` keys merged |

---

## 5. Things not to do, and known limits

### 5.1 Never do

- Open `.guild/guild.db` or run `tursodb` on a Kumiai project; guess `workspace`; mix prefixes.
- Approve for the user, or write `approved_by` `user` without the user's yes in this session.
- Claim, log or finish another agent's plan; move a project, requirement or issue as a builder.
- Let a reviewer record a review of a project it built a plan in.
- Retry a create blind; widen a refused word; move a status that roll-up moves.
- Rename dropped work instead of cancelling it; write a `cancelled` or `sent-back` event; create a
  row `cancelled`; close a goal without reading it first.
- Touch a waiting project (3.5); use the status on 4.0.0 or a local board; send `pull_request_url`
  as `null` or build one.
- Delete work. Goal and project deletes are for direction rows, only on the user's word.

### 5.2 Known limits

- A two-call recipe (4.12) can stop between calls: re-read both rows, finish the second, never repeat
  the first.
- The server does not enforce who moves a status; `check_invariants` finds it afterwards.
- A web app project reads `draft` or `in-progress` (0.5) and may lack guild fields.
- A guild 10 workspace is not converted (4.27).
