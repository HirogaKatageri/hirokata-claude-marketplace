#!/usr/bin/env python3
"""Assemble the dashboard's data island from a Linear board.

The Linear twin of dashboard.sql and dashboard-kumiai.py. It reads saved JSON files from one
directory and prints ONE line of JSON with the same keys and the same field names as dashboard.sql,
so the page renders the same on every backend:

    python3 -I dashboard-linear.py /tmp/guild-dash-linear > /tmp/guild-data.json

It makes no call and works out no rule. The rules (ready, blocked, stuck, progress, the guild word of
each status) are the helper script `linear_board.py` of the warehouse, whose output is saved as
helper.json: read the script, do not re-derive the rule. This file only reshapes the script's `rows`
and lists into the island. A missing optional file is an empty list, never null. A file that is not
valid JSON, or not what its name says (helper.json must be an object with a `rows` object, every list
inside it must be a list of row objects, cancelled.json must be a list of row objects), stops the
build: nothing is printed on stdout and the exit code is not zero, because an empty island would pass
the `<` check and show a board that lost a key. `<`, `>` and `&` are escaped as \\u003c, \\u003e and
\\u0026 before the text leaves this script, the same escape dashboard.sql does inside the engine.
Standard library only.

KEYS (the same order and field names as dashboard.sql, which the skill's Step 2 compares)
  brief: fact value
  goals: id status priority projects projects_done cancelled auto_close criteria title
  goals_complete: id auto_close title
  projects: id goal status priority shape approved_by approved_at reviewed_by reviewed_at rounds
            documented reqs reqs_done reqs_cancelled open_issues after_done stops ready depends_on title
  requirements: id project status priority plans plans_done plans_cancelled title
  plans: id req project kind status priority by started finished needs wait stuck depends_on title
  issues: id project req plan source severity status by fix fix_ref file line created title body
  docs: slug project title kind status author tags edges created updated
  links: from rel to note by
  undocumented: id goal reviewed open_issues title
  activity: ts actor verb type subject title phrase
  cancelled: ts actor type id title reason with by   (the work cancelled and still cancelled)

PROJECTS THAT WAIT FOR HUMAN REVIEW (the Project status `In Review`, guild status `for-human-review`)
  When helper.json lists at least one project in `projects_for_human_review`, the island gets ONE extra
  key, appended last, and every goals row gets one extra field, appended last. With none, the output
  has no new key and no new field, exactly as on a local board. A project that waits keeps the status
  `for-human-review` in `projects`: it is never written as done or as running.
  goals (extra last field): for_review     (the number of projects of the goal that wait)
  for_review (extra last key): id goal priority waiting_since pull_request_url reviewed_at
                               documented_at sent_back_reason sent_back_at title
                               (oldest first, as the script lists them; a pull_request_url that does
                               not start with https://, or has a space or control character, comes
                               out as ""; sent_back_reason and sent_back_at are "" because the script
                               lists a Send back only for a project that is no longer waiting)

FILES READ (name.json in the directory)
  helper.json           REQUIRED. The whole output of `linear_board.py` (`linear.md` 1.8), run on the
                        rows of the daily read (recipe 4.22). Used: rows.goals, rows.projects,
                        rows.requirements, rows.plans, rows.issues, rows.docs, rows.goal_progress,
                        rows.project_progress, rows.requirement_progress, rows.recent_changes,
                        rows.brief_facts, plans_blocked, plans_stuck, projects_ready,
                        projects_to_document, projects_for_human_review, goals_complete.
  cancelled.json        optional. One row for each cancelled goal, project, requirement or plan:
                        {id, reason, ts, actor}: the text, the time and the agent of its newest
                        `cancelled` comment (the direct read of recipe 4.22). The script prints no
                        reason, so this is the one other read of the page. Absent: every cancelled
                        row says its reason was not read.

NOTES (what Linear cannot give, and where the page can say so without a change of the page code)
  Only existing text fields carry a note, so the island has the keys above and no others.
  activity   The feed is built from the Linear updated time and the move comments, so it can be shorter
             than an event history. The last row is a note row (verb "note", type "note") that says so
             in `phrase`. The list is capped at 200 rows, the note row included.
  links      The helper counts the links of a Document but cannot list them. When there is a Document,
             one note row (rel "note") says so in `note`. The count is `edges` of the Document.
  docs       A Document whose link count is not known has `edges` 0 and the note row of `links`.
  projects   (record) A project whose Guild record cannot be read keeps the status the script gave it, has
             empty stamps, and `after_done` says "record unreadable".
  cancelled  `reason` is the reason comment, "reason not read" when cancelled.json is absent, and "no
             reason comment found" when it is there and holds no row for this item. `with` is {} and
             `by` is "".
  plans      `finished` is "not given on Linear" in every row: the script's plan rows carry no finished
             time, and the page prints the words, so a reader can tell "Linear gives none" from "not
             finished". No row is added, so no count of the page changes.
  issues     `fix_ref` and `body` are "not given on Linear" in every row: the script's issue rows carry
             neither. The same words, the same reason. No row is added.
  projects   (order) There is no text field that can carry the order note without a change of meaning
             (`after_done` is the review and documentation state), so the order (the priority that the
             Guild record holds, then the created time) is said in the skill text only.
  goals      No Initiative at all (the label fallback): the goals are the script's goal rows, and
             nothing fails.
"""
import json
import os
import sys

