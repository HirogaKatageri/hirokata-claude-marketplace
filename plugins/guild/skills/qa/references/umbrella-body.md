# The QA requirement's body

Full document for Step 4's requirement INSERT. Every QA pass is a project with one requirement of
this title, so the body is reused as it is, with the scope line changed.

```markdown
# Product QA & E2E Regression

## Summary

The guild's independent QA discipline for this project's scope: risk-based coverage planning,
empirical testing of the running product, end-to-end regression specs, and defect findings.
Not tied to a single feature.

## User Stories

### US-1: Risk-based coverage
**As a** maintainer **I want** the highest-risk product areas covered first
**So that** a regression in something that matters is caught before release.

### US-2: Committed e2e regression
**As a** maintainer **I want** e2e specs committed to the project's test dir and run in CI
**So that** the suite keeps working without a QA pass.

## Technical Considerations

- e2e specs live in the project's real test dir and run in CI.
- Defects are `issue` rows (`source = 'qa'`) and quality areas are `coverage` rows — both on the
  board.
- The charter, missions, session logs and regression manifest live under `.guild/qa/`.

## Out of Scope

- Unit and integration tests — owned by `test-writer`, planned by the strategist.
```
