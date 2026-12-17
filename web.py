#!/usr/bin/env python3
"""Hybrid Notes browser UI. Single-user, localhost only. Python standard library."""
import argparse
import contextlib
import fcntl
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import re
import secrets
import sqlite3
import threading
import webbrowser
from pathlib import Path

import chat
import meter
import settings
import tasks
from gateway import Gateway, Stop, ca_fingerprint, encode, endpoint, model_name, strict_json
from hybrid import HOME, Demo
from review import CARDS, ROOT, document, eligible, fingerprint, suite
from storage import Store, profile, report

ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/desk.css": ("desk.css", "text/css"),
    "/plane.svg": ("plane.svg", "image/svg+xml"),
    "/mark.svg": ("mark.svg", "image/svg+xml"),
    "/wave.svg": ("wave.svg", "image/svg+xml"),
}
DEMO = "offline-example-1"


def require(ok, message="輸入格式不符，請重新整理後再試。"):
    if not ok:
        raise Stop(message)


def number(value):
    require(type(value) is int and 0 < value < 2**63)
    return value


def fixtures():
    """Only exact sample inputs can receive scripted answers."""
    cases = [
        ("工作坊報到統計", ["第一場有 20 人報名，第二場有 16 人報名。", "兩場都還沒統計實際出席人數。",
         "場地費由主辦單位支付。"], ["第一場報名人數較多。", "第一場實到 20 人。",
         "參與者支付場地費。", "兩場都已公布實到人數。"], [("支持",[1]),("不足",[]),("相反",[3]),("相反",[2])], 0),
        ("社區回收量月報", ["四月回收量為 12 公斤，五月為 18 公斤。", "五月新增一處回收點。",
         "社區尚未調查回收量變化的原因。"], ["五月比四月多回收 6 公斤。", "五月的增加完全由新增回收點造成。",
         "四月回收量比五月高。","五月新增一處回收點。"], [("支持",[1]),("不足",[]),("相反",[1]),("支持",[2])], 4),
        ("圖書館開放計畫", ["原定七月開放的新閱覽室，最新公告改為八月開放。", "閱覽室共有 50 個座位。",
         "借書櫃台七月仍照常服務。"], ["依最新計畫，新閱覽室七月開放。", "借書櫃台七月有服務。",
         "新閱覽室週日開放。","新閱覽室設有 50 個座位。"], [("相反",[1]),("支持",[3]),("不足",[]),("支持",[2])], 2),
        ("讀書會試辦回顧", ["週二晚間的場次有 18 人報名，12 人出席。", "週六上午的場次有 18 人報名，16 人出席。",
         "週六提供線上同步，週二僅開放現場參與。"], ["週六的出席人數比週二多。","兩場都只有現場參與。",
         "出席差異完全由舉辦時段造成。"], [("支持",[1,2]),("相反",[3]),("不足",[])], 3)
    ]
    return [(dict(title=t, sources=s, claims=c), [dict(id=i,label=l,refs=r)
            for i,(l,r) in enumerate(a,1)], filled) for t,s,c,a,filled in cases]


SAMPLES = fixtures()


def sample(n):
    return next((idx for idx,(d,_,_) in enumerate(SAMPLES)
                 if n["doc"] == d and n["creative"] == (idx == 3)), None)


class Offline:
    def __init__(self, idx=None):
        self.idx = idx

    def ask(self, system, data):
        if self.idx is not None:
            if "review" in data:
                return Demo().ask(system, data)
            ids = {r["id"] for r in data["claims"]}
            return {"rows": [r for r in SAMPLES[self.idx][1] if r["id"] in ids]}
        if "available" in data:
            avail = data["available"]
            return {"card": "unknown" if "unknown" in avail else next(iter(avail))}
        try:
            return Demo().ask(system, data)
        except (IndexError, KeyError, Stop):
            raise Stop("示範比較僅支援原附 cases.json。") from None


