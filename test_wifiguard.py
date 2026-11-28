from unittest import mock

import wifiguard as w


def sev(findings):
    return {s for s, _ in findings}


# old TP-Link Basic-auth firmware
f = w.analyze("http", 401, {"www-authenticate": 'Basic realm="TP-LINK Wireless N Router WR840N"'}, "")
assert "WARN" in sev(f) and any("admin / admin" in m[0] and "admin / admin" in m[1] for _, m in f), f
assert "HIGH" not in sev(f)

# first-run page
f = w.analyze("http", 200, {}, "<title>TP-Link</title><h1>Create a password to protect your router</h1>")
assert "HIGH" in sev(f) and all("TP-Link" in t for t in f[0][1]), f

# ordinary configured login page: reachable warning only
f = w.analyze("http", 200, {"server": "lighttpd"}, "<title>Opening...</title><input type=password>")
assert sev(f) == {"WARN"}, f

# brand detection
assert w.identify({}, "<title>ASUS Login</title>")[0] == "ASUS"
assert w.identify({}, "<title>Hello</title>")[0] is None
assert w.identify({}, '<script src="../js/tpEncrypt.js"></script>')[0] == "TP-Link"
assert w.identify({}, "<title>Student attendance</title>")[0] is None

# active check: never sends auth for non-Basic login, finds working default for Basic
with mock.patch.object(w, "fetch") as fake:
    assert "自己" in w.active_check("http://gw/", {}, "")[0][1][0]
    fake.assert_not_called()
    fake.return_value = (200, {}, "")
    r = w.active_check("http://gw/", {"www-authenticate": 'Basic realm="TP-LINK"'}, "")
    assert r[0][0] == "HIGH" and "admin / admin" in r[0][1][1], r

# netsh parsing: localized labels, first connected interface, location-permission notice
ZH = """系統上有 2 個介面:

    名稱                   : 乙太網路 2
    狀態                   : 已中斷連線

    名稱                   : Wi-Fi
    GUID                   : d4783a3a
    狀態                   : 已連線
    SSID                   : 教室 AP: 3F
    BSSID                  : 3a:17:aa:c3:e3:60
"""
assert w.parse_netsh(ZH) == ("Wi-Fi", "教室 AP: 3F"), w.parse_netsh(ZH)
assert w.decode_line("    SSID : 教室’s AP".encode()) == "    SSID : 教室’s AP"
assert w.decode_line(b"\xa6W\xba\xd9 : Wi-Fi")  # cp950 label: falls back to OEM, never raises
assert w.parse_netsh("Network shell commands need location permission ... ms-settings:privacy-location") == (None, None)

# page text can't inject new log lines
assert w.identify({}, "<title>evil\n2026 ssid='x' [HIGH] fake</title>")[2] == "evil 2026 ssid='x' [HIGH] fake"

# fetch: follows same-host redirects only, never replays credentials
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
class R(BaseHTTPRequestHandler):
    def do_GET(self):
        p = self.server.server_address[1]
        if self.path in ("/same", "/cross"):
            host = "127.0.0.1" if self.path == "/same" else "localhost"
            self.send_response(302); self.send_header("Location", f"http://{host}:{p}/end")
        else:
            self.send_response(200)
        self.send_header("Content-Length", "0"); self.end_headers()
    def log_message(self, *a): pass
import threading
rs = ThreadingHTTPServer(("127.0.0.1", 0), R)
threading.Thread(target=rs.serve_forever, daemon=True).start()
base = f"http://127.0.0.1:{rs.server_address[1]}"
assert w.fetch(base + "/same")[0] == 200
assert w.fetch(base + "/cross")[0] == 302
assert w.fetch(base + "/same", auth=("admin", "admin"))[0] == 302
rs.shutdown()

# routes: Linux /proc/net/route (lowest metric wins), macOS `route -n get default`
PROC = """Iface	Destination	Gateway 	Flags	RefCnt	Use	Metric	Mask
wlan0	00000000	0101A8C0	0003	0	0	600	00000000
eth0	00000000	0100000A	0003	0	0	100	00000000
wlan0	0001A8C0	00000000	0001	0	0	600	00FFFFFF
"""
assert w.parse_proc_route(PROC) == ("10.0.0.1", "eth0"), w.parse_proc_route(PROC)
assert w.parse_proc_route(PROC.splitlines()[0]) == (None, None)
MAC = """   route to: default
destination: default
       mask: default
    gateway: 192.168.50.1
  interface: en0
"""
assert w.parse_route_get(MAC) == ("192.168.50.1", "en0")
assert w.parse_route_get("route: writing to routing socket: not in table") == (None, None)

# every message exists in both languages
assert all(len(m) == 2 and all(m) for _, m in w.analyze("http", 401, {"www-authenticate": "Basic"}, "quick setup"))
assert w.pick_lang(["x", "--lang", "en"]) == 1 and w.pick_lang(["x", "--lang", "zh"]) == 0

# web UI: serves the page, rejects foreign Host headers (DNS rebinding)
import urllib.error, urllib.request
srv = w.make_server(0)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
assert urllib.request.urlopen(f"http://127.0.0.1:{port}/").status == 200
try:
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/scan", headers={"Host": "evil.example"}))
    assert False, "foreign Host accepted"
except urllib.error.HTTPError as e:
    assert e.code == 403
try:
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/scan", headers={"Sec-Fetch-Site": "cross-site"}))
    assert False, "cross-site request accepted"
except urllib.error.HTTPError as e:
    assert e.code == 403
assert "frame-ancestors 'none'" in urllib.request.urlopen(f"http://127.0.0.1:{port}/").headers["Content-Security-Policy"]
srv.shutdown()

print("ok")
