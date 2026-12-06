"""WifiGuard: when you join a network, check whether the router's admin page is left open.

Windows, macOS and Linux. Passive on every network (never sends a password). Tries factory
credentials only when the SSID is listed in allowlist.txt (networks you own / are authorized to test).
Every message is a (Chinese, English) pair; LANG picks one for the console, log and notifications.
"""
import base64
import concurrent.futures
import datetime
import html
import locale
import os
import pathlib
import re
import socket
import ssl
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SEV = {"HIGH": 3, "WARN": 2, "INFO": 1}
LANG = 0  # 0 = 中文, 1 = English; set in __main__

# keyword -> (brand, known factory default creds)
BRANDS = {
    "tp-link": ("TP-Link", [("admin", "admin")]),
    "tplink": ("TP-Link", [("admin", "admin")]),
    "tpencrypt": ("TP-Link", [("admin", "admin")]),  # newer TP-Link login page has no title, only this asset
    "jquery.tp": ("TP-Link", [("admin", "admin")]),
    "asus": ("ASUS", [("admin", "admin")]),
    "d-link": ("D-Link", [("admin", ""), ("admin", "admin")]),
    "netgear": ("Netgear", [("admin", "password")]),
    "xiaomi": ("Xiaomi", []),
    "miwifi": ("Xiaomi", []),
    "tenda": ("Tenda", [("admin", "admin")]),
    "zyxel": ("ZyXEL", [("admin", "1234")]),
    "linksys": ("Linksys", [("admin", "admin")]),
    "totolink": ("TOTOLINK", [("admin", "admin")]),
    "mercusys": ("Mercusys", []),
    "huawei": ("Huawei", []),
}
# ponytail: substring heuristic on the pre-login page; add vendor-specific markers as false positives/negatives show up
UNCONFIGURED = ["create a password", "create an administrator password", "set up your password",
                "quick setup", "設定密碼", "设置密码", "建立密碼", "创建密码"]

NO_LOCATION = ("Windows 要有「位置」權限才讀得到 WiFi 名稱。到 設定 → 隱私權與安全性 → 位置，打開定位服務，並允許桌面應用程式使用。",
               "Windows needs Location access to read the Wi-Fi name. Open Settings → Privacy & security → Location, "
               "turn on Location services and let desktop apps use it.")
NO_WIFI = ("沒有連上 WiFi", "Not connected to Wi-Fi")
NO_NETWORK = ("沒有連上網路", "Not connected to a network")
NO_GATEWAY = ("找不到路由器（預設閘道）", "No router (default gateway) found")


def run(cmd, **env):
    try:
        out = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, env={**os.environ, **env}).stdout
    except OSError:  # tool not installed (e.g. iwgetid on a minimal Linux)
        return ""
    return "\n".join(map(decode_line, out.splitlines()))


def decode_line(b):
    # netsh prints SSIDs as raw UTF-8 bytes but labels in the OEM code page, so decode per line
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("oem" if os.name == "nt" else "utf-8", "replace")


def wifi_info():
    """Windows: return (interface_name, ssid, need_location) for the first connected Wi-Fi interface."""
    out = run(["netsh", "wlan", "show", "interfaces"])
    return parse_netsh(out) + ("privacy-location" in out,)  # Win11 24H2+ hides WLAN info without location permission


def parse_netsh(out):
    for block in re.split(r"\n\s*\n", out):
        # labels are localized ("Name" / "名稱"), but the interface name is always the block's first field
        name = re.search(r"^ {4}[^:\r\n]+?\s*:\s*(.+?)\s*$", block, re.M)
        ssid = re.search(r"^\s*SSID\s*:\s*(.+?)\s*$", block, re.M)
        if name and ssid:
            return name[1], ssid[1]
    return None, None


def gateway(iface):
    out = run(["powershell", "-NoProfile", "-Command",
               "(Get-NetRoute -DestinationPrefix 0.0.0.0/0 -InterfaceAlias $env:WG_IF "
               "| Sort-Object RouteMetric | Select-Object -First 1).NextHop"], WG_IF=iface)
    return out.strip() or None


