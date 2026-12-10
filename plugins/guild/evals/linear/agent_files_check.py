#!/usr/bin/env python3
"""The agent-file check of the guild on Linear: tool lists and the "On Linear" paragraph.

It reads the nine agent files of `plugins/guild/agents/` and the Linear page
`plugins/guild/skills/warehouse/references/linear.md`, and fails when an agent file lacks a Linear
tool it needs, grants a Linear tool it should not have, loses an old Kumiai entry, or lacks its
"On Linear" paragraph or a part of it. It makes no network call, runs no `orca` and no MCP tool,
starts no process and writes no file.

Run it from the repository root:

    python3 -I plugins/guild/evals/linear/agent_files_check.py
    python3 -I plugins/guild/evals/linear/agent_files_check.py --agent reviewer --agent librarian
    python3 -I plugins/guild/evals/linear/agent_files_check.py --show-tools librarian

`--agent NAME` (repeatable) checks only those agents, so a plan that writes one file can check just
that file. `--show-tools NAME` prints the Linear `tools` entries of one agent, ready to paste after
the old entries of its `tools:` line, and checks nothing. The output has one `PASS <agent>` or
`FAIL <agent>: <message>` line for each result. The exit code is 0 only when every checked agent
passes.

THE FIXED FORM THAT NAMES A RECIPE
----------------------------------
A step list of an "On Linear" paragraph names each recipe of `linear.md` by its heading, in this one
form, with the heading text exactly as the page writes it, without the leading `#` signs:

    (recipe `4.9 Claim, log, finish: the builder's own calls`)

Several recipes in one item are written `(recipes `4.8 Plan` and `4.9 Claim, log, finish: the
builder's own calls`)`: backticked headings joined by commas or by `and`. A part of a recipe may be
named after the heading, in double quotes: `(recipe `4.9 Claim, log, finish: the builder's own calls`,
"Resume")`. The check reads every such
reference, and fails when a heading is not a heading of `linear.md` (so a renamed recipe is found),
and when an item of the step list names none. A heading inside a code fence of the page is not a
heading.

THE SINGLE PLACE
----------------
This file is the one place that says what each agent may call (`LINEAR_TOOLS`) and the one wording
of the sentences the nine paragraphs share (the `*_SENTENCE`, `OPENING` and `LAST` constants). The
agent files copy from here, never the other way round. When a recipe of `linear.md` changes, this
table and the agent files change together. The prefixes are the ones of `linear.md` section 0.2,
written exactly as that page writes them.

The needs sentence is one sentence for most agents; the reviewer (read commands only) and the
researcher (the Linear MCP tools, and Orca only when it is handed a plan) have their own
(`NEEDS_SENTENCE_REVIEWER`, `NEEDS_SENTENCE_RESEARCHER`).

The prefix `mcp__linear__` and the Linear MCP tool names in this file were checked against the real run
of 2026-12-10 (`linear.md` sections 0.2 and 0.3); the other two prefixes were not seen and stay
unconfirmed. They must be edited here and in the nine agent files together.

Sentences are compared after every run of white space is turned into one space, so the agent files
may wrap their lines as they like.
"""

import argparse
import fnmatch
import importlib.util
import re
import sys
from pathlib import Path

# --------------------------------------------------------------------------------------------
# Paths. This file is plugins/guild/evals/linear/agent_files_check.py.
# --------------------------------------------------------------------------------------------

PLUGIN_ROOT = Path(__file__).resolve().parents[2]
AGENTS_DIR = PLUGIN_ROOT / "agents"
LINEAR_MD = PLUGIN_ROOT / "skills" / "warehouse" / "references" / "linear.md"
ROSTER_PY = PLUGIN_ROOT / "skills" / "check-in" / "scripts" / "roster.py"

# --------------------------------------------------------------------------------------------
# The three prefixes of the Linear MCP tools (linear.md 0.2), exactly as that page writes them.
# The claude.ai connector differs in case from the other two on purpose.
# --------------------------------------------------------------------------------------------

PREFIXES = (
    "mcp__plugin_guild_linear__",  # the plugin's own .mcp.json, server `linear`
    "mcp__linear__",               # a server `linear` added at project scope
    "mcp__claude_ai_Linear__",     # the claude.ai connector
)

