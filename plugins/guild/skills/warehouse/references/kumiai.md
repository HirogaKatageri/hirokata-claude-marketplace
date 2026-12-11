# The warehouse on Kumiai: the same board, served as tools

**Contents**

- 0. Preamble
  - 0.1 Which backend and which workspace
  - 0.2 The rules that replace the local ones
  - 0.3 Reading: read_view, get, list
  - 0.4 Errors and guarded moves
  - 0.5 Status words and priority
  - 0.6 Version check
- 1. Kumiai names against local names
- 2. Operation map
- 3. Reference
  - 3.1 Status roll-up
  - 3.2 plan_log
  - 3.3 issue
  - 3.4 Views
  - 3.5 A project that waits for human review (Kumiai 4.1 and later)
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
  - 4.10 A failed plan, and a retry
  - 4.11 Issues by source
  - 4.12 Fix plans, and closing an issue
  - 4.13 Record the review
  - 4.14 Record the documentation
  - 4.15 Tools the plugin no longer uses
  - 4.16 Doc write
  - 4.17 Edges: link and unlink
  - 4.18 Supersede a doc
  - 4.19 Event record
  - 4.20 Last check-in state
  - 4.21 Shift events
  - 4.22 Daily reads
  - 4.23 Invariants and the fingerprint
  - 4.24 Cancel work, with a reason
  - 4.25 Reopen, live children and cancelled dependencies
  - 4.26 Goals that close by themselves, and standing goals
  - 4.27 Import a local board
- 5. Things not to do, and known limits
  - 5.1 Never do
  - 5.2 Known limits

Load this page when `.guild/config.yaml` says `backend: kumiai`. With `backend: local`, or with no
`backend:` line and no `kumiai:` block (or no config file), nothing here applies: read `queries.md`
and write SQL. A `kumiai:` block with no `backend:` line is a stop, not a local board (section 0.1).

This guide serves **the guild model as Kumiai holds it** (the schema 12 model, with cancelled work
and goals that close by themselves) and speaks **Kumiai contract 4.x** (`docs/guild-contract.md`
in the kumiaikata repository, not in this plugin). Contract 4.1 or later adds one capability, the
project status `for-human-review`. Contract 4.2.0 or later adds another: a cancel closes the issues of
the cancelled work, and two tools, `close_issue` and `reopen_issue`, drop and take back an issue.
Section 0.6 says how a session finds out whether its server has them. The model is goal, project,
requirement, plan. The user approves a **project** once. A plan has
no approval of its own. Builders move the status of their own plans.

**Plugin 11.6.1 speaks contract 4.x only.** It accepts a server whose contract major is 4 and
refuses a 3.x server (section 0.6). On a 4.1 or later server it may also finish a project in
`for-human-review`; on a 4.0.0 server it finishes it as `done`. On a 4.2.0 or later server it closes
an issue with `close_issue` and a reason, and a cancel closes the issues of the cancelled work; on a
4.0.x or 4.1.x server it keeps the old way and never calls the new tools. A Kumiai workspace needs no upgrade
from the plugin: the server holds the board. Section 4.15 says which tools of the 3.0.0 server are
gone. The local board is at schema 14, the Kumiai model is called schema 12, and section 4.27 says
how a local board gets in.

**The difference, in plain words.** On a Kumiai server of contract 4.1 or later, a reviewed and
documented project is finished as `for-human-review` and waits for its owner to Mark done or Send back;
the guild never clears it. On a Kumiai 4.0.0 server, and on a local board, the guild finishes it as
`done`, as before. The status is for projects only, the local board has no such status, and nothing
on Kumiai needs upgrading. See `${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-4.md`. On a Kumiai server of contract 4.2.0 or
later, cancelling work also closes its open and in-progress issues (as `wontfix`, with a reason), and
the guild drops an issue with `close_issue` and takes it back with `reopen_issue`. On a 4.1 or older
server it does neither: an issue is dropped with `update_issue` and a cancel closes none. See
`${CLAUDE_PLUGIN_ROOT}/docs/migration-v11-5.md`.

Kumiai serves the warehouse (tables, `v_*` views and the event feed) as typed MCP tools on a server
named `kumiai`. You call a tool instead of writing a statement. The rules the local engine enforced
(CHECKs, views, triggers) are enforced by Kumiai's Postgres instead.

This guide mirrors `queries.md` by operation, not by section number. Section 2 maps each local
operation to its Kumiai call. Never read "section N here" as "section N there".

This guide is one file on purpose: its section numbers are fixed and other files cite them.

Tools are written by bare name (`create_plan`). The callable prefix depends on how the server is
connected: section 0.1 lists the three prefixes.

The tools of 4.x: `whoami`, `list_workspaces`, `create_workspace`, `rename_workspace`,
`get_state`, `set_state`, `create_goal`, `update_goal`, `create_project`, `update_project`,
`propose_project`, `approve_project`, `stop_project`, `delete_goal`, `delete_goals`,
`delete_project`, `delete_projects`, `create_requirement`, `update_requirement`, `create_plan`,
`update_plan`, `claim_plan`, `finish_plan`, `log_plan`, `set_plan_capabilities`,
`add_plan_dependency`, `remove_plan_dependency`, `create_issue`, `update_issue`, `close_issue` and
`reopen_issue` (added with 4.2.0: use them only when `close-as` says `close-issue`, 0.6), `upsert_doc`, `link`, `unlink`,
`supersede_doc`, `doc_neighbors`, `record_event`, `read_view`, `get`, `list`, `search`,
`search_docs`, `fingerprint`, `check_invariants`, `import_guild`, and four more that the plugin no
longer uses (4.15). The board and card tools of Kumiai's own web app are on the same server and are
never used by the guild.

---

## 0. Preamble

### 0.1 Which backend and which workspace

```bash
cfg=.guild/config.yaml
backend=local; workspace=
if [ -e "$cfg" ]; then
  # Key line only: skip lines whose first non-blank character is #, accept indentation and no space
  # after the colon, strip the carriage return, a trailing comment and the quotes.
  line=$(awk '{ sub(/\r$/, "") } /^[ \t]*#/ { next }
    /^[ \t]*backend[ \t]*:/ { v = $0; sub(/^[^:]*:/, "", v)
      sub(/(^|[ \t]+)#.*$/, "", v); gsub(/^[ \t]+|[ \t]+$/, "", v); gsub(/["\047]/, "", v)
      print "found " v; exit }' "$cfg") || { echo "STOP: $cfg exists and cannot be read"; exit 1; }
  workspace=$(awk '{ sub(/\r$/, "") } /^[ \t]*#/ { next }
    /^kumiai[ \t]*:/ { k = 1; next } k && /^[^ \t]/ { k = 0 }
    k && /^[ \t]*workspace[ \t]*:/ { v = $0; sub(/^[^:]*:/, "", v)
      sub(/(^|[ \t]+)#.*$/, "", v); gsub(/^[ \t]+|[ \t]+$/, "", v); gsub(/["\047]/, "", v)
      print v; exit }' "$cfg") || { echo "STOP: $cfg exists and cannot be read"; exit 1; }
  case "$line" in
    "found local")  backend=local ;;
    "found kumiai") backend=kumiai ;;
    "") if grep -q '^kumiai[[:space:]]*:' "$cfg"; then
          echo "STOP: $cfg has a kumiai: block but no backend: line"; exit 1; fi ;;
    *)  echo "STOP: backend is '${line#found }', not local or kumiai"; exit 1 ;;
  esac
  if [ "$backend" = kumiai ]; then
    case "$workspace" in
      ""|*[[:space:]]*) echo "STOP: kumiai.workspace in $cfg is empty or has more than one word"; exit 1 ;;
    esac
  fi
fi
```

The rules the lines above carry:

- **A missing file, or a file with no `backend:` line and no `kumiai:` block, means `local`.** Only
  then does nothing of this page apply.
- **A file that exists and cannot be read is a stop.** Do not hide the read error (no
  `2>/dev/null`): a board chosen by a failed read is a board chosen by guessing.
- **The value is compared as written, case-sensitively.** `local` and `kumiai` are the only two
  words. Any other value (`Kumiai`, `cloud`, an empty value) is a stop that names the value.
- **A `kumiai:` block with no `backend:` line is a stop that asks the user** which backend the
  project uses. It never falls through to the local board.
- **`backend: kumiai` with an empty `kumiai.workspace`, or one with more than one word, is a stop**
  that tells the user to fix `.guild/config.yaml`.

The workspace id is the one value that decides whose board you write, and it comes from
`.guild/config.yaml` `kumiai.workspace` and nowhere else. Never guess it.

Every call takes `workspace`, except `whoami`, `list_workspaces` and `create_workspace`.

How the server is connected decides the name you call:

| Connection | Callable name |
|---|---|
| the guild plugin's `.mcp.json`, server `kumiai` | `mcp__plugin_guild_kumiai__<tool>` |
| `claude mcp add --scope project kumiai ...` | `mcp__kumiai__<tool>` |
| the claude.ai connector | `mcp__claude_ai_kumiai__<tool>` |

The guide uses the bare name. If none of the three prefixes has a tool in your session, **stop and
say so**. Do not fall back to `tursodb`: a local write in a kumiai project lands on a board nobody
else reads, and the two boards then disagree. The fix is the user's: install the plugin and sign in
with `/mcp`, or add the server at project scope and sign in.

