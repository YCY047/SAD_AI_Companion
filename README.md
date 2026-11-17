# SAD-CBT Counselor AI (early version)

This project adds knowledge about seasonal affective disorder (SAD) to the CBT counseling process of CACTUS. **This version uses prompts only; no model is trained.** It can be connected directly to your Qwen model. When you later train on dialogues with the patient AI, this version is the baseline to compare against.

## Files

```
sad_cbt_counselor/
├── sad_counselor.py              Counselor AI: makes a plan, then talks turn by turn
├── run_dialogue.py               Mediator: lets the counselor AI and the patient AI talk
├── score_session.py              Scoring AI: rates a dialogue on 6 CTRS items
├── run_pipeline.py               One command for a whole round: dialogues → scoring → summary
├── patient_ai/                   The teammate's patient AI
├── knowledge/sad_knowledge.md    SAD knowledge (facts; later the source for RAG)
├── prompts/sad_cbt_planning.txt  Planning prompt (corresponds to CACTUS Figure 13)
├── prompts/sad_counselor.txt     Response prompt (corresponds to CACTUS Figure 14)
├── prompts/ctrs_scoring.txt      Scoring prompt
├── prompts/ctrs_criteria.json    The 6 scoring items and the description of each score
├── examples/sad_client_example.json  One example SAD client (CACTUS data format)
├── reference/patternreframe_original_20.csv  PatternReframe rows of the 20 cases (with reframed thoughts)
├── reference/support_briefs_20.csv  What the counselor may see of each case (presenting problem, key symptoms, daily life impact)
├── tests/test_end.py             Tests for how sessions end (stub models, no network)
├── backups/                      Copies of files made before changes
├── sessions/                     Saved dialogues
└── scores/                       Scoring results
```

## Comparison with CACTUS

| | CACTUS | This version |
|---|---|---|
| Process | Plan first, then talk turn by turn | Same |
| Techniques | 12 CBT techniques; the counselor names 1 at inference (3 when the dataset was made) | The same 12 techniques with the same rule: 1 at test time, 3 with `--teacher` when making training data. Every plan also covers the three CBT-SAD components in order (psychoeducation, behavioral activation, cognitive restructuring), following Melton et al. (2025) |
| Before planning | Chooses a technique directly | First does a "seasonal assessment": seasonal pattern, winter symptoms, warning signs |
| Knowledge | None | `sad_knowledge.md` is placed in both prompts |
| Dialogue rules | Do not name techniques; do not impose positivity | Same, plus: one question per turn; psychoeducation uses ask-tell-ask |
| Safety boundaries | None | No diagnosis; no light-therapy or medication prescriptions; when the client mentions self-harm, the program detects it by keyword, stops the plan and sends a fixed help message |
| Data format | `evaluation.json` | Same fields, so the patient AI can share them |

## How to run

1. Install the package: `pip install openai`
2. Serve the model with any tool that supports the OpenAI API format, for example:
   - vLLM: `vllm serve <path to your Qwen model>`; the URL is `http://localhost:8000/v1`
   - Ollama: the URL is `http://localhost:11434/v1`
3. Run:

```bash
# Show only the counseling plan (the quickest way to check that the SAD knowledge is used)
python sad_counselor.py --mode plan --base-url http://localhost:8000/v1

# Play the client yourself, talk to the counselor AI, and save the dialogue as JSON
python sad_counselor.py --base-url http://localhost:8000/v1 --output session.json
```

**Connection settings in `.env` (recommended):** put the server URL, API key and model name in `.env` in the project folder. Then you do not need to type `--base-url` each time:

```
LLM_BASE_URL=http://SERVER_IP:8000/v1
LLM_API_KEY=your key
LLM_MODEL=test1
```

```bash
python sad_counselor.py --output session.json
```

`--base-url`, `--api-key` and `--model` on the command line take priority over `.env`. `.env` contains the key; do not send it to anyone or upload it.

Common options:

- `--model`: model name. If omitted, the first model on the server is used
- `--language en`: respond in English. The default is Traditional Chinese
- `--disable-thinking`: turn off Qwen's thinking mode. You can also set `LLM_DISABLE_THINKING=1` in `.env` to make this the default; `--no-disable-thinking` then turns thinking on for one run. With thinking on, the lab's Qwen may return empty responses. In both cases the program removes `<think>` content
- `--max-tokens`: maximum length of each response, 1024 by default. Raise it if a thinking model's output is cut off

## Dialogue between the counselor AI and the patient AI

`patient_ai/` is the teammate's patient AI (added as is, not modified). `run_dialogue.py` is the only link between the two:

