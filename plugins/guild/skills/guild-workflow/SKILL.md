---
name: guild-workflow
description: >
  This skill should be used when the user wants work planned on the guild board or asks how the
  guild works: "check in", "guild check in", "plan the guild goals", "plan a guild project",
  "add a goal", "new goal", "add a requirement", "queue a feature", "continue planning",
  "approve a project", "how does the guild work", "guild workflow", "guild stages",
  "who can approve", "is this move allowed", "why did the project stop". Runs the planning (goals, projects, requirements, plans, one approval
  per project) and states the workflow rules. Load before changing how a guild skill or agent moves
  work. Not for raw board reads and writes (guild:warehouse) or checking the board against its
  rules (guild:validate).
user-invocable: true
argument-hint: "[request]"
---

# The guild workflow

This page is the contract the guild runs by. Every skill and agent of the guild follows it.
It is the same on every backend (local, Kumiai, Linear).

- **What and in what order** is here.
- **How** to plan goals, projects, requirements and plans (the steps, prompts and backend calls)
  is in `references/planning.md` and the references it links (§ 9).
- **Reading and writing the board** is in `guild:warehouse`.

**When this page and another guild file disagree, stop.** Do not pick one. Tell the user which
two files disagree and on what. A guess here can approve, build or close the wrong thing.

---

## 1. The chain of work

```
GOAL ─► PROJECT ─► REQUIREMENT ─► PLAN          ISSUE   (a problem, on any level)
                                                DOC     (what was built and why)
```

| Level | What it is | Who writes it |
|---|---|---|
| goal | What the user wants, with success criteria | the user, with the planning steps (`references/planning.md` Step 3) or the project-manager |
| project | A piece one agent can build in its context. **The unit of approval, building and review** | project-manager |
| requirement | One thing the project must do, with acceptance criteria | project-manager |
| plan | How part of a requirement is built. Kind `build` or `fix`. Names its capabilities | strategist |
| issue | A review finding, a failed plan, an out-of-scope find, a wrong requirement, a Send back reason | the agent that found it, or the orchestrator |
| doc | What was built and why, tagged and linked to other docs | librarian (or researcher, for research) |

Nothing else exists. There are no tasks. Only `project_dependency` and `plan_dependency` order
work.

---

## 2. The stages, in order

Work moves through these stages one after the other. **A stage starts only when its gate holds.**
A stage never runs out of order. The planning steps (`references/planning.md`) run stages 0 and 2
to 4; no skill runs stage 1 or stages 5 to 11 at the moment. Stage 1 (Recover) does not run while
no skill builds, because nothing can be left running.

| # | Stage | Gate: it starts only when | Who acts | It ends when |
|---|---|---|---|---|
| 0 | **Set up** | the backend is known and its tools are connected | orchestrator | the board passes its setup check (`references/planning.md` Step 1) |
| 1 | **Recover** | setup passed | orchestrator | every plan left running by a dead session is reset, recorded or resumed, and every Send back is filed |
| 2 | **Define** | a goal has no projects, a project has no requirements, or a requirement has no plans | project-manager, strategist | nothing is missing, after up to three rounds (`references/planning.md` Step 4) |
| 3 | **Propose** | the project is fully written **and** the roster covers every plan's capabilities | orchestrator | the project is `proposed` (`references/planning.md` Step 5) |
| 4 | **Approve** | the project is `proposed` | **the user** | the project is `approved`, sent back to `draft`, cancelled, or left for later (`references/planning.md` Step 6) |
| 5 | **Build** | the project is `approved` or `in-progress`, and a plan is ready (its dependencies are done) | builders | every plan is `done`, a plan failed, or a requirement was found wrong |
| 6 | **Review** | the project is `done` and not yet reviewed | one fresh reviewer who built nothing | the findings are filed as issues and the review is closed |
| 7 | **Fix round** | the first review left issues that need a fix | strategist, then builders, then a **new** reviewer | the second review is closed. **There is never a third** |
| 8 | **Document** | the project is reviewed | librarian | its docs are written, tagged and linked |
| 9 | **Finish** | the docs are read back | orchestrator | the project is `done`, or waits for human review (§ 5) |
| 10 | **Close goals** | a goal is complete | the board by itself, or the user for a standing goal | the goal is `done` or still waits on the user |
| 11 | **Wrap up** | nothing more can run this session | orchestrator | the summary is given and `last-checkin` is stamped, **last** |

