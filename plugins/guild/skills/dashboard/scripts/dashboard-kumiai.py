#!/usr/bin/env python3
"""Assemble the dashboard's data island from Kumiai rows.

The Kumiai twin of dashboard.sql. It reads saved JSON files from one directory and prints ONE line
of JSON with the same keys and the same field names as dashboard.sql, so the page renders the same
on either backend:

    python3 -I dashboard-kumiai.py /tmp/guild-dash > /tmp/guild-data.json

Each file is the `rows` array of a read_view or list call, saved as it came back (a bare list, or
the whole result object with a `rows` list, both work). A missing file is an empty list, never null.
A file that is not valid JSON, or not a list of row objects, stops the build: nothing is printed on
stdout and the exit code is not zero, because an empty island would pass the `<` check and show a
board that lost a key. `<`, `>` and `&` are escaped as \\u003c, \\u003e and \\u0026 before the text
leaves this script, the same escape dashboard.sql does inside the engine. Standard library only.
Where a column is absent the field is "" (or 0 for a number).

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

KUMIAI 4.1 OR LATER ONLY (the contract has the project status `for-human-review`)
  When for_human_review.json is in the directory, the island gets ONE extra key, appended last, and
  every goals row gets one extra field, appended last. When the file is absent the output is exactly
  the output of 11.3.0: no new key, no new field.
  goals (extra last field): for_review     (the projects_for_review column of v_goal_progress; a
                                            missing column reads 0)
  for_review (extra last key): id goal priority waiting_since pull_request_url reviewed_at
                               documented_at sent_back_reason sent_back_at title
                               (the projects that wait for human review, oldest first, each with
                               the reason and time of its latest Send back, "" when it was never
                               sent back; a pull_request_url that does not start with https://, or
                               has a space or control character, comes out as "")

FILES READ (name.json in the directory, with the Kumiai call that makes each)
  brief                 read_view v_brief
  goals                 read_view v_goal_progress
  goals_complete        read_view v_goals_complete
  projects              read_view v_project_progress
  project_rows          list project              (approval, review and documentation columns)
  projects_ready        read_view v_projects_ready
  project_dependency    list project_dependency
  requirements          read_view v_requirement_progress
  plans                 list plan
  plan_capability       list plan_capability
  plan_dependency       list plan_dependency
  plan_waits            read_view v_plan_waits    (or plans_blocked.json, read_view v_plans_blocked)
  plans_stuck           read_view v_plans_stuck
  issues                list issue
  docs                  read_view v_doc_current
  links                 list knowledge_edge       (only doc to doc rows are used)
  undocumented          read_view v_projects_to_document
  activity              read_view v_recent_activity, limit 200
  cancel_events         list event, where {"verb": "cancelled"}, newest first (a payload is an
                        object or a JSON string: reason, cascaded, by)
  goal_rows             list goal                 (auto_close, which v_goal_progress does not carry)
  for_human_review      read_view v_projects_for_human_review   (Kumiai 4.1 or later only: save
                        the file only then; its presence is how this script knows)
  sent_back_events      list event, where {"verb": "sent-back"}, newest first (Kumiai 4.1 or later
                        only, optional: a payload is an object or a JSON string with a reason)

NOTES
  A project's stops are the open or in-progress `requirement` issues of issues.json. Plans are
  ordered by priority then id, issues by open first, severity, then id, as dashboard.sql orders
  them. A key the page does not know is never added: the island has the keys above and no others.
"""
import json
import os
import sys

SEVERITY_RANK = {"critical": 1, "major": 2, "minor": 3}
OPEN = ("open", "in-progress")


def fail(message):
    sys.exit("dashboard-kumiai: " + message)


def text(row, column):
    value = row.get(column)
    return "" if value is None else value


def number(row, column):
    return row.get(column) or 0


def load_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except json.JSONDecodeError as error:
        fail("%s is not valid JSON (%s)" % (path, error))
    except (OSError, UnicodeDecodeError) as error:
        fail("%s cannot be read (%s)" % (path, error))


class Rows:
    """The saved files of one directory. A missing file is an empty list."""

    def __init__(self, directory):
        self.directory = directory
        self.cache = {}

    def path(self, name):
        return os.path.join(self.directory, name + ".json")

    def exists(self, name):
        return os.path.exists(self.path(name))

    def get(self, name):
        if name not in self.cache:
            self.cache[name] = self.read(name)
        return self.cache[name]

    def read(self, name):
        if not self.exists(name):
            return []
        data = load_json(self.path(name))
        if isinstance(data, dict) and isinstance(data.get("rows"), list):
            data = data["rows"]
        if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
            fail("%s must hold a list of row objects (or an object with a rows list)" % self.path(name))
        return data


def mapped(rows, fields):
    """fields: output field -> function of the row."""
    return [{name: pick(row) for name, pick in fields.items()} for row in rows]


def column(name):
    return lambda row: text(row, name)


def count(name):
    return lambda row: number(row, name)


