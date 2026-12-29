# Full Progression Log: Panic → Live OxygenOS 17.0.1 GTK Window

Every real Android/MediaTek/Oplus wall we hit and how it was solved on `x86_64` Linux inside `qemu-system-aarch64` with **SELinux enforcing ON**.

## Stage 1 — `init_boot` only
- Kernel (`6.1.172-android14`) booted 4 cores cleanly; `/init` panicked at `0.842s` (`ReadDefaultFstab(): failed to find device default fstab`).
- **Fix:** Combined `vendor_boot` ramdisk fragment 0 with `init_boot` (`androidboot.hardware=mt6897`).

## Stage 2 — MediaTek `.ko` `SMC #0` crash
- Real `.ko` modules loaded (`bootprof`, `mrdump`, `aee_aed`), then `aee_hangdet.ko` crashed at `1.225s` executing ARM64 `SMC #0` (`0xc200053a`) with no EL3/ATF.
- **Fix:** Stripped `/lib/modules/*` (`nomods_ramdisk.cpio`) → reached OxygenOS 17 **recovery userspace**.

## Stage 3 — Recovery → Normal boot (`androidboot.force_normal_boot=1`)
- Fixed missing slot suffix (`androidboot.slot_suffix=_a`), built a GPT NVMe disk (since `6.1.172` lacks `virtio_blk`), injected `/dev/block/by-name/*` symlinks, and mounted `system`, `vendor`, `system_ext`, `product`, `odm`, and `metadata` as real `logical,slotselect,first_stage_mount`.
- **SELinux flipped to `enforcing=1`**.

## Stage 4 — `vold` `DM_DEV_STATUS` & VINTF manifest
- Hand-built a pure-Python **Android `liblp` v10.2** `super.img` containing all 18 logical partition entries (`dm-0..dm-17` mapped cleanly).
- Pulled all **38 real VINTF XMLs** from `/odm/etc/vintf/manifest/` on live CPH2717 via `adb` (resolving `manifest_nfc.xml -> //proc/oplus_nfc/manifest`), packed into `odm_vintf.img` with `u:object_r:vendor_configs_file:s0`.

## Stage 5 — TEE-less unencrypted `/data`
- Stock `vendor.keymint-trustonic` returned `-49` (no `/dev/mobicore` TEE).
- Mounted plain `ext4` `userdata_plain.img` at `/data`, stubbed `/system/bin/vdc`, patched `encryption=None` across all 4 `*/etc/init/*.rc` trees (plus `prod_etc_init.img` for `/data/nandswap`), cleared `vendor.all.modules.ready` and `ro.vendor.soc.model_ready`.
- Reached **`206` → `218` unique services**, **`zygote64`**, and **`surfaceflinger`**.

## Stage 6 — Live shell & `system_server`
- Fixed `fsck.erofs` ownership on `/system/bin/logd` (`0755 1036:1036`), restamped all `430` `/system/bin` entries + symlinks against `plat_file_contexts`, enabled interactive `service console /system/bin/sh` on `/dev/console`, and removed `onrestart restart zygote` from `init.hbt.rc`.
- `zygote64` completed `preloadClasses()` and forked **`system_server`**.

## Stage 7 — Software Graphics (`6.1.172`)
- Replaced `vulkan.mali.so` with Cuttlefish **SwiftShader (`vulkan.pastel.so`)** + `libcp2.so`, replaced `composer@3.2-service` with **`hwc3-drm` (`HEADLESS-MODE`)**, NOP'd `mapper.mediatek.so` `0x15d84`, redirected `ge_alloc` to a 13-instruction `memfd_create` stub, NOP'd `servicemanager` `0x10658`, and enabled `execmem` for `surfaceflinger` and `bootanim` in `precompiled_sepolicy`.
- **`SurfaceFlingerAIDL` live**, **`bootanimation` running**, `system_server` entered `ActivityManager`.

## Stage 8 — `sys.boot_completed=1` & `1080x2400` Home Screen (`6.1.172`)
- Integrated all 8 `my_*` partitions (`469` packages).
- Set `persist.graphics.egl=angle`, `debug.sf.nobootanimation=1`, `ro.hw_timeout_multiplier=10`, and restored unmodified `/system/bin/netd` + real `BpfLoader-rs`.
- Swapped in Cuttlefish Rust **`keymint-nonsecure`** + patched all 3 `vold` `fscrypt_*` calls (`0x8400c`, `0x8484c`, `0x84a94` → `movz w0, #1`).
- Added **`androidboot.fake_battery=1`** (`42%`, `42.4°C`) and disabled `agpsd`/`mnld`/`camerahalserver` crash loops.
- **Captured real UI pixels:**
  - `oxygenos17_first_frame.png` (`1024x768`, `72 KiB`, `GuidePage`, `51m25s` uptime, `0` `FATAL EXCEPTION`s)
  - `oxygenos17_home_1024.png` (`1024x768`, `645 KiB`, `OplusLauncher`)
  - `oxygenos17_home_1080x2400.png` (`1080x2400`, `1.7 MiB`, full Home Screen with clock, `AI Suggest`, icons, dock, `42%` battery)

