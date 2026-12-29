# Samsung One UI (`SM-A066B` / `mt6835`)

Target: **Samsung Galaxy A06 5G (`SM-A066B`, CSC `INS`)** — `A066BXXS9DZK2` (`CP2A.260605.016.A066BXXS9DZK2`), Android 17 (`SDK 37`), MediaTek `mt6835`, **vendor SDK 37**, non-A/B, `user/release-keys`.

**Status:** **Booted (`sys.boot_completed=1`, SELinux `Enforcing`)!** Reached `sys.boot_completed=1` at `297.95s` with **SELinux enforcing (`1`)**, live **Samsung One UI 17** stock wallpaper, rounded system dialog (`Not charging.` / `OK`), and One UI navigation chevron rendered live in native QEMU GTK (`SkiaGL Backend (Ganesh)` over `ANGLE` + SwiftShader + `minigbm` + `hwc3-drm` + `virtio-gpu-pci,blob=on`). `com.android.systemui`, `com.sec.android.app.launcher`, `com.android.settings`, `com.sec.android.app.SecSetupWizard`, and `com.google.android.setupwizard` all launched cleanly.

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

## Remaining Polish (Optional)

- Capture **One UI Home** (`com.sec.android.app.launcher`) and **Settings** (`com.android.settings/.Settings`) after dismissing the `"Not charging."` dialog (screen timeout blanked to `Display output is not active.` during the final capture).
- Silence residual `android.hardware.radio.data.IRadioData/slot1` and `vendor.samsung.hardware.radio.channel.ISehRadioChannel/imsd` lookup retries (from `com.android.phone` / `imsd`) by disabling `init.ril*.rc` / `imsd.rc` or stubbing them if desired.
- Revert temporary `QEMU_TRACE` markers in `hw/init.rc` and remove `/tmp/run_samsung_log.sh` scratch launcher once Home/Settings screenshots are captured.
