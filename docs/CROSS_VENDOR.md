# Cross-Vendor Bring-Up Notes

Side-by-side comparison of unrelated closed-source Android 17 vendor stacks booted with the same Cuttlefish `6.18.32` + `virtio-gpu` + `minigbm` + `hwc3-drm` + SwiftShader stack (SELinux enforcing ON).

Detailed per-device walls, logs, and fixes now live under [`devices/`](../devices/) so this table and the root `README.md` stay concise:

| Area | [OxygenOS 17 (`CPH2717`)](../devices/oxygenos17-cph2717/README.md) | [HyperOS 4.0 (`lapis`)](../devices/hyperos4-lapis/README.md) | [One UI (`SM-A066B`)](../devices/oneui-a066b/README.md) |
| --- | --- | --- | --- |
| SoC / stock kernel | `mt6897` / `6.1.172` | `mt6878` / `6.1.157` | `mt6835` / `6.18.21` |
| Partitioning | A/B (`_a`), separate `odm_a`, `my_*` | A/B (`_a`), no `odm_a`, `mi_ext_a` | Non-A/B, separate `odm`, `prism`/`optics` |
| Vendor SDK | SDK 34 | SDK 34 | SDK 37 |
| `vold` | Unstripped | Unstripped | Stripped (`.eh_frame` FDEs) |
| `precompiled_sepolicy` | `/odm/etc/selinux/` (`execmem` 3-for-3) | `/vendor/etc/selinux/` (`execmem` 3-for-3) | `/odm/etc/selinux/` (`execmem` 3-for-3) |
| `mapper/minigbm` context | `servicemanager` NOP | `vendor_service_contexts` (`hal_graphics_mapper_service`) | `vendor_service_contexts` (`hal_graphics_mapper_service`) |
| `gatekeeper` HAL | Trustonic (unused during boot) | Cuttlefish `gatekeeper-nonsecure` + `ISharedSecret/gatekeeper` | Cuttlefish `gatekeeper-nonsecure` + `ISharedSecret/gatekeeper` |
| Status | Done (`User 0` `RUNNING_UNLOCKED`, live GTK) | **Done** (`sys.boot_completed=1`, Home & upright Settings in GTK) | **Done** (`User 0` `RUNNING_UNLOCKED`, live Home, Lock Screen & Settings in GTK) |

## Reusable Cross-Vendor Patterns

1. **Always add `mapper/minigbm` to `vendor_service_contexts`** (`u:object_r:hal_graphics_mapper_service:s0`) — avoids patching `servicemanager` and works with SELinux enforcing ON.
2. **Audit `system_ext/etc/init/` as well as `system/etc/init/`** for non-`None` `encryption=` tags and bare `mkdir /data/<top>` lines.
3. **If `system_server` hangs waiting on `IGateKeeperService`**, install Cuttlefish's `gatekeeper-nonsecure` + 14 `gk_libs/` and declare `ISharedSecret/gatekeeper` in both `vendor_service_contexts` (`hal_gatekeeper_service`) and `vnd_vintf.img`.
4. **Never disable `thermal-mediatek.rc`** (`IThermal/default`) — `system_server` waits on it (disable only `init.thermal_core.rc` / `mi_thermald` if it fails linking).
5. **On slow TCG, disable `SurfaceFlinger` shader priming & vendor SF watchdogs:** `service.sf.prime_shader_cache=0` prevents `bootFinished()` from stalling inside SwiftShader's LLVM JIT, and `vendor.debug.sf.wdthreshold=999999` (Xiaomi/MTK) stops `[SW-WD]` `libunwindstack` RTT dumps from freezing `surfaceflinger`.
6. **Prevent guest PM suspend (`Display output is not active.`):** add `write /sys/power/wake_lock qemu_keepalive` and `write /sys/power/autosleep off` to `on early-init` in `hw/init.rc`.
7. **Do not blindly swap vendor `IHealth` HALs for AOSP `health-service.example`:** OEM `BatteryService` code may cast `IHealth/default` to a vendor extension (e.g. Samsung `ISehHealth`), crashing `system_server`. Keep stock health HAL and override state via `dumpsys battery set`.
8. **Host stability on `16 GiB` laptops:** use `-m 6144 -smp 4 -tb-size=512` (reduces TCG contention and leaves host RAM headroom; early boot can even be faster than `-smp 8`), keep adequate swap as an OOM cushion, re-apply `udmabuf` `list_limit=16384` after every host reboot, and avoid full `logcat -d` dumps over serial.
9. **Native portrait `virtio-gpu` scanout (no `wm size` hack, no `hwc3-drm` patch):** QEMU `11.0.3`'s EDID omits `1080x2400`, causing `hwc3-drm` to fall back to `640x480`, but **`xres=720,yres=1600,edid=on`** exposes `720x1600` as a real hardware mode. Set `resolution-width`, `resolution-height`, `refresh-rate`, and `stable-display-width/height` in `/data/system/display-manager-state.xml` (ABX, `1000:1000`, `0600`, `system_data_file`) and delete `display_settings.xml` so `DisplayManagerService` switches `SurfaceFlinger` to native `720x1600` automatically on boot.
10. **Fix persistent OEM incompatible-charger dialogs at the health HAL's `online` field:** Instead of swapping out a vendor `IHealth` HAL (which breaks OEM extensions like `ISehHealth`), disassemble `SystemUI.apk` to find the exact condition (e.g. Samsung's `BatteryStateRepository.updateState` in `classes2.dex` flags `online == 0` as incompatible). Patch the stock health HAL to always report `BATTERY_ONLINE_NONE` (`1`) — keeping the vendor AIDL interface and SELinux domain (`hal_health_default`) intact.
