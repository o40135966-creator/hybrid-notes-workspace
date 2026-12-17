# Hybrid Notes

在自己電腦上執行的 LLM 工作台。把對話、任務佇列、筆記核對和提示規則實驗放在同一個網頁，連接你自己的 OpenAI 相容 Gateway。

只需要 Python 3.10 以上和瀏覽器，沒有外部套件，也不載入外部網站或字型。適用於個人使用的 Kali 或其他 Linux 桌面。

![任務中心（離線示範）](docs/screenshot.png)

## 功能

- **任務中心**：多個工作階段、先進先出佇列，可暫停、取消、存成待下發。
- **LLM 對話**：串流回覆、近期對話記憶、每次請求的 Token 用量。
- **筆記核對**：逐項比對命題和原文，標出引用來源，再由人覆核。
- **RSI 實驗室**：比較新舊提示規則，通過門檻後由人核准，可回滾。
- **SOUL 與 prompt 模板**：選擇角色設定，內附 11 個授權安全測試用的工作模板。
- **私有憑證**：支援使用自簽憑證或私有 CA 的 Gateway。

## 安裝與啟動

```bash
git clone https://github.com/o40135966-creator/hybrid-notes-workspace.git
cd hybrid-notes-workspace
python3 web.py
```

瀏覽器會開啟 http://127.0.0.1:8765/#tasks 。第一次會進入離線示範，內容使用固定回覆，不會連線。之後可以從右上角的工作區名稱切換示範與自己的模型。

- 請使用終端機顯示的 127.0.0.1 網址，不要改用主機名稱。在虛擬機執行時，請用虛擬機裡的瀏覽器。
- 8765 被占用時執行 `python3 web.py --port 0`。不想自動開瀏覽器可加 `--no-open`。
- 按 Ctrl+C 停止服務。只關閉瀏覽器頁籤時，服務和佇列會繼續執行。
- 網頁版和命令列版共用資料，同一時間只能執行一個。

### 用 Docker 執行（選用）

適用於 Linux 上的 Docker Engine 與 Compose。容器使用主機網路，服務仍只監聽 127.0.0.1，也能連到主機上的 Gateway。Docker Desktop 的主機網路行為不同，建議直接執行 web.py。

```bash
mkdir -p ~/.local/state/hybrid-notes
docker compose up -d
```

開啟 http://127.0.0.1:8765/#tasks 。

| 想做的事 | 指令 |
|---|---|
| 修改程式、`.env` 後套用 | `docker compose restart` |
| 修改 `souls/` 或 `templates.json` | 重新整理網頁即可 |
| 看紀錄 | `docker compose logs -f` |
| 停止並移除容器 | `docker compose down`，資料會保留 |
| 修改 `compose.yaml` 後套用 | `docker compose up -d` |

- 專案資料夾直接掛進容器，因此沒有 Dockerfile，修改後不需重建。對話與筆記和直接執行 web.py 共用，兩種方式可以隨時切換，但不能同時執行。
- 主機帳號的 `id -u` 不是 1000 時，在 `.env` 加上 `HYBRID_UID` 與 `HYBRID_GID`。請不要用 sudo 執行，否則會使用 root 的家目錄。
- 憑證請放在專案的 `certs/`，容器看不到專案以外的路徑。
- 重開機後容器會自動啟動。未把 API Key 存入 `.env` 時，每次重啟都要重新輸入。

### 更新

```bash
git pull
```

之後重新執行 `python3 web.py`，Docker 則執行 `docker compose up -d` 再 `docker compose restart`。`.env`、`certs/` 和對話資料不受影響。

## 連接自己的模型

1. 按右上角的「模型設定」，填入 Gateway 網址、模型 ID 和 API Key。網址可以是服務根網址、以 `/v1` 結尾的網址，或完整的 `/chat/completions` 端點。
2. Gateway 使用自簽憑證或私有 CA 時，把 `.crt` 放進 `certs/`，在「Gateway 憑證檔」填 `certs/gateway.crt`。請不要複製私鑰 `.key`。
3. 按「儲存並進入工作區」，到「LLM 對話」送出一則短訊息測試。

遠端 Gateway 必須使用 HTTPS，HTTP 只允許本機位址。連不上時，訊息會指出可能原因，處理方式見[問題排查](docs/troubleshooting.md)。

## 設定檔 .env

LLM 設定存在專案根目錄的 `.env`。可以在網頁的「模型設定」儲存，或複製 `.env.example` 後手動填寫。手動修改後請重新啟動服務。

