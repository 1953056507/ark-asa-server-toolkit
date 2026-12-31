#!/usr/bin/env bash
# 在服务器本机安装 / 更新面板（假设仓库已放到服务器上，例如 /root/ark-asa-server-toolkit）
# 用法: sudo bash scripts/install_panel_local.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
DEST="${ASA_PANEL_DIR:-/opt/asa_panel}"

install -d "$DEST" "$DEST/backups"
cp "$REPO/panel/panel.py" "$REPO/panel/index.html" "$REPO/panel/catalog.json" "$DEST/"
if [ ! -f "$DEST/config.json" ]; then
  cp "$REPO/panel/config.example.json" "$DEST/config.json"
  chmod 600 "$DEST/config.json"
  echo "已生成 $DEST/config.json —— 请先修改其中的 password 和 secret（64 位随机 hex），再 systemctl restart asa-panel"
fi
install -m 644 "$REPO/panel/asa-panel.service" /etc/systemd/system/asa-panel.service
systemctl daemon-reload
systemctl enable asa-panel
systemctl restart asa-panel
sleep 1
systemctl is-active asa-panel
echo "本机检查: $(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8088/) (200 即正常)"
