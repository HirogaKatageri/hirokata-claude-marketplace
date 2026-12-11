# The local board

The board is the file `.guild/guild.db`, read and written with SQL through `tursodb`. There is no guild
command. The schema (`guild/schema.sql` in the guild's GitHub repository, version 14, downloaded from
`https://raw.githubusercontent.com/HirogaKatageri/hirokata-claude-marketplace/main/guild/schema.sql` as `guild:plan-goals-projects` `references/setup.md` shows) holds the rules as CHECK
constraints, triggers and views: read what is there instead of writing your own version of a rule.

## Connect

| Board | How |
|---|---|
| Local file (default) | Add `$HOME/.turso` to `PATH`, then pipe SQL to `tursodb -q -m list .guild/guild.db` |
| Cloud (`mode: cloud` in `.guild/config.yaml`) | Pipe SQL to `turso db shell` with the URL from the environment variable that `.guild/config.yaml` names (`TURSO_DATABASE_URL`) |
| Check the connection | Read `v_brief` |

## Schema version

| Board version | What to do |
|---|---|
| 14, or a new file | Applying `schema.sql` is safe and idempotent. It is how a rule change reaches a live board |
| 13 | Run the upgrade to 14 first (`guild:plan-goals-projects` Step 1). Never apply `schema.sql` to it: issues on cancelled work would stay open |
| 12 | Upgrade to 13, then to 14 (`guild:plan-goals-projects` Step 1). Never apply `schema.sql` to it: the old CHECK lists would stay |

## Seven rules that are always true

| # | Rule | Why | What to do |
|---|---|---|---|
| 1 | **Free text crosses as hex** | A `;` at the end of a line ends the statement, even inside a string literal | Write every title, body, rationale, log entry and finding as `CAST(x'<hex>' AS TEXT)`. Make the hex with `xxd -p`, newlines removed. Never `echo`, never pass the value through `$( )` (it drops trailing newlines). An empty string is `''`. Ids, status words, agent names, capabilities and timestamps you made may be plain quoted literals |
| 2 | **The SQL never passes through a `%`-interpreting layer** | Guild SQL uses `printf('%03d', …)` and `strftime('%Y-…')`. A shell `printf` that builds the statement eats the `%` and the write still succeeds with a wrong value | Put SQL in a quoted heredoc (`<<'SQL'`). Use `printf` only to make hex. Details: `tursodb-gotchas.md` §9a |
| 3 | **Foreign keys on in every writing script** | The setting is per connection and starts OFF | Start every writing script with `PRAGMA foreign_keys = ON;` |
| 4 | **Never read `-m list` output by position** | It is pipe-separated with no quoting, and free text holds pipes and newlines | Use `json_object(...)`, or select one column, or flatten the text in SQL |
| 5 | **Read the view, never re-derive the rule** | Each view (`v_brief`, `v_projects_proposed`, `v_projects_ready`, `v_plans_ready`, `v_plans_blocked`, `v_plans_stuck`, `v_open_issues`, `v_doc_current` and the rest) holds the one definition of its rule | Read the view. The one rule with no view is the agent match: `guild:guild-workflow` § 4 |
| 6 | **A failing statement does not stop the script, and `COMMIT` still commits** | There is no stop-on-error option | Keep one logical change per script, put `RETURNING` on every write, and do the parent check inside the write (`INSERT … SELECT … FROM` the parent row) |
| 7 | **Errors print on standard output** | A captured error looks like a row | Always check the exit code, and never send the failure output to `/dev/null` |

## Your name on the events

Set your name once per writing script: update `guild_state`, key `actor`, to your agent name. The
triggers write it on every event. It is a label, not an identity.

## What else to load

| Task | Load |
|---|---|
| Where a piece of information belongs, or whether a rule is enforced | `schema.md` |
| Any write or read: which table, columns and view | `queries.md` |
| Before writing SQL or the shell around it | `tursodb-gotchas.md` |
