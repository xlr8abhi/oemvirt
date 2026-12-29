# OxygenOS 17.0.1 on QEMU (`x86_64` Linux)

Booting a closed-source, `user/release-keys` OxygenOS 17.0.1 / Android 17 (`CPH2717`, SDK 37, MediaTek `mt6897`) full OTA inside `qemu-system-aarch64` on an x86_64 Linux PC — with SELinux enforcing ON — all the way to:

- `sys.boot_completed=1`, `dev.bootcomplete=1`, `sys.bootstat.first_boot_completed=1` (`434` live Binder/AIDL services, `469` packages)
- Full native `1080x2400` OxygenOS 17.0.1 Home Screen rendered end-to-end through HWUI → ANGLE → Cuttlefish SwiftShader Vulkan (`vulkan.pastel.so`) → `SurfaceFlinger`
- Live native QEMU GTK window powered by Cuttlefish's `Linux 6.18.32-android17` kernel + `virtio-gpu-pci` (`blob=on`, `udmabuf`) + `minigbm` + `virtio-tablet-pci` + `virtio-keyboard-pci` + `virtio-net-pci`

> **Disclaimer:** This repository contains **only** documentation, configs, screenshots, and small surgical patching/launcher scripts. **No** OnePlus, MediaTek, or Google proprietary ROM images, kernels, APEX files, `.so` libraries, or `.ko` modules are included or tracked.

---

## Screenshots

### Live Native QEMU GTK Window (`6.18.32` + `virtio-gpu` + `minigbm`)

| Upright `Settings` Live in GTK | Upright `Clock` Live in GTK |
| :---: | :---: |
| ![OxygenOS 17.0.1 Settings Live in QEMU GTK](docs/images/gtk_settings_live.png) | ![OxygenOS 17.0.1 Clock Live in QEMU GTK](docs/images/gtk_clock_live.png) |

### Earlier Milestones (`6.1.172` Software Render)

| Full `1080x2400` Home Screen (`6.1.172`) | First Rendered UI Frame (`GuidePage`) | Landscape Home Screen (`1024x768`) |
| :---: | :---: | :---: |
| ![OxygenOS 17.0.1 Home Screen 1080x2400](docs/images/oxygenos17_home_1080x2400.png) | ![OxygenOS 17 First Frame](docs/images/oxygenos17_first_frame.png) | ![OxygenOS 17 Home 1024x768](docs/images/oxygenos17_home_1024.png) |

### Visual Diagnosis: Mid-Frame SwiftShader Scanout Glitch

During app transitions under slow `x86_64` TCG, a diagonal wedge of black horizontal scanlines (`top-right → bottom-left`) briefly flashes before settling cleanly:

| 1. Mid-Fill (`Triangle 1` Only) | 2. Nearly Done (`04:37`, 4 Lines Left) | 3. Settled (`04:38`, Clean) | Settings Transition Wedge |
| :---: | :---: | :---: | :---: |
| ![Mid-frame triangle 1 white scanlines](docs/images/gtk_glitch_mid_frame.png) | ![Clock splash 4 black scanlines remaining](docs/images/gtk_glitch_clock_splash.png) | ![Clock settled clean frame](docs/images/gtk_clock_live.png) | ![Settings diagonal black-stripe transition](docs/images/gtk_glitch_settings_transition.png) |

Root cause: a fullscreen quad in Vulkan/SwiftShader is rasterized as two triangles sharing the top-right → bottom-left diagonal. Because `virtio-gpu` (`blob=on` + `/dev/udmabuf`) shares raw framebuffer pages directly with QEMU's GTK display without a blocking sync fence, slow CPU TCG frame times make it possible to catch SwiftShader filling triangle 1 and triangle 2 row by row. Once the pass finishes, the frame is clean.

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
- Direct Boot (`User 0` `RUNNING_LOCKED`): credential-encrypted (`CE`) storage isn't unlocked yet, so only Direct-Boot-aware apps (`Settings`, `Clock`, `HeyTap Cloud`) resolve right now. Non-Direct-Boot apps (e.g., YouTube) report `Activity class ... does not exist` until `User 0` reaches `RUNNING_UNLOCKED`.
- `screencap` returns `2,052` bytes while GTK is live: `hwc3-drm` + `virtio-gpu` scans out `DEVICE` layer buffers straight to the GTK window, whereas `screencap` reads a separate/blank `CLIENT` composition path.
- Transient diagonal black scanlines during transitions: SwiftShader fills a 2-triangle fullscreen quad row by row into zero-copy `udmabuf` pages without a blocking sync fence; slow CPU TCG makes it briefly visible before each frame settles cleanly.
