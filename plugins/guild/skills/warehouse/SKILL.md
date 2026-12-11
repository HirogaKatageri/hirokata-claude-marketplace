---
name: warehouse
description: >
  The guild's warehouse: how to read and write guild data, with SQL against the
  local tursodb board by default, or with the Kumiai MCP tools when the project's
  .guild/config.yaml says `backend: kumiai`. Load this before touching anything in the guild database:
  goals, projects, requirements, plans, plan capabilities, plan dependencies,
  issues, work logs, project approval, or the event feed. Also load it
  for the LIBRARY: documentation, decisions and ADRs, how a doc relates to
  another, what superseded what, and tags. Also for the board, the brief,
  "what's next", "what moved", roster gaps, or a capability match. The roster
  itself lives in the agent files, and this skill says where. Trigger phrases
  include "guild board", "guild brief", "approve a project", "file an issue",
  "log work", "plan ready", "the roster", "match an agent", "guild.db",
  "tursodb", "kumiai", "warehouse", "guild database", "guild SQL", "write a doc", "the
  library", "decision record", "ADR", "link a doc", "tag a doc", "supersede a
  decision", "doc neighbors", "linear", "orca linear".
  When `.guild/config.yaml` says `backend: linear`, the board is a Linear team, read and
  written with `orca linear` and the Linear MCP tools (see `references/linear.md`).
allowed-tools: Bash(tursodb *), mcp__plugin_guild_kumiai__*, mcp__kumiai__*, mcp__claude_ai_kumiai__*, Bash(orca linear *), mcp__plugin_guild_linear__*, mcp__linear__*, mcp__claude_ai_Linear__*
user-invocable: false
---

# The warehouse

## Step 0 — which backend is this board on?

```bash
backend=$(awk '/^backend:/ {print $2}' .guild/config.yaml 2>/dev/null); echo "${backend:-local}"
```

- **`local`, or no `backend:` line** — everything below applies. `tursodb` is the tool and you
  write SQL.
- **`kumiai`** — the board is a Kumiai workspace, served as tools. **Load
  `${CLAUDE_SKILL_DIR}/references/kumiai.md` and follow it instead of everything below** (the local connection steps,
  the hex rule, the SQL). It says which tool prefix to use, how the workspace is found in
  `.guild/config.yaml`, how the version is checked (contract 4.x), and has one recipe per
  operation. Never fall back to `tursodb` in a kumiai project, because a write to the wrong board
  is a write nobody else will read. If no Kumiai tool is connected, stop and say so.
- **`linear`** — the board is the team's Linear workspace, served by `orca linear` and the Linear MCP
  tools. **Load `${CLAUDE_SKILL_DIR}/references/linear.md` and follow it instead of everything below** (the local
  connection steps, the hex rule, the SQL). It says how the team is read from `.guild/config.yaml`,
  which tool prefix to use, which tool does what, how the setup is checked, and has one recipe per
  operation. Never fall back to `tursodb` or to the Kumiai tools in a Linear project, because a write
  to the wrong board is a write nobody else will read. If Orca or the Linear MCP tools are not
  connected, stop and report it: the exact setup messages are in `${CLAUDE_SKILL_DIR}/references/linear.md`. A missing
  team is a stop of its setup check, and there is no default team.
- **Any other value, or a `kumiai:` or `linear:` block with no `backend:` line** — stop and ask the
  user which backend the board uses. Never read it as `local`.

The roster is the agent files. The database does not store it.
On Linear the roster is also the agent files. Linear does not store it.

## Local — `tursodb`

`tursodb` is the tool. There is no guild command: you write SQL. The schema carries the guild's
rules as CHECK constraints, views and triggers, so read what is already there instead of
inventing your own spelling of a rule.

## Connect

```bash
export PATH="$HOME/.turso:$PATH"
printf "SELECT fact, value FROM v_brief;\n" | tursodb -q -m list .guild/guild.db
```

Cloud boards (`.guild/config.yaml` has `mode: cloud`) use the other binary and the URL
from the env var named in that file:

