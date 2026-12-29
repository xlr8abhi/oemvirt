# OxygenOS 17.0.1 on QEMU (`x86_64` Linux)

Booting a closed-source, `user/release-keys` OxygenOS 17.0.1 / Android 17 (`CPH2717`, SDK 37, MediaTek `mt6897`) full OTA inside `qemu-system-aarch64` on an x86_64 Linux PC — with SELinux enforcing ON — all the way to:

- `sys.boot_completed=1`, `dev.bootcomplete=1`, `sys.bootstat.first_boot_completed=1` (`434` live Binder/AIDL services, `469` packages)
- Full native `1080x2400` OxygenOS 17.0.1 Home Screen rendered end-to-end through HWUI → ANGLE → Cuttlefish SwiftShader Vulkan (`vulkan.pastel.so`) → `SurfaceFlinger`
- Live native QEMU GTK window powered by Cuttlefish's `Linux 6.18.32-android17` kernel + `virtio-gpu-pci` (`blob=on`, `udmabuf`) + `minigbm` + `virtio-tablet-pci` + `virtio-keyboard-pci` + `virtio-net-pci`

> **Disclaimer:** This repository contains **only** documentation, configs, screenshots, and small surgical patching/launcher scripts. **No** OnePlus, MediaTek, or Google proprietary ROM images, kernels, APEX files, `.so` libraries, or `.ko` modules are included or tracked.

---

## Screenshots

![OxygenOS 17.0.1 Home Screen](docs/images/oxygenos17_home_1080x2400.png)

*`1080x2400` Home Screen — `6.1.172` software render (HWUI → ANGLE → SwiftShader → `SurfaceFlinger`).*

| Settings | Clock |
| :---: | :---: |
| ![Settings](docs/images/gtk_settings_live.png) | ![Clock](docs/images/gtk_clock_live.png) |

*Live native QEMU GTK window — `6.18.32` + `virtio-gpu` (`blob=on`, `udmabuf`) + `minigbm`.*

| First frame | Landscape home |
| :---: | :---: |
| ![First frame](docs/images/oxygenos17_first_frame.png) | ![Landscape home](docs/images/oxygenos17_home_1024.png) |

*Earlier `1024x768` milestones on `6.1.172` (`GuidePage` and `OplusLauncher`).*

### Transition glitch

| 1. Mid-fill | 2. `04:37` |
| :---: | :---: |
| ![Mid-fill](docs/images/gtk_glitch_mid_frame.png) | ![Clock splash](docs/images/gtk_glitch_clock_splash.png) |

| 3. `04:38` | Transition wedge |
| :---: | :---: |
| ![Clock clean](docs/images/gtk_clock_live.png) | ![Settings transition](docs/images/gtk_glitch_settings_transition.png) |

*Diagonal scanlines on `top-right → bottom-left` seam during app switches: SwiftShader rasterizes a fullscreen quad as two triangles into zero-copy `udmabuf` pages without a blocking sync fence, so slow CPU TCG catches the pass mid-fill before it settles cleanly.*

### Post-unlock apps (`User 0` `RUNNING_UNLOCKED`)

| Mid-fill | Settled prompt |
| :---: | :---: |
| ![YouTube notification mid-fill](docs/images/youtube_notification_glitch.png) | ![YouTube notification settled](docs/images/youtube_notification_dialog.png) |

*`com.google.android.youtube` reaching `MainActivity` and its runtime notification prompt after `User 0` CE storage unlocked (`emulated;0` `MOUNTED`).*

---

## Timeline of Major Breakthroughs

Getting from a `0.84s` kernel panic to live upright apps broke down into 7 concrete pivot points — full writeup in [docs/BREAKTHROUGHS.md](docs/BREAKTHROUGHS.md):

