#!/usr/bin/env python3
"""Kali / Linux terminal entry point for the Hybrid Notes prototype."""
import argparse
import fcntl
import os
from pathlib import Path
import sqlite3
import tempfile

from gateway import Gateway, Stop, endpoint, model_name, read_secret
import settings
from review import ROOT, CARDS, document, read_json, eligible
from storage import Store, profile, report, status, trial_text

HOME = Path.home() / ".local" / "state" / "hybrid-notes"


def setup(path):
    print("設定 OpenAI 相容的 Chat Completions 服務。這兩個欄位會存到 .env，請勿在此輸入密鑰。")
    url = endpoint(input("Gateway 網址（例如 http://127.0.0.1:8787/v1）> ").strip())
    model = model_name(input("模型 ID > ").strip())
    # A key saved for another address must never follow the new one.
    try:
        same = settings.load(path)["url"] == url
    except Stop:
        same = False
    settings.save(path, url=url, model=model, **({} if same else {"key": ""}))
    return url, model


def number(label):
    raw = input(label + " ID > ").strip().lstrip("#")
    if not raw.isascii() or not raw.isdigit() or len(raw) > 12:
        raise Stop("請輸入數字 ID。")
    return int(raw)


def lines(label, count):
    print(f"{label}，每行一筆，空行結束，最多 {count} 筆。")
    data = []
    for _ in range(count):
        s = input("> ").strip()
        if not s:
            break
        data.append(s)
    return data


def choose_document():
    raw = input("Enter 載入內建範例，+ 手動輸入，或貼上 JSON 檔案路徑 > ").strip()
    if raw == "+":
        d = {"title": input("筆記標題 > ").strip(), "sources": lines("已知資料", 30),
             "claims": lines("待核對的陳述句", 12)}
    else:
        d = read_json(Path(raw) if raw else ROOT / "example.json")
    return document(d)


def show_notes(store):
    notes = store.notes()
    if not notes:
        raise Stop("此模型設定尚無筆記。")
    for i, n in notes:
        print(f"  #{i}  v{n['version']}  {status(n)}  {n['doc']['title']}")
    return number("筆記")


def manage(store):
    for when, dest, reason in store.history():
        print(f"{when} UTC　{reason} → v{dest}")
    for j, v, exp in store.trials():
        print(f"基於 v{v}　" + trial_text(j, exp))
    if not store.trials():
        raise Stop("尚未執行 RSI。")
    s = input("輸入實驗 ID 審閱，Enter 返回 > ").strip()
    if not s:
        return
    if not s.isascii() or not s.isdigit() or len(s) > 12:
        raise Stop("ID 必須是數字。")
    i = int(s)
    exp = store.candidate(i)
    print(trial_text(i, exp))
    for result in exp["results"]:
        print(result["title"])
        for tag in ["old_rows", "new_rows"]:
            print("  " + ("原版 " if tag == "old_rows" else "候選 ") +
                  "  ".join(f"{r['id']}.{r['label']}{r['refs']}" for r in result[tag]))
    if input("確認只對新筆記套用，請輸入 APPLY > ").strip() == "APPLY":
        print(f"已套用 v{store.apply(i)}。")


