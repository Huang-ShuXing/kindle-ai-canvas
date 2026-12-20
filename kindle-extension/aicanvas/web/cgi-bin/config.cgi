#!/bin/sh
# Pure POSIX / BusyBox-safe CGI Remote + Config Portal for Kindle AI Canvas v3.2
# Supports: Deck Remote (dynamic jump to all serial columns), Clock-Aligned Sync, Quiet Hours & Slideshow!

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

find_page_num() {
    TARGET="$1"
    if [ -f "$DECK_LIST" ]; then
        grep -E '\.png$' "$DECK_LIST" | grep -n "^${TARGET}$" | head -n 1 | cut -d':' -f1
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
        MSG="正在从云端批量下载最新整套画册到本地，约 8~15 秒后自动展示第 1 页..."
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
        NEW_ALIGN=$(get_param "align_min")
        NEW_QSTART=$(get_param "quiet_start")
        NEW_QEND=$(get_param "quiet_end")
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
        [ -z "$NEW_ALIGN" ] && NEW_ALIGN="5"
        [ -z "$NEW_QSTART" ] && NEW_QSTART="1"
        [ -z "$NEW_QEND" ] && NEW_QEND="6"
        [ -z "$NEW_SLIDE_EN" ] && NEW_SLIDE_EN="0"
        [ -z "$NEW_SLIDE_MIN" ] && NEW_SLIDE_MIN="5"
        [ -z "$NEW_TOUCH" ] && NEW_TOUCH="1"

        cat > "$CONFIG_FILE" <<EOF
# Kindle AI Canvas Config v3.2 (Updated via Web UI)
SOURCE=${NEW_SOURCE}
SCENE_FILE=${NEW_SCENE}
INTERVAL_MINUTES=${NEW_INTERVAL}
SYNC_ALIGN_MINUTE=${NEW_ALIGN}
QUIET_START_HOUR=${NEW_QSTART}
QUIET_END_HOUR=${NEW_QEND}
SLIDESHOW_ENABLED=${NEW_SLIDE_EN}
SLIDESHOW_MINUTES=${NEW_SLIDE_MIN}
TOUCH_FLIP=${NEW_TOUCH}
LOCAL_BASE_URL=${NEW_LOCAL}
GITHUB_USER=${NEW_GH_USER}
GITHUB_REPO=${NEW_GH_REPO}
CUSTOM_URL=${NEW_CUSTOM}
EOF

        if [ "$ACTION" = "save_refresh" ]; then
            MSG="配置已保存！新同步时间与静默规则立即生效，正在立刻同步最新整套画册..."
            sh "$MAIN_SH" sync_now </dev/null >/dev/null 2>&1 &
        else
            MSG="配置已保存！后台循环将在 15 秒内自动应用新时间设置。"
        fi
        ;;
esac

SOURCE=$(get_cfg "SOURCE" "github")
SCENE_FILE=$(get_cfg "SCENE_FILE" "display.png")
INTERVAL=$(get_cfg "INTERVAL_MINUTES" "60")
ALIGN_MIN=$(get_cfg "SYNC_ALIGN_MINUTE" "5")
Q_START=$(get_cfg "QUIET_START_HOUR" "1")
Q_END=$(get_cfg "QUIET_END_HOUR" "6")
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

PG_DEEP=$(find_page_num "deep_1.png")
PG_GH=$(find_page_num "gh_1.png")
PG_BIZ=$(find_page_num "biz_1.png")

ALIGN_DESC="相对计时（每 ${INTERVAL} 分钟）"
if [ "$ALIGN_MIN" -ge 0 ] 2>/dev/null && [ "$INTERVAL" -ge 60 ] 2>/dev/null; then
    ALIGN_DESC="整点对齐（每小时 :$(printf '%02d' "$ALIGN_MIN") 分拉取）"
fi

QUIET_DESC="关闭（全天 24 小时同步）"
if [ "$Q_START" -ge 0 ] 2>/dev/null && [ "$Q_END" -ge 0 ] 2>/dev/null && [ "$Q_START" -ne "$Q_END" ]; then
    QUIET_DESC="$(printf '%02d:00 ~ %02d:00' "$Q_START" "$Q_END") 静默省电"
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
  .status { font-size: 13.5px; line-height: 1.65; margin-bottom: 10px; background: #fff; border: 1px solid #888; padding: 8px 10px; border-radius: 6px; }
  .row { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 8px; }
  .grid2 { display: flex; gap: 10px; }
  .grid2 > div { flex: 1; }
  .btn {
    flex: 1; min-width: 88px; padding: 11px 8px; font-size: 15px; font-weight: bold;
    border: 2px solid #000; border-radius: 6px; cursor: pointer; text-align: center;
    text-decoration: none; display: inline-block; box-sizing: border-box;
    background: #fff; color: #000;
  }
  .btn-dark { background: #000; color: #fff; }
  .btn-gray { background: #e9e9e9; color: #000; }
  .btn-sm { min-width: 60px; padding: 8px 5px; font-size: 13.5px; }
  label { display: block; font-weight: bold; margin-top: 12px; font-size: 14px; }
  .hint { font-size: 12px; color: #555; margin-top: 3px; }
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
      同步规则：<b>${ALIGN_DESC}</b><br/>
      夜间静默：<b>${QUIET_DESC}</b><br/>
      本地轮播：<b>${SLIDE_LABEL}</b> · 触屏翻页：<b>${TOUCH_LABEL}</b>
    </div>

    <div class="row">
      <a class="btn btn-dark" href="/cgi-bin/config.cgi?action=prev">◀ 上一页</a>
      <a class="btn btn-dark" href="/cgi-bin/config.cgi?action=next">下一页 ▶</a>
    </div>

    <div class="row">
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=1">1 墨报</a>
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=2">2 续刊</a>
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=3">3 画框</a>
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=4">4 时钟</a>
      <a class="btn btn-sm btn-gray" href="/cgi-bin/config.cgi?action=goto&page=5">5 A股</a>
    </div>
EOF

if [ -n "$PG_DEEP" ] || [ -n "$PG_GH" ] || [ -n "$PG_BIZ" ]; then
    printf '    <div class="row">\n'
    [ -n "$PG_DEEP" ] && printf '      <a class="btn btn-sm" href="/cgi-bin/config.cgi?action=goto&page=%s">📖 热点专题 (P%s)</a>\n' "$PG_DEEP" "$PG_DEEP"
    [ -n "$PG_GH" ] && printf '      <a class="btn btn-sm" href="/cgi-bin/config.cgi?action=goto&page=%s">🐙 GitHub AI (P%s)</a>\n' "$PG_GH" "$PG_GH"
    [ -n "$PG_BIZ" ] && printf '      <a class="btn btn-sm" href="/cgi-bin/config.cgi?action=goto&page=%s">💼 AI商业 (P%s)</a>\n' "$PG_BIZ" "$PG_BIZ"
    printf '    </div>\n'
fi

cat <<EOF
    <div class="row">
      <a class="btn" href="/cgi-bin/config.cgi?action=toggle_slide">⏯ 开关本地轮播</a>
      <a class="btn" href="/cgi-bin/config.cgi?action=sync_now">🔄 立刻同步云端画册</a>
    </div>

    <div class="row">
      <a class="btn btn-sm" href="/cgi-bin/config.cgi?action=touch_on">✋ 开启触屏翻页</a>
      <a class="btn btn-sm" href="/cgi-bin/config.cgi?action=touch_off">关闭触屏翻页</a>
    </div>
  </div>

  <div class="box">
    <h2>⏰ 定时同步与夜间静默配置（改完立即生效）</h2>
    <form method="GET" action="/cgi-bin/config.cgi">
      <div class="grid2">
        <div>
          <label>同步间隔 (分钟)</label>
          <input type="number" name="interval" value="${INTERVAL}" min="1" max="1440" />
          <div class="hint">常用 60（每小时）或 120（每2小时）</div>
        </div>
        <div>
          <label>整点对齐分钟 (0~59)</label>
          <input type="number" name="align_min" value="${ALIGN_MIN}" min="-1" max="59" />
          <div class="hint">填 5 = 每小时 :05 拉图；填 -1 关闭对齐</div>
        </div>
      </div>

      <div class="grid2">
        <div>
          <label>夜间静默开始 (小时)</label>
          <input type="number" name="quiet_start" value="${Q_START}" min="-1" max="23" />
          <div class="hint">默认 1（凌晨1点起）；填 -1 关闭静默</div>
        </div>
        <div>
          <label>夜间静默结束 (小时)</label>
          <input type="number" name="quiet_end" value="${Q_END}" min="0" max="23" />
          <div class="hint">默认 6（早6点恢复，即 01:00~05:59 静默）</div>
        </div>
      </div>

      <div class="grid2">
        <div>
          <label>本地轮播默认开关</label>
          <select name="slide_en">
            <option value="0" $(sel "$SLIDE_EN" "0")>关闭（停在第 1 张）</option>
            <option value="1" $(sel "$SLIDE_EN" "1")>开启（离线自动轮播）</option>
          </select>
        </div>
        <div>
          <label>本地轮播间隔 (分钟)</label>
          <input type="number" name="slide_min" value="${SLIDE_MIN}" min="1" max="120" />
        </div>
      </div>

      <label>画册模式自动启用屏幕触控翻页</label>
      <select name="touch_flip">
        <option value="1" $(sel "$TOUCH_CFG" "1")>开启（点右侧=下页，点左侧=上页，点顶部=退出）</option>
        <option value="0" $(sel "$TOUCH_CFG" "0")>关闭（仅用手机网页或 KUAL 菜单翻页）</option>
      </select>

      <label>图片来源模式 (Source)</label>
      <select name="source">
        <option value="github" $(sel "$SOURCE" "github")>GitHub Pages (免费云端多页画册)</option>
        <option value="local" $(sel "$SOURCE" "local")>Local LAN (家里电脑局域网)</option>
        <option value="custom" $(sel "$SOURCE" "custom")>Custom URL (自定义单张图片网址)</option>
      </select>

      <div class="grid2">
        <div>
          <label>GitHub 用户名</label>
          <input type="text" name="gh_user" value="${GH_USER}" />
        </div>
        <div>
          <label>GitHub 仓库名</label>
          <input type="text" name="gh_repo" value="${GH_REPO}" />
        </div>
      </div>

      <label>单图兼容模式画面 (Legacy Scene)</label>
      <select name="scene">
        <option value="display.png" $(sel "$SCENE_FILE" "display.png")>默认封面 (display.png)</option>
        <option value="dashboard.png" $(sel "$SCENE_FILE" "dashboard.png")>今日墨报 (dashboard.png)</option>
        <option value="news2.png" $(sel "$SCENE_FILE" "news2.png")>深度续刊 (news2.png)</option>
        <option value="art.png" $(sel "$SCENE_FILE" "art.png")>AI 艺术画框 (art.png)</option>
        <option value="clock.png" $(sel "$SCENE_FILE" "clock.png")>AI 文学时钟 (clock.png)</option>
        <option value="stock.png" $(sel "$SCENE_FILE" "stock.png")>A 股行情看板 (stock.png)</option>
      </select>

      <label>本地电脑局域网地址 (Local 模式)</label>
      <input type="text" name="local_base" value="${LOCAL_BASE}" />

      <label>自定义完整图片 URL (Custom 模式)</label>
      <input type="text" name="custom_url" value="${CUSTOM_URL}" />

      <div class="row" style="margin-top:16px;">
        <button class="btn" type="submit" name="action" value="save">仅保存配置</button>
        <button class="btn btn-dark" type="submit" name="action" value="save_refresh">保存并立刻同步画册</button>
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
