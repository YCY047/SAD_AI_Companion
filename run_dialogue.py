"""Let the counselor AI and the patient AI talk to each other.

This script is the only link between the two sides (as in CACTUS's
CounselingEval). Each side receives plain text only:
  - the counselor sees the dialogue so far and the client's support brief
    (reference/support_briefs_20.csv): name, presenting problem, key symptoms
    and daily life impact, plus age and occupation from the intake form;
  - the patient sees the counselor's latest message.
Neither side is told who or what wrote the other's messages, and the patient's
the rest of the patient's private intake form never reaches the counselor.

Usage:
  python run_dialogue.py                      # first patient case, 20 turns
  python run_dialogue.py --case 0 3 7 --max-turns 10
"""

import argparse
import csv
import json
import os
import sys
from datetime import datetime

import sad_counselor as sc

PATIENT_DIR = sc.BASE_DIR / "patient_ai"
CASES_FILE = PATIENT_DIR / "outputs" / "sad_intakes_neutral_candidates_20.jsonl"
REFRAMES_FILE = sc.BASE_DIR / "reference" / "patternreframe_original_20.csv"
BRIEFS_FILE = sc.BASE_DIR / "reference" / "support_briefs_20.csv"
GREETINGS = {
    "zh-TW": "嗨，很高興見到你。今天想聊些什麼呢？",
    "en": "Hi, it's good to meet you. What would you like to talk about today?",
}


class PatientBridge:
    """Adapts the patient AI's `respond(text)` to run_session's client interface."""

    def __init__(self, patient):
        self.patient = patient

    def generate(self, history):
        print(f"\n諮商師：{history[-1]['message']}")
        reply = self.patient.respond(history[-1]["message"])
        print(f"個案：{reply}")
        return reply


def load_reframes():
    """{source_index: [reframed thought, ...]} from the PatternReframe rows the
    20 cases were built from. Empty if the file is missing."""
    if not REFRAMES_FILE.exists():
        return {}
    with open(REFRAMES_FILE, encoding="utf-8-sig", newline="") as f:
        return {row["source_index"]: [item["reframe"] for item in json.loads(row["reframes"])]
                for row in csv.DictReader(f)}


def load_briefs():
    """{case_id: row} from the support briefs: the part of each intake form that
    the counselor may see (presenting problem, key symptoms, daily life impact)."""
    with open(BRIEFS_FILE, encoding="utf-8-sig", newline="") as f:
        return {row["case_id"]: row for row in csv.DictReader(f)}


def counselor_view(case, opening, language, teacher=False):
    """Everything the counselor is allowed to know before the session starts.

    The support brief is always given: its presenting problem is the reason
    for seeking counseling, as at test time in CACTUS, and its key symptoms and
    daily life impact go into the client information. With `teacher`, the planning step also sees the
    client's unhelpful thought, thinking pattern and reframed thoughts, and
    names three techniques instead of one, as in CACTUS's data generation. Use
    `teacher` only to make training data, never for evaluation."""
    intake = case["intake_form"]
    brief = load_briefs().get(case["case_id"])
    if not brief:
        raise ValueError(f"No support brief for {case['case_id']} in {BRIEFS_FILE.name}.")
    notes = ""
    if teacher:
        notes = ("\n\nFrom the intake record (for planning only; the client has not told you "
                 "this, so do not mention it until the client brings it up in their own "
                 "words):\n"
                 f"Unhelpful thought: {intake['unhelpful_thought']}\n"
                 f"Thinking pattern: {intake['thought_pattern']}")
        reframes = load_reframes().get(str(case.get("source_index")), [])
        if reframes:
            notes += ("\nExamples of how the original thought could be reframed (PatternReframe; "
                      "written for the thought before it was adapted to this client, so use "
                      "them only as a rough direction; never say them to the client, the "
                      "client must reach a new view through your questions):\n"
                      + "\n".join(f"- {text}" for text in reframes))
    return {"AI_counselor": {"CBT": {
        "planning_notes": notes,
        "techniques_per_plan": sc.TECHNIQUES_FOR_DATA if teacher else sc.TECHNIQUES_AT_TEST,
        "client_information": (f"Name: {intake['profile_name']}\n"
                               f"Age: {intake['age']}\n"
                               f"Occupation: {intake.get('occupation_or_role', 'unknown')}\n"
                               f"Key symptoms: {brief['key_symptoms']}\n"
                               f"Daily life impact: {brief['daily_life_impact']}"),
        "reason_counseling": brief["presenting_problem"],
        "init_history_counselor": GREETINGS[language],
        "init_history_client": opening,
    }}}


def main():
    parser = argparse.ArgumentParser(description="Counselor AI <-> patient AI dialogue.")
    parser.add_argument("--case", type=int, nargs="+", default=[0],
                        help="Patient case numbers, starting from 0.")
    parser.add_argument("--max-turns", type=int, default=20)
    parser.add_argument("--language", choices=list(sc.LANG_INSTRUCTIONS), default="en",
                        help="Counselor's language. The patient profiles are in English.")
    parser.add_argument("--output-dir", default=str(sc.BASE_DIR / "sessions"))
    parser.add_argument("--teacher", action="store_true",
                        help="For making training data only: the planning step also sees "
                             "the client's unhelpful thought, thinking pattern and reframed "
                             "thoughts, and names three techniques instead of one.")
    args = parser.parse_args()

    llm = sc.llm_from_env()
    # Importing the patient AI loads patient_ai/.env if the teammate made one.
    # Otherwise it shares the counselor's server settings.
    sys.path.insert(0, str(PATIENT_DIR))
    from neutral_patient import NeutralPatient, load_patients
    for name in ("BASE_URL", "API_KEY", "MODEL"):
        os.environ.setdefault(f"QWEN_{name}", os.environ.get(f"LLM_{name}", ""))

    cases = load_patients(CASES_FILE)
    os.makedirs(args.output_dir, exist_ok=True)
    for index in args.case:
        case = cases[index]
        patient = NeutralPatient(case)  # a new patient, with its own memory, per session
        example = counselor_view(case, patient.get_opening(), args.language, args.teacher)
        counselor = sc.SADCounselorAgent(llm, example, args.language)

        cbt = example["AI_counselor"]["CBT"]
        print(f"\n===== 個案 {index}（{patient.case_id}）=====")
        print(f"諮商師：{cbt['init_history_counselor']}\n個案：{cbt['init_history_client']}")
        session = sc.run_session(example, counselor, PatientBridge(patient), args.max_turns)
        if session["status"] == "safety_stop":
            print(f"\n諮商師：{session['history'][-1]['message']}")

        session.update(case_id=patient.case_id, language=args.language, teacher_mode=args.teacher,
                       counselor_model=llm.model, patient_model=patient.model,
                       patient_case=case)
        path = os.path.join(args.output_dir,
                            f"{patient.case_id}_{datetime.now():%Y%m%d_%H%M%S}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(session, f, ensure_ascii=False, indent=2)
        print(f"\n結束狀態：{session['status']}｜"
              f"{'、'.join(session['cbt_techniques'] or [])}")
        if session["error"]:
            print(f"錯誤：{session['error']}")
        print(f"已儲存：{path}")


if __name__ == "__main__":
    sys.exit(main())
