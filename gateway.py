"""Chat Completions adapter for an explicitly selected Chat Completions endpoint."""
import errno
import getpass
import hashlib
import http.client
import json
import os
import re
import socket
import ssl
import sys
import time
import warnings
from pathlib import Path
from urllib.parse import urlsplit


class Stop(Exception):
    """Only fixed messages or local validation errors should reach the display."""


class FormatError(Stop):
    pass


class Expired(Stop):
    """The elapsed allowance for one request ran out."""
    def __init__(self):
        super().__init__(f"單次請求超過 {REQUEST_LIMIT} 秒上限，已停止接收，未自動重送。")


SOCKET_WAIT = 90      # longest silence while waiting for the next bytes
REQUEST_LIMIT = 600   # total time for one request, including keep-alive packets
USAGE_WAIT = 5        # after finish_reason=stop, only the usage packet is missing


def ca_path(raw):
    """Relative paths start at the project folder, not at the current directory."""
    return Path(__file__).resolve().parent / Path(raw).expanduser()


def ca_data(raw):
    """Return PEM text for the chosen certificate file. DER files are converted."""
    try:
        with ca_path(raw).open("rb") as f:
            data = f.read(1048577)
    except (OSError, ValueError, RuntimeError):
        raise Stop("讀不到憑證檔，請檢查路徑與讀取權限。") from None
    if b"PRIVATE KEY" in data:
        raise Stop("這個檔案含有私鑰。請改用只含憑證的 .crt，私鑰應只留在 Gateway。")
    try:
        if len(data) > 1048576:
            raise ValueError
        blocks = re.findall(r"-----BEGIN CERTIFICATE-----.+?-----END CERTIFICATE-----", data.decode("latin-1"), re.S)
        pem = "\n".join(blocks) if blocks else ssl.DER_cert_to_PEM_cert(data)
        ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_verify_locations(cadata=pem)
        return pem
    except (ValueError, ssl.SSLError):
        raise Stop("憑證檔格式不符，請使用 PEM 或 DER 格式的 .crt、.cer 或 .pem。") from None


def ca_fingerprint(raw):
    first = ca_data(raw).split("-----END CERTIFICATE-----")[0] + "-----END CERTIFICATE-----"
    digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(first.strip())).hexdigest().upper()
    return ":".join(digest[i:i+2] for i in range(0, 64, 2))


def tls_context(ca=""):
    """System trust plus one chosen certificate. Chain, dates and host name are always checked."""
    context = ssl.create_default_context()
    if ca:
        context.load_verify_locations(cadata=ca_data(ca))
        # Accept the server certificate itself, not only its root. Python 3.13 also began to
        # refuse private certificates that lack optional extensions, so use the earlier rule.
        context.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
        context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return context


def explain(exc, url):
    """Name the likely cause with fixed text. Never echo server data."""
    u = urlsplit(url)
    where = f"{u.hostname}:{u.port or (443 if u.scheme == 'https' else 80)}"
    if isinstance(exc, ssl.SSLCertVerificationError):
        if exc.verify_code in (62, 64):
            return f"TLS 憑證與 {u.hostname} 不符。請改用憑證上的名稱或 IP，或重新簽發憑證。"
        if exc.verify_code in (9, 10):
            return "TLS 憑證尚未生效或已過期。請檢查憑證日期與本機時間。"
        return "TLS 憑證不受信任，可能是自簽憑證。請在「模型設定」的憑證檔填入 Gateway 的 .crt 路徑。"
    if isinstance(exc, ssl.SSLError):
        return f"{where} 無法建立 TLS 連線。這個連接埠可能只提供 HTTP，請檢查網址與連接埠。"
    if isinstance(exc, socket.gaierror):
        return f"找不到主機 {u.hostname}。請檢查網址拼字、DNS 或 VPN。"
    if isinstance(exc, ConnectionRefusedError):
        return f"{where} 拒絕連線。請確認 Gateway 已啟動、連接埠正確，且有對外監聽。"
    if isinstance(exc, (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError)):
        return f"{where} 中途關閉連線。請查看 Gateway 紀錄，並確認網址的 http 或 https 正確。"
    if isinstance(exc, http.client.HTTPException):
        return f"{where} 的回應不是有效的 HTTP。請確認網址的 http 或 https 與連接埠正確。"
    if isinstance(exc, OSError) and exc.errno in (errno.EHOSTUNREACH, errno.ENETUNREACH, errno.ENETDOWN):
        return f"網路無法到達 {where}。請檢查 VPN、路由與防火牆。"
    return "無法連線，請檢查 Gateway、網路與 TLS 憑證。"


