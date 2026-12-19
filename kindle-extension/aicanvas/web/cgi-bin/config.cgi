#!/bin/sh
# Pure POSIX / BusyBox-safe CGI Remote + Config Portal for Kindle AI Canvas v3.0
# Accessible from your phone/PC over Wi-Fi OR directly on Kindle's browser!

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

BASE_DIR="/mnt/us/extensions/aicanvas"
CONFIG_FILE="${BASE_DIR}/config.txt"
CACHE_DIR="${BASE_DIR}/cache"
DECK_LIST="${CACHE_DIR}/deck.txt"
MAIN_SH="${BASE_DIR}/bin/aicanvas.sh"
IDX_FILE="/tmp/aicanvas_idx"
TOUCH_PID_FILE="/tmp/aicanvas_touch.pid"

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

case "$ACTION" in
    prev)
        sh "$MAIN_SH" prev >/dev/null 2>&1
        MSG="已切换到上一页（离线本地缓存）"
        ;;
    next)
        sh "$MAIN_SH" next >/dev/null 2>&1
        MSG="已切换到下一页（离线本地缓存）"
        ;;
    goto)
        PAGE_NUM=$(get_param "page" | tr -dc '0-9')
        [ -z "$PAGE_NUM" ] && PAGE_NUM="1"
        sh "$MAIN_SH" goto "$PAGE_NUM" >/dev/null 2>&1
        MSG="已跳转到第 ${PAGE_NUM} 页"
        ;;
    toggle_slide)
        sh "$MAIN_SH" toggle_slide >/dev/null 2>&1
        MSG="已切换本地自动轮播开关"
        ;;
    sync_now)
        sh "$MAIN_SH" sync_now </dev/null >/dev/null 2>&1 &
        MSG="正在从云端批量下载最新 4 页画报到本地，约 5~10 秒后自动展示第 1 页..."
        ;;
    touch_on)
        sh "$MAIN_SH" touch_start_now >/dev/null 2>&1
        MSG="已开启 Kindle 屏幕触控翻页（点右=下页，点左=上页，点顶部=退出）"
        ;;
    touch_off)
        sh "$MAIN_SH" touch_stop >/dev/null 2>&1
        MSG="已关闭屏幕触控翻页，Kindle 触摸已恢复正常"
        ;;
    save|save_refresh)
        NEW_SOURCE=$(get_param "source")
        NEW_SCENE=$(get_param "scene")
        NEW_INTERVAL=$(get_param "interval")
        NEW_SLIDE_EN=$(get_param "slide_en")
        NEW_SLIDE_MIN=$(get_param "slide_min")
        NEW_TOUCH=$(get_param "touch_flip")
        NEW_LOCAL=$(get_param "local_base")
        NEW_GH_USER=$(get_param "gh_user")
        NEW_GH_REPO=$(get_param "gh_repo")
        NEW_CUSTOM=$(get_param "custom_url")

        [ -z "$NEW_SOURCE" ] && NEW_SOURCE="github"
        [ -z "$NEW_SCENE" ] && NEW_SCENE="display.png"
        [ -z "$NEW_INTERVAL" ] && NEW_INTERVAL="60"
        [ -z "$NEW_SLIDE_EN" ] && NEW_SLIDE_EN="0"
        [ -z "$NEW_SLIDE_MIN" ] && NEW_SLIDE_MIN="5"
        [ -z "$NEW_TOUCH" ] && NEW_TOUCH="1"

        cat > "$CONFIG_FILE" <<EOF
# Kindle AI Canvas Config v3.0 (Updated via Web UI)
SOURCE=${NEW_SOURCE}
SCENE_FILE=${NEW_SCENE}
INTERVAL_MINUTES=${NEW_INTERVAL}
SLIDESHOW_ENABLED=${NEW_SLIDE_EN}
SLIDESHOW_MINUTES=${NEW_SLIDE_MIN}
TOUCH_FLIP=${NEW_TOUCH}
LOCAL_BASE_URL=${NEW_LOCAL}
GITHUB_USER=${NEW_GH_USER}
GITHUB_REPO=${NEW_GH_REPO}
CUSTOM_URL=${NEW_CUSTOM}
EOF

        if [ "$ACTION" = "save_refresh" ]; then
            MSG="配置已保存！正在立刻同步最新 4 页画报并刷新第 1 页..."
            sh "$MAIN_SH" sync_now </dev/null >/dev/null 2>&1 &
        else
            MSG="配置已保存成功！"
        fi
        ;;
esac

