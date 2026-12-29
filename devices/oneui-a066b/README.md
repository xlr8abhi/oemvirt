# Samsung One UI (`SM-A066B` / `mt6835`)

Target: **Samsung Galaxy A06 5G (`SM-A066B`, CSC `INS`)** — `A066BXXS9DZK2` (`CP2A.260605.016.A066BXXS9DZK2`), Android 17 (`SDK 37`), MediaTek `mt6835`, **vendor SDK 37**, non-A/B, `user/release-keys`.

**Status:** **Done — booted live to Home, Quick Settings/Notification panel, App Drawer, Lock Screen & upright Settings with zero `"Not charging."` dialog!** Reached `sys.boot_completed=1` (on `-m 6144 -smp 4`, SELinux enforcing `1` at `3.21s`), **`User 0` `RUNNING_UNLOCKED`**, and a clean cold-boot **`[ 85 ]`** battery pill (`level:85, temperature:300, online:1`). Live upright **One UI 17 Home** (`com.sec.android.app.launcher`: `Store`, `Gallery`, `Play Store`, Phone/Messages/Google folder dock, `|||  O  <`), **Quick Settings / Notification panel** (live frosted blur, `Wi-Fi`, `Bluetooth`, sliders, `Smart View`, `Modes`, `DeviceControl`), **Settings** (`com.android.settings/.Settings` + floating `Search` pill), **App Drawer**, and **Lock Screen** all rendered cleanly in native QEMU GTK (`SkiaGL Backend (Ganesh)` over `ANGLE` + SwiftShader + `minigbm` + `hwc3-drm` + `virtio-gpu-pci,blob=on`).

| Native Home (`720x1600`, `300` dpi) | Quick Settings / Notifications (`720x1600`) | Settings (`720x1600`, `300` dpi) | App Drawer (`720x1600`, `300` dpi) |
| :---: | :---: | :---: | :---: |
| ![Samsung One UI 17 Native Borderless Home](oneui_home_720x1600_native_gtk.png) | ![Samsung One UI 17 Quick Settings & Notification Panel](oneui_notifications_720x1600_gtk.png) | ![Samsung One UI 17 Settings 720x1600](oneui_settings_720x1600_gtk.png) | ![Samsung One UI 17 App Drawer 720x1600](oneui_appdrawer_720x1600_gtk.png) |

| Home (`1280x1920`, `480` dpi) | Lock Screen (`1280x1920`, `480` dpi) | Earlier Settings (`1280x1920`, `480` dpi) |
| :---: | :---: | :---: |
| ![Samsung One UI 17 Home](oneui_home_gtk.png) | ![Samsung One UI 17 Lock Screen](oneui_lockscreen_gtk.png) | ![Samsung One UI 17 Settings](oneui_settings_gtk.png) |

*Top row: true native hardware `virtio-gpu` scanout (`activeMode={id=20, hwcId=22, resolution=720x1600, vsyncRate=59.99 Hz}`, `Physical density: 300`, `20:9`, zero `wm size` override, zero black borders), clean `[ 85 ]` battery pill & zero `"Not charging."` dialog on cold boot without any `dumpsys battery set` override. Note: `com.sec.android.app.clockpackage` is not preinstalled on this stock build (only `clockpack`/`dynamiclock`), so the 4th portrait capture shows the App Drawer.*

### Earlier Boot Milestones

| Stock Wallpaper & System Dialog | System Dialog (Black Background) | Animated One UI Spinner (`SecSetupWizard`) |
| :---: | :---: | :---: |
| ![Samsung One UI 17 Wallpaper & Dialog](oneui_wallpaper_dialog_gtk.png) | ![Samsung One UI 17 Not Charging Dialog](oneui_not_charging_dialog_gtk.png) | ![Samsung One UI 17 Loading Spinner](oneui_spinner_gtk.png) |

