# Reusable Blueprint for Booting Closed-Source Stock Android OTAs on QEMU

Most modern Android OTAs (OxygenOS, ColorOS, HyperOS, One UI, Nothing OS, Realme UI) share the same GKI + APEX + Treble architecture. Here is the minimal, repeatable checklist to bring another vendor's `user/release-keys` OTA to a live QEMU GTK window on `x86_64` Linux:

## 1. Extract Without Unpacking Everything
- Check if `payload.bin` is stored uncompressed inside the OTA zip (`CrAU` v2). Stream/extract `boot`, `init_boot`, `vendor_boot`, `system`, `vendor`, `system_ext`, `product`, `odm`, and any vendor overlay partitions (`my_*`, `mi_ext`, `optics`, `prism`, etc.).
- Build a valid `liblp` v10.2 `super.img` + GPT disk with all logical partition entries present (even dummy entries for unused `*_dlkm_a` partitions so `vold` / `liblp` stays happy).

## 2. Swap to a `virtio`-Capable GKI Kernel
- Vendor GKI kernels omit `virtio_blk`, `virtio_gpu`, `virtio_net`, and `virtio_input`, and vendor `.ko` modules often execute `SMC #0` (no EL3/ATF in QEMU).
- Pull a matching-ABI Cuttlefish `Image` + `.ko` modules (`virtio_blk`, `virtio-gpu`, `virtio_input`, `virtio_net`, `virtio-rng`, `system_heap`, `failover`, `net_failover`, `virtio_pci*`, `virtio_dma_buf`).
- Keep `full_disk.img` on one NVMe controller and mount all overlay `ext4` images over deterministic `virtio-blk-pci` (`vda..vdk`).

## 3. Use Read-Only `ext4` Overlay Mounts (Never Repack EROFS)
- Mount tiny `ext4` images in `first_stage_ramdisk/fstab.<hw>` over `/metadata`, `/odm/etc/vintf/manifest`, `/system/etc/init`, `/system/bin`, `/system_ext/etc/init`, `/vendor/etc/init`, `/odm/etc/init`, `/product/etc/init`, `/vendor/lib64/hw`, and `/odm/etc/selinux`.
- Always stamp exact `mode`, `uid`, `gid`, and **NUL-terminated** `security.selinux` xattrs (`debugfs -w`), including symlinks, and validate every image with `e2fsck -fn`.
- Keep `/data/user/0` as a **real directory** (`0771`, `1000:1000`, `u:object_r:system_data_file:s0\0`) — never a symlink — and add `mount none /data/data /data/user/0 bind` before `mount none /data/user /data_mirror/data_ce/null bind rec` in `/system/etc/init/hw/init.rc` (since bypassing `vold`'s `fscrypt_prepare_user_storage` skips that bind mount, and `plat_sepolicy.cil` denies `zygote` `lnk_file { read }` on `system_data_file`).

## 4. Bypass Hardware TEE / FBE Cleanly
- Mount an unencrypted `ext4` `userdata_plain.img` (**at least `4 GiB`** sparse so tombstones/caches don't cause `SQLiteFullException`).
- Replace `encryption=Require...` / `fileencryption=...` with `encryption=None` across `*/etc/init/*.rc`.
- Stub `/system/bin/vdc` (only if needed early) and swap in Cuttlefish's Rust `keymint-nonsecure`.
- Patch the 3 `bl fscrypt_*` calls inside `/system/bin/vold` (`set_ce_key_protection`, `unlock_ce_storage`, `prepare_user_storage`) to `movz w0, #1`.
- Add `androidboot.fake_battery=1` on the cmdline to avoid 0%-battery auto-shutdown.

## 5. Bring Up Live Graphics (`SwiftShader` + `hwc3-drm` + `minigbm` + `virtio-gpu`)
1. Copy Cuttlefish `vulkan.pastel.so`, `hwc3-drm`, `minigbm-alloc`, `mapper.minigbm.so`, and matching `libc++.so` (`libcp2.so`) / `libdmabufheap.so` into `/vendor/lib64/hw`.
2. Patch `DT_NEEDED` to absolute `/vendor/lib64/hw/...` paths (Bionic ignores `LD_LIBRARY_PATH` in restricted namespaces).
3. Declare `<hal format="native"><name>mapper</name><version>5.0</version><interface><instance>minigbm</instance></interface></hal>` in `/odm/etc/vintf/manifest/mapper.minigbm.xml`.
4. NOP the non-CPU-usage `lock()` rejection in `cros_gralloc_driver::lock()` so SwiftShader can map GPU-only buffers.
5. Enable `execmem` (`0x02000000`) for `surfaceflinger`, `bootanim`, and `system_server` (plus any app domain missing it) inside `precompiled_sepolicy`.
6. Launch QEMU with `-machine virt,memory-backend=mem -object memory-backend-memfd,id=mem,size=8192M,share=on -device virtio-gpu-pci,xres=1080,yres=2400,blob=on,hostmem=256M -display gtk,zoom-to-fit=on`.
7. Raise host `/sys/module/udmabuf/parameters/list_limit` to `16384` so `1080x2400` blobs don't hit `UDMABUF_CREATE_LIST: Invalid argument`.

## 6. TCG Stability & Speed
- Use `-accel tcg,thread=multi,tb-size=1024 -smp 8 -m 8192`.
- To enable QEMU `savevm`/`loadvm` snapshots, put `full_disk.img` on read-only `virtio-blk-pci` instead of `nvme` (QEMU `11.0.3` marks `nvme` non-migratable) and wrap writable `metadata`/`userdata` raw images in thin `qcow2` overlays.
- Add `setprop ro.hw_timeout_multiplier 10` in `on early-init` to prevent false Watchdog kills.
- Disable crashing unused hardware HALs (`agpsd`, `mnld`, `camerahalserver`, `mobicore`, `fuelgauged`, `ir-default`) via `disabled` + `oneshot`.
- Set `pm.dexopt.{first-boot,boot-after-ota,boot-after-mainline-update}=skip` to avoid slow `dex2oat64` during bring-up.
- Silence kernel console spam with `loglevel=0 quiet` on the cmdline.
