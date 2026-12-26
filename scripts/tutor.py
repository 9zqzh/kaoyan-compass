#!/usr/bin/env python3
"""本地、无依赖的考研复习导师状态工具（Python 3.10+）。

只管理用户自己的知识点与练习记录；不抓取网页、不调用模型、不发送通知。
用法见 ../references/personal-tutor.md。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

INTERVALS = (1, 3, 7, 14, 30)
RESULTS = ("correct", "partial", "wrong", "blank")


def parse_day(value: str | None) -> date:
    if not value:
        return datetime.now().astimezone().date()
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise SystemExit(f"日期必须为 YYYY-MM-DD：{value}") from exc


def load(path: Path, must_exist: bool = True) -> dict:
    if not path.exists():
        if must_exist:
            raise SystemExit(f"找不到状态文件：{path}。先运行 init。")
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"无法读取状态文件 {path}：{exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("points"), list):
        raise SystemExit("状态文件结构无效；不要自动覆盖，先备份并检查。")
    return data


def save_atomic(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def find_point(data: dict, point_id: str) -> dict:
    for point in data["points"]:
        if point["id"] == point_id:
            return point
    raise SystemExit(f"未知知识点 id：{point_id}")


def attempts_for(data: dict, point_id: str) -> list[dict]:
    return [a for a in data.get("attempts", []) if point_id in a.get("point_ids", [])]


def ratio(attempt: dict) -> float:
    maximum = float(attempt.get("max_score") or 0)
    if maximum > 0:
        return max(0.0, min(1.0, float(attempt.get("score") or 0) / maximum))
    return {"correct": 1.0, "partial": 0.5}.get(attempt.get("result"), 0.0)


def priority(data: dict, point: dict, as_of: date) -> float:
    """排序启发式，不是掌握概率；只用于决定先看/先练什么。"""
    history = attempts_for(data, point["id"])[-5:]
    if not history:
        return -1.0
    recent = sum(ratio(a) for a in history) / len(history)
    next_review = point.get("next_review")
    overdue = 0
    if next_review:
        overdue = max(0, (as_of - date.fromisoformat(next_review)).days)
    score = (1.0 - recent) * 0.70
    score += min(int(point.get("lapses", 0)), 5) / 5 * 0.15
    score += min(overdue, 30) / 30 * 0.10
    score += 0.05 if point.get("hint_used_last") else 0.0
    return min(1.0, score)


def decorate(data: dict, point: dict, as_of: date) -> dict:
    history = attempts_for(data, point["id"])[-5:]
    recent = round(sum(ratio(a) for a in history) / len(history), 3) if history else None
    next_review = point.get("next_review")
    overdue = 0
    due = False
    if next_review:
        due_date = date.fromisoformat(next_review)
        overdue = max(0, (as_of - due_date).days)
        due = due_date <= as_of
    return {
        "id": point["id"],
        "subject": point["subject"],
        "module": point.get("module", ""),
        "name": point["name"],
        "status": point.get("status", "new"),
        "attempts": len(attempts_for(data, point["id"])),
        "recent_score_ratio": recent,
        "lapses": point.get("lapses", 0),
        "last_review": point.get("last_review"),
        "next_review": next_review,
        "due": due,
        "overdue_days": overdue,
        "priority": round(priority(data, point, as_of), 3),
    }


def cmd_init(args: argparse.Namespace) -> None:
    path = Path(args.state)
    if path.exists():
        raise SystemExit(f"状态文件已存在，拒绝覆盖：{path}")
    data = {
        "version": 1,
        "config": {
            "exam_year": args.exam_year,
            "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "note": "Priority is a review ordering heuristic, not a mastery probability.",
        },
        "points": [],
        "attempts": [],
    }
    save_atomic(path, data)
    print(f"已初始化：{path}")


def cmd_add_point(args: argparse.Namespace) -> None:
    path = Path(args.state)
    data = load(path)
    if any(p.get("id") == args.id for p in data["points"]):
        raise SystemExit(f"知识点已存在，未改动：{args.id}")
    point = {
        "id": args.id,
        "subject": args.subject.strip(),
        "module": args.module.strip(),
        "name": args.name.strip(),
        "status": "new",
        "ease": 2.5,
        "interval_days": 0,
        "repetitions": 0,
        "lapses": 0,
        "last_review": None,
        "next_review": None,
        "hint_used_last": False,
    }
    data["points"].append(point)
    save_atomic(path, data)
    print(f"已加入知识点：{args.id}（尚未评估）")


def cmd_log(args: argparse.Namespace) -> None:
    path = Path(args.state)
    data = load(path)
    if args.max_score is None or args.max_score <= 0:
        raise SystemExit("--max-score 必须大于 0")
    if args.score is None or not (0 <= args.score <= args.max_score):
        raise SystemExit("--score 必须在 0 到 --max-score 之间")
    if args.time_seconds is not None and args.time_seconds < 0:
        raise SystemExit("--time-seconds 不能为负")
    day = parse_day(args.date)
    point_ids = list(dict.fromkeys(args.point))
    points = [find_point(data, pid) for pid in point_ids]
    attempt = {
        "recorded_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "date": day.isoformat(),
        "point_ids": point_ids,
        "result": args.result,
        "score": args.score,
        "max_score": args.max_score,
        "error_types": args.error_type or [],
        "time_seconds": args.time_seconds,
        "hint_used": bool(args.hint_used),
        "source": args.source or "",
        "note": args.note or "",
    }
    data.setdefault("attempts", []).append(attempt)
    effective_correct = args.result == "correct" and not args.hint_used
    for point in points:
        point["last_review"] = day.isoformat()
        point["hint_used_last"] = bool(args.hint_used)
        if effective_correct:
            point["repetitions"] = int(point.get("repetitions", 0)) + 1
            reps = point["repetitions"]
            point["ease"] = min(2.8, float(point.get("ease", 2.5)) + 0.05)
            if reps <= len(INTERVALS):
                interval = INTERVALS[reps - 1]
            else:
                interval = min(90, int(max(1, point.get("interval_days", 1)) * 1.8))
            point["interval_days"] = interval
            point["next_review"] = (day + timedelta(days=interval)).isoformat()
            point["status"] = "mastered" if reps >= 5 else "reviewing"
        else:
            point["repetitions"] = 0
            point["lapses"] = int(point.get("lapses", 0)) + 1
            penalty = 0.10 if args.result == "partial" else 0.20
            point["ease"] = max(1.3, float(point.get("ease", 2.5)) - penalty)
            point["interval_days"] = 1
            point["next_review"] = (day + timedelta(days=1)).isoformat()
            point["status"] = "learning"
    save_atomic(path, data)
    print("已记录；下次复习：" + "；".join(f"{p['id']}={p['next_review']}" for p in points))


def cmd_due(args: argparse.Namespace) -> None:
    data = load(Path(args.state))
    day = parse_day(args.as_of)
    rows = [decorate(data, p, day) for p in data["points"]]
    rows = [r for r in rows if r["due"] and (not args.subject or r["subject"] == args.subject)]
    rows.sort(key=lambda r: (r["next_review"], -r["priority"], r["id"]))
    rows = rows[: args.limit]
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    if not rows:
        print("没有到期复习项。未评估的新知识点请先测，不要当作已掌握。")
        return
    print("到期/逾期的已学知识点（按复习日与薄弱优先）：")
    for row in rows:
        print(
            f"- [{row['subject']}] {row['name']} ({row['id']})："
            f"近{row['attempts'] if row['attempts'] < 5 else 5}次得分率 {row['recent_score_ratio']:.0%}，"
            f"遗忘{row['lapses']}次，逾期{row['overdue_days']}天"
        )


def cmd_weak(args: argparse.Namespace) -> None:
    data = load(Path(args.state))
    day = parse_day(args.as_of)
    rows = [decorate(data, p, day) for p in data["points"]]
    rows = [r for r in rows if r["attempts"] > 0 and (not args.subject or r["subject"] == args.subject)]
    rows.sort(key=lambda r: (-r["priority"], r["id"]))
    rows = rows[: args.limit]
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    if not rows:
        print("尚无作答记录：还不能判断薄弱点。先做诊断题并记录结果。")
        return
    print("优先复习候选（启发式排序，不是掌握概率）：")
    for row in rows:
        print(
            f"- {row['name']} ({row['id']})：近期得分率 {row['recent_score_ratio']:.0%}，"
            f"遗忘{row['lapses']}次，优先级{row['priority']:.2f}，状态{row['status']}"
        )


def cmd_report(args: argparse.Namespace) -> None:
    data = load(Path(args.state))
    day = parse_day(args.as_of)
    rows = [decorate(data, p, day) for p in data["points"]]
    subjects: dict[str, dict[str, int]] = {}
    for row in rows:
        bucket = subjects.setdefault(row["subject"], {"total": 0, "new": 0, "learning": 0, "reviewing": 0, "mastered": 0, "due": 0})
        bucket["total"] += 1
        bucket[row["status"]] = bucket.get(row["status"], 0) + 1
        bucket["due"] += int(row["due"])
    result = {"as_of": day.isoformat(), "subjects": subjects, "total_attempts": len(data.get("attempts", []))}
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    print(f"截至 {day.isoformat()}：共 {len(rows)} 个知识点，{result['total_attempts']} 条作答记录")
    for subject, counts in sorted(subjects.items()):
        print(f"- {subject}：共{counts['total']}，未评估{counts['new']}，学习中{counts['learning']}，复习中{counts['reviewing']}，暂定熟练{counts['mastered']}，到期{counts['due']}")
    if result["total_attempts"] == 0:
        print("提醒：以上都为未评估状态，不能称为薄弱点或已掌握。")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="kaoyan-compass 本地复习导师状态工具")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init", help="创建全新的状态文件，不覆盖已有文件")
    p.add_argument("state")
    p.add_argument("--exam-year", type=int, required=True)
    p.set_defaults(func=cmd_init)
    p = sub.add_parser("add-point", help="加入知识点；初始为未评估")
    p.add_argument("state")
    p.add_argument("--id", required=True)
    p.add_argument("--subject", required=True)
    p.add_argument("--module", required=True)
    p.add_argument("--name", required=True)
    p.set_defaults(func=cmd_add_point)
    p = sub.add_parser("log", help="记录一次真实作答并安排下次复习")
    p.add_argument("state")
    p.add_argument("--point", action="append", required=True)
    p.add_argument("--result", choices=RESULTS, required=True)
    p.add_argument("--score", type=float, required=True)
    p.add_argument("--max-score", type=float, required=True)
    p.add_argument("--error-type", action="append", default=[])
    p.add_argument("--time-seconds", type=int)
    p.add_argument("--hint-used", action="store_true")
    p.add_argument("--source", default="")
    p.add_argument("--note", default="")
    p.add_argument("--date")
    p.set_defaults(func=cmd_log)
    p = sub.add_parser("due", help="查看到期/逾期复习项")
    p.add_argument("state")
    p.add_argument("--as-of")
    p.add_argument("--subject")
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_due)
    p = sub.add_parser("weak", help="查看优先复习候选；必须有作答记录")
    p.add_argument("state")
    p.add_argument("--as-of")
    p.add_argument("--subject")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_weak)
    p = sub.add_parser("report", help="按科目汇总状态")
    p.add_argument("state")
    p.add_argument("--as-of")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_report)
    return parser


def main() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit("需要 Python 3.10+")
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
