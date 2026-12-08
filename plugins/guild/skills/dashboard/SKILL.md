---
name: dashboard
description: >
  This skill should be used when the user asks for "the dashboard", "guild dashboard",
  "open the dashboard", "show me the dashboard", "build the dashboard", "visualize the
  board", "the roadmap", "show the roadmap", "a visual view of the guild", "the activity
  feed", or wants to see the guild's state as a page rather than as
  text. Queries the warehouse and writes the self-contained .guild/dashboard.html, then
  opens it — and can optionally publish it as a shareable Artifact link.
version: 7.0.0
user-invocable: true
---

# Guild Dashboard — the whole board as one page

Read-only. You build a file; you change no state. **There is no generator script** — you query
the warehouse and write the page yourself. Load `guild:warehouse` for the connection ritual.

Two rules make this page safe, and they are not style preferences. **The board holds text the
user and several kinds of agent typed** — requirement titles, issues, plan titles, docs —
and a page that executes a requirement title is a real security defect.
Read them before you write a line:

1. **The data crosses as a JSON island with `<`, `>` and `&` escaped**, because `</script>` is
   valid inside a JSON string and still closes the element.
2. **Everything renders through `textContent`.** Never `innerHTML`.

## Step 1 — is there a guild?

```bash
[ -f .guild/config.yaml ] || echo "no guild here"
```

If it is missing, say this and stop:

```
No guild board found. Run /guild:check-in to initialize and start your first work session.
```

If `.guild/config.yaml` says `backend: kumiai`, the board is the Kumiai server: use **Step 2 on
Kumiai** below instead of `dashboard.sql`, and never open `.guild/guild.db`. Steps 3 and on are the
same on both backends.

On a local board, read the version before anything else:

```bash
export PATH="$HOME/.turso:$PATH"
tursodb -q -m list .guild/guild.db "SELECT version FROM schema_version WHERE id = 1"
```

- **13** → go on to Step 2: `dashboard.sql` reads only views that exist at 13. When you tell the
  user the page is ready, add one line: "This board is at version 13; run `/guild:check-in` to
  upgrade it to version 14." The line goes in your reply, not in the page data. The dashboard is
  read-only, so it never runs the upgrade.
- **12** → stop and say: "This board is at version 12 and needs the upgrades to version 13 and
  then 14. Run `/guild:check-in`, which offers them." It does not run `dashboard.sql` on a version
  12 board.
- **11** → stop and say: "This board is at version 11. It is upgraded to 12 by hand
  (`upgrade-11-to-12.sh`, see `docs/migration-v11-2.md`), then `/guild:check-in` upgrades it to
  14." It does not run `dashboard.sql` on a version 11 board.
- **Below 11, or no such table** → stop and say the board is old and `/guild:check-in` offers a
  fresh start.
- **14** → go on to Step 2, with no hint.

## Step 2 — get the data, as one escaped JSON document

One query, one row, one column — so `-m list` never inserts a separator, and free text stays
byte-exact. It is checked in as `scripts/dashboard.sql` rather than retyped, so a query this
long is never at risk of a transcription slip in the heredoc. The three `replace()`s do the
escaping **inside the engine**, before the value ever touches a shell:

```bash
export PATH="$HOME/.turso:$PATH"
tursodb -q -m list .guild/guild.db < "${CLAUDE_PLUGIN_ROOT}/skills/dashboard/scripts/dashboard.sql" \
  > /tmp/guild-data.json
```

**`char(92)` is the backslash**, written that way on purpose: a literal `'<'` in a SQL
file is one shell quoting mistake away from a page that renders raw markup, and `char(92)`
cannot be mangled by anything between here and the engine. Verify before you build:

```bash
grep -c '<' /tmp/guild-data.json      # must be 0
```

Zero means no value in the board can close the `<script>` element that will hold this. If it is
not zero, **stop** — the escape did not run, and building the page anyway is the defect this
step exists to prevent.