# Every Linear MCP tool the guild knows by name: the `tools` list of
# `skills/warehouse/scripts/linear-mcp-tools.json`. The names come from linear.md 0.3. A tool of
# the server that is not listed here is not a tool of the guild, and no agent may be granted it.
KNOWN_TOOLS = (
    "save_project",
    "get_project",
    "list_projects",
    "save_initiative",
    "get_initiative",
    "list_initiatives",
    "save_comment",
    "list_comments",
    "save_status_update",
    "save_document",
    "get_document",
    "list_documents",
    "create_issue_label",
    "save_project_label",
    "list_project_labels",
    "get_user",
)

# A write on a Project or an Initiative. Only an agent whose table lists it may call it.
PROJECT_INITIATIVE_WRITES = ("save_project", "save_initiative", "save_project_label")

# A tool whose name starts with one of these writes. The reviewer may call none.
WRITE_PREFIXES = ("save_", "create_", "delete_")

# --------------------------------------------------------------------------------------------
# LINEAR_TOOLS: what each agent may call. Bare tool names, one set for each of the three prefixes.
# This table is the single place that says it. An agent gets every tool of its row for every
# prefix and nothing else: no tool outside the row, and no whole-server wildcard (a pattern that
# matches a whole Linear prefix counts: `*`, `mcp__*`, `mcp__l*`).
# --------------------------------------------------------------------------------------------

_PROJECT_READ = ("get_project", "list_projects")
_DOCUMENT_READ = ("get_document", "list_documents")
_INITIATIVE_READ = ("get_initiative", "list_initiatives")

LINEAR_TOOLS = {
    # The four builders read the Project and its Guild record (the claim recipe, 4.9). They write
    # nothing through MCP: plan sub-issues, comments and statuses go through `orca linear`.
    "developer": _PROJECT_READ,
    "developer-rust": _PROJECT_READ,
    "developer-svelte": _PROJECT_READ,
    "test-writer": _PROJECT_READ,
    # The strategist reads Projects and Documents, and may create a missing capability label,
    # which only the MCP can do (4.8). It writes no Project, no Initiative and no Document.
    "strategist": _PROJECT_READ + _DOCUMENT_READ + ("create_issue_label",),
    # The project-manager writes Projects, Initiatives and the domain-rule Documents.
    "project-manager": (
        _PROJECT_READ
        + _INITIATIVE_READ
        + _DOCUMENT_READ
        + ("save_project", "save_initiative", "save_document")
    ),
    # The reviewer only reads: Projects, Initiatives, Documents and the comments on them.
    "reviewer": _PROJECT_READ + _INITIATIVE_READ + _DOCUMENT_READ + ("list_comments",),
    # The researcher reads, and saves one research Document when asked to keep findings.
    "researcher": _PROJECT_READ + _DOCUMENT_READ + ("save_document",),
    # The librarian writes Documents and reads the Project it documents.
    "librarian": _PROJECT_READ + _DOCUMENT_READ + ("save_document",),
}

# --------------------------------------------------------------------------------------------
# KUMIAI_BASELINE: the `tools` entries every agent file had in 11.5.0 (`git show
# HEAD:plugins/guild/agents/<name>.md` at the start of PROJ-018). Every one must stay, in the
# file, whatever Linear entries are added after them.
# --------------------------------------------------------------------------------------------

_KUMIAI_ENTRIES = (
    "mcp__plugin_guild_kumiai__*",
    "mcp__kumiai__*",
    "mcp__claude_ai_kumiai__*",
)

KUMIAI_BASELINE = {
    "developer": ("Read", "Grep", "Glob", "Write", "Edit", "Bash") + _KUMIAI_ENTRIES,
    "developer-rust": ("Read", "Grep", "Glob", "Write", "Edit", "Bash", "Skill") + _KUMIAI_ENTRIES,
    "developer-svelte": ("Read", "Grep", "Glob", "Write", "Edit", "Bash", "Skill") + _KUMIAI_ENTRIES,
    "test-writer": ("Read", "Grep", "Glob", "Write", "Edit", "Bash") + _KUMIAI_ENTRIES,
    "strategist": ("Read", "Grep", "Glob", "Write", "Edit", "Bash", "Agent") + _KUMIAI_ENTRIES,
    "project-manager": ("Read", "Grep", "Glob", "Write", "Edit", "Bash", "Agent") + _KUMIAI_ENTRIES,
    "reviewer": ("Read", "Grep", "Glob", "Bash") + _KUMIAI_ENTRIES,
    "researcher": ("Read", "Grep", "Glob", "Write", "Edit", "Bash", "WebFetch", "WebSearch")
    + _KUMIAI_ENTRIES,
    "librarian": ("Read", "Grep", "Glob", "Write", "Edit", "Bash") + _KUMIAI_ENTRIES,
}