SEVERITY_RANK = {"critical": 1, "major": 2, "minor": 3}
OPEN = ("open", "in-progress")
ACTIVITY_CAP = 200
ACTIVITY_NOTE = ("This feed is built from the Linear updated time and the move comments, so it can be "
                 "shorter than an event history.")
LINKS_NOTE = ("Linear can count the links of a Document but cannot list them, so no link rows are shown. "
              "The number of links of each Document is in its edge count.")
UNREADABLE = "record unreadable"
REASON_NOT_READ = "reason not read"
REASON_MISSING = "no reason comment found"
NOT_GIVEN = "not given on Linear"


def fail(message):
    sys.exit("dashboard-linear: " + message)


def text(row, column):
    value = row.get(column)
    return "" if value is None else value


def number(row, column):
    value = row.get(column)
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def load_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as error:
        fail("%s is not valid JSON (%s)" % (path, error))
    except (OSError, UnicodeDecodeError) as error:
        fail("%s cannot be read (%s)" % (path, error))


def row_list(value, where):
    """A list of row objects, else the build stops. A missing value is an empty list."""
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        fail("%s must be a list of row objects" % where)
    return value


class Board:
    """The saved files of one directory, checked once."""

    ROW_LISTS = ("goals", "projects", "requirements", "plans", "issues", "docs", "goal_progress",
                 "project_progress", "requirement_progress", "recent_changes", "brief_facts")
    TOP_LISTS = ("plans_blocked", "plans_stuck", "projects_ready", "projects_to_document",
                 "projects_for_human_review", "goals_complete")

    def __init__(self, directory):
        helper_path = os.path.join(directory, "helper.json")
        if not os.path.exists(helper_path):
            fail("%s is missing: save the output of linear_board.py there" % helper_path)
        helper = load_json(helper_path)
        if not isinstance(helper, dict) or not isinstance(helper.get("rows"), dict):
            fail("%s must be the output object of linear_board.py, with a rows object" % helper_path)
        self.rows = {name: row_list(helper["rows"].get(name), helper_path + " rows." + name)
                     for name in self.ROW_LISTS}
        self.top = {name: row_list(helper.get(name), helper_path + " " + name)
                    for name in self.TOP_LISTS}
        reasons_path = os.path.join(directory, "cancelled.json")
        self.reasons = None
        if os.path.exists(reasons_path):
            self.reasons = row_list(load_json(reasons_path), reasons_path)


def mapped(rows, fields):
    """fields: output field -> function of the row."""
    return [{name: pick(row) for name, pick in fields.items()} for row in rows]


def column(name):
    return lambda row: text(row, name)


def count(name):
    return lambda row: number(row, name)


def joined(name, separator):
    def pick(row):
        value = row.get(name)
        if isinstance(value, list):
            return separator.join(str(item) for item in value)
        return "" if value is None else str(value)
    return pick


def safe_link(value):
    """A pull request address is shown as text and only when it is https. Else "" (never a
    javascript: or http: value, and never one with a space or a control character)."""
    if not isinstance(value, str) or not value.startswith("https://"):
        return ""
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return ""
    return value