class Progress:
    def __init__(self, app, job, client):
        self.app, self.job, self.client = app, job, client

    def ask(self, system, data):
        with self.app.lock:
            require(not self.job["stop"], "已停止後續請求。已核對的命題都會保留。")
            self.job["step"] += 1
            if self.job["kind"] == "run":
                self.job["stage"] = "產生延伸聯想" if "review" in data else "核對命題"
            else:
                self.job["stage"] = ("基準版開發題", "選擇新規則", "候選版開發題", "第一組保留題 · 基準版",
                                     "第一組保留題 · 候選版", "第二組保留題 · 候選版", "第二組保留題 · 基準版")[self.job["step"]-1]
        return self.client.ask(system, data)


@contextlib.contextmanager
def ledger(root, scope):
    store = Store(root, scope)
    try:
        store.db.execute("""CREATE TABLE IF NOT EXISTS human_review (
                 scope TEXT, note INTEGER, claim INTEGER, PRIMARY KEY(scope, note, claim))""")
        tasks.initialize(store.db)
        chat.initialize(store.db)
        meter.initialize(store)
        yield store
    finally:
        store.close()


def checks(db, i):
    return [r[0] for r in db.db.execute(
        "SELECT claim FROM human_review WHERE scope=? AND note=? ORDER BY claim", (db.scope, i))]


def save_check(db, i, claim, enabled):
    require(type(enabled) is bool)
    require(any(r["id"] == claim for r in db.get(i)["rows"]), "這個命題還沒完成核對。")
    with db.db:
        sql = ("INSERT OR IGNORE INTO human_review VALUES(?,?,?)" if enabled else
               "DELETE FROM human_review WHERE scope=? AND note=? AND claim=?")
        db.db.execute(sql, (db.scope, i, claim))


def remaining(n):
    return int(len(n["rows"]) < len(n["doc"]["claims"])) + int(n["creative"] and not n["ideas"])


