"""The shared base of the mocked Linear tests of PROJ-020 (no test in this file).

It holds what every test of the folder `evals/linear/tests/` needs, so that no test makes its own copy:

    stub_env(...)          a temporary folder with the stub `orca` first on `PATH`, a log of every call and a
                           scenario. The object it returns runs a command (`run`), reads the log (`calls`) and
                           cleans up (`close`).
    calls(env)             the calls the stub logged, as lists of words (argv in order).
    mcp(name, scenario)    one canned answer of the Linear MCP server from `fixtures/mcp/`. A counter
                           (`MCP_OPENED`) says which files were opened, so a test can prove none was.
    fenced_blocks(path, section)
                           the fenced code blocks of a Markdown file, for one section heading (for example
                           `4.9`) or for the whole file.
    orca_calls(block) / mcp_calls(block) / fill(...)
                           the `orca linear` calls and the MCP calls of one block, and the fixed fake keys
                           that replace the placeholders of a recipe.
    assert_real_orca_not_reached(env)
                           resolve `orca` with `shutil.which` on the stub PATH and fail unless it is the stub.

Mocked only. Nothing here imports a network library, and nothing runs a real `orca`: the stub is a
Python program of `fixtures/orca` that reads local files.

Gaps a mock cannot cover (the same for every test that uses this file)
    - The shapes of the canned answers of `fixtures/orca-answers.json` and of `fixtures/mcp/` were aligned with the
      real run of 2026-12-10 for the MCP answers; the Orca answers are still guesses from `linear.md`
      (Orca had no Linear). Each file says so in `_shape_source`.
    - The MCP parameter names of `fixtures/mcp-linear-tools.json` were read from the real tool list on
      2026-12-10, except those of the tools the run did not call (`save_document` and the other Document tools, `get_user`).
    - The table of `fixtures/orca-linear-commands.json` is a capture of Orca 1.4.267. A newer Orca may differ.

A mutation check by hand: point `LINEAR_TEST_PAGE` at a scratch copy of `linear.md` (the guard of the
other tests reads the same variable), break one thing in the copy, and the right test must fail.
"""
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
from collections import namedtuple

HERE = os.path.dirname(os.path.abspath(__file__))
LINEAR_DIR = os.path.abspath(os.path.join(HERE, ".."))
if LINEAR_DIR not in sys.path:
    sys.path.insert(0, LINEAR_DIR)

import linear_test_guard as guard  # noqa: E402  (found through the path above)

PLUGIN = guard.PLUGIN
FIXTURES = os.path.join(LINEAR_DIR, "fixtures")
STUB = os.path.join(FIXTURES, "orca")
PAGE = guard.PAGE                      # linear.md, or the scratch copy named by LINEAR_TEST_PAGE
SETUP_CHECK = guard.SETUP_CHECK        # linear-setup-check.py, or the copy named by LINEAR_TEST_SCRIPT
SKILLS = os.path.join(PLUGIN, "skills")
AGENTS = os.path.join(PLUGIN, "agents")

MCP_OPENED = []                        # the canned MCP files opened so far, in order


def load_fixture(*parts):
    with open(os.path.join(FIXTURES, *parts), encoding="utf-8") as handle:
        return json.load(handle)


# ----- the stub orca -------------------------------------------------------------------------------