*Live native QEMU GTK window — Cuttlefish `6.18.32` + `virtio-gpu` (`blob=on`, `udmabuf`) + `minigbm` + `hwc3-drm` + SwiftShader (`SkiaGL`/ANGLE), `1280x1920` override (`480` dpi) on `640x480` physical display.*

## Key Details

| Item | Value |
| --- | --- |
| Partitioning | Non-A/B (no `_a`/`_b`, no `slotselect`), separate `odm`, `prism` + `optics`, `p16: frp` added |
| Stock kernel | `6.18.21-android17-5-p616b66b-abogkiA066BXXS9DZK2-4k` (booted Cuttlefish `6.18.32`) |
| Vendor SDK | SDK 37 |
| `vold` | Stripped (`0x9a2b4`, `0x9a584`, `0x9a9e8` → `movz w0, #1` via `.eh_frame`) |
| `precompiled_sepolicy` | `/odm/etc/selinux/` (`execmem` 3-for-3 unmodified; `system_ext` sha256 updated to load directly) |
| Graphics | `SkiaGL` over ANGLE + SwiftShader Vulkan (`vulkan.mali.so` → `vulkan.pastel.so`) |
| KeyMint / Gatekeeper | Cuttlefish `keymint-nonsecure` (4 AIDL services) + `gatekeeper-nonsecure` (`ISharedSecret/gatekeeper` + 14 `gk_libs/`) |
| Local boot dir | `/home/xlr8abhi/github/mtkclient/devices/A066B/qemu_boot/` (untracked) |
| Launcher | `run_samsung_gui.sh` (ADB port `5557`) |

## Walls Hit & Fixes