## Stage 9 — Native Live QEMU GTK Window (`6.18.32` + `virtio-gpu` + `minigbm`)
- Swapped OnePlus `6.1.172` kernel for Cuttlefish **`cf_Image` (`6.18.32-android17`)** + 12 matched `.ko` modules (`virtio-gpu`, `virtio_input`, `virtio_net`, `virtio_blk`, `system_heap`, etc.).
- Moved the 11 overlay `ext4` images onto deterministic `virtio-blk-pci` (`vda..vdk`) with `full_disk.img` on NVMe.
- Replaced `allocator-V2-mediatek` with Cuttlefish **`minigbm-alloc` + `mapper.minigbm.so`** (fixed `drmhwc: Failed to import prime fd 15 ret=-1`).
- Patched all 6 `minigbm` `.so` files to absolute `DT_NEEDED` paths (`/vendor/lib64/hw/c`, `/vendor/lib64/hw/a2.so`, `/vendor/lib64/hw/d`) so Bionic `default` and `sphal` namespaces resolve everything cleanly.
- Relocated Cuttlefish `libdmabufheap.so` `.dynstr` into `PT_LOAD[2]` zero padding (`0x11800`) to supply `_ZN15BufferAllocatorD1Ev`.
- Added `/odm/etc/vintf/manifest/mapper.minigbm.xml` so `AServiceManager_openDeclaredPassthroughHal` accepts `"minigbm"`.
- NOP'd `cros_gralloc_driver::lock()` check at `0x16bb0` in `m.so` so SwiftShader can `lock()` GPU-only (`usage: 768`) buffers.
- Enabled `virtio-gpu-pci,xres=1080,yres=2400,blob=on,hostmem=256M` with `memory-backend-memfd,share=on` (`/dev/udmabuf`).
- Expanded `userdata_plain.img` `1 GiB` → `4 GiB` (fixed `SQLiteFullException` in `config_feature.db` and `NetworkStatsService`).
- **Confirmed live pixels rendered directly inside the native QEMU GTK window** (`NavigationBar` + full-color `Settings` app).
- Patched `system_server` `execmem` (`0x00257f7d` → `0x02257f7d`) in `precompiled_sepolicy` to stop `[anon:swiftshader_jit]` `SIGSEGV` crashes, and raised host `/sys/module/udmabuf/parameters/list_limit` from `1024` → `16384` for full `1080x2400` portrait blobs.

## Stage 10 — Upright Live Apps, Direct Boot Findings, & Glitch Forensics (`6.18.32`)
- Applied `wm density 160` on `640x783` portrait → **crisp, upright, full-color `Settings`** (`docs/images/gtk_settings_live.png`) with `0` `UDMABUF` warnings and `0` crashes (`system_server` ~1 GiB RSS, `surfaceflinger` ~148 MB RSS).
- Launched **OxygenOS 17.0.1 Clock** (`com.oneplus.deskclock/com.oplus.alarmclock.AlarmClock`) via `am start -n` → settled cleanly (`docs/images/gtk_clock_live.png`, `Alarm`, `No alarms`, blue `+`, floating pill bar).
- Identified why YouTube (`com.google.android.youtube`) didn't resolve yet: `User 0` is in Direct Boot (`State: RUNNING_LOCKED`, `ceDataInode=0`), so only Direct-Boot-aware activities (`Settings`, `Clock`, `HeyTap Cloud`) resolve until CE storage unlocks.
- Captured 3 sequential frames during Clock launch (`gtk_glitch_mid_frame.png` → `gtk_glitch_clock_splash.png` → `gtk_clock_live.png`) plus `gtk_glitch_settings_transition.png`: every glitch frame showed unwritten black horizontal scanlines along the exact **top-right → bottom-left diagonal** of a fullscreen quad — confirming a **SwiftShader 2-triangle mid-rasterization / unsynchronized zero-copy `udmabuf` scanout race** widened by slow `x86_64` TCG frame times.
- Confirmed why `screencap` returns only `2,052` bytes while GTK shows live pixels: `hwc3-drm` + `virtio-gpu` scans out `DEVICE` layer buffers straight to the GTK window, whereas `screencap` reads a separate/blank `CLIENT` path.
