#!/usr/bin/env python3
"""Enable self:process execmem (bit 25 = 0x02000000) in binary precompiled_sepolicy.

SwiftShader's LLVM JIT allocates executable anonymous memory ([anon:swiftshader_jit]).
Rather than setting SELinux permissive, this patches only the exact self:process
avtab allow entry for domains that invoke SwiftShader (e.g. surfaceflinger,
bootanim, system_server).
"""
import argparse
import struct

CLASS_PROCESS = 2
AVTAB_ALLOWED = 1
PERM_EXECMEM = 0x02000000


def find_type_id(buf, name):
    nb = name.encode()
    idx = 0
    while True:
        i = buf.find(nb, idx)
        if i == -1:
            return None
        if i >= 16:
            length, val, prim, _prop = struct.unpack_from("<IIII", buf, i - 16)
            if length == len(nb) and prim in (0, 1) and 1 <= val <= 10000:
                return val
        idx = i + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="Input precompiled_sepolicy")
    ap.add_argument("output", help="Output patched precompiled_sepolicy")
    ap.add_argument(
        "--domains",
        nargs="+",
        default=["surfaceflinger", "bootanim", "system_server"],
        help="SELinux type names to grant self:process execmem",
    )
    args = ap.parse_args()

    buf = bytearray(open(args.input, "rb").read())
    patched = 0
    for name in args.domains:
        val = find_type_id(buf, name)
        if val is None:
            print(f"MISS    {name}")
            continue
        key = struct.pack("<HHHH", val, val, CLASS_PROCESS, AVTAB_ALLOWED)
        hits = []
        idx = 0x60000
        while True:
            i = buf.find(key, idx)
            if i == -1:
                break
            hits.append((i, struct.unpack_from("<I", buf, i + 8)[0]))
            idx = i + 1
        if len(hits) != 1:
            print(f"SKIP    {name} (val={val}): {len(hits)} hits")
            continue
        off, perm = hits[0]
        new_perm = perm | PERM_EXECMEM
        if new_perm != perm:
            struct.pack_into("<I", buf, off + 8, new_perm)
            print(f"PATCHED {name:20s} (val={val:4d}) @0x{off+8:x}: 0x{perm:08x} -> 0x{new_perm:08x}")
            patched += 1
        else:
            print(f"ALREADY {name:20s} (val={val:4d}) @0x{off+8:x}: 0x{perm:08x}")
    open(args.output, "wb").write(buf)
    print(f"Total patched: {patched}")


if __name__ == "__main__":
    main()
