#!/bin/sh
# Kindle 8 (KT3, 600x800) AI Canvas Controller v3.0
# Features:
#   - Scheduled cloud batch sync into local cache/ (defaults to Page 1 after sync)
#   - Offline local multi-page flipping (next / prev / goto) with zero Wi-Fi usage
#   - Optional offline local slideshow loop (configurable minutes per page)
#   - Exclusive touchscreen page-flipper (touch_flip via EVIOCGRAB, zero home-screen bleed)
#   - Port 8888 Web Remote + Config Portal (works from phone/PC/Kindle browser)

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

BASE_DIR="/mnt/us/extensions/aicanvas"
SCRIPT_PATH="${BASE_DIR}/bin/aicanvas.sh"
CONFIG_FILE="${BASE_DIR}/config.txt"
LOG_FILE="${BASE_DIR}/aicanvas.log"
WEB_DIR="${BASE_DIR}/web"
CACHE_DIR="${BASE_DIR}/cache"
DECK_LIST="${CACHE_DIR}/deck.txt"

PID_FILE="/tmp/aicanvas.pid"
WEB_PID_FILE="/tmp/aicanvas_web.pid"
TOUCH_PID_FILE="/tmp/aicanvas_touch.pid"
IDX_FILE="/tmp/aicanvas_idx"
IMG_TMP="/tmp/aicanvas_new.png"
IMG_CUR="/tmp/aicanvas.png"
TMP_BIN_DIR="/tmp/aicanvas_bin"
EIPS="/usr/sbin/eips"
WEB_PORT="8888"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
    if [ -f "$LOG_FILE" ] && [ "$(wc -l < "$LOG_FILE" 2>/dev/null || echo 0)" -gt 300 ]; then
        tail -n 180 "$LOG_FILE" > /tmp/aicanvas_log.tmp 2>/dev/null && mv /tmp/aicanvas_log.tmp "$LOG_FILE"
    fi
}

get_cfg() {
    KEY="$1"
    DEFAULT="$2"
    VAL=""
    if [ -f "$CONFIG_FILE" ]; then
        VAL=$(grep -E "^${KEY}=" "$CONFIG_FILE" | head -n 1 | cut -d'=' -f2- | tr -d '\r\n' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
    fi
    if [ -z "$VAL" ]; then
        echo "$DEFAULT"
    else
        echo "$VAL"
    fi
}

set_cfg() {
    KEY="$1"
    VAL="$2"
    TMP_CFG="/tmp/aicanvas_cfg.tmp"
    if [ -f "$CONFIG_FILE" ]; then
        grep -v -E "^${KEY}=" "$CONFIG_FILE" | tr -d '\r' > "$TMP_CFG"
    else
        : > "$TMP_CFG"
    fi
    echo "${KEY}=${VAL}" >> "$TMP_CFG"
    mv "$TMP_CFG" "$CONFIG_FILE"
    log "Config updated: ${KEY}=${VAL}"
}

load_config() {
    SOURCE=$(get_cfg "SOURCE" "github")
    SCENE_FILE=$(get_cfg "SCENE_FILE" "display.png")
    INTERVAL_MINUTES=$(get_cfg "INTERVAL_MINUTES" "60")
    SYNC_ALIGN_MINUTE=$(get_cfg "SYNC_ALIGN_MINUTE" "5")
    QUIET_START_HOUR=$(get_cfg "QUIET_START_HOUR" "1")
    QUIET_END_HOUR=$(get_cfg "QUIET_END_HOUR" "6")
    SLIDESHOW_ENABLED=$(get_cfg "SLIDESHOW_ENABLED" "0")
    SLIDESHOW_MINUTES=$(get_cfg "SLIDESHOW_MINUTES" "5")
    TOUCH_FLIP=$(get_cfg "TOUCH_FLIP" "1")
    LOCAL_BASE_URL=$(get_cfg "LOCAL_BASE_URL" "http://192.168.0.103:8000" | sed 's:/*$::')
    GITHUB_USER=$(get_cfg "GITHUB_USER" "Huang-ShuXing")
    GITHUB_REPO=$(get_cfg "GITHUB_REPO" "kindle-ai-canvas")
    CUSTOM_URL=$(get_cfg "CUSTOM_URL" "")
    LEGACY_URL=$(get_cfg "IMAGE_URL" "")

    case "$SOURCE" in
        github)
            BASE_URL="https://${GITHUB_USER}.github.io/${GITHUB_REPO}"
            IMAGE_URL="${BASE_URL}/${SCENE_FILE}"
            ;;
        local)
            BASE_URL="${LOCAL_BASE_URL}"
            IMAGE_URL="${BASE_URL}/${SCENE_FILE}"
            ;;
        custom)
            BASE_URL=""
            IMAGE_URL="$CUSTOM_URL"
            ;;
        *)
            BASE_URL=""
            IMAGE_URL="$LEGACY_URL"
            ;;
    esac

    if [ -z "$IMAGE_URL" ] && [ -n "$LEGACY_URL" ]; then
        IMAGE_URL="$LEGACY_URL"
    fi
}

