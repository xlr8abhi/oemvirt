# Xiaomi HyperOS 4.0 (`lapis` / `mt6878`)

Target: **REDMI Note 15 Pro 5G (`lapis`) Global Fastboot ROM** — `OS4.0.12.0.XPPMIXM`, Android 17 (`SDK 37`, `CP2A.260605.016`), MediaTek `mt6878`, `user/release-keys`.

**Status:** **Complete — booted live to Home Launcher & upright Settings!** Reached `sys.boot_completed=1`, `dev.bootcomplete=1`, upright **`Xiaomi HyperOS` welcome screen**, stock **HyperOS 4.0 wallpaper**, live **`com.miui.home` Launcher** (`10:32`, `42%`, gesture bar, page dots), and upright **`Settings`** in the native QEMU GTK window with **SELinux enforcing (`1`)**.

| Upright Home (`520` dpi) | Upright Lock Screen | Portrait Settings (`520` dpi) |
| :---: | :---: | :---: |
| ![HyperOS 4.0 Portrait Home](hyperos4_home_portrait_gtk.png) | ![HyperOS 4.0 Lock Screen](hyperos4_lockscreen_gtk.png) | ![HyperOS 4.0 Portrait Settings](hyperos4_settings_portrait_gtk.png) |

| Settings (Close-Up) | Home Clock & Status Bar | Stock Wallpaper |
| :---: | :---: | :---: |
| ![HyperOS 4.0 Settings](hyperos4_settings_gtk.png) | ![HyperOS 4.0 Home Clock](hyperos4_home_clock_gtk.png) | ![HyperOS 4.0 Wallpaper](hyperos4_wallpaper_gtk.png) |

*Live native QEMU GTK window — `6.18.32` + `virtio-gpu` (`blob=on`, `udmabuf`) + `minigbm` + `hwc3-drm` + SwiftShader (`SkiaGL`/ANGLE), `qemu_keepalive` wakelock (`0` PM suspends over `>20 min` uptime), `1280x1920` (clamped `4×` on `640x480` physical) at stock `520` dpi.*

## Key Details

| Item | Value |
| --- | --- |
| Partitioning | A/B (`_a`), no separate `odm_a` (`/odm` inside `vendor_a`), `mi_ext_a` + `mi_product_a` |
| Stock kernel | `6.1.157-android14-11` (booted Cuttlefish `6.18.32`) |
| Vendor SDK | SDK 34 |
| `vold` | Unstripped (`0xb281c`, `0xb29cc`, `0xb2c14` → `movz w0, #1`) |
| `precompiled_sepolicy` | `/vendor/etc/selinux/` (`execmem` 3-for-3 unmodified) |
| Graphics | `SkiaGL` over ANGLE + SwiftShader Vulkan 1.3.0 (`VulkanInterface::init` bails on missing sync fd external semaphore `0x10`) |
| Local boot dir | `/home/xlr8abhi/github/mtkclient/devices/XPPMIXM/qemu_boot/` (untracked) |
| Launcher | `run_hyperos_gui.sh` (ADB port `5556`) |

## Walls Hit & Fixes

