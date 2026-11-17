"""SAD-CBT counselor agent (prompt-based, no training).

Follows the CACTUS counselor pipeline (coding-groot/cactus, src/inference.py):
  1. After the client's first utterance, the planning prompt picks a CBT
     technique (three when making training data) and writes a counseling plan
     that covers the three CBT-SAD components (psychoeducation, behavioral
     activation, cognitive restructuring).
  2. Every counselor turn is generated from: SAD knowledge + client info +
     reason for counseling + plan + dialogue history.

Differences from CACTUS:
  - SAD knowledge sheet injected into both prompts (later: replace with RAG).
  - A seasonal assessment comes before the choice of techniques, and every
    plan must have steps for all three CBT-SAD components. The technique list
    is CACTUS's 12. As in CACTUS, the plan names one technique at test time
    and three when training data is made.
  - Safety boundaries and Taiwan crisis lines in the counselor prompt, plus a
    keyword check in code that stops the session with a fixed safety message.

Works with any OpenAI-compatible server (vLLM, SGLang, Ollama, LM Studio...).
Input files use the same schema as CACTUS's evaluation.json, so a patient AI
written against CACTUS can be plugged in through `run_session`.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

from openai import OpenAI, OpenAIError

BASE_DIR = Path(__file__).resolve().parent
LANG_INSTRUCTIONS = {
    "zh-TW": "Respond in Traditional Chinese as used in Taiwan (繁體中文).",
    "en": "Respond in English.",
}

# The 12 CBT techniques of CACTUS (Table 7). Must match the list in
# prompts/sad_cbt_planning.txt.
CBT_TECHNIQUES = [
    "Efficiency Evaluation", "Pie Chart Technique", "Alternative Perspective",
    "Decatastrophizing", "Pros and Cons Analysis", "Evidence-Based Questioning",
    "Reality Testing", "Continuum Technique", "Changing Rules to Wishes",
    "Behavior Experiment", "Problem-Solving Skills Training", "Systematic Exposure",
]
# How many techniques a plan names, as in CACTUS: one at test time, three when
# training data is made. An example sets it with "techniques_per_plan".
TECHNIQUES_AT_TEST = 1
TECHNIQUES_FOR_DATA = 3
TECHNIQUE_WORDING = {
    1: {"technique_goal": "the most appropriate CBT technique",
        "technique_rule": "Choose the one technique from the list that best fits this client.",
        "technique_format": "exactly one technique name from the list above, with no explanation",
        "technique_use": "Use the chosen technique in at least one step."},
    3: {"technique_goal": "the three most appropriate CBT techniques",
        "technique_rule": ("Choose the three techniques from the list that best fit this client, "
                           "the most suitable one first."),
        "technique_format": ("exactly three technique names from the list above, most suitable "
                             "first, separated by commas, with no explanation"),
        "technique_use": "Use each chosen technique in at least one step."},
}
# The three CBT-SAD components. Every counseling plan must mention all of them;
# the patterns also accept the British spelling.
CBT_COMPONENTS = {
    "Psychoeducation": r"psycho-?education",
    "Behavioral Activation": r"behaviou?ral\s+activation",
    "Cognitive Restructuring": r"cognitive\s+restructuring",
}
PLAN_SECTION_ALIASES = {
    "Seasonal assessment": ["Seasonal assessment", "季節性評估", "季節評估"],
    "CBT techniques": ["CBT techniques", "CBT technique", "CBT 技巧", "CBT技巧"],
    "Counseling plan": ["Counseling plan", "諮商計畫", "諮商計劃"],
}
GENERATION_ATTEMPTS = 3
# The counselor may close the session itself by ending a reply with END_TOKEN,
# but only from this counselor turn onwards, so sessions are not cut short.
END_TOKEN = "[/END]"
MIN_TURNS_BEFORE_CLOSE = 12

COUNSELOR_LABELS = r"Counselor|Therapist|諮商師|諮詢師|治療師|心理師"
CLIENT_LABELS = r"Client|Patient|個案|案主|來談者|病人|使用者"
COUNSELOR_PREFIX = re.compile(rf"^[ \t]*\**(?:{COUNSELOR_LABELS})\**[ \t]*[:：][ \t]*\**[ \t]*",
                              re.IGNORECASE | re.MULTILINE)
NEXT_SPEAKER = re.compile(
    rf"(?:\n|(?<=[。！？.!?]))\s*\**(?:{COUNSELOR_LABELS}|{CLIENT_LABELS})\**\s*[:：]",
    re.IGNORECASE)

# Deliberately broad: a false alarm costs less than a missed crisis.
CRISIS_PATTERN = re.compile(
    r"自殺|自殘|自傷|輕生|尋死|割腕|跳樓|燒炭|想死|去死|不想活|活不下去|不如死|死了算了"
    r"|傷害自己|結束生命|結束自己|了結自己|活著沒有?意義"
    r"|想消失|不如消失|消失算了|不想存在"
    r"|suicid|kill(?:ing)? myself|end(?:ing)? my life|self[- ]harm|hurt(?:ing)? myself"
    r"|want(?:s)? to die|don['’]?t want to (?:live|be alive)|better off dead"
    r"|no reason to live|wish i (?:was|were) dead|want(?:s)? to disappear"
    r"|not (?:be|being) (?:here|around) anymore",
    re.IGNORECASE)
CRISIS_RESPONSES = {
    "zh-TW": ("聽到你這麼說，我很擔心你，你的安全現在最重要。我是 AI，沒辦法在現實中陪著你，"
              "請現在就聯絡能幫助你的人：安心專線 1925 或生命線 1995，都是 24 小時服務。"
              "如果你有立即的危險，請撥 119 或 110，也請讓身邊信任的人現在陪著你。"),
    "en": ("I'm really concerned about what you just said, and your safety matters most "
           "right now. I'm an AI and can't be with you in person, so please reach out to "
           "someone who can help now. In Taiwan, call the 24-hour lines 1925 or 1995, or "
           "119 or 110 if you are in immediate danger. Elsewhere, contact your local "
           "emergency number or crisis line. Please also ask someone you trust to stay "
           "with you."),
}


def load_env_file():
    """Read LLM_BASE_URL / LLM_API_KEY / LLM_MODEL from the .env file next to
    this script, so the server address and key stay out of the code."""
    path = BASE_DIR / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.strip().partition("=")
        if separator and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def thinking_disabled_in_env():
    return os.environ.get("LLM_DISABLE_THINKING", "").strip().lower() in ("1", "true", "yes")


def llm_from_env(**kwargs):
    """Build the LLM from the .env settings, for scripts without CLI flags."""
    load_env_file()
    kwargs.setdefault("disable_thinking", thinking_disabled_in_env())
    return LLM(os.environ.get("LLM_BASE_URL") or "http://localhost:8000/v1",
               os.environ.get("LLM_API_KEY") or "EMPTY",
               os.environ.get("LLM_MODEL") or None, **kwargs)


def load_text(relative_path):
    return (BASE_DIR / relative_path).read_text(encoding="utf-8")


def format_history(history):
    return "\n".join(f"{m['role'].capitalize()}: {m['message']}" for m in history)


def strip_thinking(text):
    """Remove Qwen-style thinking: closed blocks, a dangling </think>, and an
    unclosed <think> left behind when the output was cut off."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)
    if "</think>" in text:
        text = text.split("</think>")[-1]
    return text.split("<think>")[0].strip()


