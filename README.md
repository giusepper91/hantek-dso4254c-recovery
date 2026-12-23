# Hantek DSO4254C recovery

How I brought back a Hantek DSO4254C that no longer booted, using only the factory copy stored inside the scope itself.

**[Full illustrated guide (PDF)](docs/DSO4254C-recovery-guide.pdf)**: disassembly, soldering, PuTTY, backup, repair and reassembly, with photos.

No firmware is distributed here. You rebuild the files from **your own** backup.

> [!WARNING]
> * Tested on **one** oscilloscope only. Use it at your own risk.
> * There is **mains voltage** inside. Unplug it and wait at least 10 minutes before touching anything. The serial steps need it open and powered: keep your hands out while it is on.
> * Make a full backup before writing anything, and never write to `mtd0` (bootloader).

## Is this your problem?

On my unit the serial log stopped at `booting the kernel`, while the recovery system still started. The causes were:

| Partition | What was wrong |
|---|---|
| `mtd4` kernel | one flipped bit |
| `mtd5` rootfs | empty, probably after an interrupted F2 restore |
| `mtd8` recover (factory copy) | two flipped bits |

The boot log says `NAND ECC disabled`, so a single bad bit is not corrected.

**Do not press F2 (factory restore) before checking.** It erases the system and reinstalls it from the internal copy, which may be damaged. It also erases the configuration, including model and serial number.

If your scope reaches Linux but the application does not start, the fault may be different and simpler: see the [EEVblog thread](https://www.eevblog.com/forum/testgear/voltcraft-dso-1084e-(hantek-dso4084b)-stuck-at-boot-screen/) about a similar model.

## What you need

* USB to serial adapter at **3.3 V** (I used a CP2104) and [PuTTY](https://www.putty.org/) or another terminal
* Soldering iron, three 2.54 mm header pins, multimeter
* USB stick, 32 GB or smaller, formatted as FAT32
* A computer with Python 3
* Torx screwdrivers (T20 and T15 for the case)

## Steps

### 1. Open it and connect the serial console

Follow the PDF to open the scope. While it is unplugged, solder three pins to connector **J8**. Counting from the hole next to the coin battery:

| J8 hole | Connect to |
|---|---|
| 1 (square) | nothing |
| 2 (GND) | adapter GND |
| 3 (board RX) | adapter TXD |
| 4 (board TX) | adapter RXD |
| 5 (filled with solder) | nothing |

Leave 3.3 V, 5 V and DTR disconnected, and do not use J9. With the multimeter, check that hole 2 is connected to the metal chassis and that the three pins are not shorted together.

### 2. Open PuTTY and start the recovery system

PuTTY settings: connection type **Serial**, your COM port, speed **115200**, flow control **None**. Turn on logging (Session > Logging > All session output).

1. Plug in the mains cable and power on the scope.
2. Connect the USB adapter to the computer, wait 2 or 3 seconds and press **Open**.
3. If the log says `recover start`, wait for `FPGA CONFIGURE ok` and press **Enter**. You should get `[root@Hantek ~]#`.
4. Run this at once:

```sh
killall -9 lcd-show-recover
```

Wait one minute. If the prompt is still there, the automatic reboot is blocked.

| What you see | What to do |
|---|---|
| `normal start`, then stuck on `booting the kernel` | Power off, unplug mains and adapter, wait a minute, repeat. On my unit the next boot went to recovery by itself |
| Still `normal start` | Press **Space** repeatedly while it boots to open the bootloader menu. `[9]` is "recover start" (I did not need it). **Do not choose anything else**: other entries erase memory |
| Only `OM` | The adapter TXD wire may be feeding the board. Unplug everything, remove that wire, wait 2 minutes and try again. If it boots, unplug, refit the wire, and connect the adapter to the computer only after the scope is on |
| Nothing | Check the COM port, then swap the TXD and RXD wires with everything unplugged |
| A `>` prompt | An open quote. Press **Ctrl+C** |

### 3. Back up all partitions

Insert the USB stick in the front port and check that it is mounted:

```sh
grep udisk /proc/mounts
```

If nothing is printed, run `mount -t vfat /dev/sda1 /mnt/udisk` and check again. **Continue only if you see `/mnt/udisk vfat`.**

```sh
for i in 0 1 2 3 4 5 6 7 8; do cat /dev/mtd$i > /mnt/udisk/mtd$i.bin && echo ok $i; done; sync; ls -la /mnt/udisk; umount /mnt/udisk && echo DONE
```

Copy the nine files to your computer, compare the sizes with the [technical notes](docs/technical-notes.md), and keep them in two places. Leave the scope powered on.

`mtd6.bin` holds **your serial number and calibration**, and `mtd8.bin` holds factory copies of them. Never share them, and never write someone else's to your scope.

### 4. Rebuild the factory files

```sh
pip install ubi_reader
python3 tools/extract_factory.py mtd8.bin output
```

The tool repairs single bit errors using the UBIFS checksums, extracts `kernel.bin` and `rootfs.tbz`, and compares them with the known version. If it stops with `DIFFERENT`, your firmware is another version or the copy is too damaged: **do not go on**.

### 5. Repair

Copy these four files to the root of the USB stick: `kernel.bin` and `rootfs.tbz` from `output`, plus `repair.sh` and `rootfs.md5` from `scope`.

Insert the stick, check that it is mounted as in step 3, then run:

```sh
sh /mnt/udisk/repair.sh
```

It rewrites only `mtd4` and `mtd5`, and verifies what it wrote. It can take more than 10 minutes with long silent pauses. **Do not power off, remove the stick or touch the wires.**

| Message | Meaning |
|---|---|
| `all good` | initial checks passed, nothing written yet |
| `KERNEL_OK` | kernel written and verified |
| `files verified: 737 of 737` | all system files verified |
| `REPAIR_OK` | finished |
| `*** STOP` | a check failed: leave it powered on, do not reboot, read the reason |

### 6. Reboot and close

Only after `REPAIR_OK`:

```sh
umount /mnt/udisk; sync; reboot
```

Remove the stick and do not press any key. The log should go past `booting the kernel`, and the scope should show its logo and then the traces.

Unplug it, wait 10 minutes, remove the wires and reassemble it with the PDF. Then let it warm up for 30 minutes and run Self Calibration from the Utility menu with the probes disconnected.

The internal factory copy is still the damaged one, so **keep avoiding F2** and keep your backup.

## Files

| File | Purpose |
|---|---|
| `docs/DSO4254C-recovery-guide.pdf` | full illustrated guide |
| `docs/technical-notes.md` | partitions, boot process, how the bad bits were found |
| `tools/extract_factory.py` | rebuilds the repair files from your `mtd8.bin` |
| `scope/repair.sh` | runs on the scope and writes kernel and rootfs |
| `scope/rootfs.md5` | checksums of the 737 system files |

The repair on my scope was done with the same script with Italian messages. Only the messages were translated, and the translated version was tested in a simulation, not on hardware.

## References

* [Hacking the Hantek DSO4xx4B/C](https://studylib.net/doc/26136249/hacking-the-hantek-dso4xx4bc), source of the J8 pinout
* [sigrok wiki: Hantek DSO4004C series](https://sigrok.org/wiki/Hantek_DSO4004C_series/Info)
* [EEVblog: similar model stuck at boot screen](https://www.eevblog.com/forum/testgear/voltcraft-dso-1084e-(hantek-dso4084b)-stuck-at-boot-screen/)

## License

Scripts and documentation are under the [MIT license](LICENSE). The Hantek firmware is not included and belongs to its owners, so please do not post firmware files in issues. This project is not affiliated with Hantek.
