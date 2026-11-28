# WifiGuard

[![test](https://github.com/JonasChen0103/wifi-guard/actions/workflows/test.yml/badge.svg)](https://github.com/JonasChen0103/wifi-guard/actions/workflows/test.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) ![Platform: Windows](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078d4) ![Python 3.8+](https://img.shields.io/badge/python-3.8%2B-3776ab)

[中文](#中文) | [English](#english)

---

## 中文

連上一個新的 WiFi 時，自動檢查它的路由器管理頁面有沒有被安全地設定。

### 緣起

我在課堂上連上老師提供的 TP-Link AP，發現 `http://192.168.1.1/` 仍然使用出廠預設密碼，任何連上 WiFi 的人都能登入並修改設定。我立刻通報了老師。這個工具把「連上網路就順手檢查一下」這件事自動化，讓問題能被及早發現、及早通報。

### 功能

- **連線自動檢查**：透過 Windows 工作排程器，在每次連上網路時自動執行，發現問題會跳出通知。
- **被動檢查（所有網路）**：只讀取管理頁面，**絕不送出任何密碼**。
  - 管理頁面是否能從 WiFi 直接打開
  - 辨識路由器廠牌（TP-Link、ASUS、D-Link、Netgear、Xiaomi、Tenda、ZyXEL、Linksys、TOTOLINK、Mercusys、Huawei）
  - 是否停在「首次設定 / 建立密碼」畫面（代表路由器從未設定）
  - 舊款 Basic 認證韌體：列出該廠牌的出廠密碼，提醒管理者確認已修改
  - 是否只有 HTTP（登入密碼會以明文傳送）
- **主動檢查（僅限授權網路）**：只有列在 `allowlist.txt` 的 WiFi，才會實際測試出廠密碼能否登入。
- **Demo 網頁**：給一般使用者看的檢查介面，一鍵檢查、白話說明結果，並產生可直接傳給管理者的通報範本。
- **教學網站**：不需安裝，引導任何人自我檢查並產生通報範本，線上版：<https://wifi-guard.jonasblue.me>
- **只用 Python 標準函式庫**，不需要安裝任何套件。

### ⚠️ 法律與倫理

在**不屬於你、也沒有取得授權**的網路上嘗試登入路由器，即使出於善意，也可能觸犯《刑法》第 358 條（無故輸入他人帳號密碼）。因此：

- 預設只做被動檢查，不會嘗試任何密碼。
- 只把你**自己的**或**已取得書面／明確授權**的網路加入 `allowlist.txt`。
- 發現問題時，請**直接通知網路管理者**，不要自己登入修改。

### 系統需求

- Windows 10 / 11
- Python 3.8 以上，並且 `python` / `pythonw` 在 PATH 中

### 安裝

```powershell
git clone https://github.com/JonasChen0103/wifi-guard.git
cd wifi-guard
python test_wifiguard.py   # 自我測試，看到 ok 就代表正常
```

### 使用教學

#### 1. 手動檢查目前的 WiFi

```powershell
python wifiguard.py
```

輸出範例：

```
[WARN] 連上這個 WiFi 就能打開路由器管理頁面（http，TP-Link）
[INFO] 管理頁面只有 HTTP，登入密碼會以明文傳送
```

每次執行結果都會附加到 `wifiguard.log`；等級為 `WARN` 以上時會跳出 Windows 通知。

#### 2. 開啟 Demo 網頁（給一般使用者看）

```powershell
python wifiguard.py --web
```

瀏覽器會自動打開 `http://127.0.0.1:8765/`。按下「檢查目前連線的 WiFi」，約 3–5 秒後顯示：

- 紅色「危險」／橘色「需要注意」／綠色「看起來沒問題」的總結
- 每一項發現的白話說明
- 「為什麼要檢查」與「發現問題怎麼辦」的說明
- 有問題時，產生可一鍵複製的通報範本

在終端機按 `Ctrl+C` 結束。網頁伺服器只監聽本機 `127.0.0.1`，其他裝置無法連入；若 8765 埠被占用，會自動改用其他埠。

> 為什麼不是公開網站？瀏覽器會阻擋公開網站存取 `192.168.x.x` 等內網位址，所以檢查必須由本機的 Python 執行，網頁只負責顯示結果。

#### 3. 設定連上 WiFi 時自動檢查

以 PowerShell 執行：

```powershell
.\install.ps1
```

這會建立名為 `WifiGuard` 的排程工作，在每次網路連線（事件 `NetworkProfile` 10000）時以 `pythonw` 在背景執行，並允許在使用電池時執行。

確認是否安裝成功：

```powershell
schtasks /query /tn WifiGuard
schtasks /run /tn WifiGuard     # 手動觸發一次，然後查看 wifiguard.log
```

移除：

```powershell
.\install.ps1 -Uninstall
```

> 若 PowerShell 不允許執行腳本，可用 `powershell -ExecutionPolicy Bypass -File .\install.ps1`。

#### 4. 授權網路：測試出廠密碼

編輯 `allowlist.txt`，每行一個 WiFi 名稱（SSID），`#` 開頭為註解：

```
# 我家的網路
MyHome_5G
```

之後連上這些網路時，除了被動檢查，還會用該廠牌的出廠帳密嘗試 HTTP Basic 登入。結果會顯示「出廠密碼仍然可以登入」或「出廠密碼無法登入（很好）」。

#### 5. 查看紀錄

```powershell
Get-Content wifiguard.log -Tail 20
```

#### 6. 教學網站（給所有人用，不需安裝）

`site/index.html` 是一個純靜態的引導式自我檢查網站：教使用者找到路由器位址、自己打開設定頁面，再依回答給出結論、處理方式，以及可以直接傳給管理者的**通報範本**。不收集任何資料，也不會替使用者連線到路由器。網站也提供本工具的下載連結。

部署到 Cloudflare Pages：

1. Cloudflare 後台 → Workers & Pages → 建立 → Pages → 連接 Git，選擇這個 repo
2. 建置設定：Framework preset 選 **None**，Build command **留空**，Build output directory 填 **`site`**
3. 部署完成後，在「自訂網域」加上你的網域

本機預覽：`python -m http.server 8000 -d site`，再打開 `http://127.0.0.1:8000/`。

### 檢查結果等級

| 等級 | 意義 | 範例 |
|---|---|---|
| `HIGH`（危險） | 路由器可能被任何人接管 | 出廠密碼可登入、停在首次設定畫面 |
| `WARN`（注意） | 有風險，需要管理者確認 | 管理頁面可從 WiFi 打開、舊款韌體使用出廠密碼 |
| `INFO`（資訊） | 參考資訊 | 只有 HTTP、打不開管理頁面（很好） |

> 在家裡，管理頁面能從 WiFi 打開是常見的；但在公共或教室網路，應該開啟「訪客網路 / AP 隔離」。

### 運作原理

1. `netsh wlan show interfaces` 取得目前 WiFi 介面與 SSID
2. `Get-NetRoute` 取得該介面的預設閘道（路由器位址）
3. 以 HTTP / HTTPS 讀取閘道首頁（逾時 3 秒，接受自簽憑證）
4. 從 `<title>`、`Server` 標頭、認證 realm 與頁面載入的資源辨識廠牌，並比對首次設定畫面的關鍵字
5. 若 SSID 在 allowlist 中且使用 HTTP Basic 認證，才測試出廠密碼

### 已知限制

- 主動檢查只支援 HTTP Basic 認證。新款 TP-Link / ASUS 的登入表單會用 JavaScript 加密密碼，此時會提示「請手動確認」。
- 首次設定畫面以關鍵字比對判斷，可能有誤判或漏判。
- 目前只支援 Windows。

### 疑難排解

- **一直顯示「目前沒有連上 WiFi」或「需要定位權限」**：Windows 11 24H2 起，讀取 WiFi 名稱需要定位權限。到「設定 → 隱私權與安全性 → 位置」開啟「定位服務」與「讓桌面應用程式存取您的位置」。
- **排程沒有跑**：執行 `schtasks /run /tn WifiGuard` 後查看 `wifiguard.log`；搬移資料夾後要重新執行 `.\install.ps1`。
- **看不到通知**：確認 Windows 的「通知」與「專注模式」設定沒有擋掉 PowerShell 的通知。

### 資安設計

- 未授權網路只讀取頁面，不送出任何密碼；出廠密碼只會送給閘道本身（帶密碼的請求不跟隨重新導向，也不經過系統 Proxy）。
- 路由器回傳的內容一律視為不可信：網頁只用 `textContent` 顯示，通知透過環境變數傳遞，寫入紀錄前會移除換行。
- Demo 伺服器只監聽 `127.0.0.1`，拒絕外部 `Host`（DNS rebinding）與跨站請求，並設定 CSP。
- 發現本工具的漏洞請見 [SECURITY.md](SECURITY.md)，使用私下回報。

### 專案結構

| 檔案 | 說明 |
|---|---|
| `wifiguard.py` | 主程式（檢查邏輯、通知、Demo 網頁伺服器） |
| `web.html` | Demo 網頁 |
| `site/index.html` | 教學網站（Cloudflare Pages） |
| `site/_headers` | 教學網站的安全標頭（CSP 等） |
| `install.ps1` | 安裝／移除排程工作 |
| `allowlist.txt` | 授權測試的 SSID 清單 |
| `test_wifiguard.py` | 自我測試（GitHub Actions 每次 push 自動執行） |
| `SECURITY.md` | 漏洞回報方式 |

### 授權

[MIT License](LICENSE)

---

## English

Automatically checks whether a new Wi-Fi network's router admin page is securely configured, right when you connect.

### Background

In class, I connected to a TP-Link AP provided by my teacher and found that `http://192.168.1.1/` still accepted the factory default password — anyone on the Wi-Fi could log in and change its settings. I reported it to the teacher immediately. This tool automates that "check it as soon as you connect" habit so such problems get spotted and reported early.

### Features

- **Check on connect**: runs automatically via Windows Task Scheduler every time you join a network, and shows a notification when something is wrong.
- **Passive checks (every network)**: only reads the admin page, **never submits a password**.
  - Whether the admin page is reachable from Wi-Fi clients
  - Router brand detection (TP-Link, ASUS, D-Link, Netgear, Xiaomi, Tenda, ZyXEL, Linksys, TOTOLINK, Mercusys, Huawei)
  - Whether the router is sitting on a first-run / "create password" screen (never configured)
  - Legacy Basic-auth firmware: shows the brand's factory credentials so the admin can confirm they were changed
  - HTTP only (login password sent in plain text)
- **Active check (authorized networks only)**: actually tries the factory credentials only for SSIDs listed in `allowlist.txt`.
- **Demo web page**: a friendly UI for non-technical users — one click, plain-language results, plus a ready-to-send report for the network admin.
- **Tutorial website**: no install; guides anyone through a self-check and generates a report for the admin. Live at <https://wifi-guard.jonasblue.me>
- **Python standard library only** — nothing to install.

### ⚠️ Legal and ethical notice

Trying to log in to a router on a network you **don't own and aren't authorized to test** may be illegal even with good intentions (e.g. Article 358 of Taiwan's Criminal Code; similar computer-misuse laws exist elsewhere). Therefore:

- By default the tool only performs passive checks and never tries a password.
- Only add networks you **own** or have **explicit permission** to test to `allowlist.txt`.
- If you find a problem, **notify the network administrator** — don't log in and change it yourself.

### Requirements

- Windows 10 / 11
- Python 3.8+, with `python` / `pythonw` on PATH

### Installation

```powershell
git clone https://github.com/JonasChen0103/wifi-guard.git
cd wifi-guard
python test_wifiguard.py   # self-test, prints "ok" when everything works
```

### Usage

#### 1. Check the current Wi-Fi manually

```powershell
python wifiguard.py
```

Example output:

```
[WARN] 連上這個 WiFi 就能打開路由器管理頁面（http，TP-Link）
[INFO] 管理頁面只有 HTTP，登入密碼會以明文傳送
```

(Messages are in Traditional Chinese: "the router admin page is reachable from this Wi-Fi" / "the admin page is HTTP only; the login password is sent in plain text".)

Every run is appended to `wifiguard.log`; findings at `WARN` or above trigger a Windows notification.

#### 2. Open the demo page (for non-technical users)

```powershell
python wifiguard.py --web
```

Your browser opens `http://127.0.0.1:8765/`. Click the check button; after about 5 seconds it shows:

- A summary: red "danger" / amber "needs attention" / green "looks fine"
- A plain-language explanation of each finding
- "Why this matters" and "What to do if there's a problem" sections
- When there's a problem, a one-click copyable report for the admin

Press `Ctrl+C` in the terminal to stop. The server listens on `127.0.0.1` only, so other devices can't connect to it; if port 8765 is taken, another port is used.

> Why not a public website? Browsers block public sites from reaching private addresses like `192.168.x.x`, so the check has to run in local Python; the page only displays the result.

#### 3. Check automatically on every Wi-Fi connect

In PowerShell:

```powershell
.\install.ps1
```

This creates a scheduled task named `WifiGuard` that runs in the background with `pythonw` on every network connection (event `NetworkProfile` 10000), including when the laptop is on battery.

Verify the installation:

```powershell
schtasks /query /tn WifiGuard
schtasks /run /tn WifiGuard     # trigger once by hand, then check wifiguard.log
```

Uninstall:

```powershell
.\install.ps1 -Uninstall
```

> If PowerShell blocks scripts, use `powershell -ExecutionPolicy Bypass -File .\install.ps1`.

#### 4. Authorized networks: test factory credentials

Edit `allowlist.txt`, one Wi-Fi name (SSID) per line; lines starting with `#` are comments:

```
# my home network
MyHome_5G
```

When you connect to these networks, in addition to the passive checks the tool tries the brand's factory credentials over HTTP Basic auth, and reports either "factory password still works" or "factory password rejected (good)".

#### 5. View the log

```powershell
Get-Content wifiguard.log -Tail 20
```

#### 6. Tutorial website (for everyone, nothing to install)

`site/index.html` is a static, guided self-check site: it shows people how to find their router's address and open its admin page themselves, then turns their answers into a verdict, next steps, and a ready-to-send **report template** for the network admin. It collects no data and never connects to the router on the user's behalf. It also links to this repo for downloading the automatic Windows tool. (The site is in Traditional Chinese.)

Deploy to Cloudflare Pages:

1. Cloudflare dashboard → Workers & Pages → Create → Pages → Connect to Git, pick this repo
2. Build settings: Framework preset **None**, Build command **empty**, Build output directory **`site`**
3. After deployment, add your domain under Custom domains

Local preview: `python -m http.server 8000 -d site`, then open `http://127.0.0.1:8000/`.

### Severity levels

| Level | Meaning | Examples |
|---|---|---|
| `HIGH` | Router could be taken over by anyone | Factory password works, first-run screen |
| `WARN` | Risky, the admin should confirm | Admin page reachable from Wi-Fi, legacy firmware with known default |
| `INFO` | Informational | HTTP only, admin page not reachable (good) |

> At home, an admin page reachable from Wi-Fi is normal; on public or classroom networks, "guest network / AP isolation" should be enabled.

### How it works

1. `netsh wlan show interfaces` gets the current Wi-Fi interface and SSID
2. `Get-NetRoute` gets that interface's default gateway (the router)
3. Fetches the gateway's home page over HTTP / HTTPS (3 s timeout, self-signed certs accepted)
4. Identifies the brand from `<title>`, the `Server` header, the auth realm, and assets the page loads; matches first-run screen keywords
5. Only if the SSID is allowlisted and the router uses HTTP Basic auth, tests the factory credentials

### Known limitations

- The active check supports HTTP Basic auth only. Newer TP-Link / ASUS login forms encrypt the password in JavaScript; in that case the tool asks you to check manually.
- First-run screen detection is keyword-based and may have false positives or negatives.
- Windows only for now.

### Troubleshooting

- **Always says "not connected to Wi-Fi" or asks for location permission**: since Windows 11 24H2, reading the Wi-Fi name requires location access. Go to Settings → Privacy & security → Location and turn on Location services and "Let desktop apps access your location".
- **The scheduled task doesn't run**: run `schtasks /run /tn WifiGuard` and check `wifiguard.log`; re-run `.\install.ps1` after moving the folder.
- **No notification**: make sure Windows notifications / Focus mode aren't hiding PowerShell's notifications.

### Security design

- Unauthorized networks are only read, never sent a password; factory credentials only ever go to the gateway itself (credentialed requests don't follow redirects and bypass system proxies).
- Everything the router returns is untrusted: the page renders it with `textContent`, notifications receive it via an environment variable, and newlines are stripped before logging.
- The demo server listens on `127.0.0.1` only, rejects foreign `Host` headers (DNS rebinding) and cross-site requests, and sets a CSP.
- To report a vulnerability in this tool, see [SECURITY.md](SECURITY.md) (private reporting).

### Project structure

| File | Description |
|---|---|
| `wifiguard.py` | Main program (checks, notification, demo web server) |
| `web.html` | Demo web page |
| `site/index.html` | Tutorial website (Cloudflare Pages) |
| `site/_headers` | Security headers for the tutorial site (CSP etc.) |
| `install.ps1` | Install / uninstall the scheduled task |
| `allowlist.txt` | SSIDs authorized for active testing |
| `test_wifiguard.py` | Self-test (run by GitHub Actions on every push) |
| `SECURITY.md` | How to report vulnerabilities |

### License

[MIT License](LICENSE)
