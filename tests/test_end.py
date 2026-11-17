"""Tests how sessions end, with stub models. No network, no .env needed.

Run from the project folder:  python tests/test_end.py
"""
import json
import pathlib
import sys

P = str(pathlib.Path(__file__).resolve().parent.parent)
sys.path.insert(0, P)
sys.dont_write_bytecode = True
import sad_counselor as sc

PLAN = ("Seasonal assessment:\nx\n\nCBT techniques:\n{}\n\nCounseling plan:\n"
        "1. [Psychoeducation] a\n2. [Behavioral Activation] b\n3. [Cognitive Restructuring] c")
PLAN_ONE = PLAN.format("Decatastrophizing")
PLAN_THREE = PLAN.format("Decatastrophizing, Reality Testing, Behavior Experiment")
EXAMPLE = json.load(open(P + "/examples/sad_client_example.json", encoding="utf-8"))[0]
fails, count = [], [0]


def check(name, cond, detail=""):
    count[0] += 1
    if not cond:
        print("FAIL", name, detail)
        fails.append(name)


class StubLLM:
    model = "stub"

    def __init__(self, replies):
        self.replies, self.stages = list(replies), []

    def generate(self, prompt):
        if "Respond in exactly this format" in prompt:
            return PLAN_ONE
        self.stages.append(prompt.split("# Session stage\n")[1].split("\n")[0])
        return self.replies.pop(0) if self.replies else "Counselor: 最近一天怎麼過。"


class StubClient:
    def __init__(self, replies=()):
        self.replies, self.seen = list(replies), []

    def generate(self, history):
        self.seen.append(history[-1]["message"])
        return self.replies.pop(0) if self.replies else "還好。"


def run(counselor_replies, client_replies=(), max_turns=20):
    llm, client = StubLLM(counselor_replies), StubClient(client_replies)
    session = sc.run_session(EXAMPLE, sc.SADCounselorAgent(llm, EXAMPLE), client, max_turns)
    return session, llm, client


def counselor_turns(session):
    return sum(m["role"] == "counselor" for m in session["history"]) - 1


M = sc.MIN_TURNS_BEFORE_CLOSE  # the first turn in which the counselor may close
normal = ["Counselor: 問題"] * (M + 1)
# 1. Counselor closes two turns after the minimum.
s, llm, client = run(normal + ["Counselor: 今天就到這裡，再見。[/END]"], ["好"] * (M + 1) + ["謝謝，再見。"])
check("closes after the minimum", s["status"] == "completed" and counselor_turns(s) == M + 2,
      (s["status"], counselor_turns(s)))
check("token removed from history", all("[/END]" not in m["message"] for m in s["history"]))
check("token never shown to client", all("[/END]" not in m for m in client.seen))
check("client gets last word", s["history"][-1] == {"role": "client", "message": "謝謝，再見。"}, s["history"][-1])
check("closing text kept", s["history"][-2]["message"] == "今天就到這裡，再見。", s["history"][-2])
check("no rule before the minimum turn", all("[/END]" not in st for st in llm.stages[:M - 1]), llm.stages[:M - 1])
check("rule from the minimum turn", all("[/END]" in st for st in llm.stages[M - 1:]), llm.stages[M - 1:])
check("turn number in stage", f"turn {M} of at most 20" in llm.stages[M - 1], llm.stages[M - 1])
check("rule forbids question", "no question" in llm.stages[M - 1], llm.stages[M - 1])
check("minimum turn is 12", M == 12, M)

# 2. Too-early token is ignored and stripped.
s, llm, client = run(["Counselor: 再見。[/END]"], max_turns=M - 2)
check("early token ignored", s["status"] == "max_turns" and counselor_turns(s) == M - 2, (s["status"], counselor_turns(s)))
check("early token stripped", s["history"][2]["message"] == "再見。", s["history"][2])

# 3. Exactly at the minimum turn.
s, _, _ = run(["Counselor: 問題"] * (M - 1) + ["Counselor: 再見。 [/END]"])
check("closes at the minimum turn", s["status"] == "completed" and counselor_turns(s) == M, (s["status"], counselor_turns(s)))
s, _, _ = run(["Counselor: 問題"] * (M - 2) + ["Counselor: 再見。 [/END]"], max_turns=M)
check("one turn before the minimum does not close", s["status"] == "max_turns" and counselor_turns(s) == M,
      (s["status"], counselor_turns(s)))

# 4. Crisis in the client's goodbye still gets the safety message.
s, _, _ = run(normal + ["Counselor: 再見。[/END]"], ["好"] * (M + 1) + ["其實我不想活了"])
check("crisis beats close", s["status"] == "safety_stop" and "1925" in s["history"][-1]["message"], s["status"])

# 5. A reply that is only the token is retried.
s, llm, _ = run(["Counselor: 問題"] * M + ["Counselor: [/END]", "Counselor: 再見。[/END]"])
check("bare token retried", s["status"] == "completed" and s["history"][-2]["message"] == "再見。", (s["status"], s["history"][-2]))

# 6. Client-side [/END] still works; near-end and final stages unchanged.
s, _, _ = run([], ["好", "再見 [/END]"])
check("client end still works", s["status"] == "completed" and counselor_turns(s) == 2, (s["status"], counselor_turns(s)))
s, llm, _ = run([], max_turns=20)
check("max_turns still works", s["status"] == "max_turns" and counselor_turns(s) == 20)
check("near end has rule", "near its end" in llm.stages[17] and "[/END]" in llm.stages[17], llm.stages[17])
check("final turn has no rule", "final turn" in llm.stages[19] and "[/END]" not in llm.stages[19], llm.stages[19])
s, llm, _ = run([], max_turns=5)
check("short session never offers close", all("[/END]" not in st for st in llm.stages), llm.stages)

# 7. A token on a reply that asks a question is ignored; the session goes on.
for mark in ("?", "？"):
    s, _, _ = run(normal + [f"Counselor: 這週願意試試看嗎{mark}[/END]", "Counselor: 今天到這裡，再見。[/END]"])
    check(f"question close ignored {mark}", s["status"] == "completed" and counselor_turns(s) == M + 3,
          (s["status"], counselor_turns(s)))
    check(f"question kept, token stripped {mark}", s["history"][-4]["message"] == f"這週願意試試看嗎{mark}",
          s["history"][-4])
s, _, _ = run(normal + ["Counselor: 要試試看嗎？[/END]"], max_turns=M + 2)
check("question close then max_turns", s["status"] == "max_turns" and counselor_turns(s) == M + 2,
      (s["status"], counselor_turns(s)))

print(f"{count[0] - len(fails)}/{count[0]} passed")
sys.exit(1 if fails else 0)
