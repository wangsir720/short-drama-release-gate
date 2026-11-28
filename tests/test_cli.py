# -*- coding: utf-8 -*-
import json
import os
import subprocess
import sys
import tempfile
import unittest

from src import cli

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERIES_DIR = os.path.join(ROOT, "data", "series")


def run(args):
    return cli.main(args)


class TestEndToEnd(unittest.TestCase):
    def test_real_data_has_block(self):
        code = run(["--dir", SERIES_DIR, "--check-only", "--quiet"])
        self.assertEqual(code, 1)

    def test_check_only_writes_nothing(self):
        out = tempfile.mkdtemp()
        run(["--dir", SERIES_DIR, "--out", out, "--check-only", "--quiet"])
        self.assertEqual(os.listdir(out), [])

    def test_writes_report_when_allowed(self):
        out = tempfile.mkdtemp()
        run(["--dir", SERIES_DIR, "--out", out, "--quiet"])
        self.assertTrue(os.path.exists(os.path.join(out, "summary.csv")))

    def test_missing_dir_returns_2(self):
        self.assertEqual(run(["--dir", "/nope/nope", "--quiet"]), 2)

    def test_json_output_is_parsable(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            run(["--dir", SERIES_DIR, "--check-only", "--json"])
        payload = json.loads(buf.getvalue())
        self.assertIsInstance(payload, list)
        self.assertTrue(payload[0]["series"])

    def test_clean_series_ships(self):
        d = tempfile.mkdtemp()
        src = os.path.join(SERIES_DIR, "the-understudy.json")
        dst = os.path.join(d, "the-understudy.json")
        with open(src, encoding="utf-8") as a, open(dst, "w", encoding="utf-8") as b:
            b.write(a.read())
        out = tempfile.mkdtemp()
        code = run(["--dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0)

    def test_groups_report_by_series(self):
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            run(["--dir", SERIES_DIR, "--check-only", "--json"])
        payload = json.loads(buf.getvalue())
        self.assertGreaterEqual(len(payload), 2)
        names = {p["series"] for p in payload}
        self.assertIn("night-shift-heiress", names)
        self.assertIn("the-understudy", names)


class TestExecutable(unittest.TestCase):
    def test_module_entrypoint_runs(self):
        r = subprocess.run([sys.executable, "-m", "src.cli", "--dir", SERIES_DIR,
                            "--check-only", "--quiet"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("night-shift-heiress", r.stdout)


if __name__ == "__main__":
    unittest.main()
