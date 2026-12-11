"""The seven setup messages of the check-in skill equal the `MESSAGES` of `linear-setup-check.py`, word for word
(PROJ-020, REQ-128 criterion 10).

Step 1.1 of the check-in skill, kept in `skills/check-in/references/setup.md` (the `backend: linear` branch), lists seven messages as numbered items 1
to 7, each in backticks after a colon. The script holds the same words in `MESSAGES`. The skill says "the
words below are the same as its messages", and nothing else held it. This test does.

    skill item   script key     meaning
    1            a              Orca is not installed
    2            b              Orca is installed but Linear is not connected
    3            c              the Linear MCP server is not signed in
    4            d              the configured team was not found
    5            f              the team lacks a status the guild needs
    6            e              Initiatives are not available (not a stop)
    7            in_review      the Project status `In Review` is missing

The placeholders (`<KEY>`, `<teams>`, `<name>`) are compared as written. The `in_review` message of the script
writes `'<status>'`; the skill shows it filled with `In Review`, so the test fills `<status>` the same way
before it compares.

A message that was added, removed or reworded on one side fails the test, and the failure says which side
holds which words: `the skill (...)` or `the script (...)`. The cases at the end prove it on copies in memory.

For a mutation check, set `LINEAR_TEST_CHECKIN_SKILL` to a changed copy of the skill. The script is read from
`LINEAR_TEST_SCRIPT` or from the plugin, as in the other setup tests.

Gap a test cannot cover: the words that a person reads in a session. The test compares text files only.
"""
import importlib.util
import os
import re
import unittest

import linear_test_guard as guard

SKILL_PATH = os.environ.get("LINEAR_TEST_CHECKIN_SKILL") or os.path.join(guard.PLUGIN, "skills", "check-in",
                                                                         "references", "setup.md")

# The numbered item of the skill, and the key of `MESSAGES` that holds its words.
ITEM_TO_KEY = {1: "a", 2: "b", 3: "c", 4: "d", 5: "f", 6: "e", 7: "in_review"}
# Keys of `MESSAGES` that are one letter or `in_review` and that the skill does not list as an item. The
# script's step g (the Project statuses were read and one is missing) is the only one today.
KEYS_NOT_IN_THE_SKILL = {"g"}
# What the skill shows in place of a placeholder of the script's message.
FILLED = {"<status>": "In Review"}

