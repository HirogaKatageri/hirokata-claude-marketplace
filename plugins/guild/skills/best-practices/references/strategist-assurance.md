# Assurance — which plans need more than their own tests

Load this in Step 2 of the strategist, after you have drawn the plans and before you write
them.

**Every builder writes its own tests as part of every plan.** So you do not write a test plan
by default. This page helps you decide two things per plan: does it also need a dedicated
test-authoring plan, and does it need extra checks in **Verify**? Say the answer in that
plan's **Notes**.

Review is not your decision. Every finished project is reviewed through six lenses,
including an audit that runs the checks your Verify sections name. Never plan review.

## The question

**Is the builder's own testing enough for this plan?**

| Answer | When | What you write |
|---|---|---|
| **builder only** | The work has ordinary behaviour, or none. | Nothing extra. The builder writes the tests. |
| **extra checks** | A command can catch a defect the tests would not: a build, a type check, a linter, a schema validation, a link check. | The commands in the plan's **Verify** section. The builder runs them before it finishes the plan. |
| **dedicated test plan** | See below. | A plan that needs `test-authoring`, depends on the plan or plans it covers, and lists each test with the acceptance criterion it covers. |

## Add a dedicated test plan when

- the work touches authentication, authorization, secrets, money, personal data or production
  data
- it ships a database migration
- other code will depend on what it builds (a shared module, an API contract)
- the requirement asks for independent tests in so many words

A separate agent writes these tests, so they are not bent to fit the code. When unsure,
add the plan: a missed defect costs more than one extra plan.

## What a test plan never needs

No plan ever needs an end-to-end or browser-driven test. Never plan one, and never name a
capability for it. Check an acceptance criterion with unit and integration tests, or with the
commands in the plan's **Verify** section.

## Writing the test plan body

```markdown
# Tests for {plan title}

## Covers
{PLAN-id of the plan, and the acceptance criteria of REQ-id under test.}

## Tests
1. {name} — checks {behaviour}. Criterion {n}.

## Verify
{The command that runs these tests, and what passing looks like.}
```

List the tests by behaviour, not by implementation. The test agent decides how to write them.
