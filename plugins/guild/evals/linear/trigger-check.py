#!/usr/bin/env python3
"""Static check of the trigger cases under evals/triggers/. It reads files and prints; it runs no model,
makes no call and writes nothing.

What it checks
    1. Every case.yaml parses. Python has no YAML parser in its standard library, so this file holds a
       small strict parser for the subset the case files use (see `parse_yaml`). Anything else is a
       parse failure, never a guess.
    2. The two new Linear cases (`linear-check-in`, `linear-brief`) have every key of REQ-126 criterion 1,
       `allowed_tools` exactly [Skill, Read, Glob, Grep], the graders with `max: 0` for any tool use that
       matches `mcp__linear` and for `orca linear`, a scaffold that writes only the config, and a prompt
       with no word of another skill's trigger (shift, night, review, new goal).
    3. The eight existing cases are pinned by `fixtures/trigger-cases.sha256` and are reported `unchanged`.
       A case that is neither pinned nor one of the two new ones is a failure: add it to the pin on
       purpose, or to this file.

Usage: python3 -I trigger-check.py [--triggers DIR] [--sha FILE]
Exit 0 only when every line is PASS.
"""
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
DEFAULT_TRIGGERS = os.path.join(os.path.dirname(HERE), "triggers")
DEFAULT_SHA = os.path.join(HERE, "fixtures", "trigger-cases.sha256")

ALLOWED_TOOLS = ["Skill", "Read", "Glob", "Grep"]
BANNED_PROMPT = re.compile(r"shift|night|review|new goal", re.IGNORECASE)
# The `input_match` of the grader that says a skill fired: the same form as the existing cases.
SKILL_MATCH = r'"skill"\s*:\s*"(guild:)?%s"'
# What each new case must hold. `skill` fires; `not_skills` must not fire (max 0).
NEW_CASES = {
    "linear-check-in": {"skill": "check-in", "not_skills": []},
    "linear-brief": {"skill": "brief", "not_skills": ["check-in"]},
}


class YamlError(Exception):
    pass


# ---------------------------------------------------------------------------------------------
# The strict parser. Supported: block mappings, block lists (`- item`, `- key: value` with more keys
# on the lines below), scalars (plain, "double quoted", 'single quoted'), inline lists `[a, "b"]`,
# folded `>` and literal `|` block scalars, and lines that are only a comment. Not supported (a parse
# failure): tabs, flow mappings `{}`, anchors, tags, documents (`---`), a comment after a value, a list
# at the same indent as its key, multi-line plain scalars, duplicate keys.
# ---------------------------------------------------------------------------------------------
KEY_RE = re.compile(r"^([A-Za-z0-9_][A-Za-z0-9_-]*):(?: +(.*))?$")


def scalar(text, where):
    text = text.strip()
    if text == "":
        raise YamlError("%s: empty value" % where)
    if text[0] == '"':
        return quoted_double(text, where)
    if text[0] == "'":
        return quoted_single(text, where)
    if text[0] in "[":
        return inline_list(text, where)
    if text[0] in "{&*!|>%@`#":
        raise YamlError("%s: unsupported value start %r" % (where, text[0]))
    if ": " in text or " #" in text or text.endswith(":"):
        raise YamlError("%s: unsupported plain scalar %r" % (where, text))
    if re.fullmatch(r"-?[0-9]+", text):
        return int(text)
    return text


def quoted_double(text, where):
    out = []
    i = 1
    escapes = {"n": "\n", "t": "\t", '"': '"', "\\": "\\", "/": "/"}
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            if i + 1 >= len(text) or text[i + 1] not in escapes:
                raise YamlError("%s: unsupported escape in a double quoted string" % where)
            out.append(escapes[text[i + 1]])
            i += 2
            continue
        if ch == '"':
            if text[i + 1:].strip() != "":
                raise YamlError("%s: text after the closing quote" % where)
            return "".join(out)
        out.append(ch)
        i += 1
    raise YamlError("%s: a double quoted string is not closed" % where)


