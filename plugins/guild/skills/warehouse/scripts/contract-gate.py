#!/usr/bin/env python3
"""contract-gate.py: decide what a Kumiai server may be used for, from its `whoami` contract.

This is the one place that holds the version rule of section 0.6 of
`references/kumiai.md`. Standard library only. Run it as:

    python3 -I contract-gate.py --json - <<'WHOAMI'
    <the whoami result as JSON, on one line>
    WHOAMI
    python3 -I contract-gate.py --json '<the whoami result as JSON>'
    python3 -I contract-gate.py "<contract>"

The first form is the one the guild pages show: it reads the whole `whoami` result from standard
input, so the server's text never reaches the shell's expansion. The second takes the same JSON as
an argument. The third takes the `contract` value alone. The first two take the whole result, so a
missing or non-string `contract` can be passed through: it is refused as unreadable, and so is JSON
that cannot be read.

It prints exactly one line and exits with one code:

    accept for-human-review close-issue   exit 0   major 4, minor 2 or higher (4.2.0, 4.10.0, 4.2.0-rc.1)
    accept for-human-review update-issue  exit 0   major 4, minor 1 (4.1.0, 4.1.9, 4.1.0-rc.1)
    accept done update-issue              exit 0   major 4, minor 0 (4.0.0, 4.0.7), or a minor that
                                                   cannot be read (4, 4.x): the safe side
    refuse <message>                      exit 1   every other case, with the message of the refusal table

The first word after `accept` is the session fact `finish-as`: how this session finishes a
reviewed and documented project (`for-human-review` from 4.1, else `done`). The second word is the
session fact `close-as`: how this session drops an issue (`close-issue`, the tools `close_issue` and
`reopen_issue`, from 4.2; else `update-issue`, the old `update_issue` to `wontfix`). A page that only
needs finish-as reads the first word and ignores the second. Numbers are compared as numbers, never
as text, so 4.10.0 is later than 4.1.0 and 4.2.0. The decision comes from the contract and from
nothing else: no plugin version, no config key, no guess. Usage errors exit with code 2.
"""
import json
import re
import sys

NEEDS = "This guild plugin needs a Kumiai 4.x server"

MESSAGES = {
    "3": NEEDS + " and the server reports `{c}`: use a Kumiai 4.x server, or install the"
         " guild plugin 11.2 line for a 3.x server.",
    "older": NEEDS + " and the server reports `{c}`, the older model where a plan needs its own"
             " approval (and, before 2, tasks). Upgrade the server.",
    "newer": NEEDS + " and the server reports `{c}`, which is newer than this plugin understands."
             " Update the guild plugin.",
    "unreadable": "The Kumiai server returned a contract version I cannot read (`{c}`). "
                  "This guild plugin needs a Kumiai 4.x server.",
}

# A whole, readable contract: major, then optionally minor and patch, then an optional suffix.
FULL = re.compile(r"^(\d+)(?:\.(\d+)(?:\.(\d+))?)?(?:[-+].*)?$", re.ASCII)
# Only the major: what stands before the first dot (or the whole value).
MAJOR = re.compile(r"^(\d+)(?:\.|$)", re.ASCII)


def to_int(text):
    try:
        return int(text)
    except ValueError:  # an absurdly long run of digits
        return None


def decide(contract):
    """Return (accepted, line) for the value of `contract`."""
    shown = contract if isinstance(contract, str) else json.dumps(contract)

    def refuse(key):
        return False, "refuse " + MESSAGES[key].format(c=shown)

    if not isinstance(contract, str):
        return refuse("unreadable")
    match = MAJOR.match(contract)
    major = to_int(match.group(1)) if match else None
    if major is None:
        return refuse("unreadable")
    if major == 3:
        return refuse("3")
    if major in (1, 2):
        return refuse("older")
    if major >= 5:
        return refuse("newer")
    if major != 4:  # 0 and anything else below 1: not a contract this plugin knows
        return refuse("unreadable")
    full = FULL.match(contract)
    minor = to_int(full.group(2)) if full and full.group(2) is not None else None
    if minor is not None and minor >= 2:
        return True, "accept for-human-review close-issue"
    if minor is not None and minor >= 1:
        return True, "accept for-human-review update-issue"
    return True, "accept done update-issue"


def main(argv):
    if len(argv) == 1 and argv[0] != "--json":
        contract = argv[0]
    elif len(argv) == 2 and argv[0] == "--json":
        try:
            result = json.loads(sys.stdin.read() if argv[1] == "-" else argv[1])
        except ValueError:
            result = None
        contract = result.get("contract") if isinstance(result, dict) else None
    else:
        print("usage: contract-gate.py --json - (whoami result on stdin) | --json '<whoami result>' | \"<contract>\"", file=sys.stderr)
        return 2
    accepted, line = decide(contract)
    print(line)
    return 0 if accepted else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
