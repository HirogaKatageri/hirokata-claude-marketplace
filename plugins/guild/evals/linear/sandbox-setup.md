# Sandbox setup: the one real Linear run

This page is the one place where the guild writes to Linear for real. Follow it step by step. It
creates a short, closed list of objects in one Linear team and nothing else. The team is the `team` key of the
sandbox config, written `<team>` below. It is safe to run
twice: the second run creates nothing.

The page writes text only. Reading it makes no call. The builder who follows it makes the calls and
writes the report `plugins/guild/evals/linear/sandbox-report.md`. The facts that the run settles go in
`plugins/guild/evals/linear/open-facts.md`. Both files are written by the run plans, not by this page.

Every tool name, argument name and answer field below that is not read from a real tool is
**unconfirmed** until this run. The Linear MCP tool prefixes (`linear.md` section 0.2) are unconfirmed
too. When the real schema of a tool differs from a call below, use the schema name, make the call, and
write the difference in the report. Do not guess a name.

## The only objects this run may create

This list is stated once. Nothing outside it is created.

| What | How many | Named by | Created with |
|---|---|---|---|
| Team issue labels of team `<team>` | one for each name of the list that step 2 prints as `issue-label` | the config keys `label_review_finding`, `label_kind_build`, `label_kind_fix`, `label_source_review`, `label_source_execution`, `label_source_requirement`, `label_source_discovered`, `label_source_user`, `label_severity_critical`, `label_severity_major`, `label_severity_minor`, `label_severity_nit`, and the capability labels: the value of `label_capability_prefix` followed by each word of `sandbox_capabilities` | `create_issue_label` |
| Workspace project labels, put on Linear Projects of team `<team>` | one for each name that step 2 prints as `project-label` | the config key `label_project_proposed` | `save_project_label` |
| Initiative | exactly one | the config key `sandbox_initiative`, which is `guild-linear-sandbox` | `save_initiative` |
| Linear Project | exactly one | the config key `sandbox_project`, which is `guild-linear-sandbox` | `save_project` |

Nothing else may be created: no issue, no sub-issue, no document, no other Initiative and no other
Linear Project. The two goal markers (`label_goal_standing` and `label_goal_cancelled`) are not Linear
labels, so they are never created. The names of the labels are never written out here. They come from
`sandbox-config.yaml`, and step 2 prints them.

What the run may do on the two sandbox objects after they exist (comments, status updates, the
description, labels, and the move to `In Review` and back to `In Progress`) belongs to the open facts
plan and is limited by its own text. This page creates the objects only.

Team `<team>` is the only team this page writes to. No other team of the account is read for writing or
touched.

## Rules for every step

- **One prefix for the whole run.** Use the same Linear MCP prefix for every call (`linear.md` 0.2). Write
  its name in the report.
- **Team.** `<team>` is the `team` value of the sandbox config. The shipped `sandbox-config.yaml` holds the made-up
  example key `ENG`. To run for real, copy that file to a place outside the repository, put your own team key in the
  copy, and run step 2 with `GUILD_SANDBOX_CONFIG` set to the copy. Never commit the copy. Every write names team `<team>`. A workspace project label has no team: it is created only to be
  put on the Project of team `<team>`, and the step says so.
- **Look first, create second.** Every create step first looks the object up by its exact name. It creates
  only when there is no match.
  - No match: create it. Mark the row `created`.
  - Exactly one match: reuse it. Mark the row `existing`. When the object was there before the first
    pass of this run, mark it `pre-existing` instead, and write "do not delete" in the cleanup list.
  - More than one match: stop. Report every identifier and every URL. Never pick one.
- **A lost answer.** A create call can end with a timeout or with no result. Do not send it again. Look the
  object up by its exact name again first. If it is there, use it and mark it `created`. If it is not
  there, send the create once more. Never create blind twice.
- **A refusal is information.** Write the whole text of a refusal in the report with the call that caused it.
  Do not retry by another route. Do not widen a name. Say what the owner has to decide.