def parse_proc_route(text):
    """Linux /proc/net/route -> (gateway, iface) of the lowest-metric default route."""
    routes = []
    for line in text.splitlines()[1:]:
        f = line.split()
        if len(f) > 6 and f[1] == "00000000" and int(f[3], 16) & 2:  # default route with RTF_GATEWAY
            routes.append((int(f[6]), socket.inet_ntoa(struct.pack("<L", int(f[2], 16))), f[0]))
    return min(routes)[1:] if routes else (None, None)


def parse_route_get(out):
    """macOS `route -n get default` -> (gateway, iface)."""
    gw = re.search(r"gateway:\s*(\S+)", out)
    iface = re.search(r"interface:\s*(\S+)", out)
    return (gw[1], iface[1]) if gw and iface else (None, None)


def network():
    """Return (ssid, gateway, note). ssid may be None when the OS hides it; note explains a missing gateway."""
    if os.name == "nt":
        iface, ssid, need_location = wifi_info()
        if not ssid:
            return None, None, NO_LOCATION if need_location else NO_WIFI
        return ssid, gateway(iface), None
    if sys.platform == "darwin":
        gw, iface = parse_route_get(run(["route", "-n", "get", "default"]))
        if not gw:
            return None, None, NO_NETWORK
        m = re.search(r"^\s*SSID\s*:\s*(.+?)\s*$", run(["ipconfig", "getsummary", iface]), re.M)
        ssid = m[1] if m and m[1] != "<redacted>" else None  # macOS 15 redacts it without location access
        if not ssid:
            m = re.search(r"Network:\s*(.+?)\s*$", run(["networksetup", "-getairportnetwork", iface]), re.M)
            ssid = m and m[1]
        return ssid, gw, None
    try:
        gw, iface = parse_proc_route(pathlib.Path("/proc/net/route").read_text())
    except OSError:
        gw = iface = None
    if not gw:
        return None, None, NO_NETWORK
    ssid = run(["iwgetid", "-r", iface]).strip()
    if not ssid:  # NetworkManager prints "yes:My\:SSID"
        m = re.search(r"^yes:(.+)$", run(["nmcli", "-t", "-f", "active,ssid", "dev", "wifi"]), re.M)
        ssid = m and m[1].replace("\\:", ":")
    return ssid or None, gw, None


class SameHostRedirect(urllib.request.HTTPRedirectHandler):
    """The router is untrusted: never follow it to another host, never replay credentials."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        same_host = urllib.parse.urlsplit(newurl).hostname == urllib.parse.urlsplit(req.full_url).hostname
        if req.has_header("Authorization") or not same_host:
            return None  # surfaces as HTTPError with the 3xx status
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),  # gateway must be hit directly, never via a system proxy
    urllib.request.HTTPSHandler(context=ssl._create_unverified_context()),  # routers use self-signed certs
    SameHostRedirect)


def fetch(url, auth=None):
    """Return (status, headers{lower: value}, body) or None if unreachable."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        req.add_header("Authorization", "Basic " + token)
    try:
        r = OPENER.open(req, timeout=3)
    except urllib.error.HTTPError as e:
        r = e
    except Exception:
        return None
    body = r.read(200_000).decode("utf-8", "ignore")
    return r.status, {k.lower(): v for k, v in r.headers.items()}, body


def identify(headers, page):
    """Return (brand, creds, label) from title / Server header / auth realm."""
    title = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
    realm = re.search(r'realm="([^"]*)"', headers.get("www-authenticate", ""), re.I)
    # collapse whitespace: page text is attacker-controlled and ends up in the log / notifications
    label = " ".join(" ".join(x for x in [title and title[1], headers.get("server"), realm and realm[1]] if x).split())
    for text in (label, page):  # headers/title first, then page body (asset names)
        for key, (brand, creds) in BRANDS.items():
            if re.search(r"\b" + re.escape(key), text, re.I):
                return brand, creds, label
    return None, [], label