**One prefix for the whole run: the first one you find.** Use it for every call of the run and do
not mix prefixes. The first one found is not enough when two prefixes have tools (for example the
plugin and a project-scope server): then choose by the workspace. Call `whoami` and
`list_workspaces` on each prefix (neither takes `workspace`). `whoami` names the team, and
`list_workspaces` lists the workspaces of that team. Use the prefix whose `list_workspaces` holds the
configured workspace id. **Stop when none holds it, and when more than one holds it**, and name the
prefixes you found, so the user can remove the one that does not belong.

### 0.2 The rules that replace the local ones

| Local rule (the heading `Seven rules that are always true` of the warehouse `SKILL.md`) | On Kumiai |
|---|---|
| Free text crosses as hex | **Gone.** Every value is a plain JSON string. Pass a plan body with its code blocks, `;` and `\|` as written. |
| The SQL itself must not pass through a `%`-interpreting layer | **Gone.** There is no SQL to mangle. |
| `PRAGMA foreign_keys = ON;` at the top of every writing script | **Gone.** Postgres enforces references on every call; a missing parent is `NOT_FOUND`. |
| Never parse `-m list` output positionally | **Gone.** Results are JSON. Read fields by name. |
| Read the view, do not re-derive the rule | **Unchanged.** Every `v_*` view is `read_view` with `view: "v_..."`. |
| A failing statement does not stop the script, and `COMMIT` still commits | **Inverted.** One call is one transaction: it lands whole or not at all. |
| Errors print on stdout, not stderr | Errors are MCP tool errors whose text is JSON `{"code", "message"}`. Read the code (0.4). |

What the rules above mean in practice:

- **`actor` on every write.** It replaces `UPDATE guild_state SET value = ... WHERE key = 'actor'`.
  Use your member name (`orchestrator`, `strategist`, `developer-svelte`, `user`). Kumiai records it
  and the signed-in user on each event. It is an honest label, not a permission, at most 64
  characters. A builder that claims or finishes its own plan writes with its own name, so the
  `claimed_by` of the plan and the actor of the events agree.
- **Keys are generated by the server.** `GOAL-001`, `PROJ-001`, `REQ-001`, `PLAN-001`,
  and `ISSUE-001` are numbered per workspace on create, zero-padded to three. A doc uses
  its `slug`. Read the key off the result of the create call. Tools
  accept and return keys, also in foreign-key fields.
- **Free text is a plain JSON string.** No hex, no escaping for `;`.
- **One call is one transaction.** A composite call (`create_plan`, `supersede_doc`,
  `stop_project`) lands whole or not at all.
- **A lost response is not a failed write.** After a timeout or `INTERNAL` on a create, you hold no
  key. Find the row with `list` by its parent and title before you try again. Never retry a create
  blind: it makes a second row.
- **Unknown arguments are refused.** An argument a tool does not take is `VALIDATION`, never
  dropped.
- **Patch semantics.** Every `update_*` and `upsert_*` keeps the fields you leave out. `null` clears
  a nullable field.
- **Timestamps** are ISO-8601 UTC strings that end in `Z`.

### 0.3 Reading: read_view, get, list

```text
read_view {"workspace": "<ws>", "view": "v_plans_ready",
           "where": {"project_id": "PROJ-002"},
           "order_by": [{"col": "priority", "dir": "asc"}, {"col": "id", "dir": "asc"}],
           "limit": 200, "offset": 0}
get       {"workspace": "<ws>", "type": "plan", "key": "PLAN-004"}
list      {"workspace": "<ws>", "type": "plan_log", "where": {"plan_id": "PLAN-004"},
           "order_by": [{"col": "ts", "dir": "asc"}, {"col": "id", "dir": "asc"}]}
```

- **`read_view`** reads one `v_*` view by `view` name. **`list`** reads a base table by `type`.
  **`get`** reads one row by `type` and `key`. A plan from `get` also carries `capabilities` (plain
  words) and `depends_on` (plan keys). A project from `get` also carries `depends_on` (project
  keys).
- **`where`** maps a column to a scalar (equals), an array (`IN`), or `{"op": ..., "value": ...}`
  with `op` one of `=`, `<>`, `<`, `<=`, `>`, `>=`, `like`, `is_null`, `not_null`. Conditions are
  ANDed. **To match an empty value, write `is_null`** (or `not_null`). A `null` value inside a
  condition is `VALIDATION`. The local `status <> 'done'` is
  `{"status": {"op": "<>", "value": "done"}}`.
- **`order_by`** is a list of `{"col", "dir"}` with `dir` `asc` (default) or `desc`.
- **Paging.** `limit` is at most 500 (default 200). A page comes back as
  `{"rows": [...], "next_offset": n | null}`. While `next_offset` is not `null`, call again with
  `offset: next_offset`. A read that stopped at the first page is not the whole answer, and nothing
  in the result says so unless you look at `next_offset`.
- A single-row write and `get` return the row itself. On the keyed tables the guild key is repeated
  as `key`.
- Integer flags come back as the schema stores them (`0` or `1`).

### 0.4 Errors and guarded moves

| Code | Means | The caller does |
|---|---|---|
| `NOT_FOUND` | the key, slug or parent is not there | report it; never create the parent to make the call pass |
| `VALIDATION` | a check, an enum, an unknown `where` column, an argument the tool does not take, or a rule of the schema (a plan that starts in a project that is not approved, a reviewer who built a plan in the project) | your input is wrong: fix the word, do not widen it. A schema rule is a refusal, not a fault: report it |
| `CONFLICT` | an `expect_status` that did not match, a uniqueness clash, a **refused move** (a done row cancelled, a live row under a cancelled parent, a reopen while the parent is cancelled, an in-progress goal moved back to `open`), or a **deadlock** (SQLSTATE 40P01 or 40001: the message says nothing was written and to retry) | nothing was written. Read the message. A state clash or a refused move: somebody moved it first, or the rule says no, so re-read the row, then decide (information, not a fault). A deadlock: retry the same call once or twice, then report it |
| `FORBIDDEN` | the workspace is not your team's | stop: the config points at the wrong board |
| `UNAUTHENTICATED` | the sign-in is missing or expired | stop and ask the user to log in with `/mcp` |
| `INTERNAL` | the server failed and the message carries nothing | look for the result before you retry (0.2). For an update, `get` the row. For a create, `list` by parent and title |

`update_goal` with `status: "open"` on a goal that is already open is a no-op (the other fields of the
call still apply). A goal that is `in-progress` cannot be moved back to `open`: that is `CONFLICT`.

A guarded move is one call: put the status you expect in `expect_status` and the new one in
`status`. This replaces the local `UPDATE ... WHERE id = '...' AND status = '...'`, where zero rows
changed meant somebody was first. Here `CONFLICT` means the same. `propose_project` and
`approve_project` guard themselves: they only accept a `draft` and a `proposed` project.

### 0.5 Status words and priority

- **Goals, requirements and plans:** `open`, `in-progress`, `done`, `cancelled`. Kumiai stores
  `todo` for `open`; the tools and views show `open`, and `update_plan` also accepts `todo`.
  `cancelled` is the same word on both sides, is never converted, and a row is never *created*
  cancelled: cancel it with the recipe in 4.24. The one list of statuses (and what each level
  cancels from and reopens to) is the local `references/schema.md`, section *Statuses*: it is the
  same list on Kumiai, so it is not repeated here.
- **Projects:** `draft`, `proposed`, `approved`, `in-progress`, `done`, `cancelled`, and on Kumiai 4.1
  or later also `for-human-review` (3.5): a project that is done, reviewed and documented and waits
  for its owner. It is **not done, not ready, not in `v_projects_to_review` or
  `v_projects_to_document`, and not lost**. A skill that reads project states on a 4.0.0 server
  never meets the word, and the local board (schema 14) has no such status. The web app of Kumiai also
  has `backlog`, `todo` and `blocked` for projects. On the guild surface `backlog` and `todo` read
  `draft` and `blocked` reads `in-progress`. A project made in the web app therefore shows up as
  a draft. Move it with the tools below like any other.
- **Issues:** `open`, `in-progress`, `done`, `wontfix`, stored as they are. On a server of contract
  4.2.0 or later an issue is moved to `wontfix` three ways: `close_issue` with a reason (the way to
  drop one), a cancel of its work (the board does it), and a plain `update_issue` with no reason (it is
  allowed and its `closed` event has none, so do not use it to drop an issue). See 3.3 and 4.12.
- **Who moves a status.**
  - A **builder** moves its own plans: `claim_plan`, `log_plan`, `finish_plan`. Nobody else
    claims or finishes a plan for it, so a crashed run resumes from the board.
  - The **orchestrator** moves everything else: `propose_project`, the `shape` of a project, the
    review and documentation marks, issues, goals and requirements. In a check-in the **user**
    approves (`approve_project` with `approved_by` `user`). In a shift the orchestrator approves
    under the shift's rules and signs it `orchestrator`.
  - This is a convention the checks look for afterwards (`check_invariants`), not a server guard,
    except the two refusals of the schema: a plan cannot leave `open` unless its project is
    approved or in progress, and a reviewer cannot be a builder of a plan in the project.
- **Priority.** Priority is 1 (highest) to 5 (lowest) on goals, projects, requirements and plans, stored exactly as written. An issue has no priority: it has a `severity`.

### 0.6 Version check

The first skill of a session calls `whoami` once, before any other Kumiai call. It takes no
`workspace` and no `actor`.

```text
whoami {}
```

```json
{"user": {"id": "...", "email": "...", "name": "..."},
 "team": {"id": "...", "name": "..."},
 "contract": "4.2.0"}
```

**The gate, in one rule:** `contract` is a string, and the part before its first `.` must be `4`. Read
it as three numbers, dropping any suffix after the patch number (`4.1.0-rc.1` reads 4, 1, 0), and
compare as numbers, never as text (`4.10.0` is later than `4.2.0` and `4.1.0`). Every skill states the short form
("needs a Kumiai 4.x server") and points here.