show_toast() {
    "$EIPS" 1 38 "                                                " 2>/dev/null || true
    "$EIPS" 1 38 "AI Canvas: $1" 2>/dev/null || true
}

get_wifi_ip() {
    ifconfig wlan0 2>/dev/null | grep "inet addr:" | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p' | head -n 1
}

wait_for_wifi() {
    lipc-set-prop com.lab126.cmd wirelessEnable 1 2>/dev/null || true
    TRIES=0
    while [ "$TRIES" -lt 40 ]; do
        if [ -n "$(get_wifi_ip)" ]; then
            # Give Kindle DHCP gateway & DNS 3s to settle so the first curl never hits exit (7)
            sleep 3
            return 0
        fi
        if [ "$TRIES" -eq 15 ]; then
            lipc-set-prop com.lab126.cmd wirelessEnable 1 2>/dev/null || true
        fi
        sleep 1
        TRIES=$((TRIES + 1))
    done
    return 1
}

download_url() {
    URL="$1"
    OUT="$2"
    SEP="?"
    case "$URL" in
        *\?*) SEP="&" ;;
    esac

    ATTEMPT=1
    while [ "$ATTEMPT" -le 3 ]; do
        FETCH_URL="${URL}${SEP}t=$(date +%s)"
        rm -f "$OUT"
        if command -v curl >/dev/null 2>&1; then
            if curl -k -L -f -sS --connect-timeout 12 --max-time 35 -o "$OUT" "$FETCH_URL" 2>>"$LOG_FILE"; then
                return 0
            fi
        elif command -v wget >/dev/null 2>&1; then
            if wget --no-check-certificate -T 25 -O "$OUT" "$FETCH_URL" 2>>"$LOG_FILE"; then
                return 0
            fi
        else
            log "ERROR: Neither curl nor wget found"
            return 1
        fi
        if [ "$ATTEMPT" -lt 3 ]; then
            log "WARN: Download attempt ${ATTEMPT} failed for ${URL}, retrying in 3s..."
            sleep 3
        fi
        ATTEMPT=$((ATTEMPT + 1))
    done
    return 1
}

# ==========================================================
# Local Cache Deck Helpers (Offline Instant Page-Flipping)
# ==========================================================

get_deck_count() {
    if [ -f "$DECK_LIST" ]; then
        CNT=$(grep -c -E '\.png$' "$DECK_LIST" 2>/dev/null || echo 0)
        if [ "$CNT" -gt 0 ]; then
            echo "$CNT"
            return
        fi
    fi
    # Fallback: count any deck_*.png in cache
    CNT=$(ls -1 "${CACHE_DIR}"/deck_*.png 2>/dev/null | wc -l | tr -d ' ')
    echo "${CNT:-0}"
}

get_page_file() {
    TARGET_IDX="$1"
    if [ -f "$DECK_LIST" ]; then
        FNAME=$(grep -E '\.png$' "$DECK_LIST" | sed -n "${TARGET_IDX}p" | tr -d '\r\n')
        if [ -n "$FNAME" ] && [ -f "${CACHE_DIR}/${FNAME}" ]; then
            echo "${CACHE_DIR}/${FNAME}"
            return 0
        fi
    fi
    FPATH=$(ls -1 "${CACHE_DIR}"/deck_*.png 2>/dev/null | sed -n "${TARGET_IDX}p")
    if [ -n "$FPATH" ] && [ -f "$FPATH" ]; then
        echo "$FPATH"
        return 0
    fi
    return 1
}