**One project is built at a time** in one working tree. Review and documentation of one project
run beside the build of another only when the two touch different files.

### The build shape (stage 5)

| Shape | Use it when |
|---|---|
| **single** — one builder runs every plan in dependency order | **always, unless a row below applies** |
| **parallel** — one builder per group, at most four at once | at least two plans share no file and no dependency, and one builder would clearly be slower |
| **workflow** — a dynamic workflow: the orchestrator writes a script for the Workflow tool (see the `workflow-authoring` skill), and the script runs the project's plans, deciding what runs in parallel, in what order, and what is checked | more than 12 plans or more than 4 capability groups, **and** the user agreed |

When unsure, choose **single**.

---

## 3. The gates that never bend

Each gate is a hard rule. On a local board and on Kumiai the database refuses most of them. On
Linear nothing refuses them, so **check each one before the write**.

1. **No build before approval.** A plan starts only in an `approved` or `in-progress` project.
2. **No proposal with a roster gap.** A plan whose capabilities no agent covers keeps its project
   in `draft`. The gap is reported. Nobody writes an agent file to close it on the fly.
3. **A project fits one agent.** About half of a 1M-token context, reading and writing. A
   strategist that finds it too big reports `TOO BIG:`, and the project-manager splits it in two.
4. **One approval, for the whole project.** Approving the project approves its requirements and
   plans. There is no per-plan approval.
5. **The reviewer never built.** No agent that claimed any plan of the project may review it. The
   orchestrator never reviews.
6. **One fix round, two reviews at most.** Fix plans need no new approval, because they serve
   requirements the user already approved. What is left after the second review goes to the user.
7. **Docs only after review.** The librarian never documents a project that was not reviewed.
8. **A project that waits for human review is frozen** (§ 5).

---

## 4. Who may do what

| Actor | May write | May move | Never |
|---|---|---|---|
| **user** | goals, answers, decisions | approves a project; closes a standing goal; cancels or reopens work; Mark done or Send back a project that waits | — |
| **orchestrator** (this skill, `references/planning.md`) | issues, the shape, review and doc stamps, events | every status of a project, requirement, issue, doc and goal; a plan's only for the moves `references/transitions.md` gives it (reset to open, finish a stuck plan, cancel, reopen); cancels with a reason | build, review or document itself; answer for the user; move a plan for a builder |
| **project-manager** | projects, requirements, project dependencies | nothing | write plans |
| **strategist** | plans, plan capabilities, plan dependencies | nothing | write requirements |
| **builder** (developer, developer-svelte, developer-rust, test-writer) | code, tests, plan logs, `discovered` issues (and, on a local board, the `requirement` issue of a wrong requirement). Never an `execution` issue: that one is the orchestrator's | **only its own plans**: `open` → `in-progress` → `done` | touch another agent's plan; change what a requirement asks for |
| **reviewer** | a findings block in its reply | nothing | fix anything; write to the board |
| **librarian** | docs, tags, doc links | nothing | set `documented_at`; move any status |
| **researcher** | `research` docs, when asked to keep them | nothing | move any status |

- **Agents create and report. The orchestrator moves.** An agent says "plan written", "issue
  fixed", "not needed", and the skill that spawned it makes the move.
- **Only the orchestrator talks to the user.** An agent that needs the user ends with `NEEDS INPUT:`
  and a numbered list. The orchestrator asks those exact questions and sends the answers to the same
  agent. Nothing moves while a question is open.