- **A call that would create an object outside the closed list: do not make it.** If one was made by
  mistake, stop, write it in the report under the heading `unplanned` with its URL, and file it as an
  issue for the owner.
- **Orca.** Orca does everything it can (`linear.md` 0.3), and here that is reads only: no orca write is
  run, because the closed list has no issue. Orca has no Linear connected on the computer that wrote this
  page. Every orca step is marked `pending (tested with mocked calls only)` in the report when Orca has no
  Linear.
- **Write down every write.** Each write call goes in the write log of the report: the tool, the target
  object, and the result, in order.
- **Time.** Write each time in UTC, from `date -u +%Y-%m-%dT%H:%M:%SZ`.

The line for the report is the same for every object:

```text
kind | name | identifier or id | URL (a label: the id and the scope) | created, existing or pre-existing | tool | time
```

`kind` is `issue label`, `project label`, `Initiative` or `Project`. The scope of a label is `team <team>`,
`workspace` or `unknown` (a label found by `list_issue_labels`, which gives no scope).

## Step 1: pre-check (no write)

This step reads only. If it fails, stop. Make no write.

1. **Find the prefix.** List the Linear MCP prefixes that have tools in this session (`linear.md` 0.2).
   On each of them make the read call below. Use the prefix whose answer holds the team key `<team>`.
   Stop when none holds it, and when more than one holds it, and name the prefixes.

   ```json
   list_teams {}
   ```

   Success: the answer lists the teams of the account, and one of them has the key `<team>` (the name
   of the config team). Write down the prefix, and the key, name and identifier of the team.

2. **If the call fails or no prefix has a Linear tool:** stop with the message of step c in the table of
   `linear.md` 0.6, word for word. **If the answer does not hold `<team>`:** stop with the message of step d
   in the same table, word for word. Make no write.

3. **Read Orca (read only, not a stop).** Record the exact answer of each command in the report.

   ```bash
   command -v orca
   orca linear team list --json
   ```

   Success: `orca linear team list` answers `"ok": true` with a team that has the key `<team>`. When Orca is
   not installed, or answers an error or an empty list, write the exact answer and mark every orca step of
   the report `pending (tested with mocked calls only)`, with the command still to run once the owner
   connects Linear in Orca. This is not a failure of the run. Where Orca is connected, also record the
   answers of these reads:

   ```bash
   orca linear team states --team '<team>' --json
   orca linear team labels --team '<team>' --json
   ```

   Write down the report line `pre-check`: the prefix, the Orca answer, and the time.

## Step 2: read the names from the sandbox config (no write)

The names of all labels, and the names of the Initiative and the Project, come from
`plugins/guild/evals/linear/sandbox-config.yaml`, or on the file named by `GUILD_SANDBOX_CONFIG` when it is set. This step runs the config reader of `linear.md` 0.1 on
that file and prints the names. It makes no call to Linear and does not touch `.guild/config.yaml`.
Run it from the repository root:

```bash
scratch=$(mktemp -d)
awk '/^### 0\.1 /{h=1} h && /^```bash$/ {b=1; next} b && /^```$/ {exit} b' \
  plugins/guild/skills/warehouse/references/linear.md > "$scratch/reader.sh"
sed -i "s#^cfg=.*#cfg=${GUILD_SANDBOX_CONFIG:-plugins/guild/evals/linear/sandbox-config.yaml}#" "$scratch/reader.sh"
cat > "$scratch/print.sh" <<'PRINT'
echo "team=$team"
echo "initiative=$sandbox_initiative project=$sandbox_project"
for v in label_review_finding label_kind_build label_kind_fix label_source_review label_source_execution \
    label_source_requirement label_source_discovered label_source_user label_severity_critical \
    label_severity_major label_severity_minor label_severity_nit; do
  echo "issue-label ${!v}"
done
for word in $(linear_key sandbox_capabilities | tr ',' ' '); do
  echo "issue-label ${label_capability_prefix}${word}"
done
echo "project-label $label_project_proposed"
PRINT
cat "$scratch/reader.sh" "$scratch/print.sh" | bash
echo "exit=$?"
rm -r "$scratch"
```