| # | Blocker | Fix |
| :---: | --- | --- |
| 1 | `vdc` `ENOENT` (reboot to recovery at `28s`) | Replaced `/system/bin/vdc` with a 132-byte static AArch64 ELF stub (`mov x0, #0; mov x8, #93; svc #0`). |
| 2 | `init.rc` non-`None` `encryption=` tags | Replaced all non-`None` `encryption=` tags with `encryption=None`. |
| 3 | `system_ext` init encryption tags (`/data/dumpsys`) | Built `sx_etc_init.img` (`4M`, 48 lines patched across 9 `.rc` files) mounted on `vdi`. |
| 4 | Dynamic `mkdir ${ro.miui.pm.install.speedinstall}` | Appended `encryption=None` in `init.rc`. |
| 5 | `hwc3-drm` missing `/data/*.so` display libs | Copied all 4 libs (`hwc_atom_reporter_0000.so`, `android.hardware.graphics.alloc_v3_0.so`, `minigbm_gr00.so`, `minigbm_gr4_utils00.so`, `same_process_hal_file`) into `userdata_plain.img`. |
| 6 | SELinux denies `find` on `mapper/minigbm` (`default_android_service`) | Added `mapper/minigbm u:object_r:hal_graphics_mapper_service:s0` to `vendor_service_contexts` in `vnd_etc_selinux.img` (exact Cuttlefish entry; no `servicemanager` patch needed). Removed unused `libsurfaceflinger_patched.so`. Verified `0` `Gralloc5`/`minigbm-alloc` `-22` errors. |
| 7 | Crash-looping / busy-looping vendor daemons slowing `PackageManager` | Disabled `aee_aedv64_v2.rc`, `hypsys_vendor.rc`, `init.cccimdinit.rc`, `init.cccirpcd.rc`, `init.thermal_core.rc`, and `vendor.mediatek.hardware.mmlpq@V1-service.rc` (zero-sleep `/dev/mml_pq` retry loop). **Keep `thermal-mediatek.rc` enabled** — `system_server` waits on `android.hardware.thermal.IThermal/default`. |
| 8 | `system_server` ↔ `gatekeeperd` deadlock (`IGateKeeperService` / `IGatekeeper/default`) | Installed Cuttlefish `android.hardware.gatekeeper-service.nonsecure` + 14 `gk_libs/` into `vnd_lib64_hw.img`, re-enabled `android.hardware.gatekeeper-service.mitee.rc`, and added `ISharedSecret/gatekeeper` to both `vendor_service_contexts` (`hal_gatekeeper_service`) and `vnd_vintf.img` (`android.hardware.security.sharedsecret-gatekeeper.xml`). |
| 9 | MediaTek `SFWatchDog` (`[SW-WD]`) deadlocking `SurfaceFlinger` via `libunwindstack` RTT dump on `>800ms` TCG frames | Set `vendor.debug.sf.wdthreshold=999999`, `vendor.debug.sf.wdtimer=999999`, `persist.sys.sf.hwblur.enable=0`, `vendor.debug.sf.cpupolicy.sfboost.blur=0`, `persist.sys.sf.disable_blurs=1`, `ro.surface_flinger.supports_background_blur=0`, and `debug.sf.latch_unsignaled=1` in `hw/init.rc`. Confirmed `0` `[SW-WD]` and `0` `libunwindstack` hits. |
| 10 | `SurfaceFlinger::bootFinished()` stalled inside `Cache::primeShaderCache()` → SwiftShader LLVM JIT (`irCompileLayer::emit`) | Added `service.sf.prime_shader_cache=0` and `ro.surface_flinger.prime_shader_cache.ultrahdr=0` to `hw/init.rc`. Unblocked `bootFinished()`, `sys.boot_completed=1`, `dev.bootcomplete=1`, and live **`Xiaomi HyperOS` welcome screen** in GTK. |
| 11 | `Display output is not active.` after ~3 min (`PM: pm_system_irq_wakeup: 17 triggered rtc-pl031`) | Added `write /sys/power/wake_lock qemu_keepalive` and `write /sys/power/autosleep off` in `on early-init` (`hw/init.rc`), plus `qemu.sf.lcd_density=160`. Eliminated PM suspends (`0` hits over `>20 min` live uptime). |

## Remaining Polish (Optional)

- Portrait orientation / density tuning (`ro.sf.lcd_density=160` / `qemu.sf.lcd_density=160` + `user_rotation`) so the welcome screen displays upright. Note: `virtio-gpu-pci,xres=1080,yres=2400` currently exposes `640x480`, `5120x2160`, and `4096x2160` modes on `QEMU Monitor`, defaulting to `640x480` (`activeModeId=0`).
- `CLIENT` vs `DEVICE` composition: the splash (`hyperos4_splash_gtk.png`) and welcome screen (`hyperos4_welcome_gtk.png`) display reliably during `CLIENT` composition, while switching `StartupLanguageActivity` to `DEVICE` direct scanout at `640x480` can intermittently show a black GTK window.
- Watch `SystemUI` split-screen transition NPE (`SoScStageCoordinator.startAnimation` → `SplitLayout.mIsFling` null) if triggered again during `SetupWizard` → `Provision` handoff.
- Disable `mnld` and `iorapd` later to reduce residual log/CPU noise (`CBS_init` in `vndk.v34/libssl.so`).
