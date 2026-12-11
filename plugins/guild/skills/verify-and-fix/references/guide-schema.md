# Guide schema and dispatch contract

The one copy of the guide format and of what each phase passes to the next. `SKILL.md`, `investigation.md` and `tdd-fix.md` point here.

## Guide Schema

The section written by Phase 0 to `CLAUDE.md` and consumed by Phase 2. Optional sections are omitted when the user skips them.

```markdown
## Error Verification Guide

### Monitoring Services
- <Name> — <URL or DSN>   (repeatable; "None" if none)

### Issue Tracker
- <Name> — <base URL>     ("None" if none)

### Frontend
- <framework> / <language>   (or "None")

### Backend
- <framework> / <language>   (or "None")

### Log File Paths        (omit section if not provided)
- <path>

### Environments          (omit section if not provided)
- staging: <url>
- production: <url>
```

## Dispatch Contract

- **To `references/investigation.md` (Phase 2/3):** inputs are (a) the parsed Guide Schema fields and (b) the error artifact string from Phase 1. Output: a findings report, then — as a separate step — a ranked solution set, then a user-selected solution (which may be an infrastructure escalation that terminates the flow).
- **To `references/tdd-fix.md` (Phase 4):** input is the user-selected non-infrastructure solution plus the error artifact and root cause. Output: a failing test, applied fix, test run result, and a final summary. The TDD reference must not be entered for infrastructure-classified solutions.
