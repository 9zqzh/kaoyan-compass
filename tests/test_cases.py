#!/usr/bin/env python3
"""Regression checks for the bundled case index; standard library only."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "cases.py"
DATA = SKILL / "references" / "case-library" / "cases"


def run(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, encoding="utf-8", check=False,
    )


def rows():
    out = []
    for path in sorted(DATA.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.loads(line))
    return out


class CaseIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = rows()

    def test_snapshot_counts(self):
        self.assertEqual(len(self.rows), 134)
        self.assertEqual(sum(r["admission_year"] == 2025 for r in self.rows), 40)
        self.assertEqual(sum(r["admission_year"] == 2026 for r in self.rows), 94)
        self.assertEqual(len({r["case_id"] for r in self.rows}), 134)

    def test_validate(self):
        p = run("validate")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("OK 134 cases", p.stdout)

    def test_every_row_has_inclusion_route_and_source(self):
        for r in self.rows:
            self.assertTrue(r["source_url"].startswith(("http://", "https://")), r["case_id"])
            admitted_985 = str(r["school_level"]).startswith("985")
            high_11408 = r["exam_code"] == "11408" and (
                (isinstance(r["score_total"], int) and r["score_total"] >= 400)
                or any(int(n) >= 400 for n in re.findall(r"(\d{3})\s*\+", r.get("score_claim") or ""))
            )
            self.assertTrue(admitted_985 or high_11408, r["case_id"])
            self.assertIn(r["provenance"][:2], {"A_", "B_", "C_"})

    def test_honest_grade_and_score_denominators(self):
        self.assertEqual(sum(r["provenance"].startswith("A_") for r in self.rows), 32)
        self.assertEqual(sum(r["provenance"].startswith("B_") for r in self.rows), 43)
        self.assertEqual(sum(r["provenance"].startswith("C_") for r in self.rows), 59)
        self.assertEqual(sum(isinstance(r["score_total"], int) and r["score_total"] >= 400 for r in self.rows), 37)
        self.assertEqual(sum(
            (isinstance(r["score_total"], int) and r["score_total"] >= 400)
            or any(int(n) >= 400 for n in re.findall(r"(\d{3})\s*\+", r.get("score_claim") or ""))
            for r in self.rows
        ), 43)

    def test_c_level_is_not_presented_as_fulltext(self):
        for r in self.rows:
            if r["provenance"].startswith("C_"):
                self.assertNotIn(r["content_scope"], {"full_text", "full_readme_available", "profile_fulltext"})

    def test_search_filters(self):
        p = run("search", "--school", "北京大学", "--min-score", "400", "--limit", "100")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("matched 13", p.stdout)
        self.assertIn("pku-sm-2026-10", p.stdout)
        self.assertNotIn("pku-sm-2025-13", p.stdout)
        p = run("search", "--year", "2026", "--provenance", "A", "--limit", "100")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("matched 21", p.stdout)
        self.assertIn("ustc-2026-official-410", p.stdout)
        self.assertIn("wechat-2026-seu-lizhaofu", p.stdout)

    def test_background_profile_fields(self):
        profiled = [r for r in self.rows if isinstance(r.get("background_profile"), dict)]
        self.assertEqual(len(profiled), 46)
        self.assertEqual(sum(bool(re.search("双非|二本|民办|三无", r["background_profile"]["undergrad_tier"])) for r in profiled), 38)
        pku = next(r for r in self.rows if r["case_id"] == "pku-sm-2026-05")
        self.assertEqual(pku["background_profile"]["gpa"], "3.64/5")
        self.assertEqual(pku["background_profile"]["cet6"], "500")
        hust = next(r for r in self.rows if r["case_id"] == "wechat-2026-hust-364")
        self.assertEqual(hust["background_profile"]["cet4"], "460")
        self.assertEqual(hust["background_profile"]["research"], "自述无科研（三无）")
        p = run("search", "--has-profile", "--contains", "双非", "--limit", "100")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("matched 38", p.stdout)
        self.assertIn("sdu-2026-hit-qizheng", p.stdout)
        sdu = next(r for r in self.rows if r["case_id"] == "xhs-2026-sdu-22408")
        self.assertEqual(sdu["score_total"], 385)
        self.assertEqual(sdu["background_profile"]["gpa"], "3.1/5")

    def test_show_example(self):
        p = run("show", "nju-cs25-03")
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout)["score_total"], 375)


if __name__ == "__main__":
    unittest.main(verbosity=2)
