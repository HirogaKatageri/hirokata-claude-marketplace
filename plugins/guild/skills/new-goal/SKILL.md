---
name: new-goal
description: >
  This skill should be used when the user asks to "add a goal", "new goal", "set a
  goal", "I want to build", "I want to achieve", "new requirement", "add a
  requirement", "I need a feature", "queue a feature", "add to the guild", or wants to
  add new work to the guild board. Works out where the request belongs — a new goal
  with its success criteria, a new project under an open goal, or a new requirement
  under a project still being defined — writes it with the user, and hands over to
  guild:check-in, which fills in the rest and puts each finished project in front of the
  user for one approval.
version: 2.0.0
user-invocable: true
arguments:
  - name: request
    description: What the user wants, in their own words
    required: false
---

# New Goal — adding work to the guild

You turn what the user wants into the right row on the board, then hand over to
`guild:check-in`. You write **one** thing: a goal, a project or a requirement. Everything
under it (projects, requirements, plans) is check-in's job, so it is never written twice.

**Load `guild:warehouse` first** for the connection steps and the hex rule. Every piece of
free text crosses as `CAST(x'<hex>' AS TEXT)`. On `backend: kumiai` there is no SQL and no hex:
see **On Kumiai** at the end of Step 5.

## The three places new work can go

| The request is… | Example | It becomes |
|---|---|---|
| a new outcome | "Build a CMS" | a **goal**, with success criteria |
| a large piece of an open goal | "The CMS also needs a media library" | a **project** under that goal |
| one more thing a project not yet approved must do | "Sign-up should also accept Google accounts" | a **requirement** under that project |

## Step 1 — The board

```bash
export PATH="$HOME/.turso:$PATH"
[ -f .guild/config.yaml ] && tursodb -q -m list .guild/guild.db "SELECT version FROM schema_version"
```

- **No config** → create the board exactly as `guild:check-in` Step 1.1 does.
- **Version 14** → go on.
- **Version 13** → say in one line: "This board is at version 13; run `/guild:check-in` to upgrade it
  to version 14." Then go on like 14. New-goal writes a goal and, through the project-manager, its
  projects and requirements, and no issue is closed, so nothing it writes needs version 14.
- **Version 12** → stop and say: "This board is at version 12. Run `/guild:check-in`, which
  offers the upgrades to version 13 and then 14."
- **Version 11** → stop and say: "This board is at version 11. It is upgraded to 12 by hand
  (`upgrade-11-to-12.sh`, see `docs/migration-v11-2.md`), then `/guild:check-in` upgrades it to 14."
- **Version below 11** → stop and say: "This is an older board. Run `/guild:check-in`
  first, which offers to archive it and start fresh."
- **`backend: kumiai`** → no `schema_version`. Follow **On Kumiai** below, and for a first run the
  Kumiai setup of `guild:check-in` Step 1.1 (`whoami` contract 4.x, then the workspace).

## Step 2 — Understand the request

If the user has not said what they want, ask in plain text and wait for the answer. Then
read what is open:

```sql
SELECT id, title, success_criteria FROM goal WHERE status NOT IN ('done', 'cancelled')
 ORDER BY priority, created_at;
SELECT p.id, p.goal_id, p.status, p.title FROM project p
 WHERE p.status NOT IN ('done', 'cancelled') ORDER BY p.priority, p.created_at;
```

**Nothing open** → it is a new goal. Go to Step 3.

**Something open** → decide where the request most likely fits, then confirm with one
`AskUserQuestion`. Put your best guess first and mark it "(Recommended)":

- **New goal** → Step 3
- **New project under {GOAL-id} {title}** → Step 4 (one option per goal it could fit)
- **New requirement under {PROJ-id} {title}** → Step 5 (one option per project it could fit, only
  projects that are `draft` or `proposed`)

Offer at most four options. Do not offer a project under a goal that is `done` or `cancelled`. A
project that is `approved`, `in-progress`, `done` or `cancelled` cannot take a requirement: the user
approved it as it is, or it is closed. On Kumiai 4.1 or later a project in `for-human-review` cannot
take one either: it is frozen while it waits for its owner, so it is not a project to offer (it is not
done, not ready and not lost).

**On Kumiai**, each read of this step is a call, and the check for an old board is `whoami`
(`contract` must be a 4.x contract, and `contract-gate.py` decides it; see
`references/kumiai.md` 0.6):

```text
read_view {"workspace": "<ws>", "view": "v_goal_progress", "where": {"status": ["open", "in-progress"]}}
list {"workspace": "<ws>", "type": "project", "where": {"status": ["draft", "proposed", "approved", "in-progress"]}}
```

`v_goal_progress` carries `success_criteria` and `title` (and, on Kumiai 4.1 or later,
`projects_for_review`: a goal with a project that waits for human review is not complete).

## Step 3 — A new goal

A goal needs two things the user must give: **what** they want, and **how to tell** it is
done.

1. **Title.** Short, in the user's words: "Build a CMS".
2. **Success criteria.** Either a number with a target ("p95 page load under 1 second") or
   a plain outcome someone can check ("Editors can publish a page without a developer").
   Offer two or three candidates with `AskUserQuestion`, written from what they said, and
   let them pick one or write their own in "Other". Never leave it vague: "works well" is
   not a criterion.
