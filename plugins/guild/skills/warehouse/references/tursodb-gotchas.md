# TursoDB gotchas — read before you type SQL

**Contents**

- 1. The statement splitter tears a string literal at a line-ending `;`
- 2. `CAST(x'…' AS TEXT)` is byte-exact only for valid UTF-8
- 3. `-m list` is pipe-separated, and free text contains pipes *and* newlines
- 4. No `WITH RECURSIVE`
- 5. No FTS5 — search with `LIKE`, and escape the wildcards
- 6. Output-channel forgery: never interpolate free text into a structured format
- 7. What is safe — verified on 0.7.2
- 8. Scripts are not atomic, and `COMMIT` will commit anyway
- 9a. The SQL itself must not pass through a `%`-interpreting layer
- 9. Two engines — write to the intersection

`tursodb` 0.7.2 is at `~/.turso/tursodb` (`export PATH="$HOME/.turso:$PATH"`), run as
`tursodb -q -m list .guild/guild.db`. Each rule was reproduced against the real binary. You write
your own SQL, and nothing catches these for you.

## 1. The statement splitter tears a string literal at a line-ending `;`

| Pitfall | Do instead |
|---|---|
| A `;` ending a line ends the statement, even inside a string literal. Bodies that quote code break (a `;` mid-line is harmless) | Send all free text as `CAST(x'<hex>' AS TEXT)`: hex is one line |
| `echo` mangles backslashes and adds a newline | `printf '%s' "$v" \| xxd -p \| tr -d '\n'`, or `xxd -p < file \| tr -d '\n'` (better). No `xxd`: `LC_ALL=C od -An -v -tx1 \| LC_ALL=C tr -d ' \n'` |
| `$( )` strips every trailing newline of the value | Pipe the value straight into the encoder. Capturing the hex is fine |
| Empty string | Write `''` |
| Quoted literals | Only for validated closed alphabets: ids, enum words, agent names, capabilities, ISO dates, timestamps you made. Double any `'`. In doubt, hex |

### 1a. Errors go to STDOUT, not stderr

| Pitfall | Do instead |
|---|---|
| Parse and runtime errors print on stdout, stderr is empty, so `$( )` takes an error as a row | Always check the exit code. Never send stdout to `/dev/null` on a path that can fail |
| A write without `RETURNING` also prints nothing | Do not read silence as success |

## 2. `CAST(x'…' AS TEXT)` is byte-exact only for valid UTF-8

| Pitfall | Do instead |
|---|---|
| Invalid UTF-8 is not refused: tursodb stores U+FFFD, sqlite3 keeps the bytes, so the engines store different values | Refuse before writing: `printf '%s' "$v" \| iconv -f UTF-8 -t UTF-16BE` exits non-zero on bad input |
| `-t UTF-8` passes 4-byte values above U+10FFFF and 5-byte forms | Use `-t UTF-16BE` |
| macOS `/usr/bin/iconv` gives false errors when output goes to `/dev/null` | Send it to a regular file, or `python3 -c 'import sys; sys.stdin.buffer.read().decode("utf-8")'` |
| A value that is not UTF-8 | Say so, name the byte and offset, re-encode with `iconv -f latin1 -t utf8`. Never store it "to see" |

## 3. `-m list` is pipe-separated, and free text contains pipes *and* newlines

| Pitfall | Do instead |
|---|---|
| No header, no quoting: a `\|` in free text adds a column, a newline forges a row. Free text last with a fixed split still forges rows. `-m line` forges fields too | Never parse free text by position |
| Lists, boards, filters | Flatten in SQL: `char(10)` and `char(13)` to a space, `\|` to `!`. Lossy on purpose |
| One exact value | Select only that column |
| Structured rows | `json_object(...)`: one row, one line |
| `NULL` and `''` print the same | `quote(col)`, or a `CASE` marker |
| Zero rows print nothing, exit 0 | Select a sentinel column to tell "no row" from "empty" |

## 4. No `WITH RECURSIVE`

| Pitfall | Do instead |
|---|---|
| `WITH RECURSIVE` is a parse error | Plain CTEs work, also in views: do not ban them |
| Readiness | One hop: no direct dependency unfinished (`NOT EXISTS`). Read `v_plans_ready` and `v_plan_waits`. One definition, in a view |
| Chains | One query per hop from the caller, capped (about 20), stop on a repeat |
| A to B to A is not refused | Add dependencies only on rows that already exist. A plan waiting forever shows in `v_plans_blocked` |
| Only `done` counts as finished, there is no skipped status | Finish the plan or remove the dependency on it. A cancelled dependency still blocks |

## 5. No FTS5 — search with `LIKE`, and escape the wildcards

| Pitfall | Do instead |
|---|---|
| No FTS5. `CREATE INDEX … USING fts` is experimental and missing on the cloud engine | Search with `LIKE` |
| The user's `%` and `_` act as wildcards | In SQL, backslash first: `\` to `\\`, `%` to `\%`, `_` to `\_`, wrap in `%…%`, add `ESCAPE '\'`. Not in the shell |
| `case_sensitive_like` differs | `lower()` on both sides (ASCII only) |
| An empty query matches every row | Refuse it |

## 6. Output-channel forgery: never interpolate free text into a structured format

A value must never pose as a structural token (row, heading, field, marker, filename). Enforce it
where the value is written out.