The data carries stored timestamps, plus the `generated_at` fact from `v_brief`. No other wall
clock goes in, so the same state produces nearly the same bytes. Every "3 days ago"
is computed in the browser at view time.

### Step 2 on Kumiai

Load `guild:warehouse` → `references/kumiai.md` (sections 0.1 to 0.6). Call `whoami` once: `contract`
must be a 4.x contract, and the warehouse's `contract-gate.py` decides it: run it after the `whoami`
and keep its first word as **finish-as** for this run (0.6 says what to tell the user when it refuses;
the second word, close-as, is for pages that close issues, and the dashboard ignores it).
Use one tool prefix and the workspace of `.guild/config.yaml`, and call
**read tools only** (`read_view`, `list`). Page every read to the end (`next_offset`). Save the
`rows` of each call to one file of one scratch directory (`/tmp/guild-dash/<name>.json`, one file per
name), as it came back:

| file | call |
|---|---|
| `brief` | `read_view v_brief` |
| `goals` | `read_view v_goal_progress` (carries `projects_cancelled`) |
| `goal_rows` | `list goal` (for `auto_close`, which the progress view does not carry) |
| `goals_complete` | `read_view v_goals_complete` (carries `auto_close`) |
| `projects` | `read_view v_project_progress` |
| `project_rows` | `list project` |
| `projects_ready` | `read_view v_projects_ready` |
| `project_dependency` | `list project_dependency` |
| `requirements` | `read_view v_requirement_progress` |
| `plans` | `list plan` |
| `plan_capability` | `list plan_capability` |
| `plan_dependency` | `list plan_dependency` |
| `plan_waits` | `read_view v_plan_waits` |
| `plans_stuck` | `read_view v_plans_stuck` |
| `issues` | `list issue` |
| `docs` | `read_view v_doc_current` |
| `links` | `list knowledge_edge` |
| `undocumented` | `read_view v_projects_to_document` |
| `activity` | `read_view v_recent_activity` with `limit` 200 |
| `cancel_events` | `list event` with `where` `{"verb": "cancelled"}`, newest first, `limit` 200 |
| `for_human_review` | **only when finish-as is `for-human-review` (Kumiai 4.1 or later):** `read_view v_projects_for_human_review` (oldest first; `waiting_since`, `pull_request_url`) |
| `sent_back_events` | **only when finish-as is `for-human-review`:** `list event` with `where` `{"verb": "sent-back"}`, newest first, `limit` 200 (the payload is an object or a JSON string with the `reason`) |

On a 4.0.0 server and on a local board these two files are **not read and not saved**: the script
takes the missing file as "this server has no such status" and prints exactly what 11.3.0 printed.
A missing column is read as zero, never as an error: `v_goal_progress` carries `projects_for_review`
only on 4.1 or later.

A call that fails stops the build and is reported: never save an empty file for it, because the
page would show a board that lost a key. Then:

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/skills/dashboard/scripts/dashboard-kumiai.py" /tmp/guild-dash \
  > /tmp/guild-data.json
grep -c '<' /tmp/guild-data.json      # must be 0
```

The script prints the same keys, in the same order, as `dashboard.sql`, and escapes `<`, `>` and
`&` itself. It exits non-zero and prints nothing when a file is not a list of rows. Compare the
key list with the one in `dashboard.sql` and stop on any difference. **One difference is allowed, on
Kumiai 4.1 or later only:** when `for_human_review.json` was saved, the script appends exactly one
key, `for_review`, **last** (a list of `{id, goal, priority, waiting_since, pull_request_url,
reviewed_at, documented_at, sent_back_reason, sent_back_at, title}`, oldest first), and appends the
field `for_review` (a number) as the last field of every `goals` row. Any other extra or missing key
is a stop. A `pull_request_url` that is not an https address comes out as `""`.

## Step 3 — write the page

Build it in three pieces so no escaping question ever arises — the data file is concatenated
in, never substituted into a template:

```bash
cat > /tmp/dash-head.html <<'HTML'
<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>Guild Dashboard</title>
<style> /* … all CSS inline … */ </style>
</head><body>
<header>…</header><nav id="views">…</nav><main id="root"></main>
<script type="application/json" id="guild-data">
HTML

