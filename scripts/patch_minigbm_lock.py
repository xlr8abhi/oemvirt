#!/usr/bin/env python3
"""Patch cros_gralloc_driver::lock() in Cuttlefish libminigbm_gralloc.so (m.so).

SwiftShader (GaneshVkRenderEngine) calls Gralloc5::lock() on GPU-only buffers
(usage: 768 = GPU_TEXTURE | GPU_RENDER_TARGET). Minigbm rejects that at 0x16bb0
with `cbz w8, 0x16c08` -> "Attempted to lock() a buffer that was not allocated
with a BufferUsage::CPU_* usage."

Replacing that single 4-byte instruction with ARM64 NOP (0xd503201f) lets
SwiftShader proceed cleanly to drv_bo_map().
"""
import struct
import sys

PATCH_OFFSET = 0x16BB0
EXPECTED_INSN = 0x340002C8  # cbz w8, 0x16c08
ARM64_NOP = 0xD503201F


def main():
    if len(sys.argv) != 3:
        sys.exit(f"Usage: {sys.argv[0]} <input_mg_d.so> <output_mg_d_lock.so>")
    buf = bytearray(open(sys.argv[1], "rb").read())
    old = struct.unpack_from("<I", buf, PATCH_OFFSET)[0]
    if old != EXPECTED_INSN:
        sys.exit(f"Unexpected instruction at 0x{PATCH_OFFSET:x}: 0x{old:08x} (expected 0x{EXPECTED_INSN:08x})")
    struct.pack_into("<I", buf, PATCH_OFFSET, ARM64_NOP)
    open(sys.argv[2], "wb").write(buf)
    print(f"Patched 0x{PATCH_OFFSET:x}: 0x{old:08x} -> 0x{ARM64_NOP:08x} (NOP)")


if __name__ == "__main__":
    main()
