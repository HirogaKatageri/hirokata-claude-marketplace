# Migrating to guild 11

> Later change: plugin 11.2.0 upgrades a version 11 board to schema 12 with a script and a backup.
> See [`migration-v11-2.md`](./migration-v11-2.md). This page is history, and its rule that a board
> below version 11 is a fresh start still holds.

Version 11 is a breaking redesign with **no backward compatibility**. There is no migration
script: a version 10 board is archived and a new one is created.

## What to do

1. Run `/guild:check-in`. It sees the old board and offers **Archive and start fresh**, which
   renames `.guild/guild.db` to `.guild/guild.v10.db` and creates a version 11 board.
2. Re-enter your goals with `/guild:new-goal`. Old projects, requirements and plans are not
   carried over: read the archive with `tursodb .guild/guild.v10.db` if you need them.
3. Remove `domain:` from `.guild/config.yaml` if it is there. The key is gone.

A shift never archives a board on its own.

## What was removed, and what replaced it

| Removed | Replaced by |
|---|---|
| Approving every plan (approve, deny, review) | **One approval per project**: `project.status` goes `draft` → `proposed` → `approved`, with `approved_by` and `approved_at` |
| `plan.approval`, `approved_by`, `approved_at`, `v_plans_pending_approval` | the project columns and `v_projects_proposed` |
| `plan.agent` (the pin) and `plan_capability.required` | every capability on a plan is required. No pins. |
| Plan kind `test` (a separate plan and agent per test) | the builder writes its tests. A plan whose capability is `test-authoring` is still a `build` plan. |
| One agent per small plan | **One agent builds the whole project** by default. `project.shape` records `single`, `parallel` or `workflow`. |
| `project.isolation` and `worktree_path` | parallel builders only on plans with separate files |
| `goal_dependency` and `requirement_dependency` | `project_dependency` and `plan_dependency` only |
| The three-round fill loop and plan approvals in a shift | a shift may approve a **project** under rules, and never one that came back from a stop |
| Six reviewers per slice, Haiku | one fresh `reviewer` (Sonnet) over the whole project. Six, one per lens, only for a large project. `project.reviewed_by` is checked against `plan.claimed_by`. |
| Fix plans needing approval | fix plans need none: one fix round, then one more review, then the rest goes to you |
| The orchestrator recording every plan result | **builders move their own plan statuses**, so a crashed run resumes from the board |
| Shift budget in plans | shift budget in projects (default 3) and minutes (default 120) |
| `guild:domain-software` and `domain:` in the config | nothing. No agent loaded it. |
| `docs/v5-design.md`, `migrations/006` to `009`, the warehouse templates | nothing. They described version 9. |
| The old `docs/expectations.md` (version 9) | a short version 11 file of SQL assertions |
| The Kumiai backend | **returns in 11.1**, for contract 3.x. A Kumiai workspace of guild 10 is not converted: start a new workspace. |

## What is new

- `project.status` words `draft`, `proposed`, `approved`.
- `issue.source = 'requirement'`: a builder found a requirement wrong. The run stops, running
  plans return to `open`, the project goes back to `proposed`, and a `stopped` event is written.
- Splitting: the project manager splits a project that would pass about half of a 1M-token
  context into two projects, the second depending on the first.
- Triggers that refuse a plan starting in an unapproved project and a reviewer who built the
  project.
- `evals/board/schema-check.sh`, a free check of every rule.
