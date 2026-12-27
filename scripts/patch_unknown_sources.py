"""Patch DroidTvSettings.apk (unlock Unknown Sources toggles) + services.jar (allow system-app sig)."""
import os
import shutil
import subprocess
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JMSC_INSPECT = r"..\JMSC200A-Custom-OS\work\jhsd200_inspect"
JAVA = r"..\JMSC200A-Custom-OS\work\jdk\jdk-17.0.21.1+2\bin\java.exe"
KEYTOOL = r"..\JMSC200A-Custom-OS\work\jdk\jdk-17.0.21.1+2\bin\keytool.exe"
JARSIGNER = r"..\JMSC200A-Custom-OS\work\jdk\jdk-17.0.21.1+2\bin\jarsigner.exe"
ZIPALIGN = r"AndroidSdk\build-tools\34.0.0\zipalign.exe"
APKSIGNER_JAR = r"AndroidSdk\build-tools\34.0.0\lib\apksigner.jar"
SMALI_JAR = os.path.join(ROOT, "work", "tools", "smali-2.5.2.jar")

WORK = os.path.join(ROOT, "work", "patch_us")
OUT = os.path.join(WORK, "out")
os.makedirs(OUT, exist_ok=True)

# 1. Patch ExternalSources.smali
es_path = os.path.join(WORK, "dts_smali", "com", "android", "tv", "settings", "device", "apps", "specialaccess", "ExternalSources.smali")
with open(es_path, "r", encoding="utf-8") as f:
    es_txt = f.read()

old_block = """    invoke-virtual {p1, p0}, Landroidx/preference/Preference;->setSummary(Ljava/lang/CharSequence;)V

    const/4 p0, 0x0

    .line 92
    invoke-virtual {p1, p0}, Landroidx/preference/Preference;->setEnabled(Z)V"""
new_block = """    invoke-virtual {p1, p0}, Landroidx/preference/Preference;->setSummary(Ljava/lang/CharSequence;)V

    const/4 p0, 0x1

    .line 92
    invoke-virtual {p1, p0}, Landroidx/preference/Preference;->setEnabled(Z)V"""
