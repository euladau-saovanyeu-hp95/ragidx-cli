import tempfile
import unittest
from pathlib import Path

from ragidx import indexer


class EmptyIndexTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "notes"
        self.root.mkdir()
        self.db = Path(self.tmp.name) / "idx.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_without_notes(self):
        stats = indexer.build(self.root, self.db)
        self.assertEqual(stats["notes"], 0)

    def test_search_without_documents(self):
        indexer.build(self.root, self.db)
        conn = indexer.connect(self.db)
        try:
            self.assertEqual(indexer.search(conn, "prompt bundles", 5), [])
        finally:
            conn.close()
