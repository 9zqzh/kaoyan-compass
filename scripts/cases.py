#!/usr/bin/env python3
"""Query the bundled public-account case index. Standard library only.

The dataset contains public self-reports / official summaries, not verified
admissions records. This script only searches local records; it never fetches
the source URLs or treats a C-grade title claim as full-text evidence.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "references" / "case-library" / "cases"
REQUIRED = {
    "case_id", "admission_year", "exam_code", "school", "school_level",
    "program", "outcome", "score_total", "score_claim", "source_platform",
    "source_url", "source_date", "provenance", "content_scope",
    "selection_basis", "caveat", "tags",
}
ALLOWED_YEARS = {2025, 2026}
GRADES = ("A_", "B_", "C_")
PROFILE_FIELDS = ("undergrad_tier", "gpa", "rank", "cet4", "cet6", "research", "competitions", "internships", "projects", "retest_prep")


def load():
    rows = []
    paths = sorted(DATA_DIR.glob("*.jsonl"))
    if not paths:
        raise SystemExit(f"no case shards found under {DATA_DIR}")
    for path in paths:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"invalid JSON at {path}:{lineno}: {exc}")
    return rows


def is_400(row):
    claim = row.get("score_claim") or ""
    numeric_ge_400 = isinstance(row.get("score_total"), int) and row["score_total"] >= 400
    claimed_floor = any(int(n) >= 400 for n in re.findall(r"(\d{3})\s*\+", claim))
    return numeric_ge_400 or claimed_floor


def validate(rows):
    errors = []
    seen = set()
    for i, row in enumerate(rows, 1):
        rid = row.get("case_id") or f"row {i}"
        missing = REQUIRED - row.keys()
        if missing:
            errors.append(f"{rid}: missing {sorted(missing)}")
        if rid in seen:
            errors.append(f"{rid}: duplicate case_id")
        seen.add(rid)
        year = row.get("admission_year")
        if year not in ALLOWED_YEARS:
            errors.append(f"{rid}: admission_year not in {sorted(ALLOWED_YEARS)}: {year!r}")
        score = row.get("score_total")
        if score is not None and (isinstance(score, bool) or not isinstance(score, int) or not 0 <= score <= 500):
            errors.append(f"{rid}: invalid score_total {score!r}")
        if not any(str(row.get("provenance", "")).startswith(g) for g in GRADES):
            errors.append(f"{rid}: invalid provenance")
        url = row.get("source_url") or ""
        if not re.match(r"^https?://", url):
            errors.append(f"{rid}: missing http(s) source_url")
        if not row.get("source_locator"):
            errors.append(f"{rid}: missing source_locator")
        if not row.get("caveat"):
            errors.append(f"{rid}: missing caveat")
        if not isinstance(row.get("tags"), list):
            errors.append(f"{rid}: tags must be list")
        if "background_profile" in row:
            profile = row["background_profile"]
            if not isinstance(profile, dict) or not profile.get("undergrad_tier"):
                errors.append(f"{rid}: background_profile must be dict with undergrad_tier")
            elif not any(profile.get(k) not in (None, "", []) for k in PROFILE_FIELDS):
                errors.append(f"{rid}: empty background_profile")
        # Inclusion contract: 985 admission claim, or 11408 >= 400 claim.
        admission985 = str(row.get("school_level", "")).startswith("985")
        if not (admission985 or is_400(row)):
            errors.append(f"{rid}: outside inclusion rule")
        # Score totals >=400 should only be treated as 11408 high scores when
        # exam_code explicitly says 11408 (other exam types remain eligible
        # only through the 985-admission route, not as 11408 400+).
        if row.get("exam_code") != "11408" and "11408_400" in row.get("selection_basis", ""):
            errors.append(f"{rid}: 11408_400 basis without exam_code 11408")
    return errors


def cmd_validate(rows):
    errors = validate(rows)
    if errors:
        for e in errors:
            print("ERROR", e)
        raise SystemExit(1)
    print(f"OK {len(rows)} cases, unique ids, schema and inclusion checks passed")


def cmd_stats(rows):
    print("total", len(rows))
    print("year", dict(sorted(Counter(r["admission_year"] for r in rows).items())))
    print("grade", dict(sorted(Counter(r["provenance"].split("_", 1)[0] for r in rows).items())))
    print("provenance")
    for k, v in Counter(r["provenance"] for r in rows).most_common():
        print(f"  {v:>2}  {k}")
    print("school")
    for k, v in Counter(r["school"] for r in rows).most_common():
        print(f"  {v:>2}  {k}")
    print("score_total>=400", sum(isinstance(r.get("score_total"), int) and r["score_total"] >= 400 for r in rows))
    print("includes_400+_claim", sum(is_400(r) for r in rows))
    print("numeric_total", sum(isinstance(r.get("score_total"), int) for r in rows))
    print("exam_code_11408", sum(r.get("exam_code") == "11408" for r in rows))
    profiles = [r.get("background_profile") for r in rows if isinstance(r.get("background_profile"), dict)]
    print("with_background_profile", len(profiles))
    print("profile_field_non_null", {k: sum(p.get(k) not in (None, "", []) for p in profiles) for k in PROFILE_FIELDS})


def match_num(value, target, op):
    if value is None:
        return False
    return value >= target if op == "ge" else value <= target


def cmd_search(rows, a):
    selected = []
    for r in rows:
        if a.year and r.get("admission_year") != a.year:
            continue
        if a.school and a.school not in str(r.get("school", "")):
            continue
        if a.exam and a.exam not in str(r.get("exam_code", "")):
            continue
        if a.tag and a.tag not in r.get("tags", []):
            continue
        if a.provenance and not str(r.get("provenance", "")).startswith(a.provenance):
            continue
        if a.has_profile and not isinstance(r.get("background_profile"), dict):
            continue
        if a.min_score is not None and not match_num(r.get("score_total"), a.min_score, "ge"):
            continue
        if a.max_score is not None and not match_num(r.get("score_total"), a.max_score, "le"):
            continue
        if a.contains:
            hay = " ".join(
                str(r.get(k) or "") for k in ("case_id", "school", "program", "background", "score_claim", "source_locator")
            ) + " " + " ".join(r.get("tags", []))
            hay += " " + json.dumps(r.get("background_profile") or {}, ensure_ascii=False)
            if a.contains.lower() not in hay.lower():
                continue
        selected.append(r)
    for r in selected[:a.limit]:
        total = r.get("score_total") if r.get("score_total") is not None else (r.get("score_claim") or "?")
        tags = ",".join(r.get("tags", []))
        print(f"{r['case_id']} | {r['admission_year']} | {r['school']} | score={total} | {r['provenance']} | {tags}")
        print(f"  {r['source_url']}")
    print(f"matched {len(selected)}; shown {min(a.limit, len(selected))}")


def cmd_show(rows, case_id):
    found = [r for r in rows if r["case_id"] == case_id]
    if not found:
        raise SystemExit(f"case not found: {case_id}")
    print(json.dumps(found[0], ensure_ascii=False, indent=2))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validate")
    sub.add_parser("stats")
    s = sub.add_parser("search")
    s.add_argument("--year", type=int, choices=sorted(ALLOWED_YEARS))
    s.add_argument("--school")
    s.add_argument("--exam", help="explicit exam-code substring, e.g. 11408")
    s.add_argument("--tag")
    s.add_argument("--contains")
    s.add_argument("--provenance", choices=["A", "B", "C"])
    s.add_argument("--has-profile", action="store_true", help="only cases with structured background_profile")
    s.add_argument("--min-score", type=int)
    s.add_argument("--max-score", type=int)
    s.add_argument("--limit", type=int, default=15)
    sh = sub.add_parser("show")
    sh.add_argument("case_id")
    a = p.parse_args()
    rows = load()
    if a.cmd in ("stats", "search"):
        errs = validate(rows)
        if errs:
            raise SystemExit("dataset invalid; run validate")
    if a.cmd == "validate":
        cmd_validate(rows)
    elif a.cmd == "stats":
        cmd_stats(rows)
    elif a.cmd == "search":
        cmd_search(rows, a)
    elif a.cmd == "show":
        cmd_show(rows, a.case_id)


if __name__ == "__main__":
    main()
