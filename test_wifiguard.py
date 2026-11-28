from unittest import mock

import wifiguard as w


def sev(findings):
    return {s for s, _ in findings}


# old TP-Link Basic-auth firmware
f = w.analyze("http", 401, {"www-authenticate": 'Basic realm="TP-LINK Wireless N Router WR840N"'}, "")
assert "WARN" in sev(f) and any("admin/admin" in m for _, m in f), f
assert "HIGH" not in sev(f)

# first-run page
f = w.analyze("http", 200, {}, "<title>TP-Link</title><h1>Create a password to protect your router</h1>")
assert "HIGH" in sev(f) and "TP-Link" in f[0][1], f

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
    assert "手動" in w.active_check("http://gw/", {}, "")[0][1]
    fake.assert_not_called()
    fake.return_value = (200, {}, "")
    r = w.active_check("http://gw/", {"www-authenticate": 'Basic realm="TP-LINK"'}, "")
    assert r[0][0] == "HIGH" and "admin/admin" in r[0][1], r

# web UI: serves the page, rejects foreign Host headers (DNS rebinding)
import threading, urllib.error, urllib.request
srv = w.make_server(0)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
assert urllib.request.urlopen(f"http://127.0.0.1:{port}/").status == 200
try:
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{port}/scan", headers={"Host": "evil.example"}))
    assert False, "foreign Host accepted"
except urllib.error.HTTPError as e:
    assert e.code == 403
srv.shutdown()

print("ok")
