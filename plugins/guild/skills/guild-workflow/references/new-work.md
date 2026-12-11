<!-- Part of the guild:guild-workflow skill. planning.md Step 3 links here. -->

# New work: place the request, then write it

Step 3 of the planning steps (`planning.md`) of the guild:guild-workflow skill. You turn what the user wants into the right row on the
board. You write **one** thing here: a goal, a project or a requirement. Everything under it is
written in Step 4 of `planning.md`, so nothing is written twice. The board is already connected (Step 1).

## The three places new work can go

| The request is… | Example | It becomes |
|---|---|---|
| a new outcome | "Build a CMS" | a **goal**, with success criteria |
| a large piece of an open goal | "The CMS also needs a media library" | a **project** under that goal |
| one more thing a project not yet approved must do | "Sign-up should also accept Google accounts" | a **requirement** under that project |

## Part A — Understand the request

If the user has not said what they want, ask in plain text and wait for the answer. Then
read what is open:

```sql
SELECT id, title, success_criteria FROM goal WHERE status NOT IN ('done', 'cancelled')
 ORDER BY priority, created_at;
SELECT p.id, p.goal_id, p.status, p.title FROM project p
 WHERE p.status NOT IN ('done', 'cancelled') ORDER BY p.priority, p.created_at;
```

**Nothing open** → it is a new goal. Go to Part B.

**Something open** → decide where the request most likely fits, then confirm with one
`AskUserQuestion`. Put your best guess first and mark it "(Recommended)":

- **New goal** → Part B
- **New project under {GOAL-id} {title}** → Part C (one option per goal it could fit)
- **New requirement under {PROJ-id} {title}** → Part D (one option per project it could fit, only
  projects that are `draft` or `proposed`)

Offer at most four options. Do not offer a project under a goal that is `done` or `cancelled`. A
project that is `approved`, `in-progress`, `done` or `cancelled` cannot take a requirement: the user
approved it as it is, or it is closed. On Kumiai 4.1 or later a project in `for-human-review` cannot
take one either: it is frozen while it waits for its owner, so it is not a project to offer (it is not
done, not ready and not lost).

