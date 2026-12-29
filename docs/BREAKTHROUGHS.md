# Timeline of Major Breakthroughs & Pivot Points

Most engineers assume a **closed-source, `user/release-keys` Android 17 vendor OTA** (no source code, no vendor tree, no hardware TEE, no Mali GPU, no EL3/ATF, SELinux enforcing) **cannot boot on QEMU on an `x86_64` PC**.

That assumption almost stopped this project several times. Below are the exact **pivot points** where a "hard impossible wall" turned out to be a small, surgical problem — and the single realization or patch that unlocked the next stage.

---

## Visual Timeline

```mermaid
flowchart TD
    A["Stage 1: Kernel Panic @ 0.84s<br/>(no default fstab)"] --> B["Stage 2: SMC #0 Crash @ 1.22s<br/>(no EL3 / ATF for vendor .ko)"]
    B -->|"Pivot 1: Strip .ko"| C["Stage 3: OxygenOS 17 Recovery<br/>(userspace alive!)"]
    C -->|"Pivot 2: Pure-Python liblp +<br/>38 real adb VINTF XMLs"| D["Stage 4: Normal Boot + SELinux Enforcing<br/>(dm-0..dm-17 mounted)"]
    D -->|"Pivot 3: Overlay ext4s +<br/>3-insn vold patch + Rust keymint"| E["Stage 5: zygote64 & system_server<br/>(NO EROFS repack, NO TEE)"]
    E -->|"Pivot 4: SwiftShader + hwc3-drm +<br/>precompiled_sepolicy execmem"| F["Stage 6: First UI Frame &<br/>1080x2400 Home Screen (6.1.172)"]
    F -->|"Pivot 5: Swap to 6.18.32 +<br/>virtio-gpu + minigbm (1-insn NOP)"| G["Stage 7: Live Native GTK Window<br/>(Settings & Clock upright!)"]
    G -->|"Pivot 6: Visual forensics on<br/>diagonal scanlines"| H["Mid-Frame SwiftShader<br/>2-Triangle Scanout Race Explained"]
```

---

## The 7 Pivot Points

### 1. "Vendor kernel modules need TrustZone / EL3" → Strip them (`nomods`)
- **What looked impossible:** `aee_hangdet.ko` immediately crashed at `1.225s` executing ARM64 `SMC #0` (`0xc200053a`), because QEMU has no MediaTek ATF / EL3 firmware.
- **The pivot:** Instead of emulating MediaTek Secure Monitor calls, **strip `/lib/modules/*` from the ramdisk**.
- **Result:** Reached real **OxygenOS 17 recovery userspace** — proving userspace would run if we gave it storage and configs.

### 2. "You can't fake a modern Android dynamic partition + VINTF stack" → Pure-Python `liblp` + real XMLs
- **What looked impossible:** Android 17 `init` and `vold` refuse to mount partitions unless `super.img` matches exact `liblp` v10.2 metadata and `/odm/etc/vintf/manifest/` passes strict HAL checks.
- **The pivot:** Write a small Python script to emit a real `liblp` v10.2 `super.img` (all 18 logical entries) on a GPT disk, and pull the **38 real VINTF XMLs** straight from live `CPH2717` hardware via `adb`.
- **Result:** `dm-0..dm-17` mounted as real `logical,slotselect,first_stage_mount`, with **SELinux enforcing (`1`)** intact.

### 3. "Never repack read-only EROFS images, and TEE kills `/data`" → Tiny `ext4` overlays + 3-instruction `vold` patch
- **What looked impossible:** Stock `vendor.keymint-trustonic` fails with `-49` (no `/dev/mobicore`), so Android refuses to decrypt or initialize `/data`. Repacking multi-GB vendor EROFS images after every test would take forever.
- **The pivot:**
  1. Never touch the core EROFS images — mount **tiny read-only `ext4` overlays** directly over `/system/bin`, `*/etc/init`, `/odm/etc/vintf/manifest`, `/vendor/lib64/hw`, and `/odm/etc/selinux` via `fstab`.
  2. Drop in Cuttlefish's Rust `keymint-nonsecure` and flip **3 `bl fscrypt_*` calls** inside `/system/bin/vold` (`0x8400c`, `0x8484c`, `0x84a94`) to `movz w0, #1` (`0x52800020`).
- **Result:** `218` live services, `zygote64` preloaded cleanly, **`system_server` booted** — and SELinux never got turned off.

### 4. "No Mali GPU = no UI on Android 17" → Cuttlefish SwiftShader + binary `sepolicy` `execmem`
- **What looked impossible:** Stock `vulkan.mali.so` cannot talk to nonexistent Mali silicon, and software Vulkan (`SwiftShader`) needs writable+executable memory (`execmem`) for its LLVM JIT — which SELinux enforcing blocks.
- **The pivot:** Swap in Cuttlefish's **SwiftShader (`vulkan.pastel.so`)** + **`hwc3-drm`**, and surgically flip **one bit** (`0x02000000`, `execmem`) inside `precompiled_sepolicy`'s binary `avtab` for `surfaceflinger`, `bootanim`, and (later) `system_server`.
- **Result:** `sys.boot_completed=1`, `434` live Binder/AIDL services, **`469` packages**, and our first real rendered **`1080x2400` OxygenOS 17.0.1 Home Screen** on `6.1.172` with **`0` `FATAL EXCEPTION`s**!

