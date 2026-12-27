"""Prepare custom splash/logo assets and stage all JHSD200 Custom OS files."""
import gzip
import io
import os
import shutil
import struct
import zipfile
import zlib
from PIL import Image, ImageDraw, ImageFont

JHSD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JMSC = r"..\JMSC200A-Custom-OS"
BACKUP_DUMP = os.path.join(JHSD, "backup_stock", "dump")
MODULES = os.path.join(JHSD, "backup_stock", "modules")
KEPT = os.path.join(JHSD, "backup_stock", "kept_apks")
OPENJIO = r"..\OpenJioSTB-Systemless\modules"
STAGE = os.path.join(JHSD, "work", "rom_stage")
ASSETS = os.path.join(JHSD, "work", "custom_assets")

os.makedirs(ASSETS, exist_ok=True)
if os.path.exists(STAGE):
    shutil.rmtree(STAGE)

for sub in [
    "system_add/app",
    "system_add/priv-app",
    "system_add/etc/init",
    "system_add/etc/permissions",
    "system_add/etc/mrsmith_remapper/www/cgi-bin",
    "system_add/etc/mrsmith_apks",
    "system_add/framework/oat/arm",
    "system_add/usr/keylayout",
    "system_add/media",
    "system_add/bin",
    "product_add/app",
    "product_add/priv-app",
    "product_add/overlay",
    "product_add/etc/permissions",
    "product_add/etc/sysconfig",
    "system_ext_add/priv-app/DroidTvSettings/oat/arm",
    "system_ext_add/etc/permissions",
    "system_ext_add/etc/selinux",
    "odm_ext_add/logo_files",
]:
    os.makedirs(os.path.join(STAGE, sub), exist_ok=True)


