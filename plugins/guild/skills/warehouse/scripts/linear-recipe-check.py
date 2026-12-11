#!/usr/bin/env python3
"""linear-recipe-check.py: compare the recipes of `references/linear.md` with what the tools really accept.

Sections 2 to 4 of `references/linear.md` write down every call the guild makes on Linear. A recipe that
names a flag that does not exist, a tool that the owner does not allow, a comment line that the helper
script cannot read, or a status name that the foundation does not list, fails only at run time, in front of
the owner. This script finds those faults by reading the file. It reads; it never generates the file, so
deleting it changes no recipe.

Standard library only. Run it from the repository root:

    python3 -I plugins/guild/skills/warehouse/scripts/linear-recipe-check.py

Options (all optional):

    --file <path>           the page to read (default: references/linear.md next to this script). With
                            --file and no --page, this one page is read and nothing else.
    --page <path>           an extra page to read after the first one; repeat it for more pages. A path that
                            ends in `SKILL.md`, or is one of the check-in parts listed under "The extra
                            pages", is a skill page (only its Linear text is read); any other
                            page is read whole. A path is read as given, and when no such file exists, from
                            the plugin folder. A page that cannot be read is a usage error that names it.
                            With no --file and no --page the run reads `references/linear.md` and then the
                            fourteen extra pages listed under "The extra pages" below.
    --agent-context <file>  a saved answer of `orca agent-context --json`, read instead of running orca
    --mcp-tools <file>      the list of Linear MCP tool names (default: linear-mcp-tools.json next to this script)
    --fixture <file>        the comment and title sample of the foundation
                            (default: plugins/guild/evals/linear/fixtures/grammar-sample.json)
    --helper <file>         the helper script whose parsers are used (default: linear_board.py next to this script)

What it checks, in sections 2 to 4 of the page:

    orca     every fenced `bash` block holds one `orca linear <subcommand> ...` line: the subcommand is in
             `orca agent-context --json` and every flag is in the `flags` of that command (a flag repeated
             in one call, such as `--label`, only when the command allows it). A placeholder such as
             `<PLAN>` is read as a plain word. The shell around the command (a heredoc, a pipe) is ignored.
             A positional name that orca also lists among the flags (`query` of `search`, `id` of
             `issue`) is not a flag: `--query` is a defect.
    mcp      every fenced `json` block is one Linear MCP call, the tool name first and then one JSON
             object. The tool is on the list of `linear-mcp-tools.json`, and is not a tool that orca can do
             (the owner's split, `linear.md` 0.3). A comment or status tool is allowed only on a Project
             or an Initiative.
    returns  every call block is followed by a line that starts with `Returns:`.
    comments every line `guild:<kind> <agent> <time> <text>` (in a block, in a heredoc, in a JSON body or in
             inline code) is read by the comment parser of the helper script, and its kind is a kind of the
             foundation. A placeholder is read as a plain word. The sample fixture is read by the same
             parser first, so a parser that has drifted from the fixture is reported too.
    titles   every worked example Document title of 4.16 to 4.18 is read by the title parser of the
             helper script, and the kind and keywords it shows are the ones read back.
    names    every `<status_...>` and `<label_...>` placeholder is a key of the `linear:` block of
             `linear.md` 0.1, every literal status or label in a call is a name of the foundation's
             mapping, and no name is spelled two ways. Human review is the Project status
             `<status_project_in_review>` (the literal `In Review`), set in a `save_project` call as its
             `state`. It is never a label: the word `for-human-review` (any case, with a hyphen, an
             underscore or a space) inside a `labels` list or after `--label`, and the placeholder
             `<label_project_for_human_review>`, are defects of their own.
    quote    the quoting rule of `linear.md` 4 layout, item 7: an `orca linear` line holds no double
             quote, and a free-text or configurable placeholder (`<title>`, `<words>`, `<project>`,
             `<team>`, `<state>`, `<label>`, `<capability-label>`, `<status_...>`, `<label_...>`) is
             written directly inside single quotes. This part runs also when Orca is not installed.

The extra pages (the default run reads them after `linear.md`; PROJ-020, REQ-128 criterion 10):

    skills/check-in/references/board-linear.md   read whole
    the SKILL.md of check-in, shift, new-goal, brief, dashboard, validate and warehouse, and the
    parts of check-in kept in its references/ (setup.md, define-and-approve.md, execute.md,
    review.md, goals-and-wrap-up.md, cancel.md)  read only in their Linear text

The Linear text of a skill page is cut by one rule, the same for every skill:

    1. The frontmatter (the lines between the first two `---` lines) is not read.
    2. A heading whose text says `on Linear` or `backend: linear` (`## On Linear`, `### Step 2 on Linear`)
       opens a section that runs to the next heading of the same or a higher level.
    3. Outside such a section, a line that starts with `On Linear`, ``On `backend: linear` ``, or either one
       in bold (`**On Linear**`, ``**On `backend: linear`**``), also as a list item (`- **On Linear ...`), opens
       a Linear paragraph. So does a list item that starts with the backend value or the reference page in
       bold (``- **`linear`** ...``, ``- **`references/linear.md`** ...``). A list item runs to the end of that
       item (a blank line before a line that is not indented deeper, or the next item of the same level). Any other paragraph runs to the next
       heading, to a line that opens another backend (``**On `backend: local` ``, ``**On `backend: kumiai` ``
       or `**On Kumiai`), or through the line whose text says `Everything below ... is for `backend: ...``.
    4. A fenced block belongs to the text when its opening line does. Nothing else is read: the Kumiai and
       local text of a skill holds `sql` blocks and `tursodb` lines that are not Linear calls.

`board-linear.md` is a page of Linear calls only, so every line of it is read. On an extra page each part runs
with the rules of `linear.md`, with these differences (the defect line names the page and the nearest
heading: `defect <page> <heading>: <what>`):

    orca     a `bash` block with no `orca linear` line is not a call (a helper script call is a plain
             block of the page), so it is skipped; a block that holds an `orca linear` line is checked as
             on `linear.md`.
    returns  skipped: only the recipes of `linear.md` end every call with a `Returns:` line.
    titles   skipped: the worked titles of 4.16 to 4.18 are only in `linear.md`.
    the others (mcp, comments, names, quote) run with no change, and the sample fixture is read once, for
    `linear.md`.

It also warns when an `orca linear` call with flags stands in running prose instead of a fenced block, and
for each call of a tool that `linear-mcp-tools.json` lists under `owner_decision_pending` (today `get_user`,
recipe 4.20: the owner has not decided yet). A warning is not a defect and does not change the exit code, so
the real page prints 0 defects and 1 warning. It also prints the recipes that carry no call at all, so a
reader can see that no recipe was skipped silently.

The output is one line for each defect (`defect <recipe>: <what>`), the warnings, the recipes with no
call, a summary line of counts, and nothing else. A run of one page (`--file` alone) prints exactly that. A
run of more pages prints, after the lines of the first page, the defect and warning lines of each extra
page and one line `page <name>: ...` for it (the lines of its Linear text and the counts), and ends with a
line `pages: <n> read, <names>; <d> defects, <w> warnings`. It makes no network call and writes no file.

    exit 0   no defect (the orca part may have been skipped: it says so)
    exit 1   at least one defect
    exit 2   a usage error, or a file that cannot be read

If Orca is not installed, the orca part prints `skipped: orca is not installed` and passes; the other
parts still run. `orca agent-context` does not call Linear, so a machine with Orca and no Linear
connection passes too.
"""
import argparse
import importlib.util
import json
import re
import shlex
import shutil
import subprocess
import sys
from collections import namedtuple
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
DEFAULT_PAGE = HERE.parent / "references" / "linear.md"
DEFAULT_TOOLS = HERE / "linear-mcp-tools.json"
DEFAULT_FIXTURE = PLUGIN / "evals" / "linear" / "fixtures" / "grammar-sample.json"
DEFAULT_HELPER = HERE / "linear_board.py"
# The extra pages of the default run, relative to the plugin folder (see the docstring).
DEFAULT_EXTRA_PAGES = (
    "skills/check-in/references/board-linear.md",
    "skills/check-in/SKILL.md",
    "skills/check-in/references/setup.md",
    "skills/check-in/references/define-and-approve.md",
    "skills/check-in/references/execute.md",
    "skills/check-in/references/review.md",
    "skills/check-in/references/goals-and-wrap-up.md",
    "skills/check-in/references/cancel.md",
    "skills/shift/SKILL.md",
    "skills/new-goal/SKILL.md",
    "skills/brief/SKILL.md",
    "skills/dashboard/SKILL.md",
    "skills/validate/SKILL.md",
    "skills/warehouse/SKILL.md",
)
# Pages that are parts of a skill moved out of its SKILL.md: they hold local, Kumiai and Linear text side by
# side, so they are read like a skill page (only their Linear text), not whole.
SKILL_PART_PAGES = frozenset(
    "check-in/references/%s" % name
    for name in ("setup.md", "define-and-approve.md", "execute.md", "review.md", "goals-and-wrap-up.md", "cancel.md")
)