**The decision is one script, run once per session.** The script holds the rule and the messages of
the table below, so that they live in one place and can be tested without a server. Give it the whole
`whoami` result on standard input:

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/warehouse/scripts/contract-gate.py" --json - <<'WHOAMI'
<the whoami result, as JSON on one line>
WHOAMI
```

The heredoc delimiter is quoted, so nothing in the server's answer is expanded by the shell, and the
JSON is pasted on one line, so it can never hold a line that is only `WHOAMI`. Never put the server's
text inside a double-quoted argument: the shell would run `$(...)` and backticks in it. A missing or
non-string `contract` is refused by the script as unreadable.

It prints one line and exits 0 for `accept` and 1 for `refuse`:

| Line | Exit | When | The session facts `finish-as` and `close-as` |
|---|---|---|---|
| `accept for-human-review close-issue` | 0 | major 4 and minor 2 or higher (`4.2.0`, `4.2.0-rc.1`, `4.10.0`) | `for-human-review`, `close-issue` |
| `accept for-human-review update-issue` | 0 | major 4 and minor 1 (`4.1.0`, `4.1.9`) | `for-human-review`, `update-issue` |
| `accept done update-issue` | 0 | major 4 and minor 0 (`4.0.0`, `4.0.7`), or a minor that cannot be read (`4`, `4.x`): the safe side | `done`, `update-issue` |
| `refuse <message>` | 1 | every other case: the message is the row of the table below | none: stop |

- **`finish-as` is how this session finishes a reviewed and documented project.** It is the first
  word after `accept`. The first skill of the session that calls `whoami` runs the script once, keeps
  the word for the whole session and says it in its report ("Kumiai contract 4.2.0: finished projects
  wait for human review, issues are closed with a reason", "Kumiai contract 4.1.0: finished projects
  wait for human review" or "Kumiai contract 4.0.0: finished projects end done"). A skill started by
  another (a shift runs through check-in) takes the answer it was given. A skill that is the first of
  its session (brief, dashboard, validate) runs the script after its own `whoami`.
- **`close-as` is how this session drops an issue.** It is the second word after `accept`.
  `close-issue` (contract 4.2.0 or later) means the tools `close_issue` and `reopen_issue`, with the
  reason in the call and never in the issue body. `update-issue` (4.0.x and 4.1.x, and a minor that
  cannot be read) means the old way: `update_issue` to `wontfix` with the reason in `body`, and the
  new tools are never called. A page that does not close issues reads only `finish-as` and ignores the
  second word. The two facts are kept the same way: for the whole session, from the first answer, and
  never written to the config or the board.
- **The first answer holds for the whole session.** If a later `whoami` answers differently, do not
  change `finish-as`. If the server refuses a call that used the status, report the refusal
  (4.14); do not retry it with guesses.
- **It is read from the `whoami` of the session and from nothing else.** Never from the plugin version,
  a config key or a guess. The plugin has no config key for it and writes it nowhere (not to
  `.guild/config.yaml`, not to `guild_state`).
- **A local board never calls `whoami` or the script.** Its `finish-as` is always `done`, and nothing
  of the status exists there (the local schema is 14 and has no such status). Its issues are closed
  with the SQL of `board-sql.md` § *Close or reopen an issue*, which is the local equivalent of
  `close_issue` and `reopen_issue`.

| Major | What to do | What to tell the user |
|---|---|---|
| 4 | Continue. The script says whether the session may use `for-human-review` (minor 1 or higher) or may not (minor 0, or a minor it cannot read), and whether it may call `close_issue` and `reopen_issue` (minor 2 or higher) or must use `update_issue` (any lower minor, or a minor it cannot read). A minor above 0 may add tools: this guide names the ones it uses and no others, so do not call one it does not name. | nothing |
| 3 | Stop. | "This guild plugin needs a Kumiai 4.x server and the server reports `<contract>`: use a Kumiai 4.x server, or install the guild plugin 11.2 line for a 3.x server." |
| 2 or 1 | Stop. | "This guild plugin needs a Kumiai 4.x server and the server reports `<contract>`, the older model where a plan needs its own approval (and, before 2, tasks). Upgrade the server." |
| 5 or higher | Stop. | "This guild plugin needs a Kumiai 4.x server and the server reports `<contract>`, which is newer than this plugin understands. Update the guild plugin." |
| missing, not a string, or unreadable | Stop. Never guess a major. | "The Kumiai server returned a contract version I cannot read (`<contract>`). This guild plugin needs a Kumiai 4.x server." |

A Kumiai **4.0.0** server is accepted but does not take the project status `for-human-review`: it
refuses it. The guild therefore finishes a project as `done` there, exactly as it does on a local
board. The same holds for a major 4 whose minor cannot be read.

- `whoami` fails with `UNAUTHENTICATED`: stop and ask the user to log in with `/mcp`.
- No Kumiai tool under any of the three prefixes: stop and say so (0.1). Never fall back to
  `tursodb`.
- A Kumiai board that holds data of guild 10 (plans with their own approval) is not converted. The
  user starts a new workspace, or imports a local board into an empty one (4.27).

---

## 1. Kumiai names against local names

| Local table | `type` of `get` and `list` | Key | Notes |
|---|---|---|---|
| `goal` | `goal` | `GOAL-001` | has `success_criteria` and `auto_close` (true or false, default true) |
| `project` | `project` | `PROJ-001` | statuses of 0.5; `approved_by`, `approved_at`, `shape`, `reviewed_by`, `reviewed_at`, `review_rounds`, `documented_at`, and on 4.1 or later `pull_request_url`; `depends_on` |
| `requirement` | `requirement` | `REQ-001` | `project` required |
| `plan` | `plan` | `PLAN-001` | `kind` is `build` or `fix`; no approval, no agent pin |
| `plan_capability` | `plan_capability` | `(plan, capability)` | a plain word, every one is required |
| `plan_dependency` | `plan_dependency` | `(plan, depends_on)` | |
| `project_dependency` | `project_dependency` | `(project, depends_on)` | written through `depends_on` of `create_project` and `update_project` |
| `plan_log` | `plan_log` | integer `id` | append only |
| `issue` | `issue` | `ISSUE-001` | `project` required; `source` adds `requirement` |
| `doc`, `doc_tag`, `doc_revision` | `doc`, `doc_tag`, `doc_revision` | `slug` | `project`, `author`, tags |
| `doc_edge` | `knowledge_edge` | `(rel, from, to)` | Kumiai's edge may name more than docs; the guild links docs only |
| `event` | `event` | integer `id` | |
| `guild_state` | `guild_state` | `key` | |

Foreign-key columns (`project_id`, `requirement_id`, `plan_id`, `fix_plan_id`, ...) hold and filter
by guild keys.

---

## 2. Operation map

| Local operation | Kumiai call | Who | Recipe |
|---|---|---|---|
| `INSERT INTO goal` | `create_goal` | project-manager, with the orchestrator writing | 4.1 |
| `INSERT INTO project` (status `draft`) | `create_project` | project-manager | 4.2 |
| a draft that is fully written moves to `proposed` | `propose_project` | orchestrator | 4.3 |
| the user approves a project | `approve_project` | user (check-in), orchestrator (shift) | 4.4 |
| a requirement is wrong, the run stops | `stop_project` | orchestrator | 4.5 |
| choose how a run is staffed | `update_project` with `shape` | orchestrator | 4.6 |
| `INSERT INTO requirement` | `create_requirement` | project-manager | 4.7 |
| `INSERT INTO plan` with capabilities and dependencies | `create_plan` | strategist | 4.8 |
| claim a plan | `claim_plan` | the builder | 4.9 |
| log a plan | `log_plan` | the builder | 4.9 |
| finish a plan | `finish_plan` | the builder | 4.9 |
| retry a failed plan | `create_issue` (execution), later `update_plan` | orchestrator | 4.10 |
| file an issue | `create_issue` | reviewer through the orchestrator, builder, user | 4.11 |
| link a fix plan and close an issue | `create_plan` (fix), `update_issue` | orchestrator | 4.12 |
| drop an issue with a reason, and take it back | `close_issue` and `reopen_issue` (contract 4.2.0 or later), else `update_issue` | orchestrator, user | 4.12 |
| record the review | `update_project` with `reviewed_by`, `reviewed_at`, `review_rounds` | orchestrator | 4.13 |
| record the documentation | `update_project` with `documented_at` (finish-as `done`), or with `status: for-human-review` and `documented_at` in one call (finish-as `for-human-review`, 4.1 and later) | orchestrator | 4.14 |
| write a doc with tags | `upsert_doc` | librarian | 4.16 |
| link and unlink docs | `link`, `unlink` | librarian | 4.17 |
| supersede a doc | `supersede_doc` | orchestrator | 4.18 |
| `INSERT INTO event` by hand | `record_event` | orchestrator | 4.19 |
| the last check-in mark | `get_state`, `set_state` | orchestrator | 4.20 |
| shift events | `record_event` | orchestrator | 4.21 |
| the daily reads | `read_view`, `list`, `get`, `search` | everyone | 4.22 |
| the invariants of `${CLAUDE_PLUGIN_ROOT}/docs/expectations.md` | `check_invariants`, `fingerprint` | validate | 4.23 |
| cancel work, with a reason | `update_goal`, `update_project`, `update_requirement`, `update_plan` with `status: cancelled` and `reason` | orchestrator, user | 4.24 |
| bring cancelled work back | the same four calls with the reopen word, and `remove_plan_dependency` for a cancelled dependency | orchestrator, user | 4.25 |
| a standing goal, a goal the board closes | `create_goal` and `update_goal` with `auto_close`, `read_view v_goals_complete` | orchestrator | 4.26 |
| a local board into an empty workspace | `import_guild` | the user | 4.27 |

---

## 3. Reference

### 3.1 Status roll-up

Kumiai rolls status up by trigger, and writes an event for each move, like the local board. Never
write these moves by hand.

| When | Then |
|---|---|
| a plan goes `in-progress` | its requirement goes `in-progress`; its project goes from `approved` to `in-progress` (never from `draft` or `proposed`); the goal goes from `open` to `in-progress` |
| a plan goes `done` or `cancelled` | its requirement goes `done` when at least one plan is done and every plan is done or cancelled |
| a requirement goes `done` or `cancelled` | its project goes `done` (from `approved` or `in-progress`) when at least one requirement is done and every requirement is done or cancelled |
| a project goes `done` or `cancelled`, or gets `documented_at` | its goal goes `done` when the goal is complete and its `auto_close` is true (4.26) |

Two rules hold for every row of the table:

- **Cancelled work is never rolled up.** A roll-up never cancels a row and never moves a cancelled
  one. Children that are all cancelled finish nothing: a requirement whose plans are all cancelled,
  or a project whose requirements are all cancelled, does not go `done` (the owner cancels the
  parent).
- **Progress counts live work only.** The progress views leave cancelled work out of their totals
  and show it in a column of its own (3.4).

The roll-up never moves a project into `for-human-review`: it still ends a project at `done`. Only the
guild's finishing call does that (3.5, 4.14), and only on a 4.1 or later server.

A plan cannot leave `open` unless its project is `approved` or `in-progress` and neither its
requirement nor its project is cancelled. `claim_plan` checks that, and also that the plan is `open`
and every plan it depends on is `done` (a cancelled dependency is not done, 4.25). Any failed check is
a `CONFLICT` and nothing is written.

### 3.2 plan_log

Append-only notes from the agent running a plan: `{id, plan_id, ts, agent, entry}`. This log is how
an interrupted run resumes. Read it with `list`, type `plan_log`, ordered by `ts` then `id`.

### 3.3 issue

```text
source    review      the project review found it
          execution   a plan failed while running; the plan stays in-progress and shows in v_plans_stuck
          discovered  an agent found it outside its plan; the plan is NOT stuck
          requirement a builder found a requirement wrong; the project goes back to proposed
          user        the user reported it
