"""Model metadata, accounting and allowlisted read-only tool tests, all local."""
import io
import http.server
import json
import tempfile
import threading
import unittest
from pathlib import Path

import gateway
import meter
import web


def full(text="OK",usage=None):
    val={"choices":[{"message":{"role":"assistant","content":text},"finish_reason":"stop"}]}
    if usage is not None:
        val["usage"]=usage
    return val


def asktool(name="get_context_status",args="{}"):
    call={"id":"call_a1","type":"function","function":{"name":name,"arguments":args}}
    return {"choices":[{"message":{"role":"assistant","content":None,"tool_calls":[call]},
                       "finish_reason":"tool_calls"}],"usage":{"prompt_tokens":50,"completion_tokens":4,"total_tokens":54}}


def chunks(include=True):
    parts=[{"choices":[{"delta":{"content":"文字"},"finish_reason":None}]},
           {"choices":[{"delta":{},"finish_reason":"stop"}]}]
    if include:
        parts.append({"choices":[],"usage":{"prompt_tokens":11,"completion_tokens":5,"total_tokens":16}})
    return b"".join(b'data: '+gateway.encode(part).encode()+b'\n\n' for part in parts)+b"data: [DONE]\n\n"


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        class Handler(http.server.BaseHTTPRequestHandler):
            def handle_call(self):
                body=self.rfile.read(int(self.headers.get("Content-Length",0)))
                self.server.calls.append((self.command,self.path,self.headers.get("Authorization"),
                                          json.loads(body) if body else None))
                status,reply=self.server.replies.pop(0) if self.server.replies else (500,{})
                self.send_response(status)
                stream=isinstance(reply,bytes)
                self.send_header("Content-Type","text/event-stream" if stream else "application/json")
                self.end_headers()
                self.wfile.write(reply if stream else gateway.encode(reply).encode())
            do_GET=do_POST=handle_call
            def log_message(self,*args):pass
        cls.server=http.server.HTTPServer(("127.0.0.1",0),Handler)
        cls.bg=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.bg.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.bg.join()
        cls.server.server_close()

    def setUp(self):
        td=tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.app=web.App(Path(td.name))
        self.server.calls=[]
        self.server.replies=[]
        self.url=f"http://127.0.0.1:{self.server.server_port}/proxy/v1"
        self.key="fake-meter-testing-key"
        self.api("configure",url=self.url,key=self.key,model="org/small")

    def api(self,action,**p):
        result=self.app.dispatch(action,dict(rev=self.app.rev,**p))
        self.assertNotIn(self.key,gateway.encode(result))
        return result

    def send(self,i=None,**p):
        last=self.api("thread",id=i)["last"] if i else 0
        args={"id":i,"last":last,"send":True,"stream":False,"text":"這一輪"}
        args.update(p)
        tid=self.api("send",**args)["id"]
        self.app.worker.join(4)
        self.assertFalse(self.app.worker.is_alive())
        return self.api("thread",id=tid)

    def test_one_lookup_with_exact_id_and_proxy(self):
        self.server.replies=[(200,{"id":"org/small","max_model_len":32768})]
        w=self.api("discover",confirm=True)["window"]
        self.assertEqual(w["limit"],32768)
        self.assertEqual(self.server.calls,[("GET","/proxy/v1/models/org%2Fsmall","Bearer "+self.key,None)])
        self.assertIn("max_model_len",w["source"])
        self.assertEqual(self.api("usage")["rows"],[])

    def test_fallback_and_no_false_match(self):
        self.server.replies=[(404,{}),(200,{"data":[{"id":"small","context_length":4096},
                                                    {"id":"org/small","context_length":"8192"}]})]
        self.assertEqual(self.api("discover",confirm=True)["window"]["limit"],8192)
        self.assertEqual(self.server.calls[1][1],"/proxy/v1/models")
        self.server.replies=[(200,{"id":"small","context_length":100}),
                             (200,{"data":[{"id":"org/small","max_tokens":4096,"max_output_tokens":8192}]})]
        data=self.api("discover",confirm=True)
        self.assertTrue(data["matched"])
        self.assertIsNone(data["window"]["limit"])

    def test_manual_and_isolation(self):
        self.assertEqual(self.api("manual",limit=64000)["window"]["source"],"manual")
        self.server.replies=[(200,{"id":"org/small","metadata":{"context_window":128000}})]
        self.assertEqual(self.api("discover",confirm=True)["window"]["limit"],128000)
        self.api("configure",url=self.url,key=self.key,model="new")
        self.assertIsNone(self.api("state")["window"]["limit"])
        for limit in (-1,0,"1000",True,2.5):
            with self.assertRaises(gateway.Stop):
                self.api("manual",limit=limit)

    def test_auth_failure_no_retry(self):
        self.server.replies=[(401,{})]
        with self.assertRaises(gateway.Stop):
            self.api("discover",confirm=True)
        self.assertEqual(len(self.server.calls),1)

    def test_usage_unknown_partial_derived_zero(self):
        for item in (None,{},{"prompt_tokens":True,"completion_tokens":-1,"total_tokens":"500"}):
            self.assertEqual(meter.usage(item),dict(prompt=None,completion=None,total=None,derived=False))
        self.assertEqual(meter.usage({"input_tokens":7,"output_tokens":0})["total"],7)
        self.assertIsNone(meter.usage({"prompt_tokens":5})["total"])
        self.assertFalse(meter.usage({"total_tokens":9})["derived"])
        self.server.replies=[(200,full()),(200,full(usage={"prompt_tokens":11,"completion_tokens":4}))]
        first=self.send()
        self.assertIsNone(first["turns"][0]["usage"][0]["total"])
        second=self.send(first["id"])
        rec=second["turns"][-1]["usage"][0]
        self.assertEqual((rec["prompt"],rec["completion"],rec["total"],rec["derived"]),(11,4,15,1))

    def test_stream_final_usage_after_stop(self):
        self.server.replies=[(200,chunks()),(200,chunks(False))]
        t=self.send(stream=True)["turns"][-1]
        self.assertEqual(t["answer"],"文字")
        self.assertEqual(t["usage"][0]["total"],16)
        self.assertEqual(self.server.calls[0][-1]["stream_options"],{"include_usage":True})
        r=self.send(stream=True,includeUsage=False)["turns"][-1]
        self.assertNotIn("stream_options",self.server.calls[1][-1])
        self.assertEqual(r["answer"],"文字")
        self.assertIsNone(r["usage"][0]["total"])
        self.assertEqual(len(self.server.calls),2)

    def test_one_tool_two_calls_with_prior_usage(self):
        self.api("manual",limit=4096)
        self.server.replies=[(200,full(usage={"prompt_tokens":30,"completion_tokens":15,"total_tokens":45})),
                            (200,asktool()),(200,full("最後回覆",{"prompt_tokens":110,"completion_tokens":10,"total_tokens":120}))]
        i=self.send()["id"]
        last=self.send(i,contextTool=True)["turns"][-1]
        self.assertEqual(last["answer"],"最後回覆")
        self.assertEqual([r["total"] for r in last["usage"]],[54,120])
        self.assertEqual([r["via_tool"] for r in last["usage"]],[0,1])
        self.assertEqual([r["window_size"] for r in last["usage"]],[4096,4096])
        payloads=[req[-1] for req in self.server.calls]
        self.assertNotIn("tools",payloads[0])
        self.assertEqual([a["function"]["name"] for a in payloads[1]["tools"]],["get_context_status"])
        self.assertNotIn("tools",payloads[2])
        tool=payloads[2]["messages"][-1]
        self.assertEqual(tool["tool_call_id"],"call_a1")
        self.assertEqual(tool["role"],"tool")
        data=json.loads(tool["content"])
        self.assertEqual(data["context_window_tokens"],4096)
        self.assertEqual(data["last_request"]["total"],45)
        self.assertNotIn("這一輪",tool["content"])
        self.assertEqual(len(self.api("usage")["rows"]),3)
        self.api("remove_thread",id=i,last=last["id"],confirm=True)
        self.assertEqual(self.api("usage")["rows"],[])

    def test_tool_never_runs_unapproved_or_unknown_calls(self):
        self.server.replies=[(200,asktool()),(200,asktool("other")),(200,asktool(args='{"x":2}'))]
        for flag in (False,True,True):
            t=self.send(contextTool=flag)["turns"][0]
            self.assertTrue(t["problem"])
            self.assertIsNone(t["answer"])
        self.assertEqual(len(self.server.calls),3)
        with self.assertRaises(gateway.Stop):
            self.send(contextTool=True,stream=True)

    def test_second_tool_call_rejected_and_choice_optional(self):
        self.server.replies=[(200,asktool()),(200,asktool()),(200,full("直接回答"))]
        self.assertTrue(self.send(contextTool=True)["turns"][0]["problem"])
        self.assertEqual(self.send(contextTool=True)["turns"][0]["answer"],"直接回答")
        self.assertEqual(len(self.server.calls),3)

    def test_usage_on_note_and_paging(self):
        doc=self.api("state")["example"]
        i=self.api("create",doc=doc,creative=False)["id"]
        result={"rows":[dict(id=n,label="不足",refs=[]) for n in range(1,4)]}
        self.server.replies=[(200,full(gateway.encode(result),{"total_tokens":120}))]
        self.api("run",id=i,confirm=True,count=1)
        self.app.worker.join(4)
        row=self.api("usage")["rows"][0]
        self.assertEqual((row["kind"],row["total"]),("run",120))
        with web.ledger(*self.app.location()) as db:
            for _ in range(50):
                meter.record(db,"evaluate",None,{"ok":True,"usage":{"total_tokens":9}})
        page=self.api("usage")
        self.assertTrue(page["more"])
        self.assertEqual(len(page["rows"]),50)
        self.assertEqual(self.api("usage",before=page["rows"][-1]["id"])["rows"],[row])


if __name__=="__main__":
    unittest.main()
