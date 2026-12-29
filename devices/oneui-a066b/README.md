# Samsung One UI (`SM-A066B` / `mt6835`)

Target: **Samsung Galaxy A06 5G (`SM-A066B`, CSC `INS`)** — `A066BXXS9DZK2`, Android 17 (`meta_OS17`), MediaTek `mt6835`, vendor SDK 37, non-A/B.

**Status:** Fully extracted, patched, pre-flight audited, built, and `e2fsck -fn` verified (**not booted yet**). Waiting until HyperOS 4.0 is completed before first boot.

## Key Details

| Item | Value |
| --- | --- |
| Partitioning | Non-A/B (no `_a`/`_b`, no `slotselect`), separate `odm`, `prism` + `optics` |
| Stock kernel | `6.18.21-android17-5-p616b66b-abogkiA066BXXS9DZK2-4k` (staged Cuttlefish `6.18.32`) |
| Vendor SDK | SDK 37 |
| `vold` | Stripped (`0x9a2b4`, `0x9a584`, `0x9a9e8` → `movz w0, #1` via `.eh_frame`) |
| `precompiled_sepolicy` | `/odm/etc/selinux/` (`execmem` 3-for-3 unmodified) |
| Local boot dir | `/home/xlr8abhi/github/mtkclient/devices/A066B/qemu_boot/` (untracked) |
| Launcher | `run_samsung_gui.sh` (ADB port `5557`) |

## Staged Overlays & Pre-Flight Fixes

- `full_disk.img`, `metadata_vintf.img`, `userdata_plain.img` (real `/user/0` dir + 4 `/data/*.so` display libs)
- `vnd_vintf.img` (`mapper.minigbm.xml`)
- `odm_etc_selinux.img` (`precompiled_sepolicy.patched`)
- `sys_etc_init.img` (33 `encryption=` → `encryption=None`, `/data/data → /data/user/0` bind mount, `skiavk`/`vulkan`/`angle`/`nobootanimation=1`)
- `sys_bin_novdc.img` (`vold_patched`, 132-byte static ELF `vdc` stub, `hwc3-drm`)
- `vnd_etc_init.img` (29 Samsung/TEEgris/Knox/VaultKeeper `.rc` files disabled)
- `vnd_lib64_hw.img` (`mt6835/mapper.mediatek.so` → `mapper.minigbm.so`, `a2.so`, `m.so`, `c`, `vulkan.pastel.so`, `keymint-nonsecure`, `minigbm-alloc`, `hwc3_libs/`, `minigbm_libs/`)
- **Pre-flight fixes applied from HyperOS bring-up:**
  - `sx_etc_init.img` (`vdk` → `/system_ext/etc/init`): patched 40 `encryption=` / bare `mkdir /data/<top>` lines (`0` remaining).
  - `vnd_etc_selinux.img` (`vdl` → `/vendor/etc/selinux`): added `mapper/minigbm u:object_r:hal_graphics_mapper_service:s0` to `vendor_service_contexts` (`A066B` only had `mapper/mediatek` and `mapper/powervr`).
  - Updated `fstab.mt6835` in `cf_6.18_virtio_samsung_ramdisk.cpio` and `run_samsung_gui.sh` (`vd10`/`vd11`, `bash -n` OK).

## Watch Items for First Boot

- `vendor/etc/vintf/manifest.xml` declares `android.hardware.security.keymint` v2 + `vendor.samsung.hardware.keymint` v2 (`mdfpp` / `ISehKeyMintExtension`).
- Watch for `gatekeeperd` waiting on `android.hardware.gatekeeper.IGatekeeper/default` — apply the same `gatekeeper-nonsecure` + `ISharedSecret/gatekeeper` fix discovered on HyperOS if needed.
- Consider adding `service.sf.prime_shader_cache=0` (and `vendor.debug.sf.wdthreshold` if present) if `SurfaceFlinger::bootFinished()` stalls in SwiftShader LLVM JIT.
