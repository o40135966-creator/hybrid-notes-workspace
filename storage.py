"""One local ledger per user. A profile pins the model, gateway and rule vocabulary."""
import hashlib
import os
import sqlite3
import tempfile
from pathlib import Path

from gateway import Budget, Stop, encode, strict_json
from review import (CARDS, RULES, IDEAS, brainstorm, check, document, eligible,
                    experiment, fingerprint, suite)


def profile(url, model):
    return hashlib.sha256(encode([url, model, RULES, IDEAS, CARDS]).encode()).hexdigest()


def atomic_write(path, body):
    path = Path(path)
    tmp = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False)
    try:
        with tmp:
            tmp.write(body)
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def status(n):
    count, total = len(n["rows"]), len(n["doc"]["claims"])
    if count < total:
        return f"待核對 {total-count}/{total}"
    if n["creative"] and not n["ideas"]:
        return "核對完成，待聯想"
    return "已覆蓋，待人工確認"


def report(n):
    d = n["doc"]
    lines = ["# 文件核對紀錄", "", "    " + d["title"], "",
             f"狀態　{status(n)}", "", "規則　" + ("、".join(n["cards"]) or "基礎版"),
             "", "## 資料來源", ""]
    for i, src in enumerate(d["sources"], 1):
        lines.append(f"    S{i}  {src}")
    lines += ["", "## 命題覆蓋", "", "以下是模型判斷。編號已由程式核對，語意仍需人工確認。", ""]
    by_id = {r["id"]: r for r in n["rows"]}
    for i, claim in enumerate(d["claims"], 1):
        r = by_id.get(i)
        label = r["label"] if r else "待核對"
        lines.append(f"    C{i}  [{label}] {claim}")
        if r:
            for j in r["refs"]:
                lines.append(f"        S{j}  {d['sources'][j-1]}")
    if n["creative"]:
        lines += ["", "## 聯想與推測（未驗證）", ""]
        if not n["ideas"]:
            lines.append("尚未產出。")
        for idea in n["ideas"]:
            lines += [f"    {idea['kind']}（S{idea['ref']}）  {idea['idea']}", "    限制  " + idea["limit"], ""]
    if n["problem"]:
        lines += ["", "最近一次暫停原因　" + n["problem"]]
    return "\n".join(lines) + "\n"


def trial_text(index, exp):
    lines = [f"實驗 #{index}　基準 {'、'.join(exp['base']) or '基礎版'}",
             f"新增 {exp['card']}　{CARDS[exp['card']]}"]
    for i, t in enumerate(exp["results"]):
        old, new = t["before"], t["after"]
        label = "保留" if i else "開發"
        plus = [str(j) for j, (a, b) in enumerate(zip(old, new), 1) if b and not a]
        minus = [str(j) for j, (a, b) in enumerate(zip(old, new), 1) if a and not b]
        lines.append(f"  {label} · {t['title']}　{sum(old)} → {sum(new)} / {len(old)}"
                     f"　進步題號 {','.join(plus) or '無'}　退步題號 {','.join(minus) or '無'}")
    lines.append("符合人工審閱門檻" if eligible(exp) else "未通過，維持原版")
    return "\n".join(lines)


