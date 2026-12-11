# Plugin 11.6.0: the Linear backend (`backend: linear`)

Plugin version 11.6.0 adds a third place for the board: **Linear itself.** Set `backend: linear` in
`.guild/config.yaml` and the guild keeps its goals, projects, requirements, plans, issues and library
documents in a Linear team, through `orca linear` and the Linear MCP tools. The local board and the
Kumiai backend do not change. This page says who needs to act, what a Linear user must have, how to
start, what Linear cannot hold alone, how a project waits for human review there, what has been tried
and what is not supported.

## Two version numbers, on purpose

- The **plugin version** (11.6.0) moves with the plugin: every release changes it.
- The **local board schema version** stays **14**. No table, view or trigger of `schema.sql` changed.
  Linear has no schema, and a Kumiai server owns its own.

## Who needs to act

| Your board | What you do |
|---|---|
| **Local board** (`backend: local`, `.guild/guild.db`) at schema version 14 | Nothing to do. |
| **Kumiai server** (`backend: kumiai`), contract 4.x | Nothing to do. The plugin still accepts contract 4.x only, and the contract gate works as in 11.5.0. |
| **Local board still at schema version 13** | The 11.5.0 upgrade comes first: see [`migration-v11-5.md`](./migration-v11-5.md). Then nothing more is needed. |
| **A new Linear board** (`backend: linear`) | Follow "What a Linear user must have" and "How to start" below. |

A user of the local board or of Kumiai sees one more server, `linear`, in `/mcp`, because the plugin
now declares it in its `.mcp.json`. It stays unsigned and no tool of it is called on those backends.

## What a Linear user must have

Six things. Setup reads only the first, second, third and fifth: it stops at the first failure,
except that the first three checks are all made and named together. The fourth and the sixth are not
read by setup, as their own entries say. Each message below is the one the guild prints, word for
word. The words in angle brackets are filled in.

1. **Orca installed, with Linear connected.** The plugin does not install Orca. Setup checks it with
   `orca linear team list`, which must return the team you configured.
   - Orca missing: `Orca is not installed: the Linear backend needs the orca command.`
   - Linear not connected in Orca: `Orca is installed but Linear is not connected: "orca linear team list" returned no team. Connect Linear in Orca.`
2. **The Linear MCP server, signed in.** The plugin declares it in `.mcp.json` as the server `linear`,
   at `https://mcp.linear.app/mcp`. Sign in with `/mcp`.
   - Not signed in, or no Linear MCP tool: `The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp.`
3. **A team key in `.guild/config.yaml`** (`linear.team`). The team must be in the list that Orca
   returns, and the key is compared as written, case-sensitively.
   - Team not found: `Team "<KEY>" from .guild/config.yaml was not found in Linear. Teams found: <teams>.`
4. **A workspace that can have Initiatives.** Each goal is an Initiative, created when it is first
   needed. Setup does not check this, because only a create proves it. If the create is refused
   because the workspace plan has none, the guild says once:
   `Initiatives are not available in this Linear workspace: goals will be kept as a label instead.`
   Then the goal is a project label and not an Initiative. This is not a stop, and it is untried (see
   "What has been tried").
5. **The team workflow statuses the guild needs.** The four default names are `Todo`, `In Progress`,
   `Done` and `Canceled`. A team that renamed them sets its own names in the `linear:` block (the keys
   `status_todo`, `status_in_progress`, `status_done` and `status_canceled`); nothing else changes.
   - A status is missing, one line for each: `Team "<KEY>" has no status "<name>" that the guild needs.`
6. **The Project status `In Review` in the workspace.** It is the status of a project that waits for
   human review (see "Human review on Linear"). Add it in Linear: Settings, Projects, Project statuses,
   add 'In Review' in the In Progress group. **Setup cannot check it**, because no tool reads the Project
   statuses, so setup says "not checked". The first write that sets it stops with this message when the
   status is missing:
   - `The workspace has no Project status named 'In Review'. Add it in Linear: Settings, Projects, Project statuses, add 'In Review' in the In Progress group. Then run again.`

## How to start

Set the backend and the team in `.guild/config.yaml`. The team key below is made up:

```yaml
backend: linear
linear:
  team: ENG
```

- `backend: linear` selects Linear. The words `local`, `kumiai` and `linear` are the only three that
  count, written as shown. A `linear:` block with no `backend:` line is a stop: the guild asks which
  backend the project uses.
- `linear.team` is required. It is one word, and it comes from this file and nowhere else.
- The `linear:` block takes other keys (status names, label names), all optional. Their defaults and
  meaning are in `skills/warehouse/references/linear.md`, section 0.1.

A first check-in with **no** `.guild/config.yaml` asks which backend holds the board (local, Kumiai or
Linear). For Linear it runs `orca linear team list`, lets you pick the team, and writes the config. It
never writes a team you did not pick. Check-in then creates the labels the team lacks (a shift never
creates a label).

There is no database file and no `tursodb` on Linear. Linear is the record, and the guild keeps no copy
of it. The guild's own files on Linear are `.guild/config.yaml` (with the small `.gitignore` that
check-in writes beside it) and the plugin's helper scripts. The dashboard writes `.guild/dashboard.html`
when you ask for it.