SOURCE=$(get_cfg "SOURCE" "github")
SCENE_FILE=$(get_cfg "SCENE_FILE" "display.png")
INTERVAL=$(get_cfg "INTERVAL_MINUTES" "60")
SLIDE_EN=$(get_cfg "SLIDESHOW_ENABLED" "0")
SLIDE_MIN=$(get_cfg "SLIDESHOW_MINUTES" "5")
TOUCH_CFG=$(get_cfg "TOUCH_FLIP" "1")
LOCAL_BASE=$(get_cfg "LOCAL_BASE_URL" "http://192.168.0.103:8000")
GH_USER=$(get_cfg "GITHUB_USER" "Huang-ShuXing")
GH_REPO=$(get_cfg "GITHUB_REPO" "kindle-ai-canvas")
CUSTOM_URL=$(get_cfg "CUSTOM_URL" "https://example.com/display.png")

WIFI_IP=$(ifconfig wlan0 2>/dev/null | grep "inet addr:" | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p' | head -n 1)
[ -z "$WIFI_IP" ] && WIFI_IP="127.0.0.1"

CUR_IDX="1"
[ -f "$IDX_FILE" ] && CUR_IDX=$(cat "$IDX_FILE" 2>/dev/null | tr -dc '0-9')
[ -z "$CUR_IDX" ] && CUR_IDX="1"

DECK_CNT="0"
if [ -f "$DECK_LIST" ]; then
    DECK_CNT=$(grep -c -E '\.png$' "$DECK_LIST" 2>/dev/null || echo 0)
fi

SLIDE_LABEL="关闭（手动翻页）"
[ "$SLIDE_EN" = "1" ] && SLIDE_LABEL="开启（每 ${SLIDE_MIN} 分钟自动切页）"

TOUCH_LABEL="未开启"
if [ -f "$TOUCH_PID_FILE" ] && kill -0 "$(cat "$TOUCH_PID_FILE" 2>/dev/null)" 2>/dev/null; then
    TOUCH_LABEL="运行中"
fi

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
<title>Kindle AI Canvas 遥控与设置</title>
<style>
  body { font-family: sans-serif; max-width: 580px; margin: 12px auto; padding: 0 14px 28px; color: #000; background: #fff; }
  h1 { font-size: 22px; border-bottom: 3px solid #000; padding-bottom: 8px; margin-bottom: 12px; }
  h2 { font-size: 16px; margin: 0 0 10px 0; }
  .box { border: 2px solid #000; border-radius: 8px; padding: 12px; margin-bottom: 14px; background: #fafafa; }
  .msg { border: 2px solid #000; padding: 10px; font-weight: bold; margin-bottom: 14px; background: #e9e9e9; }
  .status { font-size: 14px; line-height: 1.6; margin-bottom: 10px; background: #fff; border: 1px solid #888; padding: 8px 10px; border-radius: 6px; }
  .row { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
  .btn {
    flex: 1; min-width: 96px; padding: 11px 8px; font-size: 15px; font-weight: bold;
    border: 2px solid #000; border-radius: 6px; cursor: pointer; text-align: center;
    text-decoration: none; display: inline-block; box-sizing: border-box;
    background: #fff; color: #000;
  }
  .btn-dark { background: #000; color: #fff; }
  .btn-gray { background: #e9e9e9; color: #000; }
  .btn-sm { min-width: 66px; padding: 9px 6px; font-size: 14px; }
  label { display: block; font-weight: bold; margin-top: 12px; font-size: 14px; }
  input[type="text"], input[type="number"], select {
    width: 100%; box-sizing: border-box; font-size: 15px; padding: 8px; margin-top: 4px;
    border: 2px solid #000; border-radius: 6px; background: #fff; color: #000;
  }
  .tip { font-size: 13px; color: #333; margin-top: 14px; border-top: 1px solid #888; padding-top: 10px; line-height: 1.5; }
</style>
</head>
<body>
  <h1>Kindle AI 画册 · 遥控与设置</h1>
EOF

if [ -n "$MSG" ]; then
    printf '  <div class="msg">%s</div>\n' "$MSG"
fi

cat <<EOF
  <div class="box">
    <h2>📱 离线画册遥控器（零流量秒切）</h2>
    <div class="status">
      当前页面：<b>第 ${CUR_IDX} / ${DECK_CNT} 页</b><br/>
      本地轮播：<b>${SLIDE_LABEL}</b><br/>
      触屏翻页：<b>${TOUCH_LABEL}</b>
    </div>

    <div class="row">
      <a class="btn btn-dark" href="/cgi-bin/config.cgi?action=prev">◀ 上一页</a>
      <a class="btn btn-dark" href="/cgi-bin/config.cgi?action=next">下一页 ▶</a>
    </div>

    <div class="row">
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=1">1 墨报</a>
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=2">2 深度</a>
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=3">3 画作</a>
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=4">4 时钟</a>
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=5">5 A股</a>
    </div>

    <div class="row">
      <a class="btn" href="/cgi-bin/config.cgi?action=toggle_slide">⏯ 开关本地轮播</a>
      <a class="btn" href="/cgi-bin/config.cgi?action=sync_now">🔄 同步云端4张图</a>
    </div>

    <div class="row">
      <a class="btn btn-sm" href="/cgi-bin/config.cgi?action=touch_on">✋ 开启触屏翻页</a>
      <a class="btn btn-sm" href="/cgi-bin/config.cgi?action=touch_off">关闭触屏翻页</a>
    </div>
  </div>

  <div class="box">
    <h2>⚙ 同步与参数配置</h2>
    <form method="GET" action="/cgi-bin/config.cgi">
      <label>图片来源模式 (Source)</label>
      <select name="source">
        <option value="github" $(sel "$SOURCE" "github")>GitHub Pages (免费云端 4 页画册)</option>
        <option value="local" $(sel "$SOURCE" "local")>Local LAN (家里电脑局域网)</option>
        <option value="custom" $(sel "$SOURCE" "custom")>Custom URL (自定义单张图片网址)</option>
      </select>

      <label>云端同步间隔 / 分钟 (默认 60 分钟批量下载到本地)</label>
      <input type="number" name="interval" value="${INTERVAL}" min="1" max="1440" />

      <label>本地离线轮播默认开关</label>
      <select name="slide_en">
        <option value="0" $(sel "$SLIDE_EN" "0")>关闭（默认停在第 1 张，手动翻页/随时开启）</option>
        <option value="1" $(sel "$SLIDE_EN" "1")>开启（离线按间隔自动循环播放本地 4 张图）</option>
      </select>

      <label>本地离线轮播间隔 / 分钟 (开启轮播后每几分钟换一页)</label>
      <input type="number" name="slide_min" value="${SLIDE_MIN}" min="1" max="120" />

      <label>画册模式自动启用屏幕触控翻页</label>
      <select name="touch_flip">
        <option value="1" $(sel "$TOUCH_CFG" "1")>开启（点右侧=下页，点左侧=上页，点顶部=退出）</option>
        <option value="0" $(sel "$TOUCH_CFG" "0")>关闭（仅用手机网页或 KUAL 菜单翻页）</option>
      </select>

      <label>单图兼容模式画面 (Legacy Scene)</label>
      <select name="scene">
        <option value="display.png" $(sel "$SCENE_FILE" "display.png")>默认封面 (display.png)</option>
        <option value="dashboard.png" $(sel "$SCENE_FILE" "dashboard.png")>今日墨报 (dashboard.png)</option>
        <option value="news2.png" $(sel "$SCENE_FILE" "news2.png")>深度续刊 (news2.png)</option>
        <option value="art.png" $(sel "$SCENE_FILE" "art.png")>AI 艺术画框 (art.png)</option>
        <option value="clock.png" $(sel "$SCENE_FILE" "clock.png")>AI 文学时钟 (clock.png)</option>
        <option value="stock.png" $(sel "$SCENE_FILE" "stock.png")>A 股行情看板 (stock.png)</option>
      </select>

      <label>GitHub 用户名</label>
      <input type="text" name="gh_user" value="${GH_USER}" />

      <label>GitHub 仓库名</label>
      <input type="text" name="gh_repo" value="${GH_REPO}" />

      <label>本地电脑局域网地址 (Local 模式)</label>
      <input type="text" name="local_base" value="${LOCAL_BASE}" />

      <label>自定义完整图片 URL (Custom 模式)</label>
      <input type="text" name="custom_url" value="${CUSTOM_URL}" />

      <div class="row" style="margin-top:16px;">
        <button class="btn" type="submit" name="action" value="save">仅保存配置</button>
        <button class="btn btn-dark" type="submit" name="action" value="save_refresh">保存并立刻同步4张图</button>
      </div>
    </form>
  </div>

  <div class="tip">
    Kindle 局域网 IP：<b>${WIFI_IP}</b> · 遥控地址：<b>http://${WIFI_IP}:8888/cgi-bin/config.cgi</b><br/>
    <b>Kindle 屏幕触控手势</b>：点屏幕右半边/左滑 = 下一页；点左半边/右滑 = 上一页；点中间 = 开关本地轮播；点最顶部状态栏区域 = 退出画册模式。
  </div>
</body>
</html>
EOF