class StubEnv:
    """A temporary folder with the stub `orca` on `PATH`, and the environment that goes with it."""

    def __init__(self, scenario="ok", fail_first_create=False, with_stub=True, extra=None):
        self.dir = tempfile.mkdtemp(prefix="linear-stub-")
        self.bin = os.path.join(self.dir, "bin")
        os.mkdir(self.bin)
        self.log = os.path.join(self.dir, "orca-calls.jsonl")
        self.state = os.path.join(self.dir, "orca-state.json")
        self.scenario = scenario
        self.stub_path = os.path.join(self.bin, "orca")
        if with_stub:
            # A symlink would resolve the stub's own folder to fixtures/, which is what the stub wants:
            # it reads its two data files from the folder of the real file.
            os.symlink(STUB, self.stub_path)
        self.env = {
            "PATH": self.bin + os.pathsep + "/usr/bin:/bin",
            "HOME": self.dir,
            "LC_ALL": "C",
            "ORCA_STUB_LOG": self.log,
            "ORCA_STUB_STATE": self.state,
            "ORCA_STUB_SCENARIO": scenario,
        }
        if fail_first_create:
            self.env["ORCA_STUB_FAIL_FIRST_CREATE"] = "1"
        if extra:
            self.env.update(extra)

    def run(self, argv, input_text="", cwd=None, env=None):
        """Run a program (by name, so that `orca` is looked up on the stub PATH). Never inherits stdin."""
        return subprocess.run(argv, input=input_text, capture_output=True, text=True, cwd=cwd,
                              env=env if env is not None else self.env, timeout=30)

    def orca(self, *words, input_text=""):
        return self.run(["orca"] + list(words), input_text=input_text)

    def calls(self, valid_only=False):
        return calls(self, valid_only=valid_only)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


def stub_env(scenario="ok", fail_first_create=False, with_stub=True, extra=None):
    """Make a StubEnv. The caller closes it (`test.addCleanup(env.close)`)."""
    return StubEnv(scenario=scenario, fail_first_create=fail_first_create, with_stub=with_stub, extra=extra)


def log_lines(env):
    if not os.path.exists(env.log):
        return []
    with open(env.log, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def calls(env, valid_only=False):
    """The calls the stub logged, each as a list of words (argv in order, no program name)."""
    return [line["argv"] for line in log_lines(env) if line["valid"] or not valid_only]


def stub_state(env):
    if not os.path.exists(env.state):
        return {"created": [], "failed_first_create": False}
    with open(env.state, encoding="utf-8") as handle:
        return json.load(handle)


def assert_real_orca_not_reached(env):
    """Fail unless `orca`, looked up on the PATH of the stub environment, is the stub."""
    found = shutil.which("orca", path=env.env["PATH"])
    if found is None:
        raise AssertionError("orca is not on the stub PATH at all: %s" % env.env["PATH"])
    if os.path.realpath(found) != os.path.realpath(STUB):
        raise AssertionError("orca on the stub PATH is not the stub: %s" % found)
    # The stub is first on PATH: no other orca may come before it.
    first = shutil.which("orca", path=env.env["PATH"].split(os.pathsep)[0])
    if first is None or os.path.realpath(first) != os.path.realpath(STUB):
        raise AssertionError("the stub is not first on PATH: %s" % env.env["PATH"])


# ----- the canned MCP answers ----------------------------------------------------------------------

def mcp(name, scenario=None):
    """The `answer` of `fixtures/mcp/<name>.<scenario>.json` (or `<name>.json` with no scenario)."""
    file_name = "%s.%s.json" % (name, scenario) if scenario else "%s.json" % name
    path = os.path.join(FIXTURES, "mcp", file_name)
    MCP_OPENED.append(file_name)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)["answer"]


# ----- Markdown: the fenced blocks of a section -----------------------------------------------------

