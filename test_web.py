"""Local, isolated tests. No API credentials or third party packages needed."""
import contextlib
import http.client
import http.server
import io
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import web
from gateway import Stop, encode
from hybrid import Demo
from storage import Store, profile


class WebTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.root = Path(td.name)
        self.addCleanup(td.cleanup)
        self.app = web.App(self.root)
        self.quiet = contextlib.redirect_stdout(io.StringIO())
        self.quiet.__enter__()
        self.addCleanup(self.quiet.__exit__, None, None, None)

    def api(self, action, **data):
        return self.app.dispatch(action, {"rev": self.app.rev, **data})

    def finish(self, action, **params):
        self.api(action, confirm=True, **params)
        self.app.worker.join(5)
        job = self.api("progress")["job"]
        self.assertNotEqual(job["state"], "running")
        return job

    def test_demos_resume_only_missing_items(self):
        state = self.api("state")
        self.assertTrue(state["demo"])
        self.assertEqual(len(state["notes"]),4)
        i = next(n["id"] for n in state["notes"] if n["done"]==2)
        n = self.api("note",id=i)
        self.assertEqual(self.finish("run",id=i,count=1)["state"],"done")
        after = self.api("note",id=i)
        self.assertEqual(after["rows"][:2],n["rows"])
        self.assertEqual(len(after["rows"]),4)
        with self.assertRaises(Stop):
            self.api("run",id=i,count=1,confirm=True)

    def test_mark_review_and_export(self):
        i = self.api("state")["notes"][0]["id"]
        for _ in range(2):
            self.api("mark",id=i,claim=2,value=True)
        self.app = web.App(self.root)
        self.assertEqual(self.api("note",id=i)["marked"],[2])
        md = self.api("export",id=i)["text"]
        self.assertIn("離線示範",md)
        self.assertIn("已檢視的命題　C2",md)
        self.api("mark",id=i,claim=2,value=False)
        self.assertNotIn("已檢視的命題　C2",self.api("export",id=i)["text"])
        with self.assertRaises(Stop):
            self.api("mark",id=i,claim=9,value=True)

    def test_create_import_dedupe(self):
        doc = dict(title='測試',sources=['記錄 A'],claims=['說法 A'])
        data = self.api('import',text=encode(doc))
        self.assertEqual(data,doc)
        j = self.api("create",doc=data,creative=True)["id"]
        self.assertFalse(self.api("note",id=j)["sample"])
        self.assertEqual(self.api("create",doc=data,creative=True)["id"],j)
        with self.assertRaises(Stop):
            self.api("run",id=j,count=2,confirm=True)
        for bad in ["not JSON",'{"x":"a","x":"a"}',encode(dict(doc,claims=[])),encode(dict(doc,secret=True))]:
            with self.assertRaises(Stop):
                self.api("import",text=bad)

    def test_demo_experiment_approval_and_rollback(self):
        job = self.finish('evaluate',count=7)
        self.assertEqual(job["state"],"done")
        self.assertEqual(job["step"],7)
        j = job["result"]
        self.assertEqual(self.api('trial',id=j)["card"],"unknown")
        with self.assertRaises(Stop):
            self.api('apply',id=j,version=0,confirm=False)
        v = self.api('apply',id=j,version=0,confirm=True)["version"]
        self.assertGreater(v,0)
        job2 = self.finish("evaluate",count=7)
        self.assertEqual(job2["state"],"done")
        with self.assertRaises(Stop):
            self.api('apply',id=job2["result"],version=v,confirm=True)
        self.assertEqual(self.api('rollback',version=v,confirm=True)["version"],0)
        self.assertEqual(len(self.api("state")["history"]),2)

    def test_no_automatic_secret_reuse_or_logging(self):
        key = "not-a-real-key-xyz"
        url = "https://dummy.invalid/v1"
        self.api("configure",url=url,model="tiny",key=key)
        state = self.api("state")
        self.assertNotIn(key,encode(state))
        self.assertTrue(state["hasKey"])
        live = self.api("create",doc=state["example"],creative=True)["id"]
        with self.assertRaises(Stop):
            self.api("configure",url="https://other.invalid",model="tiny",key="",reuse=True)
        with self.assertRaises(Stop):
            self.api("create",doc=dict(state["example"],title=key),creative=False)
        self.api("clear")
        self.assertFalse(self.api("state")["hasKey"])
        with self.assertRaises(Stop):
            self.api("run",id=live,confirm=True,count=2)
        for f in self.root.rglob("*"):
            if f.is_file():
                self.assertNotIn(key.encode(), f.read_bytes())

    def test_cli_compatibility_and_profile_isolation(self):
        u, m = "http://127.0.0.1:9999/v1/chat/completions", "local"
        db = Store(self.root,profile(u,m))
        j = db.create(self.api("state")["example"],False)
        db.close()
        old_rev = self.app.rev
        self.api("configure",url=u,model=m,key="")
        self.assertEqual(len(self.api("state")["notes"]),1)
        self.assertEqual(j,self.api("state")["notes"][0]["id"])
        with self.assertRaises(Stop):
            self.api("note",id=j,rev=old_rev)
        self.api("switch",demo=True)
        self.assertEqual(len(self.api("state")["notes"]),4)
        self.app = web.App(self.root)
        self.assertFalse(self.api("state")["demo"])
        self.assertEqual(len(self.api("state")["notes"]),1)
        self.api("configure",url=u,model="another",key="")
        self.assertEqual(self.api("state")["notes"],[])

    def test_gates_prevent_accidental_requests(self):
        for kwargs in [dict(count=7),dict(count=6,confirm=True),dict(count=7,confirm="true")]:
            with self.assertRaises(Stop):
                self.api("evaluate",**kwargs)
        with self.assertRaises(Stop):
            self.api("configure",url="http://public.invalid/v1",model="test",key="test")
        self.assertIsNone(self.app.job)

    def test_stop_after_current_call_and_resume(self):
        block,go = threading.Event(),threading.Event()
        class Delayed:
            def ask(self,system,payload):
                block.set()
                go.wait(3)
                return Demo().ask(system,payload)
        self.api("configure",url="https://test.invalid",model="test",key="dummy")
        i = self.api("create",doc=self.api("state")["example"],creative=True)["id"]
        with patch("web.Gateway",return_value=Delayed()):
            self.api("run",id=i,count=2,confirm=True)
            self.assertTrue(block.wait(2))
            job = self.api("progress")["job"]
            self.assertEqual(job["step"],1)
            with self.assertRaises(Stop):
                self.api("evaluate",count=7,confirm=True)
            self.api("cancel",job=job["id"])
            go.set()
            self.app.worker.join(4)
            self.assertEqual(self.api("progress")["job"]["state"],"error")
            n = self.api("note",id=i)
            self.assertEqual(len(n["rows"]),3)
            self.assertFalse(n["ideas"])
            self.assertEqual(self.finish("run",id=i,count=1)["state"],"done")
            self.assertEqual(len(self.api("note",id=i)["ideas"]),2)

    def test_real_gateway_adapter_and_bad_http_200(self):
        bodies = []
        class Local(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                bodies.append((self.path,self.headers.get("Authorization"),data))
                self.send_response(200)
                self.end_headers()
                if len(bodies)==1:
                    self.wfile.write(b'{"error":"fake error"}')
                else:
                    sys, msg = [m["content"] for m in data["messages"]]
                    result = Demo().ask(sys,json.loads(msg))
                    self.wfile.write(encode({"choices":[{"message":{"content":encode(result)}}]}).encode())
            def log_message(self,*args):
                pass
        with http.server.HTTPServer(("127.0.0.1",0),Local) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True)
            t.start()
            try:
                self.api("configure",url=f"http://127.0.0.1:{server.server_port}",model="test",key="dummy-secret")
                i = self.api("create",doc=self.api("state")["example"],creative=True)["id"]
                self.assertEqual(self.finish("run",id=i,count=2)["state"],"error")
                self.assertFalse(self.api("note",id=i)["rows"])
                self.assertEqual(self.finish("run",id=i,count=2)["state"],"done")
                self.assertEqual(len(bodies),3)
                for path,auth,body in bodies:
                    self.assertEqual(path,"/v1/chat/completions")
                    self.assertEqual(auth,"Bearer dummy-secret")
                    self.assertNotIn("dummy-secret",encode(body))
            finally:
                server.shutdown()
                t.join()

    def test_api_origin_host_and_token(self):
        with web.server(self.root,0) as httpd:
            t=threading.Thread(target=httpd.serve_forever,daemon=True)
            t.start()
            try:
                def call(**overrides):
                    conn=http.client.HTTPConnection("127.0.0.1",httpd.server_port,timeout=4)
                    headers={"Host":httpd.host,"Origin":"http://"+httpd.host,
                             "X-Notes-Token":httpd.app.token,"Content-Type":"application/json"}
                    headers.update(overrides)
                    conn.request("POST","/api/state",b'{}',headers)
                    res=conn.getresponse()
                    data=json.loads(res.read())
                    conn.close()
                    return res.status,data
                self.assertEqual(call()[0],200)
                for headers in [{"Host":"other.invalid"},{"Origin":"https://other.invalid"},
                                {"X-Notes-Token":"bad"},{"Content-Type":"text/plain"}]:
                    self.assertEqual(call(**headers)[0],403)
            finally:
                httpd.shutdown()
                t.join()

    def test_ui_assets(self):
        for name,mime in web.ASSETS.values():
            s = (web.ROOT/"ui"/name).read_text()
            if mime=="image/svg+xml":
                ElementTree.fromstring(s)
            if name=="index.html":
                self.assertEqual(s.count("__NONCE__"),1)
                self.assertTrue(all(ref in web.ASSETS for ref in re.findall('(?:src|href)="([^"]+)"', s)))
            if name=="style.css":
                self.assertEqual(s.count("{"),s.count("}"))
                self.assertIn("max-width:640px",s)
                self.assertIn("max-width:900px",s)
                self.assertIn("min-width:1550px",s)
                self.assertIn("100dvh",s)


if __name__ == "__main__":
    unittest.main()
