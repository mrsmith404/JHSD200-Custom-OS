#!/system/bin/sh
LOG=/data/local/tmp/mrsmith_boot.log
echo "=== mrsmith_boot start $(date) ===" > "$LOG"

setprop persist.sys.bootvideo 0 2>/dev/null || true
setprop persist.vendor.media.bootvideo 0 2>/dev/null || true
setprop service.adb.tcp.port 5555 2>/dev/null || true
setprop persist.adb.tcp.port 5555 2>/dev/null || true
if [ "$(settings get global adb_enabled 2>/dev/null)" = "1" ]; then
    stop adbd 2>/dev/null || true
    start adbd 2>/dev/null || true
fi

mkdir -p /data/adb 2>/dev/null || true
if [ ! -f /data/adb/hotkeys.conf ]; then
    cp /system/etc/mrsmith_remapper/default_hotkeys.conf /data/adb/hotkeys.conf 2>/dev/null || true
    chmod 644 /data/adb/hotkeys.conf 2>/dev/null || true
fi

install_split_dir() {
    D="$1"
    [ -d "$D" ] || return 0
    TOT=0
    for f in "$D"/*.apk; do
        [ -f "$f" ] || continue
        SZ=$(wc -c < "$f" 2>/dev/null || echo 0)
        TOT=$((TOT + SZ))
    done
    [ "$TOT" -gt 0 ] || return 0
    SID=$(pm install-create -r -g -S "$TOT" 2>/dev/null | sed -n 's/.*\[\([0-9]*\)\].*/\1/p')
    [ -n "$SID" ] || return 1
    IDX=0
    for f in "$D"/*.apk; do
        [ -f "$f" ] || continue
        SZ=$(wc -c < "$f")
        pm install-write -S "$SZ" "$SID" "split_${IDX}.apk" "$f" >/dev/null 2>&1 || true
        IDX=$((IDX + 1))
    done
    pm install-commit "$SID" >> "$LOG" 2>&1 || true
}

block_jiostore_bg() {
    pm enable com.jio.store/.activities.HomeActivity >/dev/null 2>&1 || true
    pm enable com.jio.store/.jobsheduler.DownloadService >/dev/null 2>&1 || true
    pm enable com.jio.store/.jobsheduler.InstallJobService >/dev/null 2>&1 || true
    pm enable com.jio.store/.receiver.InstallUninstallReceiver >/dev/null 2>&1 || true
    cmd appops set com.jio.store REQUEST_INSTALL_PACKAGES allow >/dev/null 2>&1 || true
    cmd appops set com.jio.store RUN_IN_BACKGROUND ignore >/dev/null 2>&1 || true
    cmd appops set com.jio.store RUN_ANY_IN_BACKGROUND ignore >/dev/null 2>&1 || true
    cmd appops set com.jio.store BOOT_COMPLETED ignore >/dev/null 2>&1 || true
    for jc in         com.jio.store/.receiver.BootCompletedReceiver         com.jio.store/.receiver.AppInstallReceiver         com.jio.store/.receiver.AutoUpdateReceiver         com.jio.store/.receiver.GlobalReceiver         com.jio.store/.receiver.SSOLoginReceiver         com.jio.store/.jobsheduler.AppInstallJobService         com.jio.store/.jobsheduler.CMDJobService         com.jio.store/.jobsheduler.UpdateRequestJobService         com.jio.store/.jobsheduler.GameInstallJobService         com.jio.store/.jobsheduler.AdsDownloadJobService         com.jio.store/.jobsheduler.AdsJobService         com.jio.store/.jobsheduler.PromoJobService         com.jio.store/.jobsheduler.NotificationJobService         com.jio.store/androidx.work.impl.background.systemjob.SystemJobService         com.jio.store/androidx.work.impl.background.systemalarm.SystemAlarmService         com.jio.store/androidx.work.impl.foreground.SystemForegroundService         com.jio.store/androidx.work.impl.background.systemalarm.RescheduleReceiver; do
        pm disable "$jc" >/dev/null 2>&1 || true
    done
    cmd appops set com.jio.stb.jioservice REQUEST_INSTALL_PACKAGES ignore >/dev/null 2>&1 || true
    cmd appops set com.jio.sdk REQUEST_INSTALL_PACKAGES ignore >/dev/null 2>&1 || true
}

grant_unknown_sources() {
    for pkg in $(pm list packages -3 2>/dev/null | sed 's/package://'); do
        [ -n "$pkg" ] || continue
        cmd appops set "$pkg" REQUEST_INSTALL_PACKAGES allow >/dev/null 2>&1 || true
    done
}

if [ ! -f /data/system/.mrsmith_jhsd_v1_done ]; then
    sleep 4
    settings put global device_provisioned 1
    settings put secure user_setup_complete 1
    settings put secure tv_user_setup_complete 1
    settings put global development_settings_enabled 1
    settings put global adb_enabled 1
    stop adbd 2>/dev/null || true
    start adbd 2>/dev/null || true
    settings put global install_non_market_apps 1
    settings put secure install_non_market_apps 1
    settings put secure location_mode 3

    pm path com.google.android.youtube.tv >/dev/null 2>&1 || install_split_dir /system/etc/mrsmith_apks/youtube
    pm path com.google.android.inputmethod.latin >/dev/null 2>&1 || install_split_dir /system/etc/mrsmith_apks/gboard
    pm path com.yablio.sendfilestotv >/dev/null 2>&1 || install_split_dir /system/etc/mrsmith_apks/sendfilestotv
    MAGISK_PATH=$(pm path com.topjohnwu.magisk 2>/dev/null | head -n 1)
    if [ -z "$MAGISK_PATH" ] || echo "$MAGISK_PATH" | grep -q "/system/"; then
        pm install -r -g /system/etc/mrsmith_apks/magisk/base.apk >> "$LOG" 2>&1 || true
    fi
    if ! dumpsys package com.google.android.katniss 2>/dev/null | grep -q "versionCode=15040672"; then
        install_split_dir /system/etc/mrsmith_apks/katniss
        sleep 3
    fi

    ime enable com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME >> "$LOG" 2>&1 || true
    ime set com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME >> "$LOG" 2>&1 || true
    settings put secure default_input_method com.google.android.inputmethod.latin/com.android.inputmethod.latin.LatinIME
    cmd package set-home-activity --user 0 com.gathin.tvhome/.MainActivity >/dev/null 2>&1 || true
    cmd overlay enable --user 0 com.google.android.tv.remote.service.overlay >/dev/null 2>&1 || true
    touch /data/system/.mrsmith_jhsd_v1_done
fi

# Always enforce safe defaults on every boot
pm disable-user --user 0 com.jio.remote.btserver >/dev/null 2>&1 || true
if pm path com.iwedia.ui.rjio.launcher.reliance >/dev/null 2>&1; then
    pm uninstall --user 0 com.iwedia.ui.rjio.launcher.reliance >/dev/null 2>&1 || true
    pm disable-user --user 0 com.iwedia.ui.rjio.launcher.reliance >/dev/null 2>&1 || true
    cmd package set-home-activity --user 0 com.gathin.tvhome/.MainActivity >/dev/null 2>&1 || true
fi
block_jiostore_bg
grant_unknown_sources

ensure_clean_home_wallpapers() {
    [ -d /system/etc/mrsmith_theme ] || return 0
    W=0
    while [ "$W" -lt 20 ]; do
        [ -d /sdcard/Android/data ] && break
        sleep 1
        W=$((W + 1))
    done
    sleep 2

    THEME_WALLS="/sdcard/Android/data/com.gathin.tvhome/files/wallpapers"
    THEME_CFG="/sdcard/Android/data/com.gathin.tvhome/files/config.json"
    if [ ! -f "$THEME_CFG" ] || [ ! -d "$THEME_WALLS" ] || [ -z "$(ls -A "$THEME_WALLS" 2>/dev/null)" ]; then
        content delete --uri content://com.gathin.tvhome.theme/wallpapers >> "$LOG" 2>&1 || true
        content write --uri content://com.gathin.tvhome.theme/config.json < /system/etc/mrsmith_theme/config.json >> "$LOG" 2>&1 || true
        for wf in /system/etc/mrsmith_theme/wallpapers/*; do
            [ -f "$wf" ] || continue
            content write --uri "content://com.gathin.tvhome.theme/wallpapers/$(basename "$wf")" < "$wf" >> "$LOG" 2>&1 || true
        done
        echo "mrsmith_jhsd_ambient_glass" | content write --uri content://com.gathin.tvhome.theme/theme_revision >> "$LOG" 2>&1 || true
        echo "theme seeded" >> "$LOG"
    fi

    if dumpsys window windows 2>/dev/null | grep -q "mCurrentFocus=.*com\.gathin\.tvhome"; then
        am force-stop com.gathin.tvhome >/dev/null 2>&1 || true
        sleep 1
        am start -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1 || true
    else
        am force-stop com.gathin.tvhome >/dev/null 2>&1 || true
    fi
}

ensure_clean_home_wallpapers

ensure_assistant() {
    KATNISS_VIS="com.google.android.katniss/.search.serviceapi.KatnissVoiceInteractionService"
    if dumpsys package com.google.android.katniss 2>/dev/null | grep -q "tvsearch.voice.recognition.KatnissRecognitionService"; then
        KATNISS_REC="com.google.android.katniss/com.google.android.apps.tvsearch.voice.recognition.KatnissRecognitionService"
    else
        KATNISS_REC="com.google.android.katniss/com.google.android.apps.gsa.binaries.tv.serviceapi.KatnissRecognitionService"
    fi
    CUR_VIS=$(settings get secure voice_interaction_service 2>/dev/null)
    CUR_AST=$(settings get secure assistant 2>/dev/null)
    if [ "$CUR_VIS" != "$KATNISS_VIS" ] || [ "$CUR_AST" != "$KATNISS_VIS" ]; then
        pm grant com.google.android.katniss android.permission.RECORD_AUDIO 2>/dev/null || true
        pm grant com.google.android.katniss android.permission.ACCESS_FINE_LOCATION 2>/dev/null || true
        pm grant com.google.android.katniss android.permission.ACCESS_COARSE_LOCATION 2>/dev/null || true
        pm grant com.google.android.tts android.permission.RECORD_AUDIO 2>/dev/null || true
        cmd appops set com.google.android.katniss RECORD_AUDIO allow 2>/dev/null || true
        cmd appops set com.google.android.katniss SYSTEM_ALERT_WINDOW allow 2>/dev/null || true
        cmd role add-role-holder --user 0 android.app.role.ASSISTANT com.google.android.katniss >/dev/null 2>&1 || true
        settings put secure assistant "$KATNISS_VIS"
        settings put secure voice_interaction_service "$KATNISS_VIS"
        settings put secure voice_recognition_service "$KATNISS_REC"
        settings put secure assist_structure_enabled 1
        settings put secure assist_screenshot_enabled 1
        echo "ensure_assistant pass=$1 applied" >> "$LOG"
    fi
}

ensure_assistant 1
sleep 10
ensure_assistant 2
sleep 10
ensure_assistant 3

# Keep unknown sources granted & block JioLauncher if JioStore ever drops it
LAST_CNT=$(pm list packages -3 2>/dev/null | wc -l)
while true; do
    sleep 15
    CUR_CNT=$(pm list packages -3 2>/dev/null | wc -l)
    if [ "$CUR_CNT" != "$LAST_CNT" ]; then
        grant_unknown_sources
        if pm path com.iwedia.ui.rjio.launcher.reliance >/dev/null 2>&1; then
            pm uninstall --user 0 com.iwedia.ui.rjio.launcher.reliance >/dev/null 2>&1 || true
            cmd package set-home-activity --user 0 com.gathin.tvhome/.MainActivity >/dev/null 2>&1 || true
        fi
        LAST_CNT="$CUR_CNT"
    fi
done &
