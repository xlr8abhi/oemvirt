#!/usr/bin/env python3
"""Patch Cuttlefish minigbm + libdmabufheap DT_NEEDED entries to absolute paths.

Bionic ignores LD_LIBRARY_PATH inside restricted namespaces (default & sphal),
so we rewrite bare `libcp2.so` and `libdmabufheap.so` dependencies to:
  - /vendor/lib64/hw/c      (Cuttlefish libc++.so with __libcpp_verbose_abort)
  - /vendor/lib64/hw/a2.so  (allocator-V2-ndk.so)
  - /vendor/lib64/hw/d      (Cuttlefish libdmabufheap.so with BufferAllocatorD1Ev)
"""
import argparse
import os
import struct
import subprocess

ABS_C = b"/vendor/lib64/hw/c\x00"  # 19 bytes
ABS_D = b"/vendor/lib64/hw/d\x00"  # 19 bytes


def get_section_range(path, sname, stype):
    out = subprocess.check_output(["readelf", "-SW", path], text=True)
    for line in out.splitlines():
        if sname in line:
            parts = line.split(stype)[1].split()
            return int(parts[1], 16), int(parts[2], 16)
    raise RuntimeError(f"Section {sname} not found in {path}")


def patch_soname_slot(src, dst, new_soname):
    buf = bytearray(open(src, "rb").read())
    str_off, str_sz = get_section_range(src, ".dynstr", "STRTAB")
    dyn_off, dyn_sz = get_section_range(src, ".dynamic", "DYNAMIC")
    dynstr = bytes(buf[str_off : str_off + str_sz])
    soname_idx = needed_idx = soname_val = None
    for i in range(0, dyn_sz, 16):
        tag, val = struct.unpack_from("<QQ", buf, dyn_off + i)
        if tag == 0x0E:  # DT_SONAME
            soname_idx, soname_val = i, val
        elif tag == 0x01:  # DT_NEEDED
            end = dynstr.find(b"\x00", val)
            if dynstr[val:end] == b"libcp2.so":
                needed_idx = i
    if soname_idx is None or needed_idx is None:
        raise RuntimeError(f"Missing DT_SONAME or libcp2.so in {src}")
    old_end = dynstr.find(b"\x00", soname_val) + 1
    old_len = old_end - soname_val
    payload = ABS_C + new_soname + b"\x00"
    if len(payload) > old_len:
        raise RuntimeError(f"{src}: {len(payload)} > {old_len}")
    buf[str_off + soname_val : str_off + old_end] = payload.ljust(old_len, b"\x00")
    struct.pack_into("<QQ", buf, dyn_off + needed_idx, 0x01, soname_val)
    struct.pack_into("<QQ", buf, dyn_off + soname_idx, 0x0E, soname_val + len(ABS_C))
    open(dst, "wb").write(buf)
    return dst


def patch_mapper(src, dst):
    buf = bytearray(open(src, "rb").read())
    str_off, str_sz = get_section_range(src, ".dynstr", "STRTAB")
    dyn_off, dyn_sz = get_section_range(src, ".dynamic", "DYNAMIC")
    dynstr = bytes(buf[str_off : str_off + str_sz])
    old_a2 = b"/vendor/lib64/hw/minigbm_libs/alloc_v2_ndk.so\x00"
    new_a2 = b"/vendor/lib64/hw/a2.so\x00"
    a2_val = c_idx = None
    for i in range(0, dyn_sz, 16):
        tag, val = struct.unpack_from("<QQ", buf, dyn_off + i)
        if tag == 0x01:
            end = dynstr.find(b"\x00", val)
            name = dynstr[val : end + 1]
            if name == old_a2:
                a2_val = val
            elif name == b"libcp2.so\x00":
                c_idx = i
    if a2_val is None or c_idx is None:
        raise RuntimeError("Missing expected DT_NEEDED entries in mapper.minigbm.so")
    buf[str_off + a2_val : str_off + a2_val + len(old_a2)] = (new_a2 + ABS_C).ljust(len(old_a2), b"\x00")
    struct.pack_into("<QQ", buf, dyn_off + c_idx, 0x01, a2_val + len(new_a2))
    open(dst, "wb").write(buf)


