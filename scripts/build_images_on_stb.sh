#!/system/bin/sh
set -e

STAGE=/data/local/tmp/rom_stage
WORK=/data/local/tmp/rom_build/work
MNT_RO=/data/local/tmp/rom_build/mnt_ro
MNT_RW=/data/local/tmp/rom_build/mnt_rw
OUT=/data/local/tmp/rom_build/out

rm -rf "$WORK" "$MNT_RO" "$MNT_RW" "$OUT"
mkdir -p "$WORK" "$MNT_RO" "$MNT_RW" "$OUT"

pad4k() {
    F="$1"
    SZ=$(stat -c '%s' "$F")
    REM=$((SZ % 4096))
    if [ "$REM" -ne 0 ]; then
        NEW=$((SZ + 4096 - REM))
        truncate -s "$NEW" "$F"
    fi
}

fix_perms_tree() {
    DIR="$1"
    CTX="$2"
    [ -e "$DIR" ] || return 0
    chown -R root:root "$DIR"
    find "$DIR" -type d -exec chmod 755 {} +
    find "$DIR" -type f -exec chmod 644 {} +
    if [ -n "$CTX" ]; then
        chcon -R "$CTX" "$DIR" 2>/dev/null || true
    fi
}

prepare_rw_img() {
    SRC_BLK="$1"
    DST_IMG="$2"
    EXPSZ="$3"

    echo "  -> preparing $DST_IMG from $SRC_BLK (expand to $EXPSZ)..."
    dd if="$SRC_BLK" of="$DST_IMG" bs=4194304 status=none
    umount "$MNT_RW" 2>/dev/null || true
    truncate -s "$EXPSZ" "$DST_IMG"
    e2fsck -fy "$DST_IMG" >/dev/null 2>&1 || true
    resize2fs -f "$DST_IMG" >/dev/null 2>&1
    e2fsck -fy -E unshare_blocks "$DST_IMG" >/dev/null 2>&1 || true
    e2fsck -fy "$DST_IMG" >/dev/null 2>&1
    chcon u:object_r:magisk_file:s0 "$DST_IMG" 2>/dev/null || true
    mount -t ext4 -o loop,rw "$DST_IMG" "$MNT_RW"
}

finish_rw_img() {
    IMG="$1"
    sync
    umount "$MNT_RW"
    e2fsck -fy "$IMG" >/dev/null 2>&1 || true
    resize2fs -M "$IMG"
    e2fsck -fy "$IMG" >/dev/null 2>&1
    pad4k "$IMG"
    e2fsck -fn "$IMG" >/dev/null 2>&1 || true
    echo "  -> built $IMG ($(stat -c '%s' "$IMG") bytes)"
}

set_prop_kv() {
    FILE="$1"
    KEY="$2"
    VAL="$3"
    if grep -q "^${KEY}=" "$FILE" 2>/dev/null; then
        sed -i "s|^${KEY}=.*|${KEY}=${VAL}|" "$FILE"
    else
        printf '%s=%s\n' "$KEY" "$VAL" >> "$FILE"
    fi
}

echo "=== [1/4] Building odm_ext_custom.img ==="
ODM_EXT_IMG="$OUT/odm_ext_custom.img"
dd if=/dev/block/by-name/odm_ext of="$ODM_EXT_IMG" bs=1M status=none
e2fsck -fy "$ODM_EXT_IMG" >/dev/null 2>&1 || true
mount -t ext4 -o loop,rw "$ODM_EXT_IMG" "$MNT_RW"
cp "$STAGE/odm_ext_add/logo_files/bootup.bmp" "$MNT_RW/logo_files/bootup.bmp"
cp "$STAGE/odm_ext_add/logo_files/bootup_X3.bmp" "$MNT_RW/logo_files/bootup_X3.bmp"
chown root:root "$MNT_RW/logo_files/bootup.bmp" "$MNT_RW/logo_files/bootup_X3.bmp"
chmod 644 "$MNT_RW/logo_files/bootup.bmp" "$MNT_RW/logo_files/bootup_X3.bmp"
chcon u:object_r:param_tv_file:s0 "$MNT_RW/logo_files/bootup.bmp" "$MNT_RW/logo_files/bootup_X3.bmp" 2>/dev/null || true
sync
umount "$MNT_RW"
e2fsck -fy "$ODM_EXT_IMG" >/dev/null 2>&1 || true
echo "  -> built $ODM_EXT_IMG ($(stat -c '%s' "$ODM_EXT_IMG") bytes)"

