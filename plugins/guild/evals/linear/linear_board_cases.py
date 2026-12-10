"""The shared case builder of the tests of `skills/warehouse/scripts/linear_board.py` (PROJ-015).

There are no tests in this file. Every `test_linear_board_*.py` file imports it, so a case is a few lines:
take the clean board (a copy of the sample fixture, or a small board built here), change one thing, run
the script and look at the answer.

What it gives
    load_script()     the script as a module (loaded with importlib, from a path computed from this file).
    SAMPLE            the path of the sample fixture, the one contract file.
    clean_board()     a deep copy of the sample fixture. Every board here sets `now`, so no test depends
                      on the clock.
    blank_board()     a board with no row at all.
    mutators          set_status, set_guild_status, add_comment, drop_row, add_goal, add_project,
                      add_requirement, add_plan, add_issue, add_doc, add_relation, set_record_field,
                      set_description, scenario, big_board.
    output(board)     the output of the script, computed in this process (fast).
    run(board, *args) the script in a child process with `python3 -I`: (code, stdout, stderr).
    run_json(board)   the output of the script, parsed, from a child process.
    apply_moves(...)  write the roll-up moves into a board, so a test can run the script again.

Nothing here runs the Orca command line, reaches the network or calls an MCP tool. A document address in
a case is always built by `doc_url`, so no test file has to hold one.
"""
import copy
import importlib.util
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", ".."))
SCRIPT_PATH = os.path.join(PLUGIN, "skills", "warehouse", "scripts", "linear_board.py")
SAMPLE = os.path.join(PLUGIN, "skills", "warehouse", "scripts", "fixtures", "linear-board-sample.json")
EXPECTATIONS = os.path.join(PLUGIN, "docs", "expectations.md")
SCHEMA_SQL = os.path.join(PLUGIN, "schema.sql")

NOW = "2026-12-10T12:00:00Z"
TEAM = "IMA"

_SCRIPT = []


