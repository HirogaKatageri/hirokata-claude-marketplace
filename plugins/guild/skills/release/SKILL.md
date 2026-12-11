---
name: release
description: >
  This skill should be used when the user asks to "cut a release", "release the
  guild", "ship it", "create a release", "tag a version", "publish a release",
  "guild release", or wants to finalize completed projects into a versioned
  release. Renames CHANGELOG Unreleased to a version, records the released
  projects on the board, and creates an annotated git tag. Does not push.
user-invocable: true
allowed-tools: Bash(tursodb *), Bash(git *), mcp__plugin_guild_kumiai__*, mcp__kumiai__*, mcp__claude_ai_kumiai__*
---

# Guild Release — stamp the changelog and tag a version

Finalize completed guild projects into a versioned release: stamp `CHANGELOG.md`'s
Unreleased section with a version, record the release on the board, and create an annotated
git tag.

Status is a **column**. There are no status directories, no plan files, and no per-project
snapshot — a release copies nothing and moves nothing; the board and `CHANGELOG.md` are the whole
record. Load `guild:warehouse` before the first query.

```bash
export PATH="$HOME/.turso:$PATH"
DB=.guild/guild.db
```

**Backend.** `backend:` in `.guild/config.yaml` — absent means `local`, and the SQL below is the
local path. On `backend: kumiai` there is no SQL: load `guild:warehouse` → `references/kumiai.md`
(sections 0.1 to 0.6), check `whoami` (`contract` must be a 4.x contract, and `contract-gate.py` decides it; see 0.6), and use the calls of **On
Kumiai** at the end of this page. The changelog and git steps are the same on both backends.

**On `backend: linear`, stop before any other step.** Release has no Linear path. Run no SQL,
call no Kumiai or Linear tool, change no file and run no git command. Tell the user: "Release
works on the local board and on Kumiai only. This project's board is on Linear, so there is
nothing to release here." The same holds for any other `backend:` value: stop and ask the user
which backend the board uses.

## Arguments

- `--dry-run` — print the full plan, write nothing, run no git command
- `--only PROJ-NNN[,PROJ-MMM]` — release only the named projects (default: every `done`
  project not already recorded in a previous release)

A project that waits for human review (Kumiai 4.1 or later, status `for-human-review`) is not `done`,
so it is not released until its owner marks it done.

## Step 1 — preconditions

Run in parallel:
- `git rev-parse --is-inside-work-tree` — confirm a repo
- `git status --short` — uncommitted changes
- `git tag --list --sort=-v:refname` — existing tags
- `[ -f .guild/config.yaml ]` — confirm the guild exists

Stop conditions:
- Not a git repo → `Not inside a git repository. Guild release requires git.`
- No `.guild/config.yaml` → `No guild found. Nothing to release.`
- Uncommitted changes → ask, and default to stopping on "no":
  ```
  You have uncommitted changes. A release should be a clean point in history.
  Continue anyway? (yes / no)
  ```

## Step 2 — what is in scope

A release is **recorded on the board**, in `guild_state` under `release:<version>`, so "what has
already shipped" is a query rather than a directory scan:

```sql
SELECT p.id, p.title
  FROM project p
 WHERE p.status = 'done'
   AND NOT EXISTS (SELECT 1 FROM guild_state gs, json_each(gs.value, '$.projects') j
                    WHERE gs.key LIKE 'release:%' AND json_valid(gs.value) AND j.value = p.id)
 ORDER BY p.id;
```

A project already in some release's `projects` array is out of scope.

With `--only`, use exactly the named ids instead — and verify each is `done` before including it.

Empty set → stop with `No completed projects to release since the last release.`

## Step 3 — the pre-release gate

For every project in scope, one query answers the whole gate:

```sql
SELECT id, status, requirements_total, requirements_done, open_issues, after_done,
       replace(replace(title, char(10), ' '), '|', '!') AS title
  FROM v_project_progress
 WHERE id IN ('PROJ-007','PROJ-008');
```

**Warn, never block.** Three different warnings, and the difference matters:

