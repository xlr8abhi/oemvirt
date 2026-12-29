# Timeline of Major Breakthroughs & Pivot Points

Bringing a closed-source, `user/release-keys` Android 17 vendor OTA (no source code, no vendor tree, no hardware TEE, no Mali GPU, no EL3/ATF, SELinux enforcing) up on QEMU on an x86_64 PC broke down into 7 concrete pivot points. Below is each blocker and the change that unlocked the next stage.

---

## Visual Timeline

```mermaid
flowchart TD
    A["Stage 1: Kernel Panic @ 0.84s<br/>(no default fstab)"] --> B["Stage 2: SMC #0 Crash @ 1.22s<br/>(no EL3 / ATF for vendor .ko)"]
    B -->|"Pivot 1: Strip .ko"| C["Stage 3: OxygenOS 17 Recovery<br/>(userspace alive)"]
    C -->|"Pivot 2: Pure-Python liblp +<br/>38 real adb VINTF XMLs"| D["Stage 4: Normal Boot + SELinux Enforcing<br/>(dm-0..dm-17 mounted)"]
    D -->|"Pivot 3: Overlay ext4s +<br/>3-insn vold patch + Rust keymint"| E["Stage 5: zygote64 & system_server<br/>(no EROFS repack, no TEE)"]
    E -->|"Pivot 4: SwiftShader + hwc3-drm +<br/>precompiled_sepolicy execmem"| F["Stage 6: First UI Frame &<br/>1080x2400 Home Screen (6.1.172)"]
    F -->|"Pivot 5: Swap to 6.18.32 +<br/>virtio-gpu + minigbm (1-insn NOP)"| G["Stage 7: Live Native GTK Window<br/>(Settings & Clock upright)"]
    G -->|"Pivot 6: Visual forensics on<br/>diagonal scanlines"| H["Mid-Frame SwiftShader<br/>2-Triangle Scanout Race"]
```

---

## The 7 Pivot Points

### 1. Strip vendor kernel modules (`nomods`)
- Blocker: `aee_hangdet.ko` crashed at `1.225s` executing ARM64 `SMC #0` (`0xc200053a`), because QEMU has no MediaTek ATF / EL3 firmware.
- Pivot: strip `/lib/modules/*` from the ramdisk instead of emulating MediaTek Secure Monitor calls.
- Result: reached OxygenOS 17 recovery userspace.

### 2. Pure-Python `liblp` + real VINTF XMLs
- Blocker: Android 17 `init` and `vold` refuse to mount partitions unless `super.img` matches `liblp` v10.2 metadata and `/odm/etc/vintf/manifest/` passes HAL checks.
- Pivot: emit a valid `liblp` v10.2 `super.img` (all 18 logical entries) on a GPT disk from Python, and pull the 38 real VINTF XMLs from live `CPH2717` hardware via `adb`.
- Result: `dm-0..dm-17` mounted as real `logical,slotselect,first_stage_mount`, with SELinux enforcing (`1`).

### 3. Tiny `ext4` overlays + 3-instruction `vold` patch
- Blocker: stock `vendor.keymint-trustonic` returns `-49` (no `/dev/mobicore`), so Android refuses to decrypt or initialize `/data`. Repacking multi-GB vendor EROFS images after each edit would be painfully slow.
- Pivot:
  1. Leave the core EROFS images untouched and mount tiny read-only `ext4` overlays over `/system/bin`, `*/etc/init`, `/odm/etc/vintf/manifest`, `/vendor/lib64/hw`, and `/odm/etc/selinux` via `fstab`.
  2. Drop in Cuttlefish's Rust `keymint-nonsecure` and flip 3 `bl fscrypt_*` calls inside `/system/bin/vold` (`0x8400c`, `0x8484c`, `0x84a94`) to `movz w0, #1` (`0x52800020`).
- Result: `218` live services, `zygote64` preloaded cleanly, `system_server` booted, SELinux still enforcing.

### 4. Cuttlefish SwiftShader + binary `sepolicy` `execmem`
- Blocker: stock `vulkan.mali.so` has no Mali silicon to talk to, and SwiftShader needs writable+executable memory (`execmem`) for its LLVM JIT — which SELinux enforcing blocks.
- Pivot: swap in Cuttlefish's SwiftShader (`vulkan.pastel.so`) + `hwc3-drm`, and flip one bit (`0x02000000`, `execmem`) in `precompiled_sepolicy`'s binary `avtab` for `surfaceflinger`, `bootanim`, and (later) `system_server`.
- Result: `sys.boot_completed=1`, `434` live Binder/AIDL services, `469` packages, and a rendered `1080x2400` OxygenOS 17.0.1 Home Screen on `6.1.172` with `0` `FATAL EXCEPTION`s.