3. **Priority**, only if other goals are open: higher, same or lower than them (1 to 5).
4. **Standing goal?** One short question with `AskUserQuestion`: "Is this a standing goal that
   should never close by itself?" The board closes a goal on its own when all its projects are done
   and documented, which is wrong for a goal like "keep pages fast". **Yes** writes the goal with
   `auto_close` 0 (false). **No**, or no answer, keeps the default, `auto_close` 1 (true).

Write it:

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'user' WHERE key = 'actor';

INSERT INTO goal (id, title, body, success_criteria, priority, auto_close, created_at, updated_at)
SELECT 'GOAL-' || printf('%03d',
         COALESCE(MAX(CAST(substr(id, instr(id, '-') + 1) AS INTEGER)), 0) + 1),
       CAST(x'<hex title>' AS TEXT), CAST(x'<hex of the request, in the user words>' AS TEXT),
       CAST(x'<hex criteria>' AS TEXT), 3, 1,
       strftime('%Y-%m-%dT%H:%M:%SZ', 'now'), strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
  FROM goal
RETURNING id, title;
```

The `1` after the priority is `auto_close`: write `0` for a standing goal. The actor is `user`
because the goal is the user's decision. Set it back to `orchestrator` before handing over.

**On Kumiai**, the same write is one call, and the server numbers the goal:

```json
create_goal {"workspace": "<ws>", "actor": "user", "title": "Build a CMS",
             "body": "<the request, in the user's words>",
             "success_criteria": "Editors can publish a page without a developer.", "priority": 3,
             "auto_close": true}
```

Send `"auto_close": false` for a standing goal. A value that is not true or false is `VALIDATION`.

## Step 4 — A new project under an open goal

The project-manager writes it, so it is shaped like the goal's other projects and sized for one
agent. Spawn
`guild:project-manager` with the *projects* prompt from
`guild:check-in` → `references/dispatch-prompts.md`, in **check-in** mode, and add:

```
The user wants this added to {GOAL-id}: "{the request, in their words}".
Write ONLY the project or projects this request needs. Do not change or repeat the
goal's existing projects. Add a project_dependency where a new project needs an
existing one finished first.
```

Relay its `NEEDS INPUT:` questions with `AskUserQuestion` and `SendMessage` the answers to
the same agent, until it reports. Then read back what it wrote:

```sql
SELECT id, title FROM project WHERE goal_id = '{GOAL-id}' ORDER BY created_at DESC;
```

On Kumiai: `list {"type": "project", "where": {"goal_id": "{GOAL-id}"}, "order_by": [{"col": "id", "dir": "desc"}]}`.

**A done or cancelled goal.** If the user wants to add to a goal that is already `done`, write a
new goal instead. A closed goal stays closed. A goal that was `cancelled` and that the user wants
back is reopened (to `open`, `check-in` `board-sql.md` § *Bring cancelled work back*), not copied.

## Step 5 — A new requirement under a project not yet approved

Only for a `draft` or `proposed` project. Spawn `guild:project-manager` with the *requirements*
prompt, in **check-in** mode, and add:

```
The user wants this added to {PROJ-id}: "{the request, in their words}".
Write ONLY the requirement or requirements this request needs. Do not change or
repeat the project's existing requirements.
```

Relay questions the same way, then read back:

```sql
SELECT id, title FROM requirement WHERE project_id = '{PROJ-id}' ORDER BY created_at DESC;
```

On Kumiai: `list {"type": "requirement", "where": {"project_id": "{PROJ-id}"}, "order_by": [{"col": "id", "dir": "desc"}]}`.

A `proposed` project that gains a requirement goes back to `draft`, so the strategist plans it
and the user approves the whole project again:

```sql
UPDATE project SET status = 'draft' WHERE id = '{PROJ-id}' AND status = 'proposed' RETURNING id, status;
```

On Kumiai: `update_project {"workspace": "<ws>", "actor": "orchestrator", "key": "{PROJ-id}",
"expect_status": "proposed", "status": "draft"}`.

**An approved, running or done project.** The user approved it as written, so do not add to it.
Offer a **new project** under the same goal instead (Step 4).

**On Kumiai** the project-manager is spawned with the *Shared header on Kumiai* of
`references/dispatch-prompts.md` (in `guild:check-in`), so it writes with `create_project` and
`create_requirement`, not SQL.

## Step 6 — Hand over

Say what was written, in one or two lines:

```
Added GOAL-004 "Build a CMS" — done when editors can publish a page without a developer.
```

Then one `AskUserQuestion`:

- **Plan it now** → invoke `guild:check-in`. It finds the new row in Step 2 (projects,
  requirements, then plans) and brings each finished project to you for one approval.
- **Later** → stop. The next check-in or shift picks it up.

## Rules

1. Write one thing: a goal, a project or a requirement. Never plans. Never statuses.
2. A goal always has success criteria the user agreed to.
3. Ask the user to place the request. Never guess silently.
4. Never add work under a project that is approved, running or done. Offer a new project or
   goal instead.
5. Hand over to check-in. Do not copy its steps here.