```bash
printf "SELECT fact, value FROM v_brief;\n" | turso db shell "$(printenv TURSO_DATABASE_URL)"
```

The schema lives at `${CLAUDE_PLUGIN_ROOT}/schema.sql`. Applying it is idempotent —
`tursodb .guild/guild.db < schema.sql` — and is how a rule change reaches a live board. Apply it only
to a board at version 14 (or a new file). A version 13 board goes through `upgrade-13-to-14.sh` first,
and a version 12 board through `upgrade-12-to-13.sh` and then `upgrade-13-to-14.sh`
(`guild:check-in` Step 1.1): applying `schema.sql` to a 13 board would leave the issues open on cancelled
work open, and applying it to a 12 board would leave the old CHECK lists.

## Seven rules that are always true

1. **Free text crosses as hex.** A `;` that ends a line ends the statement, even inside a
   string literal — and requirement bodies quote code. Every title, body, rationale, log
   entry and finding goes in as `CAST(x'<hex>' AS TEXT)`, which is always one line:
   `hex=$(printf '%s' "$v" | xxd -p | tr -d '\n')`. Never `echo`. Never round-trip the
   value through `$( )` — that eats trailing newlines. Empty string is `''`.
   Ids, enum values, agent names, capabilities and timestamps you generated are closed
   alphabets and may be quoted literals.
2. **The SQL itself must not pass through a `%`-interpreting layer.** Rule 1 protects the
   DATA; this protects the QUERY. Guild SQL is full of `printf('%03d', …)` and
   `strftime('%Y-%m-%dT%H:%M:%SZ','now')`, and a shell `printf` used to BUILD a statement
   eats those `%` sequences before SQLite sees them. The write then succeeds, exit code 0,
   `RETURNING` prints a row, and the stored value is literally `PLAN-%03d`. Put SQL in a
   **quoted** heredoc (`<<'SQL'`) and use `printf` only for hex, where the format is a
   constant and the payload is the argument. See `${CLAUDE_SKILL_DIR}/references/tursodb-gotchas.md` §9a.
3. **`PRAGMA foreign_keys = ON;` at the top of every writing script.** It is
   per-connection and defaults to OFF, and every invocation is a fresh connection.
4. **Never parse `-m list` output positionally.** It is pipe-separated with no quoting,
   and free text contains pipes *and newlines* — a newline forges a whole row. Either
   `json_object(...)`, or select exactly one column when you need a value byte-exact, or
   flatten in SQL before it leaves the engine.
5. **Read the view, do not re-derive the rule.** `v_brief`, `v_projects_proposed`,
   `v_projects_ready`, `v_plans_ready`, `v_plans_blocked`, `v_plans_stuck`, `v_open_issues`,
   `v_doc_current` and the rest each hold ONE definition of a rule. Two members writing their
   own version of "which plan is next" gives the guild two answers to one question, and both
   look right. **The one rule with no view is the agent match**, because the roster is not in
   this database. Its single definition is `guild:check-in` Step 4.2.
6. **A failing statement does not stop the script, and `COMMIT` still commits.** There is
   no `-bail`. Keep scripts to one logical change, put `RETURNING` on every mutation so
   "did it land" is answered by output, and do the referential check *inside* the write
   (`INSERT … SELECT … FROM parent WHERE parent.id = 'REQ-001'` — the `FROM` is the check).
7. **Errors print on stdout, not stderr.** `out=$(… | tursodb …)` captures the error as if
   it were a row. Always check the exit code, and never `>/dev/null` the failure path.

Set your name once per script so the triggers attribute the events to you:
`UPDATE guild_state SET value = 'developer-svelte' WHERE key = 'actor';`
It is a label, not an identity — nothing authenticates it. **A builder moves only the status of
its own plans. The orchestrator moves every other status**: project, requirement, issue, doc,
goal. The user approves a project, and the orchestrator writes `approved_by` and `approved_at`.
A member writes new rows and reports outcomes (`plan PLAN-003 written`, `ISSUE-004 fixed`,
`doc adr-x-v2 supersedes adr-x`). The skill that spawned it makes the move
(`${CLAUDE_SKILL_DIR}/references/queries.md` §2).

