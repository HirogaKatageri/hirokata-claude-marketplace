"""The two Linear MCP tool tables name the same tools (ISSUE-237).

`skills/warehouse/scripts/linear-mcp-tools.json` holds the names only. `linear-recipe-check.py` reads it. The
real table, with the parameters read from the real tool list on 2026-12-10, is
`evals/linear/fixtures/mcp-linear-tools.json`, which the tests read. If the two drift apart, the recipe
check reports no defect while a page holds a call that the real table does not allow.

Both tables are meant to be the same list, so the assertions are equalities and not "a subset":
    - `tools` of the warehouse table is the set of the keys of `tools` of the real table;
    - `orca_can_do` of the warehouse table is the set of `not_allowed.tools` of the real table.
A failing assertion means the tables really differ: fix the names of the warehouse table, not the fixture.

Nothing here runs `orca` or reaches the network.
"""
import json
import os
import unittest

import linear_test_guard as guard

WAREHOUSE_TABLE = os.path.join(guard.PLUGIN, "skills", "warehouse", "scripts", "linear-mcp-tools.json")
REAL_TABLE = os.path.join(guard.FIXTURES, "mcp-linear-tools.json")


def load(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


class ToolTablesAgreeTest(unittest.TestCase):
    def setUp(self):
        self.warehouse = load(WAREHOUSE_TABLE)
        self.real = load(REAL_TABLE)

    def test_the_allowed_tools_are_the_same(self):
        self.assertEqual(set(self.warehouse["tools"]), set(self.real["tools"]))

    def test_the_tools_that_orca_does_are_the_same(self):
        self.assertEqual(set(self.warehouse["orca_can_do"]), set(self.real["not_allowed"]["tools"]))

    def test_no_tool_is_both_allowed_and_left_to_orca(self):
        self.assertEqual(set(self.warehouse["tools"]) & set(self.warehouse["orca_can_do"]), set())

    def test_the_source_says_where_the_names_come_from(self):
        self.assertIn("2026-12-10", self.warehouse["source"])
        self.assertIn("mcp-linear-tools.json", self.warehouse["source"])
        self.assertNotIn("Not read from a live", self.warehouse["source"])


if __name__ == "__main__":
    unittest.main()
