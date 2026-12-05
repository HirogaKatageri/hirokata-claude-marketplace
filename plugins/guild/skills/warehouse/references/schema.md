# The warehouse, room by room

Schema version 11. The file is `${CLAUDE_PLUGIN_ROOT}/schema.sql`. It is the source of truth:
this page says what each table is for and what the database promises.

```
goal -> project -> requirement -> plan
                       |             |
                  issue (always tied to a project)     plan_capability, plan_dependency
project -> doc -> doc_tag, doc_edge, doc_revision      plan_log
```

The user approves a **project** once, with its requirements and plans together. Plans have no
approval and no agent pin.

---

## Bookkeeping

- `schema_version` has one row. A board below 11 is archived and started again: version 11 does
  not migrate older boards.
- `guild_state` holds `last-checkin` (when the last session started, `'null'` before the first)
  and `actor` (who is writing now). Every trigger copies `actor` into `event.actor`. It is a
  label. Nothing checks it.

## Direction and work

| Table | What it is for |
|---|---|
| `goal` | What the user wants. `success_criteria` says how to tell, and may not be empty. Status `open`, `in-progress`, `done`. |
| `project` | A piece one agent can build in its context. It is the unit of approval, execution and review. |
| `requirement` | One thing a project must do, with acceptance criteria in `body`. |
| `plan` | How part of a requirement is built. `kind` is `build` or `fix`. `files` is a JSON array of paths. `claimed_by` is the agent that ran it. |
| `plan_capability` | What a plan needs: `(plan_id, capability)`. Matched by equality with `capabilities:` in agent files. |
| `project_dependency`, `plan_dependency` | "A depends on B". Direct links only. Projects order projects, plans order plans in one project. |
| `plan_log` | Notes from the agent running a plan. A stopped run resumes from this log. |

### Project status

`draft` (being written) to `proposed` (waiting for the user) to `approved` to `in-progress` to
`done`. Columns that go with it:

- `approved_by`, `approved_at`: `user` in a check-in, `orchestrator` in a shift.
- `shape`: `single`, `parallel` or `workflow`. Set by the orchestrator when the run starts.
- `reviewed_by`, `reviewed_at`, `review_rounds`: the review after `done`. The reviewer is never an
  agent that built a plan in the project.
- `documented_at`: the documentation after the review.

Goal, requirement and plan status is `open`, `in-progress`, `done`.

### Roll-up

Triggers move the parents. A plan going `in-progress` starts its requirement, then its approved
project, then its goal. The last plan of a requirement finishing finishes the requirement. The
last requirement of a project finishing finishes the project. A goal never closes itself:
`v_goals_complete` lists goals for a person to rule on.

### A plan that fails

It stays `in-progress`. The orchestrator files an issue with `source = 'execution'` naming the
plan, and `v_plans_stuck` shows it. When the issue is resolved the plan goes back to `open`, or
to `done` if a fix covered it.

### A requirement that is wrong

A builder files an issue with `source = 'requirement'`. The orchestrator stops the run, sets
running plans back to `open`, and moves the project to `proposed`. The user approves again, and
the new approval answers the issue.

## Records

| Table | What it is for |
|---|---|
| `issue` | Every known problem, always tied to a project. `source` is `review`, `execution`, `discovered`, `requirement`, `qa` or `user`. Status `open`, `in-progress`, `done`, `wontfix`. `fix_plan_id` names the `fix` plan. `fix_ref` is a commit, a pull request, or `user approved`. |
| `event` | The history. Triggers write it. Never edit or delete it. |

## Quality areas

`coverage` lists what the product is made of, with a `risk` and a last visit. `inspection` is a
pass over some of it, and `inspection_coverage` gives the verdict per area. A defect a pass finds
is an `issue` with source `qa`. `v_coverage_due` lists areas past their interval (high 14 days,
medium 30, low 90).

## The library

| Table | What it is for |
|---|---|
| `doc` | A node. `slug` is the key. `kind`: `business`, `technical`, `decision`, `research`, `runbook`, `reference`. `status`: `draft`, `current`, `superseded`, `rejected`. `project_id` is the project it documents, and may be empty. |
| `doc_tag` | Keywords. Lowercase letters, digits and `-`. Two docs that share a tag are related before anyone links them (`v_doc_related`). |
| `doc_edge` | A typed link `from --rel--> to`. `rel`: `relates-to`, `refines`, `depends-on`, `supersedes`, `contradicts`. |
| `doc_revision` | The body before each change. A trigger writes it. No foreign key, so history survives a deleted doc. |

