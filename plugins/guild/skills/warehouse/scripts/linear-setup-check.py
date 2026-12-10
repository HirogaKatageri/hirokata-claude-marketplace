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

    config            required. {"team": "IMA", "status_todo": "Todo", "status_in_progress": "In Progress",
                      "status_done": "Done", "status_canceled": "Canceled",
                      "label_project_proposed": "proposed", "label_project_for_human_review": "for-human-review"}
                      Only `team` is required. A name that is left out takes its default.
    orca              step a and b. {"found": true|false, "version": "1.4.267" (optional),
                      "team_list": {"ok": true, "teams": [{"key": "IMA", "name": "Humans"}]}
                                 | {"ok": false, "error": "..."}}
    mcp               step c and d. {"prefixes": {"<prefix>": {"team_list": {"ok": true, "teams": [...]}
                                 | {"ok": false, "error": "..."}}}}  (no prefix with a Linear tool: {})
    initiatives       step e. {"ok": true} | {"ok": false, "error": "..."}
    team_states       step f. ["Backlog", "Todo", ...] or {"ok": true, "states": [...]} or
                      {"ok": false, "error": "..."}
    project_statuses  step g. a list of names, or null when no tool reads them.
    project_labels    step g. a list of names, or null when no tool reads them.

It prints exactly one line and exits with one code:

    ask <step>                 exit 3   the next read to make (the page says which call answers it)
    stop <step> <message>      exit 1   the first step that failed, and what is missing
    pass <line>                exit 0   the board is ready; the line names the team, the prefix in use
                                        and the points that are not proven or not checked

Usage errors (input that is not JSON, not an object, or has a key of the wrong shape) print one line
on standard error, print nothing on standard output and exit 2.

