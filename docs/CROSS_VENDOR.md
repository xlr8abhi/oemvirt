# Cross-Vendor Bring-Up Notes (HyperOS 4.0 & Samsung One UI)

Tracking what transfers directly from OxygenOS 17 (`CPH2717` / `mt6897`) to unrelated Android 17 vendor stacks, and what breaks differently.

## Cross-Family Comparison

| Area | OxygenOS 17 (`CPH2717`) |
| --- | --- |
| SoC / kernel | `mt6897`, stock `6.1.172` (booted `6.18.32`) |
| Partitioning | A/B (`_a`), separate `odm_a`, `my_*` |
| Vendor SDK | SDK 34 |
| `vold` | Unstripped (`0x8400c`, `0x8484c`, `0x84a94`) |
| `precompiled_sepolicy` | `/odm/etc/selinux/` (`execmem` 3-for-3) |
| Status | Booted live (`User 0` `RUNNING_UNLOCKED`) |

| Area | HyperOS 4.0 (`lapis` / `OS4.0.12.0.XPPMIXM`) |
| --- | --- |
| SoC / kernel | `mt6878`, stock `6.1.157` (booted `6.18.32`) |
| Partitioning | A/B (`_a`), no `odm_a`, `mi_ext_a` + `mi_product_a` |
| Vendor SDK | SDK 34 |
| `vold` | Unstripped (`0xb281c`, `0xb29cc`, `0xb2c14`) |
| `precompiled_sepolicy` | `/vendor/etc/selinux/` (`execmem` 3-for-3 unmodified) |
| Status | Boots to `system_server` + `SurfaceFlinger` + shell; blocked at `mapper/minigbm` SELinux denial |

| Area | Samsung One UI (`SM-A066B` / `A066BXXS9DZK2`) |
| --- | --- |
| SoC / kernel | `mt6835`, stock `6.18.21` (staged `6.18.32`) |
| Partitioning | Non-A/B, separate `odm`, `prism` + `optics` |
| Vendor SDK | SDK 37 |
| `vold` | Stripped (`0x9a2b4`, `0x9a584`, `0x9a9e8` via `.eh_frame`) |
| `precompiled_sepolicy` | `/odm/etc/selinux/` (`execmem` 3-for-3 unmodified) |
| Status | Fully extracted, patched, built, `e2fsck -fn` clean; not booted yet |

---

## HyperOS 4.0 (`lapis` / `OS4.0.12.0.XPPMIXM`) — Live Walls & Fixes

Working directory (local, untracked): `/home/xlr8abhi/github/mtkclient/devices/XPPMIXM/qemu_boot/`

### Cleared Walls (1–5)

1. `vdc` `ENOENT` (reboot to recovery at `28s`): `logwrapper: executing /system/bin/vdc failed: No such file or directory` because a `#!/system/bin/sh` stub failed. Replaced `/system/bin/vdc` with a 132-byte static AArch64 ELF stub (`mov x0, #0; mov x8, #93; svc #0`).
2. `init.rc` missed encryption tags (reboot at `22s`): `/data/app-staging` failed with `Unable to read system policy with name /data/unencrypted/ref` from 4 `encryption=DeleteIfNecessary` tags. Replaced all non-`None` `encryption=` tags with `encryption=None`.
3. `system_ext` init encryption tags (reboot at `123s`): `/system_ext/etc/init/hw/init.aee.rc:1` (`/data/dumpsys`). Built `sx_etc_init.img` (4M, 48 lines patched across 9 `.rc` files) and mounted on `/dev/block/vdi`.
4. Dynamic `mkdir` property in `init.rc:1419` (reboot at `65s`): `mkdir ${ro.miui.pm.install.speedinstall}` lacked `encryption=None`. Appended `encryption=None`.
5. `hwc3-drm` exit 1: `CANNOT LINK EXECUTABLE "/system/bin/hwc3-drm": library "/data/hwc_atom_reporter_0000.so" not found`. Copied all 4 `/data/*.so` display libs (`hwc_atom_reporter_0000.so`, `android.hardware.graphics.alloc_v3_0.so`, `minigbm_gr00.so`, `minigbm_gr4_utils00.so`, labeled `u:object_r:same_process_hal_file:s0`) into `userdata_plain.img`.