Success: exit 0, the first line is `team=` and the team key of the config, the second line names the Initiative and the Project (both
`guild-linear-sandbox`), and each next line is one label to look for and create. Keep this list for the
next steps. If the exit is not 0, or the team key is not the one you meant, stop. Make no write.

## Step 3: team issue labels of team <team>

Do this once for each `issue-label` line of step 2.

1. **Look up.** Read the labels of team `<team>`. Orca first (`linear.md` 0.3):

   ```bash
   orca linear team labels --team '<team>' --json
   ```

   When Orca has no Linear connected, the lookup cannot use Orca. Use the MCP read below instead, and
   write `orca not connected: MCP read used` in the report. This is the one place where this page reads
   with MCP something that orca can read. It is a read only, and the owner decides if it stays.

   ```json
   list_issue_labels {"team": "<team>"}
   ```

   Compare each name as written, with the exact case. Read every page of the answer: follow the cursor
   until no page is left.

2. **Decide.**
   - No label of that name, in team `<team>` or in the workspace: go to the create call.
   - One label of that name in team `<team>`: reuse it. Write the row as `existing`, or `pre-existing` when it
     was there before this run. Do not create.
   - The answer of `list_issue_labels` has no scope per label (read on 2026-12-10: no `teamId` on a row), so the
     scope of a label found is **unknown** unless another read shows it. A label of that name found in the
     answer is reused and its row is written with the scope `unknown`. Do not create a duplicate. When the
     report needs to know the scope, stop for the owner instead of guessing `team` or `workspace`.
   - More than one label of that name: stop and report every identifier.

3. **Create (only when step 2 said so).**

   ```json
   create_issue_label {"name": "<the name of the line>", "teamId": "<the id of team <team>, from list_teams>"}
   ```

   (Read on 2026-12-10: the tool takes `teamId`, the UUID of the team, not `team`.)

   Success: the answer holds the identifier of the new label. Look the label up again (step 1 of this
   section) and check that exactly one label of that name exists in team `<team>`. If the call gave no answer,
   do not call it again: see "A lost answer" above.

4. **Write down** the report line: `issue label`, the name, the identifier, the scope `team <team>`,
   `created` or `existing` or `pre-existing`, the tool (`create_issue_label`, or the read tool when the
   label was found), and the time.

## Step 4: workspace project labels

Do this once for each `project-label` line of step 2. A project label belongs to the workspace and has no
team. It is created so it can be put on the Project of team `<team>`.

1. **Look up.**

   ```json
   list_project_labels {}
   ```

   Read every page. Compare the name as written. Apply the same decision as in step 3: no match, create;
   one match, reuse; more than one match, stop and report every identifier.

2. **Create (only when there is no match).**

   ```json
   save_project_label {"name": "<the name of the line>"}
   ```

   Success: the answer holds the identifier of the label. Look the label up again and check that exactly
   one exists.

3. **Write down** the report line: `project label`, the name, the identifier, the scope `workspace`, the
   mark, the tool and the time.

## Step 5: the Initiative

1. **Look up.** The key is the exact name from step 2 (`guild-linear-sandbox`).

   ```json
   list_initiatives {"query": "guild-linear-sandbox"}
   ```

   Read every page. Take the rows whose name equals `guild-linear-sandbox` exactly. Include
   archived rows (`includeArchived`, read on 2026-12-10).

2. **Decide.**
   - No row: create it.
   - One row that is open (not archived, not canceled): reuse it and mark it `existing`, or
     `pre-existing` when it was there before this run.
   - One row that is archived or canceled: report it with its identifier and URL, and stop. Do not
     create a second one without the owner.
   - More than one row: stop and report every identifier and every URL.

