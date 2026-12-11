---
name: comprehensive-review
description: >
  This skill should be used when the user wants a set of code changes reviewed before a pull request,
  merge or deploy: "review my changes", "comprehensive review", "deep review", "code audit",
  "am I ready for PR", "before I merge", "verify my implementation", "is my feature complete",
  "run all reviewers". Spawns one guild:reviewer per lens and slice (requirements, business logic and
  tests, edge cases, security, architecture, audit) and merges one report. When the user says they
  finished a feature without asking for a review, offer it; do not start it unasked.
user-invocable: true
---

# Comprehensive Review

Reviews a set of changes with many `guild:reviewer` agents at once, each with one lens
and one slice of the changes, then merges their findings into one report. It reads and
reports. It never fixes code and never writes to the guild board.

No guild skill reviews a finished project at the moment, so nothing files the findings as
issues for you. This skill is the on-demand review for "am I ready?"

## Step 1 — The scope

1. **The changes.** Use what the user named (a branch, a commit range, files). Otherwise
   take the current branch against its base: `git diff --stat main...HEAD` plus
   uncommitted changes. Nothing changed → ask for a range or files.
2. **The requirements.** When `.guild/config.yaml` exists, read the requirements from the board, read
   only, as `guild:warehouse` says for its backend: on `local` the `requirement` table
   (`id`, `project_id`, `status`, `title`); on `kumiai` `list {"type": "requirement"}` (see
   `guild:review-lenses` **On Kumiai**); on `linear` the requirement Issues, as the warehouse's
   `references/linear.md` describes.

   Otherwise look for plan or requirement files in `docs/`, `planning/` or
   `requirements/`. Pick the ones the changes are for and confirm with the user when it
   is unclear. None at all → ask, or skip the `requirements` lens if the user says so.

## Step 2 — The matrix

Split the changed files into **slices**: group them by feature or top folder, at most
**four slices**, of about the same size. Fewer than about 15 changed files is one slice.

| Lens | One reviewer per |
|---|---|
| `requirements`, `business-logic`, `edge-cases`, `security` | slice |
| `architecture`, `audit` | all the changes |

## Step 3 — Spawn

**Always spawn the reviewers, however small the change.** Do not review the code
yourself instead: a single reader misses what six narrow ones catch, and the audit lens
is the only one that runs the checks. Your job is the scope, the merge and the report.

All reviewers in one message. Each prompt:

```
You are a reviewer in AD-HOC mode. Do not write to any board.
LENS:  {lens}
SCOPE: changes: {range}
FILES: {the slice's files, or every changed file}
REQUIREMENTS: {REQ-ids on the guild board, or file paths, or "none"}
Follow guild:review-lenses with the lens above. Report, do not fix. End with DONE or
FAILED and the findings block.
```

A reviewer that ends `FAILED`, or without a findings block, is spawned again once. A
second failure is named in the report as a lens not reviewed.

## Step 4 — Merge

Same problem from two lenses (same file, lines within 5, the same fault) → one finding
with the highest severity and both lenses named. Then sort by severity.

## Step 5 — Report

```markdown
# Comprehensive Review

**Scope:** {range}, {n} files, {n} reviewers ({lenses} × {slices})
**Status:** {Ready | Ready with warnings | Needs work | Blocked}
**Findings:** {n} critical, {n} major, {n} minor, {n} nit

| Lens | Result |
|---|---|
| Requirements | {n of m met, or "skipped: no requirements"} |
| Business logic | {n findings} |
| Edge cases | {n findings} |
| Security | {n findings} |
| Architecture | {n findings} |
| Audit | {the commands run and their result, such as "pnpm test: 48 passed"} |

## Fix before merging
1. **{title}** ({severity}, {lenses}) — `{file}:{line}`
   {body}

## Fix soon
…

## Worth knowing
…

## Checked and fine
{each reviewer's "Checked and fine" line, one per lens}
```

**Status:** any critical, or a failing build or test suite → **Blocked**. Any major →
**Needs work**. Only minor and nit → **Ready with warnings**. Nothing → **Ready**.
`references/review-interpretation.md` has more on reading results across lenses.

## Limits

This skill finds problems. It does not fix them, and it does not replace a person's
judgment on the result.