# A block: its recipe number, its language, its text, the line it starts on, and the first line after
# it that is not blank (the `Returns:` line of a call).
Block = namedtuple("Block", "recipe lang text line after")
# A line of prose outside every fence.
Prose = namedtuple("Prose", "recipe line text")

PLACEHOLDER = re.compile(r"<[^<>\n]*>")
OPEN_FENCE = re.compile(r"^(\s*)(`{3,})\s*([^`\s]*)[^`]*$")
HEADING = re.compile(r"^(#{2,4}) (\d+(?:\.\d+)?)\.?\s")
FILL_TIME = "2026-12-10T09:00:00Z"
FILL_AGENT = "orchestrator"
FILL_WORD = "word"


class Usage(Exception):
    """A usage error or an unreadable input: exit code 2."""


# ---------------------------------------------------------------------------------------------
# Reading the page
# ---------------------------------------------------------------------------------------------
def extract(text):
    """The fenced blocks and the prose lines of sections 2 to 4 of the page.

    A fence opens with three or more backticks (it may be indented, inside a list item) and closes with a
    line of at least as many. The recipe of a block is the number of the nearest heading above it: `4.9`
    for `### 4.9 ...`, and the section number for a block above the first recipe of a section."""
    lines = text.split("\n")
    blocks, prose = [], []
    recipe = None
    in_scope = False
    index = 0
    while index < len(lines):
        line = lines[index]
        heading = HEADING.match(line)
        if heading and len(heading.group(1)) == 2:
            number = heading.group(2)
            in_scope = number in ("2", "3", "4")
            recipe = number
        elif heading and in_scope and len(heading.group(1)) == 3:
            recipe = heading.group(2)
        fence = OPEN_FENCE.match(line)
        if fence and in_scope:
            indent, ticks, lang = len(fence.group(1)), len(fence.group(2)), fence.group(3)
            start = index + 1
            body = []
            index += 1
            while index < len(lines):
                closing = re.match(r"^\s*(`{%d,})\s*$" % ticks, lines[index])
                if closing:
                    break
                body.append(lines[index][indent:] if lines[index][:indent].strip() == "" else lines[index])
                index += 1
            after = index + 1
            while after < len(lines) and not lines[after].strip():
                after += 1
            following = lines[after].strip() if after < len(lines) else ""
            blocks.append(Block(recipe, lang, "\n".join(body), start, following))
        elif in_scope:
            prose.append(Prose(recipe, index + 1, line))
        index += 1
    return blocks, prose


def inline_spans(prose):
    """The inline code spans of the prose lines: (recipe, line, text)."""
    spans = []
    for item in prose:
        for found in re.finditer(r"`([^`\n]+)`", item.text):
            spans.append((item.recipe, item.line, found.group(1)))
    return spans


def recipe_headings(text):
    """The numbers of the `### 4.n` headings, in order."""
    return re.findall(r"^### (4\.\d+)\s", text, re.M)