| Output | Do instead |
|---|---|
| One line (rows, columns, frontmatter) | Flatten in SQL: CR and LF to a space. Blank-separated: every blank (space, TAB, VT, FF) to `_`. Pipe-separated: also `\|`. No empty field |
| Multi-line body | Header `@@MARK@@ <linecount> <id>`, then that many lines, read by count. Count in SQL on the same string: `length(b) - length(replace(b, char(10), '')) + 1`. Flatten the header fields too |
| Marker channel | Free text last, fixed number of splits, every earlier field flattened. Both |
| YAML frontmatter | Also escape `\` and `"` in the quoted value |
| JSON | Prefer `json_object()` |
| Filename | Never from free text: from a validated id |
| Keys (slug, capability, agent name) | Validate a closed alphabet and reject, never slugify silently |
| Bash `[A-Za-z]` checks | A collation range: set `LC_ALL=C` around it |

## 7. What is safe — verified on 0.7.2

Use only constructs listed here. Adding one means adding its row in the same change.

| Area | Verified |
|---|---|
| Tables | `STRICT` (unknown types refused, `42` into TEXT stored as text on both engines), `CHECK`, `NOT NULL`, `UNIQUE`, composite `PRIMARY KEY`, `REFERENCES` (with `foreign_keys` on), `AUTOINCREMENT`, `CREATE INDEX` (`IF NOT EXISTS`, `DESC`, composite) |
| Views | `CREATE VIEW` with no flag, a view of a view, a view with a plain CTE, `JOIN` onto a view, correlated `EXISTS`/`NOT EXISTS` against a `UNION ALL` view |
| Triggers | `BEFORE`/`AFTER`, `UPDATE OF col`, `WHEN`, `OLD.`/`NEW.`, `AFTER DELETE`, firing on `ON CONFLICT DO UPDATE`, `RAISE(ABORT, <expression>)` with `\|\|`, `CASE`, sub-select, a view read in `WHEN` and body. Two `AFTER UPDATE OF status` triggers: the one created LAST fires FIRST |
| Writes | `RETURNING`, `ON CONFLICT(k) DO UPDATE SET v = excluded.v`, `INSERT OR REPLACE`, multi-statement scripts (rows print in order) |
| Queries | Plain CTE, `NOT EXISTS`, `LEFT JOIN`, `GROUP BY`, `COUNT`, `SUM(CASE …)`, `MAX`, `UNION ALL` with one trailing `ORDER BY`, `ORDER BY CASE`, `LIMIT`, `GLOB` with a negated class (`-` last) |
| Functions | `printf('%03d', n)`, `replace` (deep nesting fine), `length`, `substr`, `trim` (also `trim(X, Y)` with `char(n)` multi-byte `Y`), `lower`, `abs`, `hex`, `instr`, `quote`, `COALESCE`, `NULLIF`, `CAST(x AS INTEGER)`, `char(n)`, `group_concat` (ids only: free text forges a field) |
| JSON | `json_object` (escapes control characters), `json_extract`, `json_valid`, `json()`, `json_patch` (a NULL value drops the key) |
| Pragmas | `journal_mode=WAL`, `table_info(t)`, `sqlite_master` |

| Pitfall | Do instead |
|---|---|
| NUL in text: stored whole, `length()` stops at it | Test with `instr(text, char(0)) = 0` |
| `json_extract` returns the JSON type | `CAST(json_extract(…) AS TEXT)` into STRICT columns |
| `json_extract` raises on bad JSON, and `WHERE json_valid(j) AND json_extract(…)` does not protect | `json_extract(CASE WHEN json_valid(j) THEN j END, path)` |
| Materialized views, generated columns, `ATTACH`, `WITHOUT ROWID`, custom types need flags the cloud engine lacks | Do not use them |

## 8. Scripts are not atomic, and `COMMIT` will commit anyway

| Pitfall | Do instead |
|---|---|
| A failing statement does not stop the script, `COMMIT` commits what landed, and there is no `-bail` | Read a non-zero exit as "an unknown part landed": read the state back |
| A bad reference half-applies | Check inside the write: `INSERT … SELECT … FROM parent WHERE parent.id = …` |
| Big scripts fail big | One logical change per run, `RETURNING` on every write |
| `foreign_keys` is per connection and off | `PRAGMA foreign_keys = ON;` first in every writing script. No bare `PRAGMA foreign_keys;` and no `busy_timeout` in a parsed script: they print a row |

## 9a. The SQL itself must not pass through a `%`-interpreting layer

| Pitfall | Do instead |
|---|---|
| A shell `printf` or `%` template eats `printf('%03d', …)` and `strftime('%Y-…')`. Exit 0, a row back, and a stored id like `PLAN-%03d` | SQL in a quoted heredoc (`<<'SQL'`). `printf` only for hex, where the format is constant |
| Nothing reports it | Read the value back |

## 9. Two engines — write to the intersection

`turso db create` gives libSQL (a SQLite fork). Local `tursodb` and `--tursodb` give TursoDB.

| Difference | TursoDB 0.7.2 (local) | libSQL / sqlite3 |
|---|---|---|
| Invalid UTF-8 through `CAST(x'…' AS TEXT)` | U+FFFD | bytes kept |
| `WITH RECURSIVE` | parse error | works |
| FTS5 | no such module | works |
| Full-text index | `USING fts`, experimental | FTS5 table |
| Stop on first error | none | `sqlite3 -bail` |
| Output | `-m list`: pipes, no header | `turso db shell`: bordered table with header |

A parser for one output shape reports "nothing found" on the other. Use only what §7 lists.