# --------------------------------------------------------------------------------------------
# The wording the nine paragraphs share. The agent plans paste these sentences. `{agent}` is the
# agent's own name. White space does not count when a sentence is looked for.
# --------------------------------------------------------------------------------------------

PARAGRAPH_START = "**On Linear.**"
TRIGGER = "backend: linear"
LINEAR_POINTER = "references/linear.md"
LIST_MARKER = "What each SQL step of this page becomes:"
KUMIAI_START = "**On Kumiai.**"

OPENING = (
    "**On Linear.** When your prompt says the board is Linear (`backend: linear`), there is no SQL "
    "on this page that applies: skip `tursodb`, `DB`, the hex rule, `PRAGMA` and every `printf ... "
    "| tursodb` line. Load `guild:warehouse` and its `references/linear.md` (section 0.1 for the "
    "backend and the `linear:` keys, 0.2 for the tool prefixes, 0.3 for the tool split, 0.4 for the "
    "error table, and the recipes named below), use the team and the tool prefix your prompt "
    "names, and write free text as plain markdown strings."
)

TOOL_SPLIT_SENTENCE = (
    "Use `orca linear` (through Bash) for everything it can do, and the Linear MCP tools only for "
    "Projects, Initiatives, Documents, label creation and comments on Projects or Initiatives, "
    "never an MCP tool for something `orca linear` can do (section 0.3); use one tool prefix for "
    "the whole run (section 0.2)."
)

KEYS_SENTENCE = (
    "Keys are Linear identifiers (for example `IMA-12`): read each one from the result of the call "
    "that made the row, and never look for or invent a key of the form the other backends use."
)

REFUSAL_SENTENCE = (
    "A refusal or error from `orca` or from a Linear tool (not found, validation, rate limit, not "
    "signed in) is a refusal to report, never to work around."
)

NEVER_MOVE_SENTENCE = (
    "Never move a status you do not own, never roll a status up to a parent, never write the "
    "approval fields of the Guild record (`approved_by`, `approved_at`, `reviewed_by`, "
    "`reviewed_at`, `review_rounds`, `documented_at`) and never change the rest of the Guild record."
)

NEEDS_SENTENCE = (
    "You need both Orca and the Linear MCP tools: if only one of them is missing, end with the "
    "`FAILED` line and name the one that is missing."
)

NEEDS_SENTENCE_REVIEWER = (
    "You need both Orca (for its read commands) and the Linear MCP read tools: if only one of them "
    "is missing, end with the `FAILED` line and name the one that is missing."
)

NEEDS_SENTENCE_RESEARCHER = (
    "You need the Linear MCP tools; you need Orca only when you are handed a plan to read with "
    "`orca linear`: if a tool you need for this job is missing, end with the `FAILED` line and name "
    "the one that is missing."
)

LAST_SENTENCE = (
    "If no Linear tool is available to you, end with `FAILED — no Linear tool connected`, and "
    "never open `.guild/guild.db`."
)

# How an agent is named in what it writes. Linear has no `actor` field (linear.md 3.2).
_ATTRIBUTION_COMMENT = (
    "Linear has no `actor` field, so name yourself in what you write: every comment you write "
    "starts with the line of the comment grammar, `guild:<kind> {agent} <time> <text>`, with "
    "`{agent}` as your agent name (section 1.6 for the grammar, 3.2 for the time)."
)

_ATTRIBUTION_DOCUMENT = (
    "Linear has no `actor` field, so name yourself in what you write: a Document you write has the "
    "line `Author: {agent}` in its text (recipe `4.16 Doc write`), and a comment you write starts "
    "with the line of the comment grammar, `guild:<kind> {agent} <time> <text>` (section 1.6 for the "
    "grammar, 3.2 for the time)."
)

_ATTRIBUTION_NONE = (
    "Linear has no `actor` field. You write nothing to Linear, so no line carries your name `{agent}`: "
    "the orchestrator names you as the finder when it files your findings."
)