| 變數 | 用途 |
|---|---|
| `HYBRID_URL`、`HYBRID_MODEL` | Gateway 網址與模型 ID |
| `HYBRID_API_KEY` | 選填。網頁預設不寫入，勾選「把 API Key 一併存入 .env」才會以明文保存 |
| `HYBRID_CA_FILE` | 選填。Gateway 使用自簽憑證或私有 CA 時，填 .crt 路徑。相對路徑從專案根目錄算起 |
| `HYBRID_SOUL` | 預設 SOUL，填 souls 資料夾內的檔名，留空不使用 |
| `HYBRID_PROMPT_CHAT`、`HYBRID_PROMPT_RUN` | 模型指令與筆記核對預設的 prompt 模板名稱，留空不使用 |

- `.env` 權限為僅限本人讀寫，並已列入 .gitignore。請勿上傳或放進要分享的壓縮檔。
- 第一次啟動時，舊版 config.json 的網址和模型 ID 會自動轉入 `.env`，之後以 `.env` 為準。換新資料夾時請把 `.env` 一起複製過去。
- 更換網址或模型時不會沿用舊金鑰。「清除金鑰」會同時清掉記憶體與 `.env` 裡的金鑰。
- 要把設定檔放在別處，啟動前設定環境變數 `HYBRID_ENV_FILE`。

設定值從 `.env` 檔案讀取，網頁版不會讀取終端機 `export` 的同名變數。命令列版會優先使用環境變數 `HYBRID_API_KEY`。

## SOUL 與 prompt 模板

| 任務 | SOUL | Prompt 模板 |
|---|---|---|
| 模型指令與 LLM 對話 | 以 system 訊息送出。下發時可改選或不使用，聊天頁可取消勾選 | 下發時自動帶入預設模板，可改選或選「不使用模板」。聊天頁不套用 |
| 筆記核對 | 不使用，避免影響 JSON 格式 | 附加在核對規則後方，可改選或不使用。不影響聯想 |
| RSI 實驗 | 不使用 | 固定使用內建 prompt，確保新舊版比較公平 |

- 在 `souls/` 放入 `.md` 檔即可選用，每份最多 8,000 字。內附滲透測試分析師、藍隊防守顧問、資安報告撰稿人。不想提交到 Git 的檔案請命名為 `名稱.local.md`。
- SOUL 不計入 16,000 字元的對話記憶上限，但每次都會送出並計入 Token。它和 prompt 的內容在下發當下固定，排隊期間修改檔案不影響已下發的任務。
- 命令列版使用同一份 `.env` 連線，不套用 SOUL 與 prompt 模板。

模板的用法與修改方式見[授權測試工作模板](docs/web-guide.md#授權測試工作模板)。

## 資料與安全

- 對話、筆記和設定都是本機明文，資料庫在 `~/.local/state/hybrid-notes/`。備份時複製這個資料夾和專案的 `.env`。
- 服務只監聽 127.0.0.1，沒有登入機制。請勿對外轉發連接埠。
- 下發的內容會送到你設定的 Gateway，可能計費。請先移除密碼、個資和客戶識別資訊，程式不會自動遮蔽。
- 失敗或中斷的請求不會自動重送。
- 這個 repo 是公開的。自己的 SOUL 檔請命名為 `名稱.local.md`，也不要把客戶資料寫進 `templates.json`。
- 紅隊與滲透測試模板只適用於已取得書面授權的測試。模板只產生文字，不會掃描或連線到目標。

## 更多說明

- [網頁版使用說明](docs/web-guide.md)：任務、佇列、用量、Context 工具、筆記與 RSI
- [命令列版與核對規則](docs/cli-guide.md)：`hybrid.py`、筆記 JSON 格式、RSI 的運作方式
- [問題排查](docs/troubleshooting.md)：連線、憑證、逾時與格式錯誤
- [從 OpenCode 匯入筆記](opencode-brief.md)

## 開發

| 檔案 | 用途 |
|---|---|
| `web.py`、`ui/` | 網頁服務、佇列與前端 |
| `hybrid.py` | 命令列版 |
| `gateway.py` | 請求、串流、憑證與錯誤說明 |
| `settings.py` | `.env` 與 SOUL |
| `chat.py`、`tasks.py`、`meter.py` | 對話記憶、任務與模板、用量 |
| `review.py`、`storage.py` | 核對規則、RSI 與資料庫 |
| `cases.json`、`templates.json`、`souls/` | 題庫、模板與角色 |

```bash
python3 -m unittest          # 80 項，只用暫存資料與本機模擬服務
node --test test_ui.cjs      # 24 組前端邏輯，需要 Node.js 20 以上，選用
```

憑證測試需要系統有 openssl，沒有時會自動略過。這些測試不會連到真實的 Gateway。
