#!/bin/bash
# 一键在自己的 Linux 云服务器（Ubuntu / Debian，如阿里云/腾讯云轻量服务器）部署 Kindle AI Canvas
# 用法：chmod +x deploy_vps.sh && ./deploy_vps.sh

set -e
APP_DIR="$(cd "$(dirname "$0")" && pwd)"
PORT="${PORT:-8080}"

echo "=== [1/4] 安装 Python3、Pillow 与中文字体 ==="
sudo apt-get update -y
sudo apt-get install -y python3 python3-pip fonts-noto-cjk fonts-wqy-zenhei
pip3 install --break-system-packages -r "$APP_DIR/requirements.txt" 2>/dev/null || pip3 install -r "$APP_DIR/requirements.txt"

echo "=== [2/4] 检查 .env 配置 ==="
if [ ! -f "$APP_DIR/.env" ]; then
    cp "$APP_DIR/.env.example" "$APP_DIR/.env"
    echo "⚠️ 已创建 $APP_DIR/.env，请编辑填入你的 CITY 和 AI_API_KEY！"
fi

echo "=== [3/4] 立即生成第一版 600x800 天气+热点新闻图 ==="
cd "$APP_DIR"
python3 generator/main.py --scene dashboard --all-scenes --output docs/display.png

echo "=== [4/4] 配置每小时自动更新 Cron + 后台静态 HTTP 服务 ==="
CRON_JOB="0 * * * * cd $APP_DIR && /usr/bin/python3 $APP_DIR/generator/main.py --scene dashboard --all-scenes --output $APP_DIR/docs/display.png >> $APP_DIR/cron.log 2>&1"
(crontab -l 2>/dev/null | grep -v "generator/main.py"; echo "$CRON_JOB") | crontab -

# 后台启动静态文件服务（仅托管 docs/ 目录供 Kindle 拉取）
pkill -f "http.server $PORT" 2>/dev/null || true
nohup python3 -m http.server "$PORT" --directory "$APP_DIR/docs" --bind 0.0.0.0 > "$APP_DIR/http.log" 2>&1 &

echo ""
echo "✅ 云服务器部署完成！"
echo "1. 请在云服务器控制台安全组放行 TCP 端口：$PORT"
echo "2. 在 Kindle 网页配置后台（8888端口）选择 Custom URL 或修改地址为："
echo "   http://<你的云服务器公网IP>:${PORT}/display.png"
echo "3. 每小时整点自动抓取最新天气 + 热点新闻并刷新图片！"