| # | Blocker | Pivot / Fix | Result |
| :---: | :--- | :--- | :--- |
| 1 | `aee_hangdet.ko` crashes on `SMC #0` (no EL3/ATF) | Strip `/lib/modules/*` (`nomods_ramdisk.cpio`) | OxygenOS 17 recovery userspace |
| 2 | Dynamic partitions & strict VINTF HAL checks | Pure-Python `liblp` v10.2 `super.img` + 38 real `adb` VINTF XMLs | `dm-0..dm-17` mounted, SELinux enforcing (`1`) |
| 3 | No TEE (`keymint-trustonic` `-49`), multi-GB EROFS images | Tiny `ext4` overlays + Rust `keymint-nonsecure` + 3-insn `vold` patch | `218` services, `zygote64`, `system_server` alive |
| 4 | No Mali GPU & SELinux blocks SwiftShader JIT | Cuttlefish `vulkan.pastel.so` + `hwc3-drm` + `precompiled_sepolicy` `execmem` | `sys.boot_completed=1`, `1080x2400` Home Screen (`0` fatal exceptions) |
| 5 | Stock `6.1.172` kernel lacks `virtio_gpu` | Swap kernel to Cuttlefish `6.18.32` + 12 matched `.ko` modules | `virtio-gpu-pci`, `tablet`, `keyboard`, `net` live |
| 6 | Silent `Gralloc5` + `SurfaceFlinger` crashes | Absolute `DT_NEEDED`, `mapper.minigbm.xml`, `.dynstr` reloc, 1-insn `lock()` NOP, `udmabuf` `list_limit=16384`, `4 GiB` `/data` | Live upright `Settings` & `Clock` in QEMU GTK |
| 7 | Diagonal black-stripe glitch on transitions | Sequential screenshot comparison (`mid-fill → 4 lines → clean`) | SwiftShader 2-triangle mid-rasterization race |
| 8 | `User 0` stuck in Direct Boot (`RUNNING_LOCKED`) & `getAppDataDirName` `EACCES` | Cleared stale Keystore2 super keys + `spblob`; replaced `/data/user/0` symlink with dir + `mount none /data/data /data/user/0 bind` | `RUNNING_UNLOCKED`, `emulated;0` `MOUNTED`, YouTube live prompt |
| 9 | QEMU `savevm` blocked on `nvme` and writable `raw` disks | Switched `full_disk.img` to read-only `virtio-blk-pci` + thin `qcow2` overlays (`blob=on` and `memfd` did not block) | `savevm`/`loadvm` clean in device-model matrix (`0.12s`/`0.03s` paused) |

---

## Target Build & Host Environment

| Item | Value |
| --- | --- |
| **ROM** | OxygenOS `17.0.1.200(EX01)` / Android 17 (`SDK 37`, `CP2A.260605.016`, codename `Cinnamon Bun`) |
| **Device / Platform** | `OnePlus/CPH2717IN/OP613BL1` (`prjname=24891`), MediaTek `mt6897` |
| **Stock Kernel** | `6.1.172-android14-11-o-gf87ad508a2ff` (no `virtio_blk` / `virtio_gpu`) |
| **GUI Kernel (Option B)** | Cuttlefish `6.18.32-android17-5-g7db742ad9d16-ab16041044-4k` + matched `.ko` modules |
| **Host PC** | Ubuntu `26.10` (`x86_64`), 12 cores, 15 GiB RAM (`-m 8192 -smp 8`), TCG multi-threaded |
| **SELinux** | **Enforcing (`1`)** throughout |

---

## What This Means for Other Stock ROMs & QEMU

Every major blocker between a closed-source `user/release-keys` vendor OTA and QEMU turned out to be modular and solvable with small overlays, without modifying the core `/system`, `/vendor`, `/system_ext`, `/product`, or `/odm` EROFS images:

