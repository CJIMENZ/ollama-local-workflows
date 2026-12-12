import json
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from local_chat import Conversation, ask


NATIVE = b'{"done":true,"message":{"content":"Friday"}}'
NATIVE_FIRST = b'{"done":false,"message":{"content":"Fri"}}\n'
NATIVE_LAST = b'{"done":true,"done_reason":"stop","message":{"content":"day"}}\n'
SSE = (
    b': keep-alive\r\n\r\n'
    b'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
    b'data: {"choices":[{"delta":{"content":"Caf"}}]}\n\n'
    b'data: {"choices":[{"delta":{"content":"\xc3\xa9"}}]}\n\n'
    b'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
    b'data: [DONE]\n\n'
)


class ChatTest(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.body = NATIVE
        self.status = 200
        self.gate = None

        class Handler(BaseHTTPRequestHandler):
            def do_POST(handler):
                body = handler.rfile.read(int(handler.headers["Content-Length"]))
                self.requests.append((handler.path, json.loads(body)))
                handler.send_response(self.status)
                handler.end_headers()
                if self.gate is not None:
                    handler.wfile.write(NATIVE_FIRST)
                    if not self.gate.wait(timeout=2):
                        return
                handler.wfile.write(self.body)

            def log_message(handler, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, args=(0.01,))
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(worker.join)
        self.addCleanup(server.shutdown)
        self.port = server.server_port
        self.history = Conversation()

    def test_multiturn_and_failed_request(self):
        for prompt in ("When?", "Repeat"):
            self.assertEqual(ask(self.history, prompt, port=self.port), "Friday")
        path, request = self.requests[1]
        self.assertEqual(path, "/api/chat")
        self.assertFalse(request["stream"])
        self.assertEqual([m["content"] for m in request["messages"]], ["When?", "Friday", "Repeat"])
        self.status = 404
        with self.assertRaisesRegex(RuntimeError, "404"):
            ask(self.history, "Failed", port=self.port)
        self.assertEqual(len(self.history.messages), 4)
        self.assertEqual(Conversation().messages, [])

    def test_openai_local_completion(self):
        self.body = b'{"choices":[{"message":{"content":"Friday"},"finish_reason":"stop"}]}'
        self.assertEqual(ask(self.history, "When?", port=self.port, api="openai"), "Friday")
        self.assertEqual(self.requests[0][0], "/v1/chat/completions")
        self.assertFalse(self.requests[0][1]["stream"])

    def test_streaming_text_and_history(self):
        for api, body, expected in [
            ("ollama", NATIVE_FIRST + NATIVE_LAST, ["Fri", "day"]),
            ("openai", SSE, ["Caf", "é"]),
        ]:
            with self.subTest(api=api):
                self.body = body
                chunks = []
                history = Conversation()
                reply = ask(history, "Hello", port=self.port, api=api, on_chunk=chunks.append)
                self.assertEqual(chunks, expected)
                self.assertEqual(reply, "".join(expected))
                self.assertEqual([m["content"] for m in history.messages], ["Hello", reply])
                self.assertTrue(self.requests[-1][1]["stream"])

    def test_first_fragment_arrives_before_completion(self):
        self.body = NATIVE_LAST
        self.gate = threading.Event()

        def receive(text):
            self.assertFalse(self.history.messages)
            if text == "Fri":
                self.gate.set()

        self.assertEqual(ask(self.history, "When?", port=self.port, on_chunk=receive), "Friday")

    def test_failed_stream_preserves_previous_turn(self):
        self.history.complete_turn("When?", "Friday")
        for api, body in [
            ("ollama", NATIVE_FIRST),
            ("ollama", NATIVE_FIRST + b'{"error":"server error"}'),
            ("ollama", NATIVE_FIRST + b'{"message":null,"done":true}'),
            ("ollama", NATIVE_LAST.replace(b"stop", b"length")),
            ("openai", SSE.split(b"data: [DONE]")[0]),
            ("openai", SSE.replace(b'"stop"', b'null')),
            ("openai", b'data: {"choices":[]}\n\n'),
        ]:
            with self.subTest(api=api, body=body):
                self.body = body
                with self.assertRaises((ValueError, RuntimeError)):
                    ask(self.history, "Repeat", port=self.port, api=api, on_chunk=lambda text: None)
                self.assertEqual([m["content"] for m in self.history.messages], ["When?", "Friday"])

    def test_callback_failure_discards_turn(self):
        def cancel(text):
            raise RuntimeError("cancelled")

        self.body = NATIVE_FIRST + NATIVE_LAST
        with self.assertRaisesRegex(RuntimeError, "cancelled"):
            ask(self.history, "When?", port=self.port, on_chunk=cancel)
        self.assertFalse(self.history.messages)

    def test_invalid_options_fail_before_post(self):
        for options in ({"api": "remote"}, {"timeout": 0}, {"timeout": float("nan")},
                        {"model": "example:cloud"}, {"model": "example:8b-cloud"}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                ask(self.history, "Hello", port=self.port, **options)
        self.assertFalse(self.requests)

    @patch("local_chat.MAX_RESPONSE_BYTES", len(NATIVE_FIRST))
    def test_size_limit(self):
        self.body = NATIVE_FIRST + NATIVE_LAST
        for callback in (None, lambda text: None):
            with self.assertRaisesRegex(ValueError, "size limit"):
                ask(self.history, "Hello", port=self.port, on_chunk=callback)
            self.assertFalse(self.history.messages)

    def test_streaming_cli(self):
        self.body = SSE
        run = subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(__file__).with_name("local_chat.py")), "--model", "fixture", "--stream",
             "--api", "openai", "--port", str(self.port), "Hello"],
            capture_output=True, timeout=10, check=True,
        )
        self.assertEqual(run.stdout.decode().splitlines(), ["Café"])
        path, request = self.requests[0]
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(request["model"], "fixture")
        self.assertTrue(request["stream"])