severity  critical, major, minor, nit
status    open, in-progress, done, wontfix
```

Rules the server enforces: `project` is required; an `execution` issue names its `plan`; a
`requirement` issue names its `requirement`; a `done` issue has a `fix_plan` or a `fix_ref` that is
not blank (for a requirement issue, `fix_ref` is `user approved`); a requirement or plan named by an
issue must sit under the issue's project.

**Issues and cancelled work (contract 4.2.0 or later).** A cancel of a project, requirement or plan
(a goal through its projects) moves the `open` and `in-progress` issues of that work to `wontfix`,
in the same transaction (4.24). Each gets the ordinary `moved` event and a `closed` event
`{reason, from, via, by?}`. So `wontfix` has three causes: `close_issue` (`via` `hand`, with a
reason), a cancel (`via` `cancel`, with `by`) and a plain `update_issue` (`via` `hand`, no reason).
A `wontfix` issue is never open, never counted as open, and never gets a fix plan. An issue filed
after a cancel, on cancelled work, is **not** closed (`create_issue` is not refused): it stays
`open` and `check_invariants` names it (`issue-open-on-cancelled-work`, 4.23). A server below 4.2.0
does none of this, so a `wontfix` issue there was closed by hand.

### 3.4 Views

`read_view` takes these names. Statuses read in the guild's words. Every row carries the same
columns as the local view of the same name.

| Group | Views |
|---|---|
| define | `v_goals_without_projects`, `v_projects_without_requirements`, `v_requirements_without_plans`, `v_plans_without_capabilities`, `v_projects_to_propose` |
| approve | `v_projects_proposed` (`stop_issues` above 0 means a builder stopped the run) |
| execute | `v_projects_ready`, `v_plans_ready`, `v_plans_blocked`, `v_plans_running`, `v_plans_stuck`, `v_plan_waits`, `v_unfinished_deps` |
| after the work | `v_projects_to_review`, `v_projects_to_document`, `v_goals_complete` (`auto_close` is its last column) |
| progress | `v_goal_progress` (adds `projects_cancelled`), `v_project_progress` (adds `requirements_cancelled`), `v_requirement_progress` (adds `plans_cancelled`): the totals leave cancelled work out |
| records | `v_open_issues`, `v_issues_without_fix`, `v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn` |
| library | `v_doc_current`, `v_doc_neighbors`, `v_doc_related`, `v_doc_tags` |
| feed | `v_recent_activity`, `v_brief` |

Must always be empty: `v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn`.

**Kumiai 4.1 and later add** (the local schema 14 has none of these, and a 4.0.0 server answers
`VALIDATION` for the view and has no such column or fact: ask only when finish-as is
`for-human-review`, 0.6):

| What | Detail |
|---|---|
| `v_projects_for_human_review` | the projects that wait, oldest first. Columns after `workspace_id`: `id, goal_id, priority, reviewed_at, documented_at, pull_request_url, waiting_since, title`. `waiting_since` is the time of the latest `moved` event to `for-human-review` |
| `v_goal_progress.projects_for_review` | appended column: the projects of the goal that wait. A waiting project counts in `projects_total` and not in `projects_done`. A missing column reads as 0 |
| `v_project_progress` | keeps its columns. A project that waits sorts between the running and the done ones |
| `v_unfinished_deps.dep_status` | a project that waits is listed as a dependency with `dep_status` `for-human-review`: what depends on it stays blocked |
| `v_brief` fact 27 | `projects_for_human_review`, the number of projects that wait. `v_brief` has **27 facts on 4.1 or later and 26 on 4.0.0**: never quote a fixed count, and use the fact only when it is there |
| `v_goals_complete` | never lists a goal that holds a waiting project: it is not complete |

Gone (do not read them): `v_plans_pending_approval`, `v_coverage_due` (gone with 4.0.0), and every
view of contract 1.x that named tasks, the graph, gates, findings or bugs. Cancelled work leaves
the counts of `v_brief` and of the open, ready and `without` views. `v_brief` has no `work_cancelled`
fact here, which the local board has.

`v_plans_ready` is the dispatch set: open plans of an approved or running project with nothing
holding them (their own dependencies and their project's dependencies are done). Cancelled plans,
and plans of a cancelled requirement or project, are never in it or in `v_plans_blocked`.

### 3.5 A project that waits for human review (Kumiai 4.1 and later)

The project status `for-human-review` exists on a Kumiai server of contract 4.1 or later, for
**projects only** (never a goal, requirement or plan). The local board, at schema 14, has no such
status, no column and no view for it. A session may use it only when its finish-as is
`for-human-review` (0.6).

- **Entry.** `update_project` with `status: "for-human-review"`, only from `done`, and only when
  `reviewed_by`, `reviewed_at` and `documented_at` are all set once the call is applied. The guild
  makes the call once, in the same call that stamps `documented_at` (4.14). It is refused
  (`CONFLICT`, nothing written) when the goal is `done` or `cancelled`, or when a requirement or a
  plan of the project is still live. A `reason` with it is `VALIDATION`. The board never moves a
  project into the status by itself.
- **Frozen.** While it waits, no requirement or plan can be added, moved, claimed, started,
  finished, cancelled or reopened, and `stop_project` is `CONFLICT`. The three stamps cannot be
  cleared. A title or body edit, an issue and a plan log line still work on the server, but the
  guild has no reason to make them. The guild spawns no agent for it.
- **Exits, all the owner's.** Mark done (`status: done`, the stamps stay), Send back
  (`status: in-progress` with a `reason` of 1 to 500 characters: the stamps are cleared by the
  board, `review_rounds` and the approval are kept, and one `sent-back` event keeps the reason) and
  cancel (`status: cancelled` with a `reason`, as for any project that is not done). The guild never
  makes a Mark done or a Send back, and never sends the three stamps as `null` with a Send back
  (ISSUE-096). It cancels one only when the user, present in a check-in, says to drop it.
- **The `sent-back` event** has the subject type `project` and the payload `{reason}`. Only the
  board writes it: `record_event` refuses the verb. Read the newest one with
  `list {"type": "event", "where": {"subject_type": "project", "subject_id": "PROJ-002",
  "verb": "sent-back"}, "order_by": [{"col": "id", "dir": "desc"}], "limit": 1}`; the payload comes
  back as an object or as a JSON string. The guild finds a Send back by event ids (the latest
  `sent-back` event of the project is newer than its latest `moved` event) and reads no key of the
  `moved` payload. `check-in/references/board-kumiai.md` § *After a Send back* says how it finds one
  and what the guild does with it.
- **Not done.** It counts as `projects_total` and not as `projects_done`, the goal that holds it is
  not complete and does not close, and a project or plan that depends on it stays blocked (`claim_plan`
  names it with its status). A shift that sees a project sent back inside its window counts it as
  started.
- **Optional `pull_request_url`.** An https address with a host, no space or control character and no
  `@` in the host, at most 500 characters. The guild sends it only when the owner gave one (4.14) and
  never sends `null`; it leaves out an address that fails any part of the rule.

---

## 4. Recipes

Every recipe shows the call and what comes back. `<ws>` is the workspace of 0.1. Calls that write
carry an `actor`.

### 4.1 Goal

```json
create_goal {"workspace": "<ws>", "actor": "orchestrator",
             "title": "Build a CMS system",
             "body": "Why it matters and who it is for.",
             "success_criteria": "Editors can publish without a developer.",
             "priority": 2}
