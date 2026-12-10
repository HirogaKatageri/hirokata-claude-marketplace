"""The shared helper of the tests of `skills/warehouse/scripts/linear-recipe-check.py` (PROJ-016, REQ-163).

There are no tests in this file. The tests import it, so a case is a few lines: take the clean page,
plant one fault, run the check and look at the lines it prints.

What it gives
    load_script()      the check as a module (loaded with importlib: its file name has a hyphen).
    load_helper()      the helper script `linear_board.py` as the check loads it.
    good_text()        the clean page `fixtures/recipe-check/linear-good.md`.
    CONTEXT, TOOLS     the mocked `orca agent-context --json` answer and the mocked MCP tool list (parsed).
    FIXTURE            the foundation's sample fixture `fixtures/grammar-sample.json` (parsed).
    plant(text, old, new)        one replacement, which must match exactly once.
    insert_before(text, anchor, snippet) put a snippet before a line of the page.
    text_block(*lines)           a fenced `text` block.
    check(text, ...)   run the check on a page text, in this process: (lines, exit code).
    defects(lines), warnings(lines)  the lines of each kind.
    helper_with(**changes)       a copy of the helper namespace with some names replaced (a stub parser).

For a mutation check, set `LINEAR_TEST_RECIPE_CHECK` to a changed copy of the check (see `README.md`).

Nothing here runs `orca`, reaches the network, calls an MCP tool or writes a file. The answers of `orca`
and the tool list are the fixtures of `fixtures/recipe-check/`; they are hand-made, and their `source` note
says so. The gap a mock cannot cover: a real `orca agent-context --json` may differ in shape from the
fixture. The check was run once on the real Orca by the plan that wrote it, and the sandbox project
(PROJ-020) settles the rest.
"""
import copy
import importlib.util
import json
import os
import types

import linear_test_guard as guard

SCRIPTS = os.path.join(guard.PLUGIN, "skills", "warehouse", "scripts")
SCRIPT_PATH = os.environ.get("LINEAR_TEST_RECIPE_CHECK") or os.path.join(SCRIPTS, "linear-recipe-check.py")
HELPER_PATH = os.path.join(SCRIPTS, "linear_board.py")
FIXTURE_DIR = os.path.join(guard.FIXTURES, "recipe-check")
GOOD_PAGE = os.path.join(FIXTURE_DIR, "linear-good.md")
CONTEXT_PATH = os.path.join(FIXTURE_DIR, "agent-context.json")
TOOLS_PATH = os.path.join(FIXTURE_DIR, "mcp-tools.json")
SAMPLE_PATH = os.path.join(guard.FIXTURES, "grammar-sample.json")

_cache = {}


def _read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def load_script():
    """The check as a module. The module does no work at import."""
    if "script" not in _cache:
        spec = importlib.util.spec_from_file_location("linear_recipe_check_under_test", SCRIPT_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _cache["script"] = module
    return _cache["script"]


def load_helper():
    """The helper script, loaded by the check's own loader."""
    if "helper" not in _cache:
        _cache["helper"] = load_script().load_helper(HELPER_PATH)
    return _cache["helper"]


def helper_with(**changes):
    """A copy of the helper (a namespace) with some names replaced, for example a stub `parse_comment`."""
    names = dict(vars(load_helper()))
    names.update(changes)
    return types.SimpleNamespace(**names)


def good_text():
    with open(GOOD_PAGE, encoding="utf-8") as handle:
        return handle.read()


def context():
    return copy.deepcopy(_read_json(CONTEXT_PATH))


def tools():
    return copy.deepcopy(_read_json(TOOLS_PATH))


def fixture():
    return copy.deepcopy(_read_json(SAMPLE_PATH))


CONTEXT = context()
TOOLS = tools()
FIXTURE = fixture()


def plant(text, old, new):
    """Replace `old` with `new`. `old` must be in the page once, so a typo in a case fails loudly."""
    count = text.count(old)
    assert count == 1, "the planted text %r is in the page %d times, not once" % (old, count)
    return text.replace(old, new)


def insert_before(text, anchor, snippet):
    """Put `snippet` (and a blank line) in front of the one line `anchor`."""
    assert text.count(anchor) == 1, "the anchor %r is not in the page once" % anchor
    return text.replace(anchor, snippet + "\n\n" + anchor)


def text_block(*lines):
    return "```text\n" + "\n".join(lines) + "\n```"


def check(text, context=CONTEXT, tools=TOOLS, helper=None, fixture=FIXTURE):
    """The check on one page text, in this process: (the lines it prints, the exit code). `context` None
    is a machine without Orca."""
    return load_script().run(text, context, tools, helper or load_helper(), fixture)


def defects(lines):
    return [line for line in lines if line.startswith("defect ")]


def warnings(lines):
    return [line for line in lines if line.startswith("warning ")]


def summary(lines):
    """The last line, the counts."""
    return lines[-1]