def analyze(scheme, status, headers, page):
    """Pure check of one admin-page response. Returns [(severity, (zh, en))]."""
    brand, creds, label = identify(headers, page)
    who = brand or label[:60]
    wz, we = f"{who} " if who else "這台路由器", who or "The router"  # space between Latin brand and CJK
    out = [("WARN", (f"連上這個網路，就打得開路由器的管理頁面（{scheme}，{who or '廠牌不明'}）",
                     f"Anyone on this network can open the router's admin page ({scheme}, {who or 'unknown brand'})"))]
    if any(m in page.lower() for m in UNCONFIGURED):
        out.append(("HIGH", (f"{wz}停在首次設定畫面，還沒設過管理密碼，誰先打開誰就能接管",
                             f"{we} is sitting on its first-run setup screen with no admin password yet. "
                             "Whoever opens it first can take it over")))
    if status == 401 and basic_auth(headers):
        hz = "、".join(f"{u} / {p or '（空白）'}" for u, p in creds) or "不明"
        he = ", ".join(f"{u} / {p or '(blank)'}" for u, p in creds) or "unknown"
        out.append(("WARN", (f"{wz}是舊款韌體，出廠帳密是 {hz}，請管理者確認已經改掉",
                             f"{we} runs older firmware whose factory login is {he}. Ask the admin to confirm it was changed")))
    return out


def basic_auth(headers):
    return "basic" in headers.get("www-authenticate", "").lower()


def active_check(url, headers, page):
    """Only called for allowlisted SSIDs. Tries factory defaults over HTTP Basic auth."""
    # ponytail: Basic auth only; newer TP-Link/ASUS use JS-encrypted login forms -> "check manually"; add per-vendor handlers if needed
    if not basic_auth(headers):
        return [("INFO", ("這台的登入方式沒辦法自動測試，請自己試試出廠密碼還能不能登入",
                          "This login form can't be tested automatically. Try the factory password yourself"))]
    _, creds, _ = identify(headers, page)
    for u, p in creds or [("admin", "admin")]:
        r = fetch(url, auth=(u, p))
        if r and r[0] == 200:
            return [("HIGH", (f"出廠密碼還能登入：{u} / {p or '（空白）'}",
                              f"The factory password still works: {u} / {p or '(blank)'}"))]
    return [("INFO", ("出廠密碼登不進去，很好", "The factory password doesn't work. Good"))]


def load_allowlist():
    try:
        lines = (HERE / "allowlist.txt").read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return set()
    return {s.strip() for s in lines if s.strip() and not s.strip().startswith("#")}


def notify(msg):
    # SSID / page title are attacker-controlled: pass them as data (env var / argv), never splice into a script
    msg = msg[:250]
    if os.name == "nt":
        ps = ("Add-Type -AssemblyName System.Windows.Forms;"
              "$n=New-Object System.Windows.Forms.NotifyIcon;"
              "$n.Icon=[System.Drawing.SystemIcons]::Warning;$n.Visible=$true;"
              "$n.ShowBalloonTip(10000,'WifiGuard',$env:WG_MSG,'Warning');"
              "Start-Sleep 10;$n.Dispose()")
        cmd, env = ["powershell", "-NoProfile", "-Command", ps], {**os.environ, "WG_MSG": msg}
    elif sys.platform == "darwin":
        cmd, env = ["osascript", "-e", "on run argv", "-e",
                    'display notification (item 1 of argv) with title "WifiGuard"', "-e", "end run", msg], None
    else:
        cmd, env = ["notify-send", "WifiGuard", html.escape(msg)], None  # notify-send renders markup
    try:
        subprocess.Popen(cmd, creationflags=NO_WINDOW, env=env)
    except OSError:
        pass  # no notifier installed; the log still has it


