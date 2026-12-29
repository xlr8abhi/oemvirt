# OxygenOS 17 (`CPH2717` / `mt6897`)

Target: **OnePlus `CPH2717IN` (`OP613BL1`, `prjname=24891`)** — OxygenOS `17.0.1.200(EX01)`, Android 17 (`SDK 37`, `CP2A.260605.016`), MediaTek `mt6897`, `user/release-keys`.

**Status:** Booted live with SELinux enforcing (`1`), `User 0` `RUNNING_UNLOCKED`, `emulated;0` `MOUNTED`, and upright GTK apps (**Settings**, **Clock**, **YouTube**).

## Key Details

| Item | Value |
| --- | --- |
| Partitioning | A/B (`_a`), separate `odm_a`, `my_*` overlays |
| Stock kernel | `6.1.172-android14-11-o-gf87ad508a2ff` (booted Cuttlefish `6.18.32`) |
| Vendor SDK | SDK 34 |
| `vold` | Unstripped (`0x8400c`, `0x8484c`, `0x84a94` → `movz w0, #1`) |
| `precompiled_sepolicy` | `/odm/etc/selinux/` (`execmem` 3-for-3) |
| Launcher | [`scripts/run_oxygenos17_gui.sh`](../../scripts/run_oxygenos17_gui.sh) |

## Full Logs & Writeups

- Breakthrough timeline: [`docs/BREAKTHROUGHS.md`](../../docs/BREAKTHROUGHS.md)
- Chronological wall-by-wall log: [`docs/PROGRESSION.md`](../../docs/PROGRESSION.md)
- Reusable porting guide: [`docs/BLUEPRINT.md`](../../docs/BLUEPRINT.md)

## Known Quirks

- Transient diagonal black scanlines during app transitions (SwiftShader 2-triangle rasterization race into zero-copy `udmabuf` pages under TCG).
- Post-unlock TCG CPU contention (`~690% / 800%` vCPU) can cause occasional `systemui`/`youtube` ANR restarts.
- `screencap` returns `2,052` bytes while GTK is live (`hwc3-drm` scans out `DEVICE` layers directly).
- Optional QEMU snapshot (`savevm`/`loadvm`) live cold-boot test was stopped and reverted (`full_disk.img` was `readonly=on`, blocking `Checkpoint commit`); base raw images and `run_oxygenos17_gui.sh` are untouched.
