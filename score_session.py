"""Scoring AI: rate saved counseling sessions on six CTRS items.

Follows CACTUS: three general counseling items and three CBT-specific items,
each scored 0-6 by an LLM judge. The score descriptions follow the CTRS (Young
& Beck, 1980) and the judge's rules follow CACTUS's published scoring prompts. A session whose average is below the
threshold (5.0 in the paper) is not kept as training data.

Usage:
  python score_session.py                     # every session in sessions/
  python score_session.py sessions/SAD_0389_20261111_233311.json --runs 1
"""

import argparse
import json
import re
import statistics
import sys
from pathlib import Path

from openai import OpenAIError

import sad_counselor as sc

CRITERIA = json.loads(sc.load_text("prompts/ctrs_criteria.json"))
SCORABLE_STATUSES = ("completed", "max_turns")
# Saved with every score, so results from different scoring standards are not
# mixed up. Change it when prompts/ctrs_criteria.json or ctrs_scoring.txt change.
# Scores without this field were made with the self-written descriptions.
SCORING_VERSION = "ctrs-cactus-nocap-20261116"
REASON_LANGUAGES = {
    "zh-TW": "Write the reason in Traditional Chinese as used in Taiwan (繁體中文). "
             "Keep the words \"Reason:\" and \"Score:\" in English.",
    "en": "Write the reason in English.",
}
# "Score: 4" or "Score: 4/6"; "Score: 4.5" and "Score: 10" are rejected.
SCORE_LINE = re.compile(r"Score\**\s*[:：]\s*\**\s*([0-6])(?![\d.])", re.IGNORECASE)
REASON_TEXT = re.compile(r"Reason\**\s*[:：]\s*(.*?)(?=\n\s*\**Score\**\s*[:：]|\Z)",
                         re.IGNORECASE | re.DOTALL)


def parse_rating(text):
    """Return (score, reason), or None if the judge did not follow the format."""
    scores = SCORE_LINE.findall(text)
    if not scores:
        return None
    reason = REASON_TEXT.search(text)
    return int(scores[-1]), (reason.group(1).strip().strip("*").strip() if reason else "")


def rate_once(llm, prompt):
    for _ in range(sc.GENERATION_ATTEMPTS):
        rating = parse_rating(llm.generate(prompt))
        if rating:
            return rating
    raise ValueError("The judge did not return a score in the expected format.")


def score_session(llm, session, runs=3, language="zh-TW"):
    template = sc.load_text("prompts/ctrs_scoring.txt")
    history = sc.format_history(session["history"])
    results = {}
    for criterion in CRITERIA:
        prompt = template.format(
            name=criterion["name"], question=criterion["question"],
            anchors="\n".join(f"{score}: {text}"
                              for score, text in criterion["anchors"].items()),
            history=history, language_instruction=REASON_LANGUAGES[language])
        ratings = [rate_once(llm, prompt) for _ in range(runs)]
        scores = [score for score, _ in ratings]
        results[criterion["key"]] = {
            "scores": scores,
            "mean": round(statistics.mean(scores), 2),
            "reasons": [reason for _, reason in ratings],
        }
        print(f"  {criterion['name']:<28}{results[criterion['key']]['mean']:.2f}  {scores}")

    def group_mean(group):
        return round(statistics.mean(results[c["key"]]["mean"] for c in CRITERIA
                                     if group in (c["group"], "all")), 2)

    return {"criteria": results, "general_mean": group_mean("general"),
            "cbt_mean": group_mean("cbt"), "average": group_mean("all")}


def session_files(paths):
    for path in map(Path, paths):
        yield from sorted(path.glob("*.json")) if path.is_dir() else [path]


def main():
    parser = argparse.ArgumentParser(description="Score counseling sessions with CTRS.")
    parser.add_argument("paths", nargs="*", default=[str(sc.BASE_DIR / "sessions")],
                        help="Session JSON files or folders. Default: sessions/")
    parser.add_argument("--runs", type=int, default=3,
                        help="Ratings per criterion; the mean is reported.")
    parser.add_argument("--threshold", type=float, default=5.0,
                        help="Minimum average to keep a session (5.0 in CACTUS).")
    parser.add_argument("--language", choices=list(REASON_LANGUAGES), default="zh-TW",
                        help="Language of the written reasons.")
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--disable-thinking", action=argparse.BooleanOptionalAction,
                        default=False, help="Judge without thinking: faster, less careful.")
    parser.add_argument("--output-dir", default=str(sc.BASE_DIR / "scores"))
    parser.add_argument("--overwrite", action="store_true",
                        help="Score again even if a score file already exists.")
    parser.add_argument("--criteria", default=None,
                        help="Another criteria file, e.g. the self-written descriptions in backups/. "
                             "Give a separate --output-dir so scores are not mixed.")
    args = parser.parse_args()

    if args.criteria:
        global CRITERIA
        CRITERIA = json.loads(Path(args.criteria).read_text(encoding="utf-8"))

    llm = sc.llm_from_env(temperature=0, max_tokens=args.max_tokens,
                          disable_thinking=args.disable_thinking)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    summary = []
    for path in session_files(args.paths):
        output = output_dir / path.name
        session = json.loads(path.read_text(encoding="utf-8"))
        if session.get("status") not in SCORABLE_STATUSES:
            print(f"略過 {path.name}：status 是 {session.get('status')}")
            continue
        if output.exists() and not args.overwrite:
            print(f"略過 {path.name}：已評分（加 --overwrite 可重評）")
            continue
        print(f"\n評分 {path.name}")
        try:
            result = score_session(llm, session, args.runs, args.language)
        except (ValueError, OpenAIError) as exc:
            print(f"  評分失敗：{type(exc).__name__}: {exc}")
            continue
        result = {"session_file": path.name, "case_id": session.get("case_id"),
                  "status": session["status"], "judge_model": llm.model,
                  "criteria_file": args.criteria or "prompts/ctrs_criteria.json",
                  "scoring_version": SCORING_VERSION,
                  "runs": args.runs, "threshold": args.threshold,
                  "passed": result["average"] >= args.threshold, **result}
        output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        summary.append(result)
        print(f"  平均 {result['average']:.2f}（一般 {result['general_mean']:.2f}｜"
              f"CBT {result['cbt_mean']:.2f}）→ {'保留' if result['passed'] else '不保留'}")
        print(f"  已儲存：{output}")

    if summary:
        kept = sum(r["passed"] for r in summary)
        print(f"\n共評分 {len(summary)} 段對話，{kept} 段達到 {args.threshold} 分。")


if __name__ == "__main__":
    sys.exit(main())