1. No vendor source needed — mount tiny read-only `ext4` overlays (`/odm/etc/vintf/manifest`, `/vendor/lib64/hw`, `/odm/etc/selinux`, `/system/bin`, `*/etc/init`) directly from `first_stage_ramdisk/fstab.<hw>`.
2. Real `BpfLoader-rs` + unmodified `netd` — stock Android 17 BPF works unmodified inside QEMU on modern GKI kernels (`6.1+` / `6.18`).
3. TEE-less `vold` / `KeyMint` bypass — swap in Cuttlefish's Rust `keymint-nonsecure` APEX binary and flip 3 `bl fscrypt_*` calls in `/system/bin/vold` to `movz w0, #1` (`0x52800020`).
4. Drop-in software Vulkan & `virtio-gpu` display stack — reuse Cuttlefish's `vulkan.pastel.so` (SwiftShader), `hwc3-drm`, `minigbm`, and `6.18` kernel + `.ko` modules across other ARM64 vendor OTAs (HyperOS, One UI, ColorOS, Nothing OS, Realme UI, etc.).
5. SELinux stays enforcing — patch only the specific `avtab` `self:process execmem` bits (`0x02000000`) in `precompiled_sepolicy` so SwiftShader's LLVM JIT runs cleanly.

See [docs/BREAKTHROUGHS.md](docs/BREAKTHROUGHS.md) for the pivot-point timeline, [docs/BLUEPRINT.md](docs/BLUEPRINT.md) for the step-by-step vendor-agnostic porting checklist, and [docs/PROGRESSION.md](docs/PROGRESSION.md) for every wall hit and solved.

---

## Tools Used & What Each Tool Solved

| Tool | Role |
| --- | --- |
| **`qemu-system-aarch64`** (`-accel tcg,thread=multi,tb-size=1024`) | Emulated ARM64 `cortex-a76` SoC with NVMe, `virtio-blk`, `virtio-gpu` (`blob=on`), `virtio-tablet`, `virtio-keyboard`, `virtio-net`, and native `-display gtk`. |
| **Pure Python (`struct`, `zlib`, `hashlib`)** | Extracted partitions directly from uncompressed `payload.bin` inside the 8.1 GiB OTA zip; built a valid `liblp` v10.2 `super.img` + 59-partition GPT disk; performed exact ELF `DT_NEEDED` / `.dynstr` relocation, ARM64 instruction patches, and binary `precompiled_sepolicy` `avtab` edits. |
| **`erofs-utils` (`fsck.erofs`)** | Extracted individual directories (`/system/bin`, `/system/etc/init`, `/vendor/etc/init`, `/odm/etc/selinux`, etc.) from read-only EROFS partitions. |
| **`e2fsprogs` (`mkfs.ext4`, `debugfs`, `e2fsck`, `resize2fs`)** | Built and edited `ext4` overlay images with exact `mode`/`uid`/`gid` and NUL-terminated `security.selinux` extended attributes; grew `userdata_plain.img` from `1 GiB` → `4 GiB`. |
| **`binutils` (`readelf`, `nm`)** | Audited `DT_NEEDED`, `DT_SONAME`, `.dynstr` slack space, `PT_LOAD` padding, and undefined symbols (`_ZNSt3__122__libcpp_verbose_abortEPKcz`, `_ZN15BufferAllocatorD1Ev`). |
| **`adb`** (`/home/.../Android/Sdk/platform-tools/adb`) | Pulled the 38 live `/odm/etc/vintf/manifest/*.xml` files (including `manifest_nfc.xml` symlink target) and confirmed `ro.boot.*` hardware properties on real CPH2717 silicon. |
| **Cuttlefish Android 37 (`aosp_cf_arm64_only_phone`)** | Supplied `cf_Image` (`6.18.32`), matched `virtio*.ko` + `system_heap.ko`, `vulkan.pastel.so`, `hwc3-drm`, `minigbm` (`alloc` + `mapper`), `libdmabufheap.so`, and Rust `keymint-nonsecure`. |
| **`/dev/udmabuf` (Linux host)** | Backed QEMU `virtio-gpu-pci,blob=on` zero-copy/shared blob buffers (`list_limit` raised to `16384` for `1080x2400`). |

---

## Repository Structure