def check():
    """Run all checks on the current network. Returns {ssid, gw, allowlisted, findings}."""
    ssid, gw, note = network()
    allowlisted = bool(ssid) and ssid in load_allowlist()
    findings = []
    if not gw:
        findings.append(("INFO", note or NO_GATEWAY))
    else:
        with concurrent.futures.ThreadPoolExecutor() as pool:
            resp = dict(zip(("http", "https"), pool.map(fetch, (f"http://{gw}/", f"https://{gw}/"))))
        scheme = "http" if resp["http"] else "https"
        if resp[scheme]:
            findings += analyze(scheme, *resp[scheme])
            if allowlisted:
                findings += active_check(f"{scheme}://{gw}/", resp[scheme][1], resp[scheme][2])
        else:
            findings.append(("INFO", ("從這個網路打不開管理頁面，很好", "The admin page isn't reachable from this network. Good")))
        if resp["http"] and not resp["https"]:
            findings.append(("INFO", ("管理頁面只有 HTTP，登入密碼會用明文傳送",
                                      "The admin page is HTTP only, so the login password travels unencrypted")))
    return {"ssid": ssid, "gw": gw, "allowlisted": allowlisted, "findings": findings}


def make_server(port):
    """Local check page on 127.0.0.1 only. The page calls /scan, Python does the actual check."""
    import json
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            p = self.server.server_address[1]
            if self.headers.get("Host") not in (f"127.0.0.1:{p}", f"localhost:{p}"):
                return self.send_error(403)  # blocks DNS-rebinding sites from calling /scan
            if self.headers.get("Sec-Fetch-Site", "none") not in ("same-origin", "none"):
                return self.send_error(403)  # blocks other sites from triggering scans (CSRF)
            if self.path == "/":
                body, ctype = (HERE / "web.html").read_bytes(), "text/html; charset=utf-8"
            elif self.path == "/scan":
                body, ctype = json.dumps(check(), ensure_ascii=False).encode(), "application/json"
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; "
                             "style-src 'unsafe-inline'; img-src data:; connect-src 'self'; base-uri 'none'; "
                             "frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def report(r):
    """Print, log, and notify (WARN and above) one check result."""
    lines = [f"[{s}] {m[LANG]}" for s, m in r["findings"]]
    if sys.stdout:
        print("\n".join(lines))
    if not r["gw"]:
        return
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    with open(HERE / "wifiguard.log", "a", encoding="utf-8") as f:
        f.write(f"{stamp} ssid={r['ssid']!r} gw={r['gw']} " + " | ".join(lines) + "\n")
    worst = max(r["findings"], key=lambda x: SEV[x[0]], default=None)
    if worst and SEV[worst[0]] >= SEV["WARN"]:
        notify(f"{r['ssid'] or r['gw']}{('：', ': ')[LANG]}{worst[1][LANG]}")


def main():
    """One-shot check (Windows runs this from the network-connect task)."""
    for _ in range(5):  # DHCP may not be done when the connect event fires
        r = check()
        if r["gw"] or sys.stdout:  # only the background task (pythonw) waits
            break
        time.sleep(2)
    report(r)


def watch():
    """macOS / Linux background mode: check again whenever the network changes."""
    # ponytail: polls every 15 s; switch to NetworkManager dispatcher / SCDynamicStore events if that ever matters
    last = None
    while True:
        ssid, gw, _ = network()
        if gw and (ssid, gw) != last:
            report(check())
        last = (ssid, gw)
        time.sleep(15)


def pick_lang(argv):
    if "--lang" in argv[:-1]:
        return 1 if argv[argv.index("--lang") + 1].lower().startswith("en") else 0
    loc = os.environ.get("LC_ALL") or os.environ.get("LANG") or locale.getlocale()[0] or ""
    return 0 if re.match(r"zh|chinese", loc, re.I) else 1


if __name__ == "__main__":
    if sys.stdout:  # None under pythonw; cp1252 consoles can't print Chinese
        sys.stdout.reconfigure(encoding="utf-8")
    LANG = pick_lang(sys.argv)
    if "--web" in sys.argv:
        import webbrowser
        try:
            srv = make_server(8765)
        except OSError:  # port taken: let the OS pick one
            srv = make_server(0)
        url = f"http://127.0.0.1:{srv.server_address[1]}/"
        print((f"WifiGuard 網頁：{url}（按 Ctrl+C 結束）", f"WifiGuard page: {url} (Ctrl+C to stop)")[LANG])
        webbrowser.open(url)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    elif "--watch" in sys.argv:
        watch()
    else:
        main()
