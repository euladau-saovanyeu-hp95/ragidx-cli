import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from ragidx.cli import main


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "notes"
        self.root.mkdir()
        (self.root / "a.md").write_text("vector search over notes", encoding="utf-8")
        self.db = Path(self.tmp.name) / "idx.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_reports_count(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["build", str(self.root), "--db", str(self.db)])
        self.assertEqual(code, 0)
        self.assertIn("indexed 1 notes", out.getvalue())

    def test_query_after_build(self):
        main(["build", str(self.root), "--db", str(self.db)])
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["query", "vector", "--db", str(self.db), "-k", "1"])
        self.assertEqual(code, 0)
        self.assertIn("a.md", out.getvalue())

    def test_missing_db_exits_two(self):
        code = main(["query", "vector", "--db", str(Path(self.tmp.name) / "nope.db")])
        self.assertEqual(code, 2)