## What Linear cannot hold alone

Linear is the board, not a mirror. Where Linear cannot hold a guild fact alone, the guild closes the
gap in one agreed way. These are all the gaps:

| What Linear lacks | What the guild does |
|---|---|
| An event feed | One short `move` comment on the row for each status move, and the updated time of the row. It is not a full history. |
| Plan capabilities and the plan kind | Labels on the plan's sub-issue, for example `capability-rust` and `kind-build`. |
| Library tags and links | The library is Linear Documents. The kind and the keywords are a title prefix, and links between documents are links in the text. |
| Project order and the approval and review stamps | The Guild record: a fenced block at the end of the Linear Project description, with the approval, the shape, the review, the documentation, the pull request address, `depends_on` and the priority. |
| A dependency from one Project to another | The `depends_on` line of the Guild record, which also gives the project order. |
| The status roll-up that triggers do on the other backends | The helper script `linear_board.py` prints the moves, and the orchestrator applies them. Nobody applies them by hand or by a guess. |
| The rules the database enforced | Checks that report a breach after the fact. The helper script and `guild:validate` run them. Linear refuses nothing: see [`expectations-linear.md`](./expectations-linear.md). |
| Compare-and-set on a claim | A claim is read, checked, written and read back. A claim that does not read back is lost. |
| Per-person facts, such as the last check-in and the shift records | Comments on the goal's Initiative. No local state file holds them. |
| A goal that does not close by itself, and a cancelled goal | Markers in a small record at the end of the Initiative description. |

## The tool split

- **`orca linear` does everything it can**: issues and sub-issues, relations, comments on an issue, the
  status of an issue, labels that already exist, and every read of them.
- **The Linear MCP tools do only the rest**: Projects, Initiatives, Documents, creating a label, and
  comments and status updates on a Project or an Initiative.

A Linear MCP tool is never used for something Orca can do. The full table is in
`skills/warehouse/references/linear.md`, section 0.3.

## Human review on Linear

When the guild has reviewed and documented a project, it waits for its owner as the Linear Project
status **`In Review`** (the name is the key `status_project_in_review` of the `linear:` block). There is
no label for it. The guild never moves a project out of that status, and the roll-up never moves a
project into or out of `In Review`. A project that waits is frozen: no plan is claimed, logged or
finished for it, its goal does not close, and what depends on it stays blocked.

The owner decides in Linear:

- **Mark done:** set the Project status to Completed.
- **Send back:** set the Project status to In Progress **and** write a comment on the Linear Project
  whose text starts with `Send back:` followed by the reason, for example
  `Send back: the export still drops empty rows`. The reason is required.

At its next read the guild sees the project is In Progress again, records the reason as an issue and
takes the project back to running; it then needs a fix plan. Both steps are needed. The guild acts on
the pair: a `Send back:` comment on a project that is still `In Review` is not acted on. A project set
to In Progress with no `Send back:` comment is still read as sent back: the guild records "no reason
written", tells the user, and does not guess a reason. A `Send back:` comment counts only when its
author is a member of the team or the signed-in user; any other author is read as "not from the owner"
and ignored, and then the project is still sent back with "no reason written". The reason is 1 to 500
characters. The author check uses `get_user`, which was not tried for real.

The workspace needs the Project status `In Review` (see the sixth thing above). The status was seen in
one team of a real workspace, on a closed list of objects that the owner can remove: see "What has been
tried".

## What has been tried

Before this release, the free tests and one real run were made. What each one settles:

- **Free tests.** They use mocked answers, make no call to Linear and no call to Orca, and write
  nothing. They check the written model, the helper script, the setup check, the recipes against a
  stub `orca`, one project's life from draft to done, and the agent files. They prove the pages are
  consistent with each other and with the tables. They do not prove that Orca or Linear answer the way
  the stub does.
- **One real run**, on 2026-12-10, in one team of a real workspace, on a closed list of objects that the
  owner can remove. It created that closed list of test objects and wrote only on them. It settled the names and arguments of the Linear MCP tools it called,
  and that Initiatives and the Project status `In Review` exist there. The run moved a Project to
  `In Review` and back to In Progress once and read each state back. A second run moved the Project through
  Planned, Completed and Canceled and the Initiative through all five statuses, each read back.
- **Not tried for real:** the Linear Documents
  (the librarian's recipes); `get_user`; the size limit of a Project description; the label fallback for
  a workspace with no Initiatives; and **every `orca linear` step**, because Orca for Linear was not
  connected in the run. So every step that goes through Orca ran only against a stub.
- No real project of the owner has run on Linear end to end, and no paid eval was run.

## What is not supported

- Importing a local or Kumiai board into Linear.
- Moving a Linear board to a local board or to Kumiai.
- A guard that refuses a status move made by hand in Linear. The check reports it afterwards.
- A full event history. There are only the move comments and Linear's own activity.

## Going back

Change `backend:` in `.guild/config.yaml`. Nothing is deleted in Linear. The work in Linear does not
convert to a local board or to Kumiai: the old board you switch back to is exactly as you left it.