if old_block in es_txt:
    es_txt = es_txt.replace(old_block, new_block, 1)
    with open(es_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(es_txt)
    print("Patched ExternalSources.smali cleanly.")
elif new_block in es_txt:
    print("ExternalSources.smali already patched.")
else:
    raise RuntimeError("Target block not found in ExternalSources.smali")

# 1b. Patch DevelopmentFragment.smali (keep USB debugging switch visible even when ro.debuggable=0)
dev_path = os.path.join(WORK, "dts_smali", "com", "android", "tv", "settings", "system", "development", "DevelopmentFragment.smali")
with open(dev_path, "r", encoding="utf-8") as f:
    dev_txt = f.read()

old_adb = """    const-string v2, "0"

    .line 327
    invoke-virtual {v2, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v1

    if-eqz v1, :cond_72

    .line 328
    iget-object v1, p0, Lcom/android/tv/settings/system/development/DevelopmentFragment;->mEnableAdb:Landroidx/preference/SwitchPreference;

    invoke-virtual {p2, v1}, Landroidx/preference/PreferenceGroup;->removePreference(Landroidx/preference/Preference;)Z"""
new_adb = """    const-string v2, "0"

    .line 327
    invoke-virtual {v2, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v1

    goto :cond_72

    .line 328
    iget-object v1, p0, Lcom/android/tv/settings/system/development/DevelopmentFragment;->mEnableAdb:Landroidx/preference/SwitchPreference;

    invoke-virtual {p2, v1}, Landroidx/preference/PreferenceGroup;->removePreference(Landroidx/preference/Preference;)Z"""
if old_adb in dev_txt:
    dev_txt = dev_txt.replace(old_adb, new_adb, 1)
    with open(dev_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(dev_txt)
    print("Patched DevelopmentFragment.smali cleanly.")
elif new_adb in dev_txt:
    print("DevelopmentFragment.smali already patched.")
else:
    raise RuntimeError("Target block not found in DevelopmentFragment.smali")

# 2. Patch PackageManagerServiceUtils.smali
pmsu_path = os.path.join(WORK, "svc_smali", "com", "android", "server", "pm", "PackageManagerServiceUtils.smali")
with open(pmsu_path, "r", encoding="utf-8") as f:
    pmsu_txt = f.read()

old_vs = """    .line 611
    iget-object v0, p0, Lcom/android/server/pm/PackageSetting;->name:Ljava/lang/String;

    .line 612
    nop"""
new_vs = """    .line 611
    iget-object v0, p0, Lcom/android/server/pm/PackageSetting;->name:Ljava/lang/String;

    const-string v1, "com.android.tv.settings"

    invoke-virtual {v0, v1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z

    move-result v1

    if-eqz v1, :cond_mrsmith_sig_chk

    invoke-virtual {p0}, Lcom/android/server/pm/PackageSetting;->isSystem()Z

    move-result v1

    if-eqz v1, :cond_mrsmith_sig_chk

    const/4 v1, 0x0

    return v1

    :cond_mrsmith_sig_chk
    .line 612
    nop"""
if old_vs in pmsu_txt:
    pmsu_txt = pmsu_txt.replace(old_vs, new_vs, 1)
    with open(pmsu_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(pmsu_txt)
    print("Patched PackageManagerServiceUtils.smali cleanly.")
elif ":cond_mrsmith_sig_chk" in pmsu_txt:
    print("PackageManagerServiceUtils.smali already patched.")
else:
    raise RuntimeError("Target block not found in PackageManagerServiceUtils.smali")

# 3. Assemble patched DEX files (or reuse existing if unchanged)
dts_dex_out = os.path.join(OUT, "dts_classes.dex")
svc_dex_out = os.path.join(OUT, "svc_classes.dex")
subprocess.run([JAVA, "-jar", SMALI_JAR, "a", os.path.join(WORK, "dts_smali"), "--api", "30", "-o", dts_dex_out], check=True)
subprocess.run([JAVA, "-jar", SMALI_JAR, "a", os.path.join(WORK, "svc_smali"), "--api", "30", "-o", svc_dex_out], check=True)


def python_zipalign(src_zip, dst_zip, align=4):
    """Pure-Python zipalign: aligns every ZIP_STORED entry data payload to 4-byte boundary."""
    with zipfile.ZipFile(src_zip, "r") as zin, zipfile.ZipFile(dst_zip, "w") as zout:
        pos = 0
        for item in zin.infolist():
            data = zin.read(item.filename)
            zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
            zi.compress_type = item.compress_type
            zi.external_attr = item.external_attr
            extra = item.extra or b""
            if item.compress_type == zipfile.ZIP_STORED:
                # Local file header = 30 bytes + len(filename) + len(extra)
                fn_b = item.filename.encode("utf-8")
                data_start = pos + 30 + len(fn_b) + len(extra)
                pad = (align - (data_start % align)) % align
                if pad:
                    extra = extra + (b"\x00" * pad)
            zi.extra = extra
            zout.writestr(zi, data)
            # Advance position tracking by written local header + compressed payload size
            info_written = zout.infolist()[-1]
            pos = info_written.header_offset + 30 + len(info_written.filename.encode("utf-8")) + len(info_written.extra) + info_written.compress_size


# 4. Repack DroidTvSettings.apk + align + sign (or reuse signed APK if Android SDK apksigner was removed)
src_dts = os.path.join(JMSC_INSPECT, "DroidTvSettings.apk")
unaligned_dts = os.path.join(OUT, "DroidTvSettings_unaligned.apk")
aligned_dts = os.path.join(OUT, "DroidTvSettings_aligned.apk")
signed_dts = os.path.join(OUT, "DroidTvSettings.apk")

with zipfile.ZipFile(src_dts, "r") as zin, zipfile.ZipFile(unaligned_dts, "w") as zout:
    for item in zin.infolist():
        if item.filename.startswith("META-INF/"):
            continue
        data = open(dts_dex_out, "rb").read() if item.filename == "classes.dex" else zin.read(item.filename)
        zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
        zi.compress_type = item.compress_type
        zout.writestr(zi, data)

ks = os.path.join(ROOT, "work", "tools", "mrsmith_dts.jks")
if not os.path.exists(ks):
    subprocess.run([
        KEYTOOL, "-genkeypair", "-v",
        "-keystore", ks, "-storepass", "mrsmith404", "-keypass", "mrsmith404",
        "-alias", "dts", "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
        "-dname", "CN=mrsmith404, OU=CustomTV, O=mrsmith404, C=IN",
    ], check=True)

if os.path.exists(APKSIGNER_JAR):
    python_zipalign(unaligned_dts, aligned_dts, 4)
    subprocess.run([
        JAVA, "-jar", APKSIGNER_JAR, "sign",
        "--ks", ks, "--ks-pass", "pass:mrsmith404", "--ks-key-alias", "dts", "--key-pass", "pass:mrsmith404",
        "--v1-signing-enabled", "true", "--v2-signing-enabled", "true", "--v3-signing-enabled", "false",
        "--out", signed_dts, aligned_dts,
    ], check=True)
    subprocess.run([JAVA, "-jar", APKSIGNER_JAR, "verify", "--verbose", signed_dts], check=True)
else:
    # v1 sign via jarsigner -> zipalign 4-byte -> v2 sign via ApkV2Signer
    v1_dts = os.path.join(OUT, "DroidTvSettings_v1.apk")
    shutil.copy2(unaligned_dts, v1_dts)
    subprocess.run([
        JARSIGNER, "-keystore", ks, "-storepass", "mrsmith404", "-keypass", "mrsmith404",
        "-sigalg", "SHA256withRSA", "-digestalg", "SHA-256", v1_dts, "dts",
    ], check=True)
    python_zipalign(v1_dts, aligned_dts, 4)
    scripts_dir = os.path.join(ROOT, "scripts")
    subprocess.run([
        JAVA, "-cp", scripts_dir, "ApkV2Signer",
        aligned_dts, signed_dts, ks, "mrsmith404", "dts",
    ], check=True)

# 4b. Export hex X.509 DER cert and generate system_ext_mac_permissions.xml
ks = os.path.join(ROOT, "work", "tools", "mrsmith_dts.jks")
cert_der = subprocess.check_output([
    KEYTOOL, "-exportcert", "-keystore", ks, "-storepass", "mrsmith404", "-alias", "dts"
])
cert_hex = cert_der.hex()
mac_xml = (
    '<?xml version="1.0" encoding="iso-8859-1"?>'
    '<!-- AUTOGENERATED FILE DO NOT MODIFY -->'
    f'<policy><signer signature="{cert_hex}">'
    '<package name="com.android.tv.settings"><seinfo value="platform"/></package>'
    '</signer></policy>'
)
mac_out = os.path.join(OUT, "system_ext_mac_permissions.xml")
with open(mac_out, "w", encoding="iso-8859-1", newline="\n") as f:
    f.write(mac_xml)
print("Generated system_ext_mac_permissions.xml:", mac_out, "cert_len=", len(cert_hex))

# 5. Repack services.jar preserving exact compression + zipalign 4-byte boundary for uncompressed DEX mmap
src_svc = os.path.join(JMSC_INSPECT, "services.jar")
unaligned_svc = os.path.join(OUT, "services_unaligned.jar")
out_svc = os.path.join(OUT, "services.jar")
with zipfile.ZipFile(src_svc, "r") as zin, zipfile.ZipFile(unaligned_svc, "w") as zout:
    for item in zin.infolist():
        data = open(svc_dex_out, "rb").read() if item.filename == "classes.dex" else zin.read(item.filename)
        zi = zipfile.ZipInfo(item.filename, date_time=item.date_time)
        zi.compress_type = item.compress_type
        zout.writestr(zi, data)
python_zipalign(unaligned_svc, out_svc, 4)

print("SUCCESS:", signed_dts, os.path.getsize(signed_dts))
print("SUCCESS:", out_svc, os.path.getsize(out_svc))