- `open_issues > 0` — problems the guild knows about and has not fixed. After the second review
  they went to the user, so tell the user which they are. An issue a cancel closed (`wontfix`) is not
  open, so it is not in this count and not in the list; the count is lower by those issues. Worst first:

  ```sql
  SELECT id, project_id, severity, source, status,
         replace(replace(title, char(10),' '), '|','!') AS title
    FROM v_open_issues WHERE project_id IN ('PROJ-007','PROJ-008');
  ```
  ```
  These issues in included projects are still open:
    ISSUE-013 (critical, review): {title}
    ISSUE-021 (major, discovered, fix in progress): {title}
  The release will note them. Continue? (yes / no)
  ```

- `after_done` is not `documented`. `-` is the loud case: the project is `done` but **was never
  reviewed**, so nobody independent has said it works. `reviewed` means it was reviewed but not
  documented, so the library has no page for what is shipping. Name each as such:

  ```
  These projects in the release are not yet documented:
    PROJ-008: {title} (reviewed, not documented)
    PROJ-009: {title} (NOT REVIEWED)
  Continue? (yes / no)
  ```

- A plan of an included project that is still stuck. It shows in `v_plans_stuck`:

  ```sql
  SELECT id, issue_id, issue_title, title FROM v_plans_stuck
   WHERE requirement_id IN (SELECT id FROM requirement WHERE project_id IN ('PROJ-007','PROJ-008'));
  ```

## Step 4 — the version

1. Find the latest semver tag (`vX.Y.Z`). None → suggest `v0.1.0`.
2. Show current version, the projects in scope with their titles, and ask `What version?`
3. Validate against `v\d+\.\d+\.\d+(-[A-Za-z0-9.]+)?`. Re-prompt on invalid.
4. Reject a version whose tag already exists, **and** one already present as a
   `release:<version>` key on the board — either means this version was already cut.

## Step 5 — CHANGELOG.md

The changelog lives at **repo root**, not inside `.guild/`.

If it does not exist, create it with the Keep-a-Changelog skeleton and an empty
`## [Unreleased]`. If it exists without an `## [Unreleased]`, insert one after the preamble,
before the first `## [version]` heading. If `[Unreleased]` is empty and `--only` was not used,
warn: `The [Unreleased] section is empty. Release anyway? (yes / no)`

Then transform it:

1. Capture everything under `## [Unreleased]` up to the next `## ` heading or EOF —
   `UNRELEASED_BODY`.
2. With `--only`, keep only the bullets referencing the included PROJ ids; move the rest back
   under `## [Unreleased]`.
3. For each in-scope project not already mentioned, append `- {title} (PROJ-NNN)`. Flatten the
   title first (`replace(replace(title, char(10),' '), '|','!')`) — **a newline inside a title
   would forge a changelog bullet, or worse, a heading.**
4. Replace the heading block with a fresh empty `## [Unreleased]`, then
   `## [{version}] - {today}` carrying `UNRELEASED_BODY`.

## Step 6 — record the release on the board

This is what makes Step 2 a query next time, and it is the only board write a release makes:

```sql
PRAGMA foreign_keys = ON;
UPDATE guild_state SET value = 'orchestrator' WHERE key = 'actor';

INSERT INTO guild_state (key, value)
VALUES ('release:v1.2.0',
        json_object('released', date('now'),
                    'projects', json_array('PROJ-007','PROJ-008')))
ON CONFLICT(key) DO UPDATE SET value = excluded.value
RETURNING key, value;
```

**A release never changes a project's status and never deletes a row.** `done` projects cost
nothing on the board — `v_plans_ready` only ever looks at plans of approved or running projects —
and deleting them would orphan every plan log, issue and event that explains how the release was
built. Nor is there anywhere to hand that job off to: **nothing in the guild deletes records**, so
a board that reads as crowded is one to narrow with `guild:brief` and priorities, not one to
empty.

## Step 7 — commit and tag

```bash
git add CHANGELOG.md
git commit -m "$(cat <<'EOF'
chore(release): {version}

Release {N} project(s):
{one bullet per PROJ}
EOF
)"
git tag -a {version} -m "$(cat <<'EOF'
Release {version}

{UNRELEASED_BODY content}
EOF
)"
```

Do NOT push. Do NOT pass `--no-verify`.

