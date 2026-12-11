#!/usr/bin/env python3
"""linear-setup-check.py: decide whether a Linear board is ready, from answers the session gathered.

This is the one place that holds the setup check of section 0.6 of `references/linear.md`, and the
messages of its table. Standard library only. The script makes no call at all: it never runs
`orca`, never reaches Linear, never reads a file. The session makes each read that this script asks
for, adds the answer to a JSON object, and runs the script again, until it prints `stop` or `pass`.

    python3 -I linear-setup-check.py --json - <<'ANSWERS'
    <the answers gathered so far, as JSON on one line>
    ANSWERS

The answers come on standard input only, through a quoted heredoc: an argument form would break the
shell quoting when a Linear value holds a single quote.

The input is one JSON object. Keys, in the order of the steps:

    config            required. {"team": "ENG", "status_todo": "Todo", "status_in_progress": "In Progress",
                      "status_done": "Done", "status_canceled": "Canceled",
                      "status_project_in_review": "In Review", "label_project_proposed": "proposed"}
                      Only `team` is required. A name that is left out takes its default.
    orca              step a and b. {"found": true|false, "version": "1.4.267" (optional),
                      "team_list": {"ok": true, "teams": [{"key": "ENG", "name": "Engineering"}]}
                                 | {"ok": false, "error": "..."}}
    mcp               step c and d. {"prefixes": {"<prefix>": {"team_list": {"ok": true, "teams": [...]}
                                 | {"ok": false, "error": "..."}}}}  (no prefix with a Linear tool: {})
    initiatives       accepted and ignored. Initiatives are not a step: only a create proves them.
    team_states       step f. ["Backlog", "Todo", ...] or {"ok": true, "states": [...]} or
                      {"ok": false, "error": "..."}
    project_statuses  step g. a list of names, or null when no tool reads them (the usual case).
    project_labels    step g. a list of names, or null when no tool reads them.

It prints one line, or several lines of one kind, and exits with one code:

    ask <step>                 exit 3   the next read to make (the page says which call answers it)
    stop <step> <message>      exit 1   a step that failed, and what is missing
    skip <step> <message>      (with a stop) a step that was not made, and why
    pass <line>                exit 0   the board is ready; the line names the team, the prefix in use
                                        and the points that are not proven or not checked

A stop is one line, with these exceptions. Checks a, b and c do not depend on each other's results
(b needs the orca command of a, and c is independent), so all of them that can run are made and every
failure is named together, one `stop` line each, in the order a, b, c. Step f prints one `stop` line for
each missing status, and step g one for each of its two failures. A step whose input failed is not
made: a `skip` line says so, after the stop lines (b needs a, d needs the team lists of b and c, f needs
the team that d confirmed). The steps after a stop are not made.

Usage errors (input that is not JSON, not an object, or has a key of the wrong shape) print one line
on standard error, print nothing on standard output and exit 2.

The steps run in a fixed order, a to g (there is no step e: Initiatives are proven only by a create,
and the first-create recipe says the `e` message once). The script asks for a step only when every
earlier step passed, so a later read is never made on a base that already failed. A point that cannot be
read (a null for step g) is printed as not checked and never passed as if it had been read. Nothing is
written anywhere: the check only reads.
"""
import json
import sys

DEFAULT_NAMES = {
    "status_todo": "Todo",
    "status_in_progress": "In Progress",
    "status_done": "Done",
    "status_canceled": "Canceled",
    "status_project_in_review": "In Review",
    "label_project_proposed": "proposed",
}
STATUS_KEYS = ("status_todo", "status_in_progress", "status_done", "status_canceled")
PROJECT_LABEL_KEYS = ("label_project_proposed",)
# The Project statuses of a Linear workspace that step g compares, besides the configured In Review name.
PROJECT_STATUSES = ("Backlog", "Planned", "In Progress", "Completed", "Canceled")

