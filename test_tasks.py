"""Offline, isolated checks for session contexts, the queue and durable task history."""
import http.client
import http.server
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import chat
import tasks
import web
from gateway import Stop, encode
from review import ROOT, document, read_json


class Queue(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.app = web.App(self.home)
        self.key = "test-only-credential"
        self.live()

    def api(self, method, **kwargs):
        data = self.app.dispatch(method, {"rev": self.app.rev, **kwargs})
        self.assertNotIn(self.key, encode(data))
        return data

    def live(self, model="tiny"):
        self.api("configure", url="https://example.invalid/v1", model=model, key=self.key)

    def session(self, title):
        return self.api("session_create", title=title)["id"]

    def send(self, sid, text):
        last = self.api("thread", id=sid)["last"]
        return self.api("enqueue", kind="chat", session=sid, text=text, last=last,
                        confirm=True, count=1)["id"]

    def finish(self):
        end = time.monotonic()+4
        while self.app.worker:
            worker = self.app.worker
            worker.join(3)
            self.assertFalse(worker.is_alive())
            if self.app.worker is worker:
                break
            self.assertLess(time.monotonic(), end)
        self.assertEqual(self.app.unfinished(), [])

    def test_sessions_are_persistent_even_before_first_message(self):
        i = self.session("第一組")
        j = self.session("第二組")
        self.api("session_rename", id=i, title="甲")
        self.app = web.App(self.home)
        self.assertEqual({c["title"] for c in self.api("state")["sessions"]}, {"甲", "第二組"})
        self.assertEqual(self.api("thread", id=i)["last"], 0)
        self.api("remove_thread", id=j, last=0, confirm=True)
        self.live("other")
        self.assertFalse(self.api("state")["sessions"])
        with self.assertRaises(Stop):
            self.api("session_rename", id=i, title="改名")
        with self.assertRaises(Stop):
            self.api("draft", kind="chat", text="錯誤工作區", session=i)

    def test_dispatch_same_and_different_sessions_in_fifo_order(self):
        a, b = self.session("A"), self.session("B")
        hold, started = threading.Event(), threading.Event()
        contexts = []

        def model(messages, **kwargs):
            texts = [m["content"] for m in messages]
            contexts.append(texts)
            if len(contexts) == 1:
                started.set()
                hold.wait(3)
            return "結果"+texts[-1]

        with patch("web.Gateway.chat", side_effect=model):
            first = self.send(a, "a1")
            self.assertTrue(started.wait(2))
            try:
                second = self.send(b, "b1")
                last = self.send(a, "a2")
                self.assertEqual(len(contexts), 1)
                s = self.api("state")
                self.assertEqual(s["job"]["id"], first)
                self.assertEqual(sum(j["state"] == "queued" for j in s["tasks"]), 2)
                self.assertTrue(all(x["pending"] for x in self.api("thread", id=a)["turns"]))
                with self.assertRaises(Stop):
                    self.live("different")
                with self.assertRaises(Stop):
                    self.api("remove_thread", id=b, last=self.api("thread", id=b)["last"], confirm=True)
                self.assertTrue(self.session("C"))
            finally:
                hold.set()
            self.finish()
        self.assertEqual(contexts, [["a1"], ["b1"], ["a1", "結果a1", "a2"]])
        for uid in (first, second, last):
            self.assertEqual(self.api("task", job=uid)["state"], "done")
        self.assertEqual(self.api("task", job=last)["used"], 1)

    def test_pause_cancel_and_skip_failed_context(self):
        a = self.session("A")
        self.api("pause", paused=True)
        with patch("web.Gateway.chat", side_effect=[Stop("暫時中斷"), "ok"]) as fn:
            dropped = self.send(a, "取消")
            fail = self.send(a, "失敗")
            correct = self.send(a, "下一筆")
            self.api("cancel", job=dropped)
            self.assertEqual(self.api("task", job=dropped)["state"], "cancelled")
            fn.assert_not_called()
            with self.assertRaises(Stop):
                self.api("switch", demo=True)
            self.api("pause", paused=False)
            self.finish()
            self.assertEqual(fn.call_count, 2)
            self.assertEqual(fn.call_args.args[0], [dict(role="user", content="下一筆")])
        self.assertEqual(self.api("task", job=fail)["state"], "error")
        self.assertEqual(self.api("task", job=correct)["answer"], "ok")

    def test_restart_does_not_resend_or_lose_drafts(self):
        self.api("pause", paused=True)
        i = self.session("主題")
        a = self.send(i, "尚未執行")
        b = self.api("draft", kind="chat", session=i, text="草稿", title="未發送")["id"]
        with patch("web.Gateway.chat") as fn:
            self.app = web.App(self.home)
            self.assertFalse(self.api("state")["hasKey"])
            self.live()
            self.assertEqual(self.api("task", job=a)["state"], "interrupted")
            self.assertIsNotNone(self.api("thread", id=i)["turns"][0]["problem"])
            self.assertEqual(self.api("task", job=b)["text"], "草稿")
            self.assertEqual(self.api("task", job=b)["state"], "draft")
            fn.assert_not_called()
        self.api("discard", job=b)
        with self.assertRaises(Stop):
            self.api("task", job=b)

    def test_draft_dispatch_is_atomic_and_protected_from_a_double_click(self):
        row = self.api("draft", kind="chat", sessionName="研究", title="問題", text="初稿")
        i = row["session"]
        payload = dict(kind="chat", session=i, last=0, count=1, text="內容", confirm=True,
                       fromDraft=row["id"])
        self.assertEqual(self.api("thread", id=i)["turns"], [])
        with self.assertRaises(Stop):
            self.api("enqueue", **dict(payload, last=1))
        self.assertEqual(self.api("task", job=row["id"])["text"], "初稿")
        with patch("web.Gateway.chat", return_value="答") as fn:
            uid = self.api("enqueue", **payload)["id"]
            self.finish()
            with self.assertRaises(Stop):
                self.api("enqueue", **dict(payload, last=self.api("thread", id=i)["last"]))
            fn.assert_called_once()
        self.assertEqual(self.api("task", job=uid)["answer"], "答")
        self.live("unrelated")
        with self.assertRaises(Stop):
            self.api("task", job=uid)
        self.live()
        self.api("remove_thread", id=i, last=self.api("thread", id=i)["last"], confirm=True)
        self.assertFalse(self.api("state")["tasks"])

    def test_reject_invalid_and_sensitive_fields(self):
        for value in ("", "  ", "a"*101, "a\nb", self.key, None, 42):
            with self.assertRaises(Stop):
                self.session(value)
        payload = dict(kind="chat", sessionName="甲", title="正常", last=0, text="你好",
                       count=1, confirm=True)
        for fields in (dict(kind="other"), dict(last=True), dict(text=self.key), dict(title=self.key),
                       dict(sessionName=self.key), dict(count=True), dict(confirm=False), dict(session=100)):
            with self.assertRaises(Stop):
                self.api("enqueue", **{**payload, **fields})
        self.assertEqual(self.api("state")["sessions"], [])
        self.assertEqual(self.api("state")["tasks"], [])
        for f in self.home.rglob("*"):
            if f.is_file():
                self.assertNotIn(self.key.encode(), f.read_bytes())

    def test_demo_note_resume_and_rsi_and_no_reseeding(self):
        self.api("switch", demo=True)
        state = self.api("state")
        self.assertEqual(len(state["sessions"]), 3)
        self.assertEqual(len(state["tasks"]), 5)
        self.api("pause", paused=True)
        for t in state["tasks"]:
            if t["state"] == "draft":
                args = dict(kind=t["kind"], session=t["session"], count=t["total"],
                            id=t["note"], confirm=True, fromDraft=t["id"])
                self.api("enqueue", **args)
                with self.assertRaises(Stop):
                    self.api("enqueue", **dict(args, fromDraft=None))
        self.api("pause", paused=False)
        self.finish()
        self.app = web.App(self.home)
        self.api("switch", demo=True)
        rows = self.api("state")["tasks"]
        self.assertEqual(len(rows), 5)
        for t in rows:
            self.assertEqual(t["state"], "done")
            d = self.api("task", job=t["id"])
            if t["kind"] == "run":
                self.assertEqual(len(d["rows"]), len(d["claims"]))
            else:
                self.assertEqual(len(d["scores"]), 3)
        self.assertEqual(self.api("state")["version"], 0)

    def test_pause_while_running_and_continue_later(self):
        sid = self.session("A")
        started, proceed = threading.Event(), threading.Event()
        def model(*args, **kwargs):
            started.set()
            proceed.wait(3)
            return "已收到"
        with patch("web.Gateway.chat", side_effect=model) as fn:
            first = self.send(sid, "執行中")
            self.assertTrue(started.wait(2))
            try:
                second = self.send(sid, "稍後")
                self.api("pause", paused=True)
            finally:
                proceed.set()
            self.app.worker.join(3)
            self.assertEqual(self.api("task", job=first)["state"], "done")
            self.assertEqual(self.api("task", job=second)["state"], "queued")
            self.assertEqual(fn.call_count, 1)
            self.api("pause", paused=False)
            self.finish()
            self.assertEqual(fn.call_count, 2)

    def test_same_note_drafts_do_not_remain_after_execution(self):
        i = self.api("create", doc=self.api("state")["example"], creative=False)["id"]
        sid = self.session("核對")
        self.api("draft", kind="run", id=i, session=sid)
        with self.assertRaises(Stop):
            self.api("draft", kind="run", id=i, session=sid)
        with patch("web.Gateway", return_value=web.Demo()):
            self.api("run", id=i, count=1, confirm=True)
            self.finish()
        self.assertEqual(len(self.api("state")["tasks"]), 1)
        t = self.api("state")["tasks"][0]
        self.assertEqual(t["session"], sid)
        self.assertEqual(t["state"], "done")
        self.api("remove_thread", id=sid, last=0, confirm=True)
        detail = self.api("task", job=t["id"])
        self.assertIsNone(detail["session"])
        self.assertEqual(len(detail["rows"]), 3)

    def test_real_http_queue_detail_and_token_accounting(self):
        calls = []

        class Stub(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append(body["messages"])
                self.send_response(200)
                self.end_headers()
                self.wfile.write(encode({"choices":[{"message":{"content":"收到"}}],
                                        "usage":{"total_tokens":36}}).encode())

            def log_message(self, *args):
                pass

        with http.server.HTTPServer(("127.0.0.1", 0), Stub) as gateway, web.server(self.home, 0) as ui:
            for srv in (gateway, ui):
                threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.app = ui.app

            def call(action, **payload):
                con = http.client.HTTPConnection("127.0.0.1", ui.server_port, timeout=4)
                con.request("POST", "/api/"+action, encode(dict(rev=ui.app.rev, **payload)).encode(),
                            {"Content-Type":"application/json", "Origin":"http://"+ui.host,
                             "X-Notes-Token":ui.app.token})
                r = con.getresponse()
                data = json.loads(r.read())
                con.close()
                self.assertEqual(r.status, 200, data)
                self.assertNotIn(self.key, encode(data))
                return data
            try:
                call("configure", url="http://127.0.0.1:"+str(gateway.server_port), model="mock", key=self.key)
                call("pause", paused=True)
                first = call("enqueue", kind="chat", sessionName="測試", text="第一項", last=0, confirm=True, count=1)
                sid = first["session"]
                call("send", text="第二項", id=sid, last=call("thread", id=sid)["last"],
                     send=True, queue=True, stream=False)
                self.assertFalse(calls)
                call("pause", paused=False)
                self.finish()
                self.assertEqual(len(calls), 2)
                self.assertEqual(calls[1][1]["content"], "收到")
                detail = call("task", job=first["id"])
                self.assertEqual(detail["usage"][0]["total"], 36)
                self.assertEqual(detail["answer"], "收到")
                self.assertNotIn("partial", detail)
            finally:
                ui.shutdown()
                gateway.shutdown()


class Templates(unittest.TestCase):
    def test_bundled_templates_are_valid_and_have_fields_to_fill(self):
        items, warning = tasks.templates()
        self.assertEqual(warning, "")
        self.assertEqual(len(items), 15)
        self.assertEqual(len([t for t in items if t["kind"] == "chat"]), 12)
        for t in items:
            self.assertEqual("【請填：" in t["text"], t["kind"] == "chat")
            self.assertEqual(t["text"], chat.validate(t["text"], ""))

    def test_broken_template_file_does_not_block_the_app(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"templates.json"
            self.assertEqual(tasks.templates(path), ([], ""))
            good = dict(group="a", title="b", text=["c"])
            for bad in ("{", "{}", "[1]", encode([dict(good, text="c")]), encode([dict(good, extra=1)]),
                        encode([dict(good, text=["x"*8001])])):
                path.write_text(bad, encoding="utf-8")
                items, warning = tasks.templates(path)
                self.assertEqual(items, [])
                self.assertIn("templates.json", warning)

    def test_red_team_example_note_can_be_imported(self):
        document(read_json(ROOT/"example-redteam.json"))

if __name__ == "__main__":
    unittest.main()
