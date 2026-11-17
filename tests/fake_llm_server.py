"""A fake OpenAI-compatible server for testing without the lab model.

  python tests/fake_llm_server.py 8765
Then run the project's scripts with LLM_BASE_URL=http://127.0.0.1:8765/v1 set.
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

PLAN = ("Seasonal assessment:\nx\n\nCBT techniques:\n{}\n\nCounseling plan:\n"
        "1. [Psychoeducation] a\n2. [Behavioral Activation] b\n3. [Cognitive Restructuring] c")
PLAN_ONE = PLAN.format("Decatastrophizing")
PLAN_THREE = PLAN.format("Decatastrophizing, Reality Testing, Behavior Experiment")


def reply(prompt):
    if "Score: <whole number" in prompt:
        return "Reason: fake judge.\nScore: 5"
    if "Respond in exactly this format" in prompt:
        return PLAN_THREE if "exactly three technique names" in prompt else PLAN_ONE
    if "# Session stage" in prompt:
        stage = prompt.split("# Session stage\n")[1].split("\n")[0]
        if "[/END]" in stage or "final turn" in stage:
            return "Counselor: You chose a short walk. Take care, goodbye. [/END]"
        return "Counselor: Tell me more about your evenings."
    return "I feel tired when it gets dark early."


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        prompt = "\n".join(str(m.get("content", "")) for m in body.get("messages", []))
        data = json.dumps({
            "id": "x", "object": "chat.completion", "created": 0, "model": "fake",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": reply(prompt)}}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        data = json.dumps({"object": "list", "data": [{"id": "fake", "object": "model"}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


HTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
