# HiroKata Claude Code Plugin Marketplace

A curated collection of Claude Code plugins for enhanced development workflows. **Version 11.2.0** — [View Changelog](CHANGELOG.md)

| Plugin | Version | What it is |
|--------|---------|------------|
| [**guild**](plugins/guild) | 12.0.0 | Agent orchestration on a board kept in a local SQLite database, a shared Kumiai workspace or a Linear team. One approval per project, one agent builds it |
| [**software**](plugins/software-project) | 1.1.1 | Task classification by clean-architecture phase, plan splitting, conventional commits, daily handoff reports |
| [**research**](plugins/research) | 1.0.0 | Multi-perspective deep research, after Stanford's STORM method |
| [**storytelling**](plugins/storytelling) | 1.0.0 | Six storytelling frameworks for making a message land |

---

## Installation

There are two ways to install plugins from this marketplace: using Claude Code's built-in marketplace system (recommended), or cloning the repository and copying plugins manually.

### 1.a. Install Using the Claude Code Marketplace

This is the official method. Claude Code's marketplace system handles discovery, installation, and future updates automatically.

**Step 1 — Add the marketplace**

Run this inside a Claude Code session or from the CLI:

```bash
# Inside Claude Code
/plugin marketplace add HirogaKatageri/hirokata

# Or from the terminal
claude plugin marketplace add HirogaKatageri/hirokata
```

**Step 2 — Install plugins**

Once the marketplace is added, install individual plugins by name. The marketplace identifier is `hirokata`.

```bash
# Install the Guild plugin
/plugin install guild@hirokata

# Install the Software plugin
/plugin install software@hirokata
```

**Step 3 — Keep plugins up to date**

Pull the latest versions at any time:

```bash
/plugin marketplace update hirokata
```

> **For teams:** Add the marketplace at project scope so it is shared automatically via `.claude/settings.json`:
> ```bash
> claude plugin marketplace add HirogaKatageri/hirokata --scope project
> ```

### 1.b. Installing From a Local Clone

For offline environments, or when you want to modify a plugin before using it, clone the repo and point Claude Code at your copy. The clone is itself a marketplace — `.claude-plugin/marketplace.json` is at its root — so the same install flow works against a path.

**Step 1 — Clone the marketplace**

```bash
git clone https://github.com/HirogaKatageri/hirokata.git
```

**Step 2 — Add the clone as a marketplace and install from it**

```bash
# Inside Claude Code
/plugin marketplace add ./hirokata
/plugin install guild@hirokata

# Or from the terminal
claude plugin marketplace add ./hirokata
claude plugin install guild@hirokata
```

Add `--scope project` to the `marketplace add` if you want the path recorded in the project's `.claude/settings.json` so teammates pick it up — in which case use a path everyone will have, or keep the GitHub form from 1.a instead.

Edits you make in the clone reach your sessions the same way an upstream change does: re-run `/plugin marketplace update hirokata`.

**Verify the plugins loaded** by trying a trigger phrase after starting Claude Code:

```
guild status
```

> **Guild prerequisite, local backend (the default):** the guild board is a local Turso database, and `tursodb` is the tool the guild uses to reach it — there is no guild CLI. No account, token or network is required. Install it and put it on `PATH`:
>
> ```bash
> brew install tursodatabase/tap/turso   # or: curl -sSfL https://get.tur.so/install.sh | bash
> export PATH="$HOME/.turso:$PATH"
> ```
>
> **Other backends:** Kumiai needs its server, which the plugin declares in its `.mcp.json` (sign in with `/mcp`). Linear needs Orca with Linear connected and the Linear MCP server signed in; it needs no `tursodb`.

---

## How to Use the Guild Plugin

The Guild plugin (v12.0.0, local board schema version 14) runs agents against a board kept in a local database, in Kumiai or in Linear. Work is a goal, its projects, their requirements and the plans that build them. You write the goal, projects and requirements with the project manager, the strategist writes plans, and **you approve the whole project once**. One agent then builds the project (several only when plans touch separate files), an independent reviewer reviews it, and the librarian documents it.

**The plugin is a schema and a set of skills, not a program.** On the local board `tursodb` already runs SQL, so members write their own SQL, and the guild's rules live in the database as CHECK constraints, views and triggers. A member can forget a step. It cannot bypass a trigger. On Linear there is no database, so the same rules are checks that report a breach after the fact.

**The roster is not in the database.** Who the members are and what each can do is the `capabilities:` frontmatter of the agent files. A plan names the capability it needs, and adding an agent file that declares it is the whole of hiring.

