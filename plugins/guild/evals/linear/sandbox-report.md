# Sandbox report: the one real Linear run (PLAN-250)

Run on 2026-12-10, from 13:25 to 13:29 UTC, by the orchestrator, following `sandbox-setup.md` with
`sandbox-config.yaml` (the team key of the run came from a private copy of that config, so no key is named
here). The owner's coordinator allowed the run on the same day, as written in the closed list. The sandbox guard (`bash plugins/guild/evals/linear/check.sh --guards`) passed 7 of 7
before the first write.

The Linear MCP prefix used for every call: `mcp__linear__` (project scope). Only this prefix had Linear
tools in the session.

Every field name and answer shape below was read from a real answer, so these are now confirmed. The
facts that differ from `linear.md` or from `sandbox-setup.md` are in the section "What the real answers
showed" and are written into `open-facts.md` by the next plan.

## Pre-check

- `list_teams {}` answered four teams: the sandbox team and three
  other teams, which were not touched.
- `list_teams {"query": "<team key>"}` answered `{"teams":[]}`: the `query` argument searches the team name, not
  the key. The pre-check therefore lists all teams and picks the key.
- Orca: `command -v orca` gave `orca`. `orca linear team list --json`
  answered `"ok": true` with `"teams": []` (the whole answer is quoted under "Orca state"). Linear is not
  connected in Orca.
- Time of the pre-check: 2026-12-10T13:25:08Z.

## The objects

| kind | name | identifier | scope | mark | tool | time (UTC) |
|---|---|---|---|---|---|---|
| issue label | review-finding | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | kind-build | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | kind-fix | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | source-review | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | source-execution | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | source-requirement | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | source-discovered | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | source-user | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | severity-critical | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | severity-major | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | severity-minor | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | severity-nit | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | capability-implement | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | capability-rust | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | capability-svelte | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | capability-sveltekit | - | the sandbox team | created | create_issue_label | 13:26 |
| issue label | capability-test-authoring | - | the sandbox team | created | create_issue_label | 13:26 |
| project label | proposed | - | workspace | created | save_project_label | 13:26 |
| Initiative | guild-linear-sandbox | I-6 | the Initiative of the sandbox | created | save_initiative | 13:26:22 |
| Project | guild-linear-sandbox | P-IMA-36 | the Project of the sandbox | created | save_project | 13:26:29 |

No object was `pre-existing`. The sandbox team already held seven labels that are not the guild's (the seven other labels of the team). They were not touched and must
never be deleted by the cleanup.

## What the real answers showed

These differ from `sandbox-setup.md` or from `linear.md`, and the open-facts plan corrects them:

1. `list_teams` has no `team` filter, and its `query` matches the name, not the key (a search for the key found nothing).
2. `create_issue_label` takes `teamId` (the team UUID), not `team`. It is marked deprecated in favour of
   `save_issue_label`. It answers `{id, name, color, isGroup, teamId}`. All 17 labels got the colour `#4EA7FC`.
3. `save_project_label` takes `name` and answers `{id, name, color, isGroup}`; a workspace label has no team.
   `list_project_labels` answers the same shape with `description` and `archivedAt`.
4. `save_initiative` answered a short key `I-6` (the `id`), the `uuid`, a `url`, and `status` `Planned`.
   Initiatives are available in this workspace (the fallback label of `linear.md` 1.2 is not needed here).
5. `save_project` takes `addTeams` and `addInitiatives` (or `setTeams`, `setInitiatives`), not `team` and
   `initiative`, and `state` (here `Backlog`) resolves by name. The answer holds `id` `P-IMA-36`, `uuid`, `url`,
   `status {id, name, type}` with `type` `backlog`, `teams`, `initiatives`, `labels`, and `leadTeam`.
6. `list_initiatives` and `list_projects` take `query` (a name search) and `includeArchived`. `list_projects`
   has `limit` at most 50. `list_issue_labels` takes `team` (a name or an id) and `limit` up to 250, and answers
   `{labels:[{id,name,color,description,archivedAt}], hasNextPage}`; it lists no `teamId` per label.
7. Orca has no Linear connected, so the lookup of step 3 used the MCP read `list_issue_labels`
   (`orca not connected: MCP read used`).

## Reconcile

Read back after the first pass (13:27 UTC):

- Labels of the sandbox team: the 17 created labels are present, once each, besides the seven that were there
  before. `hasNextPage` was false.