## The library is a graph, not a pile

`doc` rows are nodes, `doc_edge` rows are typed links between two docs, `doc_tag` rows are
keywords, and `doc_revision` is the history a trigger writes for you. Three habits make it work,
and skipping any of them turns it back into a pile:

1. **Pick the `kind`.** `business` / `technical` / `decision` / `research` / `runbook` /
   `reference`. Every reader branches on it, and `reference` is what you pick when you have not
   decided.
2. **Tag it and link it.** Reuse words from `v_doc_tags`. The edge types are `relates-to`,
   `refines`, `depends-on`, `supersedes` and `contradicts`. Find the orphans with
   `SELECT slug FROM v_doc_current WHERE edges = 0`, and find link candidates with
   `v_doc_related`.
3. **Supersede, never overwrite, a decision.** Write the new doc as its own row and add a
   `supersedes` edge to the old one. The orchestrator then moves the old doc to `superseded`
   (`${CLAUDE_SKILL_DIR}/references/queries.md` §4). The old one stays and `v_doc_current` hides it. Editing the old
   body to say "we don't do this any more" destroys the only record of what was believed.

**There is no traversal.** `WITH RECURSIVE` is a parse error on tursodb, so a chain is one query
per hop, looped in the caller and **capped**. A doc chain may contain a cycle.

## References — load what the task needs

- **`${CLAUDE_SKILL_DIR}/references/schema.md`** — what every table is FOR, how the tables relate, and which rules
  the database enforces versus which are conventions you must honor yourself. Load it when you
  are deciding *where a piece of information belongs*, or when you need to know whether
  something is actually guaranteed.
- **`${CLAUDE_SKILL_DIR}/references/queries.md`** — the canonical, verified queries: creating a goal, project,
  requirement and plan with derived ids, moving something through status (approval, running,
  failing, stopping, review), the daily reads, §4 the whole library (write, tag, link,
  supersede, neighbors, search), and §5 on the roster, which is where to find it since it is not
  in SQL. Load it when you are about to write SQL. Copy from it rather than improvising.
- **`${CLAUDE_SKILL_DIR}/references/kumiai.md`** — the Kumiai backend, contract 4.x (4.1 or later adds the project status
  `for-human-review`, 4.2.0 or later closes the issues of cancelled work and adds the tools
  `close_issue` and `reopen_issue`; its section 0.6 and the script `scripts/contract-gate.py` say
  whether a session may use them): the same board as tools. Load it
  when `backend: kumiai`, and only then. It maps each local operation to a call (its section 2) and
  has a recipe for each (its section 4). `queries.md`, `schema.md` and `tursodb-gotchas.md` still
  say what each rule is and why, and the rules are the same on Kumiai.
- **`${CLAUDE_SKILL_DIR}/references/linear.md`** — the Linear backend: the same board, kept in Linear (the data model, the
  split between `orca linear` and the Linear MCP tools, the setup check, and a recipe for each
  operation). Load it when `backend: linear`, and only then. Linear has no views and no database
  checks, so the rules that the views and the schema hold are held by one helper script,
  `${CLAUDE_SKILL_DIR}/scripts/linear_board.py`, which makes no call: the session reads the rows from Linear,
  pipes them to the script as one JSON document, and **reads the script's output, does not
  re-derive the rule.** That is the Linear counterpart of rule 5, "read the view". `queries.md`,
  `schema.md` and `tursodb-gotchas.md` still say what each rule is and why, and the rules are the same
  on Linear.
- **`${CLAUDE_SKILL_DIR}/references/tursodb-gotchas.md`** — the traps, each reproduced against the real binary: the
  statement splitter, invalid UTF-8, `-m list` forgery, no `WITH RECURSIVE`, no FTS5, `LIKE`
  escaping, output-channel injection, non-atomic scripts, and the local-vs-cloud engine split.
  Load it before writing any *shell* around the SQL, before rendering guild data into a document
  or a board, or when something behaved strangely.