```text
oxygenos17-qemu/
├── README.md
├── LICENSE
├── .gitignore
├── configs/
│   ├── allocator-minigbm.rc          # Overrides vendor.gralloc-v2 to launch minigbm-alloc
│   └── mapper.minigbm.xml            # Declares native mapper/5.0 instance "minigbm" in VINTF
├── docs/
│   ├── BLUEPRINT.md                  # Reusable guide for other closed-source stock OTAs
│   ├── BREAKTHROUGHS.md              # Timeline of major breakthroughs & pivot points
│   ├── CROSS_VENDOR.md               # HyperOS 4.0 & Samsung One UI bring-up notes
│   ├── PROGRESSION.md                # Full chronological log from panic to live GTK window
│   └── images/
│       ├── oxygenos17_first_frame.png
│       ├── oxygenos17_home_1024.png
│       ├── oxygenos17_home_1080x2400.png
│       ├── gtk_settings_live.png
│       ├── gtk_clock_live.png
│       ├── gtk_glitch_mid_frame.png
│       ├── gtk_glitch_clock_splash.png
│       └── gtk_glitch_settings_transition.png
└── scripts/
    ├── run_oxygenos17_gui.sh         # Launches QEMU with 6.18.32 + virtio-gpu blob=on + GTK
    ├── run_oxygenos17_snap.sh        # Snapshot variant: virtio-blk super + qcow2 overlays + monitor
    ├── patch_minigbm_dt_needed.py    # Absolute DT_NEEDED paths & libdmabufheap .dynstr reloc
    ├── patch_minigbm_lock.py         # 1-instruction NOP in mg.so for SwiftShader CPU lock()
    └── patch_sepolicy_execmem.py     # Binary precompiled_sepolicy execmem bit flipper
```

---

## Quick Start (Once You Supply Your Own Extracted Images)

### 1. Host Prerequisites
```bash
sudo apt install qemu-system-arm e2fsprogs erofs-utils binutils python3
# Required for 1080x2400 virtio-gpu blob=on buffers (default list_limit=1024 fails >4 MiB blobs):
echo 16384 | sudo tee /sys/module/udmabuf/parameters/list_limit
```

### 2. Required Local Assets (Not Included in Git)
Place your own legally obtained/extracted files inside `BASE` (default: `/home/xlr8abhi/github/mtkclient/devices/CPH2717/qemu_boot`):
- `full_disk.img` (GPT disk with `super` containing `system`, `vendor`, `system_ext`, `product`, `odm`, and all `my_*` partitions)
- `cf_Image` + `cf_6.18_virtio_heap_ramdisk.cpio` (from Cuttlefish Android 37)
- Overlay `ext4` images (`metadata_vintf.img`, `odm_vintf.img`, `userdata_plain.img`, `sys_etc_init.img`, `sys_bin_novdc.img`, `sx_etc_init.img`, `vnd_etc_init.img`, `odm_etc_init.img`, `vnd_lib64_hw.img`, `odm_etc_selinux.img`, `prod_etc_init.img`)

### 3. Apply the Included Surgical Patches
```bash
# 1. Patch Cuttlefish minigbm + libdmabufheap for Bionic restricted namespaces
python3 scripts/patch_minigbm_dt_needed.py --in-dir /path/to/mg_stage --libdmabufheap /path/to/libdmabufheap.so --out-dir /path/to/mg_out

# 2. Allow SwiftShader CPU lock() on GPU-only buffers (1-instruction NOP at 0x16bb0)
python3 scripts/patch_minigbm_lock.py /path/to/mg_out/mg_d.so /path/to/mg_out/mg_d_lock.so

# 3. Enable execmem for surfaceflinger, bootanim, and system_server in precompiled_sepolicy
python3 scripts/patch_sepolicy_execmem.py /path/to/precompiled_sepolicy /path/to/precompiled_sepolicy_patched
```

Install `configs/allocator-minigbm.rc` into `vnd_etc_init.img` and `configs/mapper.minigbm.xml` into `odm_vintf.img` (`u:object_r:vendor_configs_file:s0`), validate every modified image with `e2fsck -fn`, then launch:

