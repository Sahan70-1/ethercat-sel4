# Pi 4 Model B, 8 GB | seL4 serial boot check

**Build verified in WSL. Hardware boot pending.** The Microkit image contains a single
application protection domain, pi4_boot. Its init function prints once through the
debug console and then waits for notifications. No network stack, SOEM, sDDF or
filesystem is required by this image.

## Build and verify locally

Start in tests/sel4/07-rpi4b-8gb-boot in the feature/pi4-8gb-debug-boot worktree
based on a171650. The Makefile uses Clang, LLD and Microkit 2.4.0.

```sh
export MICROKIT_SDK="$HOME/tools/microkit-sdk-2.4.0"
make -j2
llvm-readelf -h "$MICROKIT_SDK/board/rpi4b_8gb/debug/elf/loader.elf"
grep tcb_pi4_boot build/report.txt
strings build/boot/loader.img | grep -F '[PI4-8GB]'
sha256sum build/boot/loader.img
```

The Makefile builds loader.img and copies config.txt. The review ZIP also includes
the following independently sourced files. A fresh checkout needs these files.
Keep bootloader binaries, downloads and generated images under the ignored build/
directory. Recompute the hashes, byte count and CRC32 if the image changes.

* [Raspberry Pi firmware](https://github.com/raspberrypi/firmware/tree/65b6a5a78b5b8e9e9f1832ade0bb8749bca72c98/boot)
  supplies start4.elf, fixup4.dat, bcm2711-rpi-4-b.dtb and overlays/overlay_map.dtb.
  The map is included for completeness. No optional overlay is requested.
* [Ubuntu Noble ARM64 u-boot-rpi](https://packages.ubuntu.com/noble/arm64/u-boot-rpi)
  supplies usr/lib/u-boot/rpi_4/u-boot.bin. The package version is
  2024.01+dfsg-1ubuntu5. Its SHA-256 was verified against the signed Ubuntu index.
  The packaged configuration enables ARM64, mini UART, MMC, FAT, CRC32 and go.
  Its console speed is 115200 and its autoboot delay is two seconds.

## Planned SD card preparation, after approval

1. Use a spare microSD card. Back up any files first. Identify the card by capacity
   and device name before formatting. Use an MBR partition table with a first
   primary FAT32 partition, for example 1 GiB starting at 1 MiB. Leave the rest
   unused. An existing empty first FAT32 partition can be reused.
2. Extract the review ZIP on the PC. Copy **the contents of boot/** to the root of
   that first partition. The raw loader.img is a U-Boot payload. Do not flash it
   with a disk imager or place the enclosing boot directory on the card.

```text
/
  bcm2711-rpi-4-b.dtb
  config.txt
  fixup4.dat
  loader.img
  start4.elf
  u-boot.bin
  overlays/
    overlay_map.dtb
```

3. Keep config.txt as supplied. Avoid UART remapping overlays and RAM limits.
   The Pi 4 EEPROM handles the initial boot. This recipe needs no Linux root
   partition, uboot.env, boot.scr, cmdline.txt, kernel8.img or bootcode.bin.

```ini
[all]
arm_64bit=1
enable_uart=1
kernel=u-boot.bin
```

4. Verify the seven copied files against SHA256SUMS in the extracted ZIP. For
   example, in PowerShell from the extracted folder, replace X with the confirmed
   card drive letter. The commands below only read the card.

```powershell
$card = 'X:\'
Get-Content -LiteralPath .\SHA256SUMS | ForEach-Object {
    $expected, $name = $_ -split '  ', 2
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $card $name) -ErrorAction Stop).Hash
    if ($actual -ne $expected) { throw "Checksum mismatch for $name" }
    Write-Output "OK $name"
}
```

5. Safely eject the card. Keep Pi power disconnected while inserting the card
   and wiring the serial connection. Leave Ethernet disconnected for this check.

## Serial and first boot

Use a **3.3 V logic USB-to-TTL UART** adapter. Do not connect a 5 V UART, an
RS-232 interface or the adapter power pin. With the adapter unplugged and Pi off,
wire the physical 40-pin header as follows.

| Pi physical pin | Pi signal | USB adapter |
|---|---|---|
| 6 | Ground | GND |
| 8 | GPIO14 / TX | RXD |
| 10 | GPIO15 / RX | TXD |

Plug the adapter into the PC. In Windows Device Manager, find the adapter under
Ports (COM & LPT). Open PuTTY in Serial mode on that COM port with speed 115200,
8 data bits, 1 stop bit, parity None and flow control None. Enable session logging
before powering on. Power the Pi separately via USB-C. Press Space during the
two-second U-Boot countdown to get the prompt. If you miss it, power-cycle and
retry. Do not save the environment or alter EEPROM settings.

At the U-Boot prompt, confirm the microSD device and list its first partition.
With the SD card at MMC 0, run each command separately.

```text
mmc list
fatls mmc 0:1 /
fatload mmc 0:1 0x10000000 loader.img
echo ${filesize}
crc32 0x10000000 ${filesize}
```

If the microSD is at a different MMC index use that index in both FAT commands.
Stop on any error. For this specific bundle, require **2734760 bytes** (hex
**29baa8**) and CRC32 **9a67a365**. Only then run

```text
go 0x10000000
```

Look for loader, kernel and Microkit monitor output followed by this exact
application marker. It is expected output, not a hardware log.

```text
[PI4-8GB] seL4 Microkit 2.4.0 DEBUG | startup OK | boot PD running
```

The application then waits quietly. There is no shell. Save the complete serial
session. If U-Boot is silent, check the COM port, common ground, TX/RX crossover,
power and file layout. If the marker is absent, retain the last output and
recheck the image CRC, load address and 8 GB target.

## Built-in Ethernet assessment

The firmware DTB identifies the onboard NIC at /scb/ethernet@7d580000 as
brcm,bcm2711-genet-v5. The pinned [sDDF source](https://github.com/au-ts/sDDF/tree/ae5086dff63f5a23785a26febe3d7fc8fe66c062)
has a matching drivers/network/genet driver. The rpi4b_8gb.mk board file links
to rpi4b_1gb.mk. With the example's supported-board list overridden only for
an isolated driver probe, eth_driver.elf links for AArch64 against the 8 GB SDK.

The stock echo_server build rejects rpi4b_8gb. Only rpi4b_1gb has a DTS and an
Acacia board entry in this revision. The example's timer and mailbox setup is
also gated on the 1 GB name. Before an Ethernet experiment, supply an 8 GB board
description and device tree, adapt that setup and validate memory placement,
DMA addressing and actual traffic. The firmware DTB on the card does not fill
the missing sDDF build-time configuration. No hardware networking was tested.

## References

* [Microkit 2.4.0 Raspberry Pi 4B loader address](https://github.com/seL4/microkit/blob/2.4.0/docs/manual.md#L1333-L1354)
* [seL4 Pi 4 board setup and U-Boot](https://docs.sel4.systems/Hardware/Rpi4.html)
* [Raspberry Pi UART configuration](https://www.raspberrypi.com/documentation/computers/configuration.html#configure-uarts)
* [Raspberry Pi GPIO pinout](https://www.raspberrypi.com/documentation/computers/raspberry-pi.html#gpio)