Block = namedtuple("Block", "lang text line heading")
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
FENCE = re.compile(r"^(\s*)(`{3,})([\w-]*)\s*$")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def scan(path):
    """Walk a Markdown file line by line. Yields (kind, line_number, line, data):

        ("heading", n, line, (level, text))    a heading outside a fenced block
        ("open", n, line, (lang, indent, ticks))   the opening line of a fenced block
        ("body", n, line, None)                a line inside a fenced block
        ("close", n, line, None)               the closing line of a fenced block
        ("text", n, line, None)                any other line

    A fence opens with three or more backticks and closes with a line of at least as many backticks, so a
    four-backtick block that holds a three-backtick example is one block (linear.md uses them)."""
    ticks = 0
    for number, line in enumerate(read(path).split("\n"), start=1):
        if ticks:
            closing = re.match(r"^\s*(`{3,})\s*$", line)
            if closing and len(closing.group(1)) >= ticks:
                ticks = 0
                yield "close", number, line, None
            else:
                yield "body", number, line, None
            continue
        fence = FENCE.match(line)
        if fence:
            ticks = len(fence.group(2))
            yield "open", number, line, (fence.group(3), len(fence.group(1)), ticks)
            continue
        found = HEADING.match(line)
        if found:
            yield "heading", number, line, (len(found.group(1)), found.group(2))
        else:
            yield "text", number, line, None


def fenced_blocks(path, section=None):
    """The fenced blocks of a Markdown file, in file order.

    `section` is the start of a heading, for example `4.9` (the heading `### 4.9 Claim, log, ...`) or the
    whole heading text. The section holds every deeper heading under it, up to the next heading of the same
    or a higher level. Headings inside a fenced block (a `#` comment of a shell block) are not headings.
    `text` is the block without the indent of its opening fence. `line` is the line of the first body line."""
    blocks = []
    wanted_level = None
    inside = section is None
    heading = ""
    current = None
    for kind, number, line, data in scan(path):
        if kind == "heading":
            level, text = data
            heading = text
            if section is not None:
                if wanted_level is not None and level <= wanted_level:
                    inside, wanted_level = False, None
                if not inside and (text == section or text.startswith(section + " ")):
                    inside, wanted_level = True, level
        elif kind == "open":
            current = {"lang": data[0], "indent": data[1], "start": number + 1, "body": []}
        elif kind == "body":
            current["body"].append(line)
        elif kind == "close":
            if inside:
                indent = current["indent"]
                text = "\n".join(item[indent:] if item[:indent].strip() == "" else item for item in current["body"])
                blocks.append(Block(current["lang"], text, current["start"], heading))
            current = None
    return blocks


def section_text(path, section):
    """The prose and code of one section (same rule as fenced_blocks), as one string."""
    lines = []
    wanted_level = None
    inside = False
    for kind, number, line, data in scan(path):
        if kind == "heading":
            level, text = data
            if inside and level <= wanted_level:
                break
            if not inside and (text == section or text.startswith(section + " ")):
                inside, wanted_level = True, level
        if inside:
            lines.append(line)
    return "\n".join(lines)


# ----- the calls of a recipe ------------------------------------------------------------------------

OrcaCall = namedtuple("OrcaCall", "argv body line")      # argv starts with `linear`
McpCall = namedtuple("McpCall", "tool params line")

HEREDOC = re.compile(r"""\s*<<-?\s*(['"]?)([A-Za-z_]+)\1\s*$""")


def orca_calls(block):
    """The `orca linear ...` calls of a `bash` block, in order. A heredoc after the call is the body."""
    found = []
    lines = block.text.split("\n")
    index = 0
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped.startswith("orca linear"):
            index += 1
            continue
        first = index
        command = stripped
        while command.endswith("\\") and index + 1 < len(lines):
            index += 1
            command = command[:-1].rstrip() + " " + lines[index].strip()
        body = None
        heredoc = HEREDOC.search(command)
        if heredoc:
            command = command[:heredoc.start()]
            end = heredoc.group(2)
            body_lines = []
            index += 1
            while index < len(lines) and lines[index].strip() != end:
                body_lines.append(lines[index].strip() if lines[index].strip() else "")
                index += 1
            body = "\n".join(body_lines)
        argv = shlex.split(command)[1:]            # drop `orca`
        found.append(OrcaCall(argv, body, block.line + first))
        index += 1
    return found


