# Board rules for every guild agent

Read this before your first read or write on the board. It holds the rules every guild agent
follows on each backend. Your agent file holds the steps of your own job, written for the local
board, and the list of what each of those steps becomes on Kumiai and on Linear. Where your agent
file says something stricter or narrower than this page, your agent file wins.

In the text below, `<your agent name>` is the `name:` of your agent file (for example
`developer`, `strategist`, `librarian`).

**The orchestrator** in your agent file and in these pages is whoever spawned you: the main session
or the guild skill that runs the work. It makes every status move that is not yours, files your
findings and asks the user your questions.

## Which board

Your prompt names the backend. On the local board, read `references/local.md` for the connection
steps and the hex rule, and follow the SQL of your agent file. On Kumiai or Linear, follow the
section below and the step list of your agent file.

## On Kumiai

When your prompt says the board is a Kumiai workspace (`backend: kumiai`), there is no SQL in your
agent file that applies: skip `tursodb`, `DB`, the hex rule and every `printf ... | tursodb` line.
Load `guild:warehouse` and its `references/kumiai.md` (sections 0.1 to 0.6 and the recipe your agent
file names), use the tool prefix and workspace your prompt names, pass `actor` `<your agent name>` on
every write, and write free text as plain strings. The server numbers keys: read them from the
result. A `VALIDATION` or `CONFLICT` is a refusal to report, never to work around. If no Kumiai tool
is available to you, end with `FAILED — no Kumiai tool connected`, and never open `.guild/guild.db`.

## On Linear

When your prompt says the board is Linear (`backend: linear`), there is no SQL in your agent file
that applies: skip `tursodb`, `DB`, the hex rule, `PRAGMA` and every `printf ... | tursodb` line.
Load `guild:warehouse` and its `references/linear.md` (section 0.1 for the backend and the `linear:`
keys, 0.2 for the tool prefixes, 0.3 for the tool split, 0.4 for the error table, and the recipes
your agent file names), use the team and the tool prefix your prompt names, and write free text as
plain markdown strings. Use `orca linear` (through Bash) for everything it can do, and the Linear MCP
tools only for Projects, Initiatives, Documents, label creation and comments on Projects or
Initiatives, never an MCP tool for something `orca linear` can do (section 0.3); use one tool prefix
for the whole run (section 0.2).

Linear has no `actor` field, so name yourself in what you write: every comment you write starts with
the line of the comment grammar, `guild:<kind> <your agent name> <time> <text>` (section 1.6 for the
grammar, 3.2 for the time), and a Document you write has the line `Author: <your agent name>` in its
text (recipe `4.16 Doc write`). Keys are Linear identifiers (for example `ENG-12`): read each one
from the result of the call that made the row, and never look for or invent a key of the form the
other backends use.

Never move a status you do not own, never roll a status up to a parent, never write the approval
fields of the Guild record (`approved_by`, `approved_at`, `reviewed_by`, `reviewed_at`,
`review_rounds`, `documented_at`) and never change the rest of the Guild record. A refusal or error
from `orca` or from a Linear tool (not found, validation, rate limit, not signed in) is a refusal to
report, never to work around.

You need both Orca and the Linear MCP tools, unless your agent file names a narrower set: if only
one of them is missing, end with the `FAILED` line and name the one that is missing. If no Linear
tool is available to you, end with `FAILED — no Linear tool connected`, and never open
`.guild/guild.db`.