```

Returns the row with its `key`. `success_criteria` is never empty. `auto_close` (true or false) is
optional and defaults to true. The board closes a goal by itself when it is complete (4.26), so
read the goal before closing it by hand: it may be done already. A person closes a goal whose
`auto_close` is false with `update_goal {key, status: "done", expect_status: "in-progress"}`,
after `v_goals_complete` lists it.

### 4.2 Project

```json
create_project {"workspace": "<ws>", "actor": "project-manager", "goal": "GOAL-001",
                "title": "Implement user registration",
                "body": "What this piece is, in one paragraph.",
                "priority": 3, "depends_on": ["PROJ-001"]}
```

A new project is `draft`. `depends_on` lists projects that must be `done` first, and is optional (a loop or a self link is refused).
Change a draft with `update_project {key, expect_status: "draft", ...}`. `update_project` also
takes `depends_on`: the list replaces the old one, and leaving it out keeps it. A project in any status other than `draft` is never
rewritten by the project manager: its requirements and plans are what the user approved.

**On Kumiai 4.1 or later**, `update_project` takes more: `status: "for-human-review"` (only from
`done`, with `reviewed_by`, `reviewed_at` and `documented_at` set once the call is applied) and
`pull_request_url` (an https address with a host, no space or control character and no `@` in the host, at most 500 characters; `null` clears it, omitted keeps it).
A `reason` is only for a cancel and for the owner's Send back, never for the guild's finishing call.
The guild uses the status in one place, 4.14, and only when the session's finish-as says so (0.6).

### 4.3 Propose

Read the drafts that are fully written (a requirement, a plan under every requirement, a capability
on every plan):

```json
read_view {"workspace": "<ws>", "view": "v_projects_to_propose"}
```

Then, for each one:

```json
propose_project {"workspace": "<ws>", "actor": "orchestrator", "key": "PROJ-002"}
```

`CONFLICT` when the project is not `draft`, or is not fully written (no requirement, a requirement
without a plan, or a plan without a capability). Re-read it and move on.

### 4.4 Approve

The user's one decision. Read what is waiting:

```json
read_view {"workspace": "<ws>", "view": "v_projects_proposed"}
```

Show each project with its requirements and plans (read them with `list`), and its `stop_issues`.
When `stop_issues` is above 0, show those issues first: the user is answering them by approving.
On the user's yes, **in a check-in**:

```json
approve_project {"workspace": "<ws>", "actor": "user", "key": "PROJ-002",
                 "approved_by": "user", "shape": "single"}
```

**In a shift**, only when the shift skill's rules allow it, `actor` and `approved_by` are
`orchestrator`. The call sets `status` `approved`, `approved_by` and `approved_at`, and writes the
event `approved`. `CONFLICT` when the project is not `proposed`. After a requirement stop, the
requirement issues the user just answered are closed in 4.12 with `fix_ref` `user approved`.

`approved_by` defaults to `actor`, and `shape` (`single`, `parallel` or `workflow`) defaults to
`single`. `update_project` refuses `status` `approved`: approval is only this call. It also refuses a
move back to `proposed` from `approved` or `in-progress`: that is only `stop_project` (4.5).

### 4.5 Stop on a wrong requirement

A builder that finds a requirement wrong writes no code that depends on it and reports it to the
orchestrator with the requirement key and what is wrong. The orchestrator then makes one call. It
resets every plan of the project that is `in-progress` to `open` (done plans stay done, and a reset
clears the claim, start and finish times), files an issue with `source` `requirement`, moves the
project back to `proposed`, and writes the event `stopped`. All of it lands or none of it does:

```json
stop_project {"workspace": "<ws>", "actor": "orchestrator", "key": "PROJ-002",
              "requirement": "REQ-004", "title": "REQ-004 asks for a field the API does not have",
              "body": "What is wrong, what the builder saw, what would fix it.",
              "severity": "major", "found_by": "developer-svelte"}
```

`CONFLICT` when the project is not `approved` or `in-progress`. It returns `{project, issue}`. The
user reads the issue in 4.4. `severity` defaults to `major` and `found_by` to `actor`.

### 4.6 Shape of a run

The orchestrator picks `single` (default), `parallel` (at most 4 builders, separate files) or
`workflow` (large) when it starts a project, and records it:

```json
update_project {"workspace": "<ws>", "actor": "orchestrator", "key": "PROJ-002",
                "shape": "parallel"}
```

### 4.7 Requirement

```json
create_requirement {"workspace": "<ws>", "actor": "project-manager", "project": "PROJ-002",
                    "title": "Users can register with an email",
                    "body": "The requirement, with acceptance criteria.", "priority": 2}
```

`project` is required. `update_requirement` takes `expect_status`. A requirement is never deleted:
a wrong one is rewritten while its project is `draft`, or stops the run (4.5).

### 4.8 Plan

```json
create_plan {"workspace": "<ws>", "actor": "strategist", "requirement": "REQ-004",
             "title": "Add the registration route",
             "body": "# Add the registration route\n\n## Goal\n...\n## Approach\n...\n## Steps\n1. [ ] ...\n\n## Verify\n...\n",
             "kind": "build", "files": ["src/routes/register/+page.svelte"], "priority": 2,
             "capabilities": [{"capability": "svelte"}, {"capability": "sveltekit"}], "depends_on": ["PLAN-003"]}
```

The plan, its capabilities and its dependencies land in one transaction. `kind` is `build` or
`fix`. `capabilities` is a list of `{"capability": word}` objects, a word being lowercase letters, digits and `-` and starting with a letter, all required, matched
for equality against the `capabilities:` of an agent file. There is no `agent` and no approval.
The plan starts `open` and runs when its project is approved. `set_plan_capabilities` replaces the
set (`{plan, capabilities: [{capability}]}`); `add_plan_dependency {plan, depends_on}` and `remove_plan_dependency {plan, depends_on}` change one edge. A strategist changes a plan
only while its project is `draft`.

### 4.9 Claim, log, finish: the builder's own calls

```json
claim_plan {"workspace": "<ws>", "actor": "developer-svelte", "plan": "PLAN-004"}
log_plan   {"workspace": "<ws>", "actor": "developer-svelte", "plan": "PLAN-004",
            "entry": "Step 2 done: route added, test written."}
finish_plan {"workspace": "<ws>", "actor": "developer-svelte", "plan": "PLAN-004",
             "entry": "Done. Tests pass."}
```

`claim_plan` moves an open, ready plan in an approved or running project to `in-progress` and sets
`claimed_by` (the `agent` field, which defaults to `actor`) and `started_at`. `CONFLICT` when the plan is not open, a dependency is not done, or
the project is not approved: nothing is written, and the builder stops and reports. `finish_plan`
moves it to `done`, sets `finished_at` and appends the optional `entry` to the log. Log every step
as it ends: the log is how a run resumes. To resume, read the log (3.2) and `claim_plan` is not
called again for a plan that is already `in-progress` and claimed by you.

A builder never moves a project, a requirement or an issue.

### 4.10 A failed plan, and a retry

A plan that fails stays `in-progress`. The orchestrator files an execution issue:

```json
create_issue {"workspace": "<ws>", "actor": "orchestrator", "source": "execution",
              "project": "PROJ-002", "requirement": "REQ-004", "plan": "PLAN-004",
              "severity": "major", "found_by": "developer-svelte",
              "title": "PLAN-004 failed: the route test hangs",
              "body": "What happened, the last log line, what was tried."}
```

`v_plans_stuck` lists it. When the cause is fixed, retry: close the issue (4.12), then put the plan
back to open and let a builder claim it again:

```json
update_plan {"workspace": "<ws>", "actor": "orchestrator", "key": "PLAN-004",
             "expect_status": "in-progress", "status": "open"}
```

### 4.11 Issues by source

One call per issue. `project` is always required, and `requirement` and `plan` must sit under it.

```json
create_issue {"workspace": "<ws>", "actor": "orchestrator", "source": "review",
              "project": "PROJ-002", "requirement": "REQ-004", "severity": "major",
              "found_by": "reviewer", "file": "src/routes/register/+page.server.ts", "line": 42,
              "title": "Password is logged on failure", "body": "Why it is wrong and how to see it."}
```

- **review**: the reviewer returns findings and writes nothing. The orchestrator files each as an
  issue with `actor` `orchestrator` and `found_by` the reviewer's name.
- **execution**: 4.10.
- **discovered**: a builder files it itself, outside its plan's scope, with `source` `discovered`.
  The plan is not stuck.
- **requirement**: only `stop_project` (4.5) writes this source.
- **user**: `source` `user`, `found_by` `user`.

### 4.12 Fix plans, and closing an issue

A fix plan is a plan of kind `fix` under a requirement of the issue's project. Fix plans run
without a new approval. Create it, then link the issue:

```json
create_plan  {"workspace": "<ws>", "actor": "strategist", "requirement": "REQ-004",
              "title": "Stop logging the password", "kind": "fix", "body": "...",
              "capabilities": [{"capability": "svelte"}]}
update_issue {"workspace": "<ws>", "actor": "orchestrator", "key": "ISSUE-009",
              "expect_status": "open", "status": "in-progress", "fix_plan": "PLAN-012"}
```

When the fix plan is done, close the issue:

```json
update_issue {"workspace": "<ws>", "actor": "orchestrator", "key": "ISSUE-009",
              "expect_status": "in-progress", "status": "done"}