### Verified Running on HyperOS 4.0

- `apexd` activated 43/43 APEXes
- `vold` passed `init_user0`
- `keymint-nonsecure` registered all 4 AIDL interfaces; `keystore2` and `IBootControl` registered
- `hwc3-drm` (`IComposer/default`) and `minigbm-alloc` (`IAllocator/default`) running
- `SurfaceFlinger` running (SwiftShader Vulkan 1.3.0 + ANGLE GLES 3.1)
- `zygote64` and `system_server` (`PackageManagerService.<init>`) running
- Live `uid=2000(shell)` serial console

### Active Blocker (Wall #6 — Root Cause Found in `sf_debug.log`)

Captured `/data/local/tmp/sf_debug.log` (2.6 MiB) and serial audit logs before stopping:

```text
SELinux: avc: denied { find } for pid=813 uid=1000 name=mapper/minigbm
  scontext=u:r:surfaceflinger:s0
  tcontext=u:object_r:default_android_service:s0
  tclass=service_manager permissive=0

libbinder.ServiceManagerCppClient: Failed to get isDeclared for mapper/minigbm:
  Status(-1, EX_SECURITY): 'SELinux denied for service.'
Gralloc5: Failed to load mapper.minigbm.so
...
minigbm-alloc: Failed to allocate. Failed to decode buffer descriptor: -22.
GraphicBufferAllocator: Failed to allocate (640 x 480) layerCount 1 format 1 usage 1a00: -2147483648
SurfaceFlinger: output buffer not gpu writeable
```

