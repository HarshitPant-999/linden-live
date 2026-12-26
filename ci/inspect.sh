#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
cd out
sha256sum -c linden-live-amd64.iso.sha256
xorriso -indev linden-live-amd64.iso -report_el_torito plain -report_system_area plain > boot-report.txt 2>&1
grep -E 'El Torito boot img.*BIOS' boot-report.txt
grep -E 'El Torito boot img.*UEFI' boot-report.txt
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
# Read the actual El Torito partition from the ISO in 512-byte sectors.
read -r sectors lba < <(awk '/El Torito boot img.*UEFI/{print $(NF-1), $NF}' boot-report.txt)
dd if=linden-live-amd64.iso of="$d/esp.img" bs=512 skip="$((lba * 4))" count="$sectors" status=none
cmp efi.img "$d/esp.img"
mdir -i "$d/esp.img" ::EFI/BOOT | grep BOOTX64
mcopy -i "$d/esp.img" ::EFI/BOOT/BOOTX64.EFI "$d/bootx64.efi"
cmp bootx64.efi "$d/bootx64.efi"
grub-file --is-x86_64-efi "$d/bootx64.efi"
xorriso -osirrox on -indev linden-live-amd64.iso -extract /boot/initrd.zst "$d/initrd.zst" 2>"$d/extract.log"
zstd -dc "$d/initrd.zst" | cpio -it --quiet > "$d/list"
diff -u root.manifest "$d/list"
for entry in init usr/bin/busybox usr/bin/sh usr/bin/python3.11 usr/bin/xfwm4 usr/lib/xorg/Xorg usr/bin/linden-session usr/lib/linden-drivers/bochs.ko opt/linden/desktop/desk.py opt/linden/web/still/vendor/ideas/potion.bin opt/linden/web/warren/warren.js; do
  grep -Fxq "$entry" "$d/list" || { echo "Missing $entry"; exit 1; }
done
if grep -Eq '(^home/[^/]+/\.(ssh|mozilla|config/gh|aws|codex)|^root/|^etc/(shadow|machine-id|ssh/)|/\.env($|\.)|/\.git/|/\.warren-local/)' "$d/list"; then
  echo 'Unexpected private files in the live image'; exit 1
fi
echo "Both boot paths present and initramfs file list verified."