ATTRIBUTION_TEMPLATES = {
    "developer": _ATTRIBUTION_COMMENT,
    "developer-rust": _ATTRIBUTION_COMMENT,
    "developer-svelte": _ATTRIBUTION_COMMENT,
    "test-writer": _ATTRIBUTION_COMMENT,
    "strategist": _ATTRIBUTION_COMMENT,
    "project-manager": _ATTRIBUTION_DOCUMENT,
    "reviewer": _ATTRIBUTION_NONE,
    "researcher": _ATTRIBUTION_DOCUMENT,
    "librarian": _ATTRIBUTION_DOCUMENT,
}

# The recipes the agent paragraphs name, by short word, with the heading text as `linear.md` writes
# it. `check_recipe_table` reads each one against the page, so a renamed recipe is found here too.
RECIPES = {
    "goal": "4.1 Goal",
    "project": "4.2 Project",
    "stop": "4.5 Stop on a wrong requirement",
    "requirement": "4.7 Requirement",
    "plan": "4.8 Plan",
    "builder": "4.9 Claim, log, finish: the builder's own calls",
    "issues": "4.11 Issues by source",
    "fix": "4.12 Fix plans, closing and reopening an issue",
    "doc-write": "4.16 Doc write",
    "doc-links": "4.17 Links between docs",
    "doc-supersede": "4.18 Supersede a doc",
    "reads": "4.22 Daily reads",
    "lost-response": "3.5 Lost response after a create",
    "failures": "3.4 Failure paths",
    "labels": "1.3 Labels and the label bootstrap",
    "record": "1.5 The Guild record",
    "comments": "1.6 The comment grammar",
    "titles": "1.7 The Document title grammar",
}

# Section numbers the shared sentences name. Each must be a heading number of `linear.md`.
SECTIONS = ("0.1", "0.2", "0.3", "0.4", "1.6", "3.2")

# The key form of the other backends. Never written in a Linear paragraph.
OTHER_BACKEND_KEY = re.compile(r"\b(?:GOAL|PROJ|REQ|PLAN|ISSUE)-\d+\b")

RECIPE_GROUP = re.compile(r"\(recipes? (`[^`]+`(?:(?:,| and|, and) `[^`]+`)*)(?:, \"[^\"]+\")?\)")
BACKTICKED = re.compile(r"`([^`]+)`")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
HEADING = re.compile(r"^(#{1,6}) (.+?)\s*$")


# --------------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------------

def _norm(text):
    """Turn every run of white space into one space, so wrapped lines compare equal."""
    return re.sub(r"\s+", " ", text).strip()


def attribution_sentence(agent):
    """The attribution sentence of one agent, with its name filled in."""
    return ATTRIBUTION_TEMPLATES[agent].format(agent=agent)


def needs_sentence(agent):
    if agent == "reviewer":
        return NEEDS_SENTENCE_REVIEWER
    if agent == "researcher":
        return NEEDS_SENTENCE_RESEARCHER
    return NEEDS_SENTENCE


def shared_sentences(agent):
    """The sentences every paragraph of this agent holds word for word, with a name for each."""
    return (
        ("opening", OPENING),
        ("tool split", TOOL_SPLIT_SENTENCE),
        ("keys", KEYS_SENTENCE),
        ("attribution", attribution_sentence(agent)),
        ("refusal", REFUSAL_SENTENCE),
        ("never-move", NEVER_MOVE_SENTENCE),
        ("needs", needs_sentence(agent)),
        ("last", LAST_SENTENCE),
    )


def linear_entries_for(agent):
    """The Linear entries of an agent's `tools` line: its table, for every prefix."""
    return [prefix + tool for prefix in PREFIXES for tool in LINEAR_TOOLS[agent]]


def _load_roster():
    """Load roster.py the way the roster itself is run, so `tools` is parsed in one way only.

    The module is read from its path. No bytecode file is written while it loads.
    """
    spec = importlib.util.spec_from_file_location("guild_roster", ROSTER_PY)
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous
    return module


_ROSTER = None


def parse_frontmatter(text):
    """The frontmatter of an agent file, parsed by `roster.py`'s own parser (None when absent)."""
    global _ROSTER
    if _ROSTER is None:
        _ROSTER = _load_roster()
    return _ROSTER.parse_frontmatter(text)


