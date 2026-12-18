#!/bin/sh
# Kindle 8 (KT3, 600x800) AI Canvas Controller + On-Kindle Config Manager
# Runs natively on Kindle firmware 5.16.2.1.1 (armel).

export PATH="/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

BASE_DIR="/mnt/us/extensions/aicanvas"
SCRIPT_PATH="${BASE_DIR}/bin/aicanvas.sh"
CONFIG_FILE="${BASE_DIR}/config.txt"
LOG_FILE="${BASE_DIR}/aicanvas.log"
WEB_DIR="${BASE_DIR}/web"
PID_FILE="/tmp/aicanvas.pid"
WEB_PID_FILE="/tmp/aicanvas_web.pid"
IMG_TMP="/tmp/aicanvas_new.png"
IMG_CUR="/tmp/aicanvas.png"
EIPS="/usr/sbin/eips"
WEB_PORT="8888"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" >> "$LOG_FILE"
    # Keep log file compact (< 250 lines)
    if [ -f "$LOG_FILE" ] && [ "$(wc -l < "$LOG_FILE" 2>/dev/null || echo 0)" -gt 250 ]; then
        tail -n 150 "$LOG_FILE" > /tmp/aicanvas_log.tmp 2>/dev/null && mv /tmp/aicanvas_log.tmp "$LOG_FILE"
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
    SOURCE=$(get_cfg "SOURCE" "local")
    SCENE_FILE=$(get_cfg "SCENE_FILE" "display.png")
    INTERVAL_MINUTES=$(get_cfg "INTERVAL_MINUTES" "60")
    LOCAL_BASE_URL=$(get_cfg "LOCAL_BASE_URL" "http://192.168.0.103:8000" | sed 's:/*$::')
    GITHUB_USER=$(get_cfg "GITHUB_USER" "your_github_username")
    GITHUB_REPO=$(get_cfg "GITHUB_REPO" "kindle-ai-canvas")
    CUSTOM_URL=$(get_cfg "CUSTOM_URL" "")
    LEGACY_URL=$(get_cfg "IMAGE_URL" "")

    case "$SOURCE" in
        github)
            IMAGE_URL="https://${GITHUB_USER}.github.io/${GITHUB_REPO}/${SCENE_FILE}"
            ;;
        custom)
            IMAGE_URL="$CUSTOM_URL"
            ;;
        local)
            IMAGE_URL="${LOCAL_BASE_URL}/${SCENE_FILE}"
            ;;
        *)
            IMAGE_URL="$LEGACY_URL"
            ;;
    esac

    if [ -z "$IMAGE_URL" ] && [ -n "$LEGACY_URL" ]; then
        IMAGE_URL="$LEGACY_URL"
    fi
}

show_toast() {
    "$EIPS" 2 38 "                                              " 2>/dev/null || true
    "$EIPS" 2 38 "AI Canvas: $1" 2>/dev/null || true
}

get_wifi_ip() {
    ifconfig wlan0 2>/dev/null | grep "inet addr:" | sed -n 's/.*inet addr:\([0-9.]*\).*/\1/p' | head -n 1
}

wait_for_wifi() {
    lipc-set-prop com.lab126.cmd wirelessEnable 1 2>/dev/null || true
    TRIES=0
    while [ "$TRIES" -lt 25 ]; do
        if [ -n "$(get_wifi_ip)" ]; then
            return 0
        fi
        sleep 1
        TRIES=$((TRIES + 1))
    done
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

    SEP="?"
    case "$IMAGE_URL" in
        *\?*) SEP="&" ;;
    esac
    FETCH_URL="${IMAGE_URL}${SEP}t=$(date +%s)"

    log "Fetching $FETCH_URL (source=$SOURCE scene=$SCENE_FILE)"
    rm -f "$IMG_TMP"
    DL_OK=0
    if command -v curl >/dev/null 2>&1; then
        if curl -k -L -f -sS --connect-timeout 10 --max-time 30 -o "$IMG_TMP" "$FETCH_URL" 2>>"$LOG_FILE"; then
            DL_OK=1
        fi
    elif command -v wget >/dev/null 2>&1; then
        if wget --no-check-certificate -T 20 -O "$IMG_TMP" "$FETCH_URL" 2>>"$LOG_FILE"; then
            DL_OK=1
        fi
    else
        log "ERROR: Neither curl nor wget found"
    fi

    if [ "$DL_OK" = "1" ] && [ -s "$IMG_TMP" ]; then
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

