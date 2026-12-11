---
name: warehouse
description: >
  The guild's warehouse: how to read and write guild data on the board the project uses, a local
  tursodb file, a Kumiai workspace or a Linear team, as `.guild/config.yaml` says. Load this before
  touching anything on the board: goals, projects, requirements, plans, plan capabilities, plan
  dependencies, issues, work logs, project approval, the event feed, "what's next", "what moved",
  roster gaps or a capability match. Also load it for the LIBRARY: documentation, decisions and
  ADRs, how a doc relates to another, what superseded what, and tags. Trigger phrases include
  "guild board", "approve a project", "file an issue", "log work", "plan ready", "the roster",
  "match an agent", "guild.db", "tursodb", "kumiai", "linear", "orca linear", "warehouse",
  "guild database", "guild SQL", "write a doc", "the library", "decision record", "ADR",
  "link a doc", "tag a doc", "supersede a decision", "doc neighbors".
allowed-tools: Bash(tursodb *), mcp__plugin_guild_kumiai__*, mcp__kumiai__*, mcp__claude_ai_kumiai__*, Bash(orca linear *), mcp__plugin_guild_linear__*, mcp__linear__*, mcp__claude_ai_Linear__*
user-invocable: false
---

# The warehouse

The board can live in one of three places. This page says which one the project uses and which guide
to load. Load that guide before your first read or write, and follow only it.

## Step 1 — find the backend

Read the `backend:` line of `.guild/config.yaml`.

| `backend:` | The board is | Load | Use only |
|---|---|---|---|
| `local`, or no `backend:` line | the file `.guild/guild.db` | `${CLAUDE_SKILL_DIR}/references/local.md` | `tursodb` and SQL |
| `kumiai` | a Kumiai workspace | `${CLAUDE_SKILL_DIR}/references/kumiai.md` | the Kumiai tools (`mcp__plugin_guild_kumiai__*`) |
| `linear` | a Linear team | `${CLAUDE_SKILL_DIR}/references/linear.md` | `orca linear` and the Linear tools (`mcp__plugin_guild_linear__*`) |
| any other value, or a `kumiai:` or `linear:` block with no `backend:` line | unknown | nothing | stop and ask the user which backend the board uses |

- **Never fall back to another backend.** A write to the wrong board is a write nobody reads.
- If the tools of the chosen backend are not connected, stop and say so. On Linear the setup messages are
  in `linear.md` 0.6, and a missing team is a stop: there is no default team.
- `queries.md`, `schema.md` and `tursodb-gotchas.md` say what each rule is and why. The rules are the
  same on every backend.

## Step 2 — the rules on every backend

| Rule | What it means |
|---|---|
| **Who moves a status** | A builder moves only the status of its own plans. The orchestrator moves every other status: project, requirement, issue, doc, goal. The user approves a project, and the orchestrator records who approved and when |
| **What a member does** | A member writes new rows and reports outcomes (for example "plan written", "issue fixed", "doc supersedes doc"). The skill that spawned it makes the move |
| **Read the answer, never re-derive it** | Local: read the view. Kumiai: read the view through the tools. Linear: work out the lists only by the fixed rules of `linear.md` 1.8 (and 3.7 for moves) |
| **The roster** | The agent files are the roster. No backend stores it. The agent match is `guild:check-in` Step 4.2 |

## Step 3 — the library is a graph

| Habit | Rule |
|---|---|
| **Pick the kind** | `business`, `technical`, `decision`, `research`, `runbook` or `reference`. Use `reference` when undecided |
| **Tag and link** | Reuse existing tags. Link types: `relates-to`, `refines`, `depends-on`, `supersedes`, `contradicts`. A doc with no link is an orphan: link it |
| **Supersede, never overwrite, a decision** | Write the new doc as its own row with a `supersedes` link. The orchestrator moves the old doc to `superseded`. Never edit the old body |
| **No traversal** | Follow a chain one hop per read, in a capped loop. A chain may contain a cycle |

Where each backend keeps docs, tags and links: `queries.md` §4 (local), `kumiai.md` (Kumiai),
`linear.md` 1.1 and 1.7 (Linear).