class Clock:
    """Call tick() before each blocking read. check() may raise Stop to cancel."""
    def __init__(self, check=None):
        self.check, self.sock = check, None
        self.end = time.monotonic() + REQUEST_LIMIT

    def tick(self):
        if self.check:
            self.check()
        left = self.end - time.monotonic()
        if left <= 0:
            raise Expired
        if self.sock is not None:
            try:
                self.sock.settimeout(min(SOCKET_WAIT, left))
            except OSError:
                pass  # The response was fully received and the socket is closed.

    def closing(self):
        self.end = min(self.end, time.monotonic() + USAGE_WAIT)


def encode(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def strict_json(s):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate key")
        return obj

    def invalid(_):
        raise ValueError("non-finite value")

    return json.loads(s, object_pairs_hook=unique, parse_constant=invalid)


def endpoint(raw):
    raw = raw.strip().rstrip("/")
    if not re.fullmatch(r"[a-zA-Z0-9.:/_\[\]~-]+", raw):
        raise Stop("網址不可含空白、帳密、查詢參數或金鑰。")
    try:
        u = urlsplit(raw)
        host = u.hostname
        if not host or u.port == 0:
            raise ValueError
    except ValueError:
        raise Stop("請檢查 Gateway 主機名稱和連接埠。") from None
    if u.scheme != "https" and not (u.scheme == "http" and host in ("127.0.0.1", "::1", "localhost")):
        raise Stop("遠端 Gateway 需要 HTTPS。HTTP 僅限本機回環位址。")
    if not u.path:
        raw += "/v1"
    if raw.endswith("/v1"):
        raw += "/chat/completions"
    if not raw.endswith("/chat/completions"):
        raise Stop("請填服務根網址、以 /v1 結尾的網址，或完整的 /chat/completions 端點。")
    return raw


def model_name(s):
    if not re.fullmatch(r"[A-Za-z0-9_./:@+-]{1,180}", s):
        raise Stop("請輸入 Gateway 的模型 ID，勿含空白。")
    return s


def read_secret(url, stored=""):
    print(f"本次金鑰只會傳給 {url}")
    key = os.environ.get("HYBRID_API_KEY") or stored
    if not key:
        if not sys.stdin.isatty():
            raise Stop("需要互動終端機輸入密鑰，或先在環境變數或 .env 設定 HYBRID_API_KEY。")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                key = getpass.getpass("API Key（隱藏輸入，本次工作階段有效）> ")
            except getpass.GetPassWarning:
                raise Stop("終端機不支援隱藏輸入，已取消。") from None
    if not re.fullmatch(r"[!-~]{1,4096}", key):
        raise Stop("API Key 不可空白或包含空格。")
    return key


def message_text(body, key):
    try:
        value = strict_json(body.decode("utf-8"))
        if (not isinstance(value, dict) or value.get("error") or value.get("success") is False
                or value.get("status") in ("failed", "error")):
            raise Stop("Gateway 回傳錯誤封包，即使 HTTP 200 也不採計。")
        choice = value["choices"][0]
        msg = choice["message"]
        if (choice.get("finish_reason") not in (None, "stop") or msg.get("refusal") or msg.get("tool_calls")
                or msg.get("error") or choice.get("error")):
            raise Stop("模型被截斷、拒答或要求使用工具，已停止。")
        if msg.get("function_call") or msg.get("role","assistant") != "assistant":
            raise Stop("Gateway 沒有回傳助理文字。")
        content = msg["content"]
        if not isinstance(content, str) or not content.strip():
            raise TypeError
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
        raise Stop("Gateway 回應不是有效的 Chat Completions 封包。請確認為非串流模式。") from None
    if len(key) >= 8 and key in content:
        raise Stop("回應疑似包含金鑰，已捨棄。")
    try:
        content.encode("utf-8")
    except UnicodeError:
        raise Stop("回應包含無效的文字編碼。") from None
    return content


def unpack(body, key):
    content = message_text(body, key).strip()
    if content.startswith("```") and content.endswith("```"):
        content = re.sub(r"^\x60{3}(?:json)?\s*", "", content[:-3], flags=re.I)
    try:
        data = strict_json(content)
        encode(data).encode("utf-8")
        if isinstance(data, dict) and ("error" in data or data.get("success") is False):
            raise Stop("模型內容為錯誤物件，未記為完成。")
        return data
    except (ValueError, TypeError, RecursionError):
        raise FormatError("模型沒有輸出單一有效的 JSON。") from None


def chat_text(text, key):
    if not text.strip() or len(text) > 131072:
        raise Stop("回覆為空或超過 131072 字，未納入下輪對話。")
    if len(key) >= 8 and key in text:
        raise Stop("回覆疑似包含金鑰，已捨棄。")
    # Plain text and Markdown (including fenced code) are valid chat content.
    # Some gateways nevertheless return a JSON error inside message.content.
    if text.lstrip().startswith("{"):
        try:
            obj = strict_json(text)
        except (ValueError, RecursionError):
            obj = None
        if isinstance(obj,dict) and (obj.get("success") is False or obj.get("status") in ("failed","error")
                                     or (obj.get("error") and set(obj) <= {"error","code","message","detail","status","type"})):
            raise Stop("模型服務回傳錯誤物件，請檢查 Gateway。")
    return text


def streamed_text(response, key, publish, meta=None, clock=None):
    """Parse OpenAI Chat Completions SSE without accepting tool calls."""
    clock = clock or Clock()
    total = 0
    finished = False
    output = ""
    try:
        while True:
            try:
                clock.tick()
                line = response.readline(262145)
            except (OSError, http.client.HTTPException, Expired):
                if finished:
                    break  # The answer is complete. Only its usage is unreported.
                raise
            if not line:
                break
            total += len(line)
            if total > 8388608 or len(line) > 262144:
                raise Stop("串流超過本機接收上限。")
            line = line.decode("utf-8-sig").strip()
            if not line or line.startswith((":", "event:", "id:", "retry:")):
                continue
            if not line.startswith("data:"):
                raise ValueError
            data = line[5:].strip()
            if data == "[DONE]":
                finished = True
                break
            obj = strict_json(data)
            if obj.get("error") or obj.get("success") is False:
                raise Stop("Gateway 在串流中回傳錯誤，未採用部分回覆。")
            if meta is not None and isinstance(obj.get("usage"),dict):
                meta["usage"]=obj["usage"]
            choices = obj["choices"]
            if choices == []:
                if finished and meta is not None and meta.get("usage"):
                    break
                continue
            item = choices[0]
            delta = item.get("delta") or {}
            reason = item.get("finish_reason")
            if (reason not in (None, "stop") or item.get("error") or delta.get("refusal")
                    or delta.get("tool_calls") or delta.get("function_call") or delta.get("error")):
                raise Stop("串流被截斷、拒答或含工具要求，沒有存成完整回覆。")
            piece = delta.get("content")
            if piece is not None:
                if not isinstance(piece, str):
                    raise ValueError
                piece.encode("utf-8")
                # Keep a partial key prefix out of previews, even across packets.
                if len(key) >= 8 and key in output[-len(key):] + piece:
                    raise Stop("回覆疑似包含金鑰，已捨棄。")
                output += piece
                if len(output) > 131072:
                    raise Stop("回覆過長，請縮小問題範圍。")
                visible = output
                if len(key) >= 8:
                    pos = output.find(key[0], max(0,len(output)-len(key)+1))
                    while pos >= 0:
                        if key.startswith(output[pos:]):
                            visible = output[:pos]
                            break
                        pos = output.find(key[0], pos+1)
                publish(visible)
            if reason == "stop":
                if not finished:
                    clock.closing()
                finished = True
                # include_usage typically arrives AFTER stop with choices=[].
                if meta is None or meta.get("usage") or not meta.get("include"):
                    break
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, RecursionError):
        raise Stop("無法解析聊天串流。可關閉串流後自行重試。") from None
    if not finished:
        raise Stop("聊天串流意外中斷，未將部分回覆加入上下文。")
    return chat_text(output, key)