3. **Create (only when there is no row).**

   ```json
   save_initiative {"name": "guild-linear-sandbox", "description": "Sandbox of the guild Linear backend. Made by the one real test run. Nothing here is real work. The owner may remove it.", "status": "Planned"}
   ```

   Success: the answer holds the identifier and the URL of the Initiative. Read it back
   (`get_initiative`, or look it up again) and check that exactly one Initiative of that name exists and
   that its status is `Planned`. If the answer was lost, see "A lost answer" above.

4. **If the workspace refuses to create an Initiative** (for example, the plan has none): write the whole
   refusal text in the report with the call. Go on with the other steps. Do not create the label that
   `linear.md` 1.2 names as the fallback: it needs the owner. In step 6, create the Project without the
   `addInitiatives` argument, and say so in the report.

5. **Write down** the report line: `Initiative`, the name, the identifier, the URL, the mark, the tool and
   the time.

## Step 6: the Linear Project

1. **Look up.** The key is the exact name and team `<team>`.

   ```json
   list_projects {"query": "guild-linear-sandbox"}
   ```

   Read every page. Take the rows whose name equals `guild-linear-sandbox` exactly and that belong to team
   `<team>`. Include archived rows (`includeArchived`, read on 2026-12-10).

2. **Decide.**
   - No row: create it.
   - One row that is not archived and not canceled: reuse it and mark it `existing`, or `pre-existing`
     when it was there before this run.
   - One row that is archived or canceled: report it with its identifier and URL, and stop. Do not create a
     second one without the owner.
   - More than one row: stop and report every identifier and every URL.

3. **Create (only when there is no row).** The description is plain text. The Guild record is not written
   here.

   ```json
   save_project {"name": "guild-linear-sandbox", "addTeams": ["<team>"], "addInitiatives": ["guild-linear-sandbox"], "state": "Backlog", "description": "Sandbox of the guild Linear backend. Made by the one real test run. Nothing here is real work. The owner may remove it."}
   ```

   Success: the answer holds the key (`id`) and the URL of the Project; its description is cut, so read it back with `get_project` (or look it up
   again) and check that exactly one Project of that name exists in team `<team>`, that its status is
   `Backlog`, and that it belongs to the Initiative of step 5 (when step 5 made one). If the answer was
   lost, see "A lost answer" above.

4. **Write down** the report line: `Project`, the name, the key or identifier, the URL, the mark, the tool
   and the time.

## Step 7: read everything back

This step reads only.

1. Read the labels of team `<team>` (step 3, item 1), the workspace project labels (step 4, item 1), the
   Initiatives by name (step 5, item 1) and the Projects by name (step 6, item 1).
2. Compare them with the report lines. Every created label must be there. There must be exactly one
   Initiative and exactly one Project named `guild-linear-sandbox`. Write both lists in the reconcile
   section of the report, and say that they agree, or where they do not.

## The second pass

Follow this page again from step 1, right after the first pass, with the same prefix.

- Success: the second pass creates zero objects. Every row is marked `existing`. The write log of the
  second pass has no create call.
- How to check: count the create calls in the write log of the second pass. The count must be 0. Then
  compare the second read-back of step 7 with the first. The two lists must be the same.
- A row that was `pre-existing` in the first pass stays `pre-existing` in the table of the report and stays
  on the "do not delete" line of the cleanup list. The second pass section of the report says `created: 0`.
- If the run was interrupted half way, follow the page again from step 1. The lookups find what was made.
  The first pass rows stay `created`. The report lists the objects of both passes, once each.

## Where the results go

- `plugins/guild/evals/linear/sandbox-report.md`: the table of every object (one line each, as above), the
  pre-check line, the reconcile section, the cleanup list, the second pass section, and the write log.
- The cleanup list names, in this order: the Project, then the Initiative, then the created labels. Each
  has its URL or identifier. Comments and status updates written on the sandbox objects go with them. A
  `pre-existing` label is marked do not delete. The guild never deletes anything. The owner does the
  cleanup.
- `plugins/guild/evals/linear/open-facts.md`: the facts that the real answers settled.