echo "=== [2/4] Building vendor_custom.img ==="
VEN_IMG="$OUT/vendor_custom.img"
prepare_rw_img /dev/block/mapper/vendor "$VEN_IMG" 280M
for bv in "$MNT_RW/etc/bootvideo" "$MNT_RW/etc/bootvideo.zip"; do
    if [ -e "$bv" ]; then
        : > "$bv"
        chown root:root "$bv"
        chmod 644 "$bv"
        chcon u:object_r:vendor_configs_file:s0 "$bv" 2>/dev/null || true
    fi
done
VBP="$MNT_RW/build.prop"
set_prop_kv "$VBP" ro.control_privapp_permissions disable
set_prop_kv "$VBP" persist.vendor.media.bootvideo 0
set_prop_kv "$VBP" persist.sys.bootvideo 0
set_prop_kv "$VBP" service.adb.tcp.port 5555
set_prop_kv "$VBP" persist.adb.tcp.port 5555
chown root:root "$VBP"
chmod 600 "$VBP"
chcon u:object_r:vendor_file:s0 "$VBP" 2>/dev/null || true
finish_rw_img "$VEN_IMG"
rm -f "$WORK/vendor_ro.img"

echo "=== [3/4] Building product_custom.img ==="
PROD_IMG="$OUT/product_custom.img"
prepare_rw_img /dev/block/mapper/product "$PROD_IMG" 750M
rm -rf "$MNT_RW/app/TVLauncher" "$MNT_RW/priv-app/TVLauncher" "$MNT_RW/priv-app/TVRecommendations" \
       "$MNT_RW/priv-app/AndroidMediaShell" "$MNT_RW/app/talkback" "$MNT_RW/app/Netflix"
cp -r "$STAGE/product_add/." "$MNT_RW/"
for sub in app priv-app etc/permissions etc/sysconfig; do
    fix_perms_tree "$MNT_RW/$sub" u:object_r:system_file:s0
done
fix_perms_tree "$MNT_RW/overlay" u:object_r:vendor_overlay_file:s0
finish_rw_img "$PROD_IMG"
rm -f "$WORK/product_ro.img"

echo "=== [4/4] Building system_custom.img ==="
SYS_IMG="$OUT/system_custom.img"
prepare_rw_img /dev/block/mapper/system "$SYS_IMG" 1850M
SYS_ROOT="$MNT_RW/system"

rm -rf "$SYS_ROOT/app/TR069ClientService" \
       "$SYS_ROOT/bin/tr069native" \
       "$SYS_ROOT/etc/init/tr069native.rc" \
       "$SYS_ROOT/lib/libtr069client.so" \
       "$SYS_ROOT/lib/libtr069nativeservice.so"
for p in AKA BTRemoteServer Bioscope ChatBot DevModeToggle ExploreMyRemote FTI GamePadUtility \
         HttpUpdate IwediaResetService JioADCServiceA11 JioAdsPushService JioAppOptimizer \
         JioBackgroundScheduler JioCastDialServer JioCommandReceiver JioIMEA11 JioLauncher JioLiveTV \
         JioMemoryManager JioPodService JioRemoteDiagnostics JioSTBInactivityTimer \
         JioSTBLogService JioScreensaverTV JioSettings JioSmartStats JioStoreA11 JioStbWidgets JioTR069Client \
         JioTalkback JioUniversalSetup JioVoice OtaRcuService PADIA11 PVODUpdateService \
         PackageInstaller PicoTTS SCIService SimpleSetup TeamViewerAddon TouchClient UpdateService; do
    rm -rf "$SYS_ROOT/priv-app/$p"
done
rm -f "$SYS_ROOT/etc/permissions/jio_dialserver_permissions.xml" \
      "$SYS_ROOT/etc/permissions/jio_stb_setting_permissions.xml" \
      "$SYS_ROOT/etc/permissions/jio_systemstats.xml" \
      "$SYS_ROOT/etc/permissions/privapp-permissions-devmodetoggle.xml"

rm -rf "$SYS_ROOT/system_ext/priv-app/DroidTvSettings/oat"
cp -r "$STAGE/system_add/." "$SYS_ROOT/"
cp -r "$STAGE/system_ext_add/." "$SYS_ROOT/system_ext/"