```bash
BASE=/path/to/your/qemu_boot ./scripts/run_oxygenos17_gui.sh
```

> **Tip:** Do **not** press `Ctrl-C` inside the terminal attached to `-serial stdio` — it sends `SIGINT` straight to QEMU. Close the GTK window or run `reboot -p` inside Android instead.

### Running on ARM64 Hosts (KVM / HVF)

On ARM64 hosts, replace `-accel tcg,thread=multi,tb-size=1024 -cpu cortex-a76` in `scripts/run_oxygenos17_gui.sh` with hardware virtualization to remove ARM64→x86_64 translation overhead (untested on this setup so far):

- ARM64 Linux (KVM): `-machine virt,gic-version=3,memory-backend=mem -accel kvm -cpu host`. Linux `memfd` + `/dev/udmabuf` (`list_limit=16384`) work the same way.
- Apple Silicon macOS (HVF): `-accel hvf -cpu host`. Note that `virtio-gpu-pci,blob=on` + `memory-backend-memfd` depends on Linux `/dev/udmabuf`, which macOS lacks — drop `blob=on` or switch to a `rutabaga`/alternative display backend.

Rendering remains software-based (`vulkan.pastel.so` / SwiftShader) unless paired with a host GPU backend (`virgl`/`venus`/`gfxstream`), though running SwiftShader natively on ARM64 speeds up frame rendering as well.

---

## Key Binary Patches Summary

| Target | Offset / Change | Why |
| --- | --- | --- |
| `/system/bin/vold` | `0x8400c`, `0x8484c`, `0x84a94` → `0x52800020` (`movz w0, #1`) | Bypass `fscrypt_set_ce_key_protection`, `fscrypt_unlock_ce_storage`, `fscrypt_prepare_user_storage` on unencrypted `/data`. |
| `/vendor/lib64/hw/m.so` (`minigbm`) | `0x16bb0` (`0x340002c8` `cbz`) → `0xd503201f` (`nop`) | Let SwiftShader (`GaneshVkRenderEngine`) call `Gralloc5::lock()` on GPU-only (`usage: 768`) buffers. |
| `precompiled_sepolicy` | `avtab` `(t, t, 2, 1)` OR `0x02000000` (`execmem`) | Allow SwiftShader LLVM JIT in `surfaceflinger`, `bootanim`, and `system_server` with SELinux enforcing ON. |
| `minigbm` `.so` chain | `DT_NEEDED` → `/vendor/lib64/hw/{c,a2.so,d}` + `.dynstr` reloc | Satisfy Bionic `default` & `sphal` namespaces without modifying `/system/lib64` or VNDK APEX. |
| `androidboot.fake_battery=1` | Kernel cmdline flag | Stock `health-service.example` reports `42%` / `42.4°C`, preventing 0%-battery auto-shutdown. |

---

## Current Status & Known Quirks

- Live upright apps: `com.android.settings/.Settings` and `com.oneplus.deskclock/com.oplus.alarmclock.AlarmClock` run cleanly upright inside the QEMU GTK window (`wm density 160` on `640x783` portrait, `0` `UDMABUF` warnings, `0` crashes).
- `User 0` unlocked (`RUNNING_UNLOCKED`): cleared stale Keystore2 User 0 super keys and broken `spblob`, replaced the `/data/user/0` symlink with a real directory (`0771`), and added `mount none /data/data /data/user/0 bind` in `/system/etc/init/hw/init.rc` (since `plat_sepolicy.cil` denies `zygote` `lnk_file { read }` on `system_data_file`). Result: `CE unlocked users: [0]`, `System unlocked users: [0]`, `VolumeInfo{emulated;0}` = `MOUNTED`, and non-Direct-Boot apps (Play Store, GMS, YouTube) run with zero `getAppDataDirName` or `SQLITE_CANTOPEN` crashes.
- Post-unlock TCG contention: once `User 0` unlocks, Play Store, GMS, Google App, Sidebar, Launcher, and YouTube compete for CPU (`~690% / 800%` vCPU), which can trigger ANR restarts in `systemui` and `youtube` (briefly resetting the window to black while they restart).
- `screencap` returns `2,052` bytes while GTK is live: `hwc3-drm` + `virtio-gpu` scans out `DEVICE` layer buffers straight to the GTK window, whereas `screencap` reads a separate/blank `CLIENT` composition path.
- Transient diagonal black scanlines during transitions: SwiftShader fills a 2-triangle fullscreen quad row by row into zero-copy `udmabuf` pages without a blocking sync fence; slow CPU TCG makes it briefly visible before each frame settles cleanly.