# ---------------------------------------------------------------------------------------------
# Reading an extra page: board-linear.md whole, a skill page in its Linear text only
# ---------------------------------------------------------------------------------------------
ANY_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
LINEAR_HEADING = re.compile(r"\bon linear\b|backend: linear", re.I)
LINEAR_START = re.compile(r"^(\s*)((?:[-*]|\d+\.)\s+)?(?:\*\*)?(?:On (?:Linear\b|`backend: linear`)"
                          r"|(?<=\*\*)`linear`|(?<=\*\*)`references/linear\.md`)")
LIST_ITEM = re.compile(r"^(\s*)(?:[-*]|\d+\.)\s")
SNAKE_WORD = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)+$")
OTHER_BACKEND = re.compile(r"^\s*(?:\*\*)?On (?:Kumiai\b|`backend: (?:local|kumiai)`)")
CLOSING_SENTENCE = re.compile(r"\bEverything below\b.*\bis for `backend:")
PAGE_HEADING_LIMIT = 60


def fenced_items(lines):
    """The page as an ordered list of ("line", index) and ("fence", first index, last index, indent, lang,
    body lines). A fence opens with three or more backticks (it may be indented) and closes with a line of at
    least as many; what stands inside is never read as a heading or a start of a Linear paragraph."""
    items = []
    index = 0
    while index < len(lines):
        fence = OPEN_FENCE.match(lines[index])
        if not fence:
            items.append(("line", index))
            index += 1
            continue
        indent, ticks, lang = len(fence.group(1)), len(fence.group(2)), fence.group(3)
        first = index
        body = []
        index += 1
        while index < len(lines) and not re.match(r"^\s*(`{%d,})\s*$" % ticks, lines[index]):
            body.append(lines[index][indent:] if lines[index][:indent].strip() == "" else lines[index])
            index += 1
        items.append(("fence", first, min(index, len(lines) - 1), indent, lang, body))
        index += 1
    return items


def frontmatter_end(lines):
    """The index of the first line after the frontmatter (0 when the page has none)."""
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return index + 1
    return 0


def linear_lines(lines, items):
    """The indexes of the lines that are the Linear text of a skill page (the cut rule of the docstring)."""
    inside = set()
    region = None  # ("heading", level) | ("item", indent) | ("para", 0)
    begin = frontmatter_end(lines)

    def next_indent(after):
        for follow in range(after + 1, len(lines)):
            if lines[follow].strip():
                return len(lines[follow]) - len(lines[follow].lstrip())
        return -1

    for item in items:
        if item[0] == "fence":
            if region is not None:
                inside.update(range(item[1], item[2] + 1))
            continue
        index = item[1]
        if index < begin:
            continue
        line = lines[index]
        heading = ANY_HEADING.match(line)
        if heading:
            level = len(heading.group(1))
            if region is not None and (region[0] != "heading" or level <= region[1]):
                region = None
            if region is None and LINEAR_HEADING.search(heading.group(2)):
                region = ("heading", level)
            if region is not None:
                inside.add(index)
            continue
        if region is not None and region[0] == "para" and OTHER_BACKEND.match(line):
            region = None
        if region is not None and region[0] == "item":
            marker = LIST_ITEM.match(line)
            if marker and len(marker.group(1)) <= region[1]:
                region = None  # the next list item of the same level ends this one
        if region is None:
            start = LINEAR_START.match(line)
            if start:
                if start.group(2):
                    region = ("item", len(start.group(1)))
                else:
                    region = ("para", 0)
        if region is None:
            continue
        if region[0] == "item" and not line.strip() and next_indent(index) <= region[1]:
            region = None
            continue
        inside.add(index)
        if region[0] == "para" and CLOSING_SENTENCE.search(line):
            region = None
    return inside


def heading_name(title):
    """A heading as a short plain name for a defect line."""
    plain_title = re.sub(r"[`*_]", "", title).strip()
    if len(plain_title) > PAGE_HEADING_LIMIT:
        plain_title = plain_title[:PAGE_HEADING_LIMIT - 3].rstrip() + "..."
    return plain_title or "(top)"


def extract_page(text, label, skill):
    """The fenced blocks and the prose lines of an extra page: (blocks, prose, lines read). A page that is
    not a skill page is read whole; a skill page only in its Linear text. The recipe field of a block or a
    line is `<label> <nearest heading above it>`, so a defect line reads `defect <label> <heading>: ...`."""
    lines = text.split("\n")
    items = fenced_items(lines)
    inside = linear_lines(lines, items) if skill else None
    blocks, prose = [], []
    heading = "(top)"
    read = 0
    for item in items:
        if item[0] == "line":
            index = item[1]
            found = ANY_HEADING.match(lines[index])
            if found:
                heading = heading_name(found.group(2))
            if inside is None or index in inside:
                read += 1
                prose.append(Prose("%s %s" % (label, heading), index + 1, lines[index]))
            continue
        _kind, first, last, _indent, lang, body = item
        if inside is not None and first not in inside:
            continue
        read += last - first + 1
        after = last + 1
        while after < len(lines) and not lines[after].strip():
            after += 1
        following = lines[after].strip() if after < len(lines) else ""
        blocks.append(Block("%s %s" % (label, heading), lang, "\n".join(body), first + 1, following))
    return blocks, prose, read


# ---------------------------------------------------------------------------------------------
# Loading the other side: orca, the MCP list, the helper and the fixture
# ---------------------------------------------------------------------------------------------
def read_json_file(path, what):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Usage("cannot read %s %s: %s" % (what, path, error))


