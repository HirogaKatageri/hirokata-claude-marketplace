# Software Plugin

One focused skill for committing software work: an interactive Conventional Commits generator that
groups your changes and writes the messages.

> **This plugin used to be a workflow engine.** Through v1.0.4 it also shipped a
> `develop-project` orchestration skill, a `generate-requirements` skill, a
> `comprehensive-review` skill and eight agents. In **v1.0.5 those were removed** — they had
> grown into duplicates of what the [Guild plugin](../guild) does with a real board behind it.
> In **v2.0.0** the `categorize-task`, `split-plan` and `daily-handoff` skills were removed too.
> What remains is the commit generator. See [CHANGELOG.md](CHANGELOG.md).

---

## Installation

```bash
/plugin install software@hirokata
```

---

## Skills

| Skill | Invocable | What it does |
|-------|-----------|--------------|
| `software:conventional-commit` | **Yes** | Analyzes staged and unstaged changes, groups related modifications, and generates Conventional Commits messages. |

### `software:conventional-commit`

Generates properly formatted conventional commits.

**Say:** "create a conventional commit", "generate commit", "commit with conventional format",
"group my changes for commits", "semantic commits".

**What it does:**

1. Analyzes staged and unstaged changes.
2. Groups related changes by purpose, type and scope.
3. Asks you for a commit strategy — separate, combined, or a single commit.
4. Writes messages that follow the Conventional Commits specification, including breaking-change
   markers, issue references and co-authors.
5. Stages and commits, handling pre-commit hooks and large changesets.

**Supporting files:**

- `references/conventional-commits-spec.md` — the full specification
- `references/commit-patterns.md` — patterns, anti-patterns and best practices
- `examples/commit-messages.txt`, `examples/multi-commit-workflow.sh`
- `scripts/group-changes.py`, `scripts/validate-commit-msg.sh`

---

## Where the orchestration went

If you want the workflow this plugin used to run — requirements interviews, planning, dispatching
developers, review rounds, gates — install the [Guild plugin](../guild) instead. It does the same
job against a persistent SQLite board, so work survives across sessions.

The two compose: guild for the work cycle, `software:conventional-commit` for the commits it
produces.

---

## File structure

```
plugins/software-project/
├── .claude-plugin/
│   └── plugin.json                          # Plugin manifest
├── skills/
│   └── conventional-commit/
│       ├── SKILL.md
│       ├── references/
│       │   ├── conventional-commits-spec.md
│       │   └── commit-patterns.md
│       ├── examples/
│       │   ├── commit-messages.txt
│       │   └── multi-commit-workflow.sh
│       └── scripts/
│           ├── group-changes.py
│           └── validate-commit-msg.sh
├── .gitignore
├── CHANGELOG.md
├── LICENSE
└── README.md
```

---

## Requirements

- **Claude Code**: latest version
- `git` on `PATH`

---

## License

MIT — see [LICENSE](LICENSE).

## Author

**Gian Patrick Quintana** — <gian.quintana@hirokata.dev> — [@HirogaKatageri](https://github.com/HirogaKatageri)
