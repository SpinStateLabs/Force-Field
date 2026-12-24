#!/usr/bin/env python3
"""Stand-in for a model: an OpenAI chat-completions server on 127.0.0.1 that replays a script of tool calls, then says
"done". A conversation whose prompt holds SUB:<json call> (a subagent's) gets that one call instead.
Usage: fake_model.py PORT SCRIPT.json LOG.jsonl"""
import json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
port, script, log = int(sys.argv[1]), json.load(open(sys.argv[2])), sys.argv[3]
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def do_GET(self):
        b = json.dumps({"object": "list", "data": [{"id": "fake", "object": "model"}]}).encode()
        self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["content-length"])))
        msgs = req.get("messages", [])
        results = [m for m in msgs if m.get("role") == "tool"]
        tools = [t["function"]["name"] for t in req.get("tools", []) if "function" in t]
        with open(log, "a") as f:
            f.write(json.dumps({"tools": tools, "results": [m.get("content") for m in results]}) + "\n")
        n = len(results)
        steps = script
        for m in msgs:
            c = m.get("content")
            text = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
            if m.get("role") == "user" and "SUB:" in text:
                steps = [json.JSONDecoder().raw_decode(text.split("SUB:", 1)[1])[0]]
        base = {"id": "c%d" % n, "created": int(time.time()), "model": req.get("model", "fake")}
        call = steps[n] if tools and n < len(steps) else None
        if call:
            msg = {"role": "assistant", "content": None, "tool_calls": [{"index": 0, "id": "call_%d" % n, "type": "function", "function": {"name": call["name"], "arguments": json.dumps(call["args"])}}]}; fin = "tool_calls"
        else:
            msg = {"role": "assistant", "content": "done"}; fin = "stop"
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        if req.get("stream"):
            self.send_response(200); self.send_header("content-type", "text/event-stream"); self.send_header("connection", "close"); self.end_headers()
            for ch in ({"index": 0, "delta": msg, "finish_reason": None}, {"index": 0, "delta": {}, "finish_reason": fin}):
                self.wfile.write(("data: " + json.dumps({**base, "object": "chat.completion.chunk", "choices": [ch], "usage": usage if ch["finish_reason"] else None}) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n"); self.wfile.flush(); self.close_connection = True
        else:
            b = json.dumps({**base, "object": "chat.completion", "choices": [{"index": 0, "message": msg, "finish_reason": fin}], "usage": usage}).encode()
            self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)
ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