```

A `done` issue needs its `fix_plan` or a non-blank `fix_ref` (a commit, a pull request, a release,
or `user approved`). `wontfix` needs no reference.

**Drop an issue with a reason, and take it back.** Which call depends on the session fact `close-as`
(0.6). On `close-issue` (contract 4.2.0 or later):

```json
close_issue  {"workspace": "<ws>", "actor": "orchestrator", "key": "ISSUE-009",
              "expect_status": "open", "reason": "The importer was dropped, so there is nothing to fix."}
reopen_issue {"workspace": "<ws>", "actor": "orchestrator", "key": "ISSUE-009",
              "expect_status": "wontfix"}
```

`close_issue` closes an `open` or `in-progress` issue as `wontfix` with a required reason of 1 to 500
characters after trimming, with no NUL character; the reason is never written into the issue body for
this. It writes the `moved` event and a `closed` event `{reason, from, via: "hand"}`. The issue keeps
its `fix_plan_id` and `fix_ref`, and an issue on cancelled work can be closed too. A blank, missing or
too long reason is `VALIDATION`; a `done` or `wontfix` issue is `CONFLICT` and the message names its
status. `reopen_issue` moves a `done` or `wontfix` issue to `open` with no reason: the history is the
`moved` event. An `open` or `in-progress` issue is `CONFLICT` naming its status, and so is an issue
whose own project, requirement or plan is cancelled (the message names the row to reopen first).
Reopening the work alone never reopens an issue. `expect_status` guards the status you just read.
Report a `CONFLICT`, never work around it. On `update-issue` (contract 4.0.x and 4.1.x) never call
either tool: use `update_issue` with `status: "wontfix"` and the reason in `body`, as before. The
local equivalent of both tools is `board-sql.md` § *Close or reopen an issue*.

`v_issues_without_fix` lists open issues that
still need a fix plan (not the requirement ones). **A fix plan in a project that is already `done`:** `claim_plan` is refused while the project is
`done`. Before the fix plans run, the orchestrator reopens the requirement of each fix plan and
moves the project back to `in-progress` in ONE call that also clears the review and documentation
marks (4.13 and 4.14 write them again after the fix round):

```json
update_requirement {"workspace": "<ws>", "actor": "orchestrator", "key": "REQ-004",
                    "expect_status": "done", "status": "open"}
update_project {"workspace": "<ws>", "actor": "orchestrator", "key": "PROJ-002",
                "expect_status": "done", "status": "in-progress",
                "reviewed_by": null, "reviewed_at": null, "documented_at": null}
```

`review_rounds` is kept, so the next review knows it is the second.

### 4.13 Record the review

After the reviewer's findings are filed as issues, the orchestrator records the review in one call.
The reviewer must not have built a plan in this project (the server refuses it as `VALIDATION`, and
`v_review_conflicts` must stay empty):

```json
update_project {"workspace": "<ws>", "actor": "orchestrator", "key": "PROJ-002",
                "reviewed_by": "reviewer", "reviewed_at": "2026-12-05T10:30:00Z",
                "review_rounds": 1}
```

`review_rounds` counts reviews that finished. After fix plans run, the orchestrator reviews once
more (a different or fresh reviewer, never a builder), records `review_rounds` 2, and what is left
goes to the user. Take the time from the `generated_at` fact of `v_brief`.

### 4.14 Record the documentation

The librarian writes docs (4.16) and reports. The orchestrator then marks the project, and the call
depends on the session fact finish-as (0.6):

- **finish-as `done`** (a 4.0.x server): `documented_at` alone, and the project stays `done`.

```json
update_project {"workspace": "<ws>", "actor": "orchestrator", "key": "PROJ-002",
                "documented_at": "2026-12-05T11:10:00Z"}
```

- **finish-as `for-human-review`** (contract 4.1 or later): one call that sets `status:
  "for-human-review"` and `documented_at` together, with `pull_request_url` only when an https
  address that passes the whole rule (a host, no space or control character, no `@` in the host, at
  most 500 characters) is known. `check-in/references/board-kumiai.md` § *Close the documentation* is the one
  source of that call, its rules and what a refusal does; it is not copied here.

The server refuses a `documented_at` on a project that was not reviewed.

The librarian is skipped only when every doc of the project has an `updated_at` at or after the
project's `reviewed_at` (the doc row carries `created_at` and `updated_at`); a project the owner sent
back always gets its docs refreshed. The rule is written once, in `board-kumiai.md` § *Close the
documentation*.

### 4.15 Tools the plugin no longer uses

Plugin 11.2.0 removed the QA discipline, and the Kumiai server followed with 4.0.0. The
tools `upsert_coverage`, `create_inspection`, `update_inspection` and `set_inspection_verdict` and
the view `v_coverage_due` are **gone**: a call to one fails. There is no issue source `qa`. See
[`../../../docs/migration-v11-2.md`](../../../docs/migration-v11-2.md).

How a local board gets into Kumiai is section 4.27.

### 4.16 Doc write

```json
upsert_doc {"workspace": "<ws>", "actor": "librarian", "slug": "user-registration-flow",
            "title": "User registration flow", "body": "How it works now.",
            "kind": "technical", "status": "current", "project": "PROJ-002",
            "author": "librarian", "tags": ["auth", "registration"]}
```

A new doc defaults to `kind` `reference` and `status` `current`. On update, omitted fields keep
their value and the previous body is saved as a revision. `tags` replaces the doc's tag set: send
the whole set. A tag is lowercase letters, digits and `-`. Read the vocabulary first with
`read_view v_doc_tags` and reuse words. `kind` is `business`, `technical`, `decision`, `research`,
`runbook` or `reference`; `status` is `draft`, `current`, `superseded` or `rejected`.

### 4.17 Edges: link and unlink

```json
link   {"workspace": "<ws>", "actor": "librarian", "rel": "refines",
        "from": {"type": "doc", "id": "user-registration-flow"},
        "to": {"type": "doc", "id": "auth-overview"}, "note": "narrower topic"}
unlink {"workspace": "<ws>", "actor": "librarian", "rel": "refines",
        "from": {"type": "doc", "id": "user-registration-flow"},
        "to": {"type": "doc", "id": "auth-overview"}}
```

`rel` is `relates-to`, `refines`, `depends-on`, `supersedes` or `contradicts`. Both ends must exist
(`NOT_FOUND` otherwise), and a repeat is harmless. Find what to link to with `read_view`
`v_doc_related` (shared tags) and `doc_neighbors {type: "doc", id, rel?}` (one hop, both
directions). There is no traversal: loop in the caller and cap it.

### 4.18 Supersede a doc

```json
supersede_doc {"workspace": "<ws>", "actor": "orchestrator", "old_slug": "auth-v1",
               "new": {"slug": "auth-v2"}, "note": "replaced after PROJ-002"}
```

One call writes the `supersedes` edge from the new doc to the old one and sets the old doc
`superseded`. When the librarian already wrote `auth-v2`, omit `title` and `body` and the doc is left
as written. To create the new doc in the same call, give `title` and `body` together.

### 4.19 Event record

```json
record_event {"workspace": "<ws>", "actor": "orchestrator", "verb": "released",
              "subject_type": "project", "subject_id": "PROJ-002",
              "payload": {"version": "v1.2.0"}}
```

Triggers write the events of ordinary moves: `created`, `moved`, `approved`, `stopped`, `claimed`,
`logged`, `reviewed`, `documented`, `linked`, `unlinked`, `tagged`, `cancelled` and, since 4.2.0,
`closed` (and `record_event` refuses the verbs the board owns, `cancelled` and `closed` included).
The `closed` event has the subject `issue`: it follows the `moved` event of an issue that goes from
`open` or `in-progress` to `wontfix`, with the payload `{reason, from, via, by?}` (`reason` is left out
for a plain `update_issue`, `via` is `hand` or `cancel`, `by` is the row cancelled directly and comes
with `cancel`). Only write by hand
what no move writes (`released`, the shift verbs of 4.21). `record_event` is not idempotent: after
a timeout, read `event` for the verb and subject before you write again.

### 4.20 Last check-in state

Read at the start, write last:

```json
get_state {"workspace": "<ws>", "key": "last-checkin"}
set_state {"workspace": "<ws>", "actor": "orchestrator", "key": "last-checkin",
           "value": "2026-12-05T18:42:10Z"}
```

`get_state` returns `{"rows": [{key, value}]}`. No row, or the text `null`, or a value that is not an
ISO-8601 time, means no last check-in: read everything. **A mark later than the server clock** (the
`generated_at` fact of `v_brief`) is refused: report it, read as for no mark, and do not write over
it without the user's word. Write the mark last, once the summary is reported, and record nothing
after it. The `actor` key of `set_state` writes nothing: attribution is per call. A release is
recorded under `release:<version>` as a string that holds JSON.

### 4.21 Shift events

A shift writes three events by hand, with `actor` `orchestrator`, `subject_type` `shift`:
`started`, `resumed`, `ended`. An open shift is a `started` event with no `ended` event of the same
`subject_id`. Never start a second one:

```json
read   list {"workspace": "<ws>", "type": "event",
             "where": {"subject_type": "shift", "verb": ["started", "ended"]},
             "order_by": [{"col": "id", "dir": "desc"}]}
write  record_event {"workspace": "<ws>", "actor": "orchestrator", "verb": "started",
                     "subject_type": "shift", "subject_id": "shift-2026-12-05T18:00:00Z",
                     "payload": {"budget": "4h"}}
