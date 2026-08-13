import tempfile
import unittest
from pathlib import Path

from ragidx import indexer


class TokenizeTest(unittest.TestCase):
    def test_lowercases_and_drops_stopwords(self):
        self.assertEqual(indexer.tokenize("The Vector Search"), ["vector", "search"])

    def test_stems_plural_forms(self):
        self.assertEqual(indexer.tokenize("indexes indexing"), ["index", "index"])

    def test_short_tokens_are_dropped(self):
        self.assertEqual(indexer.tokenize("a i go"), ["go"])


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "one.md").write_text("sqlite index over notes", encoding="utf-8")
        (self.root / "two.txt").write_text("notes about prompt bundles", encoding="utf-8")
        (self.root / "skip.json").write_text("{}", encoding="utf-8")
        self.db = self.root / "idx.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_counts_only_notes(self):
        stats = indexer.build(self.root, self.db)
        self.assertEqual(stats["notes"], 2)
        self.assertGreater(stats["terms"], 0)

    def test_build_rejects_missing_directory(self):
        with self.assertRaises(NotADirectoryError):
            indexer.build(self.root / "missing", self.db)

    def test_search_ranks_matching_note_first(self):
        indexer.build(self.root, self.db)
        conn = indexer.connect(self.db)
        try:
            hits = indexer.search(conn, "prompt bundles", 3)
        finally:
            conn.close()
        self.assertEqual(hits[0]["path"], "two.txt")

    def test_search_without_terms_returns_nothing(self):
        indexer.build(self.root, self.db)
        conn = indexer.connect(self.db)
        try:
            self.assertEqual(indexer.search(conn, "the of", 3), [])
        finally:
            conn.close()

    def test_preview_is_truncated(self):
        text = "word " * 40
        self.assertLessEqual(len(indexer.preview(text)), 80)
        self.assertTrue(indexer.preview(text).endswith("..."))