**On Kumiai**, each read of this step is a call, and the check for an old board is `whoami`
(`contract` must be a 4.x contract, by the version rule of
the warehouse's `references/kumiai.md` 0.6):

```text
read_view {"workspace": "<ws>", "view": "v_goal_progress", "where": {"status": ["open", "in-progress"]}}
list {"workspace": "<ws>", "type": "project", "where": {"status": ["draft", "proposed", "approved", "in-progress"]}}
```

`v_goal_progress` carries `success_criteria` and `title` (and, on Kumiai 4.1 or later,
`projects_for_review`: a goal with a project that waits for human review is not complete).

## Part B — A new goal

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

## Part C — A new project under an open goal

The project-manager writes it, so it is shaped like the goal's other projects and sized for one
agent. Spawn
`guild:project-manager` with the *projects* prompt from
`references/dispatch-prompts.md`, and add:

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
back is reopened (to `open`, `board-sql.md` § *Bring cancelled work back*), not copied.

## Part D — A new requirement under a project not yet approved

Only for a `draft` or `proposed` project. Spawn `guild:project-manager` with the *requirements*
prompt, and add:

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
Offer a **new project** under the same goal instead (Part C).

**On Kumiai** the project-manager is spawned with the *Shared header on Kumiai* of
`references/dispatch-prompts.md`, so it writes with `create_project` and
`create_requirement`, not SQL.

## On Linear

This section is only for `backend: linear`. On the local board and on Kumiai it is not read, and no call
to Orca or to a Linear tool is made. It keeps the same steps, in the same order. Load `guild:warehouse` →
`references/linear.md` (0.1 to 0.6, 1.2, 3.5, 4.1, 4.2, 4.7, 4.22 and 4.25) and run the setup check of
`references/setup.md`, on Linear. Use one tool prefix for the run and the team of `.guild/config.yaml`.
The tool split is the owner's (`linear.md` 0.3): `orca linear` for issues and everything it can do, and the
Linear MCP tools only for Projects, Initiatives, Documents, label creation and comments on a Project or an
Initiative. The recipes say which call does what: this section quotes their names and does not restate them.
There is no database file, so nothing here opens `.guild/guild.db`, and nothing here uses the SQL of the
steps above.

### Part A on Linear

Make the two reads with the daily read of recipe 4.22, and work the answers out from the rows (`linear.md` 1.8):

- **Open goals:** the Initiatives whose status is not done or cancelled, with their success criteria
  (`goal_progress`, the rows whose status is `open` or `in-progress`).
- **Open projects:** the Linear Projects that are not Completed or Canceled (the projects of the rows as read,
  `linear.md` 1.8.1, whose guild status is not `done` or `cancelled`).

The options keep the rules of Part A: at most four, the best guess first and marked "(Recommended)", and no
project under a goal that is done or cancelled.

A project can take a new requirement **only** when it is a draft (the Project status Backlog) or proposed
(Backlog with the label `proposed`). Any other project is not offered, and you say why:

| The project is | Offered for a requirement? | Why |
|---|---|---|
| draft (Backlog), or proposed (Backlog and the label `proposed`) | yes | it is still being written |
| approved (Planned), in progress or done (Completed) | no | the user approved it as written, or it is closed |
| cancelled (Canceled) | no | it is closed |
| in the Project status `In Review` (`for-human-review`) | no | it is frozen while it waits for its owner: not done, not ready and not lost |

The Project status `In Review` and Backlog were seen on 2026-12-10. The Linear status names Planned,
Completed and Canceled were seen on a second run (2026-12-10): the run moved a Project to each of them.

For an approved, running or done project, offer a **new project** under the same goal instead (Part C).

### Part B on Linear

A new goal is an **Initiative**, made with the goal recipe (4.1) through the Linear MCP tools, because Orca
cannot create an Initiative. It carries the title, the request in the user's words and the success criteria
the user agreed to. Ask the same questions as Part B: the success criteria (never vague, and no goal
without them), the priority when other goals are open, and whether it is a standing goal. A standing goal is
recorded the way `linear.md` says (4.1 and `board-linear.md` § *Standing goal*). Nothing is
asked that the recipe already decides.

The key of the goal is its exact Initiative title, as recipe 4.1 says (`linear.md` 1.1). Use the title you
looked up or created, never an id or an address that the create call gives back. Look for the Initiative
by its exact title before you create one, as the recipe says. When the call fails or gives no answer,
report it and read back by title before you try again (`linear.md` 3.5): never create two Initiatives. When the workspace cannot have Initiatives at all, follow
the fallback rule of the goal recipe (a label), and never create a second kind of goal object on your own.
The first request of a board with no Initiative is a new goal, and the Initiative is created on demand.

### Part C on Linear

Spawn `guild:project-manager` with the *projects* prompt and the *Shared header on Linear* of
`references/dispatch-prompts.md`, with the same added text as
Part C. Relay its `NEEDS INPUT:` questions the same way. Then read back the Linear Projects under that
Initiative, newest first (recipe 4.22).

**A done or cancelled goal.** A goal that is done is never added to: write a new goal. A goal that was
cancelled and that the user wants back is reopened through the Linear recipe (`linear.md` 4.25 *Reopen*,
`board-linear.md` § *Bring cancelled work back*), and is never copied.

### Part D on Linear

Spawn `guild:project-manager` with the *requirements* prompt and the *Shared header on Linear*, in
with the same added text as Part D. Then read back the requirement Issues of the
project (recipe 4.22).

A `proposed` project that gains a requirement goes back to `draft`, so the strategist plans it and the
user approves the whole project again: the label `proposed` is removed through the recipe of
`board-linear.md` § *Propose, approve, send back* (the part for changes), with the move comment that
recipe requires.

The **Rules** below hold on Linear without change.

## Rules

1. Write one thing: a goal, a project or a requirement. Never plans. Never statuses, except a
   `proposed` project that gains a requirement goes back to `draft`.
2. A goal always has success criteria the user agreed to.
3. Ask the user to place the request. Never guess silently.
4. Never add work under a project that is approved, running or done. Offer a new project or goal
   instead.

When the row is written, say what was written in one or two lines, for example
`Added GOAL-004 "Build a CMS" — done when editors can publish a page without a developer.`, then go to
Step 4 of `planning.md`.