If pre-commit hooks fail, surface the error and stop. The board row is already recorded, but
nothing was moved or deleted — re-running the release after fixing the hook is safe, because
Step 6's write is an upsert and Step 2 will then find the scope already released and say so.

## Step 8 — report

```
Released {version}
==================

Changelog: CHANGELOG.md (new [{version}] section)
Board:     guild_state['release:{version}'] records what shipped
  {N} project(s) — requirements, plans, plan logs and issues stay on the board

  Released projects stay on the live board as `done`. Nothing was deleted.

Git:
  Commit {short-hash}: chore(release): {version}
  Tag: {version}

Not pushed. Push with:
  git push && git push --tags
```

## Step 9 — verify

A release *records*, it does not retire. Check it yourself, then run `guild:validate` with no
process (the global rules only: `guild:validate` has no `release` process). The board before and
after must differ by **only** the one `guild_state` row and the events of Step 6, the release record
must be JSON that names only `done` projects, and no project may be released twice. Compare the
row counts of `goal`, `project`, `requirement`, `plan` and `issue` before and after: they must be
equal. **Report every failure with its rows.** Under `--dry-run` the board must not differ at all.

## Dry-run mode

With `--dry-run`, run steps 1–5 to build the plan and print it: the version, the projects in
scope with their titles, the CHANGELOG transformation, and the git actions that would run — plus
every warning from the pre-release gate. **Write no file, run no git command, and make no board
write.** The step-2, step-3 and step-4 queries are all reads and are safe to run; step 6's upsert
is not, and must not run.

## On Kumiai

Use one tool prefix and the `kumiai.workspace` of the config. Writes take `actor` `orchestrator`.

| Step | Call |
|---|---|
| 2, what is in scope | `read_view v_project_progress` where `status` is `done`, and `get_state {}` (every row; keep the keys that start with `release:`) A project whose id is in the `projects` array of any release value is out of scope |
| 3, the gate | `read_view v_project_progress where {"id": [<ids>]}`, `read_view v_open_issues where {"project_id": [<ids>]}`, `read_view v_plans_stuck` (then keep the plans of the included projects through `get requirement`) |
| 4, an existing version | `get_state {"key": "release:<version>"}`: a row means the version was already cut |
| 6, record the release | `fingerprint {}` first and keep it, then `set_state {"actor": "orchestrator", "key": "release:v1.2.0", "value": "{\"released\":\"2026-12-05\",\"projects\":[\"PROJ-007\",\"PROJ-008\"]}"}` (an upsert), then `record_event {"actor": "orchestrator", "verb": "released", "subject_type": "project", "subject_id": "PROJ-007", "payload": {"version": "v1.2.0"}}` once per project so the team's feed shows it |
| 9, verify | `fingerprint {}` again, and `check_invariants {}` (no process): the two fingerprints differ only by the one `guild_state` row and the events of Step 6, and `ok` is true |

`record_event` is not idempotent: after a timeout, read the events for the project first. A
release still never changes a status and never deletes anything. Under `--dry-run`, make none of
the writes. Flatten a title before it goes into the changelog, as above.

## Rules

- **Never push** — the user decides when to publish a tag.
- **Never skip hooks** — no `--no-verify`.
- **Never delete or restatus a released project.** A release records; it does not retire.
- **`-m list`, always** (local). The default `pretty` output mode truncates long values with an ellipsis,
  and a truncated title is a lie that outlives the release.
- **Flatten free text before it becomes structure.** A newline in a title forges a changelog
  bullet or a heading; `replace(replace(x, char(10),' '), '|','!')` in SQL, before it leaves the
  engine.
- **Check every query's exit code.** Errors arrive on stdout and would otherwise be read as
  content.
- **IDs are derived, never counters** — nothing is reset at a release.
- **CHANGELOG.md lives at repo root**, not inside `.guild/`.
- **`doc`, `doc_tag`, `doc_edge`, `doc_revision` and `.guild/docs/` are
  evergreen** — a release never touches them. Requirements, plans, plan logs and issues stay on
  the board; a release names projects, it does not copy their contents.
- **One commit, one tag**, both created in step 7.