---

## QEMU Snapshots (`savevm` / `loadvm`)

Tested on QEMU `11.0.3` to skip the multi-minute TCG cold boot. Contrary to expectation, `virtio-gpu-pci,blob=on` and `memory-backend-memfd,share=on` did not block `savevm`; `-device nvme` and writable `raw` disks were the real blockers:

| Setup | Result |
| --- | --- |
| `blob=on` + `memfd` + writable `raw` + `qcow2` | Blocked: `Device 'r0' is writable but does not support snapshots` |
| `blob=on` or `blob=off` + `nvme` (`qcow2`) | Blocked: `non-migratable device '0000:00:01.0/nvme'` |
| `virtio-blk-pci` (no `nvme`) + `blob=on` + `memfd` + `raw(ro)` + `qcow2` | `savevm` (`0.12s`), `info snapshots`, `loadvm` (`0.03s`) succeeded paused (`-S`, `-display none`) |

`scripts/run_oxygenos17_snap.sh` wraps `metadata_vintf.img` and `userdata_plain.img` in thin `qcow2` overlays (`193 KiB` initially, base raw images untouched), moves `full_disk.img` onto read-only `virtio-blk-pci` (`vdl`), and exposes a Unix monitor socket (`snap_mon.sock`). The live snapshot test was paused and reverted (exited at `689s` with `Checkpoint commit failed` because `full_disk.img` was `readonly=on`, blocking writes to `misc`); base raw images are untouched.

---

## Other Vendor Targets (Cross-Family Testing)

Testing the blueprint outside OnePlus/Oppo/Realme (which share the Oplus codebase) to measure what carries over verbatim vs what is vendor-specific — full log in [docs/CROSS_VENDOR.md](docs/CROSS_VENDOR.md):

| Target | Build / Details | Status |
| --- | --- | --- |
| Xiaomi HyperOS 4.0 (`lapis`, REDMI Note 15 Pro 5G, `mt6878`) | `OS4.0.12.0.XPPMIXM`, Android 17 (`CP2A.260605.016`), Global Fastboot `.tgz` (`9.8 GB`, stock `6.1.157-android14-11`) | Booted to `system_server`, `hwc3-drm`, `minigbm-alloc`, `SurfaceFlinger`, and live `shell` console (`patch_sepolicy_execmem.py` 3-for-3 unmodified; static ELF `vdc` stub; `sx_etc_init.img`; 4 `/data/*.so` libs). Blocked at `SurfaceFlinger` by SELinux denying `find` on `mapper/minigbm` (`default_android_service`), causing fallback to `mapper@4.0-impl-mediatek.so` and `minigbm-alloc` `-22`. |
| Samsung One UI (`SM-A066B`, Galaxy A06 5G, `INS`) | `A066BXXS9DZK2`, Android 17 (`meta_OS17`), SamFW factory zip (`7.0 GB`, vendor SDK 37, non-A/B, stock `6.18.21`) | Fully extracted, patched, built, and `e2fsck -fn` verified (not booted yet). Stripped `vold` patched via `.eh_frame`; `patch_sepolicy_execmem.py` 3-for-3 unmodified; pre-populated with static `vdc` stub, `encryption=None`, 4 `/data/*.so` libs, `mapper.minigbm.so`, `a2.so`/`m.so`/`c`, and `run_samsung_gui.sh` (port `5557`). |