| # | Blocker | Fix |
| :---: | --- | --- |
| 1 | `odm_etc_selinux.img` (`vdh`) root dir labeled `sepolicy_file` (`avc: denied { search }` for `init`, `vendor_init`, `ueventd`, `servicemanager`, `vold`) | Relabeled `/` to `u:object_r:vendor_configs_file:s0` and restored canonical `plat_file_contexts` labels on all files inside `odm_etc_selinux.img`. |
| 2 | `init` recompiled SELinux policy from CIL (`precompiled_sepolicy.system_ext_sepolicy_and_mapping.sha256` differed from `system_ext.img`), dropping `execmem` patch | Updated `precompiled_sepolicy.system_ext_sepolicy_and_mapping.sha256` to match `system_ext.img` (`3b1b1881…`). Policy loaded directly at `4.06s` (`enforcing=1`, 11.6s faster). |
| 3 | `mount_all --early`/`--late` timed out 20s each on missing `{protect1,protect2,nvdata,nvcfg,sec_efs}` (126s wasted) and `insmod_touch_sh` probed incompatible MTK `.ko`s (122s wasted) | Commented out `mount_all --early`, `mount_all --late`, `sec_efs` wait/mount, and `mcf_ota` mount in `hw/init.mt6835.rc`; disabled `init.touch.rc` and `init.wmt_drv.rc`. |
| 4 | `minigbm-alloc` started in `class hal` (after `hwc3-drm` in `early_hal`), and lacked `/vendor/lib64/hw/{mg4util.so,d}` + `/vendor/lib64/hw/libcp2.so` | Moved `minigbm-alloc` to `class early_hal animation` with `interface aidl …IAllocator/default`; installed `mg4util.so`, `d` (`libdmabufheap.so`), and `libcp2.so` (`same_process_hal_file`). |
| 5 | `init` hung in `on post-fs-data` waiting on `vendor.all.modules.ready=1` (`modprobe` stuck in `D` state) | Located with `QEMU_TRACE` kmsg markers + early `start console`; commented out `wait_for_prop vendor.all.modules.ready 1` in `hw/init.mt6835.rc`. |
| 6 | Samsung `android.hardware.gatekeeper-service` aborted (`Unable to open GateKeeper HAL`) | Installed Cuttlefish `gatekeeper-nonsecure` + 14 `gk_libs/` into `vnd_lib64_hw.img`, updated `android.hardware.gatekeeper-service.rc`, and added `android.hardware.security.sharedsecret-gatekeeper.xml` to `vnd_vintf.img` (`vendor_service_contexts` already had `ISharedSecret/gatekeeper`). |
| 7 | `surfaceflinger` denied reading `minigbm_libs/common_v7.so` (`vendor_hal_file`) | Relabeled `/minigbm_libs`, all 21 `.so`s inside it, `/mt6835/mapper.minigbm.so`, and `/mt6835/vulkan.mali.so` to `u:object_r:same_process_hal_file:s0`. |
| 8 | `zygote64` aborted on fork: `Not allowlisted (67): /dev/binderfs/binder` after `gpu` service lookup during GL preload | Added `setprop ro.zygote.disable_gl_preload true` to `hw/init.rc` `on early-init`. `system_server` booted immediately afterwards. |
| 9 | `class main` / `late_start` never ran (`on nonencrypted` didn't fire without `mount_all`), leaving `installd` stopped; disabled HAL manifests (`lights-sec.xml`, `tlc.kg`, biometrics, weaver, radio) kept `servicemanager` retrying | Added `class_start main` and `class_start late_start` right after `class_start core` in `hw/init.rc`; disabled `init.vtservice_aidl.rc`; removed `lights-sec.xml`, 8 Samsung security/Knox manifests, and 10 biometric/weaver/radio manifests from `vnd_vintf.img`. |
| 10 | `system_server` crashed on missing `/data/system_de/0` (`accounts_de.db` `ENOENT`) and `PersistentDataBlockService init timeout` (`ro.frp.pst=/dev/block/by-name/frp` missing from GPT) | Created `/system_de/0`, `/system_ce/0`, `/misc_de/0`, `/misc_ce/0` (`system_data_file`), `/vendor_de/0`, `/vendor_ce/0` (`vendor_data_file`) in `userdata_plain.img`; added `p16: frp` (`LBA 23285760-23287807`, 1.0 MiB zeroed) in-place in `full_disk.img` GPT with updated primary/backup CRCs. |
| 11 | Replacing `vendor.samsung.hardware.health-service` (v5) with generic AOSP `android.hardware.health-service.example` (AIDL v2) caused `system_server` crash loop (`NullPointerException` on `vendor.samsung.hardware.health.ISehHealth$Stub$Proxy.registerCallback`) | Reverted `vendor.samsung.hardware.health-service.rc` and `vendor.samsung.hardware.health-service.xml` (v5) back to stock. Samsung's `BatteryService` casts `IHealth/default` directly to `ISehHealth`, so runtime `dumpsys battery set` overrides must be used instead of swapping the HAL binary. |
| 12 | Persistent `"Not charging."` `KEYGUARD_DIALOG` (`com.android.systemui`, type `2009`), SetupWizard `screen_off_timeout=121000`, `com.samsung.android.setupindiaservicestnc` (`INS` CSC), and stale `NotificationShade` (`showing=true`) holding focus over `Settings`/`Home` | Switched `dumpsys battery set` from `ac 1` (which triggered the incompatible-charger warning) to **`ac 0` / `status 3` (`level 85`, `present 1`, `temp 300`)**; disabled `com.google.android.setupwizard`, `com.sec.android.app.SecSetupWizard`, and `com.samsung.android.setupindiaservicestnc`; ran `locksettings set-disabled true` and `settings put system screen_off_timeout 2147483647`; tapped `OK` at measured `(640, 1622)` (with `NavigationBar0` on `1280x1920`); restarted `SystemUI` via `am crash com.android.systemui` (`uid=2000` allowed) to clear the stale `NotificationShade`. Revealed live **Settings** and **One UI Home**. |
| 13 | QEMU `11.0.3` dropped `1080x2400` from EDID modes (`hwc3-drm` fell back to `640x480` `id=0` with no preferred timing), causing wide `1280x1920` letterboxing inside a `4:3` GTK window | Switched `virtio-gpu-pci` to **`xres=720,yres=1600,edid=on,blob=on,hostmem=256M`** (+ `video=Virtual-1:720x1600@60`), exposing **`720x1600` (`id=21`, `sfModeId=20`, `59.99 Hz`)** as a real hardware mode, then set `resolution-width=720`, `resolution-height=1600`, `refresh-rate=59.986538`, and `stable-display-width/height=720x1600` directly in `/data/system/display-manager-state.xml` (ABX, `1000:1000`, `0600`, `system_data_file`) and deleted stale `display_settings.xml`. Verified **`Physical size: 720x1600`**, **`Physical density: 300`**, **`activeMode={id=20, hwcId=22, resolution=720x1600, vsyncRate=59.99 Hz}`** — zero `wm size` override, zero `hwc3-drm` binary patch. |
| 14 | `"Not charging."` `KEYGUARD_DIALOG` kept reappearing on every boot and `SystemUI` restart (`incompatible_charger_warning_disabled=1` in `classes3.dex` did **not** suppress Samsung's `IncompatibleChargerDialog`, and `dumpsys battery set` did not survive restarts) | Disassembling `SystemUI.apk` **`classes2.dex`** (`BatteryStateRepository.updateState` @ `0x6aca30`, `0x013a: if-nez v8` + `ChargerCompatibilityController$start$1$2` @ `0x6b7d80`) revealed `isIncompatibleCharger = (intent.getIntExtra("online", 1) == 0)`. Stock `vendor.samsung.hardware.health-service` left `SehHealthInfo::batteryOnline` (`[x9, #0x15c]`, initialized to `-1` at `0x27d4c`) unset when `BatteryOnlinePath` was empty (`0x20a1c`), and `ro.boot.fake_battery=1` (`0x9318`) defaulted to `(42, 424)`. Patched stock `vendor.samsung.hardware.health-service` in-place (keeping `ISehHealth` v5 intact): `0x20a1c..0x20a2c` unconditionally writes `1` (`BATTERY_ONLINE_NONE`) to `[x9, #0x15c]`, `0x27d4c` changes `-1` → `1`, and `0x9318` sets `(85, 300)` (`85%`, `30.0°C`). Installed into `vnd_lib64_hw.img` (`0755`, `0:2000`, `u:object_r:hal_health_default_exec:s0`) and updated `vendor.samsung.hardware.health-service.rc`. Verified on cold boot **and** after a `system_server` soft-restart: `ACTION_BATTERY_CHANGED` broadcasts **`level:85, temperature:300, online:1`**, crisp **`[ 85 ]`** battery pill, and **zero `"Not charging."` dialog**. |

## Host Stability Tuning

- On a `15 GiB` RAM / `12`-thread laptop, `-m 8192 -smp 8 -tb-size=1024` (plus a full `logcat -d` dump over serial during APK readahead) triggered a hard host freeze.
- Switching to **`-m 6144 -smp 4 -tb-size=512`** (with a `16 GiB` `/swapfile` safety net and `udmabuf` `list_limit=16384` re-applied after reboot) left `~6.3–12 GiB` RAM available (`0 B` swap used) and ran **faster**: SELinux `enforcing=1` at **`3.28s`** (vs `4.06s`), `apexservice` at **`22s`** (vs `~29s`), and **`sys.boot_completed=1` at `267.40s`** (vs `297.95s` on 8 vCPU).

## Remaining Polish (Optional)

- Remove unused `/health-example` & `/health_libs/` from `vnd_lib64_hw.img` (left over from Wall #11).
- Silence residual `android.hardware.radio.data.IRadioData/slot1` and `vendor.samsung.hardware.radio.channel.ISehRadioChannel/imsd` lookup retries (from `com.android.phone` / `imsd`, which spam `init`/`servicemanager` every ~1s after `RUNNING_UNLOCKED` and contribute to occasional `SystemUI` ANRs under TCG).
- Revert temporary `QEMU_TRACE` markers in `hw/init.rc` and remove `/tmp/run_samsung_log.sh` scratch launcher.