BRANCH_START = "**On `backend: linear`** there is no file to create"
BRANCH_END = "Then go to 1.2"
ITEM = re.compile(r"^(\d+)\. (.*)$")
MESSAGE_AT_END = re.compile(r": `([^`]+)`\s*$")


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def load_script():
    spec = importlib.util.spec_from_file_location("linear_setup_check_for_messages", guard.SETUP_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def skill_messages(text):
    """The numbered messages of the `backend: linear` branch of Step 1.1: {item number: message}. The branch
    runs from its bold opening line to the line `Then go to 1.2`. An item with no backticked message after
    its last colon is returned as None, so a test can name it."""
    start = text.find(BRANCH_START)
    if start < 0:
        raise AssertionError("the check-in skill has no `backend: linear` branch in Step 1.1 (looked for %r)"
                             % BRANCH_START)
    end = text.find(BRANCH_END, start)
    branch = text[start:end if end >= 0 else len(text)]
    found = {}
    for line in branch.split("\n"):
        item = ITEM.match(line)
        if not item:
            continue
        number = int(item.group(1))
        message = MESSAGE_AT_END.search(item.group(2))
        found[number] = message.group(1) if message else None
    return found


def expected_words(messages, key):
    """The words of one script message as the skill shows them: the placeholder `<status>` is filled."""
    words = messages[key]
    for placeholder, value in FILLED.items():
        words = words.replace(placeholder, value)
    return words


def disagreements(skill_text, messages):
    """The differences between the two sides, one line each, each naming the side. An empty list means the
    skill and the script agree."""
    problems = []
    found = skill_messages(skill_text)
    keys = {key for key in messages if re.fullmatch(r"[a-z]|in_review", key)}
    for key in sorted(keys - set(ITEM_TO_KEY.values()) - KEYS_NOT_IN_THE_SKILL):
        problems.append("the script (MESSAGES[%r]) has a message that the skill does not show and this test does "
                        "not know: %r" % (key, messages[key]))
    for key in sorted(set(ITEM_TO_KEY.values()) - keys):
        problems.append("the skill (Step 1.1) lists a message for the script's key %r, and the script (MESSAGES) "
                        "has no such key" % key)
    for number in sorted(set(found) - set(ITEM_TO_KEY)):
        problems.append("the skill (Step 1.1, item %d) lists a message that the script has no key for: %r"
                        % (number, found[number]))
    for number, key in sorted(ITEM_TO_KEY.items()):
        if number not in found:
            problems.append("the skill (Step 1.1) has no item %d, and the script (MESSAGES[%r]) says: %r"
                            % (number, key, messages.get(key)))
        elif found[number] is None:
            problems.append("the skill (Step 1.1, item %d) has no backticked message after its colon, and the "
                            "script (MESSAGES[%r]) says: %r" % (number, key, messages.get(key)))
        elif key in messages and found[number] != expected_words(messages, key):
            problems.append("item %d differs: the skill (Step 1.1) says %r, the script (MESSAGES[%r]) says %r"
                            % (number, found[number], key, expected_words(messages, key)))
    return problems


class TheRealFiles(unittest.TestCase):
    def test_the_seven_messages_of_the_skill_equal_the_messages_of_the_script(self):
        problems = disagreements(read(SKILL_PATH), load_script().MESSAGES)
        self.assertEqual(problems, [], "\n" + "\n".join(problems))

    def test_the_skill_lists_exactly_seven_numbered_messages(self):
        self.assertEqual(sorted(skill_messages(read(SKILL_PATH))), [1, 2, 3, 4, 5, 6, 7])

    def test_the_in_review_message_of_the_skill_is_filled_with_in_review(self):
        message = skill_messages(read(SKILL_PATH))[7]
        self.assertNotIn("<status>", message)
        self.assertEqual(message.count("'In Review'"), 2)

    def test_the_placeholders_are_written_as_the_script_writes_them(self):
        found = skill_messages(read(SKILL_PATH))
        self.assertIn('Team "<KEY>"', found[4])
        self.assertIn("Teams found: <teams>.", found[4])
        self.assertIn('status "<name>"', found[5])


class WhenOneSideChanges(unittest.TestCase):
    """The failure names the side. The copies are in memory: no file is written."""

    def setUp(self):
        self.skill = read(SKILL_PATH)
        self.messages = dict(load_script().MESSAGES)

    def test_the_real_pair_agrees(self):
        self.assertEqual(disagreements(self.skill, self.messages), [])

    def test_a_word_changed_in_the_skill_is_named_as_the_skill(self):
        broken = self.skill.replace("add 'In Review' in the In Progress group", "add 'In Review' in the Started group")
        self.assertNotEqual(broken, self.skill)
        problems = disagreements(broken, self.messages)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("item 7 differs: the skill (Step 1.1) says", problems[0])
        self.assertIn("Started group", problems[0])
        self.assertIn("the script (MESSAGES['in_review']) says", problems[0])

    def test_a_word_changed_in_the_script_is_named_as_the_script(self):
        self.messages["a"] = self.messages["a"].replace("needs the orca command", "needs orca")
        problems = disagreements(self.skill, self.messages)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("item 1 differs", problems[0])
        self.assertIn("the script (MESSAGES['a']) says 'Orca is not installed: the Linear backend needs orca.'",
                      problems[0])

    def test_a_placeholder_renamed_on_one_side_fails(self):
        broken = self.skill.replace("Teams found: <teams>.", "Teams found: <list>.")
        problems = disagreements(broken, self.messages)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("item 4 differs", problems[0])

    def test_a_message_removed_from_the_skill_is_named(self):
        lines = [line for line in self.skill.split("\n") if not line.startswith("3. No Linear MCP tool exists")]
        problems = disagreements("\n".join(lines), self.messages)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the skill (Step 1.1) has no item 3", problems[0])

    def test_an_item_with_no_message_in_backticks_is_named(self):
        broken = self.skill.replace(
            "`The Linear MCP server is not signed in, or no Linear MCP tool is connected. Sign in with /mcp.`",
            "the MCP server is not signed in")
        problems = disagreements(broken, self.messages)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the skill (Step 1.1, item 3) has no backticked message", problems[0])

    def test_a_message_added_to_the_skill_is_named_as_the_skill(self):
        broken = self.skill.replace("\nThe first five are stops.", "\n8. Something new: `A new message.`\n\nThe first five are stops.")
        self.assertNotEqual(broken, self.skill)
        problems = disagreements(broken, self.messages)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the skill (Step 1.1, item 8) lists a message that the script has no key for", problems[0])

    def test_a_message_removed_from_the_script_is_named_as_the_script(self):
        del self.messages["in_review"]
        problems = disagreements(self.skill, self.messages)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the script (MESSAGES) has no such key", problems[0])

    def test_a_message_added_to_the_script_is_named_as_the_script(self):
        self.messages["h"] = "A new stop."
        problems = disagreements(self.skill, self.messages)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("the script (MESSAGES['h']) has a message that the skill does not show", problems[0])

    def test_the_parts_the_script_appends_are_not_messages_of_the_skill(self):
        self.messages["b_version"] = "changed"
        self.messages["d_mismatch"] = "changed"
        self.assertEqual(disagreements(self.skill, self.messages), [])

    def test_a_skill_with_no_linear_branch_fails_loudly(self):
        with self.assertRaises(AssertionError) as raised:
            skill_messages("# A skill\n\nNo branch here.\n")
        self.assertIn("no `backend: linear` branch", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