def auto_close_of(board):
    """The goal switch as 0 or 1, from the script's goal rows."""
    rows = {row.get("id"): row for row in board.rows["goals"]}

    def pick(row):
        value = row.get("auto_close", rows.get(row.get("id"), {}).get("auto_close"))
        return 0 if value in (False, 0, "0", "false") else 1
    return pick


def goals(board):
    waiting = {}
    for row in board.top["projects_for_human_review"]:
        waiting[row.get("goal")] = waiting.get(row.get("goal"), 0) + 1
    fields = {
        "id": column("id"), "status": column("status"), "priority": count("priority"),
        "projects": count("projects_total"), "projects_done": count("projects_done"),
        "cancelled": count("projects_cancelled"), "auto_close": auto_close_of(board),
        "criteria": column("success_criteria"), "title": column("title")}
    if board.top["projects_for_human_review"]:
        fields["for_review"] = lambda row: waiting.get(row.get("id"), 0)
    return mapped(board.rows["goal_progress"], fields)


def projects(board):
    extra = {row.get("id"): row for row in board.rows["project_progress"]}
    ready = {row.get("id") for row in board.top["projects_ready"]}
    stops = {}
    for row in board.rows["issues"]:
        if row.get("source") == "requirement" and row.get("status") in OPEN:
            stops[row.get("project_id")] = stops.get(row.get("project_id"), 0) + 1

    def progress(name):
        return lambda row: number(extra.get(row.get("id"), {}), name)

    def stamp(name):
        return lambda row: text(row, name) if row.get("record_ok") is not False else ""

    def after_done(row):
        if row.get("record_ok") is False:
            return UNREADABLE
        return text(extra.get(row.get("id"), {}), "after_done") or "-"

    def rounds(row):
        return number(row, "review_rounds") if row.get("record_ok") is not False else 0

    return mapped(board.rows["projects"], {
        "id": column("id"), "goal": column("goal_id"), "status": column("status"),
        "priority": count("priority"), "shape": lambda row: text(row, "shape") or "-",
        "approved_by": stamp("approved_by"), "approved_at": stamp("approved_at"),
        "reviewed_by": stamp("reviewed_by"), "reviewed_at": stamp("reviewed_at"),
        "rounds": rounds, "documented": stamp("documented_at"),
        "reqs": progress("requirements_total"), "reqs_done": progress("requirements_done"),
        "reqs_cancelled": progress("requirements_cancelled"),
        "open_issues": progress("open_issues"), "after_done": after_done,
        "stops": lambda row: stops.get(row.get("id"), 0),
        "ready": lambda row: 1 if row.get("id") in ready else 0,
        "depends_on": joined("depends_on", " "), "title": column("title")})


def plans(board):
    wait = {row.get("id"): text(row, "wait") for row in board.top["plans_blocked"]}
    stuck = {}
    for row in board.top["plans_stuck"]:
        stuck[row.get("id")] = stuck.get(row.get("id"), 0) + 1
    return mapped(board.rows["plans"], {
        "id": column("id"), "req": column("requirement_id"), "project": column("project_id"),
        "kind": column("kind"), "status": column("status"), "priority": count("priority"),
        "by": column("claimed_by"), "started": column("started_at"),
        "finished": lambda row: NOT_GIVEN,
        "needs": column("needs"),
        "wait": lambda row: wait.get(row.get("id"), ""),
        "stuck": lambda row: stuck.get(row.get("id"), 0),
        "depends_on": joined("depends_on", " "), "title": column("title")})


def issues(board):
    def order(row):
        return (0 if row.get("status") in OPEN else 1,
                SEVERITY_RANK.get(row.get("severity"), 4), text(row, "created_at"), text(row, "id"))

    return mapped(sorted(board.rows["issues"], key=order), {
        "id": column("id"), "project": column("project_id"), "req": column("requirement_id"),
        "plan": column("plan_id"), "source": column("source"), "severity": column("severity"),
        "status": column("status"), "by": column("found_by"), "fix": column("fix_plan_id"),
        "fix_ref": lambda row: NOT_GIVEN, "file": column("file"), "line": count("line"),
        "created": column("created_at"), "title": column("title"), "body": lambda row: NOT_GIVEN})