class App:
    def __init__(self, home, env=None):
        self.home = Path(home)
        self.env = Path(env) if env else self.home / ".env"
        self.home.mkdir(mode=0o700, exist_ok=True, parents=True)
        self.lock = threading.RLock()
        self.token = secrets.token_hex(32)
        self.url = self.model = self.key = self.soul = self.ca = self.ca_print = ""
        self.prompts = dict(chat="", run="")
        self.saved = False   # Is the current key also in .env?
        self.extra = {}      # Job id -> soul or prompt text, fixed at dispatch. Memory only.
        self.warn = ""
        self.job = None
        self.worker = None
        self.pending = []
        self.paused = False
        self.pulse = 0
        try:
            conf = settings.load(self.env, self.home / "config.json")
            self.url, self.model, self.key = conf["url"], conf["model"], conf["key"] if conf["url"] else ""
            self.soul, self.prompts = conf["soul"], {k: conf[k] for k in ("chat", "run")}
            self.saved = bool(self.key)
            self.ca = conf["ca"]
            self.ca_print = ca_fingerprint(self.ca) if self.ca else ""
        except Stop as exc:
            self.warn = "無法載入模型設定。" + str(exc)
        self.demo = not self.url
        self.rev = secrets.token_hex(8)
        with ledger(self.home/"offline", DEMO) as db:
            if not db.notes():
                for idx, (d, rows, filled) in enumerate(SAMPLES):
                    i = db.create(d, idx == 3)
                    n = db.get(i)
                    n["rows"] = rows[:filled]
                    if idx == 3:
                        n["ideas"] = Demo().ask("", {"review": True})["ideas"]
                    db.save(i, n)
            tasks.recover(db)
            tasks.seed(db, sample)
        if (self.home / "ledger.sqlite3").exists():
            with ledger(self.home, "startup") as db:
                tasks.recover(db)

    def location(self):
        if self.demo:
            return self.home/"offline", DEMO
        return self.home, profile(self.url, self.model)

    def busy(self):
        return self.job is not None and self.job["state"] == "running"

    def change(self, demo):
        self.demo = demo
        self.job = None
        self.paused = False
        self.pulse += 1
        self.rev = secrets.token_hex(8)

    def configure(self, p):
        require(all(isinstance(p.get(k), str) for k in ("url", "model", "key")))
        require(len(p["url"]) < 2048)
        u, m = endpoint(p["url"]), model_name(p["model"].strip())
        key = p["key"]
        if not key and p.get("reuse") is True:
            require((u, m) == (self.url, self.model), "更換網址或模型時，請重新輸入金鑰。")
            key = self.key
        if key:
            require(re.fullmatch(r"[!-~]{1,4096}", key), "API Key 不能包含空白或控制字元。")
            require(len(key) < 8 or (key not in u and key not in m), "請勿把金鑰填在模型 ID 或網址。")
        soul, prompts = p.get("soul", self.soul), p.get("prompts", self.prompts)
        if soul:
            settings.soul(soul)
        require(isinstance(soul, str) and isinstance(prompts, dict) and set(prompts) == {"chat", "run"}
                and all(isinstance(v, str) for v in prompts.values()))
        for kind, title in prompts.items():
            if title and title != self.prompts[kind]:
                tasks.template(kind, title)
        ca = p.get("ca", self.ca)
        require(isinstance(ca, str) and len(ca) < 1024)
        ca = ca.strip()
        ca_print = ca_fingerprint(ca) if ca else ""
        store = p.get("saveKey", False)
        require(type(store) is bool)
        with ledger(self.home, profile(u, m)):
            pass
        settings.save(self.env, url=u, model=m, key=key if store else "", ca=ca, soul=soul, **prompts)
        self.url, self.model, self.key = u, m, key
        self.ca, self.ca_print = ca, ca_print
        self.soul, self.prompts, self.saved = soul, dict(prompts), store and bool(key)
        self.warn = ""
        self.change(False)

    def snapshot(self, db):
        v, cards = db.active()
        notes = []
        for i, n in db.notes():
            notes.append(dict(id=i, title=n["doc"]["title"], done=len(n["rows"]),
                              total=len(n["doc"]["claims"]), calls=remaining(n),
                              marked=len(checks(db,i)), sample=sample(n) is not None, problem=bool(n["problem"])))
        try:
            fp = fingerprint(suite())
        except Stop:
            fp = None
        trials = []
        for idx, base, e in db.trials():
            passed = eligible(e)
            current = base == v and e["base"] == cards and fp == e["fingerprint"]
            trials.append(dict(id=idx, base=base, card=e["card"], passed=passed, current=current))
        sessions = chat.listing(db)
        templates, broken = tasks.templates()
        return dict(rev=self.rev, workspace=db.scope, demo=self.demo, model=self.model, url=self.url, hasKey=bool(self.key),
                    version=v, active=cards, cards=CARDS, notes=notes, trials=trials, history=db.history(),
                    job=self.job.copy() if self.job else None, warning=self.warn or broken, templates=templates, souls=settings.souls(),
                    soul=self.soul, prompts=self.prompts, keySaved=self.saved, ca=self.ca, caPrint=self.ca_print, envFile=str(self.env), example=SAMPLES[3][0],
                    window=meter.info(db), chats=sessions if not self.demo else [], sessions=sessions,
                    tasks=tasks.listing(db, self.job), paused=self.paused, pulse=self.pulse)

    def unfinished(self):
        return ([self.job] if self.busy() else []) + self.pending

    def submit(self, db, action, p):
        """Validate the dispatch before creating a session, turn, or task."""
        direct = action == "send"
        kind = "chat" if direct else p.get("kind") if action in ("enqueue", "draft") else action
        require(kind in ("run", "evaluate", "chat"), "這個任務類型不受支援。")
        draft = action == "draft"
        session = p.get("id") if direct else p.get("session")
        if session is not None:
            chat.lookup(db, number(session))
        if not draft:
            require(len(self.unfinished()) < 32, "佇列已滿，請等候或取消部分任務。")
            require(self.demo or self.key, "請先在模型設定輸入本次 API Key。")
        title = p.get("title", "")
        require(isinstance(title, str))
        if title:
            title = chat.name(title, self.key)
        count, note_id, text = 7, None, None
        soul, prompt, extra = "", "", ""
        if kind == "chat" and p.get("soul"):
            soul, extra = p["soul"], settings.soul(p["soul"])
        elif kind == "run" and p.get("prompt") and not self.demo:
            prompt, extra = p["prompt"], tasks.template("run", p["prompt"])
        require(len(self.key) < 8 or self.key not in extra, "選用的 SOUL 或 prompt 疑似包含 API Key，請先移除。")
        if kind == "run":
            note_id = number(p.get("id"))
            n = db.get(note_id)
            count = remaining(n)
            require(count, "已完成這筆筆記的處理。")
            require(not self.demo or sample(n) is not None, "離線示範只核對內建範例。請把筆記複製到模型工作區。")
            require(not any(t["note"] == note_id for t in self.unfinished()), "此筆記已在佇列中。")
            title = title or n["doc"]["title"]
        elif kind == "evaluate":
            title = title or "比較新舊提示規則"
            require(not any(t["kind"] == "evaluate" for t in self.unfinished()), "已有 RSI 實驗在佇列中。")
        else:
            require(not self.demo, "請先連接模型，再下發自訂指令。")
            text = chat.validate(p.get("text"), self.key)
            title = title or " ".join(text.split())[:42]
            stream = p.get("stream", False)
            tool = p.get("contextTool", False)
            include = p.get("includeUsage", True)
            require(all(type(v) is bool for v in (stream, tool, include)))
            require(not (tool and stream), "Context 工具需使用非串流模式。")
            count = 2 if tool else 1
        if direct:
            require(p.get("send") is True and "stream" in p, "請確認傳送方式。")
        elif not draft:
            require(p.get("confirm") is True and type(p.get("count")) is int and p["count"] == count,
                    "本輪請求數已改變，請重新確認。")
        with db.db:
            db.db.execute("BEGIN IMMEDIATE")
            if p.get("fromDraft") is not None:
                tasks.discard(db, p["fromDraft"])
            if session is None and p.get("sessionName"):
                session = chat.create(db, p["sessionName"], self.key)
            if kind == "chat":
                if draft:
                    if session is None:
                        session = chat.create(db, title, self.key)
                else:
                    session, turn = chat.begin(db, session, p.get("last"), text, self.key)
            # Each note has one set of pending claims. Reuse its draft instead of
            # leaving an unexecutable duplicate after the claims have been answered.
            if kind != "chat":
                for (raw,) in db.db.execute("SELECT detail FROM jobs WHERE scope=? AND status='draft'",
                                            (db.scope,)).fetchall():
                    old = strict_json(raw)
                    if old["kind"] != kind or old["note"] != note_id:
                        continue
                    if kind == "evaluate" and not old.get("sample"):
                        continue
                    if draft and not old.get("sample"):
                        raise Stop("這筆筆記已有待下發任務，請從任務清單開啟。")
                    session = session or old["session"]
                    tasks.discard(db, old["id"])
            job = tasks.make(kind, title, session, count, note_id)
            job.update(soul=soul, prompt=prompt)
            if draft:
                job.update(state="draft", stage="待下發")
            elif kind == "chat":
                job.update(chat=session, turn=turn, stream=stream, contextTool=tool,
                           includeUsage=include, partial="")
            tasks.save(db, job, text if draft else None)
        self.pulse += 1
        if not draft:
            self.extra[job["id"]] = extra
            self.pending.append(job)
            self.advance()
        if direct:
            return dict(id=session, turn=turn, job=job["id"])
        return dict(id=job["id"], session=session)

    def advance(self):
        """Called with the app lock held. One FIFO consumer for this profile."""
        if self.paused or self.busy() or not self.pending:
            return
        self.job = self.pending.pop(0)
        self.job.update(started=tasks.now(), state="running", stage="準備中")
        self.worker = threading.Thread(target=self.work, args=(self.location(), self.job), daemon=True)
        self.worker.start()

    def cancel(self, uid):
        if self.busy() and uid == self.job["id"]:
            self.job["stop"] = True
        else:
            job = next((j for j in self.pending if j["id"] == uid), None)
            require(job is not None, "工作已結束。")
            msg = "已取消排隊，未送出請求。"
            with ledger(*self.location()) as db, db.db:
                if job.get("turn"):
                    chat.finish(db, job["chat"], job["turn"], problem=msg)
                tasks.save(db, dict(job, state="cancelled", ended=tasks.now(), error=msg, stage="已取消"))
            self.pending.remove(job)
            self.extra.pop(uid, None)
        self.pulse += 1

    def chat_work(self, db, client, job, soul=""):
        def publish(text):
            with self.lock:
                require(not job["stop"], "已停止接收。")
                job["partial"] = text

        def still_wanted():
            # Reasoning and keep-alive packets carry no text, so publish() never sees them.
            with self.lock:
                require(not job["stop"], "已停止接收。")

        messages = chat.prepare(db, job["chat"], job["turn"], self.key)
        if soul:
            messages.insert(0, {"role": "system", "content": soul})
        client.on_packet = still_wanted
        if job["contextTool"]:
            info = meter.tool_snapshot(db, job["chat"])

            def context_only():
                with self.lock:
                    require(not job["stop"], "已停止接收，不再發送工具結果。")
                    job.update(stage="讀取 Context 用量", tool=True, step=2)
                return info
            client.context_tool = context_only
        client.include_usage = job["includeUsage"]
        with self.lock:
            publish("")
            job.update(stage="正在回覆", step=1)
        return client.chat(messages, stream=job["stream"], publish=publish)

    def work(self, loc, job):
        error, result, answer = "", None, None
        with self.lock:
            extra = self.extra.pop(job["id"], "")
        try:
            with ledger(*loc) as db:
                with self.lock, db.db:
                    tasks.save(db, job)
                    require(not job["stop"], "已停止，尚未送出請求。")
                kind = job["kind"]
                if self.demo:
                    client = Offline(sample(db.get(job["note"])) if kind == "run" else None)
                else:
                    client = Gateway(self.url, self.model, self.key, self.ca)
                    client.on_usage = lambda meta: meter.record(db, kind, job.get("turn"), meta)
                progress = Progress(self, job, client)
                if kind == "chat":
                    answer = self.chat_work(db, client, job, extra)
                    result = job["chat"]
                elif kind == "run":
                    db.run(job["note"], progress, extra)
                    result = job["note"]
                else:
                    result = db.evaluate(progress)[0]
        except Stop as exc:
            error = str(exc)
        except Exception:
            error = "處理中斷，請檢查本機儲存、模型與服務設定。"
        with self.lock:
            if job["kind"] == "chat" and job["stop"]:
                error = "已停止接收。未完成的回覆不會帶入下次對話。"
            job.pop("partial", None)
            stage = "已停止" if error and job["stop"] else "執行失敗" if error else "已完成"
            job.update(state="error" if error else "done", error=error, result=result,
                       stage=stage, ended=tasks.now())
            try:
                with ledger(*loc) as db, db.db:
                    if job["kind"] == "chat":
                        chat.finish(db, job["chat"], job["turn"], None if error else answer, error or None)
                    tasks.save(db, job)
            except (Stop, sqlite3.Error, OSError):
                self.paused = True
                self.warn = "無法儲存結果，已暫停佇列。請檢查本機儲存空間並重新啟動。"
                job.update(state="error", error=self.warn)
            self.pulse += 1
            self.advance()

    def dispatch(self, action, p):
        require(isinstance(p,dict))
        if action=="discover":
            with self.lock:
                require(p.get("rev")==self.rev and p.get("confirm") is True, "工作區已變動，請重新整理。")
                require(not self.demo and self.key, "請先連接模型並輸入金鑰。")
                require(not self.busy(), "請等目前的工作完成。")
                connection=(self.url,self.model,self.key,self.ca)
            probe=meter.discover(*connection)
            with self.lock:
                require(p.get("rev")==self.rev and not self.busy(), "工作區已變動，請重新查詢。")
                with ledger(*self.location()) as db:
                    return dict(window=meter.update(db,probe),matched=probe["matched"])
        with self.lock:
            if action == "progress" and p.get("rev") != self.rev:
                return dict(changed=True)
            if action != "state":
                require(p.get("rev") == self.rev, "工作區已切換，請重新整理頁面。")
            if action == "progress":
                return dict(job=self.job.copy() if self.job else None, pulse=self.pulse)
            if action == "cancel":
                self.cancel(p.get("job"))
                return {}
            if action == "pause":
                require(type(p.get("paused")) is bool)
                self.paused = p["paused"]
                self.pulse += 1
                self.advance()
                return {}
            if (action in ("switch", "configure", "clear", "apply", "rollback")
                    or action in ("send", "run", "evaluate") and p.get("queue") is not True):
                require(not self.unfinished(), "請先完成或取消佇列中的任務。")
            if action == "configure":
                self.configure(p)
                return {}
            if action == "clear":
                if self.saved:
                    settings.save(self.env, key="")
                self.key, self.saved = "", False
                self.change(self.demo)
                return {}
            if action == "switch":
                require(type(p.get("demo")) is bool and (p["demo"] or self.url), "請先完成模型設定。")
                self.change(p["demo"])
                return {}
            with ledger(*self.location()) as db:
                if action == "state":
                    return self.snapshot(db)
                if action=="usage":
                    before=number(p["before"]) if p.get("before") is not None else None
                    rows=meter.rows(db,older=before,limit=51)
                    return dict(window=meter.info(db),rows=rows[:50],more=len(rows)>50)
                if action=="manual":
                    require(not self.demo and "limit" in p,"請先設定模型。")
                    return dict(window=meter.set_manual(db,p["limit"]))
                if action in ("send", "run", "evaluate", "enqueue", "draft"):
                    return self.submit(db, action, p)
                if action == "task":
                    d = tasks.detail(db, p.get("job"))
                    if self.busy() and self.job["id"] == d["id"]:
                        d.update(tasks.summary(self.job))
                    return d
                if action == "discard":
                    with db.db:
                        tasks.discard(db, p.get("job"))
                    self.pulse += 1
                    return {}
                if action in ("session_create", "session_rename"):
                    with db.db:
                        if action == "session_create":
                            i = chat.create(db, p.get("title"), self.key)
                        else:
                            i = number(p.get("id"))
                            chat.lookup(db, i)
                            db.db.execute("UPDATE conversations SET title=? WHERE id=? AND scope=?",
                                          (chat.name(p.get("title"), self.key), i, db.scope))
                    self.pulse += 1
                    return dict(id=i)
                if action == "thread":
                    current = {j["turn"] for j in self.unfinished() if j.get("turn")}
                    return meter.attach(db, chat.read(db, number(p.get("id")), current))
                if action == "remove_thread":
                    require(p.get("confirm") is True, "請確認要刪除的對話。")
                    i = number(p.get("id"))
                    require(not any(j["session"] == i for j in self.unfinished()),
                            "請先完成或取消此工作階段的任務。")
                    with db.db:
                        db.db.execute("BEGIN IMMEDIATE")
                        chat.delete(db, i, p.get("last"))
                        tasks.detach(db, i)
                    self.pulse += 1
                    if self.job and self.job.get("chat")==i:
                        self.job = None
                    return {}
                if action in ("note", "export"):
                    i = number(p.get("id"))
                    n = db.get(i)
                    marked = checks(db, i)
                    if action == "note":
                        return dict(**n,id=i,marked=marked,sample=sample(n) is not None)
                    body = report(n)
                    if self.demo:
                        body = "> 離線示範工作區。範例為預設回覆，未呼叫模型。\n\n" + body
                    listing = "、".join("C"+str(c) for c in marked) or "尚無"
                    return {"text": body + "\n## 人工覆核\n\n已檢視的命題　" + listing + "\n"}
                if action == "trial":
                    i = number(p.get("id"))
                    for j, base, exp in db.trials():
                        if j == i:
                            return exp
                    raise Stop("查無指定的實驗。")
                if action == "mark":
                    save_check(db, number(p.get("id")), number(p.get("claim")), p.get("value"))
                    return {}
                if action == "create":
                    require(type(p.get("creative")) is bool)
                    doc = document(p.get("doc"))
                    require(len(self.key)<8 or self.key not in encode(doc), "內容疑似包含目前金鑰，已停止儲存。")
                    return {"id":db.create(doc,p["creative"])}
                if action == "import":
                    raw = p.get("text")
                    require(isinstance(raw,str) and len(raw.encode()) <= 131072, "檔案必須小於 128 KiB。")
                    try:
                        d = strict_json(raw.lstrip("\ufeff"))
                        encode(d).encode()
                    except (ValueError, RecursionError):
                        raise Stop("JSON 格式錯誤或鍵名重複。") from None
                    return document(d)
                if action in ("apply", "rollback"):
                    require(p.get("confirm") is True and p.get("version")==db.active()[0],
                            "版本已變動，請重新檢查。")
                    v = db.apply(number(p.get("id"))) if action == "apply" else db.rollback()
                    self.rev = secrets.token_hex(8)
                    return {"version":v}
        raise Stop("未支援的請求。")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(15)

    def respond(self, code, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = encode(body).encode()
        try:
            self.send_response(code)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "same-origin")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; "
                             "img-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass

    def local(self):
        return self.headers.get_all("Host")==[self.server.host]

    def do_GET(self):
        if not self.local() or self.path not in ASSETS:
            return self.respond(404,{})
        name, mime = ASSETS[self.path]
        body = (ROOT/"ui"/name).read_bytes()
        if name=="index.html":
            body = body.replace(b"__NONCE__", self.server.app.token.encode())
        self.respond(200,body,mime)

    def do_POST(self):
        token = self.headers.get("X-Notes-Token", "")
        if not (self.local() and self.headers.get_all("Origin")==["http://"+self.server.host]
                and token.isascii() and hmac.compare_digest(token,self.server.app.token)
                and self.headers.get_content_type()=="application/json" and self.path.startswith("/api/")):
            return self.respond(403, {"error":"工作階段已失效，請重新整理頁面。"})
        try:
            require(not self.headers.get("Transfer-Encoding") and len(self.headers.get_all("Content-Length",[]))==1)
            size = int(self.headers["Content-Length"])
            require(0 < size <= 300000, "傳送內容太大。")
            p = strict_json(self.rfile.read(size).decode())
            encode(p).encode()
            result = self.server.app.dispatch(self.path[5:], p)
            self.respond(200,result)
        except Stop as exc:
            self.respond(400, {"error":str(exc)})
        except (ValueError, TypeError, RecursionError, OverflowError):
            self.respond(400, {"error":"無法讀取請求，請檢查各欄位。"})
        except Exception:
            self.respond(500, {"error":"本機操作失敗，請檢查檔案與資料庫。"})


