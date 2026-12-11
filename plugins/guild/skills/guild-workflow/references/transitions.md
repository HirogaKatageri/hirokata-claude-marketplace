<!-- Part of the guild:guild-workflow skill. SKILL.md § 4 links here. -->

# Status transitions

Every allowed status move of every level, and who makes it. A move not in these tables is not
allowed. "Trigger" means the board makes the move by itself on a local board and on Kumiai. On
Linear there are no triggers: the orchestrator applies the same move (`guild:warehouse`,
`references/linear.md` 3.7), and no one else does.

Every cancel carries a reason of 1 to 500 characters. A `done` row is never cancelled.

## Goal

| From | To | Who | When |
|---|---|---|---|
| — | `open` | user (through `guild:plan-goals-projects` or the project-manager) | the goal is written |
| `open` | `in-progress` | trigger | a plan under it starts |
| `open`, `in-progress` | `done` | trigger | it is complete (a done project, every project done or cancelled, every done project documented) and `auto_close` is on |
| `open`, `in-progress` | `done` | user | a standing goal (`auto_close` off) is complete and the user says close it |
| any but `done` | `cancelled` | user, or orchestrator on the user's word | the goal is dropped. Its projects are cancelled with it |
| `cancelled`, `done` | `open` | user, or orchestrator on the user's word | the goal is wanted back, or more work is needed |

A goal that holds a project waiting for human review is not complete. An `in-progress` goal never
goes back to `open`.

## Project

| From | To | Who | When |
|---|---|---|---|
| — | `draft` | project-manager | the project is written |
| `draft` | `proposed` | orchestrator | requirements and plans are written and the roster covers every plan |
| `proposed` | `approved` | user | the one approval. `approved_by` and `approved_at` are recorded |
| `proposed` | `draft` | orchestrator | the user asked for changes |
| `approved` | `in-progress` | trigger | its first plan starts |
| `in-progress` | `done` | trigger | its last requirement is done |
| `in-progress` | `proposed` | orchestrator | a builder found a requirement wrong (the `stopped` event is written) |
| `done` | `in-progress` | orchestrator | the fix round. Clears `reviewed_by`, `reviewed_at` and `documented_at` |
| `done` | `for-human-review` (Kumiai 4.1+) or `In Review` (Linear) | orchestrator | the closing write of the documentation, in one write with `documented_at` |
| `for-human-review` / `In Review` | `done` / Completed | **owner only** | Mark done |
| `for-human-review` / `In Review` | `in-progress` | **owner only** | Send back, with a reason |
| any but `done` (including `for-human-review`) | `cancelled` | user, or orchestrator on the user's word | the project is dropped. Its requirements and plans that are not done are cancelled with it |
| `cancelled` | `draft` | user, or orchestrator on the user's word | the project is wanted back. It needs approval again |

## Requirement

| From | To | Who | When |
|---|---|---|---|
| — | `open` | project-manager | the requirement is written |
| `open` | `in-progress` | trigger | a plan under it starts |
| `in-progress` | `done` | trigger | its last plan is done |
| `done` | `open` | orchestrator | a fix plan is written under it in the fix round |
| any but `done` | `cancelled` | user, or orchestrator on the user's word | the requirement is dropped |
| `cancelled` | `open` | user, or orchestrator on the user's word | it is wanted back (the parent is reopened first) |

## Plan

| From | To | Who | When |
|---|---|---|---|
| — | `open` | strategist | the plan is written (kind `build`, or `fix` in the fix round) |
| `open` | `in-progress` | **the builder that claims it** | it starts work. `claimed_by` is set to its name |
| `in-progress` | `done` | **the builder that claimed it** | the work and its tests are done |
| `in-progress` | `in-progress` | — | the plan failed. It stays here with an `execution` issue. There is no `failed` status |
| `in-progress` | `open` | orchestrator | a dead session left it with no log, a requirement stop reset it, or its fix is done and it runs once more |
| `in-progress` | `done` | orchestrator | its stuck issue was fixed by another plan. Said in the plan log |
| any but `done` | `cancelled` | user, or orchestrator on the user's word | the plan is dropped or replaced |
| `cancelled` | `open` | user, or orchestrator on the user's word | it is wanted back |

## Issue

| From | To | Who | When |
|---|---|---|---|
| — | `open` | the finder: builder (`discovered`, and `requirement` on a local board), orchestrator (`execution`, `review`, `user`, and `requirement` on Kumiai and Linear) | the problem is found |
| `open` | `in-progress` | orchestrator | a fix plan is linked to it |
| `open`, `in-progress` | `done` | orchestrator | the fix plan is done, or the user approved the project again (`requirement` issues) |
| `open`, `in-progress` | `wontfix` | trigger (its work was cancelled), or orchestrator with a reason (filed on cancelled work, or on the user's word) | it will not be fixed |
| `done`, `wontfix` | `open` | orchestrator, on the user's word | reopened. Refused while its work is cancelled |

An issue a cancel closed is never fixed: no fix plan is written for it.

## Doc

| From | To | Who | When |
|---|---|---|---|
| — | `current` | librarian, researcher | the doc is written. A rewrite keeps the old body as a revision and never changes the status |
| `current` | `superseded` | orchestrator | a newer doc links to it with `supersedes`, and only once that link exists. The old body is never edited |

`draft` and `rejected` are doc statuses too, but no step of the guild moves a doc into them. A
superseded or rejected doc stays on the board: it shows why things changed.