def detect_crisis(text):
    return bool(CRISIS_PATTERN.search(text))


def clean_counselor_output(text):
    """Return only the first counselor utterance, without its speaker label."""
    prefix = COUNSELOR_PREFIX.search(text)
    if prefix:
        text = text[prefix.end():]
    text = NEXT_SPEAKER.split(text, maxsplit=1)[0]
    text = text.strip()
    # Remove quotation marks only when they wrap the whole utterance, so a
    # reply that opens by quoting the client keeps its opening mark.
    closer = {'"': '"', "“": "”", "「": "」"}.get(text[:1])
    if closer and len(text) > 1 and text.endswith(closer) and closer not in text[1:-1]:
        text = text[1:-1].strip()
    return text


def find_techniques(text):
    """The technique names written in `text`, in the order they appear. Case,
    hyphens and spacing are ignored, so "evidence based questioning" matches."""
    def squash(value):
        return re.sub(r"[\s\-‐-―]+", " ", value).casefold()

    text = squash(text)
    found = sorted((text.find(squash(name)), name) for name in CBT_TECHNIQUES
                   if squash(name) in text)
    return [name for _, name in found]


MAX_SENTENCES_PER_TURN = 3
MAX_QUESTIONS_PER_TURN = 1
SENTENCE_END = re.compile(r"(?<=[.!?])\s+|(?<=[。！？])|\n+")
# Names of thinking patterns: the ten PatternReframe patterns used by the patient
# cases, plus a few common ones. The counselor must not say these to the client.
DISTORTION_LABELS = re.compile(
    r"all[- ]or[- ]nothing|black[- ]and[- ]white|polari[sz]ed thinking|(?<!de)catastrophi[sz]"
    r"|discounting the positive|jumping to conclusions|fortune[- ]tell|mind[- ]read"
    r"|\blabell?ing\b|mislabell?ing|mental filter|overgenerali[sz]|personali[sz]ation"
    r"|should statements?|emotional reasoning|cognitive distortion|thinking (?:error|trap)"
    r"|非黑即白|全有全無|災難化|以偏概全|過度類化|讀心術|個人化|貼標籤|應該句|認知扭曲",
    re.IGNORECASE)


