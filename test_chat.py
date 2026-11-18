import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from local_chat import Conversation, ask


class ChatTest(unittest.TestCase):
    def test_multiturn_and_failed_request(self):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                self.send_response(404 if len(requests) == 3 else 200)
                self.end_headers()
                self.wfile.write(b'{"done":true,"message":{"content":"Friday"}}')
            def log_message(self, *args):
                pass
        with HTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever)
            worker.start()
            try:
                history = Conversation()
                for prompt in ("When?", "Repeat"):
                    self.assertEqual(ask(history, prompt, port=server.server_port), "Friday")
                self.assertEqual(requests[1][0], "/api/chat")
                self.assertEqual([m["content"] for m in requests[1][1]["messages"]], ["When?", "Friday", "Repeat"])
                with self.assertRaises(RuntimeError):
                    ask(history, "Failed", port=server.server_port)
                self.assertEqual(len(history.messages), 4)
                self.assertEqual(Conversation().messages, [])
            finally:
                server.shutdown()
                worker.join()