def docs(board):
    return mapped(board.rows["docs"], {
        "slug": column("id"), "project": column("project_id"), "title": column("title"),
        "kind": column("kind"), "status": column("status"), "author": column("author"),
        "tags": joined("keywords", " "), "edges": count("link_count"),
        "created": column("created_at"), "updated": column("updated_at")})


def links(board):
    if not board.rows["docs"]:
        return []
    return [{"from": "", "rel": "note", "to": "", "note": LINKS_NOTE, "by": ""}]


def activity(board):
    feed = mapped(board.rows["recent_changes"][:ACTIVITY_CAP - 1], {
        "ts": column("ts"), "actor": column("actor"), "verb": column("verb"),
        "type": column("subject_type"), "subject": column("subject"),
        "title": column("subject_title"), "phrase": column("phrase")})
    feed.append({"ts": "", "actor": "", "verb": "note", "type": "note", "subject": "", "title": "",
                 "phrase": ACTIVITY_NOTE})
    return feed


def cancelled(board):
    """Each cancelled goal, project, requirement and plan, newest cancel first, with its reason."""
    reasons = {}
    for row in board.reasons or []:
        reasons[row.get("id")] = row
    found = []
    for kind, name in (("goal", "goals"), ("project", "projects"), ("requirement", "requirements"),
                       ("plan", "plans")):
        for row in board.rows[name]:
            if row.get("status") != "cancelled":
                continue
            entry = reasons.get(row.get("id"), {})
            if board.reasons is None:
                reason = REASON_NOT_READ
            else:
                reason = text(entry, "reason") or REASON_MISSING
            found.append({"ts": text(entry, "ts"), "actor": text(entry, "actor"), "type": kind,
                          "id": text(row, "id"), "title": text(row, "title"), "reason": reason,
                          "with": {}, "by": ""})
    found.sort(key=lambda item: (item["ts"], item["id"]), reverse=True)
    return found[:200]


def for_review(board):
    """The projects that wait for human review, oldest first (the script's order)."""
    return mapped(board.top["projects_for_human_review"], {
        "id": column("id"), "goal": column("goal"), "priority": count("priority"),
        "waiting_since": column("waiting_since"),
        "pull_request_url": lambda row: safe_link(row.get("pull_request_url")),
        "reviewed_at": column("reviewed_at"), "documented_at": column("documented_at"),
        "sent_back_reason": lambda row: "", "sent_back_at": lambda row: "",
        "title": column("title")})


KEYS = {
    "brief": lambda board: mapped(board.rows["brief_facts"],
                                  {"fact": column("fact"), "value": column("value")}),
    "goals": goals,
    "goals_complete": lambda board: mapped(board.top["goals_complete"], {
        "id": column("id"), "auto_close": auto_close_of(board), "title": column("title")}),
    "projects": projects,
    "requirements": lambda board: mapped(board.rows["requirement_progress"], {
        "id": column("id"), "project": column("project"), "status": column("status"),
        "priority": count("priority"), "plans": count("plans_total"),
        "plans_done": count("plans_done"), "plans_cancelled": count("plans_cancelled"),
        "title": column("title")}),
    "plans": plans,
    "issues": issues,
    "docs": docs,
    "links": links,
    "undocumented": lambda board: mapped(board.top["projects_to_document"], {
        "id": column("id"), "goal": column("goal"), "reviewed": column("reviewed_at"),
        "open_issues": count("open_issues"), "title": column("title")}),
    "activity": activity,
    "cancelled": cancelled,
}


def build(directory):
    """The data island as a dict: the keys of dashboard.sql in order, and `for_review` last when a
    project waits for human review. Stops the build (SystemExit) on a file it cannot trust."""
    if not os.path.isdir(directory):
        fail("%s is not a directory" % directory)
    board = Board(directory)
    document = {key: make(board) for key, make in KEYS.items()}
    if board.top["projects_for_human_review"]:
        document["for_review"] = for_review(board)
    return document


def dump(document):
    """One line of JSON with < > & escaped, ending in a newline."""
    line = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
    line = line.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return line + "\n"


def main():
    if len(sys.argv) != 2:
        fail("usage: dashboard-linear.py <directory of saved files>")
    line = dump(build(sys.argv[1]))
    sys.stdout.buffer.write(line.encode("utf-8"))


if __name__ == "__main__":
    main()
