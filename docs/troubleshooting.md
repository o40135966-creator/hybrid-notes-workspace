# 問題排查

[回到首頁](../README.md)

## 筆記核對與實驗常見問題

- **HTTP 200 卻顯示錯誤**　檢查服務是否包了一層錯誤物件，或 content 有一般錯誤訊息。預期回應為 choices[0].message.content 內的單一 JSON 字串。程式會拒收截斷回覆、空白內容和無效格式。
- **HTTP 404**　核對完整路徑與模型 ID，特別留意代理前綴。筆記核對只使用 model、messages、stream 三項請求參數，沒有要求服務支援 JSON Schema 模式。
- **連線逾時**　單次 socket 等待上限 90 秒，單次請求從送出到收完最多 600 秒（gateway.py 的 REQUEST_LIMIT）。每輪在啟動新請求前檢查時間，筆記為 240 秒，實驗為 720 秒。筆記與實驗的時間上限不會中斷已送出的請求。請求數上限無法取代服務端費用或 Token 上限。中斷時只有已提交到 SQLite 的結果可恢復。
- **連線失敗**　訊息會指出可能原因。在執行 web.py 的同一台機器用 `curl -v 你的網址/models` 可以交叉確認，收到 401 代表網路與 TLS 已經通了。
  - 拒絕連線：Gateway 沒有啟動、連接埠不對，或只監聽 127.0.0.1。VM 與容器裡的 127.0.0.1 指向自己。
  - 憑證不受信任：向 Gateway 管理者取得簽發憑證的 CA（自簽時為憑證本身），放到執行 web.py 的機器，在「模型設定」的憑證檔填入路徑，儲存後核對顯示的 SHA-256 指紋。支援 PEM 與 DER，不接受含私鑰的檔案。這張憑證只用於連接 Gateway，不會改動系統信任清單。憑證的 SAN 必須包含網址使用的名稱或 IP。程式沒有略過憑證檢查的選項，因為金鑰會隨請求送出。
  - 只有 HTTP 的遠端 Gateway：可用 SSH 通道 `ssh -N -L 8787:127.0.0.1:8787 使用者@主機`，再把網址設為 `http://127.0.0.1:8787/v1`。
- **格式不符**　先用內建短例確認服務能輸出結構化 JSON。程式不會將格式失敗自動判成模型能力退步。

介面與金鑰管理參考 [Chat Completions](https://developers.openai.com/api/reference/resources/chat) 和 [API Key Safety](https://help.openai.com/en/articles/5112595-best-practices-for-api-key-safety)。