class Store:
    def __init__(self, home, scope):
        self.home, self.scope = home, scope
        home.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(home / "ledger.sqlite3")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY, scope TEXT, digest TEXT, body TEXT, UNIQUE(scope,digest));
        CREATE TABLE IF NOT EXISTS trials (
            id INTEGER PRIMARY KEY, scope TEXT, version INTEGER, body TEXT,
            created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS versions (
            id INTEGER PRIMARY KEY, scope TEXT, parent INTEGER, cards TEXT, trial INTEGER,
            created TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS actions (
            id INTEGER PRIMARY KEY, scope TEXT, target INTEGER, reason TEXT,
            created TEXT DEFAULT CURRENT_TIMESTAMP);
        """)

    def close(self):
        self.db.close()

    def active(self):
        row = self.db.execute("SELECT target FROM actions WHERE scope=? ORDER BY id DESC LIMIT 1",
                              (self.scope,)).fetchone()
        v = row[0] if row else 0
        if v == 0:
            return 0, []
        text, = self.db.execute("SELECT cards FROM versions WHERE scope=? AND id=?", (self.scope, v)).fetchone()
        return v, strict_json(text)

    def create(self, doc, creative):
        document(doc)
        version, cards = self.active()
        n = dict(doc=doc, creative=creative, cards=cards, version=version, rows=[], ideas=[], problem="")
        digest = hashlib.sha256(encode([doc["title"], doc["sources"], doc["claims"], creative, version]).encode()).hexdigest()
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO notes(scope,digest,body) VALUES(?,?,?)",
                            (self.scope, digest, encode(n)))
            return self.db.execute("SELECT id FROM notes WHERE scope=? AND digest=?",
                                   (self.scope, digest)).fetchone()[0]

    def notes(self):
        return [(i, strict_json(body)) for i, body in self.db.execute(
            "SELECT id,body FROM notes WHERE scope=? ORDER BY id DESC", (self.scope,))]

    def get(self, i):
        row = self.db.execute("SELECT body FROM notes WHERE scope=? AND id=?", (self.scope, i)).fetchone()
        if row is None:
            raise Stop("這個模型設定下找不到指定筆記。")
        return strict_json(row[0])

    def save(self, i, n):
        with self.db:
            self.db.execute("UPDATE notes SET body=? WHERE id=? AND scope=?", (encode(n), i, self.scope))

    def run(self, i, client, extra=""):
        n = self.get(i)
        bot = Budget(client, 2 if n["creative"] else 1)
        d = n["doc"]
        n["problem"] = ""
        try:
            if len(n["rows"]) < len(d["claims"]):
                rows = check(bot, d, n["cards"], [r["id"] for r in n["rows"]], extra)
                n["rows"] = sorted(n["rows"] + rows, key=lambda r: r["id"])
                self.save(i, n)
                if len(n["rows"]) != len(d["claims"]):
                    raise Stop("部分命題缺答，已保存有效項目。續跑時只送出未答命題。")
            if n["creative"] and not n["ideas"]:
                n["ideas"] = brainstorm(bot, d, n["rows"])
                self.save(i, n)
        except Stop as e:
            n["problem"] = str(e)
            self.save(i, n)
            raise
        return n

    def export(self, i):
        path = self.home / f"note-{i}.md"
        atomic_write(path, report(self.get(i)))
        return path

    def trials(self):
        return [(i, v, strict_json(b)) for i, v, b in self.db.execute(
            "SELECT id,version,body FROM trials WHERE scope=? ORDER BY id DESC", (self.scope,))]

    def evaluate(self, client):
        version, active = self.active()
        data = suite()
        past = [e["card"] for _, v, e in self.trials() if v == version and e["fingerprint"] == fingerprint(data)]
        exp = experiment(Budget(client, 7), active, past, data)
        with self.db:
            i = self.db.execute("INSERT INTO trials(scope,version,body) VALUES(?,?,?)",
                                (self.scope, version, encode(exp))).lastrowid
        return i, exp

    def candidate(self, i):
        version, active = self.active()
        for j, v, e in self.trials():
            if j != i:
                continue
            if not eligible(e):
                raise Stop("分數未達門檻，不能套用。")
            if v != version or active != e["base"] or e["fingerprint"] != fingerprint(suite()):
                raise Stop("基準版本或題庫已變更，請重新評估。")
            return e
        raise Stop("查無此實驗。")

    def apply(self, i):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            exp = self.candidate(i)
            v, old = self.active()
            new = self.db.execute("INSERT INTO versions(scope,parent,cards,trial) VALUES(?,?,?,?)",
                                  (self.scope, v, encode(old + [exp["card"]]), i)).lastrowid
            self.db.execute("INSERT INTO actions(scope,target,reason) VALUES(?,?,?)",
                            (self.scope, new, f"人工套用實驗 #{i}"))
        return new

    def rollback(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            v, _ = self.active()
            if not v:
                raise Stop("目前使用基礎版。")
            parent, = self.db.execute("SELECT parent FROM versions WHERE scope=? AND id=?", (self.scope, v)).fetchone()
            self.db.execute("INSERT INTO actions(scope,target,reason) VALUES(?,?,?)",
                            (self.scope, parent, f"從 v{v} 回滾"))
        return parent

    def history(self):
        return list(self.db.execute("SELECT created,target,reason FROM actions WHERE scope=? ORDER BY id DESC",
                                    (self.scope,)))