def quoted_single(text, where):
    out = []
    i = 1
    while i < len(text):
        ch = text[i]
        if ch == "'":
            if i + 1 < len(text) and text[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            if text[i + 1:].strip() != "":
                raise YamlError("%s: text after the closing quote" % where)
            return "".join(out)
        out.append(ch)
        i += 1
    raise YamlError("%s: a single quoted string is not closed" % where)


def inline_list(text, where):
    if not text.endswith("]"):
        raise YamlError("%s: an inline list is not closed on its line" % where)
    inner = text[1:-1].strip()
    if inner == "":
        return []
    items, current, quote = [], [], None
    i = 0
    while i < len(inner):
        ch = inner[i]
        if quote:
            current.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < len(inner):
                current.append(inner[i + 1])
                i += 1
            elif ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            current.append(ch)
        elif ch == ",":
            items.append("".join(current))
            current = []
        elif ch in "[]{}":
            raise YamlError("%s: a nested list or mapping inside an inline list is not supported" % where)
        else:
            current.append(ch)
        i += 1
    if quote:
        raise YamlError("%s: a quote in an inline list is not closed" % where)
    items.append("".join(current))
    return [scalar(item, where) for item in items]


def prepare(text):
    lines = []
    for number, raw in enumerate(text.split("\n"), 1):
        raw = raw.rstrip("\r")
        if "\t" in raw[: len(raw) - len(raw.lstrip())]:
            raise YamlError("line %d: a tab in the indent" % number)
        lines.append((number, raw))
    return lines


def parse_yaml(text):
    lines = prepare(text)
    pos = [0]

    def skip_blank():
        while pos[0] < len(lines):
            stripped = lines[pos[0]][1].strip()
            if stripped == "" or stripped.startswith("#"):
                pos[0] += 1
            else:
                break

    def indent_of(raw):
        return len(raw) - len(raw.lstrip(" "))

    def block_scalar(style, key_indent):
        collected = []
        block_indent = None
        while pos[0] < len(lines):
            number, raw = lines[pos[0]]
            if raw.strip() == "":
                collected.append("")
                pos[0] += 1
                continue
            ind = indent_of(raw)
            if ind <= key_indent:
                break
            if block_indent is None:
                block_indent = ind
            if ind < block_indent:
                raise YamlError("line %d: bad indent in a block scalar" % number)
            collected.append(raw[block_indent:])
            pos[0] += 1
        while collected and collected[-1] == "":
            collected.pop()
        if not collected:
            raise YamlError("empty block scalar")
        if style == "|":
            return "\n".join(collected) + "\n"
        return " ".join(part for part in collected if part != "") + "\n"

    def parse_mapping(indent):
        result = {}
        while True:
            skip_blank()
            if pos[0] >= len(lines):
                return result
            number, raw = lines[pos[0]]
            ind = indent_of(raw)
            if ind < indent:
                return result
            if ind > indent:
                raise YamlError("line %d: unexpected indent" % number)
            body = raw[ind:]
            if body.startswith("- ") or body == "-":
                raise YamlError("line %d: a list item where a key is expected" % number)
            match = KEY_RE.match(body)
            if not match:
                raise YamlError("line %d: not a `key: value` line: %r" % (number, body))
            key, value = match.group(1), match.group(2)
            if key in result:
                raise YamlError("line %d: duplicate key %r" % (number, key))
            where = "line %d" % number
            pos[0] += 1
            if value is None or value.strip() == "":
                skip_blank()
                if pos[0] >= len(lines) or indent_of(lines[pos[0]][1]) <= indent:
                    raise YamlError("%s: key %r has no value" % (where, key))
                child = indent_of(lines[pos[0]][1])
                if lines[pos[0]][1][child:].startswith("- ") or lines[pos[0]][1][child:] == "-":
                    result[key] = parse_list(child)
                else:
                    result[key] = parse_mapping(child)
            elif value.strip() in (">", "|"):
                result[key] = block_scalar(value.strip(), indent)
            else:
                result[key] = scalar(value, where)

    def parse_list(indent):
        result = []
        while True:
            skip_blank()
            if pos[0] >= len(lines):
                return result
            number, raw = lines[pos[0]]
            ind = indent_of(raw)
            if ind < indent:
                return result
            if ind > indent:
                raise YamlError("line %d: unexpected indent" % number)
            body = raw[ind:]
            if not (body.startswith("- ") or body == "-"):
                return result
            rest = body[2:] if body.startswith("- ") else ""
            if rest.strip() == "":
                raise YamlError("line %d: an empty list item" % number)
            if KEY_RE.match(rest.strip()) and not rest.lstrip().startswith(("\"", "'", "[")):
                # `- key: value`: the item is a mapping; its first key sits two columns in.
                lines[pos[0]] = (number, " " * (ind + 2) + rest)
                result.append(parse_mapping(ind + 2))
            else:
                pos[0] += 1
                result.append(scalar(rest, "line %d" % number))

    skip_blank()
    if pos[0] >= len(lines):
        raise YamlError("the file is empty")
    first = lines[pos[0]][1]
    if first.strip() in ("---", "..."):
        raise YamlError("YAML document markers are not supported")
    start = indent_of(first)
    if start != 0:
        raise YamlError("line %d: the top level is indented" % lines[pos[0]][0])
    document = parse_mapping(0)
    skip_blank()
    if pos[0] < len(lines):
        raise YamlError("line %d: text that is not part of the mapping" % lines[pos[0]][0])
    return document


# ---------------------------------------------------------------------------------------------
def read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def sha256_of(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def read_pins(path):
    pins = {}
    for number, line in enumerate(read(path).split("\n"), 1):
        if line.strip() == "":
            continue
        match = re.fullmatch(r"([0-9a-f]{64}) [ *](\S+)", line)
        if not match:
            raise ValueError("%s line %d is not a sha256sum line" % (path, number))
        pins[match.group(2)] = match.group(1)
    return pins


def problems_of_new_case(name, case, case_dir):
    spec = NEW_CASES[name]
    problems = []

    def need(condition, message):
        if not condition:
            problems.append(message)

    need(case.get("schema_version") == "1.1", 'schema_version must be "1.1"')
    need(case.get("name") == name, "name must be %r" % name)
    need(case.get("tags") == ["trigger"], "tags must be [trigger]")
    need(case.get("plugins") == ["../../.."], 'plugins must be ["../../.."]')
    need(case.get("runs") == 3, "runs must be 3")
    context = case.get("context")
    scaffold = context.get("scaffold_script") if isinstance(context, dict) else None
    need(isinstance(scaffold, str) and scaffold != "", "context.scaffold_script is missing")
    if isinstance(scaffold, str) and scaffold != "":
        path = os.path.join(case_dir, scaffold)
        if not os.path.isfile(path):
            problems.append("the scaffold %s does not exist" % scaffold)
        else:
            problems.extend(problems_of_scaffold(read(path)))
    execution = case.get("execution")
    if not isinstance(execution, dict):
        problems.append("execution is missing")
        execution = {}
    need(execution.get("allowed_tools") == ALLOWED_TOOLS,
         "allowed_tools must be exactly [%s]" % ", ".join(ALLOWED_TOOLS))
    prompt = execution.get("prompt")
    need(isinstance(prompt, str) and prompt.strip() != "", "execution.prompt is missing")
    if isinstance(prompt, str):
        found = BANNED_PROMPT.search(prompt)
        need(found is None, "the prompt uses %r, a word of another skill's trigger" % (found.group(0) if found else ""))
    graders = case.get("graders")
    if not isinstance(graders, list) or not all(isinstance(g, dict) for g in graders):
        problems.append("graders must be a list of mappings")
        return problems

    def grader_with(tool_test, match_test):
        for grader in graders:
            if (grader.get("type") == "tool_used" and tool_test(str(grader.get("tool", "")))
                    and match_test(grader.get("input_match"))):
                return grader
        return None

    fires = grader_with(lambda tool: tool == "Skill", lambda m: m == SKILL_MATCH % spec["skill"])
    need(fires is not None, "no grader that the Skill tool is used with guild:%s" % spec["skill"])
    need(fires is None or fires.get("max") is None or fires.get("max") != 0,
         "the grader that guild:%s fires must not have max 0" % spec["skill"])
    for other in spec["not_skills"]:
        guard = grader_with(lambda tool: tool == "Skill", lambda m, o=other: m == o)
        need(guard is not None and guard.get("max") == 0, "no grader with max 0 that %s does not fire" % other)
    linear_mcp = grader_with(lambda tool: "mcp__linear" in tool, lambda m: True)
    need(linear_mcp is not None and linear_mcp.get("max") == 0,
         "no grader with max 0 for a tool that matches mcp__linear")
    orca = grader_with(lambda tool: True,
                       lambda m: isinstance(m, str) and "orca" in m and "linear" in m)
    need(orca is not None and orca.get("max") == 0, "no grader with max 0 for `orca linear`")
    return problems


def problems_of_scaffold(text):
    problems = []
    code = [line for line in text.split("\n") if not line.strip().startswith("#")]
    body = "\n".join(code)
    if "backend: linear" not in body:
        problems.append("the scaffold does not write `backend: linear`")
    if not re.search(r"^\s+team: IMA\s*$", body, re.MULTILINE):
        problems.append("the scaffold does not write the `linear:` block with team IMA")
    for word in ("guild.db", "credentials", "token", "api_key", "API_KEY"):
        if word in body:
            problems.append("the scaffold mentions %r: it may write only the config" % word)
    return problems


def main(argv):
    triggers = DEFAULT_TRIGGERS
    sha = DEFAULT_SHA
    args = list(argv)
    while args:
        flag = args.pop(0)
        if flag in ("--triggers", "--sha") and args:
            value = args.pop(0)
            if flag == "--triggers":
                triggers = value
            else:
                sha = value
        else:
            sys.stderr.write("usage: trigger-check.py [--triggers DIR] [--sha FILE]\n")
            return 2
    failed = False

    def report(ok, label, detail=None):
        nonlocal failed
        print(("PASS " if ok else "FAIL ") + label)
        if not ok:
            failed = True
            for line in detail or []:
                print("  " + line)

    if not os.path.isdir(triggers):
        report(False, "triggers folder", ["not found: %s" % triggers])
        return 1
    try:
        pins = read_pins(sha)
    except (OSError, ValueError) as error:
        report(False, "pin file", [str(error)])
        return 1
    names = sorted(entry for entry in os.listdir(triggers)
                   if os.path.isfile(os.path.join(triggers, entry, "case.yaml")))
    seen_pins = set()
    for name in names:
        case_dir = os.path.join(triggers, name)
        path = os.path.join(case_dir, "case.yaml")
        try:
            case = parse_yaml(read(path))
        except YamlError as error:
            report(False, "%s parses" % name, [str(error)])
            continue
        except OSError as error:
            report(False, "%s parses" % name, [str(error)])
            continue
        key = "triggers/%s/case.yaml" % name
        if key in pins:
            seen_pins.add(key)
            actual = sha256_of(path)
            report(actual == pins[key], "%s unchanged" % name,
                   ["pinned %s" % pins[key], "now    %s" % actual, "an existing case must not change"])
        elif name in NEW_CASES:
            problems = problems_of_new_case(name, case, case_dir)
            report(not problems, "%s has the keys, the tool list and the guards" % name, problems)
        else:
            report(False, "%s is a known case" % name,
                   ["not pinned in %s and not a new Linear case" % os.path.basename(sha)])
    for key in sorted(set(pins) - seen_pins):
        report(False, "%s is present" % key, ["pinned in %s but not found" % os.path.basename(sha)])
    for name in NEW_CASES:
        if name not in names:
            report(False, "%s is present" % name, ["the case folder is missing"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
