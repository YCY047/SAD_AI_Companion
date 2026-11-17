"""One command for a whole round: dialogues -> scoring -> summary -> kept data.

For every chosen patient case it runs run_dialogue.py, then scores the new
sessions with score_session.py, then writes a summary table and collects the
sessions that reached the threshold. Everything for a round goes into
data/<round>/. Running the same command again continues where it stopped.

Usage:
  python run_pipeline.py --round round1                 # all 20 cases, once each
  python run_pipeline.py --round round1 --repeat 3      # three dialogues per case
  python run_pipeline.py --round test --case 0 1 --runs 1
"""

import argparse
import json
import statistics
import subprocess
import sys
from pathlib import Path

import sad_counselor as sc

BASE_DIR = Path(__file__).resolve().parent
CASES_FILE = BASE_DIR / "patient_ai" / "outputs" / "sad_intakes_neutral_candidates_20.jsonl"
CRITERIA = json.loads((BASE_DIR / "prompts" / "ctrs_criteria.json").read_text(encoding="utf-8"))


MAX_FAILURES_IN_A_ROW = 3


def run_script(name, *args):
    """Run one of the project's scripts; its output goes straight to the screen."""
    return subprocess.run([sys.executable, str(BASE_DIR / name), *map(str, args)],
                          cwd=BASE_DIR).returncode


def find_sessions(sessions_dir):
    """{case number: [session file names, oldest first]} for this round, read from
    the saved files themselves. Sessions that ended with an error are left out,
    so they are run again."""
    with open(CASES_FILE, encoding="utf-8") as f:
        numbers = {json.loads(line)["case_id"]: i
                   for i, line in enumerate(l for l in f if l.strip())}
    found = {}
    for path in sorted(sessions_dir.glob("*.json")):
        session = json.loads(path.read_text(encoding="utf-8"))
        if session.get("status") != "error" and session.get("case_id") in numbers:
            found.setdefault(numbers[session["case_id"]], []).append(path.name)
    return found


def run_dialogues(args, sessions_dir):
    """Run dialogues until every chosen case has `--repeat` of them. Returns False
    if it gave up because several dialogues in a row failed."""
    failures = 0
    for repeat in range(1, args.repeat + 1):
        for case in args.case:
            done = find_sessions(sessions_dir).get(case, [])
            if len(done) >= repeat:
                print(f"略過個案 {case} 第 {repeat} 段：已有對話 {done[repeat - 1]}")
                continue
            code = run_script("run_dialogue.py", "--case", case, "--max-turns", args.max_turns,
                              "--language", args.language, "--output-dir", sessions_dir,
                              *(["--teacher"] if args.teacher else []))
            if code or len(find_sessions(sessions_dir).get(case, [])) < repeat:
                failures += 1
                print(f"個案 {case} 第 {repeat} 段沒有完成，重跑同一個指令會再試一次。")
                if failures >= MAX_FAILURES_IN_A_ROW:
                    print(f"\n連續 {failures} 段對話失敗，可能是連不上模型伺服器，先停止。"
                          "確認連線後，重跑同一個指令就會接下去。")
                    return False
            else:
                failures = 0
    return True