def check_guidelines(history, status=None):
    """Count how often the counselor's replies break the guidelines that can be
    checked mechanically (prompts/sad_counselor.txt, guidelines 1 and 3). This
    only records; it never changes or blocks a reply.

    The opening greeting and the fixed safety message are not generated by the
    model, so they are left out. Turn numbers start at 1 for the first
    generated reply. Sentences are counted by end punctuation, so the count is
    approximate (an abbreviation such as "e.g." adds one)."""
    replies = [m["message"] for m in history if m["role"] == "counselor"][1:]
    if status == "safety_stop":
        replies = replies[:-1]
    result = {"counselor_turns": len(replies), "multi_question_turns": [],
              "long_turns": [], "named_technique_turns": [], "named_distortion_turns": []}
    for turn, text in enumerate(replies, 1):
        sentences = [part for part in SENTENCE_END.split(text) if re.search(r"\w", part)]
        named = find_techniques(text) + [name for name, pattern in CBT_COMPONENTS.items()
                                         if re.search(pattern, text, re.IGNORECASE)]
        if len(re.findall(r"[?？]", text)) > MAX_QUESTIONS_PER_TURN:
            result["multi_question_turns"].append(turn)
        if len(sentences) > MAX_SENTENCES_PER_TURN:
            result["long_turns"].append(turn)
        if named:
            result["named_technique_turns"].append(turn)
        if DISTORTION_LABELS.search(text):
            result["named_distortion_turns"].append(turn)
    return result


class LLM:
    def __init__(self, base_url, api_key, model=None, temperature=0.7,
                 max_tokens=1024, disable_thinking=False):
        self.client = OpenAI(base_url=base_url, api_key=api_key)
        self.model = model or self.client.models.list().data[0].id
        self.temperature = temperature
        self.max_tokens = max_tokens
        # Qwen3 hybrid-thinking models served by vLLM/SGLang accept this switch.
        self.extra_body = ({"chat_template_kwargs": {"enable_thinking": False}}
                           if disable_thinking else None)

    def generate(self, prompt):
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            extra_body=self.extra_body,
        )
        return strip_thinking(response.choices[0].message.content or "")