What happened:
- `mapper/minigbm` resolved to `u:object_r:default_android_service:s0` instead of a graphics mapper service context, so SELinux blocked `surfaceflinger` (and `hwc3-drm`, pid `363`) from calling `isDeclared("mapper/minigbm")`.
- `Gralloc5` failed to load `mapper.minigbm.so` and fell back to `mali_gralloc` / `mt6878/android.hardware.graphics.mapper@4.0-impl-mediatek.so`.
- `SurfaceFlinger` then passed a MediaTek-encoded descriptor to `minigbm-alloc` (`IAllocator/default`), which rejected it with `-22` (`EINVAL`), leaving `output buffer not gpu writeable` (and `[0,0] format:0` when the check was temporarily NOP'd).
- Secondary observations from the same log:
  - `SurfaceFlinger: chooseRenderEngine, useGraphite is 0, useVulkan is 0` (running SkiaGL/ANGLE rather than SkiaVK).
  - `SELinux: avc: denied { find } for name=vendor.xiaomi.hardware.display.mihwcextension.IMiHwcExtension/default` (`default_android_service`).
  - `mi_thermald`, `mnld`, `hypsys_vendor`, and `aee_aedv64_v2` crash-loop (`CANNOT LINK: CBS_init` in `vndk.v34/libssl.so`); harmless to boot, worth disabling in `vnd_etc_init.img` later to reduce TCG load.

Suggested next fixes for HyperOS 4.0:
1. Check `service_contexts` for how `mapper/mediatek` vs `mapper/minigbm` is labeled (likely `vndservice_contexts` or `plat_service_contexts` / `vendor_service_contexts` — or alias/patch `mapper.minigbm.xml` / `service_contexts` / `precompiled_sepolicy` so `surfaceflinger` and `hal_graphics_composer_default` can query `mapper/minigbm`).
2. Verify `mt6878/mapper.mediatek.so` (already replaced with `mapper.minigbm.so`, `0644 0:2000 same_process_hal_file`) plus `a2.so`, `m.so`, `c` (`0644 0:2000`) load cleanly once `isDeclared` succeeds.
3. Clean up `libsurfaceflinger_patched.so` (unused leftover inside `sys_bin_novdc.img`; bind mount already removed).
4. Once `SurfaceFlinger` stays up and renders, disable noisy crash-looping vendor daemons and check `sys.boot_completed=1`.

---

## Samsung One UI (`SM-A066B` / `A066BXXS9DZK2`) — Staged, Not Booted

Working directory (local, untracked): `/home/xlr8abhi/github/mtkclient/devices/A066B/qemu_boot/`

- Archive: `SAMFW.COM_SM-A066B_INS_A066BXXS9DZK2_fac.zip` (7.0 GB). Decompressed all 9 Odin `.lz4` images via a small C `liblz4` tool.
- Unsparsed `super.raw` (11.74 GB, `liblp` v10.0, non-A/B, 8 `erofs` partitions), `prism.raw` (950M ext4), `optics.raw` (24M ext4).
- Stock kernel is gzip `6.18.21-android17-5-p616b66b-abogkiA066BXXS9DZK2-4k`.
- Stripped `vold` patched using `.eh_frame` FDEs + string XREFs (`0x9a2b4`, `0x9a584`, `0x9a9e8` → `movz w0, #1`; internal call `0x6b2a8` in `fscrypt_init_user0` left intact).
- `/odm/etc/selinux/precompiled_sepolicy` patched 3-for-3 unmodified by `scripts/patch_sepolicy_execmem.py` (`surfaceflinger` `@0x18d1a0`, `bootanim` `@0xc299a`, `system_server` `@0xe0e26`).
- All overlay images built and `e2fsck -fn` verified: `full_disk.img`, `metadata_vintf.img`, `userdata_plain.img` (real `/user/0` dir + 4 `/data/*.so` libs), `vnd_vintf.img` (`mapper.minigbm.xml`), `odm_etc_selinux.img`, `sys_etc_init.img` (all 33 `encryption=` -> `encryption=None`, `/data/data -> /data/user/0` bind mount, `on early-init` `skiavk`/`vulkan`/`angle`/`nobootanimation=1`, `service console` enabled), `sys_bin_novdc.img` (`vold_patched`, 132-byte static ELF `vdc` stub, `hwc3-drm`), `vnd_etc_init.img` (29 Samsung/TEEgris/Knox/VaultKeeper `.rc` files disabled), `vnd_lib64_hw.img` (`mt6835/mapper.mediatek.so` replaced with `mapper.minigbm.so`, `a2.so`, `m.so`, `c`, `vulkan.pastel.so`, `keymint-nonsecure`, `minigbm-alloc`, `hwc3_libs/`, `minigbm_libs/`).
- Launcher: `run_samsung_gui.sh` (ADB port `5557`, `bash -n` OK, not executed).

Pre-boot checklist for Samsung One UI:
1. Inspect `system_ext.img` `/etc/init/` for bare `mkdir /data/<top>` or non-`None` `encryption=` tags (build `sx_etc_init.img` if present, same as HyperOS Wall #3).
2. Watch for the same `mapper/minigbm` SELinux `service_manager` denial (`default_android_service`) discovered on HyperOS.
3. Watch `vendor/etc/vintf/manifest.xml`: declares `android.hardware.security.keymint` v2 + `vendor.samsung.hardware.keymint` v2 (`mdfpp` / `ISehKeyMintExtension`). `composer3` is v5 (matches Cuttlefish `hwc3-drm`).

---

## OxygenOS Snapshot Test Status

The live OxygenOS `savevm`/`loadvm` cold-boot test was stopped and reverted (`metadata_vintf_snap.qcow2`, `userdata_plain_snap.qcow2`, `full_disk_snap.qcow2`, and `last_boot_snap.log` removed; `run_oxygenos17_snap.sh` restored from repo). Note for later: that test exited at `689s` with `Checkpoint commit failed` because `full_disk.img` was `readonly=on`, blocking `android.hardware.boot-service.mtk` from writing `/dev/block/by-name/misc`. Base raw OxygenOS images and `run_oxygenos17_gui.sh` are untouched.