get_current_idx() {
    if [ -f "$IDX_FILE" ]; then
        CUR=$(cat "$IDX_FILE" 2>/dev/null | tr -dc '0-9')
        if [ -n "$CUR" ] && [ "$CUR" -ge 1 ]; then
            echo "$CUR"
            return
        fi
    fi
    echo "1"
}

draw_page() {
    REQ_IDX="$1"
    COUNT=$(get_deck_count)
    if [ "$COUNT" -lt 1 ]; then
        log "WARN: Local cache is empty, falling back to single image"
        if [ -f "$IMG_CUR" ]; then
            "$EIPS" -c 2>/dev/null || true
            "$EIPS" -f -g "$IMG_CUR" 2>>"$LOG_FILE"
            return 0
        fi
        show_toast "Cache empty! Run Sync Deck"
        return 1
    fi

    if [ "$REQ_IDX" -lt 1 ]; then
        REQ_IDX="$COUNT"
    elif [ "$REQ_IDX" -gt "$COUNT" ]; then
        REQ_IDX="1"
    fi

    FPATH=$(get_page_file "$REQ_IDX")
    if [ -z "$FPATH" ] || [ ! -s "$FPATH" ]; then
        log "ERROR: Missing cached page #${REQ_IDX}"
        return 1
    fi

    echo "$REQ_IDX" > "$IDX_FILE"
    cp "$FPATH" "$IMG_CUR" 2>/dev/null || true
    "$EIPS" -c 2>/dev/null || true
    "$EIPS" -f -g "$FPATH" 2>>"$LOG_FILE"
    log "Displayed local page ${REQ_IDX}/${COUNT} ($(basename "$FPATH"))"
    return 0
}

next_page() {
    CUR=$(get_current_idx)
    draw_page $((CUR + 1))
}

prev_page() {
    CUR=$(get_current_idx)
    draw_page $((CUR - 1))
}

sync_deck() {
    load_config
    mkdir -p "$CACHE_DIR"

    if ! wait_for_wifi; then
        log "WARN: Wi-Fi offline during sync_deck; showing cached Page 1 if available"
        if [ "$(get_deck_count)" -gt 0 ]; then
            draw_page 1
            return 0
        fi
        show_toast "Wi-Fi offline, retrying..."
        return 1
    fi

    SYNCED_LIST="/tmp/aicanvas_synced.txt"
    : > "$SYNCED_LIST"
    SYNCED_CNT=0

    if [ -n "$BASE_URL" ]; then
        TMP_MANIFEST="/tmp/aicanvas_manifest.txt"
        log "Syncing deck manifest from ${BASE_URL}/deck.txt"
        if download_url "${BASE_URL}/deck.txt" "$TMP_MANIFEST" && [ -s "$TMP_MANIFEST" ]; then
            tr -d '\r' < "$TMP_MANIFEST" | grep -E '\.png$' > /tmp/aicanvas_manifest_clean.txt
            while IFS= read -r FNAME; do
                [ -z "$FNAME" ] && continue
                SAFE_NAME=$(basename "$FNAME")
                TMP_DL="${CACHE_DIR}/${SAFE_NAME}.tmp"
                if download_url "${BASE_URL}/${SAFE_NAME}" "$TMP_DL" && [ -s "$TMP_DL" ]; then
                    mv "$TMP_DL" "${CACHE_DIR}/${SAFE_NAME}"
                    echo "$SAFE_NAME" >> "$SYNCED_LIST"
                    SYNCED_CNT=$((SYNCED_CNT + 1))
                    log "Cached ${SAFE_NAME}"
                else
                    rm -f "$TMP_DL"
                    log "WARN: Failed to download ${SAFE_NAME}"
                    # Keep previous cached version if present
                    if [ -s "${CACHE_DIR}/${SAFE_NAME}" ]; then
                        echo "$SAFE_NAME" >> "$SYNCED_LIST"
                        SYNCED_CNT=$((SYNCED_CNT + 1))
                    fi
                fi
            done < /tmp/aicanvas_manifest_clean.txt
            rm -f "$TMP_MANIFEST" /tmp/aicanvas_manifest_clean.txt
        fi
    fi

    # Only fall back to single IMAGE_URL in custom mode OR when local cache has no multi-page deck yet.
    # Never overwrite an existing multi-page cache/deck.txt with 1 page on transient network glitches!
    EXISTING_CNT=$(get_deck_count)
    if [ "$SYNCED_CNT" -eq 0 ] && [ -n "$IMAGE_URL" ]; then
        if [ "$SOURCE" = "custom" ] || [ "$EXISTING_CNT" -le 1 ]; then
            log "Falling back to single image sync: $IMAGE_URL"
            TMP_DL="${CACHE_DIR}/deck_1.png.tmp"
            if download_url "$IMAGE_URL" "$TMP_DL" && [ -s "$TMP_DL" ]; then
                mv "$TMP_DL" "${CACHE_DIR}/deck_1.png"
                echo "deck_1.png" > "$SYNCED_LIST"
                SYNCED_CNT=1
            else
                rm -f "$TMP_DL"
            fi
        else
            log "WARN: Manifest download failed; preserving existing ${EXISTING_CNT}-page local deck!"
        fi
    fi

    if [ "$SYNCED_CNT" -gt 0 ]; then
        mv "$SYNCED_LIST" "$DECK_LIST"
        log "Deck sync complete (${SYNCED_CNT} pages cached). Displaying Page 1."
        draw_page 1
        return 0
    fi

    rm -f "$SYNCED_LIST"
    log "ERROR: Deck sync failed completely"
    if [ "$(get_deck_count)" -gt 0 ]; then
        draw_page 1
        return 0
    fi
    show_toast "Sync failed! Check Config"
    return 1
}

