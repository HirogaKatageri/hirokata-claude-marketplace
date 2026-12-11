# Validate on Kumiai (`backend: kumiai`)

Read this only when `.guild/config.yaml` says `backend: kumiai`. The server runs the assertions; never
open `.guild/guild.db`. The specification is `guild/expectations.md` in the guild's repository (download it as
`SKILL.md` shows when the detail is needed).

## Connect

Load `guild:warehouse`, then its `references/kumiai.md` (sections 0.1 to 0.6 and 4.23). Call `whoami`
once: `contract` must be a 4.x contract, by the version rule of 0.6. Apply it after the `whoami`
and keep **finish-as** for this run (0.6). It ignores close-as. Use one tool prefix and the workspace of `.guild/config.yaml`.

The run is read-only: the only calls are `check_invariants` and `fingerprint`.

## The calls

| Invocation | Call |
|---|---|
| `validate` | `check_invariants {"workspace": "<ws>"}` (the globals `G1` to `G11`) |
| `validate check-in` | `check_invariants {"workspace": "<ws>", "process": "check-in"}`. A process the server does not know is `VALIDATION`: report it, never guess another name. Never ask for `shift`, `qa` or `release` |
| `validate --fixture <name>` | **Not on Kumiai.** A fixture is loaded into a scratch local file, never into a workspace. Say so and stop, or run it on the local board |

## Reading the answer

- `ok` is false when any failure exists. Nothing is advisory.
- `failures` is a list of `{id, description, rows}`. Every `rows` entry is `[breach, row_id, detail]`,
  with an empty string for NULL. Print it verbatim.
- `checked` lists the ids that ran.
- `skipped` lists the ids the server cannot run, each with a reason: `G2.version`,
  `G4.bad-timestamp` and `G11.id-gap`. Report them as not checked.

A failure named `for-human-review-unsound` (G5, Kumiai 4.1 or later) is reported like any other, with
its rows and one line on what it means: the project that waits for human review is not sound (a stamp
is missing, its goal is closed, or something under it is live). The owner closes it (Mark done, Send
back or cancel), or someone repairs the goal or child that changed. The guild never writes the board
to close it. A local board has no such status.

## What Kumiai does not check

Some assertions run only on the local board. List these as **not checked on Kumiai**, never as passed:

- `cancelled-event-without-move`, `closed-event-without-move` and `wontfix-move-without-closed` (G9);
- `progress-counts-cancelled` and `cancelled-work-listed` (G5);
- the done-plan exemption of G6.

`issue-open-on-cancelled-work` (G5) is run by a server of contract 4.2.0 or later. On a 4.0.x or 4.1.x
server it is not in `checked`, so say it was not checked there.

The detail is in `guild/expectations.md`, section 1, *Two version numbers, kept apart*.

## Before and after a skill

When the user wants to know what a skill changed, take `fingerprint` before it and again after, and
compare the whole entries of every table. A table that changed when the skill says it must not is a
failure.

## Report

The reporting rules of the skill apply: name the target (the workspace), say it was read-only, print
the rows verbatim, and end a passing run with what was not checked.
