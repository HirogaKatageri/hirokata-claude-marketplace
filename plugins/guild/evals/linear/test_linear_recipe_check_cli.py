"""Unit tests of the command line of the recipe check: options, exit codes, Orca lookup, no network, no write.

REQ-163 criteria 6, 7 and 9 and the edge cases. `main()` runs in this process with a scratch copy of the page
in a temporary folder (never the file of the repository). The answer of `orca agent-context --json` is a canned
JSON file, or a patched `subprocess.run` that returns it; the lookup of `orca` (`shutil.which`) is patched, so
a real Orca on this machine is never run. A few tests start the script in a child process with `python3 -I`,
with the stub `orca` of the guard first on `PATH` (it must never run) or with an empty `PATH` (Orca missing).

Gap a mock cannot cover: how a real `orca agent-context --json` fails (a timeout, a crash). The tests give
the failures that the script names: a non-zero exit, a text that is not JSON, and an error from `subprocess`.
"""
import ast
import builtins
import contextlib
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import linear_recipe_check_cases as cases
import linear_test_guard as guard

CLEAN_SUMMARY = ("checked: 7 orca commands, 21 flags, 4 MCP calls, 4 comment lines, 1 titles, 10 names; "
                 "0 defects, 0 warnings")


class Scratch(guard.GuardedTestCase):
    """A test case with a scratch folder that holds a copy of the page and the mocked fixtures."""

    def setUp(self):
        super().setUp()
        self.work = tempfile.mkdtemp(prefix="recipe-check-")
        self.addCleanup(self._remove_work)
        self.page = self.write("linear.md", cases.good_text())
        self.context = self.write("agent-context.json", json.dumps(cases.context()))
        self.tools = self.write("mcp-tools.json", json.dumps(cases.tools()))

    def _remove_work(self):
        for root, folders, _files in os.walk(self.work):
            os.chmod(root, 0o755)
        import shutil
        shutil.rmtree(self.work, True)

    def write(self, name, text):
        path = os.path.join(self.work, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def args(self, *extra):
        """The options of a normal run: the scratch page, the mocked answer, the mocked tool list."""
        return ["--file", self.page, "--agent-context", self.context, "--mcp-tools", self.tools] + list(extra)

    def main(self, argv):
        """`main()` in this process: (exit code, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cases.load_script().main(argv)
        return code, out.getvalue(), err.getvalue()

    def child(self, argv, env=None, cwd=None):
        """The script in a child process, `python3 -I`: a CompletedProcess."""
        return subprocess.run([sys.executable, "-I", cases.SCRIPT_PATH] + argv, capture_output=True, text=True,
                              env=env or self.child_env(), cwd=cwd or self.work, timeout=60)


class RunOnAFile(Scratch):
    def test_a_clean_page_prints_the_counts_and_exits_zero(self):
        code, out, err = self.main(self.args())
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        lines = out.rstrip("\n").split("\n")
        self.assertEqual(lines, ["recipes with no call: 4.11, 4.12", CLEAN_SUMMARY])

    def test_a_defect_prints_one_line_and_exits_one(self):
        with open(self.page, "w", encoding="utf-8") as handle:
            handle.write(cases.plant(cases.good_text(), "--to '<status_done>' --json", "--into '<status_done>' --json"))
        code, out, err = self.main(self.args())
        lines = out.rstrip("\n").split("\n")
        self.assertEqual(code, 1)
        self.assertEqual(err, "")
        self.assertEqual(len([line for line in lines if line.startswith("defect ")]), 1)
        self.assertTrue(lines[0].startswith("defect 4.2: bash:"), lines[0])
        self.assertIn("1 defects", lines[-1])

    def test_a_warning_alone_exits_zero(self):
        with open(self.page, "w", encoding="utf-8") as handle:
            handle.write(cases.plant(cases.good_text(), "The recipes below follow the layout rule of section 4.",
                                     "Run `orca linear issue <PLAN> --json` by hand."))
        code, out, _err = self.main(self.args())
        self.assertEqual(code, 0)
        self.assertIn("warning 3.1:", out)

    def test_the_real_page_passes_the_parts_that_need_no_orca(self):
        """The page of the plugin, with Orca skipped (the mocked answer does not describe every command)."""
        with mock.patch("shutil.which", return_value=None):
            code, out, err = self.main(["--file", guard.PAGE])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("skipped: orca is not installed", out)
        # one warning: the `get_user` call of 4.20 waits for an owner decision (linear-mcp-tools.json)
        self.assertRegex(out, r"\b0 defects, 1 warnings\n$")
        self.assertIn("warning 4.20: json: `get_user` waits for an owner decision", out)

    def test_the_real_page_has_no_label_for_human_review(self):
        """Human review is the Project status In Review: the old label and its placeholder are gone."""
        with open(guard.PAGE, encoding="utf-8") as handle:
            page = handle.read()
        self.assertNotIn("label_project_for_human_review", page)
        self.assertIn("status_project_in_review", page)

    def test_the_defaults_are_the_files_next_to_the_script(self):
        script = cases.load_script()
        self.assertEqual(os.path.basename(script.DEFAULT_PAGE), "linear.md")
        self.assertEqual(os.path.basename(script.DEFAULT_TOOLS), "linear-mcp-tools.json")
        self.assertEqual(os.path.basename(script.DEFAULT_FIXTURE), "grammar-sample.json")
        self.assertEqual(os.path.basename(script.DEFAULT_HELPER), "linear_board.py")
        for path in (script.DEFAULT_PAGE, script.DEFAULT_TOOLS, script.DEFAULT_FIXTURE, script.DEFAULT_HELPER):
            self.assertTrue(os.path.isfile(path), path)

    def test_a_saved_answer_is_read_without_looking_for_orca(self):
        with mock.patch("shutil.which", side_effect=AssertionError("orca looked up")), \
                mock.patch("subprocess.run", side_effect=AssertionError("a process was started")):
            code, _out, _err = self.main(self.args())
        self.assertEqual(code, 0)


class OrcaLookup(Scratch):
    """Criterion 6: with no Orca the orca part is skipped; with Orca the answer of `agent-context` is read."""

    def argv_without_answer(self):
        return ["--file", self.page, "--mcp-tools", self.tools]

    def test_orca_missing_is_skipped_with_exit_zero(self):
        with mock.patch("shutil.which", return_value=None) as which:
            code, out, err = self.main(self.argv_without_answer())
        which.assert_called_once_with("orca")
        self.assertEqual((code, err), (0, ""))
        self.assertIn("skipped: orca is not installed", out.split("\n"))
        self.assertTrue(out.rstrip("\n").split("\n")[-1].startswith("checked: 0 orca commands, 0 flags, 4 MCP calls"))

    def test_orca_missing_still_fails_on_a_fault_outside_the_orca_part(self):
        with open(self.page, "w", encoding="utf-8") as handle:
            handle.write(cases.plant(cases.good_text(), 'save_project {"name"', 'save_issue {"name"'))
        with mock.patch("shutil.which", return_value=None):
            code, out, _err = self.main(self.argv_without_answer())
        self.assertEqual(code, 1)
        self.assertIn("skipped: orca is not installed", out)
        self.assertIn("defect 4.8: json:", out)

    def test_orca_present_runs_only_agent_context_and_reads_its_answer(self):
        done = subprocess.CompletedProcess(args=[], returncode=0, stdout=json.dumps(cases.context()), stderr="")
        with mock.patch("shutil.which", return_value="/fake/bin/orca"), \
                mock.patch("subprocess.run", return_value=done) as run:
            code, out, err = self.main(self.argv_without_answer())
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("skipped", out)
        self.assertTrue(out.rstrip("\n").split("\n")[-1].startswith("checked: 7 orca commands, 21 flags"))
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args[0][0], ["/fake/bin/orca", "agent-context", "--json"])

    def test_orca_without_a_linear_connection_passes(self):
        """`agent-context` does not call Linear: the only command run is the one above, and it is enough."""
        done = subprocess.CompletedProcess(args=[], returncode=0, stdout=json.dumps(cases.context()), stderr="")
        with mock.patch("shutil.which", return_value="/fake/bin/orca"), \
                mock.patch("subprocess.run", return_value=done) as run:
            code, _out, _err = self.main(self.argv_without_answer())
        self.assertEqual(code, 0)
        for call in run.call_args_list:
            self.assertNotIn("linear", call[0][0])

    def test_orca_that_exits_non_zero_is_a_usage_error(self):
        done = subprocess.CompletedProcess(args=[], returncode=3, stdout="", stderr="boom")
        with mock.patch("shutil.which", return_value="/fake/bin/orca"), mock.patch("subprocess.run", return_value=done):
            code, out, err = self.main(self.argv_without_answer())
        self.assertEqual((code, out), (2, ""))
        self.assertIn("exited 3", err)

    def test_orca_that_prints_text_that_is_not_json_is_a_usage_error(self):
        done = subprocess.CompletedProcess(args=[], returncode=0, stdout="not json", stderr="")
        with mock.patch("shutil.which", return_value="/fake/bin/orca"), mock.patch("subprocess.run", return_value=done):
            code, out, err = self.main(self.argv_without_answer())
        self.assertEqual((code, out), (2, ""))
        self.assertIn("did not print JSON", err)

    def test_orca_that_cannot_start_or_times_out_is_a_usage_error(self):
        for error in (OSError("no such file"), subprocess.TimeoutExpired(["orca"], 120)):
            with mock.patch("shutil.which", return_value="/fake/bin/orca"), \
                    mock.patch("subprocess.run", side_effect=error):
                code, out, err = self.main(self.argv_without_answer())
            self.assertEqual((code, out), (2, ""), error)
            self.assertIn("orca agent-context --json failed", err)

    def test_a_child_process_with_no_orca_on_path_is_skipped_with_exit_zero(self):
        empty = os.path.join(self.work, "empty-bin")
        os.mkdir(empty)
        env = self.child_env(PATH=empty)
        done = self.child(["--file", self.page, "--mcp-tools", self.tools], env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("skipped: orca is not installed", done.stdout)
        self.assertEqual(done.stderr, "")


class UsageErrors(Scratch):
    """Exit code 2: a usage error or an input that cannot be read. Nothing is printed on stdout."""

    def test_an_unknown_option_exits_two(self):
        code, out, err = self.main(self.args("--bogus"))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("unrecognized arguments", err)

    def test_an_option_with_no_value_exits_two(self):
        code, out, _err = self.main(["--file"])
        self.assertEqual((code, out), (2, ""))

    def test_help_exits_zero(self):
        code, out, _err = self.main(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("--agent-context", out)

    def test_an_unknown_option_exits_two_in_a_child_process(self):
        done = self.child(["--bogus"])
        self.assertEqual(done.returncode, 2)
        self.assertEqual(done.stdout, "")
        self.assertIn("usage:", done.stderr)

    def test_a_missing_page_exits_two_and_names_it(self):
        code, out, err = self.main(["--file", os.path.join(self.work, "nothing.md"), "--agent-context", self.context,
                                    "--mcp-tools", self.tools])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("cannot read the page", err)

    def test_an_answer_that_is_not_json_exits_two(self):
        bad = self.write("bad-context.json", "{not json")
        code, out, err = self.main(["--file", self.page, "--agent-context", bad, "--mcp-tools", self.tools])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("cannot read the agent-context answer", err)

    def test_a_missing_tool_list_exits_two(self):
        code, out, err = self.main(["--file", self.page, "--agent-context", self.context,
                                    "--mcp-tools", os.path.join(self.work, "nothing.json")])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("cannot read the MCP tool list", err)

    def test_a_missing_fixture_exits_two(self):
        code, out, err = self.main(self.args("--fixture", os.path.join(self.work, "nothing.json")))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("cannot read the sample fixture", err)

    def test_a_helper_that_cannot_be_imported_exits_two_with_no_traceback(self):
        broken = self.write("broken_helper.py", "def (:\n")
        code, out, err = self.main(self.args("--helper", broken))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("cannot import the helper script", err)
        self.assertNotIn("Traceback", err)

    def test_a_helper_with_a_missing_name_exits_two(self):
        thin = self.write("thin_helper.py", "GUILD_PREFIX = 'guild:'\n")
        code, out, err = self.main(self.args("--helper", thin))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("has no parse_comment", err)

    def test_a_missing_helper_exits_two(self):
        code, out, err = self.main(self.args("--helper", os.path.join(self.work, "nothing.py")))
        self.assertEqual((code, out), (2, ""))
        self.assertIn("cannot import the helper script", err)


class NoNetworkAndNoWrite(Scratch):
    """Criterion 7 and 9: the check makes no network call, writes no file, and only reads the page."""

    NETWORK_MODULES = {"socket", "ssl", "http", "urllib", "urllib3", "requests", "ftplib", "smtplib", "telnetlib",
                       "asyncio", "xmlrpc", "socketserver"}
    WRITE_CALLS = {"write_text", "write_bytes", "open", "mkdir", "makedirs", "remove", "unlink", "rename",
                   "replace", "rmtree", "copy", "copyfile", "move", "touch", "chmod", "system", "popen"}

    def script_tree(self):
        with open(cases.SCRIPT_PATH, encoding="utf-8") as handle:
            return ast.parse(handle.read())

    def test_the_script_imports_no_network_module(self):
        imported = set()
        for node in ast.walk(self.script_tree()):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertEqual(imported & self.NETWORK_MODULES, set())

    def test_the_script_calls_no_function_that_writes(self):
        called = set()
        for node in ast.walk(self.script_tree()):
            if isinstance(node, ast.Call):
                function = node.func
                if isinstance(function, ast.Attribute):
                    called.add(function.attr)
                elif isinstance(function, ast.Name):
                    called.add(function.id)
        self.assertEqual(called & self.WRITE_CALLS, set())

    def test_it_runs_with_the_network_refused(self):
        """The guard refuses `socket.socket` in this process; the run still ends 0."""
        import socket
        with self.assertRaises(guard.NetworkReached):
            socket.socket()
        code, _out, _err = self.main(self.args())
        self.assertEqual(code, 0)

    def snapshot(self):
        found = {}
        for root, _folders, files in os.walk(self.work):
            for name in files:
                path = os.path.join(root, name)
                with open(path, "rb") as handle:
                    found[path] = hashlib.sha256(handle.read()).hexdigest()
        return found

    def test_no_file_is_opened_for_writing_and_the_page_is_unchanged(self):
        before = self.snapshot()
        real_open = builtins.open

        def read_only(file, mode="r", *args, **kwargs):
            self.assertFalse(set(mode) & set("wax+"), "opened %r in mode %r" % (file, mode))
            return real_open(file, mode, *args, **kwargs)

        with mock.patch("builtins.open", read_only), mock.patch("io.open", read_only):
            code, _out, _err = self.main(self.args())
        self.assertEqual(code, 0)
        self.assertEqual(self.snapshot(), before)

    def test_a_run_that_finds_defects_writes_nothing_either(self):
        with open(self.page, "w", encoding="utf-8") as handle:
            handle.write(cases.plant(cases.good_text(), 'save_project {"name"', 'save_issue {"name"'))
        before = self.snapshot()
        code, _out, _err = self.main(self.args())
        self.assertEqual(code, 1)
        self.assertEqual(self.snapshot(), before)

    def test_a_child_process_in_a_read_only_folder_leaves_every_file_as_it_was(self):
        before = self.snapshot()
        listing = sorted(os.listdir(self.work))
        os.chmod(self.work, stat.S_IRUSR | stat.S_IXUSR)
        try:
            done = self.child(self.args(), cwd=self.work)
        finally:
            os.chmod(self.work, 0o755)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn(CLEAN_SUMMARY, done.stdout)
        self.assertEqual(done.stderr, "")
        self.assertEqual(sorted(os.listdir(self.work)), listing)
        self.assertEqual(self.snapshot(), before)

    def test_the_page_and_the_check_do_not_depend_on_each_other(self):
        """Criterion 9: the check reads the page; no recipe text names the script as a thing it needs."""
        page = guard.read_page()
        start = page.index("## 2.")
        # The page names the script once, in the layout rule of section 4, as the reader of the layout.
        self.assertEqual(len(re.findall(r"linear-recipe-check", page[start:])), 1)
        self.assertNotIn("import linear_recipe_check", page)


class OutputShape(Scratch):
    def test_the_output_ends_with_a_newline_and_has_no_blank_line(self):
        _code, out, _err = self.main(self.args())
        self.assertTrue(out.endswith("\n"))
        self.assertNotIn("\n\n", out)

    def test_the_summary_is_the_last_line_and_the_no_call_list_is_before_it(self):
        _code, out, _err = self.main(self.args())
        lines = out.rstrip("\n").split("\n")
        self.assertTrue(lines[-1].startswith("checked: "))
        self.assertTrue(lines[-2].startswith("recipes with no call: "))

    def test_a_child_process_prints_the_same_lines_as_main(self):
        _code, out, _err = self.main(self.args())
        done = self.child(self.args())
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout, out)


if __name__ == "__main__":
    unittest.main()