fetch_and_draw() {
    load_config
    if [ -z "$IMAGE_URL" ]; then
        log "ERROR: IMAGE_URL is empty"
        show_toast "URL is empty! Open Config Portal"
        return 1
    fi
    if ! wait_for_wifi; then
        log "WARN: Wi-Fi did not connect in time"
        show_toast "Wi-Fi offline, retrying..."
        return 1
    fi
    log "Fetching single image $IMAGE_URL"
    if download_url "$IMAGE_URL" "$IMG_TMP" && [ -s "$IMG_TMP" ]; then
        mv "$IMG_TMP" "$IMG_CUR"
        "$EIPS" -c 2>/dev/null || true
        "$EIPS" -f -g "$IMG_CUR" 2>>"$LOG_FILE"
        log "Screen updated successfully"
        return 0
    fi
    log "ERROR: Failed to download $IMAGE_URL"
    show_toast "Download failed! Check Config"
    return 1
}

# ==========================================================
# Exclusive Touchscreen Flipper (touch_flip)
# ==========================================================

is_touch_running() {
    [ -f "$TOUCH_PID_FILE" ] && kill -0 "$(cat "$TOUCH_PID_FILE" 2>/dev/null)" 2>/dev/null
}

stop_touch_flip() {
    if [ -f "$TOUCH_PID_FILE" ]; then
        TPID=$(cat "$TOUCH_PID_FILE" 2>/dev/null)
        [ -n "$TPID" ] && kill "$TPID" 2>/dev/null || true
        rm -f "$TOUCH_PID_FILE"
        log "Stopped touch_flip helper"
    fi
}

start_touch_flip() {
    stop_touch_flip
    if [ ! -f "${BASE_DIR}/bin/touch_flip" ]; then
        log "WARN: bin/touch_flip not found (copy compiled ARM binary to enable touch page-flip)"
        return 1
    fi
    mkdir -p "$TMP_BIN_DIR"
    cp "${BASE_DIR}/bin/touch_flip" "${TMP_BIN_DIR}/touch_flip"
    chmod 755 "${TMP_BIN_DIR}/touch_flip"
    "${TMP_BIN_DIR}/touch_flip" --exec "$SCRIPT_PATH" </dev/null >>"$LOG_FILE" 2>&1 &
    echo $! > "$TOUCH_PID_FILE"
    log "Started touch_flip helper (PID=$!)"
    return 0
}

toggle_slideshow() {
    CUR_SLIDE=$(get_cfg "SLIDESHOW_ENABLED" "0")
    SLIDE_MIN=$(get_cfg "SLIDESHOW_MINUTES" "5")
    if [ "$CUR_SLIDE" = "1" ]; then
        set_cfg "SLIDESHOW_ENABLED" "0"
        show_toast "Slideshow OFF (Manual Flip)"
    else
        set_cfg "SLIDESHOW_ENABLED" "1"
        show_toast "Slideshow ON (Every ${SLIDE_MIN}m)"
    fi
}

# ==========================================================
# Daemons (Deck Mode + Legacy Single Mode)
# ==========================================================