```

Page to the end (0.3) before you decide none is open. Pair rows by `subject_id`.

### 4.22 Daily reads

| Question | Call |
|---|---|
| the numbers | `read_view v_brief` (the facts: `generated_at`, `actor`, counts of goals, projects, plans, issues, docs and cancelled work) |
| goals with no project | `read_view v_goals_without_projects` |
| drafts that wait for a requirement or a plan | `v_projects_without_requirements`, `v_requirements_without_plans`, `v_plans_without_capabilities` |
| drafts ready to propose | `v_projects_to_propose` |
| waiting for the user | `v_projects_proposed` |
| what to build now | `v_projects_ready`, then `v_plans_ready` |
| waiting, running, stuck | `v_plans_blocked`, `v_plans_running`, `v_plans_stuck` |
| to review, to document | `v_projects_to_review`, `v_projects_to_document` |
| waiting for human review (Kumiai 4.1 or later only) | `v_projects_for_human_review` (oldest first), and the fact `projects_for_human_review` of `v_brief` |
| goals the board did not close (standing goals) that look complete | `v_goals_complete` (rows with `auto_close` false: the board leaves those to a person) |
| standing goals | `list` with `type: goal` and `where: {"auto_close": false}` |
| progress | `v_goal_progress`, `v_project_progress`, `v_requirement_progress` (their totals leave cancelled work out; read it in `projects_cancelled`, `requirements_cancelled`, `plans_cancelled`) |
| cancelled work and why | `list event` with `{"verb": "cancelled", "subject_type": "plan"}` (the reason is `payload.reason`), or `v_recent_activity` |
| open issues | `v_open_issues`, `v_issues_without_fix` |
| what moved since the last check-in | `list event` with `{"ts": {"op": ">", "value": "<mark>"}}`, or `v_recent_activity` |
| search goals and projects | `search {query}` |
| search docs | `search_docs {query, kind?}` |
| one row | `get {type, key}` |

Page every read to the end (0.3). A requirement's text is `get {type: "requirement", key}`. A plan's
body, capabilities and dependencies are `get {type: "plan", key}`.

### 4.23 Invariants and the fingerprint

```json
check_invariants {"workspace": "<ws>"}
check_invariants {"workspace": "<ws>", "process": "check-in"}
fingerprint      {"workspace": "<ws>"}
```

`check_invariants` runs the global assertions `G1` to `G11` of `${CLAUDE_PLUGIN_ROOT}/docs/expectations.md` and, with
`process`, the globals and then that process's ids: `check-in` (`C1.a` to `C6`), `shift` (the check-in
ids, then `S1` to `S5`), `brief` (`B2`) or `dashboard` (the globals only). The `qa` and `release`
processes are gone with 4.0.0. Any other `process` is `VALIDATION`. It returns `{ok, failures: [{id, description, rows}], checked, skipped: [{id, reason}]}`. `skipped` names
the assertions the server cannot run: `G2.version`, `G4.bad-timestamp` and `G11.id-gap` always, `S.clean-tree`
and `S6` for `shift`, `B1` for `brief`, `D1` and `D2` for `dashboard`. Nothing is advisory: `ok` is false
when any failure exists. **On Kumiai 4.1 or later** G5 also
returns the breach `for-human-review-unsound`: a project that waits for human review lacks
`reviewed_by`, `reviewed_at` or `documented_at`, its goal is `done` or `cancelled`, or a requirement
or plan of it is live. **On Kumiai 4.2.0 or later** G5 also returns the breach
`issue-open-on-cancelled-work`: an issue that is `open` or `in-progress` while its own project,
requirement or plan is `cancelled` (an issue filed after the cancel). Its rows are `[breach, issue key,
detail]`, the detail naming the cancelled row. Close it with a reason (4.12). A server below 4.2.0 does
not return it. Report each breach with its rows, never work around it. The local board has no
`for-human-review` status and no such invariant, and has the second breach too
(`${CLAUDE_PLUGIN_ROOT}/docs/expectations.md` G5). `fingerprint` returns a count, a highest key and a digest per table, and the event
count: take one before and one after a step that must not change the board, and compare whole
entries.

### 4.24 Cancel work, with a reason

Work that will not be built is **cancelled**, with a reason. It is never renamed (no "[DROPPED] ..."
titles) and never left open. The history stays. The orchestrator, or the user, makes the move: a
builder, a strategist or a project manager reports that work is not needed and does not cancel it.
There is one call per level, and it is the same call that moves any other status:

```json
update_plan        {"workspace": "<ws>", "actor": "orchestrator", "key": "PLAN-007",
                    "expect_status": "open", "status": "cancelled",
                    "reason": "The editor saves on its own now."}
update_requirement {"workspace": "<ws>", "actor": "orchestrator", "key": "REQ-004",
                    "status": "cancelled", "reason": "Out of scope for this release."}
update_project     {"workspace": "<ws>", "actor": "orchestrator", "key": "PROJ-003",
                    "status": "cancelled", "reason": "The team dropped the importer."}
update_goal        {"workspace": "<ws>", "actor": "orchestrator", "key": "GOAL-002",
                    "status": "cancelled", "reason": "The idea was dropped."}
```

- **The reason** is 1 to 500 characters after trimming, with no NUL character. A missing, blank or
  too long reason is `VALIDATION` and nothing is written. A `reason` sent with any other status is
  `VALIDATION` too.
- **From where.** The list of statuses and what each level cancels from is in the local
  `references/schema.md`, section *Statuses*. A **done row cannot be cancelled**, and a cancelled one
  cannot be cancelled again: both are `CONFLICT`. A running plan can be cancelled and keeps its
  claim.
- **The cascade** is one transaction. Cancelling a goal cancels its projects that are not done or
  cancelled, and what is below them. A project cancels its requirements and their plans, a
  requirement its plans. Done children stay done and what is below them is not touched. It all lands
  or nothing does.
- **The result** is the row with `cancel: {cascade, waiting}` next to it. `cascade` is the count of
  rows cancelled with it, by level (`projects`, `requirements`, `plans`) and, on a server of contract
  4.2.0 or later, `issues`: the number of issues the cancel closed (see the bullet "A cancel closes the
  issues" below). `waiting` lists the keys of
  open plans and projects that **depend on** a plan or project this call cancelled. They stay
  blocked (4.25): tell the user, then remove the dependency, or reopen the cancelled row, or cancel
  the waiting row too.
- **The event.** Every row that becomes cancelled gets one `cancelled` event after its own `moved`
  event, with the call's `actor`. The payload is `{reason, from}`. The row cancelled directly adds
  `cascaded` (the count by level, `issues` included since 4.2.0, a zero left out), and each row
  cancelled with it adds `by` (the key of the row cancelled directly). **Only the board writes it:
  `record_event` refuses the verb `cancelled`.** The reason of a row is the `reason` of its latest
  `cancelled` event:

  ```json
  list {"workspace": "<ws>", "type": "event",
        "where": {"verb": "cancelled", "subject_type": "plan", "subject_id": "PLAN-007"},
        "order_by": [{"col": "id", "dir": "desc"}], "limit": 1}
  ```

- **A cancel closes the issues of the cancelled work (contract 4.2.0 or later).** In the same
  transaction every issue that is `open` or `in-progress` and whose own project, requirement or plan
  is cancelled (directly or through the cascade) moves to `wontfix`. It gets the `moved` event and a
  `closed` event `{reason, from, via: "cancel", by}` with the actor of the cancel, where `by` is the
  row cancelled directly and the reason reads `<KEY> was cancelled: <reason>` (cut to 500
  characters). The cancel of a goal closes none itself: its projects do, and an issue on a project that
  is `done` stays as it is. A `done` or `wontfix` issue, one linked only by `fix_plan_id` to a cancelled
  plan, and an issue with no project, requirement or plan of its own are left alone, and a closed issue
  keeps its `fix_plan_id` and `fix_ref`. **Read `cascade.issues` of the result and do not close those
  issues again, and never plan a fix for them.** On a server below 4.2.0 a cancel closes no issue: do
  not expect `issues` in the result. An issue filed afterwards on cancelled work stays `open` until it
  is closed by hand (4.12): `check_invariants` names it (4.23).
- **Cancelling lets the roll-up run.** A cancelled plan counts as finished for its requirement, and a
  cancelled requirement for its project (3.1), so cancelling the last live child can finish the row
  above it, and the board can then close the goal (4.26).

### 4.25 Reopen, live children and cancelled dependencies

A cancelled row is brought back with the reopen word of its level, and only with it:

| Level | Call | What it does |
|---|---|---|
| goal | `update_goal` `status: "open"`, from `cancelled` or `done` | ends `open`, or `in-progress` when a project of it runs or is done. It keeps its `auto_close` |
| project | `update_project` `status: "draft"`, from `cancelled` | clears `approved_by`, `approved_at`, `reviewed_by`, `reviewed_at` and `documented_at`: it must be proposed and approved again |
| requirement | `update_requirement` `status: "open"`, from `cancelled` | its plans stay cancelled until each is reopened |
| plan | `update_plan` `status: "open"`, from `cancelled` | clears `claimed_by`, `started_at` and `finished_at` |

- **A reopen writes only the ordinary `moved` event** and reopens nothing below the row. A cancelled
  row moves only to its reopen word (a cancelled project only to `draft`): anything else is
  `CONFLICT`. Only a cancelled row can be reopened (and a done goal). Any other row is `CONFLICT`.
  **A reopen reopens no issue**: an issue a cancel closed stays `wontfix` until `reopen_issue` takes it
  back, and that is refused while its work is still cancelled (4.12).
- **A reopen is refused while the parent is cancelled or done**, so reopen from the top: a plan
  waits for its requirement, a requirement for its project, a project for its goal. The message names
  the parent to reopen first.
- **A cancelled parent takes no live child.** `create_project`, `create_requirement`, `create_plan`
  and the four `update_*` calls are refused with `CONFLICT` when they would put a live row (a project
  that is not done or cancelled, a requirement or plan that is not done or cancelled) under a
  cancelled parent, whether by creating it, by moving its status, or by giving it a new parent. The
  message names the row and the cancelled parent and says to reopen the parent first. A done or
  cancelled child may sit under a cancelled parent.
- **A cancelled parent starts no work.** `claim_plan` is refused for a plan whose requirement or
  project is cancelled. A cancelled plan, and a plan of a cancelled requirement or project, is not in
  `v_plans_ready` or `v_plans_blocked`.
- **A cancelled dependency is not done.** A plan or project that depends on one stays held:
  `v_unfinished_deps` lists it with `dep_status` `cancelled`, `v_plan_waits` and `v_plans_blocked` still
  give the reason, and `claim_plan` refuses with a message that names the cancelled dependency. A
  cancel never removes a dependency. The owner decides: `remove_plan_dependency` (or `depends_on` of
  `update_project`), or reopen the cancelled row.
- **`import_guild` refuses** a file that holds a live child under a cancelled parent (4.27).

### 4.26 Goals that close by themselves, and standing goals

A goal is **complete** when it has at least one project that is `done`, every project is `done` or
`cancelled`, and every done project is documented (`documented_at`). A goal whose projects are all
cancelled, and a goal with no project, are not complete. When a project of a goal becomes `done` or
`cancelled`, or gets its `documented_at`, the board moves a complete goal to `done` by itself, if its
`auto_close` is true (the default). `v_goals_complete` is the same rule as a view, with `auto_close` as
its last column. **Check-in no longer closes goals one by one:** it reads the goal first, because the
board may have closed it already.

- **A standing goal** (one that must stay open) has `auto_close` false. Set it when the goal is
  made, or later, alone or with other fields:

  ```json
  create_goal {"workspace": "<ws>", "actor": "orchestrator", "title": "Keep pages fast",
               "success_criteria": "Page weight stays under budget.", "auto_close": false}
  update_goal {"workspace": "<ws>", "actor": "orchestrator", "key": "GOAL-003", "auto_close": false}
  ```

  A value that is not true or false is `VALIDATION`. **Setting the switch closes nothing, reopens
  nothing and writes no event**, so a goal that is complete when you turn the switch on stays open
  until a project of it changes again.
- **With the switch off** the board never closes the goal, but `v_goals_complete` still lists it,
  so a check-in or brief can say "this looks complete, close it by hand if you agree". The owner
  closes it with `update_goal {key, status: "done"}`, and can close any goal by hand whatever the
  switch says.
- **Reopening** a closed or cancelled goal keeps its `auto_close`. The board then closes it again
  only when a project of it next becomes done, cancelled or documented.
- **Find the standing goals:** `list {type: "goal", where: {"auto_close": false}}`.
- **Importing** sets every goal to true (4.27): list the standing goals afterwards and switch them off.

### 4.27 Import a local board

A local board (`.guild/guild.db`) goes into Kumiai with `import_guild`, once, into an **empty**
workspace (`CONFLICT` when the workspace already holds guild data). The plugin ships no export helper.
The file is made by the Kumiai repository's own tool, run by whoever owns the Kumiai server checkout:
`pnpm guild:import <project> --export board.json` writes the `source`, and `pnpm guild:import <project>
--workspace <id>` imports the file straight into the server's database with the same code.

```json
import_guild {"workspace": "<ws>", "actor": "user", "source": {"schema_version": 12, "goal": [...], ...},
              "dry_run": true}
