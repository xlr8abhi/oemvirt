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
| Status | Done (`User 0` `RUNNING_UNLOCKED`, live GTK) | **Done** (`sys.boot_completed=1`, Home & upright Settings in GTK) | **Booted** (`sys.boot_completed=1`, live One UI wallpaper/dialog in GTK; Home/Settings screenshots next) |

## Reusable Cross-Vendor Patterns

1. **Always add `mapper/minigbm` to `vendor_service_contexts`** (`u:object_r:hal_graphics_mapper_service:s0`) — avoids patching `servicemanager` and works with SELinux enforcing ON.
2. **Audit `system_ext/etc/init/` as well as `system/etc/init/`** for non-`None` `encryption=` tags and bare `mkdir /data/<top>` lines.
3. **If `system_server` hangs waiting on `IGateKeeperService`**, install Cuttlefish's `gatekeeper-nonsecure` + 14 `gk_libs/` and declare `ISharedSecret/gatekeeper` in both `vendor_service_contexts` (`hal_gatekeeper_service`) and `vnd_vintf.img`.
4. **Never disable `thermal-mediatek.rc`** (`IThermal/default`) — `system_server` waits on it (disable only `init.thermal_core.rc` / `mi_thermald` if it fails linking).
5. **On slow TCG, disable `SurfaceFlinger` shader priming & vendor SF watchdogs:** `service.sf.prime_shader_cache=0` prevents `bootFinished()` from stalling inside SwiftShader's LLVM JIT, and `vendor.debug.sf.wdthreshold=999999` (Xiaomi/MTK) stops `[SW-WD]` `libunwindstack` RTT dumps from freezing `surfaceflinger`.
6. **Prevent guest PM suspend (`Display output is not active.`):** add `write /sys/power/wake_lock qemu_keepalive` and `write /sys/power/autosleep off` to `on early-init` in `hw/init.rc`.
