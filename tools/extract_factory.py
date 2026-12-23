#!/usr/bin/env python3
"""Rebuild the DSO4254C repair files from your own backup of /dev/mtd8.

1. Checks the CRC of every UBIFS node in the "recover" partition.
2. Repairs nodes that contain a single flipped bit.
3. Extracts kernel.bin and rootfs.tar.bz with ubi_reader.
4. Compares both files with the known MD5 values.

The input file is never modified.
Usage: python3 extract_factory.py mtd8.bin output_folder
"""
import bz2
import hashlib
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

PEB = 128 * 1024
NODE_MAGIC = 0x06101831
KERNEL_MD5 = "ddf820ffb952dc1b942711268cf49481"
ROOTFS_MD5 = "b8f28ceaa83041a97753f8b6f192853e"

TABLE = []
for n in range(256):
    for _ in range(8):
        n = (n >> 1) ^ (0xEDB88320 if n & 1 else 0)
    TABLE.append(n)


def crc(data):
    """CRC32 as used by UBI and UBIFS (no final inversion)."""
    return ~zlib.crc32(data) & 0xFFFFFFFF


def single_bit_fixes(length, diff):
    """Positions (byte, bit) whose flip changes the CRC by exactly diff."""
    found = []
    deltas = [TABLE[1 << bit] for bit in range(8)]
    for pos in range(length - 1, -1, -1):
        found += [(pos, bit) for bit in range(8) if deltas[bit] == diff]
        deltas = [TABLE[d & 0xFF] ^ (d >> 8) for d in deltas]
    return found


def repair(image):
    """Fix single bit errors in place. Returns (nodes, fixed, unfixable)."""
    nodes = fixed = unfixable = 0
    for start in range(0, len(image) - PEB + 1, PEB):
        if image[start:start + 4] != b"UBI#":
            continue
        vid, data = struct.unpack(">II", image[start + 16:start + 24])
        if not 0 < vid < data < PEB:
            continue
        head = start + vid
        if image[head:head + 4] != b"UBI!":
            continue
        if struct.unpack(">I", image[head + 8:head + 12])[0] > 1000:
            continue  # internal UBI volume
        off, end = start + data, start + PEB
        while off + 24 <= end:
            magic, want, _, length = struct.unpack("<IIQI", image[off:off + 20])
            if magic != NODE_MAGIC or not 24 <= length <= end - off:
                off += 8
                continue
            nodes += 1
            body = bytes(image[off + 8:off + length])
            diff = crc(body) ^ want
            if diff:
                hits = single_bit_fixes(len(body), diff)
                if len(hits) == 1:
                    pos, bit = hits[0]
                    image[off + 8 + pos] ^= 1 << bit
                    fixed += 1
                    print(f"  fixed bit {bit} at offset {off + 8 + pos:#x}")
                else:
                    unfixable += 1
                    print(f"  cannot fix node at offset {off:#x}")
            off += (length + 7) & ~7
    return nodes, fixed, unfixable


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    if not shutil.which("ubireader_extract_files"):
        sys.exit("ubi_reader is missing. Run: pip install ubi_reader")

    image = bytearray(src.read_bytes())
    print("Checking", src)
    nodes, fixed, unfixable = repair(image)
    print(f"{nodes} nodes checked, {fixed} fixed, {unfixable} not fixable")
    if not nodes:
        sys.exit("STOP: no UBIFS data found. Is this really mtd8.bin?")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "fixed.bin").write_bytes(image)
        subprocess.run(["ubireader_extract_files", "-o", str(tmp / "x"),
                        str(tmp / "fixed.bin")], check=True,
                       stdout=subprocess.DEVNULL)
        files = {}
        for name in ("kernel.bin", "rootfs.tar.bz"):
            match = list((tmp / "x").rglob(name))
            if len(match) != 1:
                sys.exit(f"STOP: expected one {name}, found {len(match)}")
            files[name] = match[0].read_bytes()

    try:
        bz2.decompress(files["rootfs.tar.bz"])
    except (OSError, ValueError, EOFError) as err:
        sys.exit(f"STOP: rootfs archive is damaged ({err})")

    ok = True
    for name, want in (("kernel.bin", KERNEL_MD5), ("rootfs.tar.bz", ROOTFS_MD5)):
        same = hashlib.md5(files[name]).hexdigest() == want
        ok &= same
        print(f"{name}: {'OK' if same else 'DIFFERENT from the known version'}")
    if not ok:
        sys.exit("STOP: damaged copy or different firmware version. Nothing written.")

    out.mkdir(parents=True, exist_ok=True)
    (out / "kernel.bin").write_bytes(files["kernel.bin"])
    (out / "rootfs.tbz").write_bytes(files["rootfs.tar.bz"])
    print("Done. kernel.bin and rootfs.tbz are in", out)


if __name__ == "__main__":
    main()
