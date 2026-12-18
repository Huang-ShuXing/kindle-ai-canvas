#!/bin/sh
# Pure POSIX / BusyBox-safe CGI config portal for Kindle AI Canvas.
# Accessible directly on Kindle's built-in browser OR from your phone over Wi-Fi!

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

BASE_DIR="/mnt/us/extensions/aicanvas"
CONFIG_FILE="${BASE_DIR}/config.txt"
MAIN_SH="${BASE_DIR}/bin/aicanvas.sh"

# Strict POSIX sed (no GNU /i flag) so BusyBox sed never fails!
urldecode() {
    printf '%s' "$1" | sed \
        -e 's/+/ /g' \
        -e 's/%3A/:/g' -e 's/%3a/:/g' \
        -e 's/%2F/\//g' -e 's/%2f/\//g' \
        -e 's/%3F/?/g' -e 's/%3f/?/g' \
        -e 's/%3D/=/g' -e 's/%3d/=/g' \
        -e 's/%26/\&/g' \
        -e 's/%2E/./g' -e 's/%2e/./g' \
        -e 's/%2D/-/g' -e 's/%2d/-/g' \
        -e 's/%5F/_/g' -e 's/%5f/_/g' \
        -e 's/%7E/~/g' -e 's/%7e/~/g' \
        -e 's/%23/#/g' \
        -e 's/%20/ /g' \
        -e 's/%25/%/g' \
        -e 's/["<>]//g' \
        -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}

get_param() {
    KEY="$1"
    RAW=$(printf '%s' "$QUERY_STRING" | tr '&' '\n' | grep "^${KEY}=" | head -n 1 | cut -d'=' -f2-)
    urldecode "$RAW"
}

