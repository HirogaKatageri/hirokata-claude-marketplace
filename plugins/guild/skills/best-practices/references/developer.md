# Developer — Best Practices

How the `developer` agent does its job well. The agent file (`agents/developer.md`) keeps the procedure — board reads and writes, reporting, what not to do. This page keeps the craft. The project's own conventions and the plan take precedence over anything here.

## Explore the Codebase

Before writing code:

1. Read the project `README.md` if the project is new to you. `CLAUDE.md` is already in your context.
2. Find a similar feature and follow its patterns: names, folders, error handling.
3. Reuse existing helpers.
4. Look at how tests are written. You write the tests for your own plans.

## Implement

Write code following these principles:

1. **Match the codebase**: its style, names and structure.
2. **Do only what the plan says.** Nothing more.
3. **Production quality**: handle errors at system edges, validate input where it enters.
4. **No speculative abstractions.** Solve the problem in front of you.
5. **Clear names over comments.** Comment only the non-obvious "why".

**What to write:**
- Source files, created or changed as the plan says.
- Tests for what you build, as part of every plan: unit tests for the logic, integration tests where the plan crosses a seam. A separate `test-authoring` plan, when the strategist writes one, belongs to the `test-writer`.

**What NOT to write:**
- Markdown docs or README files. The librarian documents finished projects.
- Config files the plan does not name.
