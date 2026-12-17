"""Token accounting for Hybrid Notes. Persist counts, never raw API responses."""
import http.client
import re
import ssl
from urllib.parse import quote, urlsplit

from gateway import Stop, endpoint, explain, model_name, strict_json

FIELDS = ("max_model_len","context_length","context_window","context_window_tokens",
          "max_context_length","max_context_window","max_seq_len")
GROUPS = ("","model_info","metadata","capabilities","config")
MAX_VALUE = 10**12


def count(value):
    return value if type(value) is int and 0 <= value <= MAX_VALUE else None


def usage(raw):
    src = raw if isinstance(raw,dict) else {}
    def get(primary,alternate):
        v = count(src.get(primary))
        return count(src.get(alternate)) if v is None else v
    prompt = get("prompt_tokens","input_tokens")
    completion = get("completion_tokens","output_tokens")
    total = count(src.get("total_tokens"))
    derived = total is None and prompt is not None and completion is not None
    if derived:
        total = prompt+completion
    return dict(prompt=prompt,completion=completion,total=total,derived=derived)


def parse_model(obj,model):
    if not isinstance(obj,dict) or obj.get("error") or obj.get("success") is False:
        return None
    cards = obj.get("data",[obj])
    if isinstance(cards,dict):
        cards=[cards]
    if not isinstance(cards,list):
        return None
    matches=[c for c in cards if isinstance(c,dict) and c.get("id")==model]
    if len(matches)!=1:
        return None
    card=matches[0]
    for group in GROUPS:
        item = card.get(group) if group else card
        if not isinstance(item,dict):
            continue
        for field in FIELDS:
            value=item.get(field)
            if isinstance(value,str) and re.fullmatch("[0-9]{1,12}",value):
                value=int(value)
            if count(value):
                return dict(limit=value,field=(group+"." if group else "")+field)
    return dict(limit=None,field="")


def discover(url,model,key):
    """Only the selected Gateway, no redirects, no probing with prompts."""
    u=urlsplit(endpoint(url))
    model=model_name(model)
    base=u.path.removesuffix("/chat/completions")+"/models"
    routes=[(base,"models")]
    if all(x not in ("",".","..") for x in model.split("/")):
        routes.insert(0,(base+"/"+quote(model,safe=""),"models/{id}"))
    matched=False
    for path,kind in routes:
        conn = (http.client.HTTPSConnection(u.hostname,u.port,timeout=10,context=ssl.create_default_context())
                if u.scheme=="https" else http.client.HTTPConnection(u.hostname,u.port,timeout=10))
        try:
            conn.request("GET",path,headers={"Accept":"application/json","Authorization":"Bearer "+key})
            res=conn.getresponse()
            if res.status in (404,405,501):
                continue
            if res.status!=200:
                raise Stop(f"查詢模型資料收到 HTTP {res.status}，未變更現有設定。")
            raw=res.read(4194305)
            if len(raw)>4194304:
                raise Stop("模型清單超過 4 MiB，請手動設定上限。")
            try:
                obj=strict_json(raw.decode("utf-8"))
            except (ValueError,RecursionError):
                continue
            if isinstance(obj,dict) and (obj.get("error") or obj.get("success") is False):
                raise Stop("模型資訊 API 回傳錯誤，未更新上限。")
            result=parse_model(obj,model)
            if result:
                matched=True
                if result["limit"]:
                    return dict(**result,route=kind,matched=True)
        except TimeoutError:
            raise Stop("模型資訊 API 連線逾時，請檢查位址、VPN 與防火牆。") from None
        except (OSError,http.client.HTTPException,UnicodeError,ValueError) as exc:
            raise Stop("模型資訊 API："+explain(exc,url)) from None
        finally:
            conn.close()
    return dict(limit=None,field="",route="",matched=matched)


