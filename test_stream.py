"""Stream endings, cancellation and time limits against a loopback-only stub."""
import errno
import http.client
import http.server
import socket
import ssl
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import gateway
import meter as gateway_meter
import web
from gateway import encode


def sse(text=None, reason=None, **extra):
    body = {"choices":[{"delta":{**({"content":text} if text else {}), **extra}, "finish_reason":reason}]}
    return ("data: "+encode(body)+"\n\n").encode()


class StreamEndings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.release = threading.Event()
        self.reached = threading.Event()
        test = self

        class Stub(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.send_header("Content-Type", test.mime)
                self.end_headers()
                try:
                    test.script(self.push)
                except OSError:
                    pass

            def push(self, data):
                self.wfile.write(data)
                self.wfile.flush()

        self.mime = "text/event-stream"
        srv = http.server.ThreadingHTTPServer(("127.0.0.1",0), Stub)
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.addCleanup(self.release.set)
        self.app = web.App(Path(tmp.name))
        self.api("configure", url=f"http://127.0.0.1:{srv.server_port}/v1", model="m", key="not-real-local-test")

    def api(self, action, **p):
        return self.app.dispatch(action, {**p, "rev":self.app.rev})

    def send(self, stream=True):
        return self.api("send", id=None, last=0, text="hi", send=True, stream=stream)

    def turn(self, sent):
        self.app.worker.join(5)
        self.assertFalse(self.app.worker.is_alive())
        return self.api("thread", id=sent["id"])["turns"][0]

    def drip(self, push, data):
        while not self.release.wait(.02):
            push(data)
            self.reached.set()

    def test_complete_answer_kept_when_usage_never_arrives(self):
        def silent(push):
            push(sse("完整回答")+sse(reason="stop"))
            self.release.wait(5)

        def pings(push):
            push(sse("完整回答")+sse(reason="stop"))
            self.drip(push, b": ping\n\n")

        for self.script in (silent, pings):
            with self.subTest(self.script.__name__), patch("gateway.USAGE_WAIT", .2):
                t = self.turn(self.send())
                self.assertEqual((t["answer"], t["problem"]), ("完整回答", None))
                self.assertEqual([(r["total"], r["ok"]) for r in t["usage"]], [(None, 1)])

    def test_late_usage_is_still_recorded(self):
        def script(push):
            push(sse("OK")+sse(reason="stop"))
            time.sleep(.1)
            push(b'data: {"choices":[],"usage":{"prompt_tokens":2,"completion_tokens":3}}\n\ndata: [DONE]\n\n')
        self.script = script
        t = self.turn(self.send())
        self.assertEqual((t["answer"], t["usage"][0]["total"]), ("OK", 5))

    def test_silence_before_stop_is_still_a_failure(self):
        def script(push):
            push(sse("只有一半"))
            self.release.wait(5)
        self.script = script
        with patch("gateway.SOCKET_WAIT", .2):
            t = self.turn(self.send())
        self.assertIsNone(t["answer"])
        self.assertIn("逾時", t["problem"])

    def test_stop_works_while_model_is_reasoning(self):
        self.script = lambda push: self.drip(push, sse(reasoning_content="思考"))
        sent = self.send()
        self.assertTrue(self.reached.wait(3))
        self.api("cancel", job=sent["job"])
        t = self.turn(sent)
        self.assertIsNone(t["answer"])
        self.assertIn("已停止接收", t["problem"])

    def test_total_limit_despite_keepalive(self):
        for self.mime, data, stream in (("text/event-stream", b": ping\n\n", True), ("application/json", b" ", False)):
            self.script = lambda push: self.drip(push, data)
            with self.subTest(self.mime), patch("gateway.REQUEST_LIMIT", .3):
                t = self.turn(self.send(stream))
                self.assertIsNone(t["answer"])
                self.assertIn("上限", t["problem"])


class ConnectionErrors(unittest.TestCase):
    def test_each_cause_has_its_own_message(self):
        def cert(code):
            exc = ssl.SSLCertVerificationError("private detail")
            exc.verify_code = code
            return exc
        cases = [(cert(18), "不受信任"), (cert(62), "不符"), (cert(64), "不符"), (cert(10), "過期"),
                 (ssl.SSLError("private detail"), "只提供 HTTP"), (socket.gaierror(), "找不到主機"),
                 (ConnectionRefusedError(), "host.example:8443 拒絕連線"), (ConnectionResetError(), "中途關閉"),
                 (http.client.RemoteDisconnected(), "中途關閉"), (http.client.BadStatusLine("x"), "不是有效的 HTTP"),
                 (OSError(errno.EHOSTUNREACH, "x"), "無法到達"), (ValueError(), "無法連線")]
        for exc, expected in cases:
            with self.subTest(expected):
                text = gateway.explain(exc, "https://host.example:8443/v1/chat/completions")
                self.assertIn(expected, text)
                self.assertNotIn("private detail", text)
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            url = f"http://127.0.0.1:{free.getsockname()[1]}/v1"
            with self.assertRaisesRegex(gateway.Stop, "拒絕連線"):
                gateway.Gateway(url, "m", "not-real").chat([])
            with self.assertRaisesRegex(gateway.Stop, "拒絕連線"):
                gateway_meter.discover(url, "m", "not-real")


if __name__ == "__main__":
    unittest.main()
