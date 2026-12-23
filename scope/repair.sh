#!/bin/sh
# Repairs kernel (mtd4) and rootfs (mtd5) of the DSO4254C. Never touches uboot, config, kernel_bk or recover.
S=/mnt/udisk
stop() { echo "*** STOP: $1"; exit 1; }
sum() { md5sum "$1" | cut -d' ' -f1; }
K=ddf820ffb952dc1b942711268cf49481
T=b8f28ceaa83041a97753f8b6f192853e
echo "1) Checks"
grep -q 'root=ubi0:recover' /proc/cmdline || stop "not running the recovery system"
grep -q '^mtd4: 00400000 00020000 "kernel"' /proc/mtd || stop "unexpected mtd4"
grep -q '^mtd5: 03200000 00020000 "rootfs"' /proc/mtd || stop "unexpected mtd5"
grep -q ' /mnt/udisk ' /proc/mounts || stop "USB stick not mounted"
grep -q ' /mnt/rootfs ' /proc/mounts && stop "/mnt/rootfs already mounted"
[ -c /dev/ubi_ctrl ] || stop "/dev/ubi_ctrl missing"
for c in flash_eraseall nandwrite ubiattach ubimkvol; do which $c >/dev/null || stop "$c missing"; done
[ "`sum $S/kernel.bin`" = $K ] || stop "kernel.bin on the stick is damaged"
[ "`sum $S/rootfs.tbz`" = $T ] || stop "rootfs.tbz on the stick is damaged"
echo "   all good"
echo "2) Kernel"
flash_eraseall /dev/mtd4 || stop "kernel erase"
nandwrite -p /dev/mtd4 $S/kernel.bin || stop "kernel write"
V=`dd if=/dev/mtd4 bs=2048 count=1465 2>/dev/null | md5sum | cut -d' ' -f1`
[ "$V" = $K ] || stop "kernel verification failed ($V)"
echo "   KERNEL_OK"
echo "3) System: takes several minutes, do not power off"
flash_eraseall /dev/mtd5 || stop "rootfs erase"
ubiattach /dev/ubi_ctrl -m 5 || stop "ubiattach"
sleep 2
[ -c /dev/ubi1 ] || stop "/dev/ubi1 missing"
ubimkvol /dev/ubi1 -N rootfs -s 49000000 || stop "ubimkvol"
sleep 1
mkdir -p /mnt/rootfs
mount -t ubifs ubi1:rootfs /mnt/rootfs || stop "mount rootfs"
grep -q 'ubi1:rootfs /mnt/rootfs ' /proc/mounts || stop "rootfs not mounted"
tar jxf $S/rootfs.tbz -C /mnt/ || stop "extraction"
sync
echo "4) File verification"
umount /mnt/rootfs || stop "umount"
mount -t ubifs ubi1:rootfs /mnt/rootfs || stop "remount"
cd /mnt/rootfs || stop "cd"
md5sum -c $S/rootfs.md5 > /tmp/v.txt 2>&1
N=`grep -c ': OK$' /tmp/v.txt`
A=`wc -l < $S/rootfs.md5`
cd /
echo "   files verified: $N of $A"
if [ $N -ne $A ]; then grep -v ': OK$' /tmp/v.txt | head -10; umount /mnt/rootfs; stop "rootfs verification"; fi
sync; umount /mnt/rootfs || stop "final umount"
sync
echo "REPAIR_OK"