CONTEXT_TOOL = {"type":"function","function":{
    "name":"get_context_status",
    "description":"Read the recorded context window and the prior API request token usage for this conversation. Do not guess null values.",
    "parameters":{"type":"object","properties":{},"additionalProperties":False}
}}


def tool_id(value):
    """An empty argument object is the only valid call. Never dispatch arbitrary names."""
    try:
        choice=value["choices"][0]
        msg=choice["message"]
        if not msg.get("tool_calls"):
            return None
        calls=msg["tool_calls"]
        if (value.get("error") or value.get("success") is False or value.get("status") in ("error","failed")
                or choice.get("finish_reason") not in ("tool_calls",None,"stop")
                or msg.get("role","assistant")!="assistant" or msg.get("refusal") or msg.get("error")
                or choice.get("error") or msg.get("function_call") or len(calls)!=1
                or calls[0]["type"]!="function" or calls[0]["function"]["name"]!="get_context_status"
                or strict_json(calls[0]["function"]["arguments"])!={}
                or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}",calls[0]["id"])):
            raise ValueError
        return calls[0]["id"]
    except (TypeError,IndexError,KeyError,ValueError,AttributeError,RecursionError):
        raise Stop("只允許一次無參數的 get_context_status 查詢。") from None


class Gateway:
    def __init__(self, url, model, key, ca=""):
        self.url, self.model, self._key = endpoint(url), model_name(model), key
        self.ca = ca
        self.on_usage=None
        self.include_usage=True
        self.context_tool=None
        self.on_packet=None

    def ask(self, system, payload):
        messages = [{"role": "system", "content": system}, {"role": "user", "content": encode(payload)}]
        return self._post(messages, structured=True)

    def chat(self, messages, stream=False, publish=None):
        if self.context_tool is None:
            return self._post(messages, structured=False, stream=stream, publish=publish)
        if stream:
            raise Stop("使用 Context 工具時請關閉串流。")
        first=self._post(messages,structured=False,offer=True)
        if isinstance(first,str):
            return first
        result=self.context_tool()
        call={"id":first["id"],"type":"function","function":{"name":"get_context_status","arguments":"{}"}}
        second=messages+[{"role":"assistant","content":None,"tool_calls":[call]},
                         {"role":"tool","tool_call_id":call["id"],"content":encode(result)}]
        return self._post(second,structured=False,via=True)

    def _post(self, messages, structured, stream=False, publish=None, offer=False, via=False):
        params=dict(model=self.model, stream=stream, messages=messages)
        if stream and self.include_usage:
            params["stream_options"]={"include_usage":True}
        if offer:
            params.update(tools=[CONTEXT_TOOL],tool_choice="auto")
        meta={"ok":False,"stream":stream,"tool":via,"include":self.include_usage}
        try:
            result=self._request(params,structured,stream,publish,meta,offer)
            meta["ok"]=True
            return result
        finally:
            if self.on_usage and meta.get("attempt"):
                self.on_usage(meta)

    def _request(self,params,structured,stream,publish,meta,offer):
        u = urlsplit(self.url)
        clock = Clock(self.on_packet)
        connected = False
        body = encode(params).encode("utf-8")
        if len(self._key) >= 8 and self._key.encode() in body:
            raise Stop("輸入中疑似含有 API Key，已停止傳送。")
        if u.scheme == "https":
            con = http.client.HTTPSConnection(u.hostname, u.port, timeout=SOCKET_WAIT, context=tls_context(self.ca))
        else:
            con = http.client.HTTPConnection(u.hostname, u.port, timeout=SOCKET_WAIT)
        try:
            meta["attempt"]=True
            con.request("POST", u.path, body, {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self._key,
                "Accept": "text/event-stream" if stream else "application/json",
            })
            connected = True
            clock.sock = con.sock  # con drops its reference when the server closes.
            res = con.getresponse()
            if res.status != 200:
                hint = {401: "請檢查金鑰", 403: "請檢查存取權限", 404: "請檢查 API 路徑與模型",
                        429: "已達速率或額度上限"}.get(res.status, "請檢查 Gateway，程式不會跟隨轉址")
                raise Stop(f"HTTP {res.status}，{hint}。")
            if stream and res.getheader("Content-Type", "").split(";")[0].strip().lower()=="text/event-stream":
                return streamed_text(res, self._key, publish or (lambda part: None),meta,clock)
            raw = b""
            while True:
                clock.tick()
                part = res.read1(65536)
                if not part:
                    break
                raw += part
                if len(raw) > 1_048_576:
                    raise Stop("回應超過 1 MiB 上限。")
            try:
                envelope=strict_json(raw.decode("utf-8"))
            except (ValueError,RecursionError):
                raise Stop("回覆不是有效的 Chat Completions JSON 封包。") from None
            if isinstance(envelope,dict):
                meta["usage"]=envelope.get("usage")
            if offer:
                call=tool_id(envelope)
                if call:
                    return {"id":call}
            if structured:
                return unpack(raw, self._key)
            return chat_text(message_text(raw, self._key), self._key)
        except (socket.timeout, TimeoutError):
            if time.monotonic() >= clock.end:
                raise Expired from None
            if not connected:
                raise Stop("連線逾時，連不到 Gateway。請檢查位址、VPN 與防火牆，未自動重送。") from None
            raise Stop("連線逾時，Gateway 已連上但沒有回應，未自動重送。") from None
        except (OSError, http.client.HTTPException, UnicodeError, ValueError) as exc:
            raise Stop(explain(exc, self.url)) from None
        finally:
            con.close()


class Budget:
    """No automatic retries. Check the elapsed allowance before each new request."""
    def __init__(self, client, maximum):
        self.client = client
        self.used = 0
        self.maximum = maximum
        self.end = time.monotonic() + (240 if maximum <= 2 else 720)

    def ask(self, system, payload):
        if self.used >= self.maximum or time.monotonic() >= self.end:
            raise Stop("本輪已達請求或時間上限。")
        self.used += 1
        print(f"  · 請求 {self.used}/{self.maximum}", flush=True)
        return self.client.ask(system, payload)