def recipe_headings(linear_md_text):
    """Every heading text of the page (without the leading `#` signs), outside code fences."""
    headings = []
    fence = None
    for line in linear_md_text.splitlines():
        m = FENCE.match(line)
        if m:
            marker = m.group(1)
            if fence is None:
                fence = marker[0], len(marker)
            elif marker[0] == fence[0] and len(marker) >= fence[1]:
                fence = None
            continue
        if fence is not None:
            continue
        h = HEADING.match(line)
        if h:
            headings.append(h.group(2))
    return headings


def recipe_references(text):
    """The headings named in the fixed recipe form in `text`, in order."""
    names = []
    for group in RECIPE_GROUP.finditer(_norm(text)):
        names.extend(BACKTICKED.findall(group.group(1)))
    return names


# --------------------------------------------------------------------------------------------
# check_tools
# --------------------------------------------------------------------------------------------

def _has_glob(entry):
    return any(char in entry for char in "*?[")


def _glob_reaches_linear(entry):
    """True when a pattern with a glob character matches a whole Linear prefix (`*`, `mcp__*`, `mcp__l*`)."""
    return _has_glob(entry) and any(fnmatch.fnmatchcase(prefix, entry) for prefix in PREFIXES)


def _is_linear_entry(entry):
    if entry.startswith("mcp__") and "linear" in entry.lower():
        return True
    return _glob_reaches_linear(entry)


def _whole_server(entry):
    if _glob_reaches_linear(entry):
        return True
    for prefix in PREFIXES:
        server = prefix[:-2]
        if entry in (server, server + "*", prefix + "*", prefix):
            return True
    return False


def _bare_name(entry):
    for prefix in PREFIXES:
        if entry.startswith(prefix):
            return prefix, entry[len(prefix):]
    return None, None


def _tools_line(text):
    m = re.search(r"^tools:[ \t]*(.*)$", text, re.M)
    return m.group(1).strip() if m else None


def check_tools(agent, text):
    """Failures of the `tools` frontmatter line of one agent file.

    `text` is the whole file (or its frontmatter): it must start with the `---` block.
    """
    failures = []
    if agent not in LINEAR_TOOLS:
        return [f"{agent}: agent is not in the LINEAR_TOOLS table (add it to the table)"]

    front = parse_frontmatter(text)
    if front is None:
        return [f"{agent}: no frontmatter found"]
    raw = _tools_line(text.split("\n---", 1)[0])
    tools = front.get("tools")
    if raw is None or not (raw.startswith("[") and raw.endswith("]")) or not isinstance(tools, list):
        return [
            f"{agent}: `tools` is not a flat one-line array that roster.py can parse "
            "(for example `tools: [\"Read\", \"Bash\"]`)"
        ]

    # 1. Every Kumiai (and other 11.5.0) entry is still there.
    for entry in KUMIAI_BASELINE[agent]:
        if entry not in tools:
            failures.append(f"{agent}: removed entry `{entry}` from tools (the 11.5.0 entry must stay)")

    # 2. Look at every Linear entry: whole-server wildcards, unknown prefixes, tools outside the row.
    allowed = set(LINEAR_TOOLS[agent])
    covered = {prefix: set() for prefix in PREFIXES}
    for entry in tools:
        if not _is_linear_entry(entry):
            continue
        if _whole_server(entry):
            failures.append(
                f"{agent}: whole-server wildcard `{entry}` grants every Linear tool "
                "(name each tool instead)"
            )
            continue
        prefix, bare = _bare_name(entry)
        if prefix is None:
            failures.append(f"{agent}: `{entry}` names a Linear server with an unknown prefix")
            continue
        if bare == "":
            continue
        if "*" in bare or "?" in bare or "[" in bare:
            matches = fnmatch.filter(KNOWN_TOOLS, bare)
        else:
            matches = [bare]
            if bare not in KNOWN_TOOLS:
                failures.append(f"{agent}: `{entry}` names `{bare}`, which is not a known Linear tool")
                continue
        if agent == "reviewer":
            if bare.startswith(WRITE_PREFIXES) or any(t.startswith(WRITE_PREFIXES) for t in matches):
                failures.append(
                    f"{agent}: `{entry}` grants a write tool (the reviewer takes no save_, create_ or "
                    "delete_ tool)"
                )
                continue
        for tool in matches:
            if tool in allowed:
                covered[prefix].add(tool)
            elif tool in PROJECT_INITIATIVE_WRITES:
                failures.append(f"{agent}: `{entry}` grants the Project or Initiative write `{tool}` that the table does not list")
            else:
                failures.append(f"{agent}: `{entry}` grants `{tool}`, which is outside the table of this agent")

    # 3. Every tool of the row is there for every prefix.
    for prefix in PREFIXES:
        for tool in LINEAR_TOOLS[agent]:
            if tool not in covered[prefix]:
                failures.append(f"{agent}: missing tool `{prefix}{tool}` in tools")
    return failures