stop_daemon() {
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

run_loop() {
    MODE="$1"
    echo $$ > "$PID_FILE"
    log "Starting AI Canvas loop (mode=$MODE)"

    # Give PEKI/KUAL enough time (6s) to fully exit so the Library never redraws over our canvas
    sleep 6
    lipc-set-prop com.lab126.powerd preventScreenSaver 1 2>/dev/null || true

    FIRST_RUN=1
    while true; do
        load_config
        SLEEP_SECS=$((INTERVAL_MINUTES * 60))
        if [ "$SLEEP_SECS" -lt 60 ]; then
            SLEEP_SECS=60
        fi

        if fetch_and_draw; then
            # On first draw after KUAL closes, wait 2s and gently redraw once in case Kindle UI refreshed late
            if [ "$FIRST_RUN" = "1" ]; then
                sleep 2
                "$EIPS" -g "$IMG_CUR" 2>>"$LOG_FILE"
                FIRST_RUN=0
            fi
        fi

        if [ "$MODE" = "battery" ]; then
            # Safe Battery Saver: turn off power-hungry Wi-Fi radio between cycles WITHOUT
            # calling raw `rtcwake -m mem` (which conflicts with Kindle powerd/lab126_gui and causes freezes/home flashes).
            log "Safe Battery Saver: Wi-Fi off, sleeping ${SLEEP_SECS}s"
            lipc-set-prop com.lab126.cmd wirelessEnable 0 2>/dev/null || true
            sleep "$SLEEP_SECS"
        else
            log "Plugged-in mode: sleeping ${SLEEP_SECS}s"
            sleep "$SLEEP_SECS"
        fi
    done
}

show_status_page() {
    sleep 3
    load_config
    IP=$(get_wifi_ip)
    [ -z "$IP" ] && IP="Offline"
    BATT=$(gasgauge-info -s 2>/dev/null || echo "N/A")
    WEB_STATE="Stopped"
    if [ -f "$WEB_PID_FILE" ] && kill -0 "$(cat "$WEB_PID_FILE" 2>/dev/null)" 2>/dev/null; then
        WEB_STATE="Running (port $WEB_PORT)"
    fi

    "$EIPS" -c 2>/dev/null || true
    "$EIPS" 2 2  "=== Kindle AI Canvas Status ==="
    "$EIPS" 2 5  "Source   : $SOURCE"
    "$EIPS" 2 7  "Scene    : $SCENE_FILE"
    "$EIPS" 2 9  "Interval : ${INTERVAL_MINUTES} min"
    "$EIPS" 2 11 "GitHub   : ${GITHUB_USER}/${GITHUB_REPO}"
    "$EIPS" 2 13 "Local    : ${LOCAL_BASE_URL}"
    "$EIPS" 2 16 "Active URL:"
    "$EIPS" 2 18 "$(echo "$IMAGE_URL" | cut -c1-44)"
    "$EIPS" 2 19 "$(echo "$IMAGE_URL" | cut -c45-88)"
    "$EIPS" 2 22 "Kindle Wi-Fi IP : $IP"
    "$EIPS" 2 24 "Battery         : $BATT"
    "$EIPS" 2 26 "Web Config UI   : $WEB_STATE"
    "$EIPS" 2 29 "Phone Config URL:"
    "$EIPS" 2 31 "http://${IP}:${WEB_PORT}/cgi-bin/config.cgi"
    "$EIPS" 2 36 "(Tap screen or power button to return)"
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

    # Copy CGI script and static ARM busybox to /tmp so we can chmod +x (FAT32 /mnt/us cannot hold +x).
    # CRITICAL: filename MUST remain literally "busybox" (not renamed!) so BusyBox multicall works!
    TMP_WEB="/tmp/aicanvas_web"
    TMP_BB="/tmp/aicanvas_bin/busybox"
    rm -rf "$TMP_WEB"
    mkdir -p "$TMP_WEB/cgi-bin" "/tmp/aicanvas_bin"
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

    # Open Kindle's internal iptables firewall for port 8888 so phone/PC browser can connect over Wi-Fi
    iptables -D INPUT -p tcp --dport "$WEB_PORT" -j ACCEPT 2>/dev/null || true
    iptables -I INPUT -p tcp --dport "$WEB_PORT" -j ACCEPT 2>/dev/null || true

    $HTTPD_CMD -f -p "$WEB_PORT" -h "$TMP_WEB" </dev/null >>"$LOG_FILE" 2>&1 &
    echo $! > "$WEB_PID_FILE"
    log "Started Web Config UI via ($HTTPD_CMD) on port $WEB_PORT (PID=$!)"

    sleep 2
    IP=$(get_wifi_ip)
    [ -z "$IP" ] && IP="127.0.0.1"
    show_toast "Config UI: http://${IP}:${WEB_PORT}"
    lipc-set-prop com.lab126.appmgrd start "app://com.lab126.browser?view=http://127.0.0.1:${WEB_PORT}/cgi-bin/config.cgi" 2>/dev/null || true
    sleep 2
    lipc-set-prop com.lab126.browser gotoURL "http://127.0.0.1:${WEB_PORT}/cgi-bin/config.cgi" 2>/dev/null || true
}

case "$1" in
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
        show_toast "Interval -> ${2}m"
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
        show_toast "Web Config Stopped."
        ;;
    *)
        echo "Usage: $0 {once|start|start_battery|stop|set_source|set_scene|set_interval|status|web_start|web_stop}"
        ;;
esac
