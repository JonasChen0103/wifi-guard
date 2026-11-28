<p align="center"><img src="site/favicon.svg" width="72" alt=""></p>

<h1 align="center">WifiGuard</h1>

<p align="center">
連上 WiFi 時，順手看一下路由器的管理頁面是不是誰都打得開。<br>
Checks whether the router's admin page is wide open every time you join a network.
</p>

<p align="center">
<a href="https://github.com/JonasChen0103/wifi-guard/actions/workflows/test.yml"><img src="https://github.com/JonasChen0103/wifi-guard/actions/workflows/test.yml/badge.svg" alt="test"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT"></a>
<img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-555" alt="Windows | macOS | Linux">
<img src="https://img.shields.io/badge/python-3.8%2B-3776ab" alt="Python 3.8+">
</p>

<p align="center"><a href="https://wifi-guard.jonasblue.me">線上自我檢查 / Online self-check</a> · <a href="#中文">中文</a> · <a href="#english">English</a></p>

---

## 中文

### 為什麼做這個

有次上課，我連上老師的 TP-Link AP，順手打開 `http://192.168.1.1/`，發現它還在用出廠密碼，連上 WiFi 的人都能登入改設定。我當下就跟老師說了。後來想想，這種事應該在連上網路的那一刻就被發現，所以寫了這支小程式。

### 它會做什麼

- 每次換網路就檢查一次（Windows 用工作排程器，macOS 用 launchd，Linux 用 systemd 使用者服務），有問題跳通知。
- 對所有網路都只做被動檢查，只讀取管理頁面，不送任何密碼：
  - 管理頁面從這個網路打不打得開
  - 是哪個廠牌（TP-Link、ASUS、D-Link、Netgear、小米、Tenda、ZyXEL、Linksys、TOTOLINK、Mercusys、華為）
  - 是不是停在「首次設定／建立密碼」畫面，也就是從來沒人設過
  - 舊款 Basic 認證韌體：列出該廠牌的出廠帳密，請管理者確認改過了
  - 是否只有 HTTP（登入密碼會用明文傳送）
- 只有寫在 `allowlist.txt` 的網路，才會實際試出廠密碼能不能登入。
- 附一個本機網頁，按一下就檢查，中英文切換，有問題時會幫你寫好給管理者的訊息。
- 只用 Python 標準函式庫，不用裝任何套件。

### 法律上要注意

在不屬於你、也沒拿到授權的網路上試著登入路由器，就算出於好意，也可能觸犯《刑法》第 358 條。所以：

- 預設只做被動檢查，不會試任何密碼。
- `allowlist.txt` 只放你自己的、或明確同意你測試的網路。
- 發現問題，直接告訴管理者，不要自己登入去改。

### 需要什麼

- Windows 10 / 11、macOS 或 Linux
- Python 3.8 以上（Windows 要讓 `python`、`pythonw` 在 PATH 裡；macOS / Linux 用 `python3`）
- Linux 若要讀 WiFi 名稱，需要 `iwgetid` 或 NetworkManager 的 `nmcli`（大多數桌面發行版都有）；通知用 `notify-send`

### 安裝

```sh
git clone https://github.com/JonasChen0103/wifi-guard.git
cd wifi-guard
python test_wifiguard.py   # 自我測試，印出 ok 就沒問題（macOS / Linux 用 python3）
```