stop_daemon() {
    stop_touch_flip
    if [ -f "$PID_FILE" ]; then
        OLD_PID=$(cat "$PID_FILE" 2>/dev/null)
        if [ -n "$OLD_PID" ]; then
            kill "$OLD_PID" 2>/dev/null || true
        fi
        rm -f "$PID_FILE"
    fi
    lipc-set-prop com.lab126.powerd preventScreenSaver 0 2>/dev/null || true
    log "Stopped AI Canvas daemon"
}

strip_zero() {
    V=$(echo "$1" | sed 's/^0*//')
    if [ -z "$V" ]; then
        echo "0"
    else
        echo "$V"
    fi
}

is_quiet_hour() {
    # Args: cur_hour quiet_start quiet_end (0..23; start<0 or start==end disables quiet hours)
    H="$1"
    QS="$2"
    QE="$3"
    if [ "$QS" -lt 0 ] || [ "$QE" -lt 0 ] || [ "$QS" -eq "$QE" ]; then
        return 1
    fi
    if [ "$QS" -lt "$QE" ]; then
        [ "$H" -ge "$QS" ] && [ "$H" -lt "$QE" ] && return 0
    else
        [ "$H" -ge "$QS" ] || [ "$H" -lt "$QE" ] && return 0
    fi
    return 1
}

run_deck_loop() {
    MODE="$1"
    echo $$ > "$PID_FILE"
    log "Starting AI Canvas DECK loop (mode=$MODE)"

    # Wait 6s so PEKI/KUAL exits completely before we paint & grab touch
    sleep 6
    lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true

    load_config
    if sync_deck; then
        sleep 2
        # Gentle late-redraw guard on Page 1 after KUAL closes
        CUR_P=$(get_page_file "$(get_current_idx)")
        [ -n "$CUR_P" ] && "$EIPS" -g "$CUR_P" 2>>"$LOG_FILE"
    fi

    if [ "$MODE" = "battery" ]; then
        log "Deck Battery Saver: turning Wi-Fi OFF after sync"
        lipc-set-prop com.lab126.cmd wirelessEnable 0 2>/dev/null || true
    fi

    if [ "$TOUCH_FLIP" = "1" ]; then
        start_touch_flip || true
    fi

    # Record current hour slot if we already passed SYNC_ALIGN_MINUTE so we don't immediately double-sync
    LAST_SYNC_SLOT=""
    INIT_M=$(strip_zero "$(date '+%M')")
    if [ "$SYNC_ALIGN_MINUTE" -ge 0 ] && [ "$INIT_M" -ge "$SYNC_ALIGN_MINUTE" ]; then
        LAST_SYNC_SLOT=$(date '+%Y%m%d%H')
    fi

    ELAPSED=0
    SLIDE_ELAPSED=0
    TICK=15

    while true; do
        sleep "$TICK"
        ELAPSED=$((ELAPSED + TICK))
        SLIDE_ELAPSED=$((SLIDE_ELAPSED + TICK))

        load_config
        SYNC_SECS=$((INTERVAL_MINUTES * 60))
        [ "$SYNC_SECS" -lt 60 ] && SYNC_SECS=60
        SLIDE_SECS=$((SLIDESHOW_MINUTES * 60))
        [ "$SLIDE_SECS" -lt 30 ] && SLIDE_SECS=30

        CUR_H=$(strip_zero "$(date '+%H')")
        CUR_M=$(strip_zero "$(date '+%M')")
        CUR_SLOT=$(date '+%Y%m%d%H')

        # 0. Quiet hours (e.g. 01:00 ~ 05:59): skip Wi-Fi sync & auto-slideshow to save power
        if is_quiet_hour "$CUR_H" "$QUIET_START_HOUR" "$QUIET_END_HOUR"; then
            ELAPSED=0
            SLIDE_ELAPSED=0
            continue
        fi

        # 1. Decide whether a scheduled cloud sync is due
        DO_SYNC=0
        if [ "$SYNC_ALIGN_MINUTE" -ge 0 ] && [ "$SYNC_ALIGN_MINUTE" -le 59 ] && [ "$INTERVAL_MINUTES" -ge 60 ]; then
            STEP_H=$((INTERVAL_MINUTES / 60))
            [ "$STEP_H" -lt 1 ] && STEP_H=1
            REM_H=$((CUR_H % STEP_H))
            if [ "$REM_H" -eq 0 ] && [ "$CUR_M" -ge "$SYNC_ALIGN_MINUTE" ] && [ "$LAST_SYNC_SLOT" != "$CUR_SLOT" ]; then
                DO_SYNC=1
            fi
        else
            if [ "$ELAPSED" -ge "$SYNC_SECS" ]; then
                DO_SYNC=1
            fi
        fi

        if [ "$DO_SYNC" = "1" ]; then
            log "Scheduled deck sync triggered (align=:${SYNC_ALIGN_MINUTE}, interval=${INTERVAL_MINUTES}m, time=${CUR_H}:${CUR_M})"
            sync_deck || true
            if [ "$MODE" = "battery" ]; then
                log "Deck Battery Saver: turning Wi-Fi OFF after sync"
                lipc-set-prop com.lab126.cmd wirelessEnable 0 2>/dev/null || true
            fi
            LAST_SYNC_SLOT="$CUR_SLOT"
            ELAPSED=0
            SLIDE_ELAPSED=0
            continue
        fi

        # 2. Optional offline local slideshow (zero Wi-Fi!)
        if [ "$SLIDESHOW_ENABLED" = "1" ] && [ "$SLIDE_ELAPSED" -ge "$SLIDE_SECS" ]; then
            if [ "$(get_deck_count)" -gt 1 ]; then
                next_page || true
            fi
            SLIDE_ELAPSED=0
        fi
    done
}

