#!/usr/bin/env python3
"""Inspect an Android boot image (header v3) and optionally repack it with a new kernel."""

import argparse
import re
import struct
import sys
import zlib
from pathlib import Path

PAGE_SIZE = 4096
BOOT_MAGIC = b"ANDROID!"
BOOT_HEADER_V3_SIZE = 1580
CMD_MAX = 1536


def align(size):
    return (size + PAGE_SIZE - 1) & ~(PAGE_SIZE - 1)


def parse_boot(data):
    if len(data) < PAGE_SIZE or data[:8] != BOOT_MAGIC:
        raise ValueError("not an Android boot image")
    kernel_size, ramdisk_size, os_version_patch, header_size = struct.unpack_from("<4I", data, 8)
    version = struct.unpack_from("<I", data, 40)[0]
    if version != 3:
        raise ValueError(f"unsupported boot image header version {version}")

    cmdline = data[44:44 + CMD_MAX].split(b"\0", 1)[0].decode(errors="replace")
    kernel_offset = PAGE_SIZE
    ramdisk_offset = kernel_offset + align(kernel_size)
    end = ramdisk_offset + align(ramdisk_size)
    if end > len(data):
        raise ValueError("boot image is truncated")

    return {
        "version": version,
        "header_size": header_size,
        "kernel_size": kernel_size,
        "ramdisk_size": ramdisk_size,
        "os_version": os_version_patch >> 11,
        "os_patch_level": os_version_patch & 0x7FF,
        "cmdline": cmdline,
        "kernel": data[kernel_offset:kernel_offset + kernel_size],
        "ramdisk": data[ramdisk_offset:ramdisk_offset + ramdisk_size],
        "end": end,
        "trailing": data[end:],
    }


def format_os_version(value):
    return f"{value >> 14}.{(value >> 7) & 0x7F}.{value & 0x7F}"


def format_patch_level(value):
    if value == 0:
        return "none"
    return f"{2000 + (value >> 4):04d}-{value & 0xF:02d}"


def unpack_kernel(kernel):
    fmt = "ARM64 Image" if len(kernel) >= 64 and kernel[56:60] == b"ARM\x64" else "unknown"
    blob = kernel
    if kernel[:2] == b"\x1f\x8b":
        fmt = "gzip"
        try:
            d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            blob = d.decompress(kernel) + d.flush()
            if len(blob) >= 64 and blob[56:60] == b"ARM\x64":
                fmt = "gzip-compressed ARM64 Image"
        except zlib.error:
            pass
    return fmt, blob


def extract_config(blob):
    pos = 0
    while True:
        start = blob.find(b"IKCFG_ST", pos)
        if start < 0:
            return None
        end = blob.find(b"IKCFG_ED", start + 8)
        if end < 0:
            return None
        try:
            d = zlib.decompressobj(16 + zlib.MAX_WBITS)
            cfg = d.decompress(blob[start + 8:end]) + d.flush()
            return cfg.decode(errors="replace")
        except zlib.error:
            pos = start + 8


def analyze_kernel(kernel):
    fmt, blob = unpack_kernel(kernel)
    info = {"format": fmt}

    m = re.search(rb"Linux version (\S+) \(([^)]*)\) \((.*)\) (#\d+ [^\x00\n]*)", blob)
    if m:
        release, builder, compiler, build = (x.decode(errors="replace") for x in m.groups())
        info.update(release=release, builder=builder, compiler=compiler, build=build)
        gm = re.search(r"-g([0-9a-f]{7,40})(-dirty)?$", release)
        if gm:
            info["commit"] = gm.group(1)
            info["dirty"] = bool(gm.group(2))
        vm = re.search(re.escape(m.group(1)) + rb" (SMP [^\x00\n]*)", blob)
        if vm:
            info["vermagic"] = vm.group(0).decode(errors="replace")

    cfg = extract_config(blob)
    if cfg is not None:
        info["config"] = cfg
    return info


def make_boot_v3(kernel, ramdisk, cmdline, os_version, os_patch_level):
    cmdline_b = cmdline.encode()
    if len(cmdline_b) >= CMD_MAX:
        raise ValueError("cmdline too long for boot image header v3")
    header = bytearray(PAGE_SIZE)
    struct.pack_into(
        "<8s4I", header, 0,
        BOOT_MAGIC, len(kernel), len(ramdisk),
        (os_version << 11) | os_patch_level, BOOT_HEADER_V3_SIZE,
    )
    struct.pack_into("<I", header, 40, 3)
    header[44:44 + len(cmdline_b)] = cmdline_b
    return (
        bytes(header)
        + kernel + b"\0" * (align(len(kernel)) - len(kernel))
        + ramdisk + b"\0" * (align(len(ramdisk)) - len(ramdisk))
    )


def print_info(boot, data, path):
    k = analyze_kernel(boot["kernel"])
    avb = len(data) >= 64 and data[-64:-60] == b"AVBf"
    print(f"Boot image: {path}")
    print(f"  header version: {boot['version']} (header size {boot['header_size']})")
    print(f"  kernel size:    {boot['kernel_size']} bytes")
    print(f"  ramdisk size:   {boot['ramdisk_size']} bytes")
    print(f"  os version:     {format_os_version(boot['os_version'])}")
    print(f"  os patch level: {format_patch_level(boot['os_patch_level'])}")
    print(f"  cmdline:        {boot['cmdline'] or '(empty)'}")
    print(f"  image end:      {boot['end']} bytes, file size {len(data)} bytes, trailing {len(boot['trailing'])} bytes")
    print(f"  AVB footer:     {'yes' if avb else 'no'}")
    print("Kernel:")
    print(f"  format:         {k['format']}")
    if "release" in k:
        print(f"  release:        {k['release']}")
        if "commit" in k:
            print(f"  commit:         {k['commit']}{' (dirty)' if k.get('dirty') else ''}")
        else:
            print("  commit:         not embedded")
        print(f"  linux version:  Linux version {k['release']} ({k['builder']}) ({k['compiler']}) {k['build']}")
        if "vermagic" in k:
            print(f"  vermagic:       {k['vermagic']}")
    else:
        print("  linux version:  not found")
    if "config" in k:
        config_lines = k["config"].splitlines()
        print(f"  config:         embedded ({len(config_lines)} lines)")
        print("Kernel config:")
        print(k["config"].rstrip())
    else:
        print("  config:         not embedded")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("boot_img", type=Path, help="input Android boot image")
    parser.add_argument("-i", "--image", type=Path, help="repack IMAGE as kernel into repac.img")
    args = parser.parse_args()

    data = args.boot_img.read_bytes()
    boot = parse_boot(data)

    if args.image is None:
        print_info(boot, data, args.boot_img)
        return

    kernel = args.image.read_bytes()
    out = make_boot_v3(kernel, boot["ramdisk"], boot["cmdline"], boot["os_version"], boot["os_patch_level"])
    Path("repac.img").write_bytes(out)
    k = analyze_kernel(kernel)
    desc = k.get("release", "unknown")
    if "commit" in k:
        desc += f", commit {k['commit']}"
    print(f"wrote repac.img ({len(out)} bytes), kernel {desc}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as e:
        sys.exit(f"error: {e}")
