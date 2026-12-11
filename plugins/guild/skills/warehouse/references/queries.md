# The canonical queries

**Contents**

- 0. The preamble
- 1. Create
- 2. Move through status
- 3. The daily reads
- 4. The library
- 5. The roster
- 6. Things not to do

The table or view and the columns for each operation on a local board (`guild/schema.sql` in the guild's repository, version 14).
You write the SQL, following `tursodb-gotchas.md`. Statuses are listed once, in `schema.md`
(section Statuses). Read a view before you write your own version of its rule.

**now** is `strftime('%Y-%m-%dT%H:%M:%SZ', 'now')`. **hex** is free text as
`CAST(x'<hex of the text>' AS TEXT)`. Every move names the expected current status in its `WHERE`
and ends with `RETURNING`: zero rows back means it did not happen.

---

## 0. The preamble

- Every writing script starts with `PRAGMA foreign_keys = ON;`, then sets `guild_state` key
  `actor` to the writer (`orchestrator`, or a builder's own agent name). Triggers copy it into
  `event.actor`.
- Free text is always hex: `printf '%s'` piped to `xxd -p | tr -d '\n'` (from a file is better).
  Never `echo`, never the value through `$( )`. Empty string is `''`. Ids, enum words, agent names,
  capabilities and timestamps you made may be plain quoted text.
- SQL goes in a quoted heredoc, so no shell eats the `%`.
- To read one value byte for byte, select that one column only.

---

## 1. Create

Insert every child with `INSERT … SELECT … FROM <parent> WHERE <parent>.id = …` and `RETURNING`:
a wrong parent id writes nothing.

| Row | Table | Columns | Rules |
|---|---|---|---|
| Next id | target table | `<PREFIX>-` + `printf('%03d', …)` of the highest number after the `-`, plus 1 | `GOAL-`, `PROJ-`, `REQ-`, `PLAN-`, `ISSUE-` |
| Goal | `goal` | `id`, `title`, `body`, `success_criteria`, `priority`, `created_at`, `updated_at` | `success_criteria` not empty (CHECK) |
| Project | `project` | `id`, `goal_id`, `title`, `body`, `priority`, times | Always `draft` (default). Approved in section 2 |
| Requirement | `requirement` | `id`, `project_id`, `title`, `body`, `priority`, times | — |
| Plan | `plan` | `id`, `requirement_id`, `kind` (`build`, `fix`), `title`, `body`, `files` (JSON array), `priority`, times | No agent column (section 5) |
| Capability | `plan_capability` | `plan_id`, `capability` | Lowercase letters, digits, `-`, starts with a letter |
| Dependency | `plan_dependency` / `project_dependency` | `plan_id` / `project_id` (waits), `depends_on` | Select both ends from the table. No self dependency. A loop is not refused: a plan waiting forever in `v_plans_blocked` may be in one |
| Issue | `issue` | `id`, `project_id`, `requirement_id`, `plan_id`, `source`, `severity`, `title`, `body`, `found_by`, times | Ids from the plan and its requirement. `execution` needs `plan_id`, `requirement` needs `requirement_id`. `done` needs `fix_plan_id` or `fix_ref` |
| Work log | `plan_log` | `plan_id`, `ts`, `agent`, `entry` | — |

---

## 2. Move through status

A builder moves only its own plan. The orchestrator moves everything else, with the writes of
`board-sql.md` (`guild:plan-goals-projects`'s reference), which has the guard of each. The user
approves, with `user`.

| Action | Table or view | Set | From |
|---|---|---|---|
| Find work | `v_plans_ready` | read `id`, `needs`, `files`, `title` | — |
| Start | `plan` | `status = 'in-progress'`, `claimed_by`, `started_at = now` | `open`. Refused unless the project is `approved` or `in-progress`, or while a dependency is cancelled |
| Finish | `plan` | `status = 'done'`, `finished_at = now` | `in-progress` |
| Propose / approve / send back | `project` | `proposed` / `approved` + `approved_by`, `approved_at` / `draft` | `draft` / `proposed` / `proposed` |
| A plan fails | `issue` | new `execution` issue, `found_by` = `claimed_by` or `unknown` | The plan stays `in-progress`, shown in `v_plans_stuck` |
| Run it again | `plan`, `issue` | plan `open`, `claimed_by` and `started_at` NULL. Issue `done`, `fix_ref = 'plan reset'` | plan `in-progress` |
| Requirement stop | `plan`, `project`, `issue` | Running plans reset, project `proposed`. Approval then sets the `requirement` issues `done`, `fix_ref = 'user approved'` | project `approved`, `in-progress` |
| Cancel / bring back | `guild_state` key `cancel`, the level's table | See `board-sql.md` *Cancel work* and *Bring cancelled work back*. Rules in `schema.md` (Cancelled work). On Kumiai: `update_*` with `status: cancelled` and `reason` (`kumiai.md` 4.24) | — |
| Shape, review, fixes, documentation, goal | `project`, `requirement`, `issue`, `goal` | See `board-sql.md` | — |
| Close or reopen an issue | `guild_state` key `close` / `reopen`, `issue` | `board-sql.md` § *Close or reopen an issue*. The reason goes in the `close` row, never in `body` | — |

Roll-up is the board's: the first plan start moves the requirement, project and goal to
`in-progress`, and the last plan done finishes the requirement, then the project. Nobody writes
those moves. Fix plans need no new approval, and `review_rounds` is kept when a project reopens.

Cancel reads: the reason of a row is `payload.$.reason` of its latest `cancelled` event in `event`.
Recent cancels are in `v_recent_activity` (`verb = 'cancelled'`). The counts are
`projects_cancelled`, `requirements_cancelled`, `plans_cancelled` in the progress views.

---

## 3. The daily reads

The views and the question each answers are listed in `schema.md`. Notes for use:

- `v_brief` (`fact`, `value`) is the board in one list.
- `v_projects_proposed`: `stop_issues` above 0 means a stopped run.
- `v_plans_running`: a large `minutes` means the agent died.
- `v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn` must always be empty.
- What moved: `v_recent_activity` with `ts` at or after `guild_state` key `last-checkin` (treat
  `'null'` as the start), limit 50. Start a session by setting `last-checkin` to now.
- Flatten free text in a list read, or use `json_object`. See `tursodb-gotchas.md` section 3.

---

## 4. The library

The librarian writes docs, tags and edges. The orchestrator retires a superseded doc.

| Action | Table or view | Columns | Rules |
|---|---|---|---|
| Write | `doc` | `slug`, `project_id` (may be NULL), `title`, `body`, `kind`, `status = 'current'`, `author`, times | Upsert on `slug`, updating `title`, `body`, `kind`, `author`, `updated_at`, never `status` or `created_at`. A rewrite saves the old body to `doc_revision` |
| Tag | `doc_tag` | `slug`, `tag` | Select from `doc`, do nothing on a duplicate. Reuse words from `v_doc_tags` |
| Link | `doc_edge` | `from_slug`, `rel`, `to_slug`, `note`, `created_by`, `created_at` | Read `from --rel--> to`. Select both slugs from `doc` with `RETURNING`: a missing slug writes nothing |
| Supersede | `doc`, `doc_edge`, `doc` | Librarian: new doc, then a `supersedes` edge to the old. Orchestrator: old doc `status = 'superseded'` | Last step from `current`, only when the edge exists. Never edit an old decision. `v_doc_current` hides the old doc already |
| Candidates, neighbors, live, orphans | `v_doc_related`, `v_doc_neighbors` (one hop, both ways), `v_doc_current` (orphans: `edges = 0`) | by `slug` | — |
| History | `doc_revision` | `id`, `replaced_at`, `title`, `body` by `slug` | The live text is in `doc` |
| Search | `doc` | `lower(title) \|\| char(10) \|\| lower(body)` `LIKE` the escaped query, `ESCAPE '\'`, `status <> 'rejected'` | Escape as in `tursodb-gotchas.md` section 5. Refuse an empty query |

Follow a chain one hop at a time from the caller. Stop after about 20 steps or when a slug comes
back: `depends-on` and `contradicts` can loop.

---

## 5. The roster

The roster is the `capabilities:` list in each agent file, not the database. For a plan, read
`needs` from `v_plans_ready`, then pick the agent that covers every capability, with the fewest
capabilities of its own, then by name. `guild:guild-workflow` § 4 holds the one definition of that match. If
nobody covers a plan, report the gap. Never change the capabilities to fit.

---

## 6. Things not to do

- Do not write your own version of a rule a view holds.
- Do not move a status that is not yours.
- Do not set `approved_by` unless the user approved.
- Do not delete rows. Close an issue with `wontfix` and a reason. Retire a doc with `superseded`.
- Do not build SQL with a shell `printf`. Use a quoted heredoc.
- Do not trust a script that printed no error. Read the row back.
