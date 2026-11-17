"""Tests what the counselor sees at test time and in teacher mode. No network.

Run from the project folder:  python tests/test_teacher.py
"""
import json
import pathlib
import sys

P = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(P))
sys.dont_write_bytecode = True
import run_dialogue as rd
import sad_counselor as sc

PLAN = ("Seasonal assessment:\nx\n\nCBT techniques:\n{}\n\nCounseling plan:\n"
        "1. [Psychoeducation] a\n2. [Behavioral Activation] b\n3. [Cognitive Restructuring] c")
PLAN_ONE = PLAN.format("Decatastrophizing")
PLAN_THREE = PLAN.format("Decatastrophizing, Reality Testing, Behavior Experiment")
case = json.loads(open(rd.CASES_FILE, encoding="utf-8").readline())
intake = case["intake_form"]
fails = []


def check(name, cond):
    if not cond:
        print("FAIL", name)
        fails.append(name)


class StubLLM:
    model = "stub"

    def __init__(self):
        self.prompts = []

    def generate(self, prompt):
        self.prompts.append(prompt)
        if "Counseling plan:\n<" not in prompt:
            return "Counselor: Tell me more."
        return PLAN_THREE if "exactly three technique names" in prompt else PLAN_ONE


def prompts_for(teacher):
    llm = StubLLM()
    example = rd.counselor_view(case, "Hello.", "en", teacher)
    counselor = sc.SADCounselorAgent(llm, example, "en")
    cbt = example["AI_counselor"]["CBT"]
    history = [{"role": "counselor", "message": cbt["init_history_counselor"]},
               {"role": "client", "message": cbt["init_history_client"]}]
    counselor.set_plan(history)
    counselor.generate(history)
    assert len(llm.prompts) == 2 and "Counseling plan:\n<" in llm.prompts[0]
    return llm.prompts[0], llm.prompts[1], counselor.plan["CBT techniques"]


# At test time: the reason for counseling is shown, the thought and pattern are not.
plan_prompt, reply_prompt, techniques = prompts_for(False)
check("default: plan shows presenting_concern", intake["presenting_concern"] in plan_prompt)
check("default: reply shows presenting_concern", intake["presenting_concern"] in reply_prompt)
for field in ("unhelpful_thought", "thought_pattern"):
    check(f"default: plan hides {field}", intake[field] not in plan_prompt)
    check(f"default: reply hides {field}", intake[field] not in reply_prompt)
check("default: plan asks for one technique", "exactly one technique name" in plan_prompt)
check("default: plan has one technique", techniques == ["Decatastrophizing"])
check("default: no unfilled placeholder", "{technique" not in plan_prompt)
brief = rd.load_briefs()[case["case_id"]]
check("briefs file covers all 20 cases", len(rd.load_briefs()) == 20)
for column in ("presenting_problem", "key_symptoms", "daily_life_impact"):
    check(f"default: plan shows brief {column}", brief[column] in plan_prompt)
    check(f"default: reply shows brief {column}", brief[column] in reply_prompt)
for item in intake["additional_private_context"]:
    check("default: private context stays hidden",
          str(item) not in plan_prompt and str(item) not in reply_prompt)
for field in ("personal_background", "winter_context", "seasonal_recurrence", "duration_or_onset"):
    check(f"default: {field} stays hidden", str(intake[field]) not in plan_prompt)
try:
    rd.counselor_view({**case, "case_id": "SAD_XXXX"}, "Hello.", "en")
    check("a case without a brief is refused", False)
except ValueError:
    pass

# Teacher mode: planning also sees the thought, the pattern and the reframes.
plan_prompt, reply_prompt, techniques = prompts_for(True)
for field in ("unhelpful_thought", "thought_pattern", "presenting_concern"):
    check(f"teacher: plan shows {field}", intake[field] in plan_prompt)
for field in ("unhelpful_thought", "thought_pattern"):
    check(f"teacher: reply prompt has no raw {field}", intake[field] not in reply_prompt)
check("teacher: plan asks for three techniques", "exactly three technique names" in plan_prompt)
check("teacher: plan has three techniques", len(techniques) == 3)
check("a plan with the wrong number of techniques is rejected",
      sc.SADCounselorAgent.validate_plan(sc.SADCounselorAgent.parse_plan(PLAN_THREE), 1) is None
      and sc.SADCounselorAgent.validate_plan(sc.SADCounselorAgent.parse_plan(PLAN_ONE), 3) is None)
reframes = rd.load_reframes()
check("reframes file covers all 20 cases", len(reframes) == 20)
for text in reframes[str(case["source_index"])]:
    check("teacher: plan shows reframe", text in plan_prompt)
    check("teacher: reply prompt has no raw reframe", text not in reply_prompt)
    check("default: plan hides reframe", text not in prompts_for(False)[0])
for item in intake["additional_private_context"]:
    check("teacher: private context stays hidden", str(item) not in plan_prompt)

print("all passed" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
