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
Where a column is absent the field is "" (or 0 for a number): the server may not have it.

KEYS (the names the v11 dashboard.sql uses; the skill's Step 2 compares them)
  server: backend contract reviews criteria tags review_state
  brief: fact value
  goals: id status priority projects projects_done criteria title
  projects: id goal status priority shape approved_by reviewed_by rounds reqs reqs_done
            open_issues review title
  requirements: id project status priority plans_total plans_done title
  plans: id requirement project kind status priority claimed_by needs section wait stuck_issue
         started finished title
  plan_deps: plan depends_on
  proposals: id goal priority requirements plans stop_issues created title
  issues: id source severity status found_by plan requirement project fix_plan fix_ref file line
          created title body
  coverage: id area risk spec last notes
  docs: slug title kind status project author tags revisions edge_count created updated
  links: rel from_type from to_type to note by
  decisions: slug title status project created updated supersedes superseded_by
  reviews: kind id goal since open_issues criteria title
  activity: ts actor verb type subject title phrase

FILES READ (name.json in the directory; the Kumiai call that makes each is in the skill's Step 2)
  brief goals projects project_rows requirements plans plan_capability plan_deps proposals
  issues coverage docs links decisions activity: one file for the key of the same name.
    goals.json is `read_view v_goal_progress`; projects.json is `read_view v_project_progress`;
    project_rows.json is `list project` (it adds shape, approved_by, reviewed_by,
    review_rounds, merged by id); requirements.json is `read_view v_requirement_progress`;
    plans.json is `list plan`; plan_capability.json is `list plan_capability`; plan_deps.json is
    `list plan_dependency`; proposals.json is `read_view v_projects_proposed`; issues.json is
    `list issue`; coverage.json is `list coverage`; links.json is `list knowledge_edge`;
    decisions.json is `list doc` with kind decision, every status.
  plans_stuck, plans_running, plans_ready, plans_blocked: the four one-hop views behind
    plans.section. plans_blocked also gives each blocked plan its `wait`.
  projects_to_review, projects_to_document, goals_complete: the three views behind reviews.
  whoami.json: the `whoami` result, one object. Its `contract` is the version the page shows.

NOTES
  brief leaves out the facts that read the clock (generated_at, coverage_due).
  plans.section is the one-hop view a plan is in: stuck, running, ready, blocked, else done from
  the plan row, else other. A plan in two views takes the first of that list. A plan has no
  approval in v11, so there is no pending section: the project is what waits for the user, and
  it is listed under proposals.
  decisions come from decisions.json and the supersedes rows of links.json.
  server.backend is kumiai. reviews is 1 when any of the three review files exists. criteria,
  tags and review_state are 1 when a saved row has that column (success_criteria, tags,
  after_done), else 0.
"""
import json
import os
import sys

SKIPPED_FACTS = {"generated_at", "coverage_due"}
SECTION_VIEWS = (("stuck", "plans_stuck"), ("running", "plans_running"),
                 ("ready", "plans_ready"), ("blocked", "plans_blocked"))
REVIEW_FILES = (("complete", "goals_complete"), ("review", "projects_to_review"),
                ("document", "projects_to_document"))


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

    def whoami(self):
        if not self.exists("whoami"):
            return {}
        data = load_json(self.path("whoami"))
        if not isinstance(data, dict):
            fail("%s must hold one object" % self.path("whoami"))
        return data


def mapped(rows, fields):
    """fields: output field -> function of the row."""
    return [{name: pick(row) for name, pick in fields.items()} for row in rows]


def column(name):
    return lambda row: text(row, name)


def count(name):
    return lambda row: number(row, name)


def has_column(rows, name):
    return 1 if any(name in row for row in rows) else 0


def server(files):
    contract = files.whoami().get("contract")
    return [{
        "backend": "kumiai",
        "contract": "" if contract is None else str(contract),
        "reviews": 1 if any(files.exists(name) for _, name in REVIEW_FILES) else 0,
        "criteria": has_column(files.get("goals"), "success_criteria"),
        "tags": has_column(files.get("docs"), "tags"),
        "review_state": has_column(files.get("projects"), "after_done"),
    }]


def brief(files):
    rows = [row for row in files.get("brief") if row.get("fact") not in SKIPPED_FACTS]
    return mapped(rows, {"fact": column("fact"), "value": column("value")})


def plans(files):
    project_of = {row.get("id"): text(row, "project_id") for row in files.get("requirements")}
    needs = {}
    for row in files.get("plan_capability"):
        needs.setdefault(row.get("plan_id"), []).append(text(row, "capability"))
    waits = {row.get("id"): text(row, "wait") for row in files.get("plans_blocked")}
    stuck = {}
    for row in files.get("plans_stuck"):
        issue = text(row, "issue_id")
        if row.get("id") not in stuck or issue < stuck[row.get("id")]:
            stuck[row.get("id")] = issue
    in_view = {name: {row.get("id") for row in files.get(name)} for _, name in SECTION_VIEWS}

    def section(row):
        for label, name in SECTION_VIEWS:
            if row.get("id") in in_view[name]:
                return label
        if row.get("status") == "done":
            return "done"
        return "other"

    return mapped(files.get("plans"), {
        "id": column("id"),
        "requirement": column("requirement_id"),
        "project": lambda row: project_of.get(row.get("requirement_id"), ""),
        "kind": column("kind"),
        "status": column("status"),
        "priority": count("priority"),
        "claimed_by": column("claimed_by"),
        "needs": lambda row: "+".join(sorted(needs.get(row.get("id"), []))),
        "section": section,
        "wait": lambda row: waits.get(row.get("id"), ""),
        "stuck_issue": lambda row: stuck.get(row.get("id"), ""),
        "started": column("started_at"),
        "finished": column("finished_at"),
        "title": column("title"),
    })


def projects(files):
    extra = {row.get("id"): row for row in files.get("project_rows")}

    def field(name):
        return lambda row: text(extra.get(row.get("id"), {}), name)

    return mapped(files.get("projects"), {
        "id": column("id"), "goal": column("goal_id"), "status": column("status"),
        "priority": count("priority"), "shape": lambda row: text(row, "shape") or field("shape")(row),
        "approved_by": field("approved_by"), "reviewed_by": field("reviewed_by"),
        "rounds": lambda row: extra.get(row.get("id"), {}).get("review_rounds") or 0,
        "reqs": count("requirements_total"), "reqs_done": count("requirements_done"),
        "open_issues": count("open_issues"), "review": column("after_done"),
        "title": column("title")})


def decisions(files):
    supersedes, superseded_by = {}, {}
    for edge in files.get("links"):
        if edge.get("rel") == "supersedes" and edge.get("from_type") == "doc" \
                and edge.get("to_type") == "doc":
            supersedes.setdefault(edge.get("from_id"), set()).add(text(edge, "to_id"))
            superseded_by.setdefault(edge.get("to_id"), set()).add(text(edge, "from_id"))

    def joined(table):
        return lambda row: " ".join(sorted(table.get(row.get("slug"), set())))

    return mapped(files.get("decisions"), {
        "slug": column("slug"), "title": column("title"), "status": column("status"),
        "project": column("project_id"),
        "created": column("created_at"), "updated": column("updated_at"),
        "supersedes": joined(supersedes), "superseded_by": joined(superseded_by),
    })


def reviews(files):
    out = []
    for kind, name in REVIEW_FILES:
        out += mapped(files.get(name), {
            "kind": lambda row, kind=kind: kind,
            "id": column("id"),
            "goal": column("goal_id"),
            "since": lambda row: text(row, "done_at") or text(row, "reviewed_at"),
            "open_issues": count("open_issues"),
            "criteria": column("success_criteria"),
            "title": column("title"),
        })
    return out


KEYS = {
    "server": server,
    "brief": brief,
    "goals": lambda files: mapped(files.get("goals"), {
        "id": column("id"), "status": column("status"), "priority": count("priority"),
        "projects": count("projects_total"), "projects_done": count("projects_done"),
        "criteria": column("success_criteria"), "title": column("title")}),
    "projects": projects,
    "requirements": lambda files: mapped(files.get("requirements"), {
        "id": column("id"), "project": column("project_id"), "status": column("status"),
        "priority": count("priority"), "plans_total": count("plans_total"),
        "plans_done": count("plans_done"), "title": column("title")}),
    "plans": plans,
    "plan_deps": lambda files: mapped(files.get("plan_deps"), {
        "plan": column("plan_id"), "depends_on": column("depends_on")}),
    "proposals": lambda files: mapped(files.get("proposals"), {
        "id": column("id"), "goal": column("goal_id"), "priority": count("priority"),
        "requirements": count("requirements"), "plans": count("plans"),
        "stop_issues": count("stop_issues"), "created": column("created_at"),
        "title": column("title")}),
    "issues": lambda files: mapped(files.get("issues"), {
        "id": column("id"), "source": column("source"), "severity": column("severity"),
        "status": column("status"), "found_by": column("found_by"), "plan": column("plan_id"),
        "requirement": column("requirement_id"), "project": column("project_id"),
        "fix_plan": column("fix_plan_id"), "fix_ref": column("fix_ref"), "file": column("file"),
        "line": count("line"), "created": column("created_at"), "title": column("title"),
        "body": column("body")}),
    "coverage": lambda files: mapped(files.get("coverage"), {
        "id": column("id"), "area": column("area"), "risk": column("risk"),
        "spec": column("spec_path"), "last": column("last_inspected_at"),
        "notes": column("notes")}),
    "docs": lambda files: mapped(files.get("docs"), {
        "slug": column("slug"), "title": column("title"), "kind": column("kind"),
        "status": column("status"), "project": column("project_id"), "author": column("author"),
        "tags": column("tags"),
        "revisions": count("revisions"), "edge_count": count('edges'),
        "created": column("created_at"), "updated": column("updated_at")}),
    "links": lambda files: mapped(files.get("links"), {
        "rel": column("rel"), "from_type": column("from_type"), "from": column("from_id"),
        "to_type": column("to_type"), "to": column("to_id"), "note": column("note"),
        "by": column("created_by")}),
    "decisions": decisions,
    "reviews": reviews,
    "activity": lambda files: mapped(files.get("activity"), {
        "ts": column("ts"), "actor": column("actor"), "verb": column("verb"),
        "type": column("subject_type"), "subject": column("subject_id"),
        "title": column("subject_title"), "phrase": column("phrase")}),
}


def main():
    if len(sys.argv) != 2:
        fail("usage: dashboard-kumiai.py <directory of saved row files>")
    if not os.path.isdir(sys.argv[1]):
        fail("%s is not a directory" % sys.argv[1])
    files = Rows(sys.argv[1])
    document = {key: build(files) for key, build in KEYS.items()}
    line = json.dumps(document, ensure_ascii=False, separators=(",", ":"))
    line = line.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    sys.stdout.buffer.write((line + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
