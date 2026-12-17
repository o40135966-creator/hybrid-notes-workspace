"""SQLite task history. Store references to turns, notes and trials, never a client or key."""
import secrets
from datetime import datetime, timezone

from gateway import Stop, encode, strict_json
import chat
import meter
from review import ROOT, line, read_json


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS jobs (
            seq INTEGER PRIMARY KEY AUTOINCREMENT,
            scope TEXT NOT NULL, uid TEXT NOT NULL UNIQUE, session INTEGER,
            status TEXT NOT NULL, detail TEXT NOT NULL, draft TEXT
        );
        CREATE INDEX IF NOT EXISTS job_history ON jobs(scope,seq);
        CREATE INDEX IF NOT EXISTS session_jobs ON jobs(scope,session);
        CREATE TABLE IF NOT EXISTS examples_loaded (scope TEXT PRIMARY KEY);
    """)


def templates(path=ROOT / "templates.json"):
    """User-editable prompts for the dispatch form. Returns (items, warning)."""
    if not path.exists():
        return [], ""
    try:
        data = read_json(path)
        if not isinstance(data, list) or len(data) > 60:
            raise ValueError
        items = []
        for t in data:
            t = {"kind": "chat", **t}
            if (set(t) != {"kind", "group", "title", "text"} or t["kind"] not in ("chat", "run") or not line(t["group"], 40) or not line(t["title"], 60)
                    or not isinstance(t["text"], list) or not all(isinstance(x, str) for x in t["text"])):
                raise ValueError
            text = "\n".join(t["text"]).strip()
            if not 1 <= len(text) <= (chat.MAX_PROMPT if t["kind"] == "chat" else 2000):
                raise ValueError
            items.append(dict(kind=t["kind"], group=t["group"], title=t["title"], text=text))
        if len({(t["kind"], t["title"]) for t in items}) != len(items):
            raise ValueError
        return items, ""
    except (Stop, ValueError, TypeError):
        return [], "無法載入 templates.json，請檢查格式。其他功能不受影響。"


def template(kind, title):
    for t in templates()[0]:
        if t["kind"] == kind and t["title"] == title:
            return t["text"]
    raise Stop("找不到選定的 prompt 模板，請重新選擇。")


def make(kind, title, session, total, note=None):
    return dict(id=secrets.token_hex(12), kind=kind, title=title, session=session,
                note=note, created=now(), started=None, ended=None, total=total,
                state="queued", stage="等待執行", step=0, stop=False, result=None, error="")


def summary(job):
    # Stream previews are volatile. Keep task logs small, including for long answers.
    result = {k: v for k, v in job.items() if k != "partial"}
    if result["state"] == "error" and result["stop"]:
        result["state"] = "cancelled"
    return result


def save(store, job, draft=None):
    data = summary(job)
    store.db.execute("""
        INSERT INTO jobs(scope,uid,session,status,detail,draft) VALUES(?,?,?,?,?,?)
        ON CONFLICT(uid) DO UPDATE SET status=excluded.status, detail=excluded.detail,
            session=excluded.session,draft=excluded.draft WHERE jobs.scope=excluded.scope
    """, (store.scope, job["id"], job["session"], data["state"], encode(data), draft))


def get(store, uid):
    if not isinstance(uid, str):
        raise Stop("請選擇任務。")
    row = store.db.execute("SELECT detail,draft FROM jobs WHERE scope=? AND uid=?",
                           (store.scope, uid)).fetchone()
    if not row:
        raise Stop("這個工作區找不到指定的任務，請重新整理。")
    return strict_json(row[0]), row[1]


def listing(store, live):
    rows = store.db.execute("SELECT detail FROM jobs WHERE scope=? ORDER BY seq DESC", (store.scope,))
    jobs = [strict_json(row[0]) for row in rows]
    if live and live["state"] == "running":
        jobs = [summary(live) if x["id"] == live["id"] else x for x in jobs]
    waiting = [j for j in reversed(jobs) if j["state"] == "queued"]
    for position, job in enumerate(waiting, 1):
        job["position"] = position
    return jobs


def detail(store, uid):
    job, text = get(store, uid)
    if job["kind"] == "chat":
        if job.get("turn"):
            row = store.db.execute("""SELECT question,answer,used FROM chat_turns
                WHERE chat=? AND id=?""", (job["session"], job["turn"])).fetchone()
            if row:
                text, job["answer"], job["used"] = row
                job["usage"] = meter.rows(store, turn=job["turn"])
        job["text"] = text
    elif job["note"]:
        n = store.get(job["note"])
        job["claims"] = n["doc"]["claims"]
        job["rows"] = n["rows"]
        job["ideas"] = len(n["ideas"])
    elif job["result"]:
        row = store.db.execute("SELECT body FROM trials WHERE scope=? AND id=?",
                               (store.scope, job["result"])).fetchone()
        if row:
            exp = strict_json(row[0])
            job["card"] = exp["card"]
            job["scores"] = [dict(title=t["title"], before=sum(t["before"]), after=sum(t["after"]),
                                  count=len(t["before"])) for t in exp["results"]]
    return job


def discard(store, uid):
    job, _ = get(store, uid)
    if job["state"] != "draft":
        raise Stop("這項任務已下發，請重新整理。")
    store.db.execute("DELETE FROM jobs WHERE scope=? AND uid=?", (store.scope, uid))


def detach(store, session):
    # Remove tasks containing conversation data. Independent notes and trials stay intact.
    sql = "SELECT detail FROM jobs WHERE scope=? AND session=?"
    for (body,) in store.db.execute(sql, (store.scope, session)).fetchall():
        job = strict_json(body)
        if job["kind"] == "chat":
            store.db.execute("DELETE FROM jobs WHERE scope=? AND uid=?", (store.scope, job["id"]))
        else:
            job["session"] = None
            save(store, job)


def recover(store):
    """Only at service startup, under the single-instance lock. No implicit paid replays."""
    with store.db:
        rows = store.db.execute("SELECT detail FROM jobs WHERE status IN ('running','queued')").fetchall()
        for (body,) in rows:
            job = strict_json(body)
            msg = "本機服務已重啟，未自動重送。請先檢查上次結果。"
            job.update(state="interrupted", ended=now(), error=msg, stage="服務中斷")
            if job.get("turn"):
                store.db.execute("UPDATE chat_turns SET problem=? WHERE id=? AND chat=? AND answer IS NULL "
                                 "AND problem IS NULL", (msg, job["turn"], job["session"]))
            store.db.execute("UPDATE jobs SET detail=?,status=? WHERE uid=?",
                             (encode(job), job["state"], job["id"]))


def seed(store, sample):
    """Add real links to the existing offline examples once. No background processing."""
    with store.db:
        if not store.db.execute("INSERT OR IGNORE INTO examples_loaded VALUES(?)", (store.scope,)).rowcount:
            return
        sessions = [chat.create(store, title, "") for title in ("活動成效分析", "社區研究", "圖書館專案")]
        examples = {sample(n): (i, n) for i, n in store.notes() if sample(n) is not None}
        for idx in (3, 1, None, 0, 2):
            if idx is None:
                job = make("evaluate", "比較新舊提示規則", sessions[0], 7)
                job.update(state="draft", stage="待下發")
            elif idx in examples:
                i, n = examples[idx]
                done = len(n["rows"]) == len(n["doc"]["claims"]) and (not n["creative"] or n["ideas"])
                job = make("run", n["doc"]["title"], sessions[[0,1,2,0][idx]], 1, note=i)
                if done:
                    job.update(state="done", result=i, stage="既有範例", step=1, ended=now())
                else:
                    job.update(state="draft", stage="待下發")
            else:
                continue
            job["sample"] = True
            save(store, job)