- The counselor AI sees the dialogue so far and the client's support brief (`reference/support_briefs_20.csv`): name, presenting problem (used as the reason for seeking counseling), key symptoms and daily life impact, plus age and occupation from the intake form. CACTUS's counselor also has client information and a reason for counseling at test time
- The patient AI sees only the counselor's latest message
- Neither side is told that the other is an AI, and the rest of the patient's private intake form (including the unhelpful thought and the thinking pattern) is never passed to the counselor at test time

```bash
# Case 0, at most 20 turns
python run_dialogue.py

# Several cases and a turn limit; --language zh-TW makes the counselor speak Traditional Chinese
python run_dialogue.py --case 0 3 7 --max-turns 10
```

Dialogues are saved in `sessions/`. The file name is the case ID plus the time.

**Teacher mode (for making training data only):** with `--teacher`, the planning step also sees the client's unhelpful thought and thinking pattern from the intake form, and the reframed thoughts from the original PatternReframe rows (`reference/patternreframe_original_20.csv`, matched by `source_index`), and it names three techniques instead of one. The reframes were written for the original thought, before it was adapted into a SAD case, so the prompt presents them only as a rough direction. This follows CACTUS, where the counselor that produced the dataset saw the client's thought and pattern and chose three techniques. The response prompt does not receive these fields directly; it receives the plan. The rest of the intake form stays hidden. Saved sessions are marked `"teacher_mode": true`. Do not use `--teacher` for evaluation: at test time the counselor must find the thought through the dialogue.

```bash
python run_dialogue.py --case 0 --teacher
python run_pipeline.py --round train1 --teacher
```

**How a session ends:** the patient AI has no `[/END]` mechanism, so the counselor ends the session. From turn 12, when the plan is done and the client has chosen a next step, the counselor summarizes, says goodbye and adds `[/END]` at the end of the reply. The program removes this token (the patient AI never sees it), lets the patient reply once more, and stops with `status` `completed`. If the reply with the token contains a question mark, the program ignores the token and the dialogue continues (a question is not a closing). If the counselor never ends the session, it runs until `--max-turns` and `status` is `max_turns`. The minimum number of turns is `MIN_TURNS_BEFORE_CLOSE` in `sad_counselor.py`. It is 12 (8 before 2026-11-17), so with the default limit of 20 a session has 12-20 counselor turns. CACTUS keeps only dialogues of 20-35 turns; ours are shorter to save running time (about 27 seconds per counselor turn on the lab server). This differs from CACTUS, where the client ends the session.

By default the patient AI shares the connection settings in `.env`. It needs `pip install python-dotenv`.

## Scoring AI (CTRS)

`score_session.py` follows CACTUS: an LLM judge rates saved dialogues.

- 6 items, each 0–6: general counseling skills (Understanding, Interpersonal Effectiveness, Collaboration) and CBT skills (Guided Discovery, Focus, Strategy)
- Each item is rated separately, 3 times by default; the mean is reported and the reasons are saved
- A dialogue whose 6-item average is below 5 is not kept as training data (the same threshold as the paper)
- The judge sees only the dialogue, not the counseling plan or the patient's intake form

```bash
# Score every dialogue in sessions/ (already scored ones are skipped)
python score_session.py

# Score one dialogue, one rating per item (fastest; for trial runs)
python score_session.py data/min12_check/sessions/SAD_0389_20261117_002708.json --runs 1 --output-dir data/min12_check/scores --overwrite
```

Results are saved in `scores/` under the same file name as the dialogue. Each file has the scores and reasons per item, the two group means, the overall average and `passed` (whether the dialogue is kept).

Common options:

- `--runs`: ratings per item, 3 by default
- `--threshold`: minimum average to keep a dialogue, 5.0 by default
- `--language en`: write the reasons in English. The default is Traditional Chinese
- `--disable-thinking`: the judge has thinking **on** by default (`LLM_DISABLE_THINKING` in `.env` does not affect it). This option turns it off: faster but less careful
- `--overwrite`: score again dialogues that already have a score

Notes:

- **Scoring is slow.** One dialogue needs 18 model calls by default (6 items × 3 ratings), with thinking on, so it can take tens of minutes. Try `--runs 1` first.
- **When the judge and the counselor are the same model, scores may be too high.** State this in the report and check a sample by hand.
- **Where the scoring standard comes from.** `prompts/ctrs_criteria.json` holds the question and the descriptions of scores 0, 2, 4 and 6 for each item, following the CTRS (Young & Beck, 1980), which is also what CACTUS's published scoring prompts use. `prompts/ctrs_scoring.txt` holds the judge's rules, following CACTUS: odd scores lie between two descriptions, and grading is very strict. CACTUS's prompt also says that any deficiency means 4 or lower; we removed that sentence because our judge then gave every item exactly 4 (see `PROMPT_CHANGELOG.md`). If you change either file, also change `SCORING_VERSION` in `score_session.py`; every score file records it as `scoring_version`. Scores without that field (everything before 2026-11-16) used self-written descriptions (`backups/ctrs_criteria_20261116_selfwritten.json`) and are not comparable.
- Dialogues with `status` `safety_stop` or `error` are not scored.

