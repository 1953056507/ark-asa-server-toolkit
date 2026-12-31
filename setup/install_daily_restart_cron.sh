#!/usr/bin/env bash
# 每天 05:30（Asia/Shanghai）自动重启一次，刷新 EOS 服务器列表会话。
# 说明: 下面按“主机时区为 UTC”写成 21:30 UTC。若主机不是 UTC，请改成 30 5 * * *。
# 用法: sudo bash setup/install_daily_restart_cron.sh
set -euo pipefail
if ! command -v crontab >/dev/null 2>&1; then
  echo "未找到 crontab，请先安装 cron（apt-get install -y cron）"
  exit 1
fi
(
  crontab -l 2>/dev/null | grep -v 'asa_daily_restart' | grep -v 'asa.sh restart' || true
  echo '# daily ASA restart (05:30 Asia/Shanghai = 21:30 UTC)'
  echo '30 21 * * * /opt/asa_server/asa.sh restart >> /var/log/asa_daily_restart.log 2>&1'
) | crontab -
echo "crontab 已更新:"
crontab -l | tail -3