### 5. Swap to Cuttlefish `6.18.32` for `virtio-gpu`
- Blocker: the OnePlus `6.1.172` kernel omits `virtio_blk`, `virtio_gpu`, `virtio_input`, and `virtio_net`, limiting output to headless `screencap`.
- Pivot: boot the OxygenOS 17 userspace on Cuttlefish's `6.18.32-android17` kernel + 12 matched `.ko` modules, keeping `full_disk.img` on NVMe and the 11 overlay `ext4`s on deterministic `virtio-blk-pci` (`vda..vdk`).
- Result: `virtio-gpu-pci`, `virtio-tablet-pci`, `virtio-keyboard-pci`, and `virtio-net-pci` attached cleanly to the same userspace.

### 6. `minigbm` namespaces, VINTF, `.dynstr` relocation, and a 1-instruction NOP
- Blocker: moving to `virtio-gpu` hit four stacked issues:
  1. `minigbm-alloc` could not find `libcp2.so` (Bionic's restricted `default` namespace ignores `LD_LIBRARY_PATH`).
  2. `Gralloc5: Failed to load mapper.minigbm.so` failed silently (`AServiceManager_openDeclaredPassthroughHal` checks VINTF before `dlopen`).
  3. `m.so` crashed looking for `_ZN15BufferAllocatorD1Ev` (missing from VNDK v34 `libdmabufheap.so`).
  4. `SurfaceFlinger` aborted because `cros_gralloc_driver::lock()` rejects GPU-only (`usage: 768`) buffers for SwiftShader.
- Pivot:
  1. Rewrite `DT_NEEDED` in all 6 `minigbm` `.so` files to absolute `/vendor/lib64/hw/{c,a2.so,d}` paths.
  2. Declare `<hal format="native"><name>mapper</name><version>5.0</version>...` in `odm_vintf.img`.
  3. Relocate Cuttlefish `libdmabufheap.so`'s `.dynstr` into `PT_LOAD[2]` zero padding (`0x11800`) to supply `_ZN15BufferAllocatorD1Ev`.
  4. NOP offset `0x16bb0` (`0x340002c8` `cbz` → `0xd503201f` `nop`) inside `m.so`.
- Result: full-color OxygenOS 17.0.1 `Settings` and `Clock` rendered live inside the native QEMU GTK window (after raising host `udmabuf` `list_limit=16384` and growing `userdata_plain.img` to `4 GiB`).

### 7. Diagonal black-stripe glitch diagnosis
- Symptom: while switching from `Settings` to `Clock`, crisp horizontal black scanlines appeared cut off along a top-right → bottom-left diagonal.
- Sequential frames:
  - Frame 1 ([`gtk_glitch_mid_frame.png`](images/gtk_glitch_mid_frame.png)): top-left triangle partially filled with white horizontal scanlines; bottom-right triangle still black.
  - Frame 2 ([`gtk_glitch_clock_splash.png`](images/gtk_glitch_clock_splash.png), `04:37`): white Clock splash + bottom pill drawn; 4 black scanlines remain inside the bottom-right triangle.
  - Frame 3 ([`gtk_clock_live.png`](images/gtk_clock_live.png), `04:38`): clean, upright Clock app.
- Cause: a fullscreen quad in Vulkan/SwiftShader is rasterized as two triangles meeting along the diagonal. Because `virtio-gpu` (`blob=on` + `/dev/udmabuf`) shares raw framebuffer pages directly with QEMU's GTK display without a blocking sync fence, slow x86_64 TCG frame times expose SwiftShader filling triangle 1 and triangle 2 row by row.

---

## Reusing This Elsewhere

The 7 boundary problems above (`EL3 .ko`, `liblp`/VINTF, `FBE`/`vold`, `SwiftShader` + `execmem`, `virtio` kernel, `Gralloc5` namespaces/lock, and host `udmabuf` `list_limit=16384`) generalize to HyperOS, ColorOS, Realme UI, One UI, Nothing OS, and other ARM64 vendor OTAs.

See [PROGRESSION.md](PROGRESSION.md) for the stage-by-stage technical log and [BLUEPRINT.md](BLUEPRINT.md) for the reusable checklist.
