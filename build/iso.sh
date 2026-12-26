#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
export TZ=UTC LC_ALL=C SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-1796083200}"
KVER=${KVER:-$(find /lib/modules -maxdepth 1 -name '*-amd64' -printf '%f\n' | sort -V | tail -1)}
test -r "/boot/vmlinuz-$KVER"
test -s out/web/warren/warren.js
test -s out/web/still/vendor/ideas/potion.bin
test -s desktop/desk.py
iso=${1:-out/linden-live-amd64.iso}
stage=$(mktemp -d out/stage.XXXXXXXX)
trap 'rm -rf "$stage"' EXIT
mkdir -p "$stage/boot/grub"
cp "/boot/vmlinuz-$KVER" "$stage/boot/vmlinuz"
/usr/bin/python3 build/rootfs.py "$KVER"
mv out/initrd.zst "$stage/boot/initrd.zst"
cp out/root.manifest "$stage/MANIFEST"
cat > out/early.cfg <<'EOF'
search --no-floppy --file --set=root /boot/initrd.zst
set prefix=($root)/boot/grub
configfile /boot/grub/grub.cfg
EOF
cat > "$stage/boot/grub/grub.cfg" <<'EOF'
serial --unit=0 --speed=115200
terminal_output console serial
set timeout=3
set default=0
set color_normal=light-gray/black
set color_highlight=black/light-green
menuentry "Linden Live   |   Offline desktop" {
    echo "Loading Linden into memory..."
    linux /boot/vmlinuz rdinit=/init console=tty0 console=ttyS0,115200n8 loglevel=3 panic=10
    initrd /boot/initrd.zst
}
menuentry "Linden Live   |   Diagnostics" {
    linux /boot/vmlinuz rdinit=/init console=ttyS0,115200n8 console=tty0 loglevel=7
    initrd /boot/initrd.zst
}
EOF
modules=(normal boot configfile linux search search_fs_file iso9660 part_gpt part_msdos fat serial terminal test echo)
grub-mkimage -O i386-pc-eltorito -p /boot/grub -c out/early.cfg -o "$stage/boot/grub/bios.img" biosdisk "${modules[@]}"
grub-mkimage -O x86_64-efi -p /boot/grub -c out/early.cfg -o out/bootx64.efi efi_gop all_video "${modules[@]}"
python3 build/efi.py out/bootx64.efi out/efi.img
stamp=$(date -u -d "@$SOURCE_DATE_EPOCH" +%Y%m%d%H%M%S00)
xorriso -as mkisofs -r -iso-level 3 -volid LINDEN_LIVE -o "$iso" \
  --modification-date="$stamp" --set_all_file_dates "$stamp" \
  --grub2-mbr /usr/lib/grub/i386-pc/boot_hybrid.img --protective-msdos-label \
  -partition_offset 16 -append_partition 2 0xef out/efi.img -appended_part_as_gpt \
  -c boot/grub/boot.cat -b boot/grub/bios.img -no-emul-boot -boot-load-size 4 \
  -boot-info-table --grub2-boot-info -eltorito-alt-boot \
  -e --interval:appended_partition_2:all:: -no-emul-boot "$stage"
(cd "$(dirname "$iso")" && sha256sum "$(basename "$iso")" | tee "$(basename "$iso").sha256")