- Workspace project labels: one, `proposed`.
- Initiatives named `guild-linear-sandbox` (archived included): one, `I-6`, status `Planned`.
- Projects named `guild-linear-sandbox` (archived included): one, `P-IMA-36`, in the sandbox team, status `Backlog`,
  belongs to the Initiative `guild-linear-sandbox`.

The lookup lists and the report lines agree. `get_initiative` with `includeProjects` lists the Project, and
`get_project` lists the Initiative.

The two lists, read again at about 14:05 UTC on 2026-12-10 (reads only), are:

- Labels of the sandbox team (`list_issue_labels {team: <team>, limit: 250}`, 24 labels, `hasNextPage` false): the 17
  labels of the table above (same labels), and the seven that were there before (the seven other labels of the team, same as the first read).
- Workspace project labels (`list_project_labels {limit: 250}`): `proposed`.
- Initiatives named `guild-linear-sandbox`, archived included: `I-6`, status `Planned`.
- Projects named `guild-linear-sandbox`, archived included: `P-IMA-36`, status `In Progress` (type
  `started`, left there by the open-facts run), labels `["proposed"]`.

The table above and these lists agree.

## Second pass

Followed from step 1 again with the same prefix, right after the first pass (13:28 UTC).

- `created: 0`. Every row is `existing`. The write log of the second pass has no write call.
- Calls of the second pass (all reads): `list_teams`, `list_issue_labels {team: <team>, name: capability-implement}`
  (one match), `list_project_labels {name: proposed}` (one match), `get_initiative` (one, with the Project
  inside), `get_project` (one).
- The second listing is the same as the first.

A full second pass was also read at about 14:05 UTC (reads only, no create): the same four lists as in the
reconcile section above, one read for each kind (`list_issue_labels {team: <team>, limit: 250}`,
`list_project_labels`, `list_initiatives`, `list_projects`, all with archived rows included). They gave
the same 24 team labels with the same ids, the same one project label, the same one Initiative and the same
one Project. The count of create calls of the second pass is 0.

## Cleanup list

The guild deletes nothing. The owner removes these, in this order. Comments and status updates written on
the sandbox objects go with them. The links and the ids of this list are not kept in the repository: they are in
a private file of the owner's machine, outside the repository (the report names no real id, workspace or
link on purpose, and `check.sh --guards` fails when one is added).

1. Project `guild-linear-sandbox` (`P-IMA-36`)
2. Initiative `guild-linear-sandbox` (`I-6`)
3. The 17 issue labels of the sandbox team listed in the table. Do not delete the seven other labels of the team: they were there before.
4. The workspace project label `proposed`, unless the owner wants to
   keep it for the real guild use.

Note: the 17 labels and `proposed` are the labels the guild itself needs in this workspace, so the owner may
choose to keep them.

## Write log

Every write call, in order. All of them name the sandbox team or a `guild-linear-sandbox` object.

1. 13:26 `create_issue_label` x17 (names in the table, `teamId` of the sandbox team): 17 answers with an `id`.
2. 13:26 `save_project_label {name: proposed}`: an id.
3. 13:26:22 `save_initiative {name, description, status: Planned}`: `I-6`.
4. 13:26:29 `save_project {name, addTeams: [<team>], addInitiatives: [guild-linear-sandbox], state: Backlog,
   description}`: `P-IMA-36`.

The reads in between are: `list_teams` (all four teams), `list_issue_labels`, `list_project_labels`,
`list_initiatives`, `list_projects`, `get_initiative`, `get_project`.

### Open-facts writes (run by the orchestrator)

Every call below names the sandbox Project `guild-linear-sandbox` (`P-IMA-36`) or the sandbox Initiative
`guild-linear-sandbox` (`I-6`). No object was created. Times are UTC, 2026-12-10, read from the `createdAt` and
`updatedAt` fields of the answers.

1. `save_project {id, state: "Zzz Not A Status"}` on the Project: refused, nothing written. Text:
   `Error: Could not find project status "Zzz Not A Status". Project statuses are matched within the lead team's status scope`.
   `save_initiative {id, status: "Zzz Not A Status"}` on the Initiative: refused, nothing written. Text:
   `{"error":"invalid_request","message":"Variable \"$input\" got invalid value \"Zzz Not A Status\" at \"input.status\"; Value \"Zzz Not A Status\" does not exist in \"InitiativeStatus\" enum.","status":400,...}`.
