"""Checks that the proposed package keeps source citations and decisions intact."""
import copy
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from docx import Document
from openpyxl import load_workbook

import package as review_package


ROOT = Path(__file__).resolve().parents[1]


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads((ROOT / "data/mock_cases.json").read_text(encoding="utf-8"))
        cls.articles = json.loads((ROOT / "data/articles.json").read_text(encoding="utf-8"))
        cls.ai = json.loads((ROOT / "data/mock_ai_cases.json").read_text(encoding="utf-8"))

    def test_register_memo_map_and_zip(self):
        cases, articles = copy.deepcopy(self.cases), copy.deepcopy(self.articles)
        decisions = {
            cases[0]["id"]: {"decision": "accepted", "final_action": "cross_reference",
                             "final_home": cases[0]["home"], "final_text": "DRAFT - refer to CAR-DEF.",
                             "reviewer": "Expert A", "timestamp": "2026-11-30T10:00:00Z"},
            cases[2]["id"]: {"decision": "rejected", "final_action": "keep_with_justification",
                             "final_home": cases[2]["home"], "note": "Different technical scope.",
                             "reviewer": "Expert B", "timestamp": "2026-11-30T10:05:00Z"},
        }
        with TemporaryDirectory() as folder:
            files = review_package.build_package(cases, decisions, self.ai, articles, folder)
            self.assertEqual(len(files), 4)
            wb = load_workbook(files[0], read_only=True)
            self.assertEqual(wb.sheetnames, ["Register", "Places", "Summary"])
            self.assertEqual(wb["Register"].max_row, len(cases) + 1)
            first_quote = cases[0]["places"][0]["quote"]
            self.assertEqual(wb["Places"]["G2"].value, first_quote)
            self.assertEqual(wb["Places"]["E2"].value, str(cases[0]["places"][0]["page"]))
            wb.close()
            doc = Document(files[1])
            memo = "\n".join(p.text for p in doc.paragraphs)
            self.assertIn("Expert A", memo)
            self.assertIn("DRAFT - refer to CAR-DEF.", memo)
            self.assertIn("DRAFT reference wording: Replace the local definition", memo)
            self.assertIn("Different technical scope.", memo)
            with open(files[2], encoding="utf-8-sig", newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(len(rows), len(cases))
            self.assertEqual(rows[0]["proposed_home"], cases[0]["home"])
            self.assertEqual(rows[2]["decision"], "rejected")
            data = review_package.package_zip(files)
            with TemporaryDirectory() as folder2:
                archive = Path(folder2) / "package.zip"
                archive.write_bytes(data)
                with zipfile.ZipFile(archive) as zf:
                    self.assertEqual(len(zf.namelist()), 4)
        self.assertEqual(cases, self.cases)
        self.assertEqual(articles, self.articles)

    def test_unverified_source_quote_prevents_export(self):
        cases = copy.deepcopy(self.cases)
        cases[0]["places"][0]["quote"] = "Invented quotation"
        with TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "Unverified source quote"):
                review_package.build_package(cases, {}, {}, self.articles, folder)


if __name__ == "__main__":
    unittest.main()
