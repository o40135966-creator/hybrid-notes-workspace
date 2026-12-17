"""LLM settings in .env, plus the soul files a person can choose from."""
import os
import re
from pathlib import Path

from gateway import Stop, endpoint, model_name
from review import ROOT, line, read_json
from storage import atomic_write

SOULS = ROOT / "souls"
MAX_SOUL = 8000
NAMES = dict(url="HYBRID_URL", model="HYBRID_MODEL", key="HYBRID_API_KEY", ca="HYBRID_CA_FILE", soul="HYBRID_SOUL",
             chat="HYBRID_PROMPT_CHAT", run="HYBRID_PROMPT_RUN")
DEFAULTS = dict(url="", model="", key="", ca="", soul="", chat="一般任務指令", run="證據優先核對")
ENTRY = re.compile(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)")


def location():
    """HYBRID_ENV_FILE lets one person keep several setups, and keeps tests away from the real file."""
    return Path(os.environ.get("HYBRID_ENV_FILE") or ROOT / ".env").expanduser()


def decode(raw):
    raw = raw.strip()
    match = re.fullmatch(r"'([^']*)'(?:\s+#.*)?", raw)
    if match:
        return match[1]
    match = re.fullmatch(r'"((?:[^"\\]|\\.)*)"(?:\s+#.*)?', raw)
    if match:
        return re.sub(r"\\(.)", r"\1", match[1])
    if raw.startswith("#"):
        return ""
    return re.split(r"\s+#", raw, maxsplit=1)[0]


def quote(value):
    if any(ord(c) < 32 for c in value):
        raise Stop("設定值不可換行或包含控制字元。")
    if re.fullmatch(r"[A-Za-z0-9_./:@+~-]*", value):
        return value
    if "'" not in value:
        return "'" + value + "'"
    return '"' + re.sub(r'([\\"$`])', r"\\\1", value) + '"'


def read(path):
    try:
        if not path.exists():
            return ""
        if path.stat().st_size > 65536:
            raise ValueError
        return path.read_text(encoding="utf-8-sig")
    except (OSError, ValueError):
        raise Stop("無法讀取 .env，請確認是 64 KiB 以內的 UTF-8 文字檔。") from None


def load(path, legacy=None):
    """Validate .env. Move the URL and model over from config.json the first time."""
    found = {}
    for row in read(path).splitlines():
        match = ENTRY.fullmatch(row)
        if match:
            found[match[1]] = decode(match[2])
    conf = {k: found.get(name, DEFAULTS[k]) for k, name in NAMES.items()}
    if not conf["url"] and not conf["model"] and legacy and legacy.exists():
        old = read_json(legacy)
        if not isinstance(old, dict) or not all(isinstance(old.get(k), str) for k in ("url", "model")):
            raise Stop("舊的 config.json 格式錯誤，請重新設定 Gateway。")
        conf["url"], conf["model"] = endpoint(old["url"]), model_name(old["model"])
        conf["key"] = ""  # This key was never paired with the old address.
        save(path, url=conf["url"], model=conf["model"], key="")
    if conf["url"] or conf["model"]:
        conf["url"], conf["model"] = endpoint(conf["url"]), model_name(conf["model"])
    if conf["key"] and not re.fullmatch(r"[!-~]{1,4096}", conf["key"]):
        raise Stop(".env 的 HYBRID_API_KEY 不可包含空白或控制字元。")
    return conf


def save(path, **values):
    """Change only the given settings. Comments and unrelated variables stay."""
    wanted = {NAMES[k]: NAMES[k] + "=" + quote(v) for k, v in values.items()}
    rows, done = [], set()
    for row in read(path).splitlines():
        match = ENTRY.fullmatch(row)
        name = match[1] if match else None
        if name in wanted:
            if name in done:
                continue  # A leftover duplicate could keep an old key alive.
            row = wanted[name]
            done.add(name)
        rows.append(row)
    rows += [text for name, text in wanted.items() if name not in done]
    atomic_write(path, "\n".join(rows) + "\n")


def soul_text(path):
    if not line(path.name, 80) or path.name.startswith("."):
        raise Stop("檔名無效。")
    if path.resolve().parent != path.parent.resolve() or not path.is_file():
        raise Stop("只接受 souls 資料夾內的一般檔案。")
    try:
        with path.open("rb") as f:
            raw = f.read(MAX_SOUL * 4 + 4)
        text = raw.decode("utf-8-sig").strip()
    except (OSError, ValueError):
        raise Stop("必須是 UTF-8 文字檔。") from None
    if not 1 <= len(text) <= MAX_SOUL or "\x00" in text:
        raise Stop(f"內容需要 1 至 {MAX_SOUL} 字。")
    return text


def souls():
    items = []
    for path in sorted(SOULS.glob("*.md"))[:100]:
        if path.name.lower() == "readme.md":
            continue
        try:
            text = soul_text(path)
            first = next((x.strip() for x in text.splitlines() if x.strip() and not x.startswith("#")), "")
            items.append(dict(name=path.name, size=len(text), about=first[:140], problem=""))
        except Stop as exc:
            items.append(dict(name=path.name, size=0, about="", problem=str(exc)))
    return items


def soul(name):
    """Only a listed file name is accepted, never a path."""
    if not isinstance(name, str) or not any(s["name"] == name for s in souls()):
        raise Stop("找不到選定的 SOUL 檔案，請到模型設定重新選擇。")
    try:
        return soul_text(SOULS / name)
    except Stop as exc:
        raise Stop(f"無法使用 {name}。{exc}") from None