run_loop() {
    MODE="$1"
    echo $$ > "$PID_FILE"
    log "Starting AI Canvas single-image loop (mode=$MODE)"

    sleep 6
    lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true

    FIRST_RUN=1
    while true; do
        load_config
        SLEEP_SECS=$((INTERVAL_MINUTES * 60))
        [ "$SLEEP_SECS" -lt 60 ] && SLEEP_SECS=60

        if fetch_and_draw; then
            if [ "$FIRST_RUN" = "1" ]; then
                sleep 2
                "$EIPS" -g "$IMG_CUR" 2>>"$LOG_FILE"
                FIRST_RUN=0
            fi
        fi

        if [ "$MODE" = "battery" ]; then
            log "Safe Battery Saver: Wi-Fi off, sleeping ${SLEEP_SECS}s"
            lipc-set-prop com.lab126.cmd wirelessEnable 0 2>/dev/null || true
            sleep "$SLEEP_SECS"
        else
            log "Plugged-in mode: sleeping ${SLEEP_SECS}s"
            sleep "$SLEEP_SECS"
        fi
    done
}

# ==========================================================
# Status Page & Port 8888 Web Remote
# ==========================================================

show_status_page() {
    sleep 3
    load_config
    IP=$(get_wifi_ip)
    [ -z "$IP" ] && IP="Offline"
    BATT=$(gasgauge-info -s 2>/dev/null || echo "N/A")
    CNT=$(get_deck_count)
    CUR=$(get_current_idx)
    WEB_STATE="Stopped"
    if [ -f "$WEB_PID_FILE" ] && kill -0 "$(cat "$WEB_PID_FILE" 2>/dev/null)" 2>/dev/null; then
        WEB_STATE="Running (port $WEB_PORT)"
    fi
    TOUCH_STATE="Stopped"
    if is_touch_running; then
        TOUCH_STATE="Active (Right=Next Left=Prev Top=Exit)"
    fi
    SLIDE_STATE="OFF (Manual)"
    [ "$SLIDESHOW_ENABLED" = "1" ] && SLIDE_STATE="ON (Every ${SLIDESHOW_MINUTES}m)"

    ALIGN_LABEL="Relative (${INTERVAL_MINUTES}m)"
    [ "$SYNC_ALIGN_MINUTE" -ge 0 ] && ALIGN_LABEL="Clock :$(printf '%02d' "$SYNC_ALIGN_MINUTE") every ${INTERVAL_MINUTES}m"
    QUIET_LABEL="Disabled"
    if [ "$QUIET_START_HOUR" -ge 0 ] && [ "$QUIET_END_HOUR" -ge 0 ] && [ "$QUIET_START_HOUR" -ne "$QUIET_END_HOUR" ]; then
        QUIET_LABEL="$(printf '%02d:00-%02d:00' "$QUIET_START_HOUR" "$QUIET_END_HOUR")"
    fi

    "$EIPS" -c 2>/dev/null || true
    "$EIPS" 2 2  "=== Kindle AI Canvas v3.2 Status ==="
    "$EIPS" 2 5  "Source      : $SOURCE (${GITHUB_USER}/${GITHUB_REPO})"
    "$EIPS" 2 7  "Cached Deck : Page ${CUR} / ${CNT}"
    "$EIPS" 2 9  "Sync Rule   : ${ALIGN_LABEL}"
    "$EIPS" 2 11 "Quiet Hours : ${QUIET_LABEL}"
    "$EIPS" 2 13 "Slideshow   : ${SLIDE_STATE}"
    "$EIPS" 2 15 "Touch Flip  : ${TOUCH_STATE}"
    "$EIPS" 2 18 "Kindle IP   : $IP"
    "$EIPS" 2 20 "Battery     : $BATT"
    "$EIPS" 2 22 "Web Remote  : $WEB_STATE"
    "$EIPS" 2 25 "Phone Remote & Config URL:"
    "$EIPS" 2 27 "http://${IP}:${WEB_PORT}/cgi-bin/config.cgi"
    "$EIPS" 2 30 "Touch Flip Gestures:"
    "$EIPS" 2 32 "  Right / Swipe Left  -> Next Page"
    "$EIPS" 2 33 "  Left  / Swipe Right -> Prev Page"
    "$EIPS" 2 34 "  Center Tap          -> Toggle Slideshow"
    "$EIPS" 2 35 "  Top Bar Tap         -> Exit Touch Mode"
    "$EIPS" 2 38 "(Tap screen or press power to return)"
}