# The messages of the table of section 0.6. The page quotes these strings word for word. The words of
# a, b, c, d, e and f are the ones of the requirement of the check-in skill (REQ-131, criterion 5).
MESSAGES = {
    "a": "Orca is not installed: the Linear backend needs the orca command.",
    "b": 'Orca is installed but Linear is not connected: "orca linear team list" returned no team.'
         " Connect Linear in Orca.",
    "b_version": " Orca version: <version>. An Orca that is too old has no `orca linear`: update Orca.",
    "c": "The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp.",
    "c_prefixes": " Prefixes tried: <prefixes>.",
    "d": 'Team "<KEY>" from .guild/config.yaml was not found in Linear. Teams found: <teams>.',
    "d_mismatch": 'Team "<KEY>" is in the Orca team list but not in the Linear MCP team list, so Orca and'
                  " the Linear MCP server may be signed in to different Linear accounts. Orca teams: <teams>."
                  " Linear MCP teams by prefix: <mcp teams>. Sign in to the same account in both.",
    "d_many": 'Team "<KEY>" is in the team list of more than one Linear MCP prefix: <prefixes>.'
              " Use one prefix: remove the server that does not belong.",
    # Not a stop and not a step of this script (REQ-131, criterion 6): the first-create recipe says it
    # once, when the create of an Initiative is refused because the workspace plan has none.
    "e": "Initiatives are not available in this Linear workspace: goals will be kept as a label instead.",
    "f": 'Team "<KEY>" has no status "<name>" that the guild needs.',
    "f_read": 'Could not read the statuses of team "<KEY>": <error>.'
              " Run the check again when `orca linear team states --team <KEY>` works.",
    "g": "Linear Projects lack these statuses: <missing>. Add them in the Linear workspace settings.",
    # The one place that holds this message. Step g prints it when the Project statuses were read and the
    # name is missing. The recipe that sets In Review (4.14) quotes it when that write is refused or the
    # status is unknown. The run of 2026-12-10 saw only the generic refusal of Linear, not this text.
    "in_review": "The workspace has no Project status named '<status>'. Add it in Linear: Settings,"
                 " Projects, Project statuses, add '<status>' in the In Progress group. Then run again.",
    "skip_b": 'Skipped: "orca linear team list" needs the orca command, which was not found.',
    "skip_d": "Skipped: the team check needs the team list of Orca and of the Linear MCP server,"
              " and a check before it failed.",
    "skip_f": "Skipped: the status check needs the team, and the team was not confirmed.",
    "pass": "team <KEY>; prefix <prefix>",
    "pass_not_proven": "not proven: initiatives (only a create proves them)",
    "pass_in_review": "not proven: Project status '<status>' (only the first move into review proves it, recipe 4.14)",
    "pass_not_checked": "not checked: <points>",
    "pass_to_create": "project labels to create: <labels>",
}


class BadInput(Exception):
    """The answers are not in the shape this script reads: a usage error, exit 2."""


def need(condition, text):
    if not condition:
        raise BadInput(text)


def names_of(teams, where):
    """The team keys of a team list: objects with a key, or plain keys."""
    need(isinstance(teams, list), where + ".teams must be a list")
    keys = []
    for team in teams:
        if isinstance(team, dict) and isinstance(team.get("key"), str):
            keys.append(team["key"])
        elif isinstance(team, str):
            keys.append(team)
        else:
            raise BadInput(where + ".teams holds an item with no key")
    return keys


def read_team_list(value, where):
    """Return (ok, keys, error) for a team list answer."""
    need(isinstance(value, dict) and isinstance(value.get("ok"), bool), where + " must be an object with ok")
    if value["ok"]:
        return True, names_of(value.get("teams", []), where), ""
    return False, [], str(value.get("error", ""))


def joined(items):
    return ", ".join(items) if items else "none"


def one_line(value):
    """A value from a tool as one line: every run of whitespace (newline, tab, repeated spaces) is one space.

    An error text with a newline must not print a second line, for example a fake `pass` line."""
    return " ".join(value.split())


def fill(text, **values):
    """Put values into a message. Every value comes through here, so none can break the one-line shape."""
    for name, value in values.items():
        text = text.replace("<" + name + ">", one_line(value))
    return text


