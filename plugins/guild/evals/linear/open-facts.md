# Open facts: what the one real Linear run settled

The real run was made on 2026-12-10 (the owner's own team, shown in this folder as the example key `ENG`, MCP prefix `mcp__linear__`, Orca not connected). Its
objects and its write log are in `sandbox-report.md`. This page sets each fact that the run read against
what `skills/warehouse/references/linear.md` said before the run. Section numbers are the sections of
`linear.md`. "Section changed" says where PLAN-256 corrected the page (or another file of this folder).

The verdicts:

- `confirmed`: the page said it (or said it was unconfirmed) and the run agrees.
- `different`: the page said something else, and the run read the opposite.
- `linear.md silent`: the page said nothing about it, and now says it.

The run was one run on one workspace. A fact is true for that workspace. It is not a proof for another one.

## The eight open facts (a) to (h)

| fact | call and read-back | what `linear.md` says | observed | verdict | section changed |
|---|---|---|---|---|---|
| (a) The Linear Project statuses | `save_project {id, state: "In Progress"}`, then `state: "In Review"`, then `state: "In Progress"` again, each read back with `get_project`; `save_project {id, state: "Zzz Not A Status"}` for a bad name. No call lists them: there is no such tool. | 0.5: "the owner has seen Backlog, Planned and In Progress. Completed and Canceled are unconfirmed, settled by the sandbox project (PROJ-020), which also reads the full list". 0.6 g: "no tool is known that reads the statuses of a Linear Project". | The page and the run agree on the statuses, except `In Review`, which is row (h). The full list cannot be read: no tool lists the Project statuses (as 0.6 step g said). Moves that worked: Backlog (type `backlog`), In Progress (type `started`), In Review (type `started`). **The second run (ISSUE-227) moved the Project to Planned (type `planned`), Completed (type `completed`, `completedAt` set), Canceled (type `canceled`, `canceledAt` set, `completedAt` cleared), back to In Progress (both dates cleared) and to Backlog. No write was refused, so all six statuses are confirmed in this workspace, and a Canceled Project can be reopened.** A bad name is refused with `Error: Could not find project status "Zzz Not A Status". Project statuses are matched within the lead team's status scope` (the text does not list the valid names). A move to In Progress also set `startedAt` and `startDate` by itself. The refusal text for a bad name was not on the page; it is now in 0.4. The sentence "matched within the lead team's status scope" does not say whether the list belongs to the lead team or to the workspace: that stays unconfirmed (0.5). | `confirmed` | 0.4 (the refusal texts), 0.5 (Planned is the owner's note; the scope of the list is unconfirmed), 0.6 step g, 3.7, 4.4 (edge cases), 4.24, 5 |
| (b) The issue workflow statuses of team ENG | `list_issue_statuses {team: "ENG"}` | 0.5: "`In Review` is not used for the issues of the team. A team that has it leaves it alone". The tables list `Todo`, `In Progress`, `Done`, `Canceled` and Backlog. | A bare array of `{id, type, name}`: In Review (started), Canceled (canceled), Done (completed), Backlog (backlog), Duplicate (duplicate), Todo (unstarted), In Progress (started). The four default names are right. ENG has an issue status `In Review`, so the "a team that has it leaves it alone" rule applies to ENG, and the page was right. It also has `Duplicate` (type `duplicate`), which no table lists. | `linear.md silent` | 0.5 (the team statuses: `In Review` and `Duplicate` of ENG), 0.3 (the answer shape of `list_issue_statuses`) |
| (c) The Initiative statuses | `save_initiative {status: "Planned"}` on create; `save_initiative {id, status: "Zzz Not A Status"}` for a bad name. No tool reads Initiative statuses. | 0.5: "the page assumes that an Initiative has no cancelled status of its own. That is why a cancelled goal has the marker `label_goal_cancelled`". 4.24: "the Initiative has no cancelled status of its own". | The write enum (from the tool text and from the refusal) is Proposed, Planned, Active, Completed, Canceled. `Planned` worked on create. **The second run (ISSUE-227) set the sandbox Initiative to Proposed, Active, Completed, Canceled and back to Planned: no write was refused, so all five words are confirmed, and a Canceled Initiative can be moved again.** The refusal for a bad name is a JSON text: `{"error":"invalid_request","message":"Variable \"$input\" got invalid value \"Zzz Not A Status\" at \"input.status\"; Value \"Zzz Not A Status\" does not exist in \"InitiativeStatus\" enum.","status":400,...}`. So an Initiative does have `Canceled`. Initiatives are available in this workspace. | `different` | 0.5 (the statuses of an Initiative: the list, and "owner decision open"), 0.4, 4.0 (the status words), 4.24 (the goal cancel) |
| (d) Comments on a Project and an Initiative | `save_comment {projectId, body}` x3 and `save_comment {initiativeId, body}` x3, one at a time; `list_comments {projectId}` and `{initiativeId}`, with the default `orderBy` and with `createdAt`, with `limit: 1`, and paged by `cursor` | 0.3: "`list_comments` is unconfirmed, and so is whether it takes an Initiative or a Project". 4.20: "page to the end, and take the last". 1.6: the newest comment is the one with the newest Linear created time, then the larger id. | Both tools take `projectId` and `initiativeId`. The answer is `{comments, hasNextPage, cursor?}`; `cursor` is there only when `hasNextPage` is true and is the id of the last comment of the page. The order is newest first (creation order 1, 2, 3 reads 3, 2, 1), with both `orderBy` values; `limit: 1` returned the newest and `hasNextPage` true. A reader that wants the newest takes the first element, not the last. The rule of 1.6 (created time, then id) is not affected, because it never uses the position. | `different` | 0.3 (the row and the list of arguments), 1.6 (the newest rule: order is never the rule), 4.5 and 4.22 (the `Returns:` lines), 4.20 ("take the last" removed) |
| (e) Status updates | `save_status_update {type: "project", project, body, health: "onTrack"}` and `{type: "initiative", initiative, body, health}`; read back with `get_status_updates {type, project or initiative}` | 0.3: "owner fact (works on both); arguments unconfirmed". The run settled the owner fact and added the list of arguments, which the page did not have. | Works for a Project and an Initiative. `type` is required (`project` or `initiative`); `health` is `onTrack`, `atRisk` or `offTrack`. The answer has `id`, `body`, `health`, `url`, the times, `diffMarkdown` (Linear writes the change of the Project since the last update: `**Status**: In Progress\n**Start date** set to Dec 10th`) and the `project` or `initiative` `{id, name}`. `get_status_updates` answers `{statusUpdates, hasNextPage}`. | `linear.md silent` | 0.3 (the row and the list of arguments; the fixture `mcp/save_status_update.ok.json`) |
| (f) The Guild record in a Project description | `save_project {id, description}` with a body and a `guild-record` fence; `get_project` read it back. Then `save_project {id, patch: [{op: replace, old_string: "review_rounds: 0", new_string: "review_rounds: 1"}]}` | 1.5: Linear "is expected to show as a readable code block (unconfirmed)"; the rewrite rule: read back "that the text above it did not change". 1.5 Size: "unconfirmed". | The record read back byte for byte (markers, line breaks, the `#` line, empty values such as `reviewed_by:`, `depends_on: P-ENG-1, P-ENG-2`). Linear normalised the body above it: `_under_score` became `\_under_score`, `[link](https://example.com)` became `[link](<https://example.com>)`, a `- a list line` became `* a list line`. Kept: `*stars*`, backticks, `<angle>`, `&`, quotes, `\|`, `é`, `# heading`, blank lines. So a byte compare of the body fails. `patch` with `replace` changed only that line and left the body and the record as they were. The size limit was not reached (the description was short): not settled. | `different` | 1.5 (the rewrite rule: compare the record bytes, compare the body only after the same normalisation; `patch` is the safe write of one field; the fence is confirmed; the size stays unconfirmed), 4.2 ("Changing a draft") |
| (g) Project labels through `save_project` | `save_project {id, labels: ["proposed"]}`; read back with `get_project` | 4.3: "The `labels` argument may replace the whole set of project labels (unconfirmed)". | It worked and read back as `labels: ["proposed"]`: the labels are names (strings), and the argument replaces the whole set. The workspace project label `proposed` was made first with `save_project_label`. | `confirmed` | 4.3 (the word "unconfirmed" removed), 0.3 (the list of arguments) |
| (h) The Project status `In Review` | `save_project {id, state: "In Review"}`; read back with `get_project` and `list_projects {team: "ENG", state: "In Review"}`; `save_project {id, state: "In Progress"}` back | 0.5, 0.6, 4.14 and 5: "`In Review` is unconfirmed until the sandbox run (PROJ-020) tests the move for real". 0.6 and 4.14: the first write that sets it, when refused, gives "the clear message of 0.6" (the `in_review` message). | The workspace has the Project status `In Review` (type `started`, id `<private id>`). The move worked, both reads showed it, and the move back worked. The refusal for a MISSING status was not seen (the status exists). The only refusal text seen is the generic one of (a), which is not the `in_review` message of 0.6 and of `MESSAGES` in `linear-setup-check.py`. The move together with a description write in one call (recipe 4.14) was not tried. The Project was left in `In Progress`. | `different` | 0.1 (the key table), 0.4 (the refusal text), 0.5 (the paragraph "The Project status `In Review`"), 0.6 (step g and the `in_review` paragraph), 1.8, 4.0 (the placeholder rows), 4.14, 5 |

## Other differences

The first seven are from `facts.md` of the run. Rows 8 to 11 were found by PLAN-256 while it aligned the
fixtures with the real answers.

| fact | call and read-back | what `linear.md` says | observed | verdict | section changed |
|---|---|---|---|---|---|
| 1. `list_teams` has no team filter, and its `query` is a name search | `list_teams {}` and `list_teams {query: "ENG"}` | 0.2 and 0.6 step c: "call the list-teams tool (`list_teams`) on each prefix, and use the prefix whose team list holds the configured team key". It names no argument. | `list_teams` takes no `team` argument. `query` matches the team name: `"ENG"` gave `{"teams":[]}`. ENG is the team named `Engineering`, id `<private id>`. The answer is `{teams: [{id, key, parentId, displayName, icon, name, visibility, createdAt, updatedAt}], hasNextPage}`. The setup check must read all teams and compare the `key` field. | `linear.md silent` | 0.3 (the list of arguments), `mcp-linear-tools.json` (the `list_teams` parameters) |
| 2. `create_issue_label` takes `teamId` | `create_issue_label {name, teamId}` x17 | 4.8: `create_issue_label {"name": "<capability-label>", "team": "<team>"}`. 1.3 names the tool, not the argument. | `teamId` is the team UUID (without it the label is a workspace label); there is no `team`. The server marks the tool deprecated in favour of `save_issue_label` (its schema was not read). The answer is `{id, name, color, isGroup, teamId}`. The default colour is `#4EA7FC`. | `different` | 0.3, 1.3, 4.0 (the new placeholder `<team-id>`), 4.8, `sandbox-setup.md` step 3, `mcp-linear-tools.json`, `fixtures/mcp/create_issue_label.ok.json`, `fixtures/recipes/create-plan.expected.json` |
| 3. `save_project` takes `addTeams` and `addInitiatives` | `save_project {name, addTeams: ["ENG"], addInitiatives: ["guild-linear-sandbox"], state, description}` | 4.2: `save_project {... "initiative": "<initiative>", "team": "<team>"}`; "The argument names of `save_project` are unconfirmed". | The arguments are `addTeams`, `setTeams`, `removeTeams`, `addInitiatives`, `setInitiatives`, `removeInitiatives` (arrays). There is no `team` and no `initiative`. `state` is a Project status name and is resolved in the lead team's status scope. `labels` (names) and `patch` (an update only) exist too. | `different` | 0.3, 4.2, `sandbox-setup.md` step 6, `mcp-linear-tools.json` |
| 4. The answer shapes of `save_project`, `get_project`, `list_projects` and the Initiative tools | `save_project`, `get_project`, `list_projects`, `save_initiative`, `get_initiative`, `list_initiatives` | 1.1: the Project key field "is unconfirmed". 3.5 and 4.1: `Returns:` lines marked "(unconfirmed)". | The Project key is `id` (`P-ENG-36`); the answer also has `uuid`, `url`, `status {id, name, type}`, `labels` (an array of names), `initiatives [{id, name}]`, `teams [{id, name, key}]` and `leadTeam`. The Initiative key is `id` (`I-6`) with `uuid`, `name`, `status` (a word), `description`, `url`, `labels`. | `linear.md silent` | 0.3, 1.1 (the key rule), 3.5, 4.0 (placeholders), 4.1, 4.2, 4.22 |
| 5. The `save_project` answer cuts the description | `save_project {id, description}` | 4.2 and others: "Returns: the Project as saved. Compare the description with what you wrote". | The `description` of the answer is cut at about 300 characters and ends with `… (truncated, use `get_project` for full description)`. `get_project` returns the full text. A write must be read back with `get_project`. Whether a `list_projects` row cuts it too was not tried. | `linear.md silent` | 0.3, 1.5, 3.6 (a Project is read back with `get_project`), 4.2, 4.22, `fixtures/mcp/save_project.ok.json` |
| 6. `list_projects` takes a `limit` of at most 50 | `list_projects {limit}` | 3.5 and 4.22: "Page to the end". It names no limit. | `limit` is at most 50 for `list_projects`; `list_issue_labels` and `list_comments` take up to 250 (`list_comments` defaults to 50). | `linear.md silent` | 0.3 (the paging note), 3.5, 4.22 |
| 7. Orca has no Linear connected | `orca linear team list --json` | 0.4: "`orca linear team list` ... answered `ok: true`, exit 0, and an empty `teams` list (seen)". | The same: `"ok": true` with `"teams": []`. So every Orca step of the recipes, the setup steps b and f, and every `orca linear` write stays untested. | `confirmed` | none (0.4 already said it) |
| 8. `get_project` and `get_initiative` take `query`, not `id` | `get_project {query}` and `get_initiative {query}` (name, id, `P-ENG-n` or `I-n`, slug); `includeProjects` adds `projects [{id, name}]` | 11 fenced calls of the page were written `get_project {"id": ...}` and one `get_initiative {"id": ...}`. | `id` is not an argument of either tool. `id` is the argument to update, in `save_project`, `save_initiative`, `save_comment` and `save_status_update`. | `different` | 3.7, 4.2, 4.3, 4.4, 4.5, 4.9, 4.12, 4.13, 4.14, 4.24, 4.25 (every `get_project {...}` and `get_initiative {...}` call), 4.0 (the `<project>` placeholder), `mcp-linear-tools.json`, `fixtures/recipes/*.expected.json` |
| 9. The prefix `mcp__linear__` | every call of the run | 0.2: the full name "is unconfirmed, settled by the sandbox project". | It is the only prefix that had Linear tools in the session, and all calls used it. The other two prefixes were not seen. | `confirmed` | 0.2 (the row of the project-scope server) |
| 10. `list_initiatives` has no team filter | `list_initiatives` | 4.22: "`list_initiatives` has no team filter (an Initiative belongs to the workspace, unconfirmed)". | No `team` argument: the arguments are `query`, `includeArchived`, `status`, `limit`, `cursor`, `fields`, `includeProjects`. `list_projects` takes `initiative` and `team` filters. | `confirmed` | 4.22 (the word "unconfirmed" removed) |
| 11. The Initiative answer has a `labels` field | `save_initiative`, `list_initiatives` | 1.2: it is "unconfirmed whether an Initiative can carry labels". | The answer has a `labels` field. Writing a label on an Initiative was not tried, so the question stays open. | `linear.md silent` | 1.2 (the carrier paragraph) |

## Not settled for real

These were not reached, because the run was limited to a closed list of objects and to the sandbox Project
and Initiative.

- `save_document`, `get_document`, `list_documents` (attach and list a Document of a Linear Project): never
  called. The librarian's recipes (4.16, 4.17, 4.18) are untested.
- Every `orca linear` call: Orca has no Linear connected. The setup steps a, b and f, the issue writes
  (`create`, `save-issue`, `status set`, `comment add`, `label add`), the `--write-id` repeat, the
  `list-issues` paging and the `team states` and `team labels` answers.
- Issues, sub-issues, relations (blocked-by) and issue comments (`list_comments {issueId}`).
- Project milestones.
- The size limit of a Project description (the descriptions were short).
- Any Project status of the workspace beyond the six that were set (no tool lists them), and whether the list belongs to the workspace or to the lead team.
- The refusal text for a missing Project status of the name `In Review` (it exists here), and the refusal
  text of a workspace that has no Initiatives.
- Whether a `list_projects` row cuts the description, and whether a second write of an already normalised body
  leaves it unchanged.
- The other two MCP prefixes (`mcp__plugin_guild_linear__`, `mcp__claude_ai_Linear__`), `get_user`, and
  `save_issue_label` (the tool that replaces the deprecated `create_issue_label`).
- A second Linear workspace connected in Orca (which workspace orca reads by default).

What the mocks stand for: every canned answer of `fixtures/mcp/` now has the field names that the run read
for real, with fake ids and fake values, and each file says in `_shape_source` what is still unconfirmed (the
time format, the other statuses, and so on). Every answer of `fixtures/orca-answers.json` is still hand-made
except the not-connected team list, because Orca has no Linear. So the mocked tests prove that the page is
consistent with the tables and with itself. They do not prove that Orca or Linear answer the way the stub does.

## Defects and decisions for the owner

### Decisions

1. **The Initiative status `Canceled` and the goal marker `label_goal_cancelled`.** An Initiative has a
   `Canceled` status (fact c), but the page keeps the marker design: a cancelled goal keeps the status it had
   and gets the marker in its record (0.5, 1.2, 4.24, the reverse table). Open: should the guild write
   `Canceled` on the Initiative, with or without the marker? Writing the status makes the cancel visible in
   Linear and removes the marker from the reading rule, but it changes the reverse table, `linear_board.py`
   (the goal rows), the life walk and the tests of the roll-up. PLAN-256 changed nothing in the design: it only
   marked the choice in 0.5 and 4.24.
2. **The refusal for a bad Project status is not the guild message.** The real text is `Error: Could not find
   project status "<name>". Project statuses are matched within the lead team's status scope`. The `in_review`
   message of 0.6 (`The workspace has no Project status named '<status>'. Add it in Linear: ...`) is held in
   `linear-setup-check.py` and in recipe 4.14. The message is the guild's, so a recipe must catch the refusal
   and say the guild message itself (4.14 now says so). Also: the real text says the status is matched in the
   **lead team's status scope**, so a status that exists in another team's scope is refused too, and the guild
   message ("The workspace has no Project status ...") may then mislead. Open: does the owner want a longer
   message that names the lead-team scope? The words of 0.6 are held by tests, so PLAN-256 did not change them.
3. **The rewrite check on a normalised body.** Linear normalises the body above the record (fact f), so the
   rewrite rule of 1.5 can no longer compare the body byte for byte with what the guild wrote. 1.5 now says:
   compare the record bytes, and compare the body only against the body Linear gave back before the write.
   Recipes 4.2, 4.4 (a), 4.5, 4.6, 4.13 and 4.14 still write the whole description. `patch` is safe for one
   record field and was seen to change only that line. Open: should those recipes use `patch` for the record
   writes? It is a rewrite of seven recipes and of the tests that read them, so PLAN-256 did not do it. Not
   tried: whether writing back a body that Linear already normalised leaves it unchanged.
4. **MCP reads that the tool split puts on the orca side.** The run read `list_issue_labels`,
   `list_issue_statuses` and `list_teams` through MCP, because Orca has no Linear. `linear.md` 0.3 and
   `mcp-linear-tools.json` put these on the orca side (the `orca_can_do` list). The recipes still use only
   `list_teams`. Open: may the guild fall back to the MCP read when Orca is not connected? It would let the
   label and status checks work on a workspace with no Orca Linear.
5. **`create_issue_label` is deprecated.** The server says to use `save_issue_label`. Its schema was not read.
   The page still uses `create_issue_label`, which worked 17 times. Open: switch when the schema is read.

### Defects in files that PLAN-256 may not edit

These files state a name or a mark that the run showed wrong or settled. They are listed so the next plan can
fix them. PLAN-256 changed none of them.

- `skills/check-in/references/board-linear.md`: 15 fenced calls use `get_project {"id": ...}` or
  `get_initiative {"id": ...}`: lines 169, 177, 404, 408, 466, 609, 768, 891, 1026, 1214, 1411, 1483, 1487,
  1587, 1627. The argument is `query`. The test `tests/test_recipe_calls.py`
  `test_every_fenced_mcp_call_has_a_known_tool_and_known_parameters` fails because of them. It also says
  `In Review` is unconfirmed (lines 56 and 320).
- `tests/test_recipe_calls.py` lines 281 and 291 write the signature `mcp get_project {id}` in the table
  `MUST_COME_BEFORE`. The signature is now `mcp get_project {query}`, so
  `test_claim_reads_then_writes_the_claim_comment_then_sets_in_progress` and
  `test_approve_writes_the_record_then_the_status_then_the_comments` fail. **The test encodes the wrong name.**
  PLAN-256 did not edit it.
- Files that said the Project status `In Review` was unconfirmed pending the sandbox run (fixed by PLAN-334,
  now "seen on 2026-12-10"): `skills/brief/SKILL.md:177`, `skills/new-goal/SKILL.md:264`, `skills/shift/SKILL.md:394`,
  `skills/validate/SKILL.md:267`, `skills/check-in/SKILL.md:104` and `:265`, `skills/dashboard/SKILL.md:203`,
  `docs/expectations-linear.md:115`, `skills/warehouse/scripts/linear-setup-check.py:97`, and the header of
  `skills/warehouse/scripts/linear_board.py` (lines 78 and 79: "In Review, Completed and Canceled are
  unconfirmed"; lines 60 and 61 list the Initiative statuses as "Planned, Active or Completed"). The header
  test `test_the_header_marks_the_linear_facts_it_states_as_unconfirmed_at_least_four_times` reads these words,
  so the header must be changed together with that test. The comment lines in `tests/test_setup_check.py`
  (17 to 19) say the same.
  PLAN-334 found more files with the same stale words and fixed them too: `skills/shift/SKILL.md:195` (the
  stall counter stays unconfirmed, with the new reason), `skills/check-in/SKILL.md:180`,
  `skills/check-in/references/dispatch-prompts.md:110`, `skills/check-in/references/board-linear.md` (lines 56,
  320, 1061, 1268, 1290 and 1742), `evals/linear/agent_files_check.py:49`, `evals/linear/README.md:51`,
  `evals/linear/tests/linear_mock.py` (24 to 26), `evals/linear/tests/test_tool_split.py:25` and
  `evals/linear/life-walk/test_life_walk.py:29`. The Documents stay unconfirmed
  (the Project statuses were settled later, by the second run).
- The two tool tables (`skills/warehouse/scripts/linear-mcp-tools.json` and
  `evals/linear/fixtures/mcp-linear-tools.json`) disagreed on `list_teams`: the real run read it through MCP,
  but the warehouse table listed it under `orca_can_do`. PLAN-334 moved it to `tools` and added
  `evals/linear/test_linear_mcp_tool_tables.py`, which keeps the two tables on the same names.
- `skills/warehouse/scripts/linear-mcp-tools.json`: its `source` says the names were not read from a live
  server. The tool names are right; the `source` and `read_on` are stale. (`evals/linear/fixtures/mcp-linear-tools.json`
  was aligned by PLAN-256 and holds the real parameters.)
- Nothing in the nine agent files or in the skills passes `team`, `initiative` or `id` to `save_project`,
  `create_issue_label`, `get_project` or `get_initiative` in prose, except the `board-linear.md` calls above.
- `evals/linear/fixtures/orca-answers.json` was not changed: no fact touches an Orca answer. The `ok`
  scenario of `team states` lists only the five guild names; ENG also has `In Review` and `Duplicate`.

PLAN-256 also corrected `sandbox-setup.md` (steps 3, 5 and 6: `teamId`, `includeArchived`, `addTeams`,
`addInitiatives`, and the read-back of a Project with `get_project`), because a second run would otherwise send
the wrong arguments. `sandbox-config.yaml` needed no change: all its status and label names are right for ENG.