The steps run in a fixed order, a to g. The script asks for a step only when every earlier step
passed, so a later read is never made on a base that already failed, and a stop names only the step
that failed. A point that cannot be read (a null for step g) is printed as not checked and never
passed as if it had been read. Nothing is written anywhere: the check only reads.
"""
import json
import re
import sys

DEFAULT_NAMES = {
    "status_todo": "Todo",
    "status_in_progress": "In Progress",
    "status_done": "Done",
    "status_canceled": "Canceled",
    "label_project_proposed": "proposed",
    "label_project_for_human_review": "for-human-review",
}
STATUS_KEYS = ("status_todo", "status_in_progress", "status_done", "status_canceled")
PROJECT_LABEL_KEYS = ("label_project_proposed", "label_project_for_human_review")
PROJECT_STATUSES = ("Backlog", "Planned", "In Progress", "Completed", "Canceled")

# The messages of the table of section 0.6. The page quotes these strings word for word.
MESSAGES = {
    "a": "Orca is not installed: `orca` was not found on the path. Install Orca and connect Linear in it,"
         " then run the check again.",
    "b": "Orca has no Linear connected: `orca linear team list` failed. Connect Linear in Orca, then run"
         " the check again.",
    "b_version": " Orca version: <version>. An Orca that is too old has no `orca linear`: update Orca.",
    "b_empty": "Orca has Linear connected but no teams. Orca also answers an empty list when Linear is not"
               " connected in it: connect Linear in Orca and check that the account has teams, then run"
               " the check again.",
    "c": "The Linear MCP server is not signed in: no Linear MCP tool answered under any prefix of section"
         " 0.2. Sign in with /mcp, or add the server at project scope, then run the check again.",
    "c_prefixes": " Prefixes tried: <prefixes>.",
    "d": "team <KEY> not found, these teams exist: <teams>. Set linear.team in .guild/config.yaml to one"
         " of them, then run the check again.",
    "d_mismatch": "team <KEY> is in the Orca team list but not in the Linear MCP team list, so Orca and the"
                  " Linear MCP server may be signed in to different Linear accounts. Orca teams: <teams>."
                  " Linear MCP teams by prefix: <mcp teams>. Sign in to the same account in both, then run"
                  " the check again.",
    "d_many": "team <KEY> is in the team list of more than one Linear MCP prefix: <prefixes>. Use one"
              " prefix: remove the server that does not belong, then run the check again.",
    "e": "initiatives are not available in this Linear workspace: the Initiatives list answered that they"
         " are not available on its plan. The goal then falls back to a label (section 1.2, untested)."
         " Ask the owner before you go on.",
    "f": "team <KEY> lacks these statuses: <missing>. Rename the status in Linear, or set its name in"
         " .guild/config.yaml under linear, then run the check again.",
    "f_read": "could not read the statuses of team <KEY>: <error>. Run the check again when `orca linear"
              " team states --team <KEY>` works.",
    "g": "Linear Projects lack these statuses: <missing>. Add them in the Linear workspace settings, then"
         " run the check again.",
    "pass": "team <KEY>; prefix <prefix>",
    "pass_not_proven": "not proven: initiatives (only a create proves them)",
    "pass_not_checked": "not checked: <points>",
    "pass_to_create": "project labels to create: <labels>",
}

# An answer of the Initiatives list that says the workspace plan cannot have them. The phrases are
# unconfirmed (no real answer was read), settled by the sandbox project (PROJ-020). A rate limit or a
# server error is not one of these: the session retries it (linear.md 0.4) and it is never a stop at e.
NOT_AVAILABLE = re.compile(
    r"\bnot (?:available|included|enabled) (?:on|in|for) (?:your|the|this|this workspace's|the workspace's|the current) plan\b"
    r"|\b(?:requires|only available on|available only on) (?:an? |the )?(?:paid|business|enterprise|plus|higher) plan\b",
    re.IGNORECASE)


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


def fill(text, **values):
    for name, value in values.items():
        text = text.replace("<" + name + ">", value)
    return text


def decide(answers):
    """Return (exit code, line) for the answers gathered so far."""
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

    # Step a: Orca installed.
    if "orca" not in answers:
        return 3, "ask a"
    orca = answers["orca"]
    need(isinstance(orca, dict) and isinstance(orca.get("found"), bool), "orca must be an object with found")
    if not orca["found"]:
        return 1, "stop a " + MESSAGES["a"]

    # Step b: Orca has Linear connected and lists teams.
    if "team_list" not in orca:
        return 3, "ask b"
    ok, orca_teams, _error = read_team_list(orca["team_list"], "orca.team_list")
    if not ok:
        message = MESSAGES["b"]
        version = orca.get("version")
        if isinstance(version, str) and version:
            message += fill(MESSAGES["b_version"], version=version)
        return 1, "stop b " + message
    if not orca_teams:
        return 1, "stop b " + MESSAGES["b_empty"]

    # Step c: the Linear MCP server is signed in under at least one prefix.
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
        return 1, "stop c " + message

    # Step d: the configured team exists, in Orca and in exactly one MCP prefix.
    if team not in orca_teams:
        return 1, "stop d " + fill(MESSAGES["d"], KEY=team, teams=joined(orca_teams))
    holding = sorted(prefix for prefix, keys in signed_in.items() if team in keys)
    if not holding:
        by_prefix = "; ".join(prefix + ": " + joined(keys) for prefix, keys in sorted(signed_in.items()))
        return 1, "stop d " + fill(MESSAGES["d_mismatch"], KEY=team, teams=joined(orca_teams),
                                    **{"mcp teams": by_prefix})
    if len(holding) > 1:
        return 1, "stop d " + fill(MESSAGES["d_many"], KEY=team, prefixes=joined(holding))
    prefix_in_use = holding[0]

    # Step e: initiatives. A read can show they are not available, but only a create proves they work.
    if "initiatives" not in answers:
        return 3, "ask e"
    initiatives = answers["initiatives"]
    need(isinstance(initiatives, dict) and isinstance(initiatives.get("ok"), bool),
         "initiatives must be an object with ok")
    if not initiatives["ok"] and NOT_AVAILABLE.search(str(initiatives.get("error", ""))):
        return 1, "stop e " + MESSAGES["e"]

    # Step f: the team has every status the guild needs.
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
        return 1, "stop f " + fill(MESSAGES["f"], KEY=team, missing=joined(missing))

    # Step g: the statuses of a Linear Project and the project labels. A null means no tool reads them.
    if "project_statuses" not in answers or "project_labels" not in answers:
        return 3, "ask g"
    project_statuses = answers["project_statuses"]
    project_labels = answers["project_labels"]
    for name, value in (("project_statuses", project_statuses), ("project_labels", project_labels)):
        need(value is None or (isinstance(value, list) and all(isinstance(s, str) for s in value)),
             name + " must be a list of names or null")
    not_checked = []
    if project_statuses is None:
        not_checked.append("project statuses")
    else:
        missing = [status for status in PROJECT_STATUSES if status not in project_statuses]
        if missing:
            return 1, "stop g " + fill(MESSAGES["g"], missing=joined(missing))
    to_create = []
    if project_labels is None:
        not_checked.append("project labels")
    else:
        to_create = [names[key] for key in PROJECT_LABEL_KEYS if names[key] not in project_labels]

    parts = [fill(MESSAGES["pass"], KEY=team, prefix=prefix_in_use), MESSAGES["pass_not_proven"]]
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