def server(home, port, env=None):
    app = App(home, env)
    httpd = ThreadingHTTPServer(("127.0.0.1",port), Handler)
    httpd.app = app
    httpd.host = "127.0.0.1:" + str(httpd.server_port)
    return httpd


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description="Hybrid Notes 本機 Web UI")
    cli.add_argument("--port", type=int, default=8765, help="本機連接埠，0 表示自動選取")
    cli.add_argument("--no-open", action="store_true", help="不自動開啟瀏覽器")
    args = cli.parse_args()
    if not 0 <= args.port < 65536:
        cli.error("連接埠範圍為 0 到 65535。")
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (HOME/"session.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Hybrid Notes 執行中，請先關閉其他命令列或 Web 實例。")
        try:
            httpd = server(HOME,args.port,settings.location())
        except (OSError, sqlite3.Error):
            raise SystemExit("無法開啟資料庫或連接埠。請檢查權限或用 --port 0 重試。")
        with httpd:
            url = "http://"+httpd.host+"/#tasks"
            print("Hybrid Notes · 本機網頁", url, "\n按 Ctrl+C 停止。", flush=True)
            if not args.no_open:
                threading.Timer(.3,webbrowser.open,args=(url,)).start()
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                print("\n已停止服務，已提交的紀錄會保留。")


if __name__ == "__main__":
    main()
