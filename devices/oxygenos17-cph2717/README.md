# OxygenOS 17 (`CPH2717` / `mt6897`)

Target: **OnePlus `CPH2717IN` (`OP613BL1`, `prjname=24891`)** — OxygenOS `17.0.1.200(EX01)`, Android 17 (`SDK 37`, `CP2A.260605.016`), MediaTek `mt6897`, `user/release-keys`.

**Status:** **Done** — booted live with **SELinux enforcing (`1`)**, `User 0` `RUNNING_UNLOCKED`, `emulated;0` `MOUNTED`, and live upright GTK apps (**Settings**, **Clock**, **YouTube**).

---

## Screenshots

![OxygenOS 17.0.1 Home Screen](../../docs/images/oxygenos17_home_1080x2400.png)

*`1080x2400` Home Screen — `6.1.172` software render (HWUI → ANGLE → SwiftShader → `SurfaceFlinger`).*

| Settings | Clock |
| :---: | :---: |
| ![Settings](../../docs/images/gtk_settings_live.png) | ![Clock](../../docs/images/gtk_clock_live.png) |

*Live native QEMU GTK window — `6.18.32` + `virtio-gpu` (`blob=on`, `udmabuf`) + `minigbm`.*

| First frame | Landscape home |
| :---: | :---: |
| ![First frame](../../docs/images/oxygenos17_first_frame.png) | ![Landscape home](../../docs/images/oxygenos17_home_1024.png) |

*Earlier `1024x768` milestones on `6.1.172` (`GuidePage` and `OplusLauncher`).*

### Post-unlock apps (`User 0` `RUNNING_UNLOCKED`)

| Mid-fill | Settled prompt |
| :---: | :---: |
| ![YouTube notification mid-fill](../../docs/images/youtube_notification_glitch.png) | ![YouTube notification settled](../../docs/images/youtube_notification_dialog.png) |

*`com.google.android.youtube` reaching `MainActivity` and its runtime notification prompt after `User 0` CE storage unlocked (`emulated;0` `MOUNTED`).*

### Transition glitch

| 1. Mid-fill | 2. `04:37` |
| :---: | :---: |
| ![Mid-fill](../../docs/images/gtk_glitch_mid_frame.png) | ![Clock splash](../../docs/images/gtk_glitch_clock_splash.png) |

| 3. `04:38` | Transition wedge |
| :---: | :---: |
| ![Clock clean](../../docs/images/gtk_clock_live.png) | ![Settings transition](../../docs/images/gtk_glitch_settings_transition.png) |

*Diagonal scanlines on `top-right → bottom-left` seam during app switches: SwiftShader rasterizes a fullscreen quad as two triangles into zero-copy `udmabuf` pages without a blocking sync fence, so slow CPU TCG catches the pass mid-fill before it settles cleanly.*

---

## Key Details

| Item | Value |
| --- | --- |
| **ROM** | OxygenOS `17.0.1.200(EX01)` / Android 17 (`SDK 37`, `CP2A.260605.016`) |
| **Partitioning** | A/B (`_a`), separate `odm_a`, `my_*` overlays |
| **Stock Kernel** | `6.1.172-android14-11-o-gf87ad508a2ff` (no `virtio_blk` / `virtio_gpu`) |
| **GUI Kernel** | Cuttlefish `6.18.32-android17-5-g7db742ad9d16-ab16041044-4k` + matched `.ko` modules |
| **Vendor SDK** | SDK 34 |
| **`vold`** | Unstripped (`0x8400c`, `0x8484c`, `0x84a94` → `movz w0, #1`) |
| **`precompiled_sepolicy`** | `/odm/etc/selinux/` (`execmem` 3-for-3) |
| **Launcher** | [`scripts/run_oxygenos17_gui.sh`](../../scripts/run_oxygenos17_gui.sh) |

---

## Timeline of Breakthroughs

| # | Blocker | Pivot / Fix | Result |
| :---: | --- | --- | --- |
| 1 | `aee_hangdet.ko` crashes on `SMC #0` (no EL3/ATF) | Strip `/lib/modules/*` (`nomods_ramdisk.cpio`) | OxygenOS 17 recovery userspace |
| 2 | Dynamic partitions & strict VINTF HAL checks | Pure-Python `liblp` v10.2 `super.img` + 38 real `adb` VINTF XMLs | `dm-0..dm-17` mounted, SELinux enforcing (`1`) |
| 3 | No TEE (`keymint-trustonic` `-49`), multi-GB EROFS images | Tiny `ext4` overlays + Rust `keymint-nonsecure` + 3-insn `vold` patch | `218` services, `zygote64`, `system_server` alive |
| 4 | No Mali GPU & SELinux blocks SwiftShader JIT | Cuttlefish `vulkan.pastel.so` + `hwc3-drm` + `precompiled_sepolicy` `execmem` | `sys.boot_completed=1`, `1080x2400` Home Screen (`0` fatal exceptions) |
| 5 | Stock `6.1.172` kernel lacks `virtio_gpu` | Swap kernel to Cuttlefish `6.18.32` + 12 matched `.ko` modules | `virtio-gpu-pci`, `tablet`, `keyboard`, `net` live |
| 6 | Silent `Gralloc5` + `SurfaceFlinger` crashes | Absolute `DT_NEEDED`, `mapper.minigbm.xml`, `.dynstr` reloc, 1-insn `lock()` NOP, `udmabuf` `list_limit=16384`, `4 GiB` `/data` | Live upright `Settings` & `Clock` in QEMU GTK |
| 7 | Diagonal black-stripe glitch on transitions | Sequential screenshot comparison (`mid-fill → 4 lines → clean`) | SwiftShader 2-triangle mid-rasterization race |
| 8 | `User 0` stuck in Direct Boot (`RUNNING_LOCKED`) & `getAppDataDirName` `EACCES` | Cleared stale Keystore2 super keys + `spblob`; replaced `/data/user/0` symlink with dir + `mount none /data/data /data/user/0 bind` | `RUNNING_UNLOCKED`, `emulated;0` `MOUNTED`, YouTube live prompt |
| 9 | QEMU `savevm` blocked on `nvme` and writable `raw` disks | Switched `full_disk.img` to read-only `virtio-blk-pci` + thin `qcow2` overlays | `savevm`/`loadvm` clean in device-model matrix (`0.12s`/`0.03s` paused) |