stop_web_server() {
    if [ -f "$WEB_PID_FILE" ]; then
        WPID=$(cat "$WEB_PID_FILE" 2>/dev/null)
        [ -n "$WPID" ] && kill "$WPID" 2>/dev/null || true
        rm -f "$WEB_PID_FILE"
    fi
    iptables -D INPUT -p tcp --dport "$WEB_PORT" -j ACCEPT 2>/dev/null || true
    log "Web config server stopped"
}

start_web_server() {
    stop_web_server
    wait_for_wifi || true

    TMP_WEB="/tmp/aicanvas_web"
    TMP_BB="${TMP_BIN_DIR}/busybox"
    rm -rf "$TMP_WEB"
    mkdir -p "$TMP_WEB/cgi-bin" "$TMP_BIN_DIR"
    cp "$WEB_DIR/index.html" "$TMP_WEB/index.html" 2>/dev/null || true
    tr -d '\r' < "$WEB_DIR/cgi-bin/config.cgi" > "$TMP_WEB/cgi-bin/config.cgi"
    chmod 755 "$TMP_WEB/cgi-bin/config.cgi"

    HTTPD_CMD=""
    if [ -f "${BASE_DIR}/bin/busybox" ]; then
        cp "${BASE_DIR}/bin/busybox" "$TMP_BB"
        chmod 755 "$TMP_BB"
        if "$TMP_BB" --list 2>>"$LOG_FILE" | grep -qx "httpd"; then
            HTTPD_CMD="$TMP_BB httpd"
        fi
    fi
    if [ -z "$HTTPD_CMD" ] && busybox --list 2>/dev/null | grep -qx "httpd"; then
        HTTPD_CMD="busybox httpd"
    elif [ -z "$HTTPD_CMD" ] && command -v httpd >/dev/null 2>&1; then
        HTTPD_CMD="httpd"
    fi

    if [ -z "$HTTPD_CMD" ]; then
        log "ERROR: httpd binary not available"
        sleep 2
        show_toast "httpd missing! Copy bin/busybox"
        return 1
    fi

    iptables -D INPUT -p tcp --dport "$WEB_PORT" -j ACCEPT 2>/dev/null || true
    iptables -I INPUT -p tcp --dport "$WEB_PORT" -j ACCEPT 2>/dev/null || true

    $HTTPD_CMD -f -p "$WEB_PORT" -h "$TMP_WEB" </dev/null >>"$LOG_FILE" 2>&1 &
    echo $! > "$WEB_PID_FILE"
    log "Started Web Remote UI via ($HTTPD_CMD) on port $WEB_PORT (PID=$!)"

    sleep 2
    IP=$(get_wifi_ip)
    [ -z "$IP" ] && IP="127.0.0.1"
    show_toast "Remote UI: http://${IP}:${WEB_PORT}"
    lipc-set-prop com.lab126.appmgrd start "app://com.lab126.browser?view=http://127.0.0.1:${WEB_PORT}/cgi-bin/config.cgi" 2>/dev/null || true
    sleep 2
    lipc-set-prop com.lab126.browser gotoURL "http://127.0.0.1:${WEB_PORT}/cgi-bin/config.cgi" 2>/dev/null || true
}