get_cfg() {
    KEY="$1"
    DEFAULT="$2"
    VAL=""
    if [ -f "$CONFIG_FILE" ]; then
        VAL=$(grep -E "^${KEY}=" "$CONFIG_FILE" | head -n 1 | cut -d'=' -f2- | tr -d '\r\n' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
    fi
    if [ -z "$VAL" ]; then
        printf '%s' "$DEFAULT"
    else
        printf '%s' "$VAL"
    fi
}

MSG=""
ACTION=$(get_param "action")

if [ "$ACTION" = "save" ] || [ "$ACTION" = "save_refresh" ]; then
    NEW_SOURCE=$(get_param "source")
    NEW_SCENE=$(get_param "scene")
    NEW_INTERVAL=$(get_param "interval")
    NEW_LOCAL=$(get_param "local_base")
    NEW_GH_USER=$(get_param "gh_user")
    NEW_GH_REPO=$(get_param "gh_repo")
    NEW_CUSTOM=$(get_param "custom_url")

    [ -z "$NEW_SOURCE" ] && NEW_SOURCE="local"
    [ -z "$NEW_SCENE" ] && NEW_SCENE="display.png"
    [ -z "$NEW_INTERVAL" ] && NEW_INTERVAL="60"

    cat > "$CONFIG_FILE" <<EOF
# Kindle AI Canvas Config (Updated via Web UI)
SOURCE=${NEW_SOURCE}
SCENE_FILE=${NEW_SCENE}
INTERVAL_MINUTES=${NEW_INTERVAL}
LOCAL_BASE_URL=${NEW_LOCAL}
GITHUB_USER=${NEW_GH_USER}
GITHUB_REPO=${NEW_GH_REPO}
CUSTOM_URL=${NEW_CUSTOM}
EOF

    if [ "$ACTION" = "save_refresh" ]; then
        MSG="Saved! Refreshing Kindle screen in 3 seconds..."
        sh "$MAIN_SH" once </dev/null >/dev/null 2>&1 &
    else
        MSG="Config saved successfully!"
    fi
fi

SOURCE=$(get_cfg "SOURCE" "local")
SCENE_FILE=$(get_cfg "SCENE_FILE" "display.png")
INTERVAL=$(get_cfg "INTERVAL_MINUTES" "60")
LOCAL_BASE=$(get_cfg "LOCAL_BASE_URL" "http://192.168.0.103:8000")
GH_USER=$(get_cfg "GITHUB_USER" "your_github_username")
GH_REPO=$(get_cfg "GITHUB_REPO" "kindle-ai-canvas")
CUSTOM_URL=$(get_cfg "CUSTOM_URL" "https://example.com/display.png")
WIFI_IP=$(ifconfig wlan0 2>/dev/null | grep "inet addr:" | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p' | head -n 1)
[ -z "$WIFI_IP" ] && WIFI_IP="127.0.0.1"

sel() {
    [ "$1" = "$2" ] && printf 'selected'
}

printf 'Content-Type: text/html; charset=utf-8\r\n\r\n'
cat <<EOF
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Kindle AI Canvas Settings</title>
<style>
  body { font-family: sans-serif; max-width: 560px; margin: 12px auto; padding: 0 14px; color: #000; background: #fff; }
  h1 { font-size: 22px; border-bottom: 2px solid #000; padding-bottom: 8px; margin-bottom: 12px; }
  .msg { border: 2px solid #000; padding: 10px; font-weight: bold; margin-bottom: 14px; background: #eee; }
  label { display: block; font-weight: bold; margin-top: 12px; font-size: 15px; }
  input[type="text"], input[type="number"], select {
    width: 100%; box-sizing: border-box; font-size: 16px; padding: 8px; margin-top: 4px;
    border: 2px solid #000; background: #fff; color: #000;
  }
  .btn-row { margin-top: 18px; display: flex; gap: 10px; flex-wrap: wrap; }
  button {
    flex: 1; min-width: 160px; padding: 12px; font-size: 16px; font-weight: bold;
    border: 2px solid #000; cursor: pointer;
  }
  .btn-primary { background: #000; color: #fff; }
  .btn-secondary { background: #fff; color: #000; }
  .tip { font-size: 13px; color: #333; margin-top: 16px; border-top: 1px solid #888; padding-top: 10px; }
</style>
</head>
<body>
  <h1>Kindle AI Canvas 设置</h1>
EOF

if [ -n "$MSG" ]; then
    printf '  <div class="msg">%s</div>\n' "$MSG"
fi

cat <<EOF
  <form method="GET" action="/cgi-bin/config.cgi">
    <label>图片来源模式 (Source)</label>
    <select name="source">
      <option value="github" $(sel "$SOURCE" "github")>GitHub Pages (免费云端)</option>
      <option value="local" $(sel "$SOURCE" "local")>Local LAN (家里电脑局域网)</option>
      <option value="custom" $(sel "$SOURCE" "custom")>Custom URL (自定义完整图片网址)</option>
    </select>

    <label>展示玩法 (Scene)</label>
    <select name="scene">
      <option value="display.png" $(sel "$SCENE_FILE" "display.png")>自动按时段切换 (display.png)</option>
      <option value="art.png" $(sel "$SCENE_FILE" "art.png")>AI 实时艺术画框 (art.png)</option>
      <option value="dashboard.png" $(sel "$SCENE_FILE" "dashboard.png")>AI 每日看板 (dashboard.png)</option>
      <option value="clock.png" $(sel "$SCENE_FILE" "clock.png")>AI 文学时钟 (clock.png)</option>
    </select>

    <label>刷新间隔 / 分钟 (Interval)</label>
    <input type="number" name="interval" value="${INTERVAL}" min="1" max="1440" />

    <label>GitHub 用户名 (GitHub 模式必填)</label>
    <input type="text" name="gh_user" value="${GH_USER}" />

    <label>GitHub 仓库名 (默认 kindle-ai-canvas)</label>
    <input type="text" name="gh_repo" value="${GH_REPO}" />

    <label>本地电脑局域网地址 (Local 模式)</label>
    <input type="text" name="local_base" value="${LOCAL_BASE}" />

    <label>自定义完整图片 URL (Custom 模式)</label>
    <input type="text" name="custom_url" value="${CUSTOM_URL}" />

    <div class="btn-row">
      <button class="btn-secondary" type="submit" name="action" value="save">仅保存配置</button>
      <button class="btn-primary" type="submit" name="action" value="save_refresh">保存并立刻刷屏</button>
    </div>
  </form>

  <div class="tip">
    Kindle 局域网 IP：<b>${WIFI_IP}</b><br/>
    手机同一 Wi-Fi 打开：<b>http://${WIFI_IP}:8888/cgi-bin/config.cgi</b> 也能直接改 Kindle 配置！
  </div>
</body>
</html>
EOF
