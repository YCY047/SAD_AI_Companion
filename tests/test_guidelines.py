"""Tests the guideline check (it only counts; it never changes a reply). No network.

Run from the project folder:  python tests/test_guidelines.py
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode = True
import sad_counselor as sc

fails = []


def check(name, cond):
    if not cond:
        print("FAIL", name)
        fails.append(name)


def history(*replies):
    turns = [{"role": "counselor", "message": "Hi. What would you like to talk about?"}]
    for reply in replies:
        turns += [{"role": "client", "message": "ok"}, {"role": "counselor", "message": reply}]
    return turns


result = sc.check_guidelines(history(
    "That sounds tiring. What do your evenings look like?",                # 1: fine
    "When did it start? And how do you sleep?",                            # 2: two questions
    "I see. That is hard. It makes sense. You are doing a lot. What helps?",  # 3: five sentences
    "Let's try some decatastrophizing here.",                              # 4: names a technique
    "這聽起來很累。你晚上通常怎麼過？週末呢？",                              # 5: two questions (Chinese)
    "This part is called behavioural activation.",                         # 6: names a component
    "That all-or-nothing standard makes it hard.",                         # 7: names a thinking pattern
    "這聽起來有點災難化了。",                                               # 8: names a pattern (Chinese)
    "The label of failure seems to be the barrier, and you should rest.",  # 9: ordinary words, no pattern
))
check("greeting is not counted", result["counselor_turns"] == 9)
check("named distortion turns", result["named_distortion_turns"] == [7, 8])
check("multi-question turns", result["multi_question_turns"] == [2, 5])
check("long turns", result["long_turns"] == [3])
check("named technique turns", result["named_technique_turns"] == [4, 6])

stopped = sc.check_guidelines(history("One? Two?", "fixed safety message? yes?"), "safety_stop")
check("safety message is not counted", stopped["counselor_turns"] == 1
      and stopped["multi_question_turns"] == [1])
check("empty dialogue", sc.check_guidelines(history())["counselor_turns"] == 0)

print("all passed" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)
