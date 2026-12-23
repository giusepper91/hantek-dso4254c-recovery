# Technical notes

Read from one DSO4254C with factory files dated November 2018. Other units may differ.

## Memory layout

NAND with 2048 byte pages and 128 KiB erase blocks.

| Partition | Name | Bytes | Notes |
|---|---|---|---|
| mtd0 | uboot | 1048576 | bootloader. **Never write it** |
| mtd1 | params | 524288 | empty on my unit |
| mtd2 | logo | 2097152 | boot logo |
| mtd3 | misc | 524288 | empty on my unit |
| mtd4 | kernel | 4194304 | main kernel |
| mtd5 | rootfs | 52428800 | UBI, volume `rootfs` (UBIFS) |
| mtd6 | config | 20971520 | UBI. Serial number and calibration. **Private** |
| mtd7 | kernel_bk | 4194304 | spare kernel |
| mtd8 | recover | 48234496 | UBI, volume `recover` (UBIFS). Factory copy |

## Boot modes

The console is `ttySAC0` at 115200 baud.

| Mode | Root file system | Attached UBI |
|---|---|---|
| normal start | `ubi0:rootfs` | mtd5, mtd6 |
| recover start | `ubi0:recover` | mtd8 |

The recovery system contains `/recover/kernel.bin`, `/recover/rootfs/rootfs.tar.bz` and `/recover/config`. Its menu program is `lcd-show-recover`. Killing it stopped the automatic reboot on my unit. Killing only `recover.sh` did not.

The bootloader menu opens with Space. It includes `[8]` normal start, `[9]` recover start and `[f]` format the NAND. Most other entries write to memory.

## How the flipped bits were found

**Kernel.** `mtd4` and `mtd7` should hold the same kernel. They differed in one bit out of more than 2 million bytes. Only the `mtd7` copy passed the CRC of the compressed kernel.

**Factory copy.** Every UBIFS node carries its own CRC32. Out of 9051 nodes in `mtd8`, two did not match. `extract_factory.py` finds which single bit flip makes the CRC correct again. In both nodes there was exactly one solution:

| Offset in mtd8.bin | Bit |
|---|---|
| 0x223331 | 1 |
| 0x56d604 | 2 |

**Independent confirmation.** After the fix, `kernel.bin` was identical to the start of `mtd7`, which had not been used for the repair, and `rootfs.tar.bz` passed its own bzip2 check.

## Reference checksums

| File | Bytes | MD5 |
|---|---|---|
| kernel.bin | 3000320 | `ddf820ffb952dc1b942711268cf49481` |
| rootfs.tbz (`rootfs.tar.bz`) | 15361970 | `b8f28ceaa83041a97753f8b6f192853e` |

## What repair.sh writes

1. Erases `mtd4`, writes `kernel.bin` with `nandwrite`, reads it back and compares the MD5.
2. Erases `mtd5`, attaches it with `ubiattach`, creates a 49000000 byte volume named `rootfs`.
3. Mounts it, extracts `rootfs.tbz`, remounts it and checks all 737 files against `rootfs.md5`.