def joined(table, separator):
    return lambda row: separator.join(table.get(row.get("id"), []))


def grouped(rows, key, value):
    table = {}
    for row in rows:
        table.setdefault(row.get(key), []).append(text(row, value))
    return {k: sorted(v) for k, v in table.items()}


def projects(files):
    extra = {row.get("id"): row for row in files.get("project_rows")}
    ready = {row.get("id") for row in files.get("projects_ready")}
    stops = {}
    for row in files.get("issues"):
        if row.get("source") == "requirement" and row.get("status") in OPEN:
            stops[row.get("project_id")] = stops.get(row.get("project_id"), 0) + 1
    deps = grouped(files.get("project_dependency"), "project_id", "depends_on")

    def field(name):
        return lambda row: text(extra.get(row.get("id"), {}), name)

    return mapped(files.get("projects"), {
        "id": column("id"), "goal": column("goal_id"), "status": column("status"),
        "priority": count("priority"), "shape": column("shape"),
        "approved_by": field("approved_by"), "approved_at": field("approved_at"),
        "reviewed_by": field("reviewed_by"), "reviewed_at": field("reviewed_at"),
        "rounds": lambda row: number(extra.get(row.get("id"), {}), "review_rounds"),
        "documented": field("documented_at"),
        "reqs": count("requirements_total"), "reqs_done": count("requirements_done"),
        "reqs_cancelled": count("requirements_cancelled"),
        "open_issues": count("open_issues"), "after_done": column("after_done"),
        "stops": lambda row: stops.get(row.get("id"), 0),
        "ready": lambda row: 1 if row.get("id") in ready else 0,
        "depends_on": lambda row: " ".join(deps.get(row.get("id"), [])),
        "title": column("title")})


def plans(files):
    project_of = {row.get("id"): text(row, "project_id") for row in files.get("requirements")}
    needs = grouped(files.get("plan_capability"), "plan_id", "capability")
    deps = grouped(files.get("plan_dependency"), "plan_id", "depends_on")
    waits = files.get("plan_waits") or files.get("plans_blocked")
    wait = {row.get("plan_id") or row.get("id"): text(row, "wait") for row in waits}
    stuck = {}
    for row in files.get("plans_stuck"):
        stuck[row.get("id")] = stuck.get(row.get("id"), 0) + 1
    ordered = sorted(files.get("plans"), key=lambda r: (number(r, "priority") or 3,
                                                          text(r, "created_at"), text(r, "id")))
    return mapped(ordered, {
        "id": column("id"), "req": column("requirement_id"),
        "project": lambda row: project_of.get(row.get("requirement_id"), ""),
        "kind": column("kind"), "status": column("status"), "priority": count("priority"),
        "by": column("claimed_by"), "started": column("started_at"),
        "finished": column("finished_at"),
        "needs": lambda row: "+".join(needs.get(row.get("id"), [])),
        "wait": lambda row: wait.get(row.get("id"), ""),
        "stuck": lambda row: stuck.get(row.get("id"), 0),
        "depends_on": lambda row: " ".join(deps.get(row.get("id"), [])),
        "title": column("title")})


def issues(files):
    def order(row):
        return (0 if row.get("status") in OPEN else 1,
                SEVERITY_RANK.get(row.get("severity"), 4), text(row, "created_at"), text(row, "id"))

    return mapped(sorted(files.get("issues"), key=order), {
        "id": column("id"), "project": column("project_id"), "req": column("requirement_id"),
        "plan": column("plan_id"), "source": column("source"), "severity": column("severity"),
        "status": column("status"), "by": column("found_by"), "fix": column("fix_plan_id"),
        "fix_ref": column("fix_ref"), "file": column("file"), "line": count("line"),
        "created": column("created_at"), "title": column("title"), "body": column("body")})


def auto_close(files):
    """The goal switch as 0 or 1. It comes from `list goal` (goal_rows) or from the row itself."""
    rows = {row.get("id"): row for row in files.get("goal_rows")}

    def pick(row):
        value = row.get("auto_close", rows.get(row.get("id"), {}).get("auto_close"))
        return 0 if value in (False, 0, "0", "false") else 1

    return pick


def goals(files):
    fields = {
        "id": column("id"), "status": column("status"), "priority": count("priority"),
        "projects": count("projects_total"), "projects_done": count("projects_done"),
        "cancelled": count("projects_cancelled"), "auto_close": auto_close(files),
        "criteria": column("success_criteria"), "title": column("title")}
    if files.exists("for_human_review"):  # Kumiai 4.1 or later: one more field, appended last
        fields["for_review"] = count("projects_for_review")
    return mapped(files.get("goals"), fields)


def payload_of(row):
    value = row.get("payload")
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            value = {}
    return value if isinstance(value, dict) else {}


def safe_link(value):
    """A pull request address is shown as text and only when it is https. Else "" (never a
    javascript: or http: value, and never one with a space or a control character)."""
    if not isinstance(value, str) or not value.startswith("https://"):
        return ""
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return ""
    return value


