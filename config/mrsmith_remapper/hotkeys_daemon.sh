#!/system/bin/sh
CONF="/data/adb/hotkeys.conf"
LOG="/data/local/tmp/hotkeys_daemon.log"
STATE="/data/local/tmp"
TAGGER_LOCK="$STATE/tagger.active"
TAGGER_SESSION="$STATE/tagger_session"

mkdir -p "$STATE" 2>/dev/null
rm -rf "$STATE"/hk_* "$STATE"/tagger* 2>/dev/null

log() { echo "[$(date)] $*" >> "$LOG"; }
log "Starting safe hotkeys_daemon (triple-tap enabled, HOME/ASSIST native)"

now_cs() {
    _up=$(cat /proc/uptime 2>/dev/null)
    _sec=${_up%%.*}
    _frac=${_up#*.}
    _frac=$(echo "$_frac" | cut -c1-2)
    [ -z "$_sec" ] && _sec=0
    [ -z "$_frac" ] && _frac=0
    echo $((_sec * 100 + _frac))
}

get_pkg() {
    _gp_key="$1"
    _gp_def="$2"
    if [ -f "$CONF" ]; then
        _gp_v=$(grep "^${_gp_key}=" "$CONF" 2>/dev/null | head -n1 | cut -d= -f2 | tr -d '\r\n')
        if [ -n "$_gp_v" ]; then
            echo "$_gp_v"
            return 0
        fi
    fi
    echo "$_gp_def"
}

write_mapping() {
    _wm_key="$1"
    _wm_pkg="$2"
    _wm_tmp="${CONF}.tmp.$$"
    if [ -f "$CONF" ]; then
        grep -v "^${_wm_key}=" "$CONF" > "$_wm_tmp" 2>/dev/null || : > "$_wm_tmp"
    else
        : > "$_wm_tmp"
    fi
    echo "${_wm_key}=${_wm_pkg}" >> "$_wm_tmp"
    if mv -f "$_wm_tmp" "$CONF" 2>/dev/null; then
        chmod 644 "$CONF" 2>/dev/null
        sync
        log "mapped $_wm_key -> $_wm_pkg in $CONF"
        return 0
    fi
    rm -f "$_wm_tmp" 2>/dev/null
    return 1
}

cancel_tagger() {
    if [ -e "$TAGGER_LOCK" ] || [ -f "$TAGGER_SESSION" ]; then
        echo "cancelled" > "$TAGGER_SESSION"
        rm -rf "$TAGGER_LOCK" 2>/dev/null
    fi
}

focus_pkg() {
    _fp_line=$(dumpsys window 2>/dev/null | grep -m1 'mCurrentFocus')
    _fp_p=${_fp_line%/*}
    echo "${_fp_p##* }"
}

launch_app() {
    target="$1"
    [ -z "$target" ] && return 1
    case "$target" in
        */*)
            am start -a android.intent.action.MAIN -n "$target" --user 0 >/dev/null 2>&1
            return $?
            ;;
    esac
    if monkey -p "$target" -c android.intent.category.LEANBACK_LAUNCHER 1 >/dev/null 2>&1; then
        return 0
    fi
    if monkey -p "$target" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1; then
        return 0
    fi
    act=$(cmd package resolve-activity -a android.intent.action.MAIN -c android.intent.category.LEANBACK_LAUNCHER --brief "$target" 2>/dev/null | tail -n 1)
    if [ -z "$act" ] || [ "$act" = "No activity found" ]; then
        act=$(cmd package resolve-activity -a android.intent.action.MAIN -c android.intent.category.LAUNCHER --brief "$target" 2>/dev/null | tail -n 1)
    fi
    if [ -n "$act" ] && [ "$act" != "No activity found" ]; then
        am start -n "$act" -a android.intent.action.MAIN --user 0 >/dev/null 2>&1
        return 0
    fi
    return 1
}

launch_tagger() {
    _tg_key="$1"
    _tg_session="$$-$(now_cs)"
    echo "$_tg_session" > "$TAGGER_SESSION"
    echo "$_tg_key" > "$STATE/tagger_key"
    rm -rf "$TAGGER_LOCK" 2>/dev/null
    mkdir "$TAGGER_LOCK" 2>/dev/null

    log "tagger start $_tg_key session=$_tg_session"
    am start -n com.android.tv.settings/.device.apps.AllAppsActivity >/dev/null 2>&1

    _tg_ok=0
    _tg_i=0
    while [ "$_tg_i" -lt 12 ]; do
        if [ "$(cat "$TAGGER_SESSION" 2>/dev/null)" != "$_tg_session" ]; then
            return
        fi
        _tg_focus=$(focus_pkg)
        if [ "$_tg_focus" = "com.android.tv.settings" ]; then
            _tg_ok=1
            break
        fi
        sleep 0.25
        _tg_i=$((_tg_i + 1))
    done
    if [ "$_tg_ok" != "1" ]; then
        [ "$(cat "$TAGGER_SESSION" 2>/dev/null)" = "$_tg_session" ] && rm -rf "$TAGGER_LOCK"
        return
    fi

    _tg_sel=""
    _tg_i=0
    while [ "$_tg_i" -lt 60 ]; do
        if [ "$(cat "$TAGGER_SESSION" 2>/dev/null)" != "$_tg_session" ]; then
            return
        fi
        _tg_focus=$(focus_pkg)
        case "$_tg_focus" in
            *.*)
                case "$_tg_focus" in
                    com.android.tv.settings|com.gathin.tvhome|com.overdevs.at4k|com.klevico.monet|com.android.systemui|android|com.android.deskclock|com.google.android.katniss)
                        ;;
                    *)
                        _tg_sel="$_tg_focus"
                        break
                        ;;
                esac
                ;;
        esac
        sleep 0.5
        _tg_i=$((_tg_i + 1))
    done

    if [ "$(cat "$TAGGER_SESSION" 2>/dev/null)" != "$_tg_session" ]; then
        return
    fi
    if [ -n "$_tg_sel" ]; then
        log "tagger selected $_tg_sel for $_tg_key"
        write_mapping "$_tg_key" "$_tg_sel"
        launch_app "$_tg_sel"
    else
        log "tagger timed out for $_tg_key"
    fi
    rm -rf "$TAGGER_LOCK"
}

