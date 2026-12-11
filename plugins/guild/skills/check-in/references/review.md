<!-- Part of the guild:check-in skill. SKILL.md links here at the step that needs it. -->

# Check-in: Steps 5.1 to 5.3, review

Steps 5.1 to 5.3 of the guild:check-in skill: pick independent reviewers, merge and file their findings, and decide what comes next. Step 5.4, the fix round, stays in SKILL.md.

### 5.1 Pick the reviewers

| Project size | Reviewers |
|---|---|
| **Default** | **One** `guild:reviewer`, fresh, that reads the whole project through all six lenses in turn. |
| **More than 12 plans or more than 4 capability groups** | One per lens, six at once, each over the whole project. |

Never review it yourself. The reviewer's name goes in `reviewed_by`, and the database refuses a
name that appears in any plan's `claimed_by` for the project. Builders are never `guild:reviewer`,
so a fresh `guild:reviewer` always passes. With one reviewer per lens, write `reviewed_by` as
`reviewer`.

The scope for each reviewer is the project's requirements and the files of its done plans
(`board-sql.md` § *Review scope*). Spawn them in the background (*review* prompt). The `audit`
lens runs the project's checks, so nothing else may be editing files while it runs.

**On `backend: linear`** the orchestrator checks the claim comments of the project before the review is
recorded (`board-linear.md` § *Review scope*).

### 5.2 Collect, merge, file

Each reviewer ends with `DONE —` or `FAILED —` and a `findings` block of one JSON object per
line. A reviewer that failed, or ended without a block, is spawned again once. A second failure
leaves the project unreviewed: do not set `reviewed_at`, name the missing lens in the wrap-up.

Merge before filing:

1. **Same problem, two lenses**: same `file`, lines within 5 of each other (or both `null`),
   titles describing the same fault → one finding. Keep the highest severity, join the bodies,
   and set `found_by` to every lens, such as `reviewer:edge-cases+security`.
2. **Already filed**: drop a finding that matches an open issue of the project.
3. **Out of bounds**: a `requirement` outside the project, or a `plan` outside that requirement,
   is set to `null`, not dropped.

File every merged finding as a `review` issue, then close the review (`board-sql.md` § *Close a
review*). That sets `reviewed_by`, `reviewed_at` and adds one to `review_rounds`.

Say it in one line: `PROJ-002 reviewed by reviewer: 1 critical, 3 major, 4 minor (ISSUE-014 to ISSUE-021)`.

**On `backend: linear`** see `board-linear.md` § *Filing the merged findings* and § *Close a review*.

### 5.3 Decide

- **No open issue that needs a fix** → Step 6. An issue a cancel closed (`wontfix`) needs none, and a
  project whose only open issues a cancel closed has no open issue left.
- **`review_rounds` is 1 and issues need fixes** → Step 5.4.
- **`review_rounds` is 2** → the fix round already ran. Do not fix again. Go to Step 6 and put
  every open issue in the wrap-up, for the user.