def for_review(files):
    """The projects that wait for human review, each with its latest Send back (Kumiai 4.1+)."""
    latest = {}
    events = sorted(files.get("sent_back_events"), key=lambda r: (text(r, "ts"), number(r, "id")),
                    reverse=True)
    for row in events:
        if row.get("verb", "sent-back") != "sent-back":
            continue
        latest.setdefault(row.get("subject_id"), row)

    def reason(row):
        event = latest.get(row.get("id"))
        value = payload_of(event).get("reason") if event else ""
        return "" if value is None else str(value)

    return mapped(files.get("for_human_review"), {
        "id": column("id"), "goal": column("goal_id"), "priority": count("priority"),
        "waiting_since": column("waiting_since"),
        "pull_request_url": lambda row: safe_link(row.get("pull_request_url")),
        "reviewed_at": column("reviewed_at"), "documented_at": column("documented_at"),
        "sent_back_reason": reason,
        "sent_back_at": lambda row: text(latest.get(row.get("id"), {}), "ts"),
        "title": column("title")})


def cancelled(files):
    """The latest cancel event of each row that is still cancelled, newest first, with the reason.

    A row cancelled, reopened and cancelled again has two cancel events: only the newer one counts."""
    status_of = {}
    title_of = {}
    for kind, name in (("goal", "goals"), ("project", "projects"), ("requirement", "requirements")):
        for row in files.get(name):
            status_of[(kind, row.get("id"))] = row.get("status")
            title_of[(kind, row.get("id"))] = text(row, "title")
    for row in files.get("plans"):
        status_of[("plan", row.get("id"))] = row.get("status")
        title_of[("plan", row.get("id"))] = text(row, "title")
    events = sorted(files.get("cancel_events"), key=lambda r: (text(r, "ts"), number(r, "id")),
                    reverse=True)
    out = []
    seen = set()
    for row in events:
        key = (row.get("subject_type"), row.get("subject_id"))
        if row.get("verb", "cancelled") != "cancelled" or key in seen:
            continue
        seen.add(key)
        if status_of.get(key) != "cancelled":
            continue
        data = payload_of(row)
        out.append({"ts": text(row, "ts"), "actor": text(row, "actor"), "type": key[0],
                    "id": key[1], "title": title_of.get(key, ""),
                    "reason": text(data, "reason"), "with": data.get("cascaded") or {},
                    "by": text(data, "by")})
    return out[:200]


def links(files):
    rows = [row for row in files.get("links")
            if row.get("from_type") == "doc" and row.get("to_type") == "doc"]
    rows.sort(key=lambda r: (text(r, "from_id"), text(r, "rel"), text(r, "to_id")))
    return mapped(rows, {"from": column("from_id"), "rel": column("rel"), "to": column("to_id"),
                         "note": column("note"), "by": column("created_by")})


KEYS = {
    "brief": lambda files: mapped(files.get("brief"),
                                  {"fact": column("fact"), "value": column("value")}),
    "goals": goals,
    "goals_complete": lambda files: mapped(files.get("goals_complete"), {
        "id": column("id"), "auto_close": auto_close(files), "title": column("title")}),
    "projects": projects,
    "requirements": lambda files: mapped(files.get("requirements"), {
        "id": column("id"), "project": column("project_id"), "status": column("status"),
        "priority": count("priority"), "plans": count("plans_total"),
        "plans_done": count("plans_done"), "plans_cancelled": count("plans_cancelled"),
        "title": column("title")}),
    "plans": plans,
    "issues": issues,
    "docs": lambda files: mapped(files.get("docs"), {
        "slug": column("slug"), "project": column("project_id"), "title": column("title"),
        "kind": column("kind"), "status": column("status"), "author": column("author"),
        "tags": column("tags"), "edges": count("edges"), "created": column("created_at"),
        "updated": column("updated_at")}),
    "links": links,
    "undocumented": lambda files: mapped(files.get("undocumented"), {
        "id": column("id"), "goal": column("goal_id"), "reviewed": column("reviewed_at"),
        "open_issues": count("open_issues"), "title": column("title")}),
    "activity": lambda files: mapped(files.get("activity")[:200], {
        "ts": column("ts"), "actor": column("actor"), "verb": column("verb"),
        "type": column("subject_type"), "subject": column("subject_id"),
        "title": column("subject_title"), "phrase": column("phrase")}),
    "cancelled": cancelled,
}


def main():
    if len(sys.argv) != 2:
        fail("usage: dashboard-kumiai.py <directory of saved row files>")
    if not os.path.isdir(sys.argv[1]):
        fail("%s is not a directory" % sys.argv[1])
    files = Rows(sys.argv[1])
    document = {key: build(files) for key, build in KEYS.items()}
    if files.exists("for_human_review"):  # Kumiai 4.1 or later: the one extra key, last
        document["for_review"] = for_review(files)
    line = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
    line = line.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    sys.stdout.buffer.write((line + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
