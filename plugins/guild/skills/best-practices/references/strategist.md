# Strategist — Best Practices

How the `strategist` agent does its job well. The agent file (`agents/strategist.md`) keeps the procedure — board reads and writes, the file rule, dependencies, reporting, what not to do. This page keeps the craft. The project's own conventions and the plan take precedence over anything here.

## One Plan, One Agent

A plan is run by **one** agent from start to finish. Split a requirement into several plans
when:

- parts need **different capabilities** (a database migration and a Svelte page)
- parts can **run at the same time** without touching the same files
- one part is large enough that a failure halfway would waste the rest

Keep it as one plan when splitting would only add hand-offs. Most requirements need one to
three build plans.

When you split, draw the plan boundaries so the files do not overlap, rather than chaining
plans one after another. The `files` rule that makes this safe is in the agent file.