class SADCounselorAgent:
    """Same interface as CACTUS's CactusCounselorAgent: set_plan(), generate()."""

    PLAN_SECTIONS = ["Seasonal assessment", "CBT techniques", "Counseling plan"]

    def __init__(self, llm, example, language="zh-TW"):
        self.llm = llm
        cbt = example["AI_counselor"]["CBT"]
        self.client_information = cbt["client_information"]
        self.reason_counseling = cbt["reason_counseling"]
        # Extra facts for the planning step only (teacher mode in run_dialogue.py).
        self.planning_notes = cbt.get("planning_notes", "")
        self.techniques_per_plan = cbt.get("techniques_per_plan", TECHNIQUES_AT_TEST)
        self.knowledge = load_text("knowledge/sad_knowledge.md")
        self.planning_template = load_text("prompts/sad_cbt_planning.txt")
        self.counselor_template = load_text("prompts/sad_counselor.txt")
        self.language = language
        self.language_instruction = LANG_INSTRUCTIONS[language]
        self.max_turns = 20
        self.plan = {}
        self.raw_plan = None

    def set_plan(self, history):
        prompt = self.planning_template.format(
            **TECHNIQUE_WORDING[self.techniques_per_plan],
            language_instruction=self.language_instruction,
            knowledge=self.knowledge,
            client_information=self.client_information,
            reason_counseling=self.reason_counseling + self.planning_notes,
            history=format_history(history),
        )
        for _ in range(GENERATION_ATTEMPTS):
            self.raw_plan = self.llm.generate(prompt)
            plan = self.validate_plan(self.parse_plan(self.raw_plan), self.techniques_per_plan)
            if plan:
                self.plan = plan
                return self.plan
        raise ValueError("Planning output did not follow the format:\n" + self.raw_plan)

    @staticmethod
    def parse_plan(text):
        canonical = {alias.casefold(): name for name, aliases
                     in PLAN_SECTION_ALIASES.items() for alias in aliases}
        names = "|".join(re.escape(alias) for aliases in PLAN_SECTION_ALIASES.values()
                         for alias in aliases)
        # Accepts "Name:", "**Name:**", "**Name**:", "## Name:" and "Name：" as headers.
        parts = re.split(rf"^[\s#*]*({names})\s*\**\s*[:：]\s*\**[ \t]*",
                         text, flags=re.MULTILINE | re.IGNORECASE)
        # parts = [preamble, name1, body1, name2, body2, ...]
        return {canonical[parts[i].casefold()]: parts[i + 1].strip()
                for i in range(1, len(parts) - 1, 2)}

    @classmethod
    def validate_plan(cls, plan, count=TECHNIQUES_AT_TEST):
        """Return the plan with its techniques as a list of canonical names (most
        suitable first), or None if it is unusable: a section is missing, there
        is not exactly `count` techniques, or the plan skips a component."""
        if not all(plan.get(section) for section in cls.PLAN_SECTIONS):
            return None
        techniques = find_techniques(plan["CBT techniques"])
        if len(techniques) != count:
            return None
        if not all(re.search(pattern, plan["Counseling plan"], re.IGNORECASE)
                   for pattern in CBT_COMPONENTS.values()):
            return None
        return {**plan, "CBT techniques": techniques}

    def plan_text(self):
        plan = {**self.plan, "CBT techniques": ", ".join(self.plan.get("CBT techniques", []))}
        return "\n".join(f"{k}: {plan[k]}" for k in self.PLAN_SECTIONS if plan.get(k))

    def safety_response(self):
        return CRISIS_RESPONSES[self.language]

    def session_stage(self, history):
        # The opening greeting is not a generated turn, so this count is the
        # number of the turn about to be generated.
        turn = sum(m["role"] == "counselor" for m in history)
        remaining = self.max_turns - turn
        if remaining <= 0:
            return ("This is your final turn. Close the session now: briefly summarize what "
                    "the client noticed, restate the next step only if the client proposed "
                    "or agreed to one, and say goodbye. If no step was agreed, do not invent "
                    "or assign one. Ask no new question.")
        if remaining <= 2:
            return ("The session is near its end. Start wrapping up: summarize what the "
                    "client noticed, then ask the client what one small step they would be "
                    "willing to try. You may offer two or three options, but the choice is "
                    "the client's; do not decide the activity, day or time for them. If the "
                    "client voices a doubt "
                    "about the step, explore the doubt. Open no new topic."
                    + self.closing_rule(turn))
        return (f"This is counselor turn {turn} of at most {self.max_turns}. Continue the plan."
                + self.closing_rule(turn))

    @staticmethod
    def closing_rule(turn):
        if turn < MIN_TURNS_BEFORE_CLOSE:
            return ""
        return (" If the plan's steps are done and the client has chosen a next step and has "
                "no open doubt about it, close the session in this turn instead: briefly "
                "summarize what the client noticed, restate the client's step, say goodbye, "
                f"and put {END_TOKEN} at the very end of your reply. A closing reply must "
                f"contain a goodbye and no question; never put {END_TOKEN} on any other "
                "reply. If the client's last message still shows doubt or reluctance, do "
                "not close; explore it first. Close only once; if "
                "the dialogue shows you have already said goodbye, do not reopen the session.")

    def generate(self, history):
        prompt = self.counselor_template.format(
            language_instruction=self.language_instruction,
            knowledge=self.knowledge,
            client_information=self.client_information,
            reason_counseling=self.reason_counseling,
            cbt_plan=self.plan_text(),
            session_stage=self.session_stage(history),
            history=format_history(history),
        )
        for _ in range(GENERATION_ATTEMPTS):
            response = clean_counselor_output(self.llm.generate(prompt))
            if response.replace(END_TOKEN, "").strip():
                return response
        raise ValueError("Counselor produced no usable response.")