```
goal -> project manager -> projects and requirements   (with you)
     -> strategist -> plans, each naming a capability
     -> YOU APPROVE THE PROJECT, ONCE
     -> one builder agent (default), or parallel on separate files, or a workflow for a large project
     -> an independent reviewer -> the librarian documents it
```

**Version 11 is a breaking change.** It does not read version 10 boards: check-in archives the old board and starts a new one. What was removed and what replaced it is in [`plugins/guild/docs/migration-v11.md`](plugins/guild/docs/migration-v11.md). The Kumiai backend returns in 11.1 and follows the version 11 model. The free schema check is `plugins/guild/evals/board/schema-check.sh`.

**Plugin 11.5.0, schema 14 and Kumiai contract 4.x (4.2.0 is the newest it uses).** The plugin version and the board schema version differ on purpose: the schema version moves with the board's rules, and 14 changes no table. A local board at schema version 12 or 13 is upgraded by check-in, which backs it up first (`.guild/guild.v12.db`, `.guild/guild.v13.db`). The Kumiai backend needs a server with contract 4. Dropped work is now cancelled with a reason, and a goal closes itself unless it is a standing goal. See [`plugins/guild/docs/migration-v11-3.md`](plugins/guild/docs/migration-v11-3.md).

**Finishing a project (Kumiai 4.1 and local boards).** On a Kumiai server with contract 4.1 or later, a reviewed and documented project is finished as `for-human-review`: it waits for you to Mark done or Send back in Kumiai, and the guild never clears it. On a local `tursodb` board, and on a Kumiai 4.0.0 server, nothing changes: the project is finished as `done`, as before. The local board gets no such status. The status is for projects only. Nothing needs upgrading for it. See [`plugins/guild/docs/migration-v11-4.md`](plugins/guild/docs/migration-v11-4.md).

**Cancelling work now closes its issues (plugin 11.5.0, Kumiai contract 4.2.0, local schema 14).** When a project, requirement, plan or goal is cancelled, the issues that are open or in progress on that work are closed as `wontfix` in the same step, each with a `closed` event that says why. An issue can also be closed by hand with a reason (`close_issue` on Kumiai 4.2.0 or later, a `close` request on a local board) and taken back with a reopen. A Kumiai server below 4.2.0 keeps the old way. **What you do:** on Kumiai, nothing. On a local board, accept the upgrade that `guild:plan-goals-projects` offers (it backs the board up first). See [`plugins/guild/docs/migration-v11-5.md`](plugins/guild/docs/migration-v11-5.md).

**Plugin 11.6.0, schema 14: a third backend, Linear.** The board can now be a Linear team (`backend: linear` in `.guild/config.yaml`, with `linear.team`). The guild keeps its goals, projects, requirements, plans, issues and documents in Linear itself, through `orca linear` and the Linear MCP tools. The local board and Kumiai do not change, and the schema version stays 14. **What you do:** on a local board or on Kumiai, nothing. On Linear, install Orca and connect Linear in it, sign in to the Linear MCP server with `/mcp`, add the Project status `In Review` in Linear (Settings, Projects, Project statuses, in the In Progress group), and say "check in": it asks which backend and which team, then writes the config. Linear cannot hold some things alone (an event feed, plan capabilities, the status roll-up), so the guild uses comments, labels and a small record in each project description, and reports a broken rule as a breach instead of refusing it. Only the free tests and one real run in one team of a real workspace, on a closed list of objects that the owner can remove, have been made; no real project has run on Linear end to end. See [`plugins/guild/docs/migration-v11-6.md`](plugins/guild/docs/migration-v11-6.md).

**Plugin 12.0.0, schema 14: the brief and dashboard skills are removed.** `guild:brief` and `guild:dashboard` are gone, with their scripts, and so is the `evals/` test folder. Nothing changes on the board, and the view `v_brief` stays for check-in and shift. Detail in [`plugins/guild/CHANGELOG.md`](plugins/guild/CHANGELOG.md).

**Plugin 11.6.1, schema 14: the plugin follows the Claude Code plugin rules.** Nothing changes on the board. Two reference files no longer load as broken agents, every agent preloads the `guild:warehouse` skill it is told to use, paths to plugin files resolve from any project, release stops on a Linear board, the long skills keep their detail in reference files, and the helper skills are hidden from the `/` menu. Detail in [`plugins/guild/CHANGELOG.md`](plugins/guild/CHANGELOG.md).