2. 13:28:03 `save_project {id, state: "In Progress"}`: status `In Progress` (type `started`, an id). `startedAt` and `startDate` were set by Linear.
3. 13:28:09 `save_project {id, state: "In Review"}`: status `In Review` (type `started`, an id). Read back with `get_project` and with `list_projects {team: <team>, state: "In Review"}`: both showed `In Review`.
4. 13:28:17 `save_project {id, state: "In Progress"}`: back to `In Progress`.
5. 13:28:23 `save_project {id, description, labels: ["proposed"]}`: description with a body and a `guild-record` block, and the project label `proposed`. `get_project` read it back: the record is byte for byte the same; the body was normalised by Linear. `labels` read back as `["proposed"]`.
6. 13:28:30 `save_project {id, patch: [{op: replace, old_string: "review_rounds: 0", new_string: "review_rounds: 1"}]}`: only that line changed; the rest of the description was the same on read-back.
7. 13:28:36 to 13:28:48 `save_comment` x6: three on the Project (`projectId`) and three on the Initiative (`initiativeId`), one at a time. The comment ids, in the order written:
   - on the Project: three comment ids;
   - on the Initiative: three comment ids.
8. 13:28:56 `save_status_update {type: project, project, body, health: onTrack}`: answered with an id.
9. 13:28:57 `save_status_update {type: initiative, initiative, body, health: onTrack}`: answered with an id.

The Project was left in `In Progress`, not `Backlog` (the coordinator allowed the move to `In Review` and back
to `In Progress`; the other statuses were tried by the second run, below). Reads: `list_issue_statuses {team: <team>}`,
`get_status_updates` (project and initiative), `list_comments` (Project, Initiative, paged), `get_project`,
`list_projects`.

## Second run: the statuses (ISSUE-227)

The owner allowed (decision of 2026-12-11) a second run on the same two objects only: the sandbox Project and the
sandbox Initiative, in the sandbox team. It made no create call. Times are UTC, read from the `updatedAt` field of
the answers, on 2026-12-10 between 23:10:14 and 23:10:46. Before the first write, `get_project` and
`get_initiative` read the two objects (Project In Progress, Initiative Planned).

| # | call | answer |
|---|---|---|
| 1 | `save_project {id, state: "Planned"}` | status `Planned`, type `planned`; `completedAt` and `canceledAt` empty |
| 2 | `save_project {id, state: "Completed"}` | status `Completed`, type `completed`; `completedAt` set |
| 3 | `save_project {id, state: "Canceled"}` | status `Canceled`, type `canceled`; `canceledAt` set, `completedAt` cleared |
| 4 | `save_project {id, state: "In Progress"}` | status `In Progress`, type `started`; `canceledAt` cleared: a Canceled Project can be reopened |
| 5 | `save_initiative {id, status: "Proposed"}` | status `Proposed` |
| 6 | `save_initiative {id, status: "Active"}` | status `Active` |
| 7 | `save_initiative {id, status: "Completed"}` | status `Completed` |
| 8 | `save_initiative {id, status: "Canceled"}` | status `Canceled` |
| 9 | `save_initiative {id, status: "Planned"}` | status `Planned`: an Initiative that was Canceled can be moved again |
| 10 | `save_project {id, state: "Backlog"}` | status `Backlog`, type `backlog`; the Project is back where it was created |

No write was refused. **The end state:** the Project is `Backlog` and the Initiative is `Planned`, the two states
they had when they were created, so a rerun of `sandbox-setup.md` finds them as the first run left them. Nothing
else was written: no comment, no label, no status update, and no object was created or deleted.

## Orca state

Orca is installed (`orca`) but Linear is not connected in it:
`orca linear team list --json` answered `"ok": true` with an empty list of teams. The answer, word for word
(read on 2026-12-10, `orca linear team list --json`):

```json
{
  "id": "<request id>",
  "ok": true,
  "result": {
    "teams": [],
    "meta": {
      "returned": 0,
      "partial": false,
      "workspaceErrors": []
    }
  },
  "_meta": {
    "runtimeId": "<runtime id>"
  }
}
```

The answer has `meta` inside `result` and `_meta` at the top, which the hand-made file `fixtures/orca-answers.json` leaves out.

Every orca step of the
setup (`team states`, `team labels`, and every `orca linear` command of the recipes) is
`pending (tested with mocked calls only)`. The commands still to run once the owner connects Linear in Orca:

```bash
orca linear team list --json
orca linear team states --team '<team>' --json
orca linear team labels --team '<team>' --json
```

## Not run for real

These recipes use objects outside the closed list. They are covered by mocked tests only: issues, sub-issues,
relations, issue comments, and `save_document` (the librarian's recipe). The owner may allow one sandbox
document later.

No team other than the sandbox team was written to or touched; the team list of the pre-check names every team of the account and nothing else was read of it.