def run_session(example, counselor, client_agent, max_turns=20):
    """Counselor <-> client loop. `client_agent.generate(history)` must return
    the client's next utterance; include '[/END]' to finish (CACTUS rule). The
    counselor can also finish: after MIN_TURNS_BEFORE_CLOSE turns it may end a
    closing reply with '[/END]'; the client answers once more and the loop stops.

    The result's `status` says how the session ended: "completed" (either side
    ended it), "max_turns", "safety_stop" (crisis wording; fixed safety message
    sent) or "error" (see `error`)."""
    cbt = example["AI_counselor"]["CBT"]
    history = [
        {"role": "counselor", "message": cbt["init_history_counselor"]},
        {"role": "client", "message": cbt["init_history_client"]},
    ]
    counselor.max_turns = max_turns
    status, error = "max_turns", None

    def stop_for_safety():
        history.append({"role": "counselor", "message": counselor.safety_response()})
        return "safety_stop"

    try:
        if detect_crisis(cbt["init_history_client"]):
            status = stop_for_safety()
        else:
            counselor.set_plan(history)
            for turn in range(1, max_turns + 1):
                counselor_message = counselor.generate(history)
                # An early [/END] from the counselor is removed and ignored.
                # So is one on a reply that asks a question: that is not a closing.
                closed = (END_TOKEN in counselor_message and turn >= MIN_TURNS_BEFORE_CLOSE
                          and not re.search(r"[?？]", counselor_message))
                history.append({"role": "counselor",
                                "message": counselor_message.replace(END_TOKEN, "").strip()})
                client_message = client_agent.generate(history).replace("Client:", "").strip()
                ended = closed or END_TOKEN in client_message
                client_message = client_message.replace(END_TOKEN, "").strip()
                if client_message or not ended:  # a bare [/END] adds no empty turn
                    history.append({"role": "client", "message": client_message})
                # Checked before `ended` so a crisis in a goodbye still gets a reply.
                if detect_crisis(client_message):
                    status = stop_for_safety()
                    break
                if ended:
                    status = "completed"
                    break
    except (ValueError, OpenAIError) as exc:  # keep the partial dialogue
        status, error = "error", f"{type(exc).__name__}: {exc}"
    return {
        "status": status,
        "error": error,
        "example": example,
        "seasonal_assessment": counselor.plan.get("Seasonal assessment"),
        "cbt_techniques": counselor.plan.get("CBT techniques"),
        "cbt_plan": counselor.plan.get("Counseling plan"),
        "guideline_check": check_guidelines(history, status),
        "history": history,
    }