### Setting Up

There is nothing to set up by hand. The first time you say "check in" or "plan", the guild asks which backend holds the board and creates `.guild/` in your project. On the local backend it looks like this:

```
.guild/
├── config.yaml       # committed: version, backend (local, kumiai or linear); on Linear this is the only file
└── guild.db          # gitignored: THE BOARD
```

On the local backend `guild.db` is not disposable: the `event` rows written by triggers are the only record. On Linear the board is Linear itself and there is no `guild.db`.
Open a Claude Code session in your project and say **check in** or **plan**.

### Working the guild

1. **Say what you want.** `guild:plan-goals-projects` writes a goal, a project or a requirement with you. The project manager interviews you and keeps each project small enough for one agent.
2. **Approve the project once.** `guild:plan-goals-projects` shows each finished project with its requirements and plans, and you approve, ask for changes, or leave it. The skill stops here: it plans only.
3. **It builds.** No skill runs this stage or the next one at the moment. One agent builds the whole project by default. If a requirement turns out wrong, the work stops and the project comes back to you.
4. **It is reviewed and documented.** An independent reviewer reviews it, one round of fixes runs, and the librarian writes the docs.

To only read the state, say **guild status**.

### Skills Reference

| Skill | What it does | Say |
|-------|--------------|-----|
| `guild:plan-goals-projects` | Plans only: adds a goal, project or requirement with you, writes what is missing, and puts each project in front of you for one approval | "check in", "plan", "new goal", "I want to build" |
| `guild:validate` | Runs the rules in `docs/expectations.md` (local, Kumiai) or `docs/expectations-linear.md` (Linear) against the board | "validate the guild" |
| `guild:comprehensive-review` | Review a set of changes before a pull request | "review my changes" |
| `guild:verify-and-fix` | Diagnose an error, then a test-driven fix | "debug this" |
| `guild:release` | Stamp the changelog and tag. Does not push. Local and Kumiai only | "cut a release" |

### Agents

| Agent | Role |
|-------|------|
| `guild:project-manager` | Writes goals, projects and requirements with you, and splits a project that is too big |
| `guild:strategist` | Writes plans, each naming a capability |
| `guild:developer`, `guild:developer-svelte`, `guild:developer-rust` | Build projects, tests included. The Rust one never builds frontend |
| `guild:test-writer` | Unit and integration tests, for plans that need `test-authoring` |
| `guild:reviewer` | Independent review of a finished project through six lenses |
| `guild:librarian` | Documents a reviewed project |
| `guild:researcher` | Documentation and technology lookups |

Full detail: [`plugins/guild/README.md`](plugins/guild/README.md).

## Other Plugins & Useful Skills

### Software Plugin (v1.1.1)

A collection of standalone skills for software development workflows.

**`software:conventional-commit`** — Generates properly formatted conventional commits by analyzing changes, grouping related modifications, and creating semantic commit messages.

Trigger phrases: "create a conventional commit", "generate conventional commits", "commit with conventional format", "group my changes for commits"

**`software:daily-handoff`** — Gathers the last 24 hours of pull requests, review comments, AI coding sessions and uncommitted local work into one plain-language end-of-day handoff document.

Trigger phrases: "daily handoff", "write my handoff", "end of day summary", "EOD report", "what did I work on today"

**`software:split-plan`** — Analyzes a master plan file and splits it into 8 phase-specific implementation plans organized by feature tracks (Foundational → Models → Services → Data → Rules → State Management → UI → Tests).

**`software:categorize-task`** — Reference guide for classifying development tasks into the 8-phase clean architecture structure.

[View Software Plugin Documentation](plugins/software-project/README.md)

---

### Research Plugin (v1.0.0)

PhD-level, multi-perspective research inspired by Stanford's **STORM** method. Instead of the majority view a single prompt returns, it analyzes a topic from five independent expert lenses, maps where they disagree, synthesizes a cited briefing, and red-teams its own output — each phase delegated to a dedicated sub-agent so the heavy reading stays off your main context window.

**How it works:**

1. Say `storm research <topic>` to run the full pipeline
2. Phase 1 fans out five persona agents in parallel (practitioner, skeptic, economist, historian, academic)
3. Phase 2 maps their contradictions, agreements, and blind spots
4. Phase 3 synthesizes a cited research briefing with reliability ratings
5. Phase 4 peer-reviews the briefing and assigns a reliability grade
6. All artifacts land in a reusable `.storm/{topic-slug}/` workspace (gitignored)

