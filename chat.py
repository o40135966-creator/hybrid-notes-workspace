"""Per-model conversation data, kept apart from note claims and RSI evaluation."""
import re

from gateway import Stop
from review import line

MAX_PROMPT = 8000
MAX_PAIRS = 8
CONTEXT_CHARS = 16000


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        scope TEXT NOT NULL,
        title TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS chat_turns (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        chat INTEGER NOT NULL REFERENCES conversations(id),
        question TEXT NOT NULL,
        answer TEXT,
        problem TEXT,
        used INTEGER NOT NULL,
        created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS turns_by_thread ON chat_turns(chat, id);
    CREATE INDEX IF NOT EXISTS chats_by_profile ON conversations(scope, id);
    """)


def listing(store):
    rows = store.db.execute("""
        SELECT c.id, c.title, coalesce(max(t.id),0), count(t.answer), coalesce(max(t.created),'')
        FROM conversations c LEFT JOIN chat_turns t ON t.chat=c.id
        WHERE c.scope=? GROUP BY c.id ORDER BY max(t.id) DESC, c.id DESC
    """,(store.scope,))
    return [dict(id=i, title=title, last=last, count=count, updated=stamp)
            for i,title,last,count,stamp in rows]


def name(value, key):
    if not line(value, 100):
        raise Stop("請輸入 1 至 100 字的單行名稱。")
    if len(key) >= 8 and key in value:
        raise Stop("請移除名稱中的 API Key。")
    return value.strip()


def create(store, title, key):
    return store.db.execute("INSERT INTO conversations(scope,title) VALUES(?,?)",
                            (store.scope, name(title, key))).lastrowid


def lookup(store, thread):
    if type(thread) is not int or not 0 < thread < 2**63:
        raise Stop("對話編號無效。")
    row = store.db.execute("SELECT title FROM conversations WHERE scope=? AND id=?",
                           (store.scope,thread)).fetchone()
    if row is None:
        raise Stop("此工作區沒有這段對話，請重新整理。")
    return row[0]


def read(store, thread, current=None):
    title = lookup(store,thread)
    turns = []
    for i,q,a,err,used,stamp in store.db.execute("""
            SELECT id,question,answer,problem,used,created FROM chat_turns WHERE chat=? ORDER BY id
            """, (thread,)):
        pending = (i in current if isinstance(current, set) else i == current) and a is None and not err
        if a is None and not err and not pending:
            err = "上次回覆未完成。可以編輯問題後重新傳送。"
        turns.append(dict(id=i,question=q,answer=a,problem=err,used=used,created=stamp,pending=pending))
    return dict(id=thread,title=title,turns=turns,last=turns[-1]["id"] if turns else 0)


def messages_for(store, thread, text, before=2**63-1):
    pairs = []
    left = CONTEXT_CHARS - len(text)
    if thread:
        for question,answer in store.db.execute("""
                SELECT question, answer FROM chat_turns
                WHERE chat=? AND id<? AND answer IS NOT NULL ORDER BY id DESC LIMIT ?""", (thread,before,MAX_PAIRS)):
            size = len(question)+len(answer)
            if size > left:
                break
            left -= size
            pairs.append((question,answer))
    messages = []
    for question,answer in reversed(pairs):
        messages.extend([{"role":"user","content":question},{"role":"assistant","content":answer}])
    messages.append({"role":"user","content":text})
    return messages


def validate(prompt, key):
    if not isinstance(prompt,str) or not 1 <= len(prompt.strip()) <= MAX_PROMPT or "\x00" in prompt:
        raise Stop("請輸入 1 至 8000 字的訊息。")
    prompt = prompt.strip()
    if len(key)>=8 and key in prompt:
        raise Stop("請從訊息中移除 API Key。內容未儲存或送出。")
    return prompt


def begin(store, thread, expected, prompt, key):
    """Caller owns the transaction that inserts the job and its pending turn."""
    prompt = validate(prompt, key)
    if thread is None:
        if type(expected) is not int or expected != 0:
            raise Stop("請重新整理後再開始對話。")
        thread = create(store, re.sub(r"\s+"," ",prompt)[:42], key)
    else:
        lookup(store,thread)
        last = store.db.execute("SELECT coalesce(max(id),0) FROM chat_turns WHERE chat=?",
                                (thread,)).fetchone()[0]
        if last != expected or type(expected) is not int:
            raise Stop("這段對話已有新訊息，請重新整理後再傳送。")
    turn = store.db.execute("INSERT INTO chat_turns(chat, question, used) VALUES(?,?,0)",
                            (thread,prompt)).lastrowid
    return thread, turn


def prepare(store, thread, turn, key):
    # Rebuild the context when the worker starts, after earlier queued turns have finished.
    lookup(store, thread)
    row = store.db.execute("SELECT question FROM chat_turns WHERE chat=? AND id=? AND answer IS NULL "
                           "AND problem IS NULL", (thread, turn)).fetchone()
    if row is None:
        raise Stop("這則訊息已處理。")
    messages = messages_for(store, thread, row[0], before=turn)
    if len(key)>=8 and any(key in msg["content"] for msg in messages):
        raise Stop("近期對話疑似包含本次 API Key，請另開新對話。")
    with store.db:
        store.db.execute("UPDATE chat_turns SET used=? WHERE id=?", (len(messages)//2, turn))
    return messages


def finish(store, thread, turn, answer=None, problem=None):
    lookup(store,thread)
    row=store.db.execute("""
            UPDATE chat_turns SET answer=?, problem=?
            WHERE id=? AND chat=? AND answer IS NULL AND problem IS NULL""",
            (answer,problem,turn,thread))
    if row.rowcount != 1:
        raise Stop("這則訊息已處理。")


def delete(store, thread, expected):
    lookup(store,thread)
    last = store.db.execute("SELECT coalesce(max(id),0) FROM chat_turns WHERE chat=?",(thread,)).fetchone()[0]
    if last != expected:
        raise Stop("對話已有更新，請重新檢查。")
    store.db.execute("DELETE FROM api_usage WHERE scope=? AND turn IN "
                     "(SELECT id FROM chat_turns WHERE chat=?)",(store.scope,thread))
    store.db.execute("DELETE FROM chat_turns WHERE chat=?",(thread,))
    store.db.execute("DELETE FROM conversations WHERE id=? AND scope=?",(thread,store.scope))
