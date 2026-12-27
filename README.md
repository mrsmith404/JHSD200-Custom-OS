# JHSD200 Custom Android TV OS (`JHSD200-CustomTV-mrsmith404`)

A **100% reset-proof, debloated, Google TV–styled Custom OS** built and verified for the **Reliance JioFiber Set-Top Box (`JHSD200`)** — featuring an ad-free `CleanYourTV` (`ambient-glass`) launcher, full Google Play Store & Google Assistant remote mic support, Gboard default keyboard, **unlocked native Settings (Unknown Sources per-app toggles + USB Debugging switch directly in Android TV Settings)**, **zero TR-069 / ACS telemetry**, built-in remote button remapper (`:8080`), Magisk root (user app), custom Google TV splash + **Gemini Smart TV** boot animation.

> [!CAUTION]
> **STRICT MODEL COMPATIBILITY — READ FIRST!**
> - **Supported Model ONLY:** JioFiber Set-Top Box **`JHSD200`** (Board/Codename: **`franklin_bluebank`**, SoC: **Amlogic `g12a_u212_2g` / S905X2**, Android 11 **Non-A/B**, `~1.71 GiB` dynamic `super`).
> - **DO NOT FLASH** onto `JMSC200A` (`ohm` — see [JMSC200A-Custom-OS](https://github.com/mrsmith404/JMSC200A-Custom-OS)), `JMSB200A`, `JMC200`, `JHS200`, or any other Jio STB model! Flashing mismatched partitions can brick other models.

![Gemini Smart TV Boot Animation Preview](preview/bootanim_gemini_settled.png)

---

## Easiest 1-Click Start (No Manual File Hunting!)

> **Prerequisites first:** Your `JHSD200` STB must already have ADB enabled ([Housekeeping-PoC](https://github.com/JFC-Group/Housekeeping-PoC)) and an **unlocked bootloader + Magisk root** ([jiostb-rooted](https://github.com/NENGTI/jiostb-rooted)), plus a **USB-A to USB-A Male data cable (without OTG)** plugged into the STB's **USB 2.0 (black)** port.

1. Click **`Code` → `Download ZIP`** on this repo (or `git clone https://github.com/mrsmith404/JHSD200-Custom-OS.git`) and extract the folder.
2. Double-click **`1-Click-Flash.bat`**.
3. The script **automatically** handles everything for you:
   - Downloads Google `platform-tools` (`adb.exe` / `fastboot.exe`) if not installed.
   - Downloads the prebuilt `v1.0.0` ROM images from [Releases](https://github.com/mrsmith404/JHSD200-Custom-OS/releases/tag/v1.0.0), extracts `super_custom.img.zip`, and verifies SHA-256 checksums.
   - Reboots your STB to U-Boot `bootloader`, guides you through the 2-second USB replug if `????????????` appears, and flashes everything in `bootloader` using `-S 64M` sparse chunks (`~2m 40s`).

*(Prefer manual download? Grab `JHSD200-v1.0.0-FlashKit.zip` + the `.img` / `.zip` files from [Releases `v1.0.0`](https://github.com/mrsmith404/JHSD200-Custom-OS/releases/tag/v1.0.0) into one folder, extract `JHSD200-v1.0.0-FlashKit.zip`, and double-click `1-Click-Flash.bat`.)*

---

## Features & Changes Over Stock Jio OS

| Category | Included / Modified |
| :--- | :--- |
| **Build Info** | `ro.build.display.id=JHSD200-CustomTV-mrsmith404`, `ro.build.type=userdebug`, verified Non-A/B `liblp v10.0` `super` packing (`isz=256`, `^has_journal`, preserved SELinux symlink xattrs) |
| **Launcher** | [`CleanYourTV`](https://github.com/Gathin23/cleanyourtv) (`com.gathin.tvhome`) set as default Home with **`ambient-glass`** theme (`config.json` + wallpapers + `captions.txt`) auto-seeded on boot |
| **Unlocked Native Settings (`DroidTvSettings`)** | Removed hijacking `JioSettings` (`com.rjil.jiostbsetting`). Patched `ExternalSources` so **Unknown Sources per-app switches are unlocked & clickable** (no longer greyed out), patched `DevelopmentFragment` so **USB Debugging switch remains visible & toggleable** (`ro.debuggable=0`), v2-signed via `ApkV2Signer.java`, `system_ext_mac_permissions.xml` + `services.jar` (`PackageManagerServiceUtils`) system UID support (`userId=1000`) |
| **Zero TR-069 / ACS Telemetry** | Permanently deleted `tr069native`, `tr069native.rc`, `libtr069client.so`, `libtr069nativeservice.so`, `TR069ClientService`, `JioTR069Client`, `JioSmartStats`; blocked `acs.oss.jio.com`, `ucast-service.iptv.jio.com`, `devents.magnum.jio.com`, `stg-devents.magnum.jio.com`, OTA & heartbeat domains in `/system/etc/hosts` |
| **Kept Jio & Hybrid Tuner Apps** | `JioLiveTV`, `JioTV+`, `JioStore` (manual UI installs working; silent auto-install/ad/boot receivers disabled + `RUN_IN_BACKGROUND: ignore`), `Jio Account (SSO)`, `Jio CATV` (`DVB-C` `MxL248/MxL251` coax tuner support kept intact) |
| **Google TV Stack** | `MindTheGapps-11-ATV` with extracted `lib/arm/*.so` (`AndroidMediaShell`, `Katniss`, `PrebuiltGmsCorePano`, `Tubesky`, `talkback`), Play Store, `GoogleTTS`, `DocumentsUI` |
| **Voice Assistant & Mic** | Updated `Katniss` splits (`15040672`) + `AtvRemoteOverlay` + keylayouts + multi-pass `ensure_assistant` (`ROLE_ASSISTANT` + `voice_interaction_service`) |
| **Default Keyboard** | **Gboard** (`LatinIME`) baked & auto-selected as `default_input_method` on first boot |
| **Essential Tools** | `YouTube TV`, `OpenShelf`, `File Manager+`, `Send Files to TV` |
| **Root (`Magisk`)** | `Magisk v31.1` auto-installed to `/data/app/` as a **user app** on first boot (no *"Abnormal state"* system-app warning) |
| **Remote Remapper** | `hotkeys_daemon.sh` + `busybox httpd` (`http://<STB_IP>:8080` Web UI) running natively as `init` services via `mrsmith_custom.rc` (`KEY_F17`, `KEY_F13`, `KEY_TV`, triple-tap tagger, live remap) |
| **Boot Branding** | `bootup.bmp` (`logo` & `odm_ext`) replaced with clean **Google TV** splash (`github.com/mrsmith404`) + custom **Gemini Smart TV** (`1920x1080@30fps`) `bootanimation.zip`; vendor `bootvideo` silenced |
| **Bloat / Ads Removed** | `JioLauncher`, `JioSettings`, `JioCastDialServer`, `JioSmartStats`, `TVLauncher`, `TVRecommendations`, `Netflix` (stock stub), `AKA`, `Bioscope`, `BTRemoteServer` (fixes third-party BT audio pairing while keeping `iWediaBle`), `HttpUpdate`, `IwediaResetService`, `JioADCServiceA11`, `JioAdsPushService`, `JioAppOptimizer`, `JioBackgroundScheduler`, `JioCommandReceiver`, `JioIMEA11`, `JioMemoryManager`, `JioPodService`, `JioRemoteDiagnostics`, `JioSTBInactivityTimer`, `JioSTBLogService`, `JioScreensaverTV`, `JioStbWidgets`, `JioTalkback`, `JioUniversalSetup`, `JioVoice`, `OtaRcuService`, `PADIA11`, `PVODUpdateService`, `SCIService`, `SimpleSetup`, `TeamViewerAddon`, `TouchClient`, `UpdateService`, etc. |

<details>
<summary>Preview: Custom Google TV Splash & Gemini Smart TV Boot Animation</summary>

| Google TV Static Splash | Gemini Intro | Gemini Settled |
| :---: | :---: | :---: |
| ![Google TV Splash](preview/splash_googletv.png) | ![Gemini Intro](preview/bootanim_gemini_intro.png) | ![Gemini Settled](preview/bootanim_gemini_settled.png) |

</details>

---

## Prerequisites (Must Be Completed in Order!)

Before flashing this Custom OS on a stock **`JHSD200`** STB, you must **first enable ADB**, then **unlock the bootloader & root with Magisk**:

### Step 1 — Enable ADB on Stock Jio STB
Locked stock Jio firmware disables ADB and Developer Options. Use:
- **[JFC-Group/Housekeeping-PoC](https://github.com/JFC-Group/Housekeeping-PoC)** to gain initial ADB shell access on your stock `JHSD200` STB.

### Step 2 — Unlock Bootloader & Install Magisk Root
Once ADB is enabled, you **must** unlock the bootloader (`unlocked: yes`) and patch/flash `boot` with Magisk:
- **[NENGTI/jiostb-rooted](https://github.com/NENGTI/jiostb-rooted)** — follow its instructions for **`JHSD200`** (`franklin_bluebank`) to unlock the bootloader and install Magisk root.
- Verify before proceeding:
  - `adb shell su -c id` returns `uid=0(root)`
  - In bootloader (`adb reboot bootloader`), `fastboot getvar unlocked` reports **`unlocked: yes`**

### Step 3 — Mandatory Full Stock Backup
Always dump your own stock partitions before flashing anything:
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\backup_stock_stb.ps1 -StbIp 192.168.1.XXX
```
This saves `boot.img`, `vbmeta.img`, `dtbo.img`, `recovery.img`, `logo.img`, `odm_ext.img`, `oem.img`, `env.img`, `misc.img`, `super_stock.img`, `lpdump.txt`, and `sha256sums.txt` into `backup_stock\dump\`.

---

## USB Cable, Port & Fastboot Instructions (READ CAREFULLY!)

### 1. Which USB Port & Cable Work?
- **STB Port:** Use the **USB 2.0 (BLACK)** port on `JHSD200` (wired to OTG gadget). Do **NOT** use the blue USB 3.0 port.
- **Cable:** Use a standard **USB-A to USB-A Male data cable (without OTG)** between PC/Laptop and STB **USB 2.0 (black)** port.

### 2. Stay in U-Boot `bootloader` Mode (CRITICAL for JHSD200!)
- **DO NOT** run `fastboot reboot fastboot` (`fastbootd`) on `JHSD200` — unlike `JMSC200A`, entering `fastbootd` kills the USB gadget on `JHSD200` (`Non-A/B`).
- All flashing (`vbmeta`, `logo`, `odm_ext`, `boot`, `super`) runs directly inside **U-Boot `bootloader`** using **`-S 64M`** sparse chunks for `super` (`fastboot -S 64M flash super super_custom.img`, avoiding U-Boot's `data too large` error on `256M` chunks).

### 3. First-Time Windows Fastboot Driver Setup
Generic Windows `WinUsb Device` lacks Android's WinUSB interface GUID. Install the official **Google USB Driver**:
1. Keep STB in `bootloader` via the **USB 2.0 (black)** port.
2. Download **[Google USB Driver (`latest_usb_driver_windows.zip`)](https://developer.android.com/studio/run/win-usb)** (`1-Click-Flash.bat` downloads it automatically into `.\usb_driver\` if needed).
3. **`Win + X`** → **Device Manager** → right-click **`USB download gadget`** / **`Android`** → **Update driver** → **Browse my computer** → **Let me pick from a list** → **Have Disk...** → select **`usb_driver\android_winusb.inf`** → choose **`Android Bootloader Interface`**.

### 4. Troubleshooting: `????????????` Serial or Missing Fastboot
- If `fastboot devices` prints **`????????????    fastboot`**, unplug the USB cable from the **laptop side for 2 seconds** and plug it back in (keep the STB end plugged into USB 2.0). It will immediately register as **`RFLSBJ...    fastboot`**.
- **Recovery / Unbrick Note:** Stock Jio Recovery on `JHSD200` only exposes `Wipe data/factory reset` (with `adbd` disabled on USB), **however**, stock `env` keeps `bootdelay=1` (`115200` baud UART) enabled and Recovery spawns a `uid=0(root)` console over `ttyS0` (`TX/RX/GND` 3.3V), allowing `setprop sys.powerctl reboot,bootloader` if you ever need emergency unbricking.

---

## Option A: 1-Click Flashing

- **Automatic (Recommended):** Extract this repo and double-click **`1-Click-Flash.bat`**.
- **Rollback to Stock Anytime:** With your backup in `backup_stock\dump\`, double-click **`1-Click-Restore.bat`**.

---

## Option B: Local Build Pipeline Overview

> [!NOTE]
> Proprietary APKs, `MindTheGapps`, `OpenJioSTB` modules, and raw `.img` dumps are excluded from git (`>100 MB` limit).

- `scripts/make_gemini_bootanim.py` — renders the `1920x1080@30fps` Gemini Smart TV `bootanimation.zip`.
- `scripts/patch_unknown_sources.py` + `scripts/ApkV2Signer.java` — patches `DroidTvSettings` (`ExternalSources` + `DevelopmentFragment`) and `services.jar` (`PackageManagerServiceUtils`), v2-signs, and builds `system_ext_mac_permissions.xml`. *(Compile `DroidTvSettings.{odex,vdex}` on-device via `dex2oat32` before packing.)*
- `scripts/prepare_assets_and_stage.py` — builds `logo_custom.img` + stages `/system`, `/product`, `/system_ext`, `/odm_ext` additions.
- `scripts/build_images_on_stb.sh` — runs on the rooted STB using `resize2fs -f` + `e2fsck -fy -E unshare_blocks` (preserving `isz=256`, `^has_journal`, and all symlink SELinux xattrs).
- `scripts/lpmake.py` / `scripts/lpunpack.py` — packs/verifies the Non-A/B `liblp v10.0` `super_custom.img` (`amlogic_dynamic_partitions`, 4 metadata slots).

---

## Post-Flash & Factory Reset Notes

1. **First Boot / Factory Reset:** `/system/bin/mrsmith_boot.sh` automatically installs `YouTube TV`, `Gboard`, `Send Files to TV`, `Magisk` (user app), updated `Katniss`, sets `Gboard` default IME, seeds `CleanYourTV` `ambient-glass` wallpapers, configures `ROLE_ASSISTANT`, blocks `JioStore` background receivers, and grants `REQUEST_INSTALL_PACKAGES` for user apps.
2. **Magisk Root After Factory Reset:** Since Factory Reset wipes `/data/adb/magisk.db`, open the **Magisk** app once and tap **OK** on *"Requires additional setup"* (then grant `Shell` in Magisk → Superuser if using `adb shell su`).
3. **Remote Button Remapper Web UI:** Open `http://<STB_IP>:8080` in any browser on your local network.
4. **About the Back Coax Port:** The RF F-connector on `JHSD200` is a **Digital Cable TV (`DVB-C`, MaxLinear `MxL248/MxL251`)** tuner for CATV coax — **not** a Satellite DTH (`DVB-S2`) dish port. Do not connect active 13V/18V DTH LNB power directly to it.

---

## Credits & Disclaimer
- **Author / Maintainer:** [mrsmith404](https://github.com/mrsmith404)
- **Reverse Engineering & Build Automation:** Antigravity
- **ADB Unlock Research:** [JFC-Group/Housekeeping-PoC](https://github.com/JFC-Group/Housekeeping-PoC)
- **Bootloader Unlock & Magisk Root:** [NENGTI/jiostb-rooted](https://github.com/NENGTI/jiostb-rooted)
- **Launcher & Theme:** [Gathin23/cleanyourtv](https://github.com/Gathin23/cleanyourtv) (`ambient-glass`)
- **Other Upstream Projects:** `MindTheGapps`, `topjohnwu/Magisk`
- **Disclaimer:** Provided for educational use and modification of hardware you personally own. Always take a full backup before flashing; you assume all responsibility for modifications to your device.
