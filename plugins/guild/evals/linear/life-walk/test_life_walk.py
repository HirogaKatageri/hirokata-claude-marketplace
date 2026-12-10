"""The life walk: one project through its whole life over MOCKED Linear rows (REQ-128 criteria 1 to 9).

This is the Linear counterpart of `evals/board/schema-check.sh`. The test keeps a small in-memory board (the rows of
`stages/00-base.json`, changed by the ordered edits of `stages/walk.json`), runs the helper script
`skills/warehouse/scripts/linear_board.py` on it at every stage with a fixed `now`, compares the WHOLE output with
`expected/<stage>.json` (so a new field fails), applies the roll-up `moves` the way `references/linear.md` 3.7
says (read, check that the status still equals `from`, write the status, write one move comment), runs the script
again and asserts that no move is left and no breach is found.

The life, in the order of the stages:

    01 draft -> 02 proposed (Backlog + label `proposed`) -> 03 approved (Planned, stamps, approved comment)
    -> 04 a plan claimed (roll-up starts requirement, project and goal) -> 05 the plan done
    -> 06 the requirement closes by roll-up -> 07 the last requirement closes, the project is done (Completed)
    -> 08 review recorded -> then two ways to finish:
       A  documented and Completed: the goal closes by roll-up;
       B  waiting for human review as the Project status `In Review` (no label): the roll-up moves nothing and the goal
          stays open; the owner then marks it done (Completed) or sends it back (In Progress and a comment that starts
          with `Send back:`).

Scenarios on top of the walk (criteria 4, 5 and 6, in `stages/scenarios.json`): cancelled work, a plan claimed in a
project that is not approved, and a reviewer who built a plan.

Mocked only: the test spawns the helper script and reads files under this folder. No network, no Linear, no Orca, no
write to disk. The expected files are written only when `LIFE_WALK_UPDATE_EXPECTED=1` is set (off by default); read
the new files by eye before you keep them.

Gaps a mock cannot cover: the real Linear words and shapes: `In Review` and the field `createdAt` were seen on
2026-12-10; `Completed` and `Canceled` were seen on the second run of 2026-12-10. Whether Linear really allows the moves of the walk is not tested.
The real move into `In Review` and back was made by the real run of 2026-12-10.

Mutation check by hand: copy a stage file or `linear_board.py` to a scratch folder, drop a reason comment (or break one
rule), and run with `LINEAR_TEST_BOARD_SCRIPT=<copy of the script>` or `LIFE_WALK_STAGES=<scratch stages folder>`: the
right test must fail.
"""
import copy
import json
import os
import re
import subprocess
import sys
import time
import unittest
from datetime import datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
LINEAR_DIR = os.path.abspath(os.path.join(HERE, ".."))
if LINEAR_DIR not in sys.path:
    sys.path.insert(0, LINEAR_DIR)

import linear_test_guard as guard  # noqa: E402

PLUGIN = guard.PLUGIN
SCRIPT = os.environ.get("LINEAR_TEST_BOARD_SCRIPT") or os.path.join(
    PLUGIN, "skills", "warehouse", "scripts", "linear_board.py")
SAMPLE = os.path.join(PLUGIN, "skills", "warehouse", "scripts", "fixtures", "linear-board-sample.json")
STAGES = os.environ.get("LIFE_WALK_STAGES") or os.path.join(HERE, "stages")
EXPECTED = os.path.join(HERE, "expected")
UPDATE = os.environ.get("LIFE_WALK_UPDATE_EXPECTED") == "1"
MAX_SECONDS = 30

# The words of 0.5 of linear.md (the defaults): the guild word to the Linear word, and back. `proposed` is a Backlog
# project with the label `proposed`; any other label is not read here.
PROJECT_WORDS = {"approved": "Planned", "in-progress": "In Progress", "for-human-review": "In Review",
                 "done": "Completed", "cancelled": "Canceled"}