# --------------------------------------------------------------------------------------------
# check_paragraph
# --------------------------------------------------------------------------------------------

def _paragraph_lines(lines):
    """(start, end) line indexes of the On Linear paragraph: its line, up to the next `## ` heading."""
    starts = [i for i, line in enumerate(lines) if line.startswith(PARAGRAPH_START)]
    if not starts:
        return None, None, 0
    start = starts[0]
    end = len(lines)
    for i in range(start + 1, len(lines)):
        if lines[i].startswith("## "):
            end = i
            break
    return start, end, len(starts)


def _kumiai_list_end(lines):
    """The index of the last line of the Kumiai step list, or None (and a reason)."""
    kumiai = [i for i, line in enumerate(lines) if line.startswith(KUMIAI_START)]
    if not kumiai:
        return None, "there is no `**On Kumiai.**` paragraph to follow"
    marker = [i for i in range(kumiai[0], len(lines)) if lines[i].startswith(LIST_MARKER)]
    if not marker:
        return None, "the Kumiai paragraph has no `What each SQL step of this page becomes:` list"
    last = marker[0]
    i = marker[0] + 1
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("- ") or line.startswith((" ", "\t")):
            last = i
            i += 1
            continue
        break
    return last, None


def check_paragraph(agent, text, linear_md_text):
    """Failures of the "On Linear" paragraph of one agent file, read against `linear.md`."""
    failures = []
    if agent not in LINEAR_TOOLS:
        return [f"{agent}: agent is not in the LINEAR_TOOLS table (add it to the table)"]

    lines = text.splitlines()
    start, end, count = _paragraph_lines(lines)
    if start is None:
        return [f"{agent}: On Linear paragraph missing (no line starts with `{PARAGRAPH_START}`)"]
    if count > 1:
        failures.append(f"{agent}: {count} lines start with `{PARAGRAPH_START}` (the paragraph is written once)")
    paragraph = "\n".join(lines[start:end])
    flat = _norm(paragraph)

    # Where it sits.
    if agent == "reviewer":
        rules = [i for i, line in enumerate(lines) if line.strip() == "## Rules"]
        if not rules:
            failures.append(f"{agent}: there is no `## Rules` heading to put the On Linear paragraph in or after")
        elif start < rules[0]:
            failures.append(f"{agent}: On Linear paragraph is before `## Rules` (it goes in or directly after it)")
        elif any(lines[i].startswith("## ") for i in range(rules[0] + 1, start)):
            failures.append(f"{agent}: On Linear paragraph is not in or directly after `## Rules` (another section comes between)")
    else:
        list_end, why = _kumiai_list_end(lines)
        if why:
            failures.append(f"{agent}: On Linear paragraph cannot be placed: {why}")
        elif start <= list_end:
            failures.append(f"{agent}: On Linear paragraph is before the end of the On Kumiai step list (it goes directly after it)")
        elif any(lines[i].strip() for i in range(list_end + 1, start)):
            failures.append(f"{agent}: On Linear paragraph is not directly after the On Kumiai step list (other text comes between)")

    # The words that must be there.
    for word in (TRIGGER, LINEAR_POINTER, "FAILED — no Linear tool connected", ".guild/guild.db"):
        if word not in flat:
            failures.append(f"{agent}: On Linear paragraph lacks `{word}`")
    for name, sentence in shared_sentences(agent):
        if _norm(sentence) not in flat:
            failures.append(f"{agent}: On Linear paragraph lacks the shared {name} sentence word for word")

    # It ends, before the step list, with the FAILED sentence.
    marker_at = paragraph.find(LIST_MARKER)
    if marker_at < 0:
        failures.append(f"{agent}: On Linear paragraph has no `{LIST_MARKER}` list")
        intro, steps = paragraph, ""
    else:
        intro, steps = paragraph[:marker_at], paragraph[marker_at + len(LIST_MARKER):]
    if not _norm(intro).endswith(_norm(LAST_SENTENCE)):
        failures.append(f"{agent}: the text before the step list does not end with the FAILED sentence")

    # The step list: every item names a recipe, in the fixed form.
    items = []
    for line in steps.splitlines():
        if line.startswith("- "):
            items.append(line)
        elif line.startswith((" ", "\t")) and items:
            items[-1] += " " + line.strip()
    if marker_at >= 0 and not items:
        failures.append(f"{agent}: the On Linear step list has no items")
    for item in items:
        if not recipe_references(item):
            failures.append(
                f"{agent}: a step-list item names no recipe in the form (recipe `<heading>`): "
                f"{item[:70].strip()}"
            )

    # Every recipe it names is a heading of linear.md.
    headings = set(recipe_headings(linear_md_text))
    for name in recipe_references(paragraph):
        if name not in headings:
            failures.append(f"{agent}: recipe `{name}` is not a heading of linear.md")

    # It never tells the agent to look for a key of the other backends.
    for hit in OTHER_BACKEND_KEY.finditer(paragraph):
        failures.append(f"{agent}: On Linear paragraph names a key of the other backends: `{hit.group(0)}`")
    return failures


