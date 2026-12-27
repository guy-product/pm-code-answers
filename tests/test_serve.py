import http.client
import json
import socket
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

import serve


class RequestTest(unittest.TestCase):
    def setUp(self):
        self.asked = []
        for name, fake in (("ask", lambda repo, q, ref: self.asked.append(q) or {"question": q}),
                           ("resolve_sha", lambda *a: "abc"), ("list_answers", lambda *a: [])):
            p = mock.patch.object(serve, name, fake)
            p.start()
            self.addCleanup(p.stop)
        self.server = serve.Server(("127.0.0.1", 0), serve.make_handler(Path("repo"), "HEAD"))
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def call(self, method, path, host, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        body = body or (json.dumps({"question": "q?"}) if method == "POST" else None)
        c.request(method, path, body, {"Host": host, **{k.replace("_", "-"): v for k, v in headers.items()}})
        status = c.getresponse().status
        c.close()
        return status

    def test_the_page_itself_works(self):
        for host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}"):
            self.assertEqual(self.call("GET", "/", host), 200)
            self.assertEqual(self.call("GET", "/api/answers", host), 200)
            self.assertEqual(self.call("POST", "/api/ask", host, Origin=f"http://{host}",
                                       Content_Type="application/json"), 200)
        self.assertEqual(len(self.asked), 2)

    def test_a_body_that_is_no_json_object_is_a_bad_request(self):
        for body in ("[]", '"x"', "5", "not json"):
            self.assertEqual(self.call("POST", "/api/ask", f"127.0.0.1:{self.port}", body, Content_Type="application/json"), 400)

    def test_other_websites_are_refused(self):
        host = f"127.0.0.1:{self.port}"
        self.assertEqual(self.call("GET", "/api/answers", "evil.example"), 403)
        self.assertEqual(self.call("GET", "/", f"evil.example:{self.port}"), 403)
        self.assertEqual(self.call("POST", "/api/ask", "evil.example", Content_Type="application/json"), 403)
        self.assertEqual(self.call("POST", "/api/ask", host, Origin="https://evil.example",
                                   Content_Type="application/json"), 403)
        self.assertEqual(self.call("POST", "/api/ask", host, Content_Type="text/plain"), 403)
        self.assertEqual(self.asked, [])


class PortTest(unittest.TestCase):
    def test_a_busy_port_fails(self):
        with serve.Server(("127.0.0.1", 0), None) as first:
            with self.assertRaises(OSError):
                serve.Server(first.server_address, None)

    def test_a_restart_does_not_wait_for_old_connections_off_windows(self):
        posix = types.SimpleNamespace(SOL_SOCKET=socket.SOL_SOCKET)  # no SO_EXCLUSIVEADDRUSE
        with mock.patch.object(serve, "socket", posix), serve.Server(("127.0.0.1", 0), None) as server:
            self.assertTrue(server.socket.getsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR))


if __name__ == "__main__":
    unittest.main()