class HumanClient:
    """Lets a person play the client in the terminal (for quick manual tests)."""

    def generate(self, history):
        print(f"\n諮商師：{history[-1]['message']}")
        try:
            text = input("你（個案，輸入 /end 結束）：").strip()
        except EOFError:
            return "[/END]"
        return text.replace("/end", "[/END]")


def main():
    load_env_file()
    parser = argparse.ArgumentParser(description="SAD-CBT counselor (prompt-based).")
    parser.add_argument("--client-file", default=str(BASE_DIR / "examples/sad_client_example.json"))
    parser.add_argument("--index", type=int, default=0, help="Which client in the file.")
    parser.add_argument("--mode", choices=["chat", "plan"], default="chat",
                        help="chat: you play the client; plan: only print the plan.")
    parser.add_argument("--base-url",
                        default=os.environ.get("LLM_BASE_URL") or "http://localhost:8000/v1",
                        help="Default: LLM_BASE_URL in .env.")
    parser.add_argument("--api-key", default=os.environ.get("LLM_API_KEY") or "EMPTY",
                        help="Default: LLM_API_KEY in .env.")
    parser.add_argument("--model", default=os.environ.get("LLM_MODEL") or None,
                        help="Default: LLM_MODEL in .env, else the first model on the server.")
    parser.add_argument("--language", choices=list(LANG_INSTRUCTIONS), default="zh-TW")
    parser.add_argument("--temperature", type=float, default=0.7)
    parser.add_argument("--max-turns", type=int, default=20)
    parser.add_argument("--max-tokens", type=int, default=1024,
                        help="Raise this if a thinking model gets cut off.")
    parser.add_argument("--disable-thinking", action=argparse.BooleanOptionalAction,
                        default=thinking_disabled_in_env(),
                        help="For Qwen hybrid-thinking models. Default: LLM_DISABLE_THINKING "
                             "in .env. Use --no-disable-thinking to turn thinking back on.")
    parser.add_argument("--output", default=None, help="Save the session as JSON.")
    args = parser.parse_args()

    example = json.loads(Path(args.client_file).read_text(encoding="utf-8"))[args.index]
    llm = LLM(args.base_url, args.api_key, args.model, args.temperature,
              max_tokens=args.max_tokens, disable_thinking=args.disable_thinking)
    counselor = SADCounselorAgent(llm, example, args.language)

    if args.mode == "plan":
        cbt = example["AI_counselor"]["CBT"]
        counselor.set_plan([
            {"role": "counselor", "message": cbt["init_history_counselor"]},
            {"role": "client", "message": cbt["init_history_client"]},
        ])
        print(counselor.plan_text())
        return

    cbt = example["AI_counselor"]["CBT"]
    print(f"諮商師：{cbt['init_history_counselor']}\n個案：{cbt['init_history_client']}")
    print("（正在擬定諮商計畫…）")
    session = run_session(example, counselor, HumanClient(), args.max_turns)
    if session["status"] == "safety_stop":
        print(f"\n諮商師：{session['history'][-1]['message']}")
    if session["status"] == "error":
        print(f"\n對話因錯誤中止：{session['error']}")
    print("\n--- 諮商計畫 ---\n" + counselor.plan_text())
    if args.output:
        Path(args.output).write_text(json.dumps(session, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
        print(f"\n已儲存：{args.output}")


if __name__ == "__main__":
    sys.exit(main())