### 5. "The stock kernel has no `virtio-gpu` — we're stuck headless forever" → Kernel swap to Cuttlefish `6.18.32`
- **What looked impossible:** The OnePlus `6.1.172` kernel intentionally omits `virtio_blk`, `virtio_gpu`, `virtio_input`, and `virtio_net`, so we could only grab screenshots via `screencap` instead of seeing a live interactive window.
- **The pivot:** Boot the unmodified OxygenOS 17 userspace on Cuttlefish's **`6.18.32-android17`** kernel + 12 matched `.ko` modules, putting `full_disk.img` on NVMe and all 11 overlay `ext4`s on deterministic `virtio-blk-pci` (`vda..vdk`).
- **Result:** Real `virtio-gpu-pci`, `virtio-tablet-pci`, `virtio-keyboard-pci`, and `virtio-net-pci` attached cleanly to the exact same OxygenOS 17 userspace.

### 6. "Silent `Gralloc5` + `SurfaceFlinger` crashes under `minigbm`" → Namespace paths, VINTF, `.dynstr` relocation, and a 1-instruction NOP
- **What looked impossible:** Moving to `virtio-gpu` hit **four stacked blockers** in a row:
  1. `minigbm-alloc` failed to find `libcp2.so` (Bionic's restricted `default` namespace ignores `LD_LIBRARY_PATH`).
  2. `Gralloc5: Failed to load mapper.minigbm.so` failed *silently* (`AServiceManager_openDeclaredPassthroughHal` checks VINTF before `dlopen`).
  3. `m.so` crashed looking for `_ZN15BufferAllocatorD1Ev` (missing from VNDK v34 `libdmabufheap.so`).
  4. `SurfaceFlinger` `SIGABRT`ed because `cros_gralloc_driver::lock()` refuses to lock GPU-only (`usage: 768`) buffers for SwiftShader.
- **The pivot:**
  1. Rewrite `DT_NEEDED` in all 6 `minigbm` `.so` files to absolute `/vendor/lib64/hw/{c,a2.so,d}` paths.
  2. Declare `<hal format="native"><name>mapper</name><version>5.0</version>...` in `odm_vintf.img`.
  3. Relocate Cuttlefish `libdmabufheap.so`'s `.dynstr` into `PT_LOAD[2]` zero padding (`0x11800`) to supply `_ZN15BufferAllocatorD1Ev`.
  4. **1-instruction NOP** at offset `0x16bb0` (`0x340002c8` `cbz` → `0xd503201f` `nop`) inside `m.so`.
- **Result:** Full-color **OxygenOS 17.0.1 `Settings` and `Clock` rendered LIVE inside the native QEMU GTK window**!

### 7. "Why is there a diagonal black-stripe glitch during transitions?" → Zero-copy mid-rasterization caught on camera
- **What looked mysterious:** While switching from `Settings` to `Clock`, crisp horizontal black scanlines appeared — cut off along an exact **top-right → bottom-left diagonal**.
- **The visual proof (3 sequential frames):**
  - Frame 1 ([`gtk_glitch_mid_frame.png`](images/gtk_glitch_mid_frame.png)): Top-left triangle partially filled with white horizontal scanlines; bottom-right triangle still completely black.
  - Frame 2 ([`gtk_glitch_clock_splash.png`](images/gtk_glitch_clock_splash.png), `04:37`): White Clock splash + bottom pill drawn; only **4 black scanlines** remain inside that exact bottom-right triangle.
  - Frame 3 ([`gtk_clock_live.png`](images/gtk_clock_live.png), `04:38`): **Completely clean, upright, pixel-perfect Clock app!**
- **Why it happens:** A fullscreen quad in Vulkan/SwiftShader is rasterized as **two triangles meeting along the diagonal**. Because `virtio-gpu` (`blob=on` + `/dev/udmabuf`) shares raw framebuffer pages straight with QEMU's GTK display without a blocking sync fence, slow `x86_64` TCG frame times widen the race window enough to **literally photograph SwiftShader filling triangle 1 and triangle 2 row by row**.

---

## Why This Matters

Once you realize **"impossible closed-source ROM"** is really just **7 small, separable boundary problems** (`EL3 .ko`, `liblp`/VINTF, `FBE`/`vold`, `SwiftShader` + `execmem`, `virtio` kernel, `Gralloc5` namespaces/lock, and host `udmabuf` `list_limit=16384`), the same playbook generalizes straight to **HyperOS, ColorOS, Realme UI, One UI, Nothing OS**, and other ARM64 vendor OTAs.

See [PROGRESSION.md](PROGRESSION.md) for the raw stage-by-stage technical log and [BLUEPRINT.md](BLUEPRINT.md) for the reusable checklist.
