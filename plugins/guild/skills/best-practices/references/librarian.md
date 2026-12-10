# Librarian — Best Practices

How the `librarian` agent does its job well. The agent file (`agents/librarian.md`) keeps the procedure — board reads and writes, reporting, what not to do. This page keeps the craft. The project's own conventions and the plan take precedence over anything here.

## Decide what to write

Usually one to three docs. Write what the project produced and nothing more.

| You found | Write | `kind` |
|---|---|---|
| how a part of the system now works | one doc per part | `technical` |
| rules of the domain the project now enforces | one doc per set of rules | `business` |
| a choice where a reasonable engineer could have chosen otherwise | one doc per choice | `decision` |
| an operation someone will have to perform | the steps | `runbook` |

**A decision doc needs a real alternative.** "We used the existing logger" is not a
decision. "Sessions live in Redis, not Postgres, at the cost of one more service" is. If
you cannot name the alternative and its cost, put it in the `technical` doc.

**Never invent a reason.** If the sources do not say why, write `Reason: not recorded`.
A made-up reason is worse than none, because the next reader believes it.

## Doc format

A `decision` doc uses this shape. It is the one format worth being strict about, because the
value is in the parts people skip:

```markdown
# {The decision, stated as a sentence}

## Context
{What was true that forced a choice.}

## Decision
{What we do, in one or two sentences, in the present tense.}

## Alternatives considered
- **{Option}** — {why not}

## Consequences
{What it costs, what it makes easy, what it makes hard.}

## Sources
{PROJ, REQ and PLAN ids it came from.}
```

For `technical` and `business` docs, start with what a reader needs before they can act.
State each rule once, then give examples.

## On Linear

On a Linear board the kind and the keywords of a doc are the prefix of its title, `[kind][keyword, keyword] Title`, so choose them as carefully as the `kind` column above.

- Read "the doc" as the Linear Document of the Project, and its tags as the keywords of its title. Reuse a keyword that exists before you make a new one.
- A `decision` doc cites Linear identifiers (for example `ENG-12`) under Sources, in place of the PROJ, REQ and PLAN ids.
- A link is a line in the text of the Document, so write beside it the note a reader needs.
- The call recipe is in the "On Linear" paragraph of `agents/librarian.md`.