## One command for a whole round

`run_pipeline.py` does these in order: a dialogue for each case → scoring → summary table → collecting the dialogues that reach the threshold.

```bash
# All 20 cases, one dialogue each, with scoring; results go to data/round1/
python run_pipeline.py --round round1

# Three dialogues per case
python run_pipeline.py --round round1 --repeat 3

# Trial run: 2 cases, one rating per item
python run_pipeline.py --round test --case 0 1 --runs 1
```

`data/<round name>/` contains:

- `sessions/`, `scores/`: this round's dialogues and scores
- `summary.md`: summary table (status, number of turns, chosen techniques, guideline counts, average and whether each dialogue is kept, plus the mean of each item and how often each technique was chosen)
- `kept.jsonl`: the dialogues that reach the threshold, one per line, with the patient's private intake form removed. Training data will be converted from this file

If the run is interrupted, **run the same command again**. It counts the dialogues already saved for each case and continues from there; finished dialogues and existing scores are not redone. Do not run two of these for the same round at the same time: each would run its own dialogue for every case. After changing a prompt or the model, use a new round name so that results from different versions are not mixed.

`tests/fake_llm_server.py` is a fake model server for testing. With it you can try the whole pipeline without connecting to the lab.

## For the teammate in charge of the patient AI

`run_session(example, counselor, client_agent)` lets the counselor AI talk to any patient AI. The patient AI only needs to be a class with a `generate(history)` method that returns the patient's next utterance. To end the session, include `[/END]` in the response; this follows the CACTUS rule. The format of `history` is `[{"role": "counselor" | "client", "message": "..."}]`.

The `status` returned by `run_session` says how the session ended. Both `completed` and `max_turns` sessions are scored:

| status | Meaning |
|---|---|
| `completed` | The counselor closed the session with `[/END]`, or the patient AI ended it with `[/END]` |
| `max_turns` | The turn limit was reached and neither side ended the session |
| `safety_stop` | Crisis wording was detected; the fixed help message was sent and the session stopped |
| `error` | The model could not produce a usable plan or response after retries; the cause is in the `error` field |

## When making changes

- **Knowledge goes in `sad_knowledge.md`; method goes in the prompts.** To add a fact, edit the knowledge file. To change how counseling is done, edit the prompts. Do not mix the two.
- **Keep the knowledge file short.** It is placed in the prompt on every turn; if it is too long, the model tends to ignore the dialogue. With RAG later, only the passages relevant to the current turn will be included.
- **Every piece of knowledge needs a source.** When you add content, cite the source after it.
- **The technique list exists in two places.** When you change the techniques or components in `prompts/sad_cbt_planning.txt`, also change `CBT_TECHNIQUES` and `CBT_COMPONENTS` in `sad_counselor.py`. Otherwise the plan is judged invalid. A plan must name exactly 1 technique from the list (3 with `--teacher`) and mention all three components in its steps; saved sessions record the techniques in `cbt_techniques`. Sessions saved before this change have `cbt_component` and `cbt_technique` instead. Those older results (the first `sessions/` and `scores/`, `data/train1/`, `data/teacher_test/`) were moved out of the project on 2026-11-17, to `Downloads/sad_cbt_old_results/`; `data/` now holds only runs of the current design.
- **Guideline check (records only).** Every saved session has a `guideline_check` field, and `summary.md` totals it: counselor replies with more than one question, with more than 3 sentences, that name a technique or component, or that name a thinking pattern such as "all-or-nothing" (guidelines 1 and 3 of `prompts/sad_counselor.txt`). It never changes or blocks a reply. Sentences are counted by end punctuation, so the count is approximate, and closing replies (summary plus goodbye) often exceed 3 sentences. The other guidelines cannot be checked by code. Test: `python tests/test_guidelines.py`.
- **Crisis detection is only a basic safeguard.** `CRISIS_PATTERN` is keyword matching: figurative phrases such as 「累得想死」 ("so tired I could die") also trigger it, and indirect wording may be missed. A full guardrail is needed before real people use the system.

## Suggested first tests

1. Run `--mode plan` on several different cases and check that the plan has steps for all three components and that the three chosen techniques are reasonable and differ between cases.
2. Play the client yourself and test three situations:
   - Ordinary winter low mood
   - Refusing behavioral activation: "It's so cold outside, I don't want to go out"
   - Mentioning thoughts of self-harm: check that the counselor stops the plan and gives the help lines
3. Check that responses have not become too long, do not ask several questions at once, and do not lecture.

## License

The structure of `prompts/` is based on CACTUS (GPL-2.0, github.com/coding-groot/cactus). If you publish this project's code, include the CACTUS license notice.
