"""Chat integration tests. All requests use a temporary loopback-only stub."""
import http.client
import http.server
import io
import json
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import web
from gateway import Stop, encode, streamed_text


def sse(obj):
    return ("data: "+encode(obj)+"\n\n").encode()


def delta(text):
    return sse({"choices":[{"delta":{"content":text},"finish_reason":None}]})


class Conversations(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.home=Path(d.name)
        self.app=web.App(self.home)
        self.key="not-real-local-test"
        self.config()

    def api(self,action,**payload):
        return self.app.dispatch(action,{**payload,"rev":self.app.rev})

    def config(self, model="small"):
        self.api("configure",url="https://stub.invalid/v1",model=model,key=self.key)

    def send(self,q,tid=None,stream=False):
        last=self.api("thread",id=tid)["last"] if tid else 0
        outcome=self.api("send",id=tid,last=last,send=True,text=q,stream=stream)
        self.app.worker.join(4)
        self.assertFalse(self.app.worker.is_alive())
        return self.api("thread",id=outcome["id"])

    def test_plain_and_context(self):
        with patch("web.Gateway.chat",return_value="這是繁體中文。\n```py\nprint(1)\n```") as mock:
            start=self.send("想學 Python")
            self.assertEqual(mock.call_args.args[0],[dict(role="user",content="想學 Python")])
            followup=self.send("請舉例",start["id"])
            self.assertEqual(followup["turns"][1]["used"],1)
            self.assertEqual(mock.call_args.args[0],[
                dict(role="user",content="想學 Python"),
                dict(role="assistant",content=start["turns"][0]["answer"]),
                dict(role="user",content="請舉例")])
            separate=self.send("其他主題")
            self.assertNotEqual(start["id"],separate["id"])
            self.assertEqual(len(mock.call_args.args[0]),1)
            self.assertEqual(len(self.api("state")["chats"]),2)

    def test_failed_turn_not_reused(self):
        with patch("web.Gateway.chat",side_effect=["Answer",Stop("上游錯誤"),"Reply"]) as mock:
            i=self.send("first")["id"]
            second=self.send("failed",i)["turns"][-1]
            self.assertTrue(second["problem"])
            self.assertIsNone(second["answer"])
            t=self.send("next",i)
            self.assertEqual([r["content"] for r in mock.call_args.args[0]],["first","Answer","next"])
            self.assertEqual(len(t["turns"]),3)

    def test_context_boundaries(self):
        with patch("web.Gateway.chat",return_value="OK") as mock:
            i=self.send("0")["id"]
            for j in range(1,11):
                last=self.send(str(j),i)
            self.assertEqual(last["turns"][-1]["used"],8)
            self.assertEqual(mock.call_args.args[0][0]["content"],"2")
            mock.return_value="a"*16000
            self.send("large response",i)
            last=self.send("without long history",i)
            self.assertEqual(last["turns"][-1]["used"],0)
            self.assertEqual(len(last["turns"]),13)

    def test_scopes_and_restart(self):
        with patch("web.Gateway.chat",return_value="回覆"):
            i=self.send("只留在這裡")["id"]
        self.config("other")
        with self.assertRaises(Stop):
            self.api("thread",id=i)
        self.assertEqual(self.api("state")["chats"],[])
        self.config()
        self.app=web.App(self.home)
        self.assertFalse(self.api("state")["hasKey"])
        self.assertEqual(self.api("thread",id=i)["turns"][0]["answer"],"回覆")
        with self.assertRaises(Stop):
            self.send("還沒輸入金鑰",i)
        self.api("switch",demo=True)
        self.assertEqual(self.api("state")["chats"],[])
        with self.assertRaises(Stop):
            self.send("demo cannot send")

    def test_no_secret_or_unintended_send(self):
        with patch("web.Gateway.chat") as mock:
            for q in ["", " \n", "a"*8001, "我貼上"+self.key]:
                with self.assertRaises(Stop):
                    self.send(q)
            for flag in [None,False,"yes"]:
                with self.assertRaises(Stop):
                    self.api("send",id=None,last=0,text="test",send=flag,stream=False)
            mock.assert_not_called()
        self.assertEqual(self.api("state")["chats"],[])
        for f in self.home.rglob("*"):
            if f.is_file():
                self.assertNotIn(self.key.encode(),f.read_bytes())

    def test_confirm_delete_and_avoid_stale_writes(self):
        with patch("web.Gateway.chat",return_value="test"):
            t=self.send("hello")
            i=t["id"]
            with self.assertRaises(Stop):
                self.api("send",id=i,last=0,text="test",send=True,stream=False)
            with self.assertRaises(Stop):
                self.api("remove_thread",id=i,last=t["last"])
            self.api("remove_thread",id=i,last=t["last"],confirm=True)
            with self.assertRaises(Stop):
                self.api("thread",id=i)
            self.assertEqual(self.api("state")["chats"],[])
            self.assertGreater(self.send("new")["id"],i)

    def test_cancel_stream_no_partial_history(self):
        called,go=threading.Event(),threading.Event()
        def delayed(messages,stream,publish):
            publish("第一段")
            called.set()
            go.wait(3)
            publish("第二段")
            return "第一段第二段"
        with patch("web.Gateway.chat",side_effect=delayed):
            out=self.api("send",id=None,last=0,text="你好",stream=True,send=True)
            self.assertTrue(called.wait(2))
            job=self.api("progress")["job"]
            self.assertEqual(job["partial"],"第一段")
            self.assertTrue(self.api("thread",id=out["id"])["turns"][0]["pending"])
            self.api("cancel",job=job["id"])
            go.set()
            self.app.worker.join(4)
            turn=self.api("thread",id=out["id"])["turns"][0]
            self.assertFalse(turn["pending"])
            self.assertIsNone(turn["answer"])
            self.assertIn("停止",turn["problem"])

    def test_sse_validation(self):
        for body in [b'data: nope\n',delta("partial"),sse({"error":"bad"}),
                     delta("prefix not-real-")+delta("local-test"),b'data: [DONE]\n\n',
                     sse({"choices":[{"delta":{"content":"cut"},"finish_reason":"length"}]})]:
            previews=[]
            with self.assertRaises(Stop):
                streamed_text(io.BytesIO(body),self.key,previews.append)
            self.assertNotIn(self.key," ".join(previews))
        body=b':ping\r\n\r\n'+delta("你好")+sse({"choices":[]})+b'data: [DONE]\n\n'
        self.assertEqual(streamed_text(io.BytesIO(body),self.key,lambda v:None),"你好")

    def test_actual_http_roundtrip(self):
        requests=[]
        class Stub(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path,self.headers.get("Authorization"),body))
                q=body['messages'][-1]['content']
                self.send_response(200)
                if q=="stream":
                    self.send_header("Content-Type","text/event-stream; charset=utf-8")
                    reply=delta("第一段")+delta(" • 第二段")+sse({"choices":[{"delta":{},"finish_reason":"stop"}]})
                else:
                    self.send_header("Content-Type","application/json")
                    reply=encode({"error":"fake failure"} if q=="error" else {"choices":[
                         {"message":{"role":"assistant","content":"完整回覆"},"finish_reason":"stop"}]}).encode()
                self.end_headers()
                self.wfile.write(reply)
            def log_message(self,*args): pass
        with http.server.HTTPServer(("127.0.0.1",0),Stub) as gateway,web.server(self.home,0) as ui:
            threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in [gateway,ui]]
            for t in threads:t.start()
            try:
                rev=ui.app.rev
                def post(action,**data):
                    conn=http.client.HTTPConnection("127.0.0.1",ui.server_port,timeout=4)
                    conn.request("POST","/api/"+action,encode({"rev":ui.app.rev,**data}).encode(),
                        {"X-Notes-Token":ui.app.token,"Content-Type":"application/json","Origin":"http://"+ui.host})
                    r=conn.getresponse()
                    payload=json.loads(r.read())
                    conn.close()
                    self.assertEqual(r.status,200,payload)
                    self.assertNotIn(self.key,encode(payload))
                    return payload
                post("configure",url=f"http://127.0.0.1:{gateway.server_port}/v1",model="tiny",key=self.key)
                current,last=None,0
                for text,stream,expected in [("plain",False,"完整回覆"),("stream",True,"第一段 • 第二段"),
                                             ("error",False,None),("fallback",True,"完整回覆")]:
                    current=post("send",text=text,id=current,stream=stream,send=True,last=last)["id"]
                    ui.app.worker.join(4)
                    thread=post("thread",id=current)
                    last=thread["last"]
                    self.assertEqual(thread["turns"][-1]["answer"],expected)
                    self.assertEqual(post("progress")["job"]["state"],"done" if expected else "error")
                self.assertEqual(len(requests),4)
                for url,auth,body in requests:
                    self.assertEqual(url,"/v1/chat/completions")
                    self.assertEqual(auth,"Bearer "+self.key)
                    self.assertNotIn(self.key,encode(body))
                    self.assertNotIn("tools",body)
                self.assertEqual(len(requests[-1][2]["messages"]),5)
            finally:
                for s in [gateway,ui]:s.shutdown()
                for t in threads:t.join()


if __name__ == "__main__":
    unittest.main()
