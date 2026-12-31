#!/usr/bin/env bash
# Ubuntu 22.04/24.04 主机初始化（root 执行）：
# 安装 Docker + Compose 插件、配置国内镜像加速、sysctl、swap、创建 ASA 目录。
# 用法: sudo bash setup/bootstrap_host.sh
set -euo pipefail

echo "[1/6] 安装 docker / docker-compose-v2 ..."
apt-get update
apt-get install -y docker.io docker-compose-v2 curl ca-certificates
systemctl enable --now docker

echo "[2/6] Docker 镜像加速（国内源，若失效请换成可用的）..."
mkdir -p /etc/docker
cat > /etc/docker/daemon.json <<'EOF'
{
  "registry-mirrors": [
    "https://docker.1ms.run",
    "https://docker.m.daocloud.io",
    "https://docker.1panel.live"
  ],
  "log-driver": "json-file",
  "log-opts": { "max-size": "50m", "max-file": "3" }
}
EOF
systemctl restart docker

echo "[3/6] sysctl: vm.max_map_count / swappiness ..."
cat > /etc/sysctl.d/99-ark-asa.conf <<'EOF'
vm.max_map_count=262144
vm.swappiness=60
EOF
sysctl -p /etc/sysctl.d/99-ark-asa.conf

echo "[4/6] swap: 若系统没有 swap，创建 8GB /swapfile ..."
if ! swapon --show | grep -q .; then
  fallocate -l 8G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=8192
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

echo "[5/6] 创建 /opt/asa_server 目录（容器内固定 UID:GID 7777:7777）..."
mkdir -p /opt/asa_server/ServerFiles/arkserver \
         /opt/asa_server/Instance_asa/Saved/Config/WindowsServer \
         /opt/asa_server/Cluster
chown -R 7777:7777 /opt/asa_server || true

echo "[6/6] 完成。"
echo "下一步:"
echo "  1) cp setup/docker-compose.example.yml /opt/asa_server/docker-compose.yml 并修改其中的密码/服务器名"
echo "  2) cd /opt/asa_server && docker compose up -d"
echo "  3) sudo bash scripts/install_panel_local.sh   # 安装面板（先改 /opt/asa_panel/config.json）"