def run_orca():
    """The answer of `orca agent-context --json`, or None when Orca is not installed. It makes no
    Linear call; a failure of Orca itself is a usage error."""
    path = shutil.which("orca")
    if path is None:
        return None
    try:
        done = subprocess.run([path, "agent-context", "--json"], capture_output=True, text=True,
                              timeout=120, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        raise Usage("orca agent-context --json failed: %s" % error)
    if done.returncode != 0:
        raise Usage("orca agent-context --json exited %d" % done.returncode)
    try:
        return json.loads(done.stdout)
    except ValueError as error:
        raise Usage("orca agent-context --json did not print JSON: %s" % error)


def load_helper(path):
    """Import the helper script by its path (its name has an underscore, and `python3 -I` does not put its
    folder on the import path). The import runs nothing but the definitions."""
    spec = importlib.util.spec_from_file_location("linear_board_for_recipe_check", str(path))
    if spec is None or spec.loader is None:
        raise Usage("cannot import the helper script %s" % path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as error:  # a broken helper is reported, never a traceback
        raise Usage("cannot import the helper script %s: %s" % (path, error))
    for name in ("parse_comment", "parse_title", "COMMENT_KINDS", "DOC_KINDS", "DEFAULT_NAMES", "GUILD_PREFIX"):
        if not hasattr(module, name):
            raise Usage("the helper script %s has no %s" % (path, name))
    return module


# ---------------------------------------------------------------------------------------------
# The orca part
# ---------------------------------------------------------------------------------------------
HOLE = "PLACEHOLDER_WORD"

# The placeholders of an `orca linear` line that hold free text or a configurable name. Each one must be
# written directly inside single quotes (`'<title>'`), see linear.md 4 layout, item 7. The names
# `<status_...>` and `<label_...>` are matched by MUST_QUOTE_PATTERN.
MUST_QUOTE = frozenset({"<title>", "<words>", "<project>", "<team>", "<state>", "<label>",
                        "<capability-label>"})
MUST_QUOTE_PATTERN = re.compile(r"<(?:status|label)_[a-z_]+>")


def plain(text):
    """A text with every `<placeholder>` replaced by a plain word (the word `HOLE`, which a check of a
    name can still tell from a name that was written)."""
    return PLACEHOLDER.sub(HOLE, text)


def command_lines(block_text):
    """Split a `bash` block into the `orca linear` command lines and the other lines that are not blank, a
    comment or the body of a heredoc. A line ending in a backslash continues on the next line."""
    commands, others = [], []
    joined, pending = [], ""
    for raw in block_text.split("\n"):
        if raw.endswith("\\"):
            pending += raw[:-1] + " "
            continue
        joined.append(pending + raw)
        pending = ""
    if pending:
        joined.append(pending)
    terminator = None
    for line in joined:
        if terminator is not None:
            if line.strip() == terminator:
                terminator = None
            continue
        stripped = line.strip()
        marker = re.search(r"<<-?\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1\s*$", stripped)
        if marker:
            terminator = marker.group(2)
            stripped = stripped[:marker.start()].rstrip()
        if not stripped or stripped.startswith("#"):
            continue
        if "orca linear" in stripped:
            commands.append(stripped[stripped.index("orca linear"):])
        else:
            others.append(stripped)
    return commands, others


def tokens_of(command):
    """The words of one command, up to the first pipe, `&&`, `;` or redirect."""
    lexer = shlex.shlex(plain(command), posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    words = []
    for word in lexer:
        if word and all(ch in "();<>|&" for ch in word):
            break
        words.append(word)
    return words


def repeatable_flags(entry):
    """The flags that one call may repeat: the `repeatableFlags` of the entry, and the flags that its usage
    line writes as `[--flag <value>]...` or `--flag <value>...`."""
    found = set(entry.get("repeatableFlags") or [])
    usage = entry.get("usage") or ""
    for match in re.finditer(r"\[--([A-Za-z][A-Za-z0-9-]*)[^\]]*\]\.\.\.", usage):
        found.add(match.group(1))
    for match in re.finditer(r"--([A-Za-z][A-Za-z0-9-]*) <[^>]*>\.\.\.", usage):
        found.add(match.group(1))
    return found


def command_index(context):
    """The commands of an agent-context answer, by their path as a tuple of words."""
    index = {}
    for entry in context.get("commands", []):
        path = entry.get("path")
        if isinstance(path, list) and path:
            index[tuple(path)] = entry
    return index


def check_orca_command(recipe, command, index):
    """The defects of one `orca linear` line, and the number of flags it checked."""
    defects, checked = [], 0
    try:
        words = tokens_of(command)
    except ValueError as error:
        return ["defect %s: bash: cannot read the line (%s): %s" % (recipe, error, command)], 0
    words = words[1:]  # the word `orca`
    path = None
    for size in range(len(words), 0, -1):
        if tuple(words[:size]) in index:
            path = tuple(words[:size])
            break
    if path is None:
        guess = " ".join(words[:2]) if len(words) >= 2 else " ".join(words)
        return ["defect %s: bash: unknown subcommand `orca %s` (not in orca agent-context): %s"
                % (recipe, guess, command)], 0
    entry = index[path]
    # orca lists a positional name (`query`, `id`) among the flags too; it is a plain word, not `--query`.
    flags = set(entry.get("flags") or []) - set(entry.get("positionalArgs") or [])
    repeat = repeatable_flags(entry)
    seen = set()
    for word in words[len(path):]:
        if not word.startswith("--") or word == "--":
            continue
        name = word[2:].split("=", 1)[0]
        checked += 1
        if name not in flags:
            defects.append("defect %s: bash: `orca %s` has no flag --%s: %s"
                           % (recipe, " ".join(path), name, command))
        elif name in seen and name not in repeat:
            defects.append("defect %s: bash: `orca %s` takes --%s only once: %s"
                           % (recipe, " ".join(path), name, command))
        seen.add(name)
    return defects, checked


def must_quote(placeholder):
    """True when the placeholder holds free text or a configurable name, so it needs single quotes."""
    return placeholder in MUST_QUOTE or MUST_QUOTE_PATTERN.fullmatch(placeholder) is not None


def check_quote(recipe, command):
    """The quoting defects of one `orca linear` line (linear.md 4 layout, item 7). A double quote is one
    defect for the line; a placeholder that must be quoted and is not directly inside single quotes is one
    defect each. A placeholder inside double quotes is covered by the double-quote defect."""
    defects = []
    if '"' in command:
        defects.append("defect %s: quote: a double-quoted value in an orca call, use single quotes "
                       "(linear.md 4 layout): %s" % (recipe, command))
    for found in PLACEHOLDER.finditer(command):
        word = found.group(0)
        if not must_quote(word):
            continue
        before = command[found.start() - 1:found.start()]
        after = command[found.end():found.end() + 1]
        if before == "'" and after == "'":
            continue
        if before == '"' and after == '"':
            continue
        defects.append("defect %s: quote: %s must be in single quotes: %s" % (recipe, word, command))
    return defects


def check_quotes(blocks):
    """The quoting defects of every `bash` block. It needs no agent-context, so it runs when Orca is not
    installed too."""
    defects = []
    for block in blocks:
        if block.lang == "bash":
            for command in command_lines(block.text)[0]:
                defects.extend(check_quote(block.recipe, command))
    return defects


def check_orca(blocks, context, strict=True):
    """Every `bash` block against agent-context: (defects, commands checked, flags checked). Another
    language that holds an `orca linear` line at the start of a line is a defect too: a call is a bash block.
    `strict` is False on an extra page: a `bash` block with no `orca linear` text is not a call there (it is
    a call of the helper script, say), so it is skipped."""
    index = command_index(context)
    defects, commands_checked, flags_checked = [], 0, 0
    for block in blocks:
        if block.lang == "bash" and not strict and "orca linear" not in block.text:
            continue
        if block.lang == "bash":
            commands, others = command_lines(block.text)
            if not commands:
                defects.append("defect %s: bash: the block (line %d) holds no `orca linear` command"
                               % (block.recipe, block.line))
            if len(commands) > 1:
                defects.append("defect %s: bash: the block (line %d) holds %d commands, the layout allows one"
                               % (block.recipe, block.line, len(commands)))
            for other in others:
                defects.append("defect %s: bash: the block (line %d) holds a line that is not an orca call: %s"
                               % (block.recipe, block.line, other))
            for command in commands:
                found, flags = check_orca_command(block.recipe, command, index)
                commands_checked += 1
                flags_checked += flags
                defects.extend(found)
                defects.extend(check_quote(block.recipe, command))
        elif block.lang != "json":
            for line in block.text.split("\n"):
                if re.match(r"^\s*orca linear\b", line):
                    defects.append("defect %s: layout: a call is written in a `%s` block (line %d), "
                                   "a call is a `bash` block: %s"
                                   % (block.recipe, block.lang or "plain", block.line, line.strip()))
    return defects, commands_checked, flags_checked


# ---------------------------------------------------------------------------------------------
# The MCP part
# ---------------------------------------------------------------------------------------------
def split_call(text):
    """A json block is a tool name and then one JSON object: (name, arguments, error)."""
    match = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(.*)$", text, re.S)
    if not match:
        return None, None, "the block does not start with a tool name"
    rest = match.group(2).strip()
    if not rest:
        return match.group(1), {}, None
    try:
        arguments = json.loads(rest)
    except ValueError as error:
        return match.group(1), None, "the arguments are not one JSON object (%s)" % error
    if not isinstance(arguments, dict):
        return match.group(1), None, "the arguments are not one JSON object"
    return match.group(1), arguments, None


def check_mcp(blocks, tools):
    """Every `json` block against the list of tools: (defects, calls checked, warnings). A tool named in
    `owner_decision_pending` is on the list but waits for an owner decision: it is a warning for each call,
    not a defect."""
    allowed = set(tools.get("tools") or [])
    orca_does = set(tools.get("orca_can_do") or [])
    only_for = tools.get("project_or_initiative_only") or {}
    pending = tools.get("owner_decision_pending") or {}
    defects, warnings, checked = [], [], 0
    for block in blocks:
        if block.lang != "json":
            continue
        checked += 1
        name, arguments, error = split_call(block.text)
        if error:
            defects.append("defect %s: json: line %d: %s" % (block.recipe, block.line, error))
            continue
        if name in orca_does:
            defects.append("defect %s: json: `%s` is a tool that `orca linear` does (linear.md 0.3), "
                           "use the orca command (line %d)" % (block.recipe, name, block.line))
        elif name not in allowed:
            defects.append("defect %s: json: `%s` is not on the list of Linear MCP tools "
                           "(linear-mcp-tools.json, read %s) (line %d)"
                           % (block.recipe, name, tools.get("read_on", "?"), block.line))
        elif name in only_for:
            keys = only_for[name]
            if not any(key in arguments for key in keys):
                defects.append("defect %s: json: `%s` is allowed only on a Project or an Initiative: "
                               "it needs one of %s (line %d)" % (block.recipe, name, ", ".join(keys), block.line))
            if "issueId" in arguments:
                defects.append("defect %s: json: `%s` on an issue is an `orca linear` job (line %d)"
                               % (block.recipe, name, block.line))
        if name in pending and name in allowed and name not in orca_does:
            warnings.append("warning %s: json: `%s` waits for an owner decision (linear-mcp-tools.json): %s "
                            "(line %d)" % (block.recipe, name, pending[name], block.line))
    return defects, checked, warnings


def check_returns(blocks):
    """Every call block (`bash` or `json`) is followed by a line that starts with `Returns:`."""
    defects = []
    for block in blocks:
        if block.lang in ("bash", "json") and not block.after.startswith("Returns:"):
            defects.append("defect %s: layout: the %s block at line %d has no `Returns:` line after it"
                           % (block.recipe, block.lang, block.line))
    return defects


# ---------------------------------------------------------------------------------------------
# The comment part
# ---------------------------------------------------------------------------------------------
def json_strings(value):
    """Every string inside a JSON value."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from json_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from json_strings(item)


def comment_candidates(blocks, prose, prefix):
    """The comment lines in sections 2 to 4: (recipe, where, line). They are lines of a block or a heredoc,
    the first line of every string of a JSON call, and inline code."""
    found, seen = [], set()

    def add(recipe, where, line):
        line = line.strip()
        if line.startswith(prefix) and (recipe, line) not in seen:
            seen.add((recipe, line))
            found.append((recipe, where, line))

    for block in blocks:
        if block.lang == "json":
            _name, arguments, _error = split_call(block.text)
            for string in json_strings(arguments or {}):
                add(block.recipe, "line %d" % block.line, string.split("\n", 1)[0])
        else:
            for offset, line in enumerate(block.text.split("\n")):
                add(block.recipe, "line %d" % (block.line + offset), line)
    for recipe, line, span in inline_spans(prose):
        add(recipe, "line %d" % line, span)
    return found


def fill(line):
    """A comment template read with each placeholder filled by a plain word: the agent, the time, the rest."""
    parts = line.split(None, 3)
    out = []
    for position, part in enumerate(parts):
        if position == 1 and PLACEHOLDER.fullmatch(part):
            out.append(FILL_AGENT)
        elif position == 2 and PLACEHOLDER.fullmatch(part):
            out.append(FILL_TIME)
        else:
            out.append(PLACEHOLDER.sub(FILL_WORD, part))
    return " ".join(out)


def guild_words(helper):
    """The guild status words, from the helper's own reading tables."""
    words = {"proposed", "approved", "draft"}  # `for-human-review` comes from PROJECT_STATUS (In Review)
    for table in ("PROJECT_STATUS", "WORK_STATUS", "ISSUE_STATUS", "GOAL_STATUS"):
        words.update(getattr(helper, table, {}).values())
    return words


def check_fixture(helper, fixture):
    """The sample fixture read by the helper's comment parser: a parser that no longer agrees with the
    fixture is a defect before any recipe is read."""
    defects = []
    for sample in fixture.get("comments", []):
        parsed = helper.parse_comment({"id": sample.get("id"), "created_at": sample.get("createdAt"),
                                       "body": sample.get("body")})
        expect = sample.get("expect") or {}
        got = None
        if parsed is not None and hasattr(parsed, "kind"):
            got = {"kind": parsed.kind, "agent": parsed.agent, "time": parsed.time, "text": parsed.text}
        if got != expect:
            defects.append("defect fixture: the helper parser reads `%s` as %s, the fixture says %s"
                           % ((sample.get("body") or "").split("\n", 1)[0], got, expect))
    return defects


def check_comments(blocks, prose, helper, fixture, with_fixture=True):
    """Every comment line against the helper's comment parser and the foundation's kinds: (defects, lines).
    The sample fixture is read once, by the run of `linear.md`: `with_fixture` is False on an extra page."""
    prefix = helper.GUILD_PREFIX
    kinds = set(helper.COMMENT_KINDS)
    fixture_kinds = {item.get("expect", {}).get("kind") for item in fixture.get("comments", [])}
    words = guild_words(helper)
    defects = check_fixture(helper, fixture) if with_fixture else []
    checked = 0
    for recipe, where, line in comment_candidates(blocks, prose, prefix):
        tokens = line.split(None, 3)
        if len(tokens) < 3 or tokens[0].startswith(prefix + "<"):
            continue  # a mention of the kind or of the grammar, not a comment line
        checked += 1
        kind = tokens[0][len(prefix):]
        if kind not in kinds or (fixture_kinds and kind not in fixture_kinds):
            defects.append("defect %s: comment: the kind `%s` is not a kind of linear.md 1.6 (%s): %s"
                           % (recipe, kind, where, line))
            continue
        parsed = helper.parse_comment({"id": "c", "created_at": "2026-12-10T09:00:00Z", "body": fill(line)})
        if parsed is None or not hasattr(parsed, "kind"):
            defects.append("defect %s: comment: the helper parser refuses the line (%s): %s"
                           % (recipe, where, line))
            continue
        if parsed.kind != kind:
            defects.append("defect %s: comment: the helper parser reads kind `%s`, not `%s` (%s): %s"
                           % (recipe, parsed.kind, kind, where, line))
        text = tokens[3] if len(tokens) > 3 else ""
        if kind == "move":
            move = re.match(r"^(\S+) -> (\S+)(?: (.+))?$", text)
            if not move:
                defects.append("defect %s: comment: a move reads `<from> -> <to>` (%s): %s" % (recipe, where, line))
            else:
                for word in move.group(1, 2):
                    if not PLACEHOLDER.fullmatch(word) and word not in words:
                        defects.append("defect %s: comment: `%s` is not a guild status word (%s): %s"
                                       % (recipe, word, where, line))
        if kind == "reopened" and text and not PLACEHOLDER.search(text) and text.split()[0] not in words:
            defects.append("defect %s: comment: `%s` is not a guild status word (%s): %s"
                           % (recipe, text.split()[0], where, line))
    return defects, checked


# ---------------------------------------------------------------------------------------------
# The title part
# ---------------------------------------------------------------------------------------------
def foundation_title_pattern(page_text):
    """The expression of the `regex` block of linear.md 1.7."""
    start = page_text.find("### 1.7")
    match = re.search(r"```regex\n(.*?)\n```", page_text[start:], re.S) if start >= 0 else None
    return match.group(1).strip() if match else None


def title_candidates(blocks, prose):
    """The worked example titles of 4.16 to 4.18: a line that begins with `[word][`. The template
    `[kind][keyword, keyword] Title` is not an example."""
    found, seen = [], set()
    pattern = re.compile(r"^\[[A-Za-z]+\]\[")

    def add(recipe, where, line):
        line = line.strip()
        if (recipe in ("4.16", "4.17", "4.18") and pattern.match(line) and not line.startswith("[kind][")
                and (recipe, line) not in seen):
            seen.add((recipe, line))
            found.append((recipe, where, line))

    for block in blocks:
        if block.lang == "text":
            for offset, line in enumerate(block.text.split("\n")):
                add(block.recipe, "line %d" % (block.line + offset), line)
    for recipe, line, span in inline_spans(prose):
        add(recipe, "line %d" % line, span)
    return found


def check_titles(blocks, prose, helper, page_text):
    """Every worked title against the helper's title parser: (defects, titles)."""
    defects, checked = [], 0
    mine = foundation_title_pattern(page_text)
    if mine is not None and mine != helper.TITLE_PATTERN.pattern:
        defects.append("defect 1.7: the expression of linear.md 1.7 and the helper's TITLE_PATTERN differ")
    for recipe, where, line in title_candidates(blocks, prose):
        title = PLACEHOLDER.sub(FILL_WORD, line)
        checked += 1
        parsed = helper.parse_title(title)
        if not parsed["ok"]:
            defects.append("defect %s: title: the helper parser refuses the title (%s): %s" % (recipe, where, line))
            continue
        shown = "[%s][%s] %s" % (parsed["kind"], ", ".join(parsed["keywords"]), parsed["title"])
        if shown != title:
            defects.append("defect %s: title: the helper reads the title as %s (%s): %s"
                           % (recipe, shown, where, line))
    return defects, checked


# ---------------------------------------------------------------------------------------------
# The names part
# ---------------------------------------------------------------------------------------------
def normal(name):
    """A name without case, spaces, hyphens and doubled `l` (so `Cancelled` meets `Canceled`)."""
    return re.sub(r"ll", "l", re.sub(r"[^a-z0-9]", "", name.lower()))


def known_names(helper):
    """The names of the foundation's mapping: (team statuses, project and initiative statuses, labels, keys)."""
    names = helper.DEFAULT_NAMES
    in_review = names["status_project_in_review"]
    # The Project status of human review is not a team status: `orca linear status set --to` never takes it.
    team = {names[key] for key in names if key.startswith("status_") and key != "status_project_in_review"}
    wider = set(team) | {in_review}
    for table in ("PROJECT_STATUS", "GOAL_STATUS"):
        for key in getattr(helper, table, {}):
            wider.add(key[0] if isinstance(key, tuple) else key)
    labels = {value for key, value in names.items() if key.startswith("label_") and key != "label_capability_prefix"}
    return team, wider, labels, set(names)


def is_review_label(name):
    """`for-human-review` in any case and any spelling of its separators: the old label of human review."""
    return normal(name) == "forhumanreview"


def check_names(blocks, prose, helper, phrases_ok=False):
    """The status and label names of sections 2 to 4: (defects, names checked). On an extra page
    (`phrases_ok`) an inline span that is a phrase (it holds a space or an arrow, as in `-> in-progress`) or a
    lowercase key with an underscore (`in_review`, the key of a setup message) is not read as a spelling of a
    status name; `In_Review` is still one."""
    team, wider, labels, keys = known_names(helper)
    prefix = helper.DEFAULT_NAMES["label_capability_prefix"]
    guild = guild_words(helper)
    everything = wider | labels | keys | guild
    defects, checked = [], 0
    used = []  # (recipe, where, kind, name)

    for item in prose:
        for key in re.findall(r"<((?:status|label)_[a-z_]+)>", item.text):
            used.append((item.recipe, "line %d" % item.line, "placeholder", key))
    for block in blocks:
        for key in re.findall(r"<((?:status|label)_[a-z_]+)>", block.text):
            used.append((block.recipe, "line %d" % block.line, "placeholder", key))
        if block.lang == "bash":
            commands, _others = command_lines(block.text)
            for command in commands:
                try:
                    words = tokens_of(command)
                except ValueError:
                    continue
                for flag, value in zip(words, words[1:]):
                    if flag in ("--to", "--state"):
                        used.append((block.recipe, "line %d" % block.line, "team status", value))
                    elif flag == "--label":
                        used.append((block.recipe, "line %d" % block.line, "label", value))
        elif block.lang == "json":
            _name, arguments, _error = split_call(block.text)
            for key, value in (arguments or {}).items():
                if key in ("state", "status") and isinstance(value, str):
                    used.append((block.recipe, "line %d" % block.line, "status", value))
                if key == "labels" and isinstance(value, list):
                    for label in value:
                        if isinstance(label, str):
                            used.append((block.recipe, "line %d" % block.line, "label", label))

    for recipe, where, kind, name in used:
        if PLACEHOLDER.search(name) or HOLE in name:
            continue
        checked += 1
        if kind == "placeholder":
            if name == "label_project_for_human_review":
                defects.append("defect %s: name: `<%s>` is the old label of human review; human review is the "
                               "Project status `<status_project_in_review>`, never a label (%s)"
                               % (recipe, name, where))
            elif name not in keys:
                defects.append("defect %s: name: `<%s>` is not a key of the linear: block of linear.md 0.1 (%s)"
                               % (recipe, name, where))
        elif kind == "team status":
            if name in team:
                defects.append("defect %s: name: the default status word `%s` is written, use the key "
                               "of 0.1 (%s)" % (recipe, name, where))
            else:
                defects.append("defect %s: name: `%s` is not a status of the foundation's mapping (%s)"
                               % (recipe, name, where))
        elif kind == "status":
            if name not in wider:
                defects.append("defect %s: name: `%s` is not a status of the foundation's mapping (%s)"
                               % (recipe, name, where))
        elif kind == "label":
            if is_review_label(name):
                defects.append("defect %s: name: `%s` is the old label of human review; human review is the "
                               "Project status `<status_project_in_review>`, never a label (%s)"
                               % (recipe, name, where))
            elif name not in labels and not name.startswith(prefix):
                defects.append("defect %s: name: `%s` is not a label of the foundation's list (%s)"
                               % (recipe, name, where))

    known = {normal(name): name for name in (wider | labels | keys)}
    for recipe, line, span in inline_spans(prose):
        word = span.strip()
        if word in everything or word.startswith(prefix) or PLACEHOLDER.search(word):
            continue
        if phrases_ok and (re.search(r"[\s>]", word) or SNAKE_WORD.match(word)):
            continue
        match = known.get(normal(word))
        if match is not None and len(word) > 2:
            checked += 1
            defects.append("defect %s: name: `%s` is another spelling of `%s` (line %d)" % (recipe, word, match, line))
    return defects, checked


# ---------------------------------------------------------------------------------------------
# Warnings and the list of recipes with no call
# ---------------------------------------------------------------------------------------------
def inline_call_warnings(prose):
    """A call with flags or placeholders that stands in running prose, outside every fence."""
    warnings = []
    for recipe, line, span in inline_spans(prose):
        if re.match(r"^orca linear\b", span) and (" --" in span or PLACEHOLDER.search(span)):
            warnings.append("warning %s: an `orca linear` call stands in prose, outside a fenced block "
                            "(line %d): %s" % (recipe, line, span))
    return warnings


def recipes_without_call(headings, blocks):
    """The recipes of section 4 with no `bash` or `json` block."""
    with_call = {block.recipe for block in blocks if block.lang in ("bash", "json")}
    return [number for number in headings if number not in with_call]


# ---------------------------------------------------------------------------------------------
# The run
# ---------------------------------------------------------------------------------------------
def run(page_text, context, tools, helper, fixture):
    """Every check on one page. `context` is None when Orca is not installed. Returns the lines to print
    and the exit code."""
    blocks, prose = extract(page_text)
    defects, warnings, notes = [], [], []
    commands = flags = 0
    if context is None:
        notes.append("skipped: orca is not installed")
        found, commands, flags = check_orca([block for block in blocks if block.lang != "bash"], {"commands": []})
        defects.extend(found)
        defects.extend(check_quotes(blocks))
    else:
        found, commands, flags = check_orca(blocks, context)
        defects.extend(found)
    found, calls, pending = check_mcp(blocks, tools)
    defects.extend(found)
    warnings.extend(pending)
    defects.extend(check_returns(blocks))
    found, lines = check_comments(blocks, prose, helper, fixture)
    defects.extend(found)
    found, titles = check_titles(blocks, prose, helper, page_text)
    defects.extend(found)
    found, names = check_names(blocks, prose, helper)
    defects.extend(found)
    warnings.extend(inline_call_warnings(prose))
    headings = recipe_headings(page_text)
    quiet = recipes_without_call(headings, blocks)
    output = list(defects) + warnings + notes
    output.append("recipes with no call: %s" % (", ".join(quiet) if quiet else "none"))
    output.append("checked: %d orca commands, %d flags, %d MCP calls, %d comment lines, %d titles, %d names; "
                  "%d defects, %d warnings"
                  % (commands, flags, calls, lines, titles, names, len(defects), len(warnings)))
    return output, (1 if defects else 0)


def run_page(text, label, skill, context, tools, helper, fixture):
    """The checks on one extra page (see the docstring): (defect lines, warning lines, the `page` line, the
    count of defects, the count of warnings). The parts that only make sense for `linear.md` are skipped."""
    blocks, prose, read = extract_page(text, label, skill)
    defects, warnings = [], []
    commands = flags = 0
    if context is None:
        found, commands, flags = check_orca([block for block in blocks if block.lang != "bash"],
                                            {"commands": []}, strict=False)
        defects.extend(found)
        defects.extend(check_quotes(blocks))
        note = "; orca part skipped: orca is not installed"
    else:
        found, commands, flags = check_orca(blocks, context, strict=False)
        defects.extend(found)
        note = ""
    found, calls, pending = check_mcp(blocks, tools)
    defects.extend(found)
    warnings.extend(pending)
    found, lines_checked = check_comments(blocks, prose, helper, fixture, with_fixture=False)
    defects.extend(found)
    found, names = check_names(blocks, prose, helper, phrases_ok=True)
    defects.extend(found)
    warnings.extend(inline_call_warnings(prose))
    page = ("page %s: %d lines of %s read; checked %d orca commands, %d flags, %d MCP calls, %d comment lines, "
            "%d names; %d defects, %d warnings%s"
            % (label, read, "Linear text" if skill else "the page", commands, flags, calls, lines_checked,
               names, len(defects), len(warnings), note))
    return defects, warnings, page, len(defects), len(warnings)


def page_label(path):
    """The name of an extra page in a defect line: `check-in/SKILL.md`, `check-in/references/board-linear.md`
    (the path under `skills/`), or the file name when the page is elsewhere."""
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(PLUGIN / "skills").as_posix()
    except ValueError:
        if resolved.name == "SKILL.md":
            return "%s/SKILL.md" % resolved.parent.name
        return resolved.name


def find_page(value):
    """A `--page` value as a file: the path as given, else the path under the plugin folder, else a usage
    error that names the page."""
    for candidate in (Path(value), PLUGIN / value):
        if candidate.is_file():
            return candidate
    raise Usage("cannot read the page %s: no such file (also looked in %s)" % (value, PLUGIN))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="linear-recipe-check.py", description=__doc__.split("\n", 1)[0])
    parser.add_argument("--file", default=None)
    parser.add_argument("--page", action="append", default=None)
    parser.add_argument("--agent-context", default=None)
    parser.add_argument("--mcp-tools", default=str(DEFAULT_TOOLS))
    parser.add_argument("--fixture", default=str(DEFAULT_FIXTURE))
    parser.add_argument("--helper", default=str(DEFAULT_HELPER))
    try:
        args = parser.parse_args(argv)
    except SystemExit as stop:
        return 2 if stop.code not in (0, None) else 0
    # `--file` alone reads that one page. Otherwise the first page is linear.md (or the --file page), and
    # the extra pages are the --page values, or the default list.
    if args.page is not None:
        extras = list(args.page)
    elif args.file is not None:
        extras = []
    else:
        extras = list(DEFAULT_EXTRA_PAGES)
    try:
        first = args.file if args.file is not None else str(DEFAULT_PAGE)
        try:
            page_text = Path(first).read_text(encoding="utf-8")
        except OSError as error:
            raise Usage("cannot read the page %s: %s" % (first, error))
        extra_pages = []
        for value in extras:
            path = find_page(value)
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as error:
                raise Usage("cannot read the page %s: %s" % (value, error))
            label = page_label(path)
            extra_pages.append((label, path.name == "SKILL.md" or label in SKILL_PART_PAGES, text))
        context = read_json_file(args.agent_context, "the agent-context answer") if args.agent_context else run_orca()
        tools = read_json_file(args.mcp_tools, "the MCP tool list")
        fixture = read_json_file(args.fixture, "the sample fixture")
        helper = load_helper(args.helper)
    except Usage as error:
        print("linear-recipe-check.py: %s" % error, file=sys.stderr)
        return 2
    lines, code = run(page_text, context, tools, helper, fixture)
    if extra_pages:
        total_defects = sum(1 for line in lines if line.startswith("defect "))
        total_warnings = sum(1 for line in lines if line.startswith("warning "))
        names = [Path(first).name]
        for label, skill, text in extra_pages:
            found, warned, page, nd, nw = run_page(text, label, skill, context, tools, helper, fixture)
            lines.extend(found + warned + [page])
            total_defects += nd
            total_warnings += nw
            names.append(label)
        lines.append("pages: %d read, %s; %d defects, %d warnings"
                     % (len(names), ", ".join(names), total_defects, total_warnings))
        code = 1 if total_defects else 0
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.exit(main())
