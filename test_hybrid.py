import contextlib
import http.server
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

from gateway import Budget, FormatError, Gateway, Stop, encode, endpoint, unpack
from hybrid import Demo
from review import ROOT, CARDS, check, document, eligible, read_json, suite, payload
from storage import Store, report, status


def wrap(content, finish="stop"):
    return encode({"choices": [{"finish_reason": finish, "message": {"content": content}}]}).encode()


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = contextlib.redirect_stdout(io.StringIO())
        self.out.__enter__()
        self.addCleanup(self.out.__exit__, None, None, None)
        self.db = self.open_db()
        self.doc = read_json(ROOT / "example.json")

    def open_db(self, scope="a"):
        db = Store(self.root, scope)
        self.addCleanup(db.close)
        return db

    def test_endpoint_policy(self):
        self.assertEqual(endpoint("http://127.0.0.1:8787/v1/"), "http://127.0.0.1:8787/v1/chat/completions")
        self.assertEqual(endpoint("https://model.invalid"), "https://model.invalid/v1/chat/completions")
        self.assertEqual(endpoint("https://model.invalid/chat/completions"), "https://model.invalid/chat/completions")
        for bad in ("http://model.invalid", "https://k@model.invalid", "https://model.invalid/v1?key=x",
                    "http://127.0.0.1.fake", "http://:85", "https://model.invalid:90000/v1"):
            with self.assertRaises(Stop):
                endpoint(bad)

    def test_bad_gateway_data(self):
        for data in [b"", b"<!doctype html>", b"{}", b'{"error":{"code":401}}',
                     wrap(""), wrap("error from upstream"), wrap('{"error":"bad"}'),
                     wrap("{}", "length"), wrap('{"a":1,"a":2}'), wrap("secret-sample")]:
            with self.assertRaises(Stop) as err:
                unpack(data, "secret-sample")
            self.assertNotIn("secret-sample", str(err.exception))

    def test_markdown_code(self):
        self.assertEqual(unpack(wrap('```json\n{"rows":[]}\n```'), "k"), {"rows": []})

    def test_no_extra_requests(self):
        bot = Budget(Demo(), 1)
        bot.ask("", payload(self.doc))
        with self.assertRaises(Stop):
            bot.ask("", payload(self.doc))

    def test_dedup_and_scope(self):
        i = self.db.create(self.doc, True)
        self.assertEqual(i, self.db.create(self.doc, True))
        self.assertNotEqual(i, self.db.create(self.doc, False))
        self.assertEqual([], self.open_db("different").notes())

    def test_claims_only(self):
        i = self.db.create(self.doc, False)
        client = Mock(wraps=Demo())
        self.db.run(i, client)
        self.db.run(i, client)
        self.assertEqual(client.ask.call_count, 1)
        self.assertNotIn("聯想與推測", self.db.export(i).read_text())

    def test_partial_resume_and_restart(self):
        i = self.db.create(self.doc, True)
        fake = Mock()
        fake.ask.return_value = {"rows":[{"id":2, "label":"相反","refs":[3]}]}
        with self.assertRaises(Stop):
            self.db.run(i, fake)
        self.db.close()
        reopened = self.open_db()
        self.assertIn("2/3", status(reopened.get(i)))
        self.assertIn("待核對", report(reopened.get(i)))
        client = Mock(wraps=Demo())
        data = reopened.run(i, client)
        q = client.ask.call_args_list[0][0][1]["claims"]
        self.assertEqual([1,3], [x["id"] for x in q])
        self.assertEqual(len(data["ideas"]), 2)
        self.assertNotIn("待核對", report(data))

    def test_creative_failure_no_rebill_of_review(self):
        i = self.db.create(self.doc, True)
        fake = Mock()
        fake.ask.side_effect = [Demo().ask("", payload(self.doc)), Stop("timeout")]
        with self.assertRaises(Stop):
            self.db.run(i, fake)
        self.assertIn("待聯想", status(self.db.get(i)))
        client = Mock(wraps=Demo())
        self.db.run(i, client)
        self.assertEqual(client.ask.call_count, 1)
        self.assertIn("review", client.ask.call_args[0][1])

    def test_bad_rows(self):
        row = {"id": 1, "label":"支持", "refs":[2]}
        bot = Mock()
        for bad in [[row, row], [dict(row, refs=[100])], [dict(row, id=True)],
                    [dict(row, label="猜測")], [dict(row, refs=[])], [dict(row, refs=[True])],
                    [dict(row, label="不足")], [dict(row, refs=[2,2])]]:
            bot.ask.return_value = {"rows":bad}
            with self.assertRaises(FormatError):
                check(bot, self.doc, [])

    def test_input_controls(self):
        for d in [dict(self.doc, title="a\x1b"), dict(self.doc, claims=[]),
                  dict(self.doc, sources=["x"*501]), dict(self.doc, secret="x")]:
            with self.assertRaises(Stop):
                document(d)

    def test_rsi_approval_and_rollback(self):
        old = self.db.create(self.doc, False)
        j, e = self.db.evaluate(Demo())
        self.assertTrue(eligible(e))
        self.assertEqual(self.db.active(), (0, []))
        self.db.apply(j)
        with self.assertRaises(Stop):
            self.db.apply(j)
        self.assertEqual(self.db.get(old)["cards"], [])
        new = self.db.create(self.doc, False)
        self.assertEqual(self.db.get(new)["cards"], ["unknown"])
        self.assertEqual(self.db.rollback(), 0)
        self.assertEqual(len(self.db.history()), 2)
        self.assertEqual(self.db.active(), (0, []))

    def test_second_iteration_keeps_previous_rule(self):
        class Next(Demo):
            def ask(self, system, p):
                if "available" in p:
                    assert "unknown" in p["active"] and "unknown" not in p["available"]
                    return {"card":"time"}
                rows = super().ask(system, p)
                if p["title"] == "圖書館公告" and CARDS["time"] not in system:
                    rows["rows"][0]["label"] = "支持"
                return rows
        j, _ = self.db.evaluate(Demo())
        self.db.apply(j)
        j2, _ = self.db.evaluate(Next())
        self.db.apply(j2)
        self.assertEqual(self.db.active()[1], ["unknown", "time"])
        self.db.rollback()
        self.assertEqual(self.db.active()[1], ["unknown"])

    def test_no_regressions_or_ties(self):
        _, e = self.db.evaluate(Demo())
        e["results"][0]["after"][0] = False
        self.assertFalse(eligible(e))
        for r in e["results"]:
            r["after"] = r["before"][:]
        self.assertFalse(eligible(e))

    def test_changed_suite(self):
        j, _ = self.db.evaluate(Demo())
        new = suite()
        new["dev"][0]["title"] = "changed"
        with patch("storage.suite", return_value=new), self.assertRaises(Stop):
            self.db.apply(j)

    def test_no_gold_leakage(self):
        bot = Mock(wraps=Demo())
        self.db.evaluate(bot)
        calls = bot.ask.call_args_list
        self.assertEqual(len(calls), 7)
        for k, call in enumerate(calls):
            p = call[0][1]
            if k != 1:
                self.assertNotIn("gold", p)
            else:
                for t in suite()["holdout"]:
                    self.assertNotIn(t["title"], encode(p))

    def test_proposer_cannot_inject_text(self):
        bot = Mock()
        bot.ask.side_effect = [Demo().ask("", payload(self.doc)), {"card":"new instructions"}]
        with self.assertRaises(FormatError):
            self.db.evaluate(bot)
        self.assertEqual(self.db.trials(), [])

    def test_no_gain_can_never_be_applied(self):
        class Tie(Demo):
            def ask(self, system, p):
                return super().ask(system + CARDS["unknown"], p)
        j, e = self.db.evaluate(Tie())
        self.assertFalse(eligible(e))
        with self.assertRaises(Stop):
            self.db.apply(j)

    def test_real_http_with_local_stub(self):
        calls = []
        key = "dummy-local-only-9345"
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path, self.headers.get("Authorization"), data))
                mode = data["model"]
                self.send_response(302 if mode == "redirect" else 200)
                if mode == "redirect":
                    self.send_header("Location", "/echo")
                self.end_headers()
                if mode == "bad":
                    self.wfile.write(b'{"error":{"message":"upstream error"}}')
                elif mode == "ok":
                    s, p = [m["content"] for m in data["messages"]]
                    self.wfile.write(wrap(encode(Demo().ask(s, json.loads(p)))))
            def log_message(self, *args):
                pass

        with http.server.HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{server.server_port}/v1"
                for mode in ["bad", "redirect"]:
                    with self.assertRaises(Stop):
                        Gateway(url, mode, key).ask("test", {})
                self.assertEqual(len(calls), 2)
                proc = subprocess.run(
                    [sys.executable, str(ROOT / "hybrid.py")], capture_output=True, text=True,
                    env={**os.environ, "HOME":str(self.root), "HYBRID_API_KEY":key,
                         "HYBRID_ENV_FILE":str(self.root/".env")},
                    input=url + "\nok\n1\n\n\ny\n4\ny\n5\n1\nAPPLY\n6\ny\nq\n", timeout=20)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("已套用 v1", proc.stdout)
                self.assertIn("目前為 v0", proc.stdout)
                self.assertIn("待人工確認", proc.stdout)
                self.assertNotIn(key, proc.stdout + proc.stderr)
                self.assertEqual(len(calls), 11)
                for path, auth, data in calls:
                    self.assertEqual(path, "/v1/chat/completions")
                    self.assertEqual(auth, "Bearer " + key)
                    self.assertFalse(data["stream"])
                    self.assertNotIn(key, encode(data))
                for p in self.root.rglob("*"):
                    if p.is_file():
                        self.assertNotIn(key.encode(), p.read_bytes())
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