def menu(home):
    path = settings.location()
    conf = settings.load(path, home / "config.json")
    url, model = conf["url"], conf["model"]
    if not url:
        url, model = setup(path)
    store = Store(home, profile(url, model))
    client = None

    def connect():
        nonlocal client
        if client is None:
            saved = settings.load(path)
            client = Gateway(url, model, read_secret(url, saved["key"]), saved["ca"])
        return client

    try:
        while True:
            v, cards = store.active()
            print(f"\nHybrid Notes　{model}　v{v}　{'、'.join(cards) or '基礎版'}\n{url}")
            print("  1 新筆記或範例    2 清單與匯出    3 續跑筆記\n"
                  "  4 RSI 比較        5 審閱與套用    6 回滾\n"
                  "  7 重設服務        8 清除本次密鑰  q 結束")
            choice = input("選項 > ").strip().lower()
            try:
                if choice == "q":
                    return
                if choice in ("1", "3"):
                    if choice == "1":
                        d = choose_document()
                        creative = input("加上類比與替代解釋？[Y/n] > ").lower().strip() != "n"
                        i = store.create(d, creative)
                    else:
                        i = show_notes(store)
                    n = store.get(i)
                    print(f"筆記 #{i}　規則 v{n['version']}")
                    print(report(n))
                    budget = int(len(n["rows"]) < len(n["doc"]["claims"])) + int(n["creative"] and not n["ideas"])
                    if budget:
                        if input(f"傳送上述筆記給 {model}，最多 {budget} 次請求？[y/N] > ").strip().lower() != "y":
                            continue
                        try:
                            print(report(store.run(i, connect())))
                        finally:
                            print("目前紀錄已匯出至", store.export(i))
                    else:
                        print("已覆蓋，無須再次呼叫。匯出至", store.export(i))
                elif choice == "2":
                    i = show_notes(store)
                    print(report(store.get(i)))
                    print("已匯出至", store.export(i))
                elif choice == "4":
                    print("只傳送 cases.json 題庫與核對指令。模型選擇一條新規則，Python 獨立計分。")
                    if input("最多 7 次 API 請求，可能計費。開始？[y/N] > ").strip().lower() == "y":
                        print(trial_text(*store.evaluate(connect())))
                elif choice == "5":
                    manage(store)
                elif choice == "6":
                    if input("退回目前規則的上一版？[y/N] > ").strip().lower() == "y":
                        print(f"目前為 v{store.rollback()}。")
                elif choice == "7":
                    url, model = setup(path)
                    client = None
                    store.close()
                    store = Store(home, profile(url, model))
                elif choice == "8":
                    client = None
                    print("下次請求會重新讀取環境變數、.env 的 HYBRID_API_KEY，或要求隱藏輸入。")
                else:
                    print("請選 1–8 或 q。")
            except Stop as e:
                print("暫停 ·", e)
    finally:
        store.close()


class Demo:
    """A scripted transcript, never a replacement for measurement on a model."""
    def ask(self, system, payload):
        if "available" in payload:
            return {"card": "unknown"}
        if "review" in payload:
            return {"ideas": [
                {"kind":"類比", "idea":"像比較兩家店的來客數，其中一家同時增設了外送管道。", "ref":3,
                 "limit":"外送和出席的成本不同，不能直接套用效果大小。"},
                {"kind":"替代解釋", "idea":"參與方式較彈性可能有助於週六出席。", "ref":3,
                 "limit":"若週六沒有人使用線上管道，這項解釋會變弱。"}]}
        expected = {
            "讀書會試辦回顧": [("支持",[1,2]),("相反",[3]),("不足",[])],
            "工作坊報到": [("支持",[1]),("不足",[]),("相反",[3]),("相反",[2])],
            "圖書館公告": [("相反",[1]),("支持",[3]),("不足",[]),("支持",[2])],
            "社區回收": [("支持",[1]),("不足",[]),("相反",[1]),("支持",[2])]
        }
        if payload["title"] not in expected:
            raise Stop("離線演示使用原附範例與題庫。")
        out = []
        for c in payload["claims"]:
            i = c["id"]
            label, refs = expected[payload["title"]][i-1]
            if payload["title"] != "讀書會試辦回顧" and label == "不足" and CARDS["unknown"] not in system:
                label, refs = "相反", [1]
            out.append(dict(id=i, label=label, refs=refs))
        return {"rows": out}


def demo():
    print("離線演示 · 所有回覆和進步均為預設劇本，不代表模型實測。無網路、無金鑰、使用暫存資料。")
    with tempfile.TemporaryDirectory() as tmp:
        store = Store(Path(tmp), "demo")
        try:
            i = store.create(read_json(ROOT / "example.json"), True)
            print(report(store.run(i, Demo())))
            j, exp = store.evaluate(Demo())
            print(trial_text(j, exp))
            if eligible(exp):
                print(f"模擬人工核准 → v{store.apply(j)}")
                print(f"回滾 → v{store.rollback()}")
        finally:
            store.close()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="Hybrid Notes · 本機文件核對與聯想")
    parser.add_argument("command", choices=["demo", "menu"], default="menu", nargs="?")
    parser.add_argument("--setup", action="store_true", help="重設 Gateway 與模型")
    args = parser.parse_args()
    if args.command == "demo":
        demo()
        return
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (HOME / "session.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop("已有一個 Hybrid Notes 正在執行。") from None
        if args.setup:
            setup(settings.location())
        menu(HOME)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n已結束。下次可從已存紀錄續跑。")
    except Stop as e:
        raise SystemExit(str(e))
    except (OSError, sqlite3.Error):
        raise SystemExit("本機儲存或檔案操作失敗，請檢查目錄權限與可用空間。")