---

## Key Binary Patches

| Target | Offset / Change | Why |
| --- | --- | --- |
| `/system/bin/vold` | `0x8400c`, `0x8484c`, `0x84a94` → `0x52800020` (`movz w0, #1`) | Bypass `fscrypt_set_ce_key_protection`, `fscrypt_unlock_ce_storage`, `fscrypt_prepare_user_storage` on unencrypted `/data`. |
| `/vendor/lib64/hw/m.so` (`minigbm`) | `0x16bb0` (`0x340002c8` `cbz`) → `0xd503201f` (`nop`) | Let SwiftShader (`GaneshVkRenderEngine`) call `Gralloc5::lock()` on GPU-only (`usage: 768`) buffers. |
| `precompiled_sepolicy` | `avtab` `(t, t, 2, 1)` OR `0x02000000` (`execmem`) | Allow SwiftShader LLVM JIT in `surfaceflinger`, `bootanim`, and `system_server` with SELinux enforcing ON. |
| `minigbm` `.so` chain | `DT_NEEDED` → `/vendor/lib64/hw/{c,a2.so,d}` + `.dynstr` reloc | Satisfy Bionic `default` & `sphal` namespaces without modifying `/system/lib64` or VNDK APEX. |
| `androidboot.fake_battery=1` | Kernel cmdline flag | Stock `health-service.example` reports `42%` / `42.4°C`, preventing 0%-battery auto-shutdown. |

---

## Quick Start (Local Extracted Images Required)

```bash
# 1. Patch Cuttlefish minigbm + libdmabufheap for Bionic restricted namespaces
python3 ../../scripts/patch_minigbm_dt_needed.py --in-dir /path/to/mg_stage --libdmabufheap /path/to/libdmabufheap.so --out-dir /path/to/mg_out

# 2. Allow SwiftShader CPU lock() on GPU-only buffers (1-instruction NOP at 0x16bb0)
python3 ../../scripts/patch_minigbm_lock.py /path/to/mg_out/mg_d.so /path/to/mg_out/mg_d_lock.so

# 3. Enable execmem for surfaceflinger, bootanim, and system_server in precompiled_sepolicy
python3 ../../scripts/patch_sepolicy_execmem.py /path/to/precompiled_sepolicy /path/to/precompiled_sepolicy_patched

# 4. Launch
BASE=/path/to/your/CPH2717/qemu_boot ../../scripts/run_oxygenos17_gui.sh
```

Install `configs/allocator-minigbm.rc` into `vnd_etc_init.img` and `configs/mapper.minigbm.xml` into `odm_vintf.img` (`u:object_r:vendor_configs_file:s0`), and validate every modified image with `e2fsck -fn`.

---

## QEMU Snapshots (`savevm` / `loadvm`)

Tested on QEMU `11.0.3`: `virtio-gpu-pci,blob=on` and `memory-backend-memfd,share=on` did not block `savevm`; `-device nvme` and writable `raw` disks were the real blockers:

| Setup | Result |
| --- | --- |
| `blob=on` + `memfd` + writable `raw` + `qcow2` | Blocked: `Device 'r0' is writable but does not support snapshots` |
| `blob=on` or `blob=off` + `nvme` (`qcow2`) | Blocked: `non-migratable device '0000:00:01.0/nvme'` |
| `virtio-blk-pci` (no `nvme`) + `blob=on` + `memfd` + `raw(ro)` + `qcow2` | `savevm` (`0.12s`), `info snapshots`, `loadvm` (`0.03s`) succeeded paused (`-S`, `-display none`) |

`scripts/run_oxygenos17_snap.sh` wraps `metadata_vintf.img` and `userdata_plain.img` in thin `qcow2` overlays (`193 KiB` initially, base raw images untouched). The live snapshot test was paused and reverted (`Checkpoint commit failed` because `full_disk.img` was `readonly=on`); base raw images and `run_oxygenos17_gui.sh` are untouched.

---

## Full Logs & Writeups

- Breakthrough timeline: [`docs/BREAKTHROUGHS.md`](../../docs/BREAKTHROUGHS.md)
- Chronological wall-by-wall log: [`docs/PROGRESSION.md`](../../docs/PROGRESSION.md)
- Reusable porting guide: [`docs/BLUEPRINT.md`](../../docs/BLUEPRINT.md)

## Known Quirks

- Transient diagonal black scanlines during app transitions (SwiftShader 2-triangle rasterization race into zero-copy `udmabuf` pages under TCG).
- Post-unlock TCG CPU contention (`~690% / 800%` vCPU) can cause occasional `systemui`/`youtube` ANR restarts.
- `screencap` returns `2,052` bytes while GTK is live (`hwc3-drm` scans out `DEVICE` layers directly).