A superseded or rejected doc stays, because it is how a reader learns why things changed. A doc
is hidden from `v_doc_current` when it is superseded or rejected, or when a current doc
supersedes it.

---

# What the database enforces

| Rule | How |
|---|---|
| Statuses and enum words are from a fixed list | `CHECK` |
| Priority is 1 to 5 | `CHECK` |
| `success_criteria` is not empty | `CHECK` |
| An approved, started or done project has `approved_by` and `approved_at` | `CHECK` |
| A review has both a reviewer and a time. A documentation time needs a review time | `CHECK` |
| An `execution` issue names a plan. A `requirement` issue names a requirement | `CHECK` |
| A `done` issue has `fix_plan_id` or a `fix_ref` | `CHECK` |
| A capability and a tag use lowercase letters, digits and `-` | `CHECK` |
| `files` is a JSON array | `CHECK` |
| No dependency on itself. No doc linked to itself | `CHECK` |
| Every parent, dependency and edge end exists, when `foreign_keys` is on | `REFERENCES` |
| A plan cannot leave `open` unless its project is approved or in progress | trigger refuses it |
| A reviewer cannot review a project it built a plan for | trigger refuses it |
| Status rolls up from plan to requirement, project and goal | triggers |
| `updated_at` is stamped when a writer did not set it | triggers |
| Every meaningful change writes an `event` | triggers |
| An old doc body is saved to `doc_revision` | trigger |

`foreign_keys` is per connection and starts off. Put `PRAGMA foreign_keys = ON;` first in every
script that writes.

# What is NOT enforced

1. **Who moves a status.** SQL has no identity. By agreement a builder moves only its own plan,
   and the orchestrator moves everything else.
2. **Loops in dependencies.** A depends on A is refused, but A to B to A is not. The plans in the
   loop wait forever. Look at `v_plans_blocked`.
3. **Plans that run together touching different files.** `files` is a list. The orchestrator
   checks it. Nothing here does.
4. **Capability spelling.** A misspelled capability inserts and matches nobody. The orchestrator
   checks the roster covers it before proposing.
5. **Real approval.** `approved_by` is a column anyone can write.
6. **Issue consistency.** `v_issue_mismatch` lists issues whose requirement or plan is not under
   the issue's project. It must be empty.
7. **Edges to docs that are not current.** A link to a draft or rejected doc is allowed.
8. **The roster.** Agent capabilities live in the agent files, not here.

## Views that must always be empty

`v_issue_mismatch`, `v_review_conflicts`, `v_plans_out_of_turn`.

---

# The views, and the question each answers

| Question | View |
|---|---|
| Which goals have no project? | `v_goals_without_projects` |
| Which draft projects have no requirement? | `v_projects_without_requirements` |
| Which requirements have no plan? | `v_requirements_without_plans` |
| Which plans name no capability? | `v_plans_without_capabilities` |
| Which drafts are fully written and can be proposed? | `v_projects_to_propose` |
| What waits for the user, and did a run stop? | `v_projects_proposed` |
| Which approved or running projects may be built now? | `v_projects_ready` |
| Which plans can start? | `v_plans_ready` |
| Which open plans wait, and on what? | `v_plans_blocked`, `v_plan_waits` |
| Which plans are running? Which failed? | `v_plans_running`, `v_plans_stuck` |
| Which dependencies are not done? | `v_unfinished_deps` |
| Which done projects need a review? A documentation? | `v_projects_to_review`, `v_projects_to_document` |
| Which goals are ready for a person to close? | `v_goals_complete` |
| How far along is it? | `v_goal_progress`, `v_project_progress`, `v_requirement_progress` |
| Which issues are open? Which need a fix plan? | `v_open_issues`, `v_issues_without_fix` |
| Which quality areas are due? | `v_coverage_due` |
| Which docs are live, related, tagged, linked? | `v_doc_current`, `v_doc_related`, `v_doc_tags`, `v_doc_neighbors` |
| What happened lately? | `v_recent_activity` |
| The whole board in one list | `v_brief` |
