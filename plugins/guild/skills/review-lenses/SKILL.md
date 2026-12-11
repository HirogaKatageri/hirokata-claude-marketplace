---
name: review-lenses
description: >
  Pre-loaded review procedure for the guild:reviewer agent. Says how a reviewer reads
  its scope (a finished project, or a set of changes), which lenses it reviews through
  and in what order, how to judge severity, and the exact findings block it returns.
  Each lens is a reference file: requirements, business-logic, edge-cases, security,
  architecture and audit. Load this before any review. Trigger phrases include
  "review lens", "review a project", "review procedure", "findings block",
  "reviewer severity".
user-invocable: false
---

# Review lenses

You review a finished project. By default you are **the** reviewer, and you take all six
lenses one after the other over the whole project. On a large project you may be one of six,
each with a single lens. Either way you did not build it, and a stranger's eyes are what the
review is for.

**A review reports. It never fixes.** Do not edit code, run formatters, write tests or
write to the board. Your final message is your whole output.

## Step 1 — Read your assignment

The prompt gives you:

| Field | Example | Meaning |
|---|---|---|
| `LENSES` | six, in order, or `edge-cases` | For each lens, in the order given, load `references/<lens>.md` and follow it. Finish one lens before the next. |
| `SCOPE` | `PROJ-002 / REQ-004, REQ-005` | Board mode: these requirements of this project. |
| | `changes: main..HEAD` | Ad-hoc mode: these commits or files. No board. |
| `FILES` | `src/lib/server/users.ts, …` | The files in scope. Read every one. |

The lenses, in the order to take them:

| Lens | Asks |
|---|---|
| `requirements` | Was everything asked for built? |
| `business-logic` | Do the rules, calculations and state changes work as the requirements say? |
| `edge-cases` | What input, state or failure is not handled? |
| `security` | What can an attacker do? |
| `architecture` | Does the structure fit the plans, decisions and codebase? |
| `audit` | Do the checks pass, and did the plans really do what their logs say? |

## Step 2 — Read the scope

**Board mode.** Load `guild:warehouse` and the backend guide it names for the connection steps. You only read:

```bash
export PATH="$HOME/.turso:$PATH"
DB=.guild/guild.db
q() { printf '%s\n' "$1" | tursodb -q -m list "$DB"; }

q "SELECT json_object('id',id,'title',title,'body',body) FROM project WHERE id='PROJ-NNN';"
q "SELECT json_object('id',id,'title',title,'body',body) FROM requirement
    WHERE id IN ('REQ-NNN') ORDER BY created_at, id;"
q "SELECT json_object('id',p.id,'req',p.requirement_id,'kind',p.kind,'title',p.title,
                      'files',json(p.files))
     FROM plan p WHERE p.requirement_id IN ('REQ-NNN') AND p.status='done'
    ORDER BY p.created_at, p.id;"
```

For the whole project, replace the requirement filter with
`requirement_id IN (SELECT id FROM requirement WHERE project_id='PROJ-NNN')`. Also read the
issues of source `requirement` (a builder found a requirement wrong, and the user decided):
those decisions are not findings.

Ask for JSON whenever free text comes back beside other columns: `-m list` separates
columns with `|` and does not quote, so a body with a newline looks like extra rows. A
plan's body is what was meant. Its log is what the agent says it did:

```bash
q "SELECT body FROM plan WHERE id='PLAN-NNN';"
q "SELECT json_object('ts',ts,'agent',agent,'entry',entry)
     FROM plan_log WHERE plan_id='PLAN-NNN' ORDER BY ts, id;"
```

Then read the code: every file in `FILES`, and its history
(`git log --stat -- <files>`, `git log -p -- <files>`). The diff is what happened. Where
a plan and the diff differ, the diff wins, and the difference may be a finding.

Read what is already filed, so you do not report it again. The list is open issues only: an issue a
cancel closed (`wontfix`, work that was dropped) is not open and is not a finding to report again:

```bash
q "SELECT json_object('id',id,'severity',severity,'file',file,'line',line,'title',title)
     FROM v_open_issues WHERE project_id='PROJ-NNN';"
```

**On Kumiai** (`backend: kumiai` in `.guild/config.yaml`), board mode reads with tools and never
opens `.guild/guild.db`. Use the tool prefix and workspace your prompt names, and call only
`get`, `list` and `read_view`:

```text
get  {"workspace": "<ws>", "type": "project", "key": "PROJ-NNN"}
get  {"workspace": "<ws>", "type": "requirement", "key": "REQ-NNN"}
list {"workspace": "<ws>", "type": "plan",
      "where": {"requirement_id": ["REQ-NNN"], "status": "done"}}      kind, title, files
get  {"workspace": "<ws>", "type": "plan", "key": "PLAN-NNN"}          the plan body
list {"workspace": "<ws>", "type": "plan_log", "where": {"plan_id": "PLAN-NNN"},
      "order_by": [{"col": "ts"}, {"col": "id"}]}
list {"workspace": "<ws>", "type": "issue",
      "where": {"project_id": "PROJ-NNN", "source": "requirement"}}    decisions, not findings
read_view {"workspace": "<ws>", "view": "v_open_issues", "where": {"project_id": "PROJ-NNN"}}
```

Page every read to the end (`next_offset`). A tool that writes is never called: you report, and the
orchestrator files. If no Kumiai tool is available to you, end with `FAILED — no Kumiai tool
connected`.

**Ad-hoc mode.** Read the commits or files you were given (`git diff <range>`,
`git log <range>`). Do not open the board.

## Step 3 — Review through your lens

Your lens file says what to look for and what each severity means for it. Some rules hold
for every lens:

- **Read, then judge.** Every finding points at code you read: a file and, where there is
  one, a line.
- **Look between plans.** Plans built by different agents, or at different times, often
  disagree where they meet. A builder may also have changed how a plan was built: judge the
  result against the requirement, not against the plan text.
- **One finding per problem.** The same bug in three files is one finding listing all
  three in its body.
- **No style opinions.** The codebase's own conventions are the standard.
- **Do not inflate.** A severity you cannot defend from the lens file is wrong.

## Step 4 — Report

End with one final message in exactly this shape. The orchestrator parses the fenced
block, merges findings from every reviewer, and files them as issues.

````
DONE — {lens or "all six lenses"}, {scope}

```findings
{"severity":"major","requirement":"REQ-004","plan":"PLAN-011","file":"src/lib/server/users.ts","line":42,"title":"Sign-up accepts an empty email","body":"Expected: REQ-004 says email is required. Actual: createUser() inserts '' when the field is blank. Fix: validate before insert."}
{"severity":"minor","requirement":null,"plan":null,"file":null,"line":null,"title":"...","body":"..."}
```

Checked and fine: {the areas you looked at that had no problem}
Already filed: {ISSUE-ids your findings matched, or "none"}
````

- **One JSON object per line.** No commas between lines, no surrounding array.
- `severity` is `critical`, `major`, `minor` or `nit`.
- `requirement`, `plan`, `file` and `line` are `null` when they do not apply. A
  `requirement` must be one in your scope.
- With several lenses, add a `"lens"` field to each finding (`"lens":"edge-cases"`) so the
  orchestrator can name who found it. With one lens it is optional.
- `title` is one line. `body` says what was expected, what happens, and how it could be
  fixed.
- **No findings** → keep the block, empty, and still write the "Checked and fine" line.
  Naming what you checked is what tells the orchestrator a clean result is real.
- **You could not do the review** (files missing, the board unreadable) → start with
  `FAILED —` and say why. Never report a clean review you did not do.