case "$1" in
    sync_once)
        (
            exec </dev/null >/dev/null 2>&1
            sleep 5
            lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true
            if sync_deck; then
                sleep 2
                CUR_P=$(get_page_file "$(get_current_idx)")
                [ -n "$CUR_P" ] && "$EIPS" -g "$CUR_P" 2>>"$LOG_FILE"
            fi
        ) &
        ;;
    sync_now)
        # Immediate sync (called from Port 8888 Web Remote)
        (
            exec </dev/null >/dev/null 2>&1
            sync_deck
        ) &
        ;;
    start_deck)
        stop_daemon
        nohup sh "$SCRIPT_PATH" _deck_plugged </dev/null >/dev/null 2>&1 &
        ;;
    start_deck_battery)
        stop_daemon
        nohup sh "$SCRIPT_PATH" _deck_battery </dev/null >/dev/null 2>&1 &
        ;;
    _deck_plugged)
        run_deck_loop "plugged"
        ;;
    _deck_battery)
        run_deck_loop "battery"
        ;;
    next)
        next_page
        ;;
    prev)
        prev_page
        ;;
    goto)
        draw_page "${2:-1}"
        ;;
    toggle_slide)
        toggle_slideshow
        ;;
    touch_start)
        (
            exec </dev/null >/dev/null 2>&1
            sleep 5
            lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true
            if [ "$(get_deck_count)" -gt 0 ]; then
                draw_page "$(get_current_idx)"
            fi
            start_touch_flip
        ) &
        ;;
    touch_start_now)
        start_touch_flip
        ;;
    touch_stop)
        stop_touch_flip
        show_toast "Touch Flip Stopped"
        ;;
    touch_exit)
        # Invoked by touch_flip right after releasing EVIOCGRAB on top-bar tap
        rm -f "$TOUCH_PID_FILE"
        stop_daemon
        show_toast "Touch Flip Exited (Normal Kindle)"
        ;;
    once)
        (
            exec </dev/null >/dev/null 2>&1
            sleep 5
            lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true
            if fetch_and_draw; then
                sleep 2
                "$EIPS" -g "$IMG_CUR" 2>>"$LOG_FILE"
            fi
        ) &
        ;;
    start)
        stop_daemon
        nohup sh "$SCRIPT_PATH" _loop_plugged </dev/null >/dev/null 2>&1 &
        ;;
    start_battery)
        stop_daemon
        nohup sh "$SCRIPT_PATH" _loop_battery </dev/null >/dev/null 2>&1 &
        ;;
    _loop_plugged)
        run_loop "plugged"
        ;;
    _loop_battery)
        run_loop "battery"
        ;;
    stop)
        stop_daemon
        show_toast "Stopped."
        ;;
    set_source)
        set_cfg "SOURCE" "$2"
        show_toast "Source -> $2"
        ;;
    set_scene)
        set_cfg "SCENE_FILE" "$2"
        show_toast "Scene -> $2"
        ;;
    set_interval)
        set_cfg "INTERVAL_MINUTES" "$2"
        show_toast "Sync Interval -> ${2}m"
        ;;
    set_slide_interval)
        set_cfg "SLIDESHOW_MINUTES" "$2"
        show_toast "Slide Interval -> ${2}m"
        ;;
    status)
        show_status_page </dev/null >/dev/null 2>&1 &
        ;;
    web_start)
        nohup sh "$SCRIPT_PATH" _web_start_bg </dev/null >/dev/null 2>&1 &
        ;;
    _web_start_bg)
        start_web_server
        ;;
    web_stop)
        stop_web_server
        show_toast "Web Remote Stopped."
        ;;
    *)
        echo "Usage: $0 {start_deck_battery|start_deck|sync_once|next|prev|goto N|toggle_slide|touch_start|touch_stop|stop|once|start|start_battery|status|web_start|web_stop}"
        ;;
esac