cat > /tmp/dash-tail.html <<'HTML'
</script>
<script>
const DATA = JSON.parse(document.getElementById('guild-data').textContent);
/* … render … */
</script>
</body></html>
HTML

cat /tmp/dash-head.html /tmp/guild-data.json /tmp/dash-tail.html > .guild/dashboard.html
```

### The rendering rule

**Build every node with `createElement` and set text with `textContent`.** One helper, used for
everything:

```js
const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
};
```

**Banned outright, with no exception for "this field is just an id":** `innerHTML`,
`outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`, and any
`element.setAttribute('on…', …)`. Attribute values that come from the data (a `title=`, an
`href`) are equally untrusted — prefer not to put board text in an attribute at all. Check the
built file:

```bash
grep -n 'innerHTML\|outerHTML\|insertAdjacentHTML\|document\.write\|eval(\|new Function' .guild/dashboard.html
```

Nothing printed is the passing result.

### What the page must be

- **Self-contained.** All CSS and JS inline, the data inline. No CDN, no external font, no
  `fetch`, no network of any kind — it works offline and from `file://`.
- **Theme-aware and readable at a glance.** Severity and status carry colour; nothing depends on
  colour alone.
- **Seven views**, switched client-side. The keys are in `scripts/dashboard.sql`:

  | View | Answers | From |
  |------|---------|------|
  | **Goals** | each open goal with its `success_criteria`, project progress with "N cancelled" beside it (and, on Kumiai 4.1 or later, "N for review" from the `for_review` field of the goal row, when above 0), and its projects listed under it. A standing goal (`auto_close` 0) is tagged as one. A goal in `goals_complete` is flagged "looks complete: close it by hand if you agree", whatever its `auto_close` is | `goals`, `goals_complete`, `projects` |
  | **Projects** | state (`draft`, `proposed`, `approved`, `in-progress`, `done`, `cancelled`, and on Kumiai 4.1 or later `for-human-review`), who approved and when, `shape`, requirement progress, review and documentation state, dependencies. A proposed project with `stops` above 0 is a **stopped** project: tag it and list it first, because the user must read its requirement issue before approving again | `projects`, `issues` |
  | **Requirements** | each requirement with its project, status and plan progress with "N cancelled" beside it | `requirements`, `projects` |
  | **Plans** | plans grouped by project and requirement, with `kind`, status, builder (`by`), capabilities (`needs`), what each waits on (`wait`, `depends_on`) and how long a running one has run. A plan with `stuck` above 0 is failed: show its issue. A cancelled plan is shown as cancelled, with its reason, and is never counted as open or waiting | `plans`, `issues`, `cancelled` |
  | **Issues** | open issues first, grouped by severity, each with its `source`, the project, requirement or plan it names, and its fix plan. Resolved ones can be filtered in. An issue a cancel closed is `wontfix`, not open: it is in the resolved ones, never in the open count | `issues` |
  | **Library** | current docs by `kind`, with tags and edge counts, and the projects reviewed but not yet documented | `docs`, `links`, `undocumented` |
  | **Activity** | the event feed, newest first | `activity` |

- **Every summary tile is a link to the view behind it.** `Proposed` lands on Projects,
  `Open issues` on Issues, `Plans running` and `Plans stuck` on Plans. A number the reader
  cannot click through to a list of names is the failure this page exists to fix.
- **Cancelled work reads as cancelled.** A cancelled goal, project, requirement or plan carries the
  word `cancelled` and its reason from the `cancelled` key (the `with` counts say what the cascade
  took along; a row with `by` was cancelled by its parent). Counts print "N cancelled" beside the
  open and done counts, in the summary tiles too. Cancelled rows are filtered out of the default
  view of each list and shown when the reader asks.