不想用 git 的話，也可以直接[下載 ZIP](https://github.com/JonasChen0103/wifi-guard/archive/refs/heads/main.zip)。

### 怎麼用

以下指令在 macOS / Linux 請把 `python` 換成 `python3`。

**手動檢查目前的網路**

```sh
python wifiguard.py
```

```
[WARN] 連上這個網路，就打得開路由器的管理頁面（http，TP-Link）
[INFO] 管理頁面只有 HTTP，登入密碼會用明文傳送
```

訊息語言跟著系統語言，也可以用 `--lang zh` 或 `--lang en` 指定。每次結果都會記在 `wifiguard.log`，等級 `WARN` 以上會跳通知。

**開檢查網頁**

```sh
python wifiguard.py --web
```

瀏覽器會打開 `http://127.0.0.1:8765/`（8765 被占用時會自動換一個埠）。按「檢查目前的網路」，幾秒後會看到結論、每一項發現的說明，有問題時還有一段可以直接複製給管理者的訊息。右上角可以切換中英文。

網頁伺服器只聽本機 `127.0.0.1`，其他裝置連不進來。在終端機按 `Ctrl+C` 結束。

> 為什麼不做成公開網站？瀏覽器會擋公開網站存取 `192.168.x.x` 這類內網位址，所以檢查一定要由你電腦上的 Python 來做，網頁只負責顯示。

**每次連網自動檢查**

Windows（PowerShell）：

```powershell
.\install.ps1            # 通知語言跟著系統
.\install.ps1 -Lang zh   # 指定中文通知
.\install.ps1 -Uninstall # 移除
```

會建立名為 `WifiGuard` 的排程工作，每次連上網路（事件 `NetworkProfile` 10000）就用 `pythonw` 在背景跑一次，用電池時也會跑。若 PowerShell 不讓你執行腳本，改用 `powershell -ExecutionPolicy Bypass -File .\install.ps1`。確認方式：`schtasks /run /tn WifiGuard`，再看 `wifiguard.log`。

macOS / Linux：

```sh
sh install.sh              # 安裝
sh install.sh --lang zh    # 指定中文通知
sh install.sh --uninstall  # 移除
```

macOS 會裝一個 launchd 使用者代理程式，Linux 會裝一個 systemd 使用者服務，兩者都是以 `wifiguard.py --watch` 常駐，網路一有變化就檢查一次。不需要 root。

**授權網路：測試出廠密碼**

編輯 `allowlist.txt`，一行一個 WiFi 名稱（SSID），`#` 開頭是註解：

```
# 我家的網路
MyHome_5G
```

之後連上這些網路時，除了被動檢查，還會用該廠牌的出廠帳密試 HTTP Basic 登入，結果會是「出廠密碼還能登入」或「出廠密碼登不進去，很好」。

**看紀錄**

```sh
tail -n 20 wifiguard.log               # macOS / Linux
Get-Content wifiguard.log -Tail 20     # Windows
```

### 教學網站

[wifi-guard.jonasblue.me](https://wifi-guard.jonasblue.me)（原始檔在 `site/`）是不用安裝的引導式自我檢查：教你找到路由器位址、自己打開設定頁，再依你的回答給結論、處理方式，以及可以直接傳給管理者的訊息。中英文都有，網址加上 `?lang=en` 會直接開英文版。不收集任何資料，也不會替你連到路由器。

部署到 Cloudflare Pages：Workers & Pages → 建立 → Pages → 連接 Git，選這個 repo；Framework preset 選 None，Build command 留空，Build output directory 填 `site`。`site/_headers` 會一起套用 CSP 等安全標頭。

本機預覽：`python -m http.server 8000 -d site`，再打開 `http://127.0.0.1:8000/`。

### 結果等級

| 等級 | 意思 | 例子 |
|---|---|---|
| `HIGH` 危險 | 路由器可能被任何人接管 | 出廠密碼能登入、停在首次設定畫面 |
| `WARN` 注意 | 有風險，要管理者確認 | 管理頁面從 WiFi 打得開、舊款韌體 |
| `INFO` 資訊 | 參考用 | 只有 HTTP、管理頁面打不開（好事） |

在家裡，管理頁面從 WiFi 打得開很常見；但公共或教室網路應該開「AP 隔離」或訪客網路。

### 運作方式

1. 找出目前的網路和路由器位址：Windows 用 `netsh wlan` 和 `Get-NetRoute`；macOS 用 `route -n get default` 和 `ipconfig getsummary`；Linux 讀 `/proc/net/route`，WiFi 名稱用 `iwgetid` 或 `nmcli`
2. 同時用 HTTP 和 HTTPS 讀取路由器首頁（逾時 3 秒，接受自簽憑證，不經過系統 Proxy）
3. 從 `<title>`、`Server` 標頭、認證 realm 和頁面載入的檔案判斷廠牌，並比對首次設定畫面的關鍵字
4. SSID 在 allowlist 裡、而且是 HTTP Basic 認證時，才試出廠密碼

### 資安設計

- 未授權的網路只讀頁面、不送密碼。出廠密碼只會送給路由器本身：帶密碼的請求不跟隨重新導向，也不經過系統 Proxy。
- 路由器回傳的內容一律當成不可信：網頁只用 `textContent` 顯示；通知透過環境變數或命令列參數傳入，不拼進腳本；寫進紀錄前會去掉換行。
- 檢查網頁只聽 `127.0.0.1`，擋掉外部 `Host`（DNS rebinding）和跨站請求，並設定 CSP。
- 發現本工具的漏洞，請看 [SECURITY.md](SECURITY.md) 私下回報。

### 疑難排解

- **Windows 一直說沒連上 WiFi，或要定位權限**：Windows 11 24H2 起，讀 WiFi 名稱需要定位權限。到「設定 → 隱私權與安全性 → 位置」打開定位服務，並允許桌面應用程式使用。
- **macOS 看不到 WiFi 名稱**：macOS 14 以後讀 SSID 也要定位權限。沒有名稱時仍會照常檢查，只是 allowlist 對不上，不會試密碼。
- **排程沒有跑**：Windows 執行 `schtasks /run /tn WifiGuard`；Linux 看 `systemctl --user status wifiguard`；macOS 看 `launchctl list | grep wifiguard`。搬了資料夾要重新安裝。
- **沒有通知**：檢查系統的通知和專注模式設定；Linux 需要 `notify-send`。

### 已知限制

- 主動檢查只支援 HTTP Basic 認證。新款 TP-Link / ASUS 的登入表單會在瀏覽器裡加密密碼，這時會請你手動確認。
- 首次設定畫面用關鍵字判斷，可能誤判或漏判。
- macOS / Linux 每 15 秒看一次網路有沒有變。

### 檔案

| 檔案 | 說明 |
|---|---|
| `wifiguard.py` | 主程式（檢查、通知、檢查網頁的伺服器） |
| `web.html` | 本機檢查網頁 |
| `site/` | 教學網站（`index.html`、圖示、`_headers` 安全標頭） |
| `install.ps1` | Windows 安裝／移除排程工作 |
| `install.sh` | macOS / Linux 安裝／移除背景服務 |
| `allowlist.txt` | 授權測試的 SSID 清單 |
| `test_wifiguard.py` | 自我測試（GitHub Actions 每次 push 會在三種系統上跑） |
| `SECURITY.md` | 漏洞回報方式 |

### 授權

[MIT License](LICENSE)

---

## English

### Why

In class I joined my teacher's TP-Link access point, opened `http://192.168.1.1/` out of curiosity, and found it still accepted the factory password. Anyone on the Wi-Fi could have logged in and changed its settings. I told my teacher right away. Problems like this should be caught the moment you connect, so I wrote this small tool.

### What it does

- Checks every time you switch networks (Task Scheduler on Windows, launchd on macOS, a systemd user service on Linux) and notifies you when something's wrong.
- On every network it only looks. It reads the admin page and never sends a password:
  - whether the admin page is reachable from this network
  - the brand (TP-Link, ASUS, D-Link, Netgear, Xiaomi, Tenda, ZyXEL, Linksys, TOTOLINK, Mercusys, Huawei)
  - whether it's sitting on a first-run "create a password" screen, meaning nobody ever set it up
  - older Basic-auth firmware: lists the brand's factory login so the admin can confirm it was changed
  - whether it's HTTP only (the login password travels unencrypted)
- Factory passwords are tried only on networks listed in `allowlist.txt`.
- A local page: one click to check, English or Chinese, and when something's wrong it drafts a message for the network admin.
- Python standard library only. Nothing to install.

### Legal note

Trying to log in to a router on a network you don't own and aren't allowed to test can be illegal even with good intentions (for example Article 358 of Taiwan's Criminal Code; most countries have similar laws). So:

- By default it only looks and never tries a password.
- Only put networks you own, or have clear permission to test, in `allowlist.txt`.
- If you find a problem, tell the admin. Don't log in and fix it yourself.

### Requirements

- Windows 10 / 11, macOS, or Linux
- Python 3.8+ (on Windows, `python` and `pythonw` on PATH; on macOS / Linux, `python3`)
- On Linux, reading the Wi-Fi name needs `iwgetid` or NetworkManager's `nmcli` (most desktop distros have one); notifications use `notify-send`

### Install

```sh
git clone https://github.com/JonasChen0103/wifi-guard.git
cd wifi-guard
python test_wifiguard.py   # self-test, prints "ok" (use python3 on macOS / Linux)
```

Or just [download the ZIP](https://github.com/JonasChen0103/wifi-guard/archive/refs/heads/main.zip).

### Usage

On macOS / Linux, use `python3` instead of `python` below.

**Check the current network**

```sh
python wifiguard.py
```

```
[WARN] Anyone on this network can open the router's admin page (http, TP-Link)
[INFO] The admin page is HTTP only, so the login password travels unencrypted
```

Messages follow your system language; force one with `--lang en` or `--lang zh`. Every result is appended to `wifiguard.log`, and `WARN` or worse also shows a notification.

**Open the check page**

```sh
python wifiguard.py --web
```

Your browser opens `http://127.0.0.1:8765/` (another port is used if 8765 is taken). Press "Check this network" and a few seconds later you get a verdict, an explanation of each finding and, if something's wrong, a message you can copy and send to the admin. Switch languages in the top-right corner.

The server listens on `127.0.0.1` only, so other devices can't reach it. Press `Ctrl+C` in the terminal to stop.

> Why not a public website? Browsers block public sites from reaching local addresses like `192.168.x.x`, so the check has to run in Python on your machine; the page only shows the result.

**Check automatically on every connection**

Windows (PowerShell):

```powershell
.\install.ps1            # notifications follow your system language
.\install.ps1 -Lang en   # force English notifications
.\install.ps1 -Uninstall # remove
```

This creates a scheduled task named `WifiGuard` that runs once with `pythonw` whenever you connect to a network (`NetworkProfile` event 10000), including on battery. If PowerShell blocks scripts, use `powershell -ExecutionPolicy Bypass -File .\install.ps1`. To test it, run `schtasks /run /tn WifiGuard` and look at `wifiguard.log`.

macOS / Linux:

```sh
sh install.sh              # install
sh install.sh --lang en    # force English notifications
sh install.sh --uninstall  # remove
```

On macOS this installs a launchd user agent, on Linux a systemd user service. Both keep `wifiguard.py --watch` running and check again whenever the network changes. No root needed.

**Authorized networks: test the factory password**

Edit `allowlist.txt`, one Wi-Fi name (SSID) per line; lines starting with `#` are comments:

```
# my home network
MyHome_5G
```

On these networks it also tries the brand's factory login over HTTP Basic auth and reports "The factory password still works" or "The factory password doesn't work. Good".

**Read the log**

```sh
tail -n 20 wifiguard.log               # macOS / Linux
Get-Content wifiguard.log -Tail 20     # Windows
```

### Tutorial site

[wifi-guard.jonasblue.me](https://wifi-guard.jonasblue.me) (source in `site/`) is a guided self-check that needs no install. It shows you how to find the router's address and open its settings page yourself, then gives a verdict, next steps, and a message you can send to the admin. It's in Chinese and English; add `?lang=en` to the URL to open the English version directly. It collects nothing and never connects to your router for you.

Deploying to Cloudflare Pages: Workers & Pages → Create → Pages → Connect to Git, pick this repo; Framework preset None, empty build command, build output directory `site`. `site/_headers` adds CSP and other security headers.

Local preview: `python -m http.server 8000 -d site`, then open `http://127.0.0.1:8000/`.

### Severity levels

| Level | Meaning | Examples |
|---|---|---|
| `HIGH` | Anyone could take over the router | Factory password works, first-run setup screen |
| `WARN` | Risky; the admin should check | Admin page reachable from the Wi-Fi, older firmware |
| `INFO` | For reference | HTTP only, admin page not reachable (good) |

At home it's normal for the admin page to be reachable over Wi-Fi. Public and classroom networks should use client (AP) isolation or a guest network.

### How it works

1. Find the current network and router address: `netsh wlan` and `Get-NetRoute` on Windows; `route -n get default` and `ipconfig getsummary` on macOS; `/proc/net/route` plus `iwgetid` or `nmcli` on Linux
2. Fetch the router's home page over HTTP and HTTPS at the same time (3 s timeout, self-signed certificates accepted, system proxy bypassed)
3. Work out the brand from `<title>`, the `Server` header, the auth realm and the files the page loads; look for first-run screen keywords
4. Only if the SSID is in the allowlist and the router uses HTTP Basic auth, try the factory login

### Security design

- Networks you haven't authorized are only read, never sent a password. Factory credentials only ever go to the router itself: requests carrying them don't follow redirects and bypass system proxies.
- Everything the router sends back is treated as untrusted: the page shows it with `textContent`; notifications get it through an environment variable or a command-line argument, never spliced into a script; newlines are stripped before logging.
- The check page listens on `127.0.0.1` only, rejects foreign `Host` headers (DNS rebinding) and cross-site requests, and sets a CSP.
- To report a vulnerability in WifiGuard, see [SECURITY.md](SECURITY.md).

### Troubleshooting

- **Windows keeps saying you're not on Wi-Fi, or asks for location access**: since Windows 11 24H2, reading the Wi-Fi name needs location access. Go to Settings → Privacy & security → Location, turn on Location services and let desktop apps use it.
- **macOS shows no Wi-Fi name**: since macOS 14, reading the SSID also needs location access. The check still runs; it just can't match the allowlist, so no password is tried.
- **The background check doesn't run**: Windows `schtasks /run /tn WifiGuard`; Linux `systemctl --user status wifiguard`; macOS `launchctl list | grep wifiguard`. Reinstall after moving the folder.
- **No notifications**: check your system's notification and Focus settings; Linux needs `notify-send`.

### Known limitations

- The factory-password test only supports HTTP Basic auth. Newer TP-Link / ASUS login forms encrypt the password in the browser; in that case you're asked to check by hand.
- First-run screen detection is keyword-based and can be wrong either way.
- On macOS / Linux the network is polled every 15 seconds.

### Files

| File | What it is |
|---|---|
| `wifiguard.py` | The program (checks, notifications, check-page server) |
| `web.html` | Local check page |
| `site/` | Tutorial site (`index.html`, icons, `_headers` security headers) |
| `install.ps1` | Install / remove the Windows scheduled task |
| `install.sh` | Install / remove the macOS / Linux background service |
| `allowlist.txt` | SSIDs authorized for the factory-password test |
| `test_wifiguard.py` | Self-test (GitHub Actions runs it on all three systems on every push) |
| `SECURITY.md` | How to report vulnerabilities |

### License

[MIT License](LICENSE)
