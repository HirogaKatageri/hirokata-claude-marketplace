# Test Writer — Best Practices

How the `test-writer` agent does its job well. The agent file (`agents/test-writer.md`) keeps the procedure — board reads and writes, reporting, what not to do. This page keeps the craft. The project's own conventions and the plan take precedence over anything here.

General rules for unit and integration tests (isolation, test doubles, speed, determinism, the finish checklist) are in `testing.md` in this directory; read it too. Where this page and `testing.md` differ, `testing.md` governs the general rules and the test plan governs the project's conventions.

**Scope.** `testing.md` section 5 (suite speed: global setup, per-worker databases, reset strategy) is infrastructure work, which is outside a test-writer's remit; if it applies, log it as a follow-up. Shared doubles and builders are created only where the project already has a pattern for them or the plan says to, as the `Do not` list in `agents/test-writer.md` requires.

## Write the Tests

Follow the cases the plan lists. Each test has three parts:

```
Arrange — set up inputs and dependencies
Act     — call the unit, or drive the seam
Assert  — check the outcome
```

- **Unit tests** replace what you do not own or cannot control (network, clock, randomness, third-party SDKs, the file system when it is not the subject), never the unit itself. Where a cheap real dependency exists, such as an in-process database, prefer it over a mock; the full rule is "Test doubles: where the boundary goes" in `testing.md`.
- **Integration tests** use the real seam the plan names (route to handler to store, service to service). Replace only at the edge the plan says.
- **Match the project's conventions.** With none, use names that say what is checked: `it('rejects sign-up with an invalid email')`.
- **Do not test** private details, framework internals, getters with no logic, or third-party code.