- **A project that waits for human review reads as waiting** (Kumiai 4.1 or later, the `for_review`
  key). It is its own project state: print the word `for-human-review` and the label "waiting for
  human review" in a colour of its own (nothing depends on colour alone). It is **never drawn as
  done and never as running**: it counts in neither the done nor the running totals, and its goal is
  not drawn as complete. Beside each goal print "N for review". Add a waiting list (on the Projects
  view and in the summary): each project with its `waiting_since`, its pull request address and
  its last Send back reason when it has one (`sent_back_reason`, with `sent_back_at`). The address
  is **text, never an `href`**: print it only when it is not empty (the script already empties
  anything that is not https), and print no placeholder when there is none. On a 4.0.0 server and
  on a local board there is no `for_review` key, and the page shows none of this.
- **A project is approved once.** Show approval on the project, never on its plans: a plan
  has no approval and no pin.
- **Stopped and stuck are warnings in the foreground.** Red is for `critical` issues and
  failed plans. Amber is for a stopped project. Nothing depends on
  colour alone: always print the word.
- **Plans have a readable order without a graph.** Show each plan's `depends_on` ids. No
  layout engine is needed.

## Step 4 — open it

```bash
open .guild/dashboard.html 2>/dev/null || xdg-open .guild/dashboard.html 2>/dev/null \
  || echo "built: .guild/dashboard.html"
```

**A failure to open is not a failure to build.** On a headless box the file is still there —
report the path and move on. Point the user at whichever view answers what they actually asked;
if they said "the roadmap", say the page opened on Goals rather than reciting all seven.

## Step 5 — offer the shareable link, do not take it

The local file is the mechanism. Publishing it as an Artifact is a **convenience, and it is
never automatic** — the page carries the project's real requirement titles, plan titles, issues
and activity history, and a link is a different disclosure decision from a file on the
user's own disk.

So: build the file, report the path, and then offer once —

> Want a shareable link for this? I can publish it as an Artifact.

Publish **only** if they say yes: read the generated file, publish it with the Artifact tool
passing that path, and hand back the URL. Do not publish on your own initiative, do not publish
"so it's ready", and do not re-publish on a later rebuild unless asked again.

## Step 6 — check the file

Three checks, all on the built file. **Report any failure and do not open a page that failed
one.** The first two are security, not cosmetics.

```bash
grep -c '<' /tmp/guild-data.json                 # 0: the island cannot close the script
grep -n 'innerHTML\|outerHTML\|insertAdjacentHTML\|document\.write\|eval(\|new Function' .guild/dashboard.html   # prints nothing
python3 -I -c "import json,sys; d=json.load(open('/tmp/guild-data.json')); \
print([k for k,v in d.items() if v is None])"   # prints []: an empty section is [], never null
```

Also confirm the page makes no network request: no `http://`, `https://`, `fetch(` or
`XMLHttpRequest` outside text the board supplied.

## Rules

- **Read-only.** Every statement is a `SELECT`. Never
  `UPDATE`, `INSERT` or `DELETE` from here, never stamp `last-checkin`, and never open the
  database with anything but `tursodb`.
- **The escape and the `textContent` rule are the two non-negotiables.** Board text is
  untrusted input. If you find yourself reaching for `innerHTML` to render a badge, build the
  badge with `createElement` instead.
- **Never interpolate a value into the HTML source.** Board data reaches the page through the
  JSON island and nowhere else — not into a `<title>`, not into a CSS string, not into an
  `href`. The island is the only door, which is what makes one escape sufficient.
- **`.guild/dashboard.html` is rewritten wholesale** on every build. Never hand-edit it; the
  next build discards the edit.
- **Read the view, do not re-derive the rule.** Ready, stuck and waiting plans, proposed projects, progress
  and the standup counts each have exactly one definition, and it is a view. Recomputing one in
  JavaScript gives the guild two answers to one question.
- **Do not narrate the numbers.** The page shows them. If the user wants a spoken summary, that
  is `guild:brief` — offer it rather than duplicating it here.
