#!/usr/bin/env bash
set -euo pipefail

BASE="/home/xlr8abhi/github/mtkclient/devices/CPH2717/qemu_boot"

# Share lock file with run_oxygenos17_gui.sh so both never run simultaneously
exec 9>"$BASE/.lock"
flock -n 9 || { echo "VM already running" >&2; exit 1; }

# Ensure thin qcow2 overlays exist (base raw images stay untouched)
[[ -f "$BASE/metadata_vintf_snap.qcow2" ]] || qemu-img create -f qcow2 -b "$BASE/metadata_vintf.img" -F raw "$BASE/metadata_vintf_snap.qcow2"
[[ -f "$BASE/userdata_plain_snap.qcow2" ]] || qemu-img create -f qcow2 -b "$BASE/userdata_plain.img" -F raw "$BASE/userdata_plain_snap.qcow2"

EXTRA_ARGS=()
if [[ -n "${LOADVM:-}" ]]; then
  EXTRA_ARGS+=(-loadvm "$LOADVM")
fi

exec qemu-system-aarch64 \
  -machine virt,memory-backend=mem -object memory-backend-memfd,id=mem,size=8192M,share=on -accel tcg,thread=multi,tb-size=1024 -cpu cortex-a76 -m 8192 -smp 8 \
  -drive file="$BASE/metadata_vintf_snap.qcow2",format=qcow2,if=none,id=vd0 -device virtio-blk-pci,drive=vd0 \
  -drive file="$BASE/odm_vintf.img",format=raw,readonly=on,if=none,id=vd1 -device virtio-blk-pci,drive=vd1 \
  -drive file="$BASE/userdata_plain_snap.qcow2",format=qcow2,if=none,id=vd2 -device virtio-blk-pci,drive=vd2 \
  -drive file="$BASE/sys_etc_init.img",format=raw,readonly=on,if=none,id=vd3 -device virtio-blk-pci,drive=vd3 \
  -drive file="$BASE/sys_bin_novdc.img",format=raw,readonly=on,if=none,id=vd4 -device virtio-blk-pci,drive=vd4 \
  -drive file="$BASE/sx_etc_init.img",format=raw,readonly=on,if=none,id=vd5 -device virtio-blk-pci,drive=vd5 \
  -drive file="$BASE/vnd_etc_init.img",format=raw,readonly=on,if=none,id=vd6 -device virtio-blk-pci,drive=vd6 \
  -drive file="$BASE/odm_etc_init.img",format=raw,readonly=on,if=none,id=vd7 -device virtio-blk-pci,drive=vd7 \
  -drive file="$BASE/vnd_lib64_hw.img",format=raw,readonly=on,if=none,id=vd8 -device virtio-blk-pci,drive=vd8 \
  -drive file="$BASE/odm_etc_selinux.img",format=raw,readonly=on,if=none,id=vd9 -device virtio-blk-pci,drive=vd9 \
  -drive file="$BASE/prod_etc_init.img",format=raw,readonly=on,if=none,id=vd10 -device virtio-blk-pci,drive=vd10 \
  -drive file="$BASE/full_disk.img",format=raw,readonly=on,if=none,id=vd11 -device virtio-blk-pci,drive=vd11 \
  -device virtio-gpu-pci,xres=1080,yres=2400,blob=on,hostmem=256M \
  -device virtio-tablet-pci \
  -device virtio-keyboard-pci \
  -device virtio-net-pci,netdev=n0 -netdev user,id=n0,hostfwd=tcp::5555-:5555 \
  -display gtk,zoom-to-fit=on \
  -monitor "unix:$BASE/snap_mon.sock,server,nowait" \
  -serial stdio \
  -no-reboot \
  "${EXTRA_ARGS[@]}" \
  -kernel "$BASE/cf_Image" \
  -initrd "$BASE/cf_6.18_virtio_heap_ramdisk.cpio" \
  -append "console=ttyAMA0 earlycon=pl011,0x9000000 rdinit=/init androidboot.hardware=mt6897 androidboot.slot_suffix=_a androidboot.boot_devices=4010000000.pcie androidboot.force_normal_boot=1 androidboot.veritymode=disabled androidboot.prjname=24891 androidboot.product.hardware.sku=24891 androidboot.fake_battery=1 loglevel=0 quiet"