def decide(answers):
    """Return (exit code, text) for the answers gathered so far. The text is one line, or several."""
    need(isinstance(answers, dict), "the answers must be a JSON object")
    config = answers.get("config")
    need(isinstance(config, dict), "config is required: an object with the team")
    team = config.get("team")
    need(isinstance(team, str) and team.strip() != "", "config.team is required")
    names = dict(DEFAULT_NAMES)
    for key in DEFAULT_NAMES:
        if key in config:
            need(isinstance(config[key], str) and config[key] != "", "config." + key + " must be text")
            names[key] = config[key]

    stops = []  # the stop lines of checks a, b and c, in that order
    skips = []  # the skip lines that follow them

    # Step a: Orca installed.
    if "orca" not in answers:
        return 3, "ask a"
    orca = answers["orca"]
    need(isinstance(orca, dict) and isinstance(orca.get("found"), bool), "orca must be an object with found")
    orca_teams = None
    if not orca["found"]:
        stops.append("stop a " + MESSAGES["a"])
        skips.append("skip b " + MESSAGES["skip_b"])
    else:
        # Step b: Orca has Linear connected and lists at least one team.
        if "team_list" not in orca:
            return 3, "ask b"
        ok, keys, _error = read_team_list(orca["team_list"], "orca.team_list")
        if ok and keys:
            orca_teams = keys
        else:
            message = MESSAGES["b"]
            version = orca.get("version")
            if isinstance(version, str) and version:
                message += fill(MESSAGES["b_version"], version=version)
            stops.append("stop b " + message)

    # Step c: the Linear MCP server is signed in under at least one prefix. It does not need a or b.
    if "mcp" not in answers:
        return 3, "ask c"
    mcp = answers["mcp"]
    need(isinstance(mcp, dict) and isinstance(mcp.get("prefixes"), dict), "mcp must be an object with prefixes")
    signed_in = {}
    for prefix, answer in mcp["prefixes"].items():
        need(isinstance(answer, dict) and "team_list" in answer, "mcp.prefixes." + prefix + " needs a team_list")
        ok, keys, _error = read_team_list(answer["team_list"], "mcp.prefixes." + prefix + ".team_list")
        if ok:
            signed_in[prefix] = keys
    if not signed_in:
        message = MESSAGES["c"]
        if mcp["prefixes"]:
            message += fill(MESSAGES["c_prefixes"], prefixes=joined(sorted(mcp["prefixes"])))
        stops.append("stop c " + message)

    if stops:
        # The checks that need the team lists or the team are not made, and the lines say so.
        skips.append("skip d " + MESSAGES["skip_d"])
        skips.append("skip f " + MESSAGES["skip_f"])
        return 1, "\n".join(stops + skips)

    # Step d: the configured team exists, in Orca and in exactly one MCP prefix.
    if team not in orca_teams:
        return 1, "\n".join(["stop d " + fill(MESSAGES["d"], KEY=team, teams=joined(orca_teams)),
                             "skip f " + MESSAGES["skip_f"]])
    holding = sorted(prefix for prefix, keys in signed_in.items() if team in keys)
    if not holding:
        by_prefix = "; ".join(prefix + ": " + joined(keys) for prefix, keys in sorted(signed_in.items()))
        return 1, "\n".join(["stop d " + fill(MESSAGES["d_mismatch"], KEY=team, teams=joined(orca_teams),
                                              **{"mcp teams": by_prefix}),
                             "skip f " + MESSAGES["skip_f"]])
    if len(holding) > 1:
        return 1, "\n".join(["stop d " + fill(MESSAGES["d_many"], KEY=team, prefixes=joined(holding)),
                             "skip f " + MESSAGES["skip_f"]])
    prefix_in_use = holding[0]

    # There is no step e. An `initiatives` answer is accepted and ignored: only a create proves Initiatives.

    # Step f: the team has every status the guild needs. One stop line for each missing status.
    if "team_states" not in answers:
        return 3, "ask f"
    states = answers["team_states"]
    if isinstance(states, dict):
        need(isinstance(states.get("ok"), bool), "team_states must be a list or an object with ok")
        if not states["ok"]:
            return 1, "stop f " + fill(MESSAGES["f_read"], KEY=team, error=str(states.get("error", "")))
        states = states.get("states", [])
    need(isinstance(states, list) and all(isinstance(s, str) for s in states), "team_states must be a list of names")
    missing = [names[key] for key in STATUS_KEYS if names[key] not in states]
    if missing:
        return 1, "\n".join("stop f " + fill(MESSAGES["f"], KEY=team, name=name) for name in missing)

    # Step g: the statuses of a Linear Project and the project labels. A null means no tool reads them.
    if "project_statuses" not in answers or "project_labels" not in answers:
        return 3, "ask g"
    project_statuses = answers["project_statuses"]
    project_labels = answers["project_labels"]
    for name, value in (("project_statuses", project_statuses), ("project_labels", project_labels)):
        need(value is None or (isinstance(value, list) and all(isinstance(s, str) for s in value)),
             name + " must be a list of names or null")
    in_review = names["status_project_in_review"]
    not_checked = []
    not_proven = []
    if project_statuses is None:
        not_checked.append("project statuses")
        not_proven.append(fill(MESSAGES["pass_in_review"], status=in_review))
    else:
        failures = []
        missing = [status for status in PROJECT_STATUSES if status not in project_statuses]
        if missing:
            failures.append("stop g " + fill(MESSAGES["g"], missing=joined(missing)))
        if in_review not in project_statuses:
            failures.append("stop g " + fill(MESSAGES["in_review"], status=in_review))
        if failures:
            return 1, "\n".join(failures)
    to_create = []
    if project_labels is None:
        not_checked.append("project labels")
    else:
        to_create = [names[key] for key in PROJECT_LABEL_KEYS if names[key] not in project_labels]

    parts = [fill(MESSAGES["pass"], KEY=team, prefix=prefix_in_use), MESSAGES["pass_not_proven"]] + not_proven
    if not_checked:
        parts.append(fill(MESSAGES["pass_not_checked"], points=joined(not_checked)))
    if to_create:
        parts.append(fill(MESSAGES["pass_to_create"], labels=joined(to_create)))
    return 0, "pass " + "; ".join(parts)


def main(argv):
    if argv == ["--json", "-"]:
        raw = sys.stdin.read()
    else:
        print("usage: linear-setup-check.py --json - (answers on stdin)", file=sys.stderr)
        return 2
    try:
        answers = json.loads(raw)
        code, line = decide(answers)
    except ValueError:
        print("linear-setup-check.py: the answers are not JSON", file=sys.stderr)
        return 2
    except BadInput as error:
        print("linear-setup-check.py: " + str(error), file=sys.stderr)
        return 2
    print(line)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