ISSUE_WORDS = {"open": "Todo", "in-progress": "In Progress", "done": "Done", "cancelled": "Canceled"}
GOAL_WORDS = {"open": "Planned", "in-progress": "Active", "done": "Completed"}
LEVEL_LIST = {"requirement": "issues", "project": "projects", "goal": "initiatives"}


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def stamp(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")


# ----- the in-memory board ---------------------------------------------------------------------------

class Board:
    """The rows of one Linear team, as the JSON document of linear.md 1.8, and the edits that change them."""

    def __init__(self, data=None):
        self.data = copy.deepcopy(data) if data is not None else load(os.path.join(STAGES, "00-base.json"))
        self.comment_number = 0

    def clone(self):
        other = Board(self.data)
        other.comment_number = self.comment_number
        return other

    def row(self, list_name, row_id):
        for row in self.data[list_name]:
            if row["id"] == row_id:
                return row
        raise AssertionError("no row %s in %s" % (row_id, list_name))

    def add_comment(self, row, created_at, body):
        self.comment_number += 1
        row.setdefault("comments", []).append({"id": "cmt-%04d" % self.comment_number, "created_at": created_at, "body": body})

    def guild_word(self, level, row):
        status = row.get("status")
        if level == "project":
            if status == "Backlog":
                return "proposed" if "proposed" in row.get("labels", []) else "draft"
            reverse = {v: k for k, v in PROJECT_WORDS.items()}
        elif level == "goal":
            reverse = {v: k for k, v in GOAL_WORDS.items()}
        else:
            reverse = {v: k for k, v in ISSUE_WORDS.items()}
        return reverse[status]

    def apply_edit(self, edit):
        if "add_rows" in edit:
            for item in edit["add_rows"]:
                self.data[item["list"]].append(copy.deepcopy(item["row"]))
        if not (set(edit) - {"add_rows"}):
            return
        row = self.row(edit["list"], edit["id"])
        for key, value in edit.get("set", {}).items():
            row[key] = value
        for label in edit.get("labels_add", []):
            row.setdefault("labels", []).append(label)
        for label in edit.get("labels_remove", []):
            row["labels"].remove(label)
        if "record" in edit:
            row["description"] = set_record(row["description"], edit["record"])
        for rewrite in edit.get("rewrite_comments", []):
            for comment in row["comments"]:
                comment["body"] = comment["body"].replace(rewrite["find"], rewrite["replace"])
        for comment in edit.get("comments", []):
            self.add_comment(row, comment["created_at"], comment["body"])

    def apply_stage(self, stage):
        self.data["now"] = stage["now"]
        for edit in stage["edits"]:
            self.apply_edit(edit)

    def apply_moves(self, moves, now, test):
        """linear.md 3.7: for each move, read the row, check it still equals `from`, write the status, write one move
        comment. A move whose row changed is a failure here (the recipe skips and reports it)."""
        moment = parse_time(now)
        for number, move in enumerate(moves, start=1):
            level = move["level"]
            row = self.row(LEVEL_LIST[level], move["row"])
            test.assertEqual(self.guild_word(level, row), move["from"], "the row %s changed before its move" % move["row"])
            table = {"requirement": ISSUE_WORDS, "project": PROJECT_WORDS, "goal": GOAL_WORDS}[level]
            test.assertNotEqual(move["to"], "for-human-review", "the roll-up must never move a project into review")
            test.assertNotEqual(move["from"], "for-human-review", "the roll-up must never move a project out of review")
            row["status"] = table[move["to"]]
            at = stamp(moment + timedelta(seconds=number))
            self.add_comment(row, at[:-1] + ".000Z", "guild:move orchestrator %s %s -> %s" % (at, move["from"], move["to"]))


def set_record(description, fields):
    """Set fields of the Guild record at the end of a description (linear.md 1.5): one `key: value` line each."""
    for key, value in fields.items():
        pattern = re.compile(r"^%s:.*$" % re.escape(key), re.MULTILINE)
        if not pattern.search(description):
            raise AssertionError("the record has no line %s" % key)
        description = pattern.sub("%s: %s" % (key, value), description, count=1)
    return description


# ----- running the script ---------------------------------------------------------------------------

def run_script(board, env):
    done = subprocess.run([sys.executable, "-I", SCRIPT], input=json.dumps(board.data), capture_output=True, text=True,
                          env=env, timeout=20)
    return done


class Walk:
    """The whole walk: every stage of `common`, then the branches. Keeps each stdout so runs can be compared."""

    def __init__(self, test):
        self.test = test
        self.env = test.child_env()
        self.outputs = []              # (label, stdout) in run order, for the determinism test
        self.snapshots = {}            # stage name -> board after its moves were applied
        self.results = {}              # stage name -> (output before the moves, output after them or None)
        self.walk = load(os.path.join(STAGES, "walk.json"))
        self.run()

    def run_one(self, label, board):
        done = run_script(board, self.env)
        self.test.assertEqual(done.returncode, 0, "%s: exit %d: %s" % (label, done.returncode, done.stderr))
        self.outputs.append((label, done.stdout))
        return json.loads(done.stdout)

    def stage(self, board, stage):
        board.apply_stage(stage)
        before = self.run_one(stage["name"], board)
        board.apply_moves(before["moves"], stage["now"], self.test)
        after = self.run_one(stage["name"] + " (after the moves)", board) if before["moves"] else None
        self.results[stage["name"]] = (before, after)
        self.snapshots[stage["name"]] = board.clone()
        return board

    def run(self):
        board = Board()
        for stage in self.walk["common"]:
            self.stage(board, stage)
        end_of_common = board.clone()
        for name, stages in self.walk["branches"].items():
            if name == "send-back":
                continue
            branch = end_of_common.clone()
            for stage in stages:
                self.stage(branch, stage)
        branch = self.snapshots["B1-in-review"].clone()
        for stage in self.walk["branches"]["send-back"]:
            self.stage(branch, stage)

    def stage_names(self):
        return list(self.results)


_CACHE = {}


def the_walk(test):
    if "walk" not in _CACHE:
        _CACHE["walk"] = Walk(test)
    return _CACHE["walk"]


def expected_path(name):
    return os.path.join(EXPECTED, name + ".json")


def dump(value):
    return json.dumps(value, indent=1, ensure_ascii=False) + "\n"


class LifeWalkCase(guard.GuardedTestCase):
    def walk(self):
        return the_walk(self)


# ----- criteria 1, 2 and 3: the stages, the moves and the validate checks -----------------------------

class TestTheWalk(LifeWalkCase):
    def test_every_stage_output_equals_the_stored_whole_output(self):
        walk = self.walk()
        for name, (before, after) in walk.results.items():
            record = {"stage": name, "output": before}
            if after is not None:
                record["after_the_moves"] = after
            path = expected_path(name)
            if UPDATE:
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(dump(record))
                continue
            self.assertTrue(os.path.exists(path), "no expected file for %s (run once with LIFE_WALK_UPDATE_EXPECTED=1)" % name)
            self.assertEqual(record, load(path), "the output of stage %s is not the stored one" % name)

    def test_there_is_one_expected_file_for_each_stage_and_no_other(self):
        names = sorted(os.path.splitext(name)[0] for name in os.listdir(EXPECTED) if name.endswith(".json"))
        self.assertEqual(names, sorted(self.walk().stage_names()))

    def test_the_stages_are_the_life_of_a_project_in_order(self):
        self.assertEqual(self.walk().stage_names(), [
            "01-draft", "02-proposed", "03-approved", "04-plan-claimed", "05-plan-done", "06-requirement-closes",
            "07-last-requirement-closes", "08-review-recorded", "A1-documented", "B1-in-review", "B2-owner-marks-done",
            "S1-owner-sends-back"])

    def test_after_the_moves_are_applied_no_move_is_left(self):
        for name, (before, after) in self.walk().results.items():
            if after is not None:
                self.assertEqual(after["moves"], [], "stage %s: a move is listed again after it was applied" % name)

    def test_every_stage_has_no_breach_when_there_is_no_move_waiting_and_after_the_moves(self):
        for name, (before, after) in self.walk().results.items():
            settled = after if after is not None else before
            self.assertEqual({key: value for key, value in settled["breaches"].items() if value}, {}, name)
            self.assertTrue(settled["ok"], name)

    def test_a_breach_before_the_moves_is_only_a_roll_up_that_waits_to_be_applied(self):
        # linear_board.py header: "A roll-up that waits to be applied shows here and in `moves` at once."
        for name, (before, after) in self.walk().results.items():
            for invariant, lines in before["breaches"].items():
                if lines:
                    self.assertEqual(invariant, "G5", "stage %s: %s" % (name, lines))
                    self.assertIsNotNone(after, "stage %s has a G5 breach and no move to apply" % name)

    def test_the_moves_of_each_stage_are_the_roll_up_the_page_describes(self):
        moves = {name: [(m["row"], m["from"], m["to"]) for m in before["moves"]] for name, (before, after) in self.walk().results.items()}
        self.assertEqual(moves["01-draft"], [])
        self.assertEqual(moves["02-proposed"], [])
        self.assertEqual(moves["03-approved"], [])
        self.assertEqual(moves["04-plan-claimed"], [("ENG-1", "open", "in-progress"), ("P-ENG-1", "approved", "in-progress"),
                                                    ("Walk the export", "open", "in-progress")])
        self.assertEqual(moves["05-plan-done"], [])
        self.assertEqual(moves["06-requirement-closes"], [("ENG-1", "in-progress", "done")])
        self.assertEqual(moves["07-last-requirement-closes"], [("ENG-2", "open", "done"), ("P-ENG-1", "in-progress", "done")])
        self.assertEqual(moves["08-review-recorded"], [])
        self.assertEqual(moves["A1-documented"], [("Walk the export", "in-progress", "done")])
        self.assertEqual(moves["B1-in-review"], [])
        self.assertEqual(moves["B2-owner-marks-done"], [("Walk the export", "in-progress", "done")])
        self.assertEqual(moves["S1-owner-sends-back"], [])

    def test_the_lists_follow_the_life(self):
        results = self.walk().results
        out = lambda name: results[name][0]
        self.assertEqual([p["id"] for p in out("01-draft")["projects_to_propose"]], ["P-ENG-1"])
        self.assertEqual([p["id"] for p in out("02-proposed")["projects_proposed"]], ["P-ENG-1"])
        self.assertEqual([p["id"] for p in out("03-approved")["projects_ready"]], ["P-ENG-1"])
        self.assertEqual([p["id"] for p in out("03-approved")["plans_ready"]], ["ENG-3", "ENG-5"])       # two plans ready at once, in this order
        self.assertEqual([p["id"] for p in out("03-approved")["plans_blocked"]], ["ENG-4"])
        self.assertEqual([p["id"] for p in out("04-plan-claimed")["plans_running"]], ["ENG-3"])
        self.assertIn("ENG-4", [p["id"] for p in out("05-plan-done")["plans_ready"]])
        self.assertEqual([p["id"] for p in out("07-last-requirement-closes")["projects_to_review"]], [])
        self.assertEqual([p["id"] for p in results["07-last-requirement-closes"][1]["projects_to_review"]], ["P-ENG-1"])
        self.assertEqual([p["id"] for p in out("08-review-recorded")["projects_to_document"]], ["P-ENG-1"])
        self.assertEqual([g["id"] for g in out("A1-documented")["goals_complete"]], ["Walk the export"])

    def test_the_finish_as_done_branch_closes_the_goal_and_the_human_review_branch_does_not(self):
        results = self.walk().results
        done_goal = self.walk().snapshots["A1-documented"].row("initiatives", "Walk the export")
        self.assertEqual(done_goal["status"], "Completed")
        in_review = self.walk().snapshots["B1-in-review"]
        self.assertEqual(in_review.row("initiatives", "Walk the export")["status"], "Active")
        self.assertEqual(in_review.row("projects", "P-ENG-1")["status"], "In Review")
        self.assertEqual(in_review.row("projects", "P-ENG-1")["labels"], [])
        self.assertEqual([p["id"] for p in results["B1-in-review"][0]["projects_for_human_review"]], ["P-ENG-1"])
        self.assertEqual(results["B1-in-review"][0]["moves"], [])
        self.assertEqual(self.walk().snapshots["B2-owner-marks-done"].row("initiatives", "Walk the export")["status"], "Completed")

    def test_the_roll_up_never_moves_a_project_into_or_out_of_in_review(self):
        for name, (before, after) in self.walk().results.items():
            for output in (before, after):
                for move in (output or {}).get("moves", []):
                    self.assertNotIn("for-human-review", (move["from"], move["to"]), name)
        # The branch holds the project in review for a whole stage without a move for it.
        review = self.walk().results["B1-in-review"][0]
        self.assertEqual([m for m in review["moves"] if m["row"] == "P-ENG-1"], [])

    def test_a_project_sent_back_is_listed_with_its_reason_and_nothing_moves(self):
        sent = self.walk().results["S1-owner-sends-back"][0]
        self.assertEqual([(p["id"], p["reason"]) for p in sent["projects_sent_back"]],
                         [("P-ENG-1", "the export file has no header row")])
        self.assertEqual(sent["projects_for_human_review"], [])
        self.assertEqual(sent["moves"], [])

    def test_the_old_label_for_human_review_is_nowhere_in_the_walk(self):
        # Design note 1: the label is gone. A waiting project is the Project status In Review.
        for name, board in self.walk().snapshots.items():
            for list_name in ("initiatives", "projects", "issues"):
                for row in board.data[list_name]:
                    self.assertNotIn("for-human-review", row.get("labels", []), "%s: %s" % (name, row["id"]))
        for path in sorted(os.listdir(STAGES)):
            with open(os.path.join(STAGES, path), encoding="utf-8") as handle:
                text = handle.read()
            self.assertNotIn('"labels_add": ["for-human-review"', text)
            self.assertNotIn('"labels": ["for-human-review"', text)


# ----- criterion 7: determinism ---------------------------------------------------------------------

class TestDeterminism(LifeWalkCase):
    def test_two_walks_give_the_same_bytes_at_every_run(self):
        first = self.walk().outputs
        second = Walk(self).outputs
        self.assertEqual([label for label, _ in first], [label for label, _ in second])
        for (label, one), (_, two) in zip(first, second):
            self.assertEqual(one, two, "the output of %s changed between two runs" % label)

    def test_the_same_board_twice_gives_the_same_bytes(self):
        board = self.walk().snapshots["08-review-recorded"]
        env = self.child_env()
        self.assertEqual(run_script(board, env).stdout, run_script(board, env).stdout)

    def test_the_time_of_the_run_is_the_given_now_not_the_clock(self):
        for name, (before, after) in self.walk().results.items():
            stage = [s for s in self.walk().walk["common"] + [s for b in self.walk().walk["branches"].values() for s in b]
                     if s["name"] == name][0]
            self.assertEqual(before["generated_at"], stage["now"])


# ----- criterion 8: the stage fixtures follow the input shape of linear.md 1.8 -----------------------

TIME = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?Z$")
RELATION_TYPES = {"blocks", "blocked-by", "related", "duplicate"}


def shape_problems(data, sample):
    """Required keys and types of linear.md 1.8 (the tables `The input` and the fields of each row), and no key the
    sample fixture of the script does not hold (it holds every key and field)."""
    problems = []
    if data.get("schema") != 1 or isinstance(data.get("schema"), bool):
        problems.append("schema must be the integer 1")
    if not isinstance(data.get("team"), str) or not data["team"]:
        problems.append("team must be a non-empty string")
    for key in ("initiatives", "projects", "issues", "documents"):
        if not isinstance(data.get(key), list):
            problems.append("%s must be a list" % key)
    for key in data:
        if key not in sample:
            problems.append("unknown top-level key %s" % key)
    if "now" in data and not TIME.match(data["now"]):
        problems.append("now is not a time")
    for list_name in ("initiatives", "projects", "issues", "documents"):
        known = set()
        for row in sample[list_name]:
            known |= set(row)
        seen = set()
        for row in data.get(list_name, []):
            where = "%s %s" % (list_name, row.get("id"))
            if not isinstance(row.get("id"), str):
                problems.append("%s: id must be a string" % where)
            if row.get("id") in seen:
                problems.append("%s: id repeated" % where)
            seen.add(row.get("id"))
            for key in row:
                if key not in known:
                    problems.append("%s: field %s is not in the shape of 1.8" % (where, key))
            for key in ("created_at", "updated_at", "completed_at"):
                if key in row and not TIME.match(row[key]):
                    problems.append("%s: %s is not a time" % (where, key))
            if "labels" in row and not (isinstance(row["labels"], list) and all(isinstance(x, str) for x in row["labels"])):
                problems.append("%s: labels must be a list of names" % where)
            for comment in row.get("comments", []):
                if not isinstance(comment.get("body"), str):
                    problems.append("%s: a comment has no body" % where)
                if not TIME.match(str(comment.get("created_at"))):
                    problems.append("%s: a comment has no readable created_at" % where)
            for relation in row.get("relations", []):
                if relation.get("type") not in RELATION_TYPES or not isinstance(relation.get("issue"), str):
                    problems.append("%s: a relation is not {type, issue}" % where)
    return problems


class TestFixtureConformance(LifeWalkCase):
    def test_the_base_and_every_board_of_the_walk_follow_the_input_shape(self):
        sample = load(SAMPLE)
        self.assertEqual(shape_problems(load(os.path.join(STAGES, "00-base.json")), sample), [])
        for name, board in self.walk().snapshots.items():
            self.assertEqual(shape_problems(board.data, sample), [], name)

    def test_the_shape_check_notices_a_bad_board(self):
        sample = load(SAMPLE)
        board = load(os.path.join(STAGES, "00-base.json"))
        board["schema"] = 2
        board["issues"][0]["createdAt"] = "x"
        board["issues"].append(copy.deepcopy(board["issues"][0]))
        board["projects"][0]["comments"] = [{"id": "c", "body": "guild:log a 2026-12-10T08:00:00Z x"}]
        board["issues"][2]["relations"] = [{"type": "waits-for", "issue": "ENG-1"}]
        found = " | ".join(shape_problems(board, sample))
        for word in ("schema must be", "createdAt is not in the shape", "id repeated", "no readable created_at", "not {type, issue}"):
            self.assertIn(word, found.replace("field createdAt is not in the shape of 1.8", "createdAt is not in the shape"))

    def test_the_fixture_files_hold_no_label_for_human_review_and_only_known_edit_keys(self):
        walk = load(os.path.join(STAGES, "walk.json"))
        allowed = {"list", "id", "set", "labels_add", "labels_remove", "record", "comments", "add_rows", "rewrite_comments"}
        stages = walk["common"] + [s for b in walk["branches"].values() for s in b]
        for stage in stages:
            for edit in stage["edits"]:
                self.assertLessEqual(set(edit), allowed, stage["name"])


# ----- criteria 4, 5 and 6: the scenarios ----------------------------------------------------------

def scenario_board(test, scenario):
    walk = the_walk(test)
    board = walk.snapshots[scenario["from"]].clone()
    for edit in scenario["edits"]:
        board.apply_edit(edit)
    board.data["now"] = scenario["now"]
    return board


def breach_lines(output, invariant):
    return [(line["breach"], line["row"]) for line in output["breaches"][invariant]]


class TestScenarios(LifeWalkCase):
    def scenarios(self):
        return load(os.path.join(STAGES, "scenarios.json"))["scenarios"]

    def run_scenario(self, name):
        scenario = self.scenarios()[name]
        board = scenario_board(self, scenario)
        done = run_script(board, self.child_env())
        self.assertEqual(done.returncode, 0, "the script must exit normally: " + done.stderr)
        return json.loads(done.stdout), board

    # criterion 4: cancelled work
    def test_a_cancelled_plan_with_a_reason_closes_nothing_by_itself(self):
        output, board = self.run_scenario("plan-cancelled-with-reason")
        self.assertEqual(output["moves"], [])
        self.assertTrue(output["ok"], output["breaches"])

    def test_a_cancelled_plan_counts_as_finished_only_beside_a_done_plan(self):
        output, board = self.run_scenario("one-plan-done-one-cancelled")
        self.assertEqual([(m["row"], m["from"], m["to"]) for m in output["moves"]], [("ENG-1", "in-progress", "done")])

    def test_a_requirement_with_only_cancelled_plans_does_not_close(self):
        output, board = self.run_scenario("requirement-with-only-cancelled-plans")
        self.assertEqual([m for m in output["moves"] if m["row"] == "ENG-1"], [])
        self.assertTrue(any(row == "ENG-1" for breach, row in breach_lines(output, "C1.a")), output["breaches"]["C1.a"])

    def test_a_cancelled_requirement_beside_a_done_one_lets_the_project_finish(self):
        output, board = self.run_scenario("requirement-cancelled-beside-a-done-one")
        self.assertEqual([(m["row"], m["from"], m["to"]) for m in output["moves"]], [("P-ENG-1", "in-progress", "done")])

    def test_a_project_whose_requirements_are_all_cancelled_does_not_finish_and_its_goal_does_not_close(self):
        output, board = self.run_scenario("all-requirements-cancelled")
        self.assertEqual([m for m in output["moves"] if m["level"] in ("project", "goal")], [])
        self.assertEqual(output["goals_complete"], [])

    def test_a_cancelled_project_is_never_moved_and_never_closes_the_goal(self):
        output, board = self.run_scenario("project-cancelled")
        self.assertEqual(output["moves"], [])
        self.assertEqual(output["goals_complete"], [])
        self.assertTrue(output["ok"], output["breaches"])

    def test_a_cancel_with_no_reason_comment_is_a_breach_for_each_cancelled_level(self):
        output, board = self.run_scenario("cancelled-without-reason")
        self.assertEqual(sorted(breach_lines(output, "G9")),
                         [("cancelled-no-reason", "ENG-1"), ("cancelled-no-reason", "ENG-3"),
                          ("cancelled-no-reason", "ENG-4"), ("cancelled-no-reason", "P-ENG-1")])

    def test_a_cancel_whose_reason_comment_is_blank_is_a_breach_too(self):
        output, board = self.run_scenario("cancelled-with-blank-reason")
        self.assertEqual(breach_lines(output, "G9"), [("cancelled-no-reason", "ENG-3")])

    def test_a_cancelled_parent_with_a_live_child_is_a_breach(self):
        output, board = self.run_scenario("cancelled-parent-live-child")
        self.assertEqual(breach_lines(output, "G5"), [("cancelled-parent-live-child", "ENG-1")] * 2)
        self.assertEqual(sorted(line["detail"] for line in output["breaches"]["G5"]), ["ENG-3", "ENG-4"])

    # criterion 5
    def test_a_plan_claimed_while_the_project_is_only_proposed_is_a_breach_naming_the_plan(self):
        output, board = self.run_scenario("plan-claimed-before-approval")
        self.assertEqual(sorted(breach_lines(output, "G6")), [("plan-moved-in-unapproved-project", "ENG-3"), ("plan-out-of-turn", "ENG-3")])
        self.assertIn("proposed", [line["detail"] for line in output["breaches"]["G6"] if line["breach"] == "plan-out-of-turn"][0])
        self.assertFalse(output["ok"])

    def test_a_plan_claimed_in_a_draft_project_is_a_breach_naming_the_plan(self):
        output, board = self.run_scenario("plan-claimed-in-a-draft")
        self.assertEqual(sorted(breach_lines(output, "G6")), [("plan-moved-in-unapproved-project", "ENG-3"), ("plan-out-of-turn", "ENG-3")])
        self.assertFalse(output["ok"])

    # criterion 6
    def test_a_reviewer_who_built_a_plan_is_a_breach_with_its_rows(self):
        output, board = self.run_scenario("reviewer-built-a-plan")
        self.assertEqual(sorted(breach_lines(output, "G7")), [("builder-named-reviewer", "ENG-3"), ("reviewer-built-a-plan", "P-ENG-1")])
        built = [line for line in output["breaches"]["G7"] if line["breach"] == "reviewer-built-a-plan"][0]
        self.assertEqual(built["detail"], "reviewer ENG-3")
        self.assertFalse(output["ok"])

    def test_a_reviewer_who_is_not_named_reviewer_is_a_breach_beside_the_plans_he_built(self):
        output, board = self.run_scenario("reviewer-is-a-builder")
        self.assertEqual(sorted(breach_lines(output, "G7")),
                         [("reviewer-built-a-plan", "P-ENG-1")] * 3 + [("reviewer-is-not-a-reviewer", "P-ENG-1")])

    def test_every_scenario_is_used_and_starts_from_a_stage_of_the_walk(self):
        walk = self.walk()
        used = set()
        for name, scenario in self.scenarios().items():
            self.assertIn(scenario["from"], walk.snapshots, name)
            used.add(name)
        with open(__file__, encoding="utf-8") as handle:
            source = handle.read()
        for name in used:
            self.assertIn('"%s"' % name, source, "scenario %s is not run by any test" % name)


# ----- criterion 9: network free and fast ---------------------------------------------------------

class TestNetworkFreeAndFast(LifeWalkCase):
    def test_the_whole_walk_runs_in_under_thirty_seconds(self):
        started = time.monotonic()
        walk = Walk(self)
        elapsed = time.monotonic() - started
        self.assertLess(elapsed, MAX_SECONDS)
        self.assertGreater(len(walk.outputs), 12)

    def test_the_test_only_spawns_the_helper_script_and_reads_files_of_this_folder(self):
        with open(__file__, encoding="utf-8") as handle:
            lines = handle.readlines()
        imports = [line.strip() for line in lines if line.startswith(("import ", "from "))]
        for word in ("sock" + "et", "url" + "lib", "ht" + "tp", "req" + "uests"):
            self.assertEqual([line for line in imports if re.search(r"\b%s\b" % word, line)], [])
        self.assertTrue(any("subprocess" in line for line in imports))

    def test_no_orca_was_run_by_the_walk(self):
        self.walk()
        self.assertOrcaNotRun()


if __name__ == "__main__":
    unittest.main()