def initialize(store):
    store.db.executescript("""
      CREATE TABLE IF NOT EXISTS model_windows(
        scope TEXT PRIMARY KEY, api_limit INTEGER, source TEXT, checked TEXT, manual INTEGER);
      CREATE TABLE IF NOT EXISTS api_usage(
        id INTEGER PRIMARY KEY AUTOINCREMENT, scope TEXT NOT NULL,
        kind TEXT NOT NULL, turn INTEGER, via_tool INTEGER NOT NULL, streaming INTEGER NOT NULL,
        prompt INTEGER, completion INTEGER, total INTEGER, derived INTEGER NOT NULL,
        window_size INTEGER, source TEXT, ok INTEGER NOT NULL, stamp TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
      CREATE INDEX IF NOT EXISTS usage_scope ON api_usage(scope,id);
      CREATE INDEX IF NOT EXISTS usage_turn ON api_usage(scope,turn);
    """)


def info(store):
    row=store.db.execute("SELECT api_limit,source,checked,manual FROM model_windows WHERE scope=?",
                         (store.scope,)).fetchone()
    api,field,checked,manual=row or (None,None,None,None)
    return dict(limit=api or manual,source=field if api else "manual" if manual else "",
                checked=checked,api=api,manual=manual)


def update(store,result):
    source=result["route"]+" · "+result["field"] if result["limit"] else ""
    with store.db:
        store.db.execute("""INSERT INTO model_windows(scope,api_limit,source,checked)
         VALUES(?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(scope) DO UPDATE SET
         api_limit=excluded.api_limit,source=excluded.source,checked=excluded.checked""",
         (store.scope,result["limit"],source))
    return info(store)


def set_manual(store,limit):
    if limit is not None and not count(limit):
        raise Stop("請輸入正整數 token 數量，或留空移除手動設定。")
    with store.db:
        store.db.execute("""INSERT INTO model_windows(scope,manual) VALUES(?,?)
            ON CONFLICT(scope) DO UPDATE SET manual=excluded.manual""",(store.scope,limit))
    return info(store)


def record(store,kind,turn,meta):
    u=usage(meta.get("usage"))
    cfg=info(store)
    with store.db:
        store.db.execute("""INSERT INTO api_usage
            (scope,kind,turn,via_tool,streaming,prompt,completion,total,derived,window_size,source,ok)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (store.scope,kind,turn,bool(meta.get("tool")),bool(meta.get("stream")),u["prompt"],
             u["completion"],u["total"],u["derived"],cfg["limit"],cfg["source"],bool(meta.get("ok"))))


def rows(store,thread=None,older=None,limit=50,turn=None):
    sql="""SELECT id,kind,turn,via_tool,streaming,prompt,completion,total,derived,window_size,source,ok,stamp
           FROM api_usage WHERE scope=?"""
    args=[store.scope]
    if thread is not None:
        sql+=" AND turn IN (SELECT id FROM chat_turns WHERE chat=?)"
        args.append(thread)
    if turn is not None:
        sql+=" AND turn=?"
        args.append(turn)
    if older is not None:
        sql+=" AND id<?"
        args.append(older)
    sql+=" ORDER BY id DESC"
    if limit:
        sql+=" LIMIT ?"
        args.append(limit)
    cur=store.db.execute(sql,args)
    keys=[c[0] for c in cur.description]
    return [dict(zip(keys,r)) for r in cur]


def attach(store,conversation):
    by_id={t["id"]:t for t in conversation["turns"]}
    for t in by_id.values():
        t["usage"]=[]
    for rec in reversed(rows(store,conversation["id"],limit=None)):
        by_id[rec["turn"]]["usage"].append(rec)
    return conversation


def tool_snapshot(store,thread):
    cfg=info(store)
    prior=rows(store,thread,limit=1)
    return {"context_window_tokens":cfg["limit"],"source":cfg["source"] or None,
            "last_request":({k:prior[0][k] for k in ("prompt","completion","total","derived","ok")}
                           if prior else None),
            "note":"Only the prior request in this conversation. Null means unknown. No current final total yet."}