def summarize(args, round_dir, sessions_dir, scores_dir):
    rows, kept = [], []
    ordered = [(case, repeat, name)
               for case, names in sorted(find_sessions(sessions_dir).items())
               for repeat, name in enumerate(names, 1)]
    for case, repeat, name in ordered:
        session = json.loads((sessions_dir / name).read_text(encoding="utf-8"))
        turns = sum(m["role"] == "counselor" for m in session["history"]) - 1
        score_file = scores_dir / name
        score = json.loads(score_file.read_text(encoding="utf-8")) if score_file.exists() else None
        # Older sessions name one technique in "cbt_technique" and have no check.
        techniques = session.get("cbt_techniques") or [session.get("cbt_technique") or "－"]
        rows.append({"case": case, "repeat": repeat, "file": name, "status": session["status"],
                     "turns": turns, "score": score, "techniques": "、".join(techniques),
                     "check": sc.check_guidelines(session["history"], session["status"])})
        if score and score["average"] >= args.threshold:
            # The patient's private intake form is not part of the training data.
            data = {k: v for k, v in session.items() if k != "patient_case"}
            kept.append({**data, "session_file": name, "average": score["average"]})

    scored = [r["score"] for r in rows if r["score"]]
    lines = [f"# {args.round} 的結果", "",
             "| 個案 | 第幾段 | 結束狀態 | 輪數 | 技巧 | 多問句 | 超過 3 句 | 說出技巧 | 說出扭曲 | 平均 | 保留 | 檔案 |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        average = f"{r['score']['average']:.2f}" if r["score"] else "未評分"
        keep = ("是" if r["score"]["average"] >= args.threshold else "否") if r["score"] else "－"
        check = r["check"]
        lines.append(f"| {r['case']} | {r['repeat']} | {r['status']} | {r['turns']} | "
                     f"{r['techniques']} | {len(check['multi_question_turns'])} | "
                     f"{len(check['long_turns'])} | {len(check['named_technique_turns'])} | "
                     f"{len(check['named_distortion_turns'])} | "
                     f"{average} | {keep} | {r['file']} |")
    lines.append("")
    if scored:
        lines.append(f"- 對話 {len(rows)} 段，已評分 {len(scored)} 段，"
                     f"達到 {args.threshold} 分的 {len(kept)} 段")
        lines.append(f"- 平均：{statistics.mean(s['average'] for s in scored):.2f}")
        lines.append("- 各項目平均：" + "、".join(
            f"{c['name']} {statistics.mean(s['criteria'][c['key']]['mean'] for s in scored):.2f}"
            for c in CRITERIA))
    else:
        lines.append(f"- 對話 {len(rows)} 段，還沒有評分結果")
    generated = sum(r["check"]["counselor_turns"] for r in rows)
    if generated:
        def share(key):
            count = sum(len(r["check"][key]) for r in rows)
            return f"{count} 輪（{count / generated:.0%}）"
        lines.append(f"- 對話準則（程式只記錄，不影響對話；治療師共 {generated} 輪）："
                     f"一輪有兩個以上問句 {share('multi_question_turns')}、"
                     f"超過 3 句 {share('long_turns')}、"
                     f"說出技巧或元件名稱 {share('named_technique_turns')}、"
                     f"說出扭曲類型 {share('named_distortion_turns')}")
    counts = {}
    for r in rows:
        for technique in r["techniques"].split("、"):
            counts[technique] = counts.get(technique, 0) + 1
    lines.append("- 技巧：" + "、".join(f"{name} {count} 段" for name, count
                                      in sorted(counts.items(), key=lambda item: -item[1])))
    statuses = [r["status"] for r in rows]
    lines.append("- 結束狀態：" + "、".join(f"{s} {statuses.count(s)} 段"
                                        for s in sorted(set(statuses))))
    summary = "\n".join(lines) + "\n"
    (round_dir / "summary.md").write_text(summary, encoding="utf-8")
    with open(round_dir / "kept.jsonl", "w", encoding="utf-8") as f:
        for item in kept:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print("\n" + summary)
    print(f"總表：{round_dir / 'summary.md'}")
    print(f"保留的對話（{len(kept)} 段）：{round_dir / 'kept.jsonl'}")


def main():
    with open(CASES_FILE, encoding="utf-8") as f:
        case_count = sum(1 for line in f if line.strip())
    parser = argparse.ArgumentParser(description="Dialogues, scoring and summary in one run.")
    parser.add_argument("--round", required=True,
                        help="Name of this round, e.g. round1. Results go to data/<round>/.")
    parser.add_argument("--case", type=int, nargs="+", default=list(range(case_count)),
                        help=f"Patient case numbers. Default: all {case_count}.")
    parser.add_argument("--repeat", type=int, default=1, help="Dialogues per case.")
    parser.add_argument("--max-turns", type=int, default=20)
    parser.add_argument("--language", choices=["zh-TW", "en"], default="en",
                        help="Counselor's language.")
    parser.add_argument("--runs", type=int, default=3, help="Ratings per CTRS item.")
    parser.add_argument("--threshold", type=float, default=5.0)
    parser.add_argument("--teacher", action="store_true",
                        help="For making training data only: the planning step also sees "
                             "the client's unhelpful thought, thinking pattern and reframed "
                             "thoughts, and names three techniques instead of one.")
    parser.add_argument("--skip-scoring", action="store_true",
                        help="Only run the dialogues and rebuild the summary.")
    args = parser.parse_args()

    round_dir = BASE_DIR / "data" / args.round
    sessions_dir, scores_dir = round_dir / "sessions", round_dir / "scores"
    sessions_dir.mkdir(parents=True, exist_ok=True)
    scores_dir.mkdir(exist_ok=True)

    connected = run_dialogues(args, sessions_dir)
    if connected and not args.skip_scoring:
        run_script("score_session.py", sessions_dir, "--output-dir", scores_dir,
                   "--runs", args.runs, "--threshold", args.threshold)
    summarize(args, round_dir, sessions_dir, scores_dir)


if __name__ == "__main__":
    sys.exit(main())
