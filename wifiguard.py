"""WifiGuard: on Wi-Fi connect, check whether the gateway's admin page looks unsecured.

Passive on every network (never sends a password). Tries default credentials
only when the SSID is listed in allowlist.txt (networks you own / are authorized to test).
"""
import base64
import concurrent.futures
import datetime
import os
import pathlib
import re
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SEV = {"HIGH": 3, "WARN": 2, "INFO": 1}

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


def run(cmd, **env):
    out = subprocess.run(cmd, capture_output=True, creationflags=NO_WINDOW, env={**os.environ, **env}).stdout
    return "\n".join(map(decode_line, out.splitlines()))


def decode_line(b):
    # netsh prints SSIDs as raw UTF-8 bytes but labels in the OEM code page, so decode per line
    try:
        return b.decode("utf-8")
    except UnicodeDecodeError:
        return b.decode("oem", "replace")


def wifi_info():
    """Return (interface_name, ssid, need_location) for the first connected Wi-Fi interface."""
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


def identify(headers, html):
    """Return (brand, creds, label) from title / Server header / auth realm."""
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    realm = re.search(r'realm="([^"]*)"', headers.get("www-authenticate", ""), re.I)
    # collapse whitespace: page text is attacker-controlled and ends up in the log / notifications
    label = " ".join(" ".join(x for x in [title and title[1], headers.get("server"), realm and realm[1]] if x).split())
    for text in (label, html):  # headers/title first, then page body (asset names)
        for key, (brand, creds) in BRANDS.items():
            if re.search(r"\b" + re.escape(key), text, re.I):
                return brand, creds, label
    return None, [], label


def analyze(scheme, status, headers, html):
    """Pure check of one admin-page response. Returns [(severity, message)]."""
    brand, creds, label = identify(headers, html)
    who = brand or label[:60] or "未知裝置"
    out = [("WARN", f"連上這個 WiFi 就能打開路由器管理頁面（{scheme}，{who}）")]
    low = html.lower()
    if any(m in low for m in UNCONFIGURED):
        out.append(("HIGH", f"{who} 看起來還沒設定過（出現首次設定 / 建立密碼畫面），任何人都能接管"))
    if status == 401 and basic_auth(headers):
        hint = "、".join(f"{u}/{p or '（空白）'}" for u, p in creds) or "未知"
        out.append(("WARN", f"{who} 是舊款韌體，出廠密碼為 {hint}，請管理者確認已修改"))
    return out


def basic_auth(headers):
    return "basic" in headers.get("www-authenticate", "").lower()


def active_check(url, headers, html):
    """Only called for allowlisted SSIDs. Tries factory defaults over HTTP Basic auth."""
    # ponytail: Basic auth only; newer TP-Link/ASUS use JS-encrypted login forms -> "check manually"; add per-vendor handlers if needed
    if not basic_auth(headers):
        return [("INFO", "這台的登入方式無法自動測試，請手動確認是否仍為出廠密碼")]
    _, creds, _ = identify(headers, html)
    for cred in creds or [("admin", "admin")]:
        r = fetch(url, auth=cred)
        if r and r[0] == 200:
            return [("HIGH", f"出廠密碼仍然可以登入：{cred[0]}/{cred[1] or '（空白）'}")]
    return [("INFO", "出廠密碼無法登入（很好）")]


def load_allowlist():
    try:
        lines = (HERE / "allowlist.txt").read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return set()
    return {s.strip() for s in lines if s.strip() and not s.strip().startswith("#")}


def notify(msg):
    # message goes through an env var: SSID / page title are attacker-controlled, never splice into the script
    ps = ("Add-Type -AssemblyName System.Windows.Forms;"
          "$n=New-Object System.Windows.Forms.NotifyIcon;"
          "$n.Icon=[System.Drawing.SystemIcons]::Warning;$n.Visible=$true;"
          "$n.ShowBalloonTip(10000,'WifiGuard',$env:WG_MSG,'Warning');"
          "Start-Sleep 10;$n.Dispose()")
    subprocess.Popen(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW,
                     env={**os.environ, "WG_MSG": msg[:250]})


def check():
    """Run all checks on the current Wi-Fi. Returns {ssid, gw, allowlisted, findings}."""
    iface, ssid, need_location = wifi_info()
    if not ssid:
        msg = ("Windows 需要「定位」權限才能讀取 WiFi 名稱：設定 → 隱私權與安全性 → 位置，開啟並允許桌面應用程式存取"
               if need_location else "目前沒有連上 WiFi")
        return {"ssid": None, "gw": None, "allowlisted": False, "findings": [("INFO", msg)]}
    gw = gateway(iface)
    allowlisted = ssid in load_allowlist()
    findings = []
    if not gw:
        findings.append(("INFO", "找不到預設閘道"))
    else:
        with concurrent.futures.ThreadPoolExecutor() as pool:
            resp = dict(zip(("http", "https"), pool.map(fetch, (f"http://{gw}/", f"https://{gw}/"))))
        scheme = "http" if resp["http"] else "https"
        if resp[scheme]:
            findings += analyze(scheme, *resp[scheme])
            if allowlisted:
                findings += active_check(f"{scheme}://{gw}/", resp[scheme][1], resp[scheme][2])
        else:
            findings.append(("INFO", "連上 WiFi 也打不開管理頁面（很好）"))
        if resp["http"] and not resp["https"]:
            findings.append(("INFO", "管理頁面只有 HTTP，登入密碼會以明文傳送"))
    return {"ssid": ssid, "gw": gw, "allowlisted": allowlisted, "findings": findings}


def make_server(port):
    """Local demo UI on 127.0.0.1 only. The page calls /scan, Python does the actual check."""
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
                             "style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    for _ in range(5):  # DHCP may not be done when the connect event fires
        r = check()
        if r["gw"] or sys.stdout:  # only the background task (pythonw) waits
            break
        time.sleep(2)
    ssid, findings = r["ssid"], r["findings"]
    if sys.stdout:
        print("\n".join(f"[{s}] {m}" for s, m in findings))
    if not ssid:
        return
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    with open(HERE / "wifiguard.log", "a", encoding="utf-8") as f:
        f.write(f"{stamp} ssid={ssid!r} gw={r['gw']} " + " | ".join(f"[{s}] {m}" for s, m in findings) + "\n")
    worst = max(findings, key=lambda x: SEV[x[0]], default=None)
    if worst and SEV[worst[0]] >= SEV["WARN"]:
        notify(f"{ssid}：{worst[1]}")


if __name__ == "__main__":
    if sys.stdout:  # None under pythonw; cp1252 consoles can't print Chinese
        sys.stdout.reconfigure(encoding="utf-8")
    if "--web" in sys.argv:
        import webbrowser
        try:
            srv = make_server(8765)
        except OSError:  # port taken: let the OS pick one
            srv = make_server(0)
        url = f"http://127.0.0.1:{srv.server_address[1]}/"
        print(f"WifiGuard 網頁：{url}  （Ctrl+C 結束）")
        webbrowser.open(url)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
    else:
        main()