**Skills:**

| Skill | What it does | Trigger Phrases |
|-------|-------------|----------------|
| `research:storm-research` | Runs the full four-phase STORM pipeline end-to-end | "storm research <topic>", "run STORM on <topic>", "deep research <topic>", "research <topic> from every angle" |
| `research:multi-perspective-scan` | STORM Phase 1 standalone — fast five-lens read of a topic | "5 perspectives on <topic>", "multi-perspective scan", "analyze <topic> from multiple angles" |
| `research:contradiction-map` | STORM Phase 2 standalone — maps disagreements, agreements, and blind spots | "contradiction map", "where do these disagree", "map the conflicts" |
| `research:research-peer-review` | STORM Phase 4 standalone — audits any research artifact, assigns a reliability grade | "peer review this", "red team this report", "audit my research" |

**Agents:**

| Agent | Role |
|-------|------|
| `research:practitioner` | The theory–practice gap; what actually works in the field |
| `research:skeptic` | Overclaims, hidden flaws, the buried failure cases |
| `research:economist` | Who profits, who pays, the misaligned incentives |
| `research:historian` | The pattern that repeated before; where we are in the cycle |
| `research:academic` | What the evidence actually shows, including conflicting findings |
| `research:contradiction-mapper` | Maps contradictions (with verdicts), the reliable core, and blind spots |
| `research:synthesizer` | Weaves all lenses into one cited briefing with reliability ratings |
| `research:peer-reviewer` | Adversarial audit: hallucination, bias, completeness, fairness, actionability |

[View Research Plugin Documentation](plugins/research/README.md)

---

### Storytelling Plugin (v1.0.0)

Turn any idea, pitch, update, or decision into a message that **lands** — using six proven storytelling frameworks. Most communication fails because it's delivered in the wrong shape: a board wants the answer first, a team wants a reason to care, a customer wants to be the hero. The plugin diagnoses the situation, picks the framework that fits, drafts the message in it, and — when the framing is uncertain — drafts it several ways in parallel so you can pick the version that lands. Inspired by Eric Partaker's rundown of six CEO storytelling frameworks.

**How it works:**

1. Say `help me tell the story of <X>` (or invoke a framework skill directly)
2. It captures your message, audience, desired outcome, and medium
3. It recommends the framework that fits the job and drafts the message
4. **Panel mode:** when the frame is uncertain, it drafts 2–3 frameworks in parallel via the `story-drafter` agent for side-by-side comparison
5. **Sharpening:** for high-stakes messages, the `story-critic` agent scores and tightens the draft

**Skills:**

| Skill | What it does | Trigger Phrases |
|-------|-------------|----------------|
| `storytelling:storytelling` | Diagnoses audience/goal, recommends a framework, drafts the message (single or panel mode) | "help me tell the story of <X>", "how should I pitch <X>", "make this message land", "which storytelling framework fits <X>" |
| `storytelling:golden-circle` | Simon Sinek's Why → How → What — for vision and rallying | "golden circle", "start with why", "frame our mission" |
| `storytelling:pyramid-principle` | Minto's answer-first, MECE-supported structure — for decision-makers | "pyramid principle", "bottom line up front", "structure this exec summary" |
| `storytelling:pixar-pitch` | Emma Coats' story spine — for transformation & journey narratives | "pixar pitch", "tell this as a journey", "before and after story" |
| `storytelling:storybrand` | Donald Miller's SB7 (customer as hero) — for marketing & sales | "storybrand", "make the customer the hero", "write a landing page" |
| `storytelling:what-so-what-now-what` | Fact → impact → action — for post-mortems & status | "what so what now what", "structure this post-mortem", "help me debrief" |
| `storytelling:abt` | And, But, Therefore — for elevator pitches & one-liners | "abt", "elevator pitch", "make this punchy", "give me a hook" |

**Agents:**

| Agent | Role |
|-------|------|
| `storytelling:story-drafter` | Drafts a message in one framework; spawned in parallel for panel-mode comparison (Sonnet) |
| `storytelling:story-critic` | Audits a draft against its framework and audience, scores it, returns a tightened rewrite (Opus) |

[View Storytelling Plugin Documentation](plugins/storytelling/README.md)

---

## License

MIT License — see [LICENSE](LICENSE) for details.

Copyright (c) 2026 Gian Patrick Quintana

## Author

**Gian Patrick Quintana**
- Email: gian.quintana@hirokata.dev
- GitHub: [@hirogakatageri](https://github.com/hirogakatageri)