fix_perms_tree "$SYS_ROOT/app/FileManagerPlus" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/app/GoogleTTS" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/app/JioTVPlus" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/app/OpenShelf" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/priv-app/DocumentsUI" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/priv-app/JioLiveTV" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/priv-app/JioStoreA11" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/priv-app/PackageInstaller" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/etc/mrsmith_apks" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/etc/mrsmith_theme" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/etc/mrsmith_remapper" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/usr/keylayout" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/system_ext/priv-app/DroidTvSettings" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/system_ext/priv-app/GoogleFeedback" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/system_ext/priv-app/GoogleOneTimeInitializer" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/system_ext/priv-app/GoogleServicesFramework" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/system_ext/priv-app/MicToggleProvider" u:object_r:system_file:s0
fix_perms_tree "$SYS_ROOT/framework/oat" u:object_r:system_file:s0

chown root:root "$SYS_ROOT/framework/services.jar" \
                "$SYS_ROOT/system_ext/etc/selinux/system_ext_mac_permissions.xml"
chmod 644 "$SYS_ROOT/framework/services.jar" \
          "$SYS_ROOT/system_ext/etc/selinux/system_ext_mac_permissions.xml"
chcon u:object_r:system_file:s0 "$SYS_ROOT/framework/services.jar" 2>/dev/null || true
chcon u:object_r:mac_perms_file:s0 "$SYS_ROOT/system_ext/etc/selinux/system_ext_mac_permissions.xml" 2>/dev/null || true

chown root:root "$SYS_ROOT/etc/hosts" "$SYS_ROOT/media/bootanimation.zip" \
                "$SYS_ROOT/etc/init/mrsmith_custom.rc" \
                "$SYS_ROOT/etc/permissions"/privapp-permissions-*.xml \
                "$SYS_ROOT/system_ext/etc/permissions"/privapp-permissions-*.xml
chmod 644 "$SYS_ROOT/etc/hosts" "$SYS_ROOT/media/bootanimation.zip" \
          "$SYS_ROOT/etc/init/mrsmith_custom.rc" \
          "$SYS_ROOT/etc/permissions"/privapp-permissions-*.xml \
          "$SYS_ROOT/system_ext/etc/permissions"/privapp-permissions-*.xml
chcon u:object_r:system_file:s0 "$SYS_ROOT/etc/hosts" "$SYS_ROOT/media/bootanimation.zip" \
                                "$SYS_ROOT/etc/init/mrsmith_custom.rc" \
                                "$SYS_ROOT/etc/permissions"/privapp-permissions-*.xml \
                                "$SYS_ROOT/system_ext/etc/permissions"/privapp-permissions-*.xml 2>/dev/null || true

for binf in "$SYS_ROOT/bin/mrsmith_boot.sh" \
            "$SYS_ROOT/etc/mrsmith_remapper/busybox" \
            "$SYS_ROOT/etc/mrsmith_remapper/hotkeys_daemon.sh" \
            "$SYS_ROOT/etc/mrsmith_remapper/www/cgi-bin/api.sh"; do
    chown root:shell "$binf"
    chmod 755 "$binf"
    chcon u:object_r:system_file:s0 "$binf" 2>/dev/null || true
done

SBP="$SYS_ROOT/build.prop"
set_prop_kv "$SBP" ro.build.display.id JHSD200-CustomTV-mrsmith404
set_prop_kv "$SBP" ro.build.type userdebug
set_prop_kv "$SBP" ro.system.build.type userdebug
set_prop_kv "$SBP" ro.control_privapp_permissions disable
set_prop_kv "$SBP" persist.sys.bootvideo 0
set_prop_kv "$SBP" persist.vendor.media.bootvideo 0
set_prop_kv "$SBP" service.adb.tcp.port 5555
set_prop_kv "$SBP" persist.adb.tcp.port 5555
chown root:root "$SBP"
chmod 600 "$SBP"
chcon u:object_r:system_file:s0 "$SBP" 2>/dev/null || true

finish_rw_img "$SYS_IMG"
rm -f "$WORK/system_ro.img"

echo "=== SUMMARY ==="
TOTAL=0
for f in "$OUT/system_custom.img" "$OUT/vendor_custom.img" "$OUT/product_custom.img"; do
    SZ=$(stat -c '%s' "$f")
    TOTAL=$((TOTAL + SZ))
    echo "  $(basename "$f"): $SZ bytes"
done
ODM_SZ=$(blockdev --getsize64 /dev/block/mapper/odm)
TOTAL=$((TOTAL + ODM_SZ))
echo "  odm (stock): $ODM_SZ bytes"
echo "  TOTAL dynamic partitions = $TOTAL bytes (super usable max = 1836056576 bytes)"