- **The agent is picked by capability, never by habit.** The agent that declares every capability
  of the plan, with the fewest to spare, wins. A tie goes to the first name in alphabetical order.

The full status machine of each level, with who makes each move, is in
`references/transitions.md`. Read it before any status move you are unsure of.

---

## 5. Finishing a project

| Board | A reviewed, documented project ends as |
|---|---|
| local, or Kumiai 4.0.x | `done` |
| Kumiai 4.1 or later | `for-human-review` |
| Linear | Project status `In Review` |

A project that waits for human review is **not done** and is **frozen**:

- No plan, requirement, claim, status move or agent for it.
- Its goal is not complete. A project or plan that depends on it stays blocked.
- **Mark done** and **Send back** belong to its owner. The guild never does either.
- After a Send back, the reason is filed once as a `user` issue and one fix round runs, unless
  `review_rounds` is already 2. Then every open issue goes to the owner, and nothing more runs.

---

## 6. Stops — what halts the flow, and where it goes

| Event | What happens | Where it goes |
|---|---|---|
| A builder reports **FAILED** | an `execution` issue is filed; **the plan stays `in-progress`** (there is no `failed` status) | other builders keep going; the issue gets a fix plan in the fix round |
| A builder reports **STOPPED — REQUIREMENT** (what it asks for cannot or should not be built) | every builder of the project stops; one `requirement` issue per wrong requirement; plans still running go back to `open`; done plans stay done | the project goes back to `proposed`, and only the user approves it again |
| A builder finds something out of scope | a `discovered` issue; the plan is not stuck | nothing changes now |
| A plan nobody can run | the plan stays `open` | the missing capability is named in the wrap-up |
| A reviewer fails twice | the project stays unreviewed | the missing lens is named in the wrap-up |
| Work will not be built | it is **cancelled, with a reason** of 1 to 500 characters, at the highest dropped row | the cascade cancels what is below; open issues of it become `wontfix` (on a local board and Kumiai 4.2+; elsewhere see `references/cancel.md`) |

A harder way to build a requirement is **not** a stop. Builders may change *how* they build inside
an approved requirement.

---

## 7. Never

- Never build, review or document a project out of the order of § 2.
- Never approve for the user.
- Never rename dropped work ("[DROPPED] ...") or leave it open. Cancel it with a reason.
- Never retry a failed plan silently. File the issue first.
- Never run a third review, and never close an issue to get past the cap.
- Never re-derive a rule the board already answers. Read the view (or, on Linear, the fixed lists
  of `guild:warehouse`).
- Never trust an agent's report over the board. Read the board.
- Never fall back to another backend when a tool is missing. Stop and say so.
- Never write an agent file to fill a roster gap during a session.
- Never touch a project that waits for human review, except to cancel it when the user says so.

---

## 8. Before every move — the checklist

Before any write, answer these. Any "no" means stop and do not write.

1. Is this the stage the work is in (§ 2), and does its gate hold?
2. Am I the actor allowed to make this move (§ 4, `references/transitions.md`)?
3. Does the write name the state it expects, and will I read what it returns? Zero rows back means
   someone already moved it.
4. Is the row free of the freeze of § 5?

---

## 9. Planning — what to do when the user wants work planned

Read the request, or the `request` argument, and pick one:

- **No argument and no request** (a bare `/guild:guild-workflow`) → treat it as "check in": **read
  `references/planning.md` and follow it from Step 1.**
- **A question** — how the guild works, who may move what, whether a move is allowed, why a project
  stopped → answer it from §§ 1 to 8 and `references/transitions.md`. Do not start planning.
- **Anything else** ("check in", "plan", or what the user wants built) → **read
  `references/planning.md` and follow it, step by step.** A request it receives as the argument goes
  to its Step 3.

The planning steps run stages 0 and 2 to 4: they connect to the board, write goals with the user,
have the project-manager and the strategist write projects, requirements and plans, and ask the user
to approve each finished project once. They stop at approval.