# --------------------------------------------------------------------------------------------
# check_recipe_table and check_all
# --------------------------------------------------------------------------------------------

def check_recipe_table(linear_md_text):
    """Failures of this module's own names: every RECIPES heading and every SECTIONS number exists."""
    failures = []
    headings = recipe_headings(linear_md_text)
    for word, heading in RECIPES.items():
        if heading not in headings:
            failures.append(f"module: RECIPES[{word!r}] `{heading}` is not a heading of linear.md")
    numbers = {h.split(" ", 1)[0] for h in headings}
    for number in SECTIONS:
        if number not in numbers:
            failures.append(f"module: section {number} is not a heading number of linear.md")
    return failures


def check_agent(agent, text, linear_md_text):
    """Every failure of one agent file: its tools line, then its paragraph."""
    return check_tools(agent, text) + check_paragraph(agent, text, linear_md_text)


def check_all(agent_texts, linear_md_text):
    """Every failure of a set of agent files.

    `agent_texts` maps an agent name to the text of its file. The result is one flat list of
    messages, each starting with the agent name. An agent of the table with no text, and a text
    whose agent is not in the table, are failures.
    """
    failures = []
    for agent in LINEAR_TOOLS:
        if agent not in agent_texts:
            failures.append(f"{agent}: agent file is missing")
    for agent in sorted(agent_texts):
        failures.extend(check_agent(agent, agent_texts[agent], linear_md_text))
    return failures


# --------------------------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------------------------

def _read(path):
    return Path(path).read_text(encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check the Linear tool lists and the On Linear paragraph of the guild agent files."
    )
    parser.add_argument("--agent", action="append", default=[], metavar="NAME",
                        help="check only this agent (repeatable); default: every agent file and the table")
    parser.add_argument("--show-tools", metavar="NAME",
                        help="print the Linear tools entries of one agent and check nothing")
    parser.add_argument("--agents-dir", default=str(AGENTS_DIR), help=argparse.SUPPRESS)
    parser.add_argument("--linear-md", default=str(LINEAR_MD), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    if args.show_tools:
        if args.show_tools not in LINEAR_TOOLS:
            print(f"FAIL {args.show_tools}: agent is not in the LINEAR_TOOLS table")
            return 1
        print(", ".join(f'"{entry}"' for entry in linear_entries_for(args.show_tools)))
        return 0

    try:
        linear_md = _read(args.linear_md)
    except OSError as exc:
        print(f"FAIL linear.md: cannot read {args.linear_md}: {exc}")
        return 1

    agents_dir = Path(args.agents_dir)
    files = {p.stem: p for p in sorted(agents_dir.glob("*.md"))}
    if args.agent:
        names = list(dict.fromkeys(args.agent))
    else:
        names = sorted(set(files) | set(LINEAR_TOOLS))

    ok = True
    module_failures = check_recipe_table(linear_md)
    for message in module_failures:
        print(f"FAIL {message}")
        ok = False
    for name in names:
        if name not in files:
            print(f"FAIL {name}: agent file is missing in {agents_dir}")
            ok = False
            continue
        failures = check_agent(name, _read(files[name]), linear_md)
        if failures:
            ok = False
            for message in failures:
                print(f"FAIL {name}: {message.split(': ', 1)[1] if message.startswith(name + ': ') else message}")
        else:
            print(f"PASS {name}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
