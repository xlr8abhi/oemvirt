# oemvirt — Closed-Source Android 17 Stock ROMs on QEMU (`x86_64` Linux)

Booting unmodified, closed-source, `user/release-keys` **Android 17 (SDK 37)** stock ROMs inside `qemu-system-aarch64` on an `x86_64` Linux PC — with **SELinux enforcing ON** — using a shared, vendor-agnostic virtualization and graphics stack.

> **Disclaimer:** This repository contains **only** documentation, configs, screenshots, and small surgical patching/launcher scripts. **No** OEM, MediaTek, or Google proprietary ROM images, kernels, APEX files, `.so` libraries, or `.ko` modules are included or tracked.

---

## Devices (`devices/`)

Each target ROM has its own standalone directory under `devices/` containing its screenshots, walls hit, patches, and boot status. See [docs/CROSS_VENDOR.md](docs/CROSS_VENDOR.md) for the side-by-side comparison matrix and reusable patterns.

| Device / ROM | Status |
| --- | --- |
| [OxygenOS 17 (`CPH2717` / `mt6897`)](devices/oxygenos17-cph2717/README.md) | **Done** (`User 0` `RUNNING_UNLOCKED`, live upright GTK apps) |
| [Xiaomi HyperOS 4.0 (`lapis` / `mt6878`)](devices/hyperos4-lapis/README.md) | **Done** (`sys.boot_completed=1`, upright Home & Settings in GTK) |
| [Samsung One UI (`SM-A066B` / `mt6835`)](devices/oneui-a066b/README.md) | **Done** (`User 0` `RUNNING_UNLOCKED`, upright Home, Lock Screen & Settings in GTK) |

---

## Shared Stack & Approach

Every major blocker between a closed-source `user/release-keys` vendor OTA and QEMU is modular and solved with tiny read-only `ext4` overlays — without modifying core `/system`, `/vendor`, `/system_ext`, `/product`, or `/odm` EROFS images:

- **Kernel & VirtIO:** Cuttlefish `6.18.32-android17` GKI kernel + matched `virtio*.ko` and `system_heap.ko` modules (`virtio-blk`, `virtio-gpu-pci,blob=on`, `virtio-tablet`, `virtio-keyboard`, `virtio-net`).
- **Display & Graphics:** `virtio-gpu` (`blob=on`, Linux `/dev/udmabuf`) + `minigbm` (`alloc` + `mapper`) + `hwc3-drm` + Cuttlefish SwiftShader Vulkan (`vulkan.pastel.so`), rendered live in native `-display gtk`.
- **TEE-less Boot:** Cuttlefish Rust `keymint-nonsecure` (and `gatekeeper-nonsecure` where required) + minimal `vold` `fscrypt_*` bypass on unencrypted `/data`.
- **SELinux Enforcing (`1`):** Surgical `avtab` `execmem` patch in `precompiled_sepolicy` for SwiftShader's LLVM JIT, plus standard `vendor_service_contexts` labels (`mapper/minigbm`, `ISharedSecret/gatekeeper`).
- **Keep-Alive:** `write /sys/power/wake_lock qemu_keepalive` and `write /sys/power/autosleep off` in `on early-init` to prevent guest PM suspend from turning off `virtio-gpu` output.

---

## Host Prerequisites

```bash
sudo apt install qemu-system-arm e2fsprogs erofs-utils binutils python3
# Required after every host reboot for high-resolution virtio-gpu blob=on buffers (default list_limit=1024 fails >4 MiB blobs):
echo 16384 | sudo tee /sys/module/udmabuf/parameters/list_limit
```

> **Host tips:**
> - On `16 GiB` RAM laptops, prefer **`-m 6144 -smp 4 -tb-size=512`** (with sufficient swap) over `8192 / 8 / 1024` to avoid host memory pressure/freezes and reduce TCG thread contention.
> - Do **not** press `Ctrl-C` inside a terminal attached to `-serial stdio` — it sends `SIGINT` straight to QEMU. Close the GTK window or run `reboot -p` inside Android instead.
> - Avoid running full `logcat -d` dumps over serial consoles under TCG; use targeted queries instead.

### Running on ARM64 Hosts (KVM / HVF)

On ARM64 hosts, replace `-accel tcg,thread=multi,tb-size=1024 -cpu cortex-a76` with hardware virtualization to remove ARM64→x86_64 translation overhead (untested on this setup so far):

- **ARM64 Linux (KVM):** `-machine virt,gic-version=3,memory-backend=mem -accel kvm -cpu host`. Linux `memfd` + `/dev/udmabuf` (`list_limit=16384`) work the same way.
- **Apple Silicon macOS (HVF):** `-accel hvf -cpu host`. Drop `blob=on` (no Linux `/dev/udmabuf`) or switch to a `rutabaga`/alternative display backend.

---

## Tools Used

| Tool | Role |
| --- | --- |
| **`qemu-system-aarch64`** (`-accel tcg,thread=multi,tb-size=1024`) | Emulated ARM64 `cortex-a76` with NVMe/`virtio-blk`, `virtio-gpu` (`blob=on`), input, networking, and `-display gtk`. |
| **Pure Python (`struct`, `zlib`, `hashlib`)** | OTA `payload.bin` extraction, `liblp` v10.2 `super.img` + GPT construction, ELF `DT_NEEDED`/`.dynstr` patching, ARM64 instruction patches, and `precompiled_sepolicy` edits. |
| **`erofs-utils` (`fsck.erofs`)** | Extracts individual directories from read-only EROFS partitions. |
| **`e2fsprogs` (`mkfs.ext4`, `debugfs`, `e2fsck`)** | Builds and edits `ext4` overlay images with exact modes/UID/GID and NUL-terminated `security.selinux` xattrs. |
| **`binutils` (`readelf`, `nm`)** | Audits `DT_NEEDED`, `.dynstr` slack space, and symbol resolution. |
| **Cuttlefish Android 37** | Supplies `cf_Image` (`6.18.32`), matched `.ko` modules, `vulkan.pastel.so`, `hwc3-drm`, `minigbm`, `libdmabufheap.so`, `keymint-nonsecure`, and `gatekeeper-nonsecure`. |
| **`/dev/udmabuf` (Linux host)** | Backs `virtio-gpu-pci,blob=on` zero-copy/shared blob buffers. |

---

## Repository Structure

```text
.
├── README.md                          # Project overview (vendor-agnostic)
├── LICENSE
├── .gitignore
├── configs/                           # Shared virtio-gpu / minigbm configs
│   ├── allocator-minigbm.rc
│   └── mapper.minigbm.xml
├── devices/                           # Standalone per-device docs & screenshots
│   ├── oxygenos17-cph2717/
│   ├── hyperos4-lapis/
│   └── oneui-a066b/
├── docs/                              # Cross-vendor guides & porting references
│   ├── BLUEPRINT.md
│   ├── BREAKTHROUGHS.md
│   ├── CROSS_VENDOR.md
│   ├── PROGRESSION.md
│   └── images/
└── scripts/                           # Shared surgical patchers & launchers
    ├── patch_minigbm_dt_needed.py
    ├── patch_minigbm_lock.py
    ├── patch_sepolicy_execmem.py
    ├── run_oxygenos17_gui.sh
    └── run_oxygenos17_snap.sh
```
