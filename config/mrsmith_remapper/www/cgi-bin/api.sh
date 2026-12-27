#!/system/bin/sh
CONF="/data/adb/hotkeys.conf"

printf "HTTP/1.0 200 OK\r\n"
printf "Content-Type: application/json\r\n"
printf "Access-Control-Allow-Origin: *\r\n"
printf "Access-Control-Allow-Methods: GET, POST, OPTIONS\r\n"
printf "Access-Control-Allow-Headers: Content-Type\r\n\r\n"

ACTION=""
PKG=""
VAL=""
if [ -n "$QUERY_STRING" ]; then
    ACTION=$(echo "$QUERY_STRING" | tr '&' '\n' | grep '^action=' | cut -d= -f2)
    PKG=$(echo "$QUERY_STRING" | tr '&' '\n' | grep '^pkg=' | cut -d= -f2)
    VAL=$(echo "$QUERY_STRING" | tr '&' '\n' | grep '^val=' | cut -d= -f2)
fi

case "$ACTION" in
    get_config)
        if [ -f "$CONF" ]; then
            awk 'BEGIN{printf "{\"config\":\""}{gsub(/\\/, "\\\\"); gsub(/"/, "\\\""); gsub(/\r/, ""); printf "%s\\n", $0}END{print "\"}"}' "$CONF"
        else
            printf '{"config":""}\n'
        fi
        ;;
    get_apps)
        printf '{"apps":['
        first=1
        for p in $(pm list packages -3 2>/dev/null | cut -d: -f2 | sort); do
            [ -z "$p" ] && continue
            if [ $first -eq 0 ]; then printf ","; fi
            first=0
            printf "\"%s\"" "$p"
        done
        for sysapp in com.google.android.youtube.tv com.netflix.ninja in.startv.hotstar com.amazon.amazonvideo.livingroom com.jio.media.jiotvplus com.jio.media.livetv com.android.vending com.jio.store com.gathin.tvhome; do
            if pm list packages 2>/dev/null | grep -q "$sysapp"; then
                if [ $first -eq 0 ]; then printf ","; fi
                first=0
                printf "\"%s\"" "$sysapp"
            fi
        done
        printf ']}\n'
        ;;
    get_last_key)
        LAST=$(cat /data/local/tmp/last_key 2>/dev/null | tr -d '\r\n')
        DEV=$(cat /data/local/tmp/last_key_device 2>/dev/null | tr -d '\r\n')
        TIME=$(cat /data/local/tmp/last_key_time 2>/dev/null | tr -d '\r\n')
        printf '{"last_key":"%s","device":"%s","timestamp":"%s"}\n' "$LAST" "$DEV" "$TIME"
        ;;
    test_app)
        if [ -n "$PKG" ]; then
            monkey -p "$PKG" -c android.intent.category.LEANBACK_LAUNCHER 1 >/dev/null 2>&1 || monkey -p "$PKG" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1 || am start -n "$PKG" >/dev/null 2>&1
            printf '{"status":"launched","package":"%s"}\n' "$PKG"
        else
            printf '{"error":"missing package"}\n'
        fi
        ;;
    save_config)
        if [ "$REQUEST_METHOD" = "POST" ]; then
            if [ -n "$CONTENT_LENGTH" ] && [ "$CONTENT_LENGTH" -gt 0 ]; then
                head -c "$CONTENT_LENGTH" | tr -d '\r' > "$CONF"
            else
                cat | tr -d '\r' > "$CONF"
            fi
            chmod 644 "$CONF"
            printf '{"status":"ok","message":"Config saved successfully"}\n'
        else
            printf '{"error":"POST required"}\n'
        fi
        ;;
    restart_daemon)
        killall hotkeys_daemon.sh 2>/dev/null
        pkill -f hotkeys_daemon.sh 2>/dev/null
        nohup /system/etc/mrsmith_remapper/hotkeys_daemon.sh >/dev/null 2>&1 &
        printf '{"status":"restarted"}\n'
        ;;
    get_dolby_status)
        DV_CAP=$(cat /sys/class/amhdmitx/amhdmitx0/dv_cap 2>/dev/null | tr -d '\r\n')
        DV_EN=$(cat /sys/module/aml_media/parameters/dolby_vision_enable 2>/dev/null | tr -d '\r\n')
        DV_BYPASS=$(cat /sys/module/aml_media/parameters/dolby_vision_efuse_bypass 2>/dev/null | tr -d '\r\n')
        DV_MODE=$(cat /sys/module/aml_media/parameters/dolby_vision_mode 2>/dev/null | tr -d '\r\n')
        DV_LL=$(cat /sys/module/aml_media/parameters/dv_ll_output_mode 2>/dev/null | tr -d '\r\n')
        HPD=$(cat /sys/class/amhdmitx/amhdmitx0/hpd_state 2>/dev/null | tr -d '\r\n')
        DV_PROP=$(getprop ro.vendor.platform.support.dolbyvision | tr -d '\r\n')
        AUDIO_DOLBY=$(getprop ro.vendor.platform.support.dolby | tr -d '\r\n')
        MS12_PROP=$(getprop persist.vendor.audio.ms12.enable | tr -d '\r\n')
        printf '{"dv_cap":"%s","dv_enable":"%s","dv_efuse_bypass":"%s","dv_mode":"%s","dv_ll":"%s","hpd":"%s","dv_prop":"%s","audio_dolby":"%s","ms12_prop":"%s"}\n' \
            "$DV_CAP" "$DV_EN" "$DV_BYPASS" "$DV_MODE" "$DV_LL" "$HPD" "$DV_PROP" "$AUDIO_DOLBY" "$MS12_PROP"
        ;;
    set_dv_enable)
        TARGET="Y"
        [ "$VAL" = "0" ] && TARGET="N"
        echo "$TARGET" > /sys/module/aml_media/parameters/dolby_vision_enable 2>/dev/null
        echo "$TARGET" > /sys/module/aml_media/parameters/dolby_vision_efuse_bypass 2>/dev/null
        printf '{"status":"ok","value":"%s"}\n' "$TARGET"
        ;;
    launch_tv_sound)
        am start -n com.android.tv.settings/.device.displaysound.DisplaySoundActivity >/dev/null 2>&1
        printf '{"status":"launched","activity":"DisplaySoundActivity"}\n'
        ;;
    status)
        RUNNING=0
        if pgrep -f hotkeys_daemon.sh >/dev/null; then
            RUNNING=1
        fi
        IP=$(ip -4 addr show wlan0 2>/dev/null | grep -o 'inet [0-9.]*' | cut -d' ' -f2)
        if [ -z "$IP" ]; then
            IP=$(ip -4 addr show eth0 2>/dev/null | grep -o 'inet [0-9.]*' | cut -d' ' -f2)
        fi
        printf '{"daemon_running":%d,"ip":"%s"}\n' "$RUNNING" "$IP"
        ;;
    *)
        printf '{"status":"ready","usage":"action=get_config|get_apps|get_last_key|save_config|test_app|restart_daemon|get_dolby_status|set_dv_enable|launch_tv_sound|status"}\n'
        ;;
esac
