"""The glossary counter must reject corrupt records even when totals agree."""
import copy
import json
import unittest
from pathlib import Path

from history import glossary_audit as audit

ROOT = Path(__file__).resolve().parent


class GlossaryTests(unittest.TestCase):
    def setUp(self):
        self.document = {
            "meta": {"repos": 2, "files": 2, "lines": 20, "theorems": 1,
                     "lemmas": 1, "total": 2, "campaign_decls": 1},
            "R": [["a", "a", "Campaign Zero-Mathlib (Local Staging)", 1, 10, 1, 0, 1],
                  ["b", "b", "Mathlib Research", 1, 10, 0, 1, 1]],
            "F": ["Main.lean"], "G": ["group"],
            "E": [[0, 0, 5, "exampleA", 0, 0], [1, 0, 5, "exampleB", 1, 0]],
        }

    def test_filename_can_be_shared(self):
        counts = audit.recount(self.document)
        self.assertEqual(counts["files"], 2)
        self.assertEqual(counts["campaign_repos"], 1)
        self.assertEqual(counts["mathlib_decls"], 1)

    def test_bad_indices_and_kind(self):
        for field, invalid in ((0, -1), (0, 2), (1, -1), (1, 1), (2, 0),
                               (2, 11), (4, False), (4, 2), (5, -1), (5, 1)):
            doc = copy.deepcopy(self.document)
            doc["E"][0][field] = invalid
            with self.subTest(field=field, value=invalid), self.assertRaises(ValueError):
                audit.recount(doc)

    def test_reassignment_leaves_aggregate_unchanged(self):
        self.document["E"][0][0] = 1
        with self.assertRaisesRegex(ValueError, "entry counts"):
            audit.recount(self.document)

    def test_duplicate_despite_balanced_totals(self):
        self.document["E"][1] = self.document["E"][0].copy()
        with self.assertRaisesRegex(ValueError, "duplicate source entry"):
            audit.recount(self.document)

    def test_changed_aggregate(self):
        self.document["meta"]["lemmas"] += 1
        with self.assertRaisesRegex(ValueError, "metadata lemmas"):
            audit.recount(self.document)

    def test_bound_to_inventory(self):
        with self.assertRaisesRegex(ValueError, "unbound glossary"):
            audit.audit([{"file": "LEAN_THEOREM_GLOSSARY_v116.json", "sha256": "0" * 64}])

    def test_edition_corrections(self):
        data = json.loads((ROOT / "history/glossary-counts.json").read_bytes())
        rows = {r["edition"]: r for r in data}
        self.assertEqual(rows[62]["total"], 47117)
        self.assertEqual(rows[66]["campaign_repos"], 11)
        for version, expected in [(83, (91, 92, 274)), (116, (122, 122, 166))]:
            row = rows[version]
            self.assertEqual((row["numbered_table_rows"], row["repos"],
                              row["entry_minus_pair"]), expected)
            self.assertEqual(row["total"], row["theorems"] + row["lemmas"])
        self.assertIn('id="glossaries"', (ROOT / "history/index.html").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