```

Always run it with `dry_run: true` first: it does everything and rolls it back, and returns
`{workspace, dry_run, counts, goals_auto_close_off, issues_closed, warnings}`. Read the `warnings`
and `issues_closed`, then run it again without `dry_run`.

**What a Kumiai 4.x server reads and refuses:**

- **A project that waits for human review** (`for-human-review`, Kumiai 4.1 or later) imports as the
  file has it: the importer writes it as `done` and moves it once its requirements and plans are in,
  and the database then checks the entry rule (a refusal is `VALIDATION`, naming the project). A local
  board has no such status, so a local file holds none. `pull_request_url` is **never imported** (the
  local board has no such column), so an imported waiting project has no address.
- It reads `schema_version` **12** (guild plugin 11.2.x) and, since 4.1.0, **13** (11.3.0 and later;
  a 4.0.0 server read 12 only). A schema 11 file is refused with `VALIDATION` and the way
  forward: upgrade the plugin and the local board, then import again. A guild 9 or 10 file is refused
  too: guild 11 is a fresh start.
- A file that names a `coverage`, `inspection` or `inspection_coverage` table, an issue of source
  `qa`, or a knowledge edge of those types is refused (`VALIDATION`). Local boards of plugin 11.2.0
  and later hold none of them.
- Cancelled goals, projects, requirements and plans, and their `cancelled` events, import as the file
  has them. A cancelled row with no `cancelled` event is a **warning**, and no event is made up.
- A **live row under a cancelled parent** is refused (`VALIDATION`, with the database's words
  behind the table name, nothing written). A local board cannot make one by its own rules, so it comes
  from a hand edit: run `guild:validate` on the local board first (`cancelled-parent-live-child`).
- Keys are kept. Integer ids (plan log lines, events) are renumbered and every reference follows.
  The event feed is the file's own.

**What a schema 13 board means.** Plugin 11.3.0 put the local board at schema **13**: it adds
`goal.auto_close`. The local schema was still 13 in plugin 11.4.0 (no table changed). What happens
depends on the server:

1. **A Kumiai 4.1 or later server** reads schema 13 files and reads `auto_close` (1 is true, 0 is
   false; a goal row with no key, as in a schema 12 file, takes true). An imported standing goal keeps
   its switch. `goals_auto_close_off` of the result counts the goals imported with the switch off.
2. **A Kumiai 4.0.0 server** reads schema 12 files only, and loses `auto_close`: every imported goal
   gets true. Expect `VALIDATION` for a file that says 13: report it to the server owner with the
   message, and **do not edit the number by hand**. Import from a version 12 board instead (the
   `.guild/guild.v12.db` that `upgrade-12-to-13.sh` leaves is one, or export before you upgrade), and
   switch the standing goals off by hand afterwards (`update_goal {key, auto_close: false}`, 4.26),
   **before** any project of the goal changes, or the board may close it.

**What a schema 14 board means.** Plugin 11.5.0 put the local board at schema **14**. Version 14
changes **no table and no column** (it adds a trigger, a view and a rule: a cancel closes the issues of
the cancelled work), so the rows of a version 14 board are exactly the rows of a version 13 board. A
Kumiai 4.2.0 server reads `schema_version` 12 and 13 only and refuses 14 (`VALIDATION`, naming the
readable versions). **So a version 14 board is sent to `import_guild` marked as `schema_version` 13**:
that is the one case where the number is written for the file, because the tables are those of 13. The
server closes the issues that are `open` or `in-progress` on cancelled work during the import anyway
(after the rows and events of the file are in, as the actor `import`, one `moved` and one `closed`
event each, counted as `issues_closed` in the result, also with `dry_run`; `counts` stays the file's
own rows), so a board that was never upgraded, or one that kept an issue open on cancelled work,
gives the same result as an upgraded one. Read `issues_closed` in the dry run and tell the user. The file's `upgrade-v14`, `close-on-upgrade` and
`actor-before-upgrade` `guild_state` keys are merged like any other key.

After an import: `check_invariants {workspace}` (expect `ok: true`, `${CLAUDE_PLUGIN_ROOT}/docs/expectations.md`), take
`fingerprint`, and list the standing goals again.

---

## 5. Things not to do, and known limits

### 5.1 Never do

- Never open `.guild/guild.db` or run `tursodb` on a Kumiai project.
- Never guess `workspace`. It comes from `.guild/config.yaml` and nowhere else.
- Never mix tool prefixes in one run (0.1).
- Never approve a project for the user, and never write `approved_by` `user` unless the user said
  yes in this session.
- Never claim, log or finish a plan for another agent, and never move a project, requirement or
  issue from a builder.
- Never let a reviewer record a review of a project it built a plan in.
- Never retry a create blind after a timeout (0.2).
- Never widen a word the server refused. Fix the input.
- Never move a status that roll-up moves (3.1).
- Never rename dropped work ("[DROPPED] ...", "obsolete"): cancel it with a reason (4.24).
- Never write a `cancelled` event: `record_event` refuses it, and the board writes it. The same
  holds for `sent-back` (4.1 or later).
- Never move a project that waits for human review: no Mark done, no Send back, no write under it
  (3.5). Never use the status on a 4.0.0 server or on a local board, and never send
  `pull_request_url` as `null` or build an address.
- Never create a row `cancelled`, and never close a goal by hand before you read it: the board may
  have closed it (4.26).
- Never delete work. The delete tools of goals and projects are for direction rows only, and are
  never called by a skill without the user's word. Requirements, plans and issues are retired by
  status.

### 5.2 Known limits

- **One transaction per call.** A recipe that needs two calls (4.12 creates a plan then links the
  issue) can stop between them. Re-read both rows and
  finish the second call. Do not repeat the first.
- **The server does not enforce who moves a status.** `check_invariants` finds a breach afterwards.
- **A project made in the Kumiai web app** reads `draft` or `in-progress` on the guild surface
  (0.5), may have no goal success criteria set by the guild, and the web app may show the same
  project in its own words.
- **A guild 10 workspace is not converted.** Start a new workspace, or import a local board
  (`import_guild`, into an empty workspace, 4.27).