def load_script():
    """The script as a module, loaded once. It is loaded from its path, never imported by name."""
    if not _SCRIPT:
        spec = importlib.util.spec_from_file_location("linear_board_under_test", SCRIPT_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _SCRIPT.append(module)
    return _SCRIPT[0]


def script_source():
    with open(SCRIPT_PATH, encoding="utf-8") as handle:
        return handle.read()


def read_sample():
    with open(SAMPLE, encoding="utf-8") as handle:
        return json.load(handle)


def clean_board():
    """A deep copy of the sample fixture: the board that has no fault. It sets `now`."""
    return read_sample()


def blank_board(team=TEAM, now=NOW):
    """A board with no row. Rows are added with the `add_*` functions."""
    return {"schema": 1, "team": team, "now": now, "last_checkin": None,
            "initiatives": [], "projects": [], "issues": [], "documents": []}


# ---- the words ------------------------------------------------------------------------------------

GOAL_LINEAR = {"open": "Planned", "in-progress": "Active", "done": "Completed"}
PROJECT_LINEAR = {
    "draft": ("Backlog", []), "proposed": ("Backlog", ["proposed"]), "approved": ("Planned", []),
    "in-progress": ("In Progress", []), "for-human-review": ("In Progress", ["for-human-review"]),
    "done": ("Completed", []), "cancelled": ("Canceled", []),
}
WORK_LINEAR = {"open": "Todo", "in-progress": "In Progress", "done": "Done", "cancelled": "Canceled"}
ISSUE_LINEAR = {"open": "Todo", "in-progress": "In Progress", "done": "Done", "wontfix": "Canceled"}
RECORD_ORDER = ("approved_by", "approved_at", "shape", "reviewed_by", "reviewed_at", "review_rounds",
                "documented_at", "pull_request_url", "depends_on", "priority")
SEVERITY_PRIORITY = {"critical": 1, "major": 2, "minor": 3, "nit": 4}

LISTS = ("initiatives", "projects", "issues", "documents")


def doc_url(name):
    """The address of a Document in a case. It only has to be an https address."""
    return "https://example.test/document/%s" % name


# ---- finding and changing rows ----------------------------------------------------------------------

def find(board, row_id):
    """The row with this id, from any list. A KeyError names the id when there is none."""
    for key in LISTS:
        for row in board[key]:
            if row["id"] == row_id:
                return row
    raise KeyError(row_id)


def list_of(board, row_id):
    for key in LISTS:
        if any(row["id"] == row_id for row in board[key]):
            return key
    raise KeyError(row_id)


def drop_row(board, row_id):
    key = list_of(board, row_id)
    board[key] = [row for row in board[key] if row["id"] != row_id]
    return board


def set_status(board, row_id, linear_status, labels=None):
    """Set the Linear status of a row, and its labels when `labels` is given (a list; [] clears them)."""
    row = find(board, row_id)
    row["status"] = linear_status
    if labels is not None:
        row["labels"] = list(labels)
    return board


def set_guild_status(board, row_id, word):
    """Set a row to the Linear words that read back as this guild word."""
    key = list_of(board, row_id)
    row = find(board, row_id)
    if key == "projects":
        row["status"], row["labels"] = PROJECT_LINEAR[word][0], list(PROJECT_LINEAR[word][1])
    elif key == "initiatives":
        row["status"] = GOAL_LINEAR[word]
    elif "review-finding" in row.get("labels", []):
        row["status"] = ISSUE_LINEAR[word]
    else:
        row["status"] = WORK_LINEAR[word]
    return board


def _comment_count(board):
    total = 0
    for key in LISTS:
        for row in board[key]:
            total += len(row.get("comments") or [])
    return total


def comment_line(kind, agent, time, text=""):
    return "guild:%s %s %s%s" % (kind, agent, time, (" " + text) if text else "")


def add_comment(board, row_id, kind, agent, time, text="", id=None, created_at=None, body=None):
    """Add a guild comment to a row. `created_at` defaults to the written time. `body` replaces the whole
    text, for a comment that is not in the grammar. Returns the comment."""
    row = find(board, row_id)
    comment = {"id": id or "case-%04d" % (_comment_count(board) + 1),
               "created_at": created_at or time[:-1] + ".000Z",
               "body": body if body is not None else comment_line(kind, agent, time, text)}
    row.setdefault("comments", []).append(comment)
    return comment


def add_raw_comment(board, row_id, body, created_at="2026-12-10T09:00:00.000Z", id=None):
    """Add a comment with this exact body (it need not be in the grammar)."""
    return add_comment(board, row_id, None, None, None, id=id, created_at=created_at, body=body)


def add_relation(board, row_id, kind, other):
    find(board, row_id).setdefault("relations", []).append({"type": kind, "issue": other})
    return board


def set_description(board, row_id, text):
    find(board, row_id)["description"] = text
    return board


def record_text(body="Body of the project.", **fields):
    """A project description: some text, then the Guild record at its end, in the order of linear.md 1.5."""
    values = {"review_rounds": "0", "priority": "3"}
    values.update({key: ("" if value is None else str(value)) for key, value in fields.items()})
    lines = ["# Guild record. Written by the guild: do not edit by hand."]
    for key in RECORD_ORDER:
        value = values.get(key, "")
        lines.append("%s:%s" % (key, (" " + value) if value else ""))
    return body + "\n\n```guild-record\n" + "\n".join(lines) + "\n```"


def set_record_field(project, field, value):
    """Change one line of the Guild record of a project row. `None` empties the field."""
    text = "" if value is None else str(value)
    lines = project["description"].split("\n")
    for number, line in enumerate(lines):
        if line.startswith(field + ":"):
            lines[number] = "%s:%s" % (field, (" " + text) if text else "")
            break
    else:
        raise KeyError(field)
    project["description"] = "\n".join(lines)
    return project


# ---- adding rows ----------------------------------------------------------------------------------

def add_goal(board, row_id, status="Active", standing=False, cancelled=False, priority=3, comments=None):
    markers = ", ".join(word for word, on in (("goal-standing", standing), ("goal-cancelled", cancelled)) if on)
    row = {"id": row_id, "title": row_id, "status": status, "priority": priority,
           "success_criteria": "The goal %s is met." % row_id,
           "description": "A goal.\n\n```guild-goal-record\n# Guild record of a goal. Written by the guild: "
                          "do not edit by hand.\nmarkers:%s\npriority: %d\n```"
                          % ((" " + markers) if markers else "", priority),
           "created_at": "2026-12-01T09:00:00.000Z", "updated_at": "2026-12-01T09:00:00.000Z",
           "comments": list(comments or [])}
    board["initiatives"].append(row)
    return row


def add_project(board, row_id, initiative, status="In Progress", labels=(), priority=3,
                approved=True, comments=None, **record):
    """A project. `approved` writes `approved_by` and `approved_at` unless the record says otherwise."""
    fields = {"priority": str(priority)}
    if approved:
        fields.update(approved_by="user", approved_at="2026-12-08T09:00:00Z")
    fields.update(record)
    row = {"id": row_id, "title": row_id, "status": status, "labels": list(labels),
           "description": record_text(**fields), "initiative": initiative, "priority": priority,
           "created_at": "2026-12-03T09:00:00.000Z", "updated_at": "2026-12-09T09:00:00.000Z",
           "comments": list(comments or [])}
    board["projects"].append(row)
    return row


def add_requirement(board, row_id, project, status="Todo", priority=3, body="Acceptance criteria.",
                    created_at="2026-12-03T10:00:00.000Z"):
    row = {"id": row_id, "title": "Requirement " + row_id, "status": status, "labels": [],
           "description": body, "priority": priority, "project": project, "created_at": created_at,
           "updated_at": "2026-12-09T10:00:00.000Z", "comments": []}
    board["issues"].append(row)
    return row


def add_plan(board, row_id, parent, status="Todo", capabilities=("implement",), kind="build",
             blocked_by=(), claim="developer", log=True, priority=3, body="Do the work.",
             files=("src/a.py",), created_at="2026-12-03T11:00:00.000Z"):
    """A plan sub-issue. A plan past Todo gets a claim comment (set `claim=None` for none) and a Done plan
    a log comment too, so the plan is healthy by default."""
    labels = ["capability-" + name for name in capabilities] + (["kind-" + kind] if kind else [])
    row = {"id": row_id, "title": "Plan " + row_id, "status": status, "labels": labels,
           "description": body, "priority": priority, "parent": parent, "files": list(files),
           "relations": [{"type": "blocked-by", "issue": other} for other in blocked_by],
           "created_at": created_at, "updated_at": "2026-12-09T11:00:00.000Z", "comments": []}
    board["issues"].append(row)
    if status in ("In Progress", "Done") and claim:
        add_comment(board, row_id, "claim", claim, "2026-12-09T10:00:00Z")
    if status == "Done" and log:
        add_comment(board, row_id, "log", claim or "developer", "2026-12-09T10:30:00Z", "Wrote the code")
    return row


def add_issue(board, row_id, project, requirement=None, plan=None, status="Todo", source="review",
              severity="major", fix_plan=None, found_by="reviewer", created_at="2026-12-09T15:00:00.000Z"):
    """A guild issue (a review finding or another guild issue)."""
    row = {"id": row_id, "title": "Issue " + row_id, "status": status,
           "labels": ["review-finding", "source-" + source, "severity-" + severity],
           "description": "A finding.", "priority": SEVERITY_PRIORITY[severity], "project": project,
           "requirement": requirement, "plan": plan, "fix_plan": fix_plan, "found_by": found_by,
           "created_at": created_at, "updated_at": created_at, "comments": []}
    board["issues"].append(row)
    return row


def add_doc(board, row_id, title="[technical][topic] A document", content="Some text.", project=None,
            url=None, status=None, author="librarian"):
    row = {"id": row_id, "title": title, "content": content, "url": url or doc_url(row_id),
           "project": project, "author": author, "created_at": "2026-12-09T16:00:00.000Z",
           "updated_at": "2026-12-09T16:00:00.000Z"}
    if status is not None:
        row["status"] = status
    board["documents"].append(row)
    return row


def scenario(goal="in-progress", project="in-progress", requirement="in-progress", plans=("in-progress",),
             standing=False, documented=False, project_id="P-IMA-1", goal_id="Goal"):
    """A small board with one goal, one project, one requirement and some plans, each in the guild word
    given. The project is approved (and reviewed and documented when `documented`). Plans are IMA-2 on."""
    board = blank_board()
    add_goal(board, goal_id, GOAL_LINEAR.get(goal, "Active"), standing=standing, cancelled=goal == "cancelled")
    record = {}
    if documented:
        record = dict(reviewed_by="reviewer", reviewed_at="2026-12-09T15:00:00Z", review_rounds="1",
                      documented_at="2026-12-09T16:00:00Z")
    add_project(board, project_id, goal_id, approved=project not in ("draft", "proposed"), **record)
    set_guild_status(board, project_id, project)
    add_requirement(board, "IMA-1", project_id)
    set_guild_status(board, "IMA-1", requirement)
    for number, word in enumerate(plans, 2):
        add_plan(board, "IMA-%d" % number, "IMA-1", WORK_LINEAR[word])
    return board


def big_board(count=3000, now=NOW):
    """A board of a few thousand rows built in code: about `count` plans in chains of three, under
    requirements and projects that are approved, with issues and documents. It has no cycle."""
    board = blank_board(now=now)
    add_goal(board, "Big goal", "Active")
    plans_per_requirement, requirements_per_project = 3, 10
    requirements = count // plans_per_requirement
    projects = max(1, requirements // requirements_per_project)
    for p in range(projects):
        add_project(board, "P-IMA-%d" % (p + 1), "Big goal", "Planned")
    number = 1
    for r in range(requirements):
        project = "P-IMA-%d" % (r // requirements_per_project + 1)
        requirement = "IMA-%d" % number
        number += 1
        add_requirement(board, requirement, project)
        previous = None
        for _ in range(plans_per_requirement):
            plan = "IMA-%d" % number
            number += 1
            add_plan(board, plan, requirement, blocked_by=(previous,) if previous else ())
            previous = plan
        if r % 10 == 0:
            add_issue(board, "IMA-%d" % number, project, requirement)
            number += 1
    for d in range(count // 30):
        add_doc(board, "doc-%d" % d, "[technical][topic] Document %d" % d, "Text of %d." % d)
    return board


# ---- running the script -----------------------------------------------------------------------------

def output(board):
    """The output of the script for a board, computed in this process. The board is not changed."""
    return load_script().build_output(copy.deepcopy(board))


CHILD_ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1"}


def run(board, *args, raw=None, env=None, cwd=None):
    """Run the script in a child process with `python3 -I`: (exit code, standard output, standard error).
    The board goes in as JSON on standard input, or `raw` (text or bytes) goes in as it is. With neither,
    standard input is empty. `cwd` is the folder the child runs in."""
    if raw is None:
        raw = json.dumps(board) if board is not None else ""
    data = raw.encode("utf-8") if isinstance(raw, str) else raw
    done = subprocess.run([sys.executable, "-I", SCRIPT_PATH] + list(args), input=data,
                          capture_output=True, env=env or CHILD_ENV, cwd=cwd, timeout=60)
    return done.returncode, done.stdout.decode("utf-8"), done.stderr.decode("utf-8")


def run_json(board, *args):
    code, out, err = run(board, *args)
    assert code == 0, "the script exited %d: %s" % (code, err)
    return json.loads(out)


def apply_moves(board, moves):
    """Write the roll-up moves into the board (in the order given): each row is set to the Linear words of
    the `to` word of its level. Returns the board."""
    for move in moves:
        level, row_id, word = move["level"], move["row"], move["to"]
        if level == "goal":
            set_status(board, row_id, GOAL_LINEAR[word])
        elif level == "project":
            status, labels = PROJECT_LINEAR[word]
            set_status(board, row_id, status, labels)
        else:
            set_status(board, row_id, WORK_LINEAR[word])
    return board


# ---- reading an output --------------------------------------------------------------------------------

def ids(rows, key="id"):
    """The ids of a list of output rows, in order."""
    return [row[key] for row in rows]


def breach_pairs(result):
    """The set of (invariant id, breach name, row) of an output."""
    return {(check_id, line["breach"], line["row"])
            for check_id, lines in result["breaches"].items() for line in lines}


def breach_names(result):
    return {name for _check_id, name, _row in breach_pairs(result)}


def breach_lines(result, name):
    return [(check_id, line) for check_id, lines in result["breaches"].items() for line in lines
            if line["breach"] == name]