handle_hotkey() {
    _hk_key="$1"
    _hk_def="$2"
    _hk_countfile="$STATE/hk_${_hk_key}.count"
    _hk_tapfile="$STATE/hk_${_hk_key}.tap"
    _hk_lastfile="$STATE/hk_${_hk_key}.last"

    _hk_now=$(now_cs)
    _hk_last=$(cat "$_hk_lastfile" 2>/dev/null)
    [ -z "$_hk_last" ] && _hk_last=0

    _hk_delta=$((_hk_now - _hk_last))
    if [ "$_hk_delta" -lt 0 ]; then
        _hk_last=0
        _hk_delta=9999
    elif [ "$_hk_delta" -lt 15 ]; then
        return
    fi

    _hk_count=$(cat "$_hk_countfile" 2>/dev/null)
    [ -z "$_hk_count" ] && _hk_count=0
    if [ "$_hk_delta" -gt 60 ]; then
        _hk_count=0
    fi

    _hk_count=$((_hk_count + 1))
    echo "$_hk_now" > "$_hk_lastfile"
    echo "$_hk_count" > "$_hk_countfile"
    _hk_tapid="$$-${_hk_now}-${_hk_count}"
    echo "$_hk_tapid" > "$_hk_tapfile"
    log "$_hk_key press count=$_hk_count gap=${_hk_delta}cs"

    if [ "$_hk_count" -ge 3 ]; then
        echo 0 > "$_hk_countfile"
        echo "0" > "$_hk_tapfile"
        launch_tagger "$_hk_key" &
    else
        (
            sleep 0.6
            _hk_cur=$(cat "$_hk_tapfile" 2>/dev/null)
            if [ "$_hk_cur" = "$_hk_tapid" ]; then
                echo 0 > "$_hk_countfile"
                echo "0" > "$_hk_tapfile"
                _hk_pkg=$(get_pkg "$_hk_key" "$_hk_def")
                [ -n "$_hk_pkg" ] && launch_app "$_hk_pkg"
            fi
        ) &
    fi
}

while true; do
    getevent -l 2>/dev/null | while read -r dev type code val; do
        [ "$type" = "EV_KEY" ] && [ "$val" = "DOWN" ] || continue

        _ev=${dev%:}; DEV_NAME=$(cat "/sys/class/input/${_ev##*/}/device/name" 2>/dev/null || echo "Remote")
        echo "$code" > /data/local/tmp/last_key 2>/dev/null
        echo "$DEV_NAME" > /data/local/tmp/last_key_device 2>/dev/null
        date +%s > /data/local/tmp/last_key_time 2>/dev/null
        chmod 666 /data/local/tmp/last_key /data/local/tmp/last_key_device /data/local/tmp/last_key_time 2>/dev/null

        case "$code" in
            KEY_HOMEPAGE|KEY_HOME|KEY_SEARCH|KEY_VOICECOMMAND|KEY_BACK)
                cancel_tagger
                ;;
            KEY_F17)
                handle_hotkey "KEY_F17" "com.google.android.youtube.tv"
                ;;
            KEY_F16|KEY_F18|KEY_F4)
                handle_hotkey "$code" "com.lagradost.cloudstream3"
                ;;
            KEY_F15|KEY_F7)
                handle_hotkey "$code" "app.netmirror.newtv"
                ;;
            KEY_F14)
                handle_hotkey "KEY_F14" "in.startv.hotstar"
                ;;
            KEY_F5)
                handle_hotkey "KEY_F5" "com.jio.media.jiotvplus"
                ;;
            KEY_EPG|KEY_F13|KEY_F6|KEY_TV)
                handle_hotkey "$code" "com.jio.media.livetv"
                ;;
            KEY_HELP|KEY_RECORD|KEY_RED|KEY_GREEN|KEY_YELLOW|KEY_BLUE|KEY_PROG_RED|KEY_PROG_GREEN|KEY_PROG_YELLOW|KEY_PROG_BLUE|KEY_INFO|KEY_F8|KEY_F9|KEY_F10|KEY_F11|KEY_F12)
                handle_hotkey "$code" ""
                ;;
            *)
                if [ -f "$CONF" ] && grep -q "^${code}=" "$CONF" 2>/dev/null; then
                    handle_hotkey "$code" ""
                fi
                ;;
        esac
    done
    log "getevent exited; restarting in 2s"
    sleep 2
done
