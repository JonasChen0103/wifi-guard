#!/bin/sh
# Run WifiGuard in the background on macOS (launchd) or Linux (systemd user service).
#   sh install.sh               install
#   sh install.sh --lang zh     install, notifications in Chinese (default: follows your system language)
#   sh install.sh --uninstall   remove
set -eu
DIR=$(cd "$(dirname "$0")" && pwd)
LANG_ARG=""
[ "${1:-}" = "--lang" ] && LANG_ARG="${2:-}"
case "$LANG_ARG" in ""|zh|en) ;; *) echo "--lang must be zh or en" >&2; exit 1 ;; esac

case "$(uname)" in
Darwin)
  PLIST="$HOME/Library/LaunchAgents/me.jonasblue.wifiguard.plist"
  launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
  if [ "${1:-}" = "--uninstall" ]; then rm -f "$PLIST"; echo "WifiGuard removed."; exit 0; fi
  PY=$(command -v python3) || { echo "python3 not found. Install it from python.org first." >&2; exit 1; }
  xml() { printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }
  LANG_XML=""
  [ -n "$LANG_ARG" ] && LANG_XML="<string>--lang</string><string>$(xml "$LANG_ARG")</string>"
  mkdir -p "$(dirname "$PLIST")"
  cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>me.jonasblue.wifiguard</string>
  <key>ProgramArguments</key><array>
    <string>$(xml "$PY")</string><string>$(xml "$DIR/wifiguard.py")</string><string>--watch</string>$LANG_XML
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ProcessType</key><string>Background</string>
</dict></plist>
EOF
  launchctl bootstrap "gui/$(id -u)" "$PLIST"
  ;;
Linux)
  UNIT="$HOME/.config/systemd/user/wifiguard.service"
  if [ "${1:-}" = "--uninstall" ]; then
    systemctl --user disable --now wifiguard 2>/dev/null || true
    rm -f "$UNIT"; systemctl --user daemon-reload; echo "WifiGuard removed."; exit 0
  fi
  PY=$(command -v python3) || { echo "python3 not found. Install it with your package manager first." >&2; exit 1; }
  # ponytail: assumes the path has no '%' or '"' (systemd specifiers); move the folder if yours does
  mkdir -p "$(dirname "$UNIT")"
  cat > "$UNIT" <<EOF
[Unit]
Description=WifiGuard: check the router whenever the network changes

[Service]
ExecStart="$PY" "$DIR/wifiguard.py" --watch ${LANG_ARG:+--lang "$LANG_ARG"}
Restart=on-failure
NoNewPrivileges=yes

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable --now wifiguard
  ;;
*) echo "Unsupported system. On Windows use install.ps1." >&2; exit 1 ;;
esac
echo "WifiGuard installed. It checks again whenever your network changes; results go to $DIR/wifiguard.log"