def write_lf(rel_path, content):
    p = os.path.join(STAGE, rel_path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(content.replace("\r\n", "\n"))


def extract_apk_libs(apk_src, dest_app_dir):
    with zipfile.ZipFile(apk_src, "r") as z:
        arm_libs = [n for n in z.namelist() if n.startswith("lib/armeabi-v7a/") and n.endswith(".so")]
        if not arm_libs:
            arm_libs = [n for n in z.namelist() if n.startswith("lib/armeabi/") and n.endswith(".so")]
        if arm_libs:
            lib_dir = os.path.join(dest_app_dir, "lib", "arm")
            os.makedirs(lib_dir, exist_ok=True)
            for lib in arm_libs:
                with open(os.path.join(lib_dir, os.path.basename(lib)), "wb") as lf:
                    lf.write(z.read(lib))


def place_single_apk(apk_src, dest_app_dir, apk_filename):
    os.makedirs(dest_app_dir, exist_ok=True)
    dst_apk = os.path.join(dest_app_dir, apk_filename)
    shutil.copy2(apk_src, dst_apk)
    extract_apk_libs(apk_src, dest_app_dir)


def make_google_tv_splash(w, h, with_credit=True):
    """Render clean centered Google TV splash + subtle github.com/mrsmith404 credit."""
    img = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)

    # 4-color Google G badge on the left + "Google TV" wordmark
    g_r = int(min(w, h) * 0.145)
    stroke = max(6, int(g_r * 0.36))
    font_b = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", max(24, int(h * 0.135)))
    font_r = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", max(24, int(h * 0.135)))

    w_g = d.textlength("Google", font=font_b)
    w_t = d.textlength(" TV", font=font_r)
    gap = int(g_r * 0.55)
    total_w = 2 * g_r + gap + w_g + w_t
    start_x = int((w - total_w) / 2)
    cy = int(h * 0.48)
    cx = start_x + g_r

    # Colored arcs for 'G' (using PIL pieslice + inner black circle cutout)
    bbox = [cx - g_r, cy - g_r, cx + g_r, cy + g_r]
    d.pieslice(bbox, -40, 45, fill=(66, 133, 244))   # Blue right
    d.pieslice(bbox, 45, 160, fill=(52, 168, 83))   # Green bottom
    d.pieslice(bbox, 160, 215, fill=(251, 188, 5))  # Yellow left
    d.pieslice(bbox, 215, 320, fill=(234, 67, 53))  # Red top
    ir = g_r - stroke
    d.ellipse([cx - ir, cy - ir, cx + ir, cy + ir], fill=(0, 0, 0))
    # Clear right notch above crossbar + draw blue crossbar
    d.rectangle([cx, cy - g_r, cx + g_r + 2, cy], fill=(0, 0, 0))
    d.rectangle([cx, cy - stroke // 2, cx + g_r, cy + stroke // 2], fill=(66, 133, 244))

    tx = start_x + 2 * g_r + gap
    ty = cy - int(h * 0.088)
    d.text((tx, ty), "Google", font=font_b, fill=(255, 255, 255))
    d.text((tx + w_g, ty), " TV", font=font_r, fill=(195, 200, 208))

    if with_credit:
        font_c = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", max(13, int(h * 0.042)))
        txt = "github.com/mrsmith404"
        cw = d.textlength(txt, font=font_c)
        d.text(((w - cw) / 2, int(h * 0.86)), txt, font=font_c, fill=(138, 144, 154))
    return img


def to_rgb565_bmp(im):
    """Convert PIL RGB image to bottom-up 16-bit RGB565 BI_BITFIELDS BMP matching JHSD200 bootup_X3."""
    w, h = im.size
    px = im.load()
    row_bytes = bytearray()
    for y in range(h - 1, -1, -1):
        for x in range(w):
            r, g, b = px[x, y]
            v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
            row_bytes += struct.pack("<H", v)
        while len(row_bytes) % 4 != 0:
            row_bytes.append(0)
    pix_sz = len(row_bytes)
    hdr = struct.pack("<2sIHHI", b"BM", 70 + pix_sz, 0, 0, 70)
    dib = struct.pack("<IiiHHIIIIII", 40, w, h, 1, 16, 3, pix_sz, 2834, 2834, 0, 0)
    masks = struct.pack("<III", 0xF800, 0x07E0, 0x001F)
    return hdr + dib + masks + bytes(row_bytes)


# 1. Generate 488x444 bootup.bmp + 360x360 bootup_X3.bmp + logo_custom.img + copy bootanimation.zip
print("[1] Building JHSD200 488x444 & 360x360 splash + logo_custom.img...")
im_488 = make_google_tv_splash(488, 444, with_credit=True)
im_488.save(os.path.join(ASSETS, "preview_bootup_488x444.png"))
buf_488 = io.BytesIO()
im_488.save(buf_488, format="BMP")
bmp_488 = buf_488.getvalue()
if len(bmp_488) == 650070:
    bmp_488 += b"\x00\x00"
assert len(bmp_488) == 650072, f"unexpected 488x444 len {len(bmp_488)}"
with open(os.path.join(ASSETS, "bootup.bmp"), "wb") as f:
    f.write(bmp_488)

im_360 = make_google_tv_splash(360, 360, with_credit=True)
bmp_x3 = to_rgb565_bmp(im_360)
assert len(bmp_x3) == 259270 or abs(len(bmp_x3) - 259272) <= 16
with open(os.path.join(ASSETS, "bootup_X3.bmp"), "wb") as f:
    f.write(bmp_x3)

shutil.copy2(os.path.join(ASSETS, "bootup.bmp"), os.path.join(STAGE, "odm_ext_add", "logo_files", "bootup.bmp"))
shutil.copy2(os.path.join(ASSETS, "bootup_X3.bmp"), os.path.join(STAGE, "odm_ext_add", "logo_files", "bootup_X3.bmp"))

# Repack JHSD200 logo_custom.img
stock_logo = open(os.path.join(BACKUP_DUMP, "logo.img"), "rb").read()
stored_crc, ver, magic, img_sz, img_cnt = struct.unpack("<II8sII", stock_logo[:24])
assert magic == b"AML_RES!"
bootup_gz = gzip.compress(bmp_488, compresslevel=9)

items = []
off = 64
for i in range(img_cnt):
    entry = stock_logo[off:off+64]
    emagic, comp, sz, eoff, pad, next_off = struct.unpack("<6I", entry[:24])
    name_bytes = entry[32:64]
    name = name_bytes.split(b"\x00", 1)[0].decode("ascii", errors="replace")
    if name == "bootup":
        payload = bootup_gz
    elif name == "bootup_X3":
        payload = bmp_x3
    else:
        payload = stock_logo[eoff:eoff+sz]
    items.append((emagic, comp, name_bytes, payload))
    off += 64

def align16(n):
    return (n + 15) & ~15

data_cursor = 64 + 64 * len(items)
out_buf = bytearray(len(stock_logo))
payload_offsets = []
for _, _, _, pl in items:
    payload_offsets.append(data_cursor)
    out_buf[data_cursor:data_cursor+len(pl)] = pl
    data_cursor = align16(data_cursor + len(pl))

total_img_sz = data_cursor
assert total_img_sz <= len(stock_logo)
hdr_off = 64
for i, (emagic, comp, name_bytes, pl) in enumerate(items):
    next_hdr = (hdr_off + 64) if i + 1 < len(items) else 0
    entry = bytearray(64)
    entry[:24] = struct.pack("<6I", emagic, comp, len(pl), payload_offsets[i], 0, next_hdr)
    entry[32:64] = name_bytes
    out_buf[hdr_off:hdr_off+64] = entry
    hdr_off += 64

out_buf[:64] = stock_logo[:64]
struct.pack_into("<II8sII", out_buf, 0, 0, ver, b"AML_RES!", total_img_sz, len(items))
new_crc = (zlib.crc32(out_buf[4:total_img_sz]) ^ 0xFFFFFFFF) & 0xFFFFFFFF
struct.pack_into("<I", out_buf, 0, new_crc)
with open(os.path.join(ASSETS, "logo_custom.img"), "wb") as f:
    f.write(bytes(out_buf))
print(f"  Built logo_custom.img: total_img_sz={total_img_sz} crc={new_crc:#x}")

shutil.copy2(os.path.join(ASSETS, "bootanimation_gemini.zip"), os.path.join(STAGE, "system_add", "media", "bootanimation.zip"))

# 2b. Unlocked Unknown Sources (patched DroidTvSettings.apk + services.jar + compiled oat + mac_permissions)
PATCH_US_OUT = os.path.join(JHSD, "work", "patch_us", "out")
shutil.copy2(os.path.join(PATCH_US_OUT, "services.jar"), os.path.join(STAGE, "system_add", "framework", "services.jar"))
for ext in ("art", "odex", "vdex"):
    shutil.copy2(os.path.join(PATCH_US_OUT, f"services.{ext}"), os.path.join(STAGE, "system_add", "framework", "oat", "arm", f"services.{ext}"))
shutil.copy2(os.path.join(PATCH_US_OUT, "DroidTvSettings.apk"), os.path.join(STAGE, "system_ext_add", "priv-app", "DroidTvSettings", "DroidTvSettings.apk"))
for ext in ("odex", "vdex"):
    shutil.copy2(os.path.join(PATCH_US_OUT, f"DroidTvSettings.{ext}"), os.path.join(STAGE, "system_ext_add", "priv-app", "DroidTvSettings", "oat", "arm", f"DroidTvSettings.{ext}"))
shutil.copy2(os.path.join(PATCH_US_OUT, "system_ext_mac_permissions.xml"), os.path.join(STAGE, "system_ext_add", "etc", "selinux", "system_ext_mac_permissions.xml"))

# 2. Hosts blocklist
write_lf(
    "system_add/etc/hosts",
    """127.0.0.1       localhost
::1             ip6-localhost
127.0.0.1       acs.jio.ril.com
127.0.0.1       stbacs.jio.ril.com
127.0.0.1       acs.oss.jio.com
127.0.0.1       tr069.jio.com
127.0.0.1       fota.jio.com
127.0.0.1       stbfota.jio.com
127.0.0.1       jiodeviceheartbeat-v4.jio.com
127.0.0.1       jiodeviceheartbeat-v6.jio.com
127.0.0.1       ucast-service.iptv.jio.com
127.0.0.1       devents.magnum.jio.com
127.0.0.1       stg-devents.magnum.jio.com
""",
)

# 3. DevModeToggle removed (native DroidTvSettings handles 7-tap Dev Mode + USB Debugging toggle)

# 4. jio_mic_tts_fix + jio_packageinstaller_fix components (JHSD200 modules!)
shutil.copytree(
    os.path.join(MODULES, "jio_mic_tts_fix", "system", "app", "GoogleTTS"),
    os.path.join(STAGE, "system_add", "app", "GoogleTTS"),
    dirs_exist_ok=True,
)
perm_atv = os.path.join(MODULES, "jio_mic_tts_fix", "system", "etc", "permissions", "privapp-permissions-atvremote.xml")
if os.path.exists(perm_atv):
    shutil.copy2(perm_atv, os.path.join(STAGE, "system_add", "etc", "permissions", "privapp-permissions-atvremote.xml"))
else:
    shutil.copy2(os.path.join(JMSC, "work", "rom_stage", "system_add", "etc", "permissions", "privapp-permissions-atvremote.xml"),
                 os.path.join(STAGE, "system_add", "etc", "permissions", "privapp-permissions-atvremote.xml"))

for kl_dir in [
    os.path.join(MODULES, "jio_mic_tts_fix", "system", "usr", "keylayout"),
    os.path.join(MODULES, "jio_packageinstaller_fix", "system", "usr", "keylayout"),
]:
    if os.path.isdir(kl_dir):
        for fn in os.listdir(kl_dir):
            shutil.copy2(os.path.join(kl_dir, fn), os.path.join(STAGE, "system_add", "usr", "keylayout", fn))

os.makedirs(os.path.join(STAGE, "system_add", "priv-app", "PackageInstaller"), exist_ok=True)
shutil.copy2(
    os.path.join(MODULES, "jio_packageinstaller_fix", "system", "priv-app", "PackageInstaller", "PackageInstaller.apk"),
    os.path.join(STAGE, "system_add", "priv-app", "PackageInstaller", "PackageInstaller.apk"),
)
os.makedirs(os.path.join(STAGE, "system_ext_add", "priv-app", "MicToggleProvider"), exist_ok=True)
shutil.copy2(
    os.path.join(MODULES, "jio_packageinstaller_fix", "system", "system_ext", "priv-app", "MicToggleProvider", "MicToggleProvider.apk"),
    os.path.join(STAGE, "system_ext_add", "priv-app", "MicToggleProvider", "MicToggleProvider.apk"),
)
shutil.copy2(
    os.path.join(MODULES, "jio_mic_tts_fix", "system", "product", "overlay", "AtvRemoteOverlay.apk"),
    os.path.join(STAGE, "product_add", "overlay", "AtvRemoteOverlay.apk"),
)

# 5. DocumentsUI
with zipfile.ZipFile(os.path.join(OPENJIO, "jio_files_documentsui.zip"), "r") as z:
    os.makedirs(os.path.join(STAGE, "system_add", "priv-app", "DocumentsUI"), exist_ok=True)
    with open(os.path.join(STAGE, "system_add", "priv-app", "DocumentsUI", "DocumentsUI.apk"), "wb") as f:
        f.write(z.read("system/priv-app/DocumentsUI/DocumentsUI.apk"))
    with open(os.path.join(STAGE, "system_add", "etc", "permissions", "privapp-permissions-documentsui.xml"), "wb") as f:
        f.write(z.read("system/etc/permissions/privapp-permissions-documentsui.xml"))

# 6. MindTheGapps-11-ATV -> product & system_ext
shutil.copytree(os.path.join(MODULES, "MindTheGapps-11-ATV", "system", "product"), os.path.join(STAGE, "product_add"), dirs_exist_ok=True)
shutil.copytree(os.path.join(MODULES, "MindTheGapps-11-ATV", "system", "system_ext"), os.path.join(STAGE, "system_ext_add"), dirs_exist_ok=True)
for root_dir in [os.path.join(STAGE, "product_add"), os.path.join(STAGE, "system_ext_add")]:
    for dp, _, fs in os.walk(root_dir):
        for f in fs:
            if f.endswith(".apk") and any(seg in dp.split(os.sep) for seg in ("app", "priv-app")):
                extract_apk_libs(os.path.join(dp, f), dp)

# 7. Default Launcher: CleanYourTV (3.7)
place_single_apk(
    os.path.join(KEPT, "com.gathin.tvhome", "base.apk"),
    os.path.join(STAGE, "product_add", "app", "CleanYourTV"),
    "CleanYourTV.apk",
)

# 8. Kept single-file apps baked permanently (including updated JioTV+ 2.7.1 & JioStore 1.7.6.9!)
place_single_apk(os.path.join(KEPT, "com.jio.media.livetv", "base.apk"), os.path.join(STAGE, "system_add", "priv-app", "JioLiveTV"), "JioLiveTV.apk")
place_single_apk(os.path.join(KEPT, "com.jio.store", "base.apk"), os.path.join(STAGE, "system_add", "priv-app", "JioStoreA11"), "JioStoreA11.apk")
place_single_apk(os.path.join(KEPT, "com.jio.media.jiotvplus", "base.apk"), os.path.join(STAGE, "system_add", "app", "JioTVPlus"), "JioTVPlus.apk")
place_single_apk(os.path.join(KEPT, "com.alphainventor.filemanager", "base.apk"), os.path.join(STAGE, "system_add", "app", "FileManagerPlus"), "FileManagerPlus.apk")
place_single_apk(os.path.join(KEPT, "io.github.wingedpanther.openshelf", "base.apk"), os.path.join(STAGE, "system_add", "app", "OpenShelf"), "OpenShelf.apk")

# 9. Kept split APKs + user-app Magisk + updated Katniss (7.55.87) staged for reset-proof first-boot install
for folder, pkg in [
    ("youtube", "com.google.android.youtube.tv"),
    ("gboard", "com.google.android.inputmethod.latin"),
    ("sendfilestotv", "com.yablio.sendfilestotv"),
    ("magisk", "com.topjohnwu.magisk"),
    ("katniss", "com.google.android.katniss"),
]:
    src_apk_dir = os.path.join(KEPT, pkg)
    nested = os.path.join(src_apk_dir, pkg)
    if os.path.isdir(nested):
        src_apk_dir = nested
    dst_apk_dir = os.path.join(STAGE, "system_add", "etc", "mrsmith_apks", folder)
    if os.path.exists(dst_apk_dir):
        shutil.rmtree(dst_apk_dir)
    shutil.copytree(src_apk_dir, dst_apk_dir, dirs_exist_ok=True)

# 9b. CleanYourTV ambient-glass theme assets
theme_src = r"..\cleanyourtv\themes\ambient-glass"
theme_dst = os.path.join(STAGE, "system_add", "etc", "mrsmith_theme")
os.makedirs(os.path.join(theme_dst, "wallpapers"), exist_ok=True)
shutil.copy2(os.path.join(theme_src, "config.json"), os.path.join(theme_dst, "config.json"))
for fn in os.listdir(os.path.join(theme_src, "wallpapers")):
    if fn.endswith((".jpg", ".jpeg", ".png", ".webp", ".txt")):
        shutil.copy2(os.path.join(theme_src, "wallpapers", fn), os.path.join(theme_dst, "wallpapers", fn))

# 10. Remote Remapper baked into /system/etc/mrsmith_remapper (tailored for JHSD200 remote too!)
rem_src = os.path.join(JMSC, "work", "rom_stage", "system_add", "etc", "mrsmith_remapper")
rem_dst = os.path.join(STAGE, "system_add", "etc", "mrsmith_remapper")
shutil.copytree(rem_src, rem_dst, dirs_exist_ok=True)
hk_path = os.path.join(rem_dst, "hotkeys_daemon.sh")
with open(hk_path, "r", encoding="utf-8") as f:
    hk_src = f.read()
hk_src = hk_src.replace(
    'DEV_NAME=$(cat "/sys/class/input/${dev##*/}/device/name" 2>/dev/null || echo "Remote")',
    '_ev=${dev%:}; DEV_NAME=$(cat "/sys/class/input/${_ev##*/}/device/name" 2>/dev/null || echo "Remote")',
)
with open(hk_path, "w", encoding="utf-8", newline="\n") as f:
    f.write(hk_src.replace("\r\n", "\n"))

write_lf(
    "system_add/etc/mrsmith_remapper/default_hotkeys.conf",
    """# JHSD200 JioSTB Remote Hotkeys Default Config
KEY_HOMEPAGE=com.gathin.tvhome/.MainActivity
KEY_HOME=com.gathin.tvhome/.MainActivity
KEY_SEARCH=com.google.android.katniss
KEY_VOICECOMMAND=com.google.android.katniss
KEY_F17=com.google.android.youtube.tv
KEY_F10=com.google.android.youtube.tv
KEY_F13=com.jio.media.jiotvplus
KEY_F6=com.jio.media.jiotvplus
KEY_TV=com.jio.media.livetv
KEY_F5=com.jio.media.jiotvplus
""",
)

# 11. Init RC + Boot Script (Reset-proof ADB, DevMode, Unknown Sources auto-grant+watcher, JioStore auto-install block, Katniss mic, Split APKs)
write_lf(
    "system_add/etc/init/mrsmith_custom.rc",
    """on property:sys.boot_completed=1
    start mrsmith_boot
    start mrsmith_hotkeys
    start mrsmith_httpd

service mrsmith_boot /system/bin/sh /system/bin/mrsmith_boot.sh
    class late_start
    user root
    group root
    disabled
    oneshot
    seclabel u:r:magisk:s0

service mrsmith_hotkeys /system/bin/sh /system/etc/mrsmith_remapper/hotkeys_daemon.sh
    class late_start
    user root
    group root
    disabled
    seclabel u:r:magisk:s0

service mrsmith_httpd /system/etc/mrsmith_remapper/busybox httpd -f -p 8080 -h /system/etc/mrsmith_remapper/www -c /system/etc/mrsmith_remapper/www/httpd.conf
    class late_start
    user root
    group root
    disabled
    seclabel u:r:magisk:s0
""",
)

write_lf(
    "system_add/bin/mrsmith_boot.sh",
    """#!/system/bin/sh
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
    SID=$(pm install-create -r -g -S "$TOT" 2>/dev/null | sed -n 's/.*\\[\\([0-9]*\\)\\].*/\\1/p')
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
    for jc in \
        com.jio.store/.receiver.BootCompletedReceiver \
        com.jio.store/.receiver.AppInstallReceiver \
        com.jio.store/.receiver.AutoUpdateReceiver \
        com.jio.store/.receiver.GlobalReceiver \
        com.jio.store/.receiver.SSOLoginReceiver \
        com.jio.store/.jobsheduler.AppInstallJobService \
        com.jio.store/.jobsheduler.CMDJobService \
        com.jio.store/.jobsheduler.UpdateRequestJobService \
        com.jio.store/.jobsheduler.GameInstallJobService \
        com.jio.store/.jobsheduler.AdsDownloadJobService \
        com.jio.store/.jobsheduler.AdsJobService \
        com.jio.store/.jobsheduler.PromoJobService \
        com.jio.store/.jobsheduler.NotificationJobService \
        com.jio.store/androidx.work.impl.background.systemjob.SystemJobService \
        com.jio.store/androidx.work.impl.background.systemalarm.SystemAlarmService \
        com.jio.store/androidx.work.impl.foreground.SystemForegroundService \
        com.jio.store/androidx.work.impl.background.systemalarm.RescheduleReceiver; do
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

    if dumpsys window windows 2>/dev/null | grep -q "mCurrentFocus=.*com\\.gathin\\.tvhome"; then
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
""",
)


def dir_mb(p):
    return sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(p) for f in fs) / 1048576

for s in ["system_add", "product_add", "system_ext_add", "odm_ext_add"]:
    print(f"{s:16s}: {dir_mb(os.path.join(STAGE, s)):7.2f} MiB")