def mcp_calls(block):
    """The MCP calls of a `json` block: `tool_name {"param": ...}`. A block that is not a call gives []."""
    match = re.match(r"^([a-z_]+)\s*(\{.*\})?\s*$", block.text.strip(), re.DOTALL)
    if block.lang != "json" or not match:
        return []
    params = {}
    if match.group(2):
        params = json.loads(match.group(2))
    return [McpCall(match.group(1), params, block.line)]


# One fixed table of fake keys: an unknown placeholder is a failure (see `fill`).
FAKE = {
    "PLAN": "IMA-11", "REQ": "IMA-10", "BLOCKER": "IMA-12", "ISSUE": "IMA-13", "FIXPLAN": "IMA-14",
    "KEY": "IMA-15", "team": "IMA", "project": "guild-linear-sandbox", "title": "A fake title",
    "uuid": "00000000-0000-4000-8000-000000000001", "priority": "medium", "cursor": "cursor-1",
    "mark": "2026-12-10T00:00:00Z", "words": "export feature", "agent": "developer-svelte",
    "time": "2026-12-10T09:00:00Z", "capability-label": "capability-rust",
    "status_todo": "Todo", "status_in_progress": "In Progress", "status_done": "Done",
    "status_canceled": "Canceled", "status_project_in_review": "In Review",
    "label_kind_build": "kind-build", "label_kind_fix": "kind-fix",
    "label_review_finding": "review-finding", "label_source_review": "source-review",
    "label_severity_major": "severity-major", "label_project_proposed": "proposed",
}
PLACEHOLDER = re.compile(r"<([^<>\s]+)>")


class UnknownPlaceholder(AssertionError):
    pass


def fill(text):
    """Replace every `<name>` by its fake key. A name that the table does not hold raises UnknownPlaceholder."""
    def replace(match):
        name = match.group(1)
        if name not in FAKE:
            raise UnknownPlaceholder("no fake key for the placeholder <%s> in: %s" % (name, text))
        return FAKE[name]
    return PLACEHOLDER.sub(replace, text)


def filled_orca(call):
    """The argv of an orca call with every placeholder replaced."""
    return [fill(word) for word in call.argv]


def check_orca_shape(argv, table=None):
    """Return the problem of one `linear ...` call against the frozen table, or None. Same rules as the stub,
    written again here on purpose, so that a bug in the stub cannot hide a bad recipe call."""
    table = table or load_fixture("orca-linear-commands.json")
    by_name = {c["command"]: c for c in table["commands"]}
    command = None
    size = 0
    for width in (3, 2, 1):
        name = " ".join(argv[:width])
        if width <= len(argv) and name in by_name:
            command, size = by_name[name], width
            break
    if command is None:
        return "unknown command: orca " + " ".join(argv[:3])
    known = set(command["flags"]) | set(table["global_flags"])
    seen = {}
    positionals = []
    index = size
    while index < len(argv):
        word = argv[index]
        if word.startswith("--"):
            name = word[2:]
            if name not in known:
                return "unknown flag --%s on `orca %s`" % (name, command["command"])
            if name in seen and name not in command["repeatable_flags"]:
                return "flag --%s twice on `orca %s`" % (name, command["command"])
            seen[name] = True
            if name in command["value_flags"]:
                index += 1
                if index >= len(argv):
                    return "flag --%s has no value on `orca %s`" % (name, command["command"])
        else:
            if seen:
                return "positional %r after a flag on `orca %s`: usage is %s" % (word, command["command"],
                                                                                 command["usage"])
            positionals.append(word)
        index += 1
    if len(positionals) > len(command["positional"]):
        return "too many positional arguments on `orca %s`" % command["command"]
    if len(positionals) < len([p for p in command["positional"] if p["required"]]):
        return "missing positional argument on `orca %s`" % command["command"]
    for name in command["required_flags"]:
        if name not in seen:
            return "missing required flag --%s on `orca %s`" % (name, command["command"])
    for group in command["one_of_groups"]:
        if not any(name in seen for name in group):
            return "none of %s on `orca %s`" % (group, command["command"])
    return None