def patch_mg_dmabuf(src, dst):
    buf = bytearray(open(src, "rb").read())
    str_off, str_sz = get_section_range(src, ".dynstr", "STRTAB")
    dyn_off, dyn_sz = get_section_range(src, ".dynamic", "DYNAMIC")
    dynstr = bytes(buf[str_off : str_off + str_sz])
    old_g = b"libgralloctypes.so\x00"  # unused in mg.so; exact 19-byte slot
    g_val = dynstr.find(old_g)
    libc_val = dynstr.find(b"libc.so\x00")
    if g_val < 0 or libc_val < 0:
        raise RuntimeError("Missing expected strings in mg.so")
    buf[str_off + g_val : str_off + g_val + len(ABS_D)] = ABS_D
    for i in range(0, dyn_sz, 16):
        tag, val = struct.unpack_from("<QQ", buf, dyn_off + i)
        if tag == 0x01:
            end = dynstr.find(b"\x00", val)
            name = dynstr[val : end + 1]
            if name == b"libdmabufheap.so\x00":
                struct.pack_into("<Q", buf, dyn_off + i + 8, g_val)
            elif name == old_g:
                struct.pack_into("<Q", buf, dyn_off + i + 8, libc_val)
    open(dst, "wb").write(buf)


def relocate_libdmabufheap(src, dst, new_off=0x11800):
    buf = bytearray(open(src, "rb").read())
    e_phoff = struct.unpack_from("<Q", buf, 32)[0]
    e_shoff = struct.unpack_from("<Q", buf, 40)[0]
    e_phentsize, e_phnum, e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHHHH", buf, 54)

    target_load = None
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type, _flags, p_offset, p_vaddr, _pa, p_filesz, _ms, _al = struct.unpack_from("<IIQQQQQQ", buf, off)
        if p_type == 1 and p_offset <= 0x11760 and p_offset + p_filesz <= new_off:
            target_load = (off, p_offset, p_vaddr)
    if target_load is None:
        raise RuntimeError("Could not find executable PT_LOAD slack space in libdmabufheap.so")

    shstr_off = struct.unpack_from("<Q", buf, e_shoff + e_shstrndx * e_shentsize + 24)[0]

    def find_sh(target):
        for i in range(e_shnum):
            so = e_shoff + i * e_shentsize
            sh_name, _t, _f, _a, sh_offset, sh_size = struct.unpack_from("<IIQQQQ", buf, so)
            end = buf.find(b"\x00", shstr_off + sh_name)
            if buf[shstr_off + sh_name : end].decode() == target:
                return so, sh_offset, sh_size
        raise RuntimeError(f"Section {target} not found")

    str_so, str_off, str_sz = find_sh(".dynstr")
    _dyn_so, dyn_off, dyn_sz = find_sh(".dynamic")
    old_dynstr = bytes(buf[str_off : str_off + str_sz])
    extra = ABS_C + b"d\x00"
    new_dynstr = old_dynstr + extra
    buf[new_off : new_off + len(new_dynstr)] = new_dynstr

    loff, p_offset, p_vaddr = target_load
    assert p_offset == p_vaddr
    new_end = new_off + len(new_dynstr)
    struct.pack_into("<QQ", buf, loff + 32, new_end - p_offset, new_end - p_offset)
    struct.pack_into("<QQQ", buf, str_so + 16, new_off, new_off, len(new_dynstr))

    for i in range(0, dyn_sz, 16):
        tag, val = struct.unpack_from("<QQ", buf, dyn_off + i)
        if tag == 5:
            struct.pack_into("<Q", buf, dyn_off + i + 8, new_off)
        elif tag == 10:
            struct.pack_into("<Q", buf, dyn_off + i + 8, len(new_dynstr))
        elif tag == 1:
            end = old_dynstr.find(b"\x00", val)
            if old_dynstr[val:end] == b"libc++.so":
                struct.pack_into("<Q", buf, dyn_off + i + 8, str_sz)
        elif tag == 14:
            struct.pack_into("<Q", buf, dyn_off + i + 8, str_sz + len(ABS_C))
    open(dst, "wb").write(buf)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in-dir", required=True)
    ap.add_argument("--libdmabufheap", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    for fn, soname in [
        ("alloc_v3_ndk.so", b"a3"),
        ("alloc_v2_ndk.so", b"a2"),
        ("common_v7.so", b"v7"),
        ("mg4util.so", b"u4"),
        ("mg.so", b"mg"),
    ]:
        patch_soname_slot(os.path.join(args.in_dir, fn), os.path.join(args.out_dir, fn), soname)
    patch_mapper(os.path.join(args.in_dir, "mapper.minigbm.so"), os.path.join(args.out_dir, "mapper.minigbm.so"))
    patch_mg_dmabuf(os.path.join(args.out_dir, "mg.so"), os.path.join(args.out_dir, "mg_d.so"))
    relocate_libdmabufheap(args.libdmabufheap, os.path.join(args.out_dir, "d"))
    print("Done! Output written to", args.out_dir)


if __name__ == "__main__":
    main()
