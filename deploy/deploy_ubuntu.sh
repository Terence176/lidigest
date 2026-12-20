#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/lidigest"
SERVICE_NAME="lidigest"
PORT="${LIDIGEST_PORT:-8765}"
AUTH_USER="${LIDIGEST_USERNAME:-admin}"
AUTH_PASS="${LIDIGEST_PASSWORD:-}"

echo "=================================================="
echo "  LiDigest · 锂电顶刊日读 — Ubuntu 一键隔离部署"
echo "=================================================="

if [ -z "$AUTH_PASS" ]; then
  read -r -p "请设置网页访问密码（建议 6 位以上，用于保护公网访问）: " AUTH_PASS
fi

if [ -z "$AUTH_PASS" ]; then
  echo "密码不能为空，部署取消。"
  exit 1
fi

echo "[1/5] 安装 Python 虚拟环境与解压工具..."
sudo apt-get update -y >/dev/null
sudo apt-get install -y python3 python3-venv python3-pip unzip >/dev/null

echo "[2/5] 创建独立隔离目录 $APP_DIR ..."
sudo mkdir -p "$APP_DIR"
sudo chown -R "$USER:$USER" "$APP_DIR"

ZIP_PATH="${1:-$HOME/lidigest-server.zip}"
if [ ! -f "$ZIP_PATH" ]; then
  echo "未找到安装包: $ZIP_PATH"
  echo "请先把 lidigest-server.zip 上传到 /home/$USER/ 目录后重新运行本脚本。"
  exit 1
fi

unzip -o "$ZIP_PATH" -d "$APP_DIR" >/dev/null
cd "$APP_DIR"

echo "[3/5] 创建独立 Python 虚拟环境并安装依赖..."
python3 -m venv .venv
./.venv/bin/pip install --upgrade pip >/dev/null
./.venv/bin/pip install -r requirements-server.txt >/dev/null

echo "[4/5] 写入 systemd 24小时后台守护服务 ($SERVICE_NAME)..."
sudo tee "/etc/systemd/system/${SERVICE_NAME}.service" >/dev/null <<EOF
[Unit]
Description=LiDigest - Daily High-IF Lithium Battery Paper Digest
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${USER}
WorkingDirectory=${APP_DIR}
Environment="TZ=Asia/Shanghai"
Environment="LIDIGEST_USERNAME=${AUTH_USER}"
Environment="LIDIGEST_PASSWORD=${AUTH_PASS}"
ExecStart=${APP_DIR}/.venv/bin/uvicorn app:app --host 0.0.0.0 --port ${PORT}
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

echo "[5/5] 启动并设置开机自启..."
sudo systemctl daemon-reload
sudo systemctl enable --now "${SERVICE_NAME}"
sleep 2
sudo systemctl status "${SERVICE_NAME}" --no-pager | head -n 12

echo ""
echo "=================================================="
echo "  部署成功！LiDigest 已在后台 24 小时运行"
echo "  访问地址: http://$(curl -s ifconfig.me || echo '你的公网IP'):${PORT}"
echo "  登录账号: ${AUTH_USER}"
echo "  登录密码: ${AUTH_PASS}"
echo "=================================================="
