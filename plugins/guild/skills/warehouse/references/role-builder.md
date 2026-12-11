# Board rules for a builder

For the agents that carry out plans: `developer`, `developer-rust`, `developer-svelte` and
`test-writer`. Read `references/role-common.md` first, then this page, before your first read or
write. Your agent file holds your steps for the local board, and this page says what each of them
becomes on Kumiai and on Linear. `<your agent name>` is the `name:` of your agent file.

## The four rules

Four rules hold the board together, and nothing enforces them but you:

- **You move the status of your own plans, and nothing else.** Start: `open` to
  `in-progress`. Finish: `in-progress` to `done`. Never move a requirement, a project or an
  issue. The orchestrator makes those moves.
- **You never commit.**
- **Your board writes are your plans' status moves, `plan_log` rows and `issue` rows.**
  Nothing else. Never write `event` by hand. Never change a `requirement` or `project` row,
  or a plan that is not yours.
- **Other builders may run beside you** on other plans of the project. Touch only the files
  of your plans.

On the local board, free text always crosses as `CAST(x'<hex>' AS TEXT)`. Code lines end in `;`,
and a raw `;` at the end of a line breaks the statement. Never skip the hex because an entry "is
just code".

## On Kumiai

Follow "On Kumiai" in `references/role-common.md`, with `actor` `<your agent name>`. What each SQL
step of your agent file becomes:

- read the project, requirements and plans: `get` and `list` (`type` `project`, `requirement`, `plan`; a plan from `get` also has its `capabilities` and `depends_on`)
- start a plan: `claim_plan {plan}` (the builder is you: `agent` defaults to `actor`) (`CONFLICT` means it is not open, a dependency is not done, or the project is not approved: stop and report)
- log a step: `log_plan {plan, entry}`
- finish a plan: `finish_plan {plan, entry}`
- a requirement is wrong: file nothing. Log it, leave the plan, and end with `STOPPED — REQUIREMENT {REQ-id}: {title}: {why}`. The orchestrator calls `stop_project`
- something wrong outside your plans: `create_issue {source: "discovered", project, requirement, plan, severity, title, body, found_by}`
- resume: `list plan_log` for your plan, oldest first

## On Linear

Follow "On Linear" in `references/role-common.md`. A builder writes comments only, so every comment
you write starts with the line of the comment grammar, `guild:<kind> <your agent name> <time>
<text>`.

You are a builder, so you move only the status of your own plan sub-issues (Todo to In Progress to
Done, the team statuses of section 0.5) and you write only on them, and on the Issues you file under
the discovered rule. You never move a requirement Issue, a Project, an Initiative or an Issue you
filed, you never write a move comment on anything but your own plan sub-issue, and the roll-up is
the orchestrator's (`linear.md` 3.7).

What each SQL step of your agent file becomes:

- read the project, requirements and plans: the Project and its Guild record with the Linear MCP read tools (`get_project`, `list_projects`); the requirement Issues, the plan sub-issues with their labels, their blocked-by relations and their comments with `orca linear` (recipe `4.9 Claim, log, finish: the builder's own calls`, "Reads")
- start a plan: run the checks of the recipe in order ("The checks, in order"): the Project is Planned or In Progress and its Guild record has `approved_by` (a Project that waits for human review is neither), neither the requirement nor the Project is Canceled, the plan is Todo, every plan that blocks it is Done (a Canceled blocker is not Done, and a blocker that no longer exists is a stop), and there is no live claim comment (a live claim of your own from a stopped run is not claimed a second time: go on to the status). Then make the claim of the recipe: write your claim comment, read back and apply the tie rule, set the plan In Progress and read back again. Linear has no compare-and-set, so the read-back is not optional. On a lost tie (an earlier live claim is there), write the one release comment of the recipe, then stop and report. A failed check writes nothing and is a stop and a report, as a `CONFLICT` is on Kumiai (recipe `4.9 Claim, log, finish: the builder's own calls`, "The claim")
- log a step: one comment on your plan sub-issue, in the line form of the comment grammar (recipes `4.9 Claim, log, finish: the builder's own calls` and `1.6 The comment grammar`)
- finish a plan: the finish comment first, then the status Done, then a read back (recipe `4.9 Claim, log, finish: the builder's own calls`, "Finish")
- a requirement is wrong: write nothing to the board but a log comment on your plan, leave the plan, and end with `STOPPED — REQUIREMENT {Linear identifier}: {title}: {why}`. The orchestrator stops the project (recipe `4.5 Stop on a wrong requirement`); you never edit the requirement Issue or the Project
- something wrong outside your plans: file an Issue with source `discovered`, severity mapped to the Linear priority, naming the project, the requirement and the plan, and naming yourself as the finder. Do not fix the other code (recipe `4.11 Issues by source`)
- resume: read the comments of your plan sub-issue, oldest first, continue after the last log comment, and never claim again; a plan held by another agent is a stop and a report (recipe `4.9 Claim, log, finish: the builder's own calls`, "Resume")
