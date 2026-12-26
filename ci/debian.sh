#!/bin/bash
# Run only inside the disposable Debian build container.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C TZ=UTC
test -f /.dockerenv
cd /src
snap=20261220T000000Z
mkdir -p /etc/apt/linden
cat > /etc/apt/linden.list <<EOF
deb [check-valid-until=no signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://snapshot.debian.org/archive/debian/$snap/ bookworm main
deb [check-valid-until=no signed-by=/usr/share/keyrings/debian-archive-keyring.gpg] https://snapshot.debian.org/archive/debian-security/$snap/ bookworm-security main
EOF
apt_options=(-o Dir::Etc::sourcelist=/etc/apt/linden.list -o Dir::Etc::sourceparts=/etc/apt/linden -o Acquire::Retries=4 -o Acquire::https::CaInfo=/run/ca.crt -o Acquire::Languages=none)
apt-get "${apt_options[@]}" update --error-on=any
apt-get "${apt_options[@]}" install -y --no-install-recommends \
  linux-image-amd64 kmod udev busybox util-linux iproute2 systemd \
  dbus-bin dbus-daemon dbus-x11 xauth xserver-xorg-core xserver-xorg-input-libinput \
  xserver-xorg-video-fbdev x11-xkb-utils x11-utils x11-xserver-utils xkb-data \
  xfwm4 xfconf xfce4-settings thunar xfce4-terminal fonts-dejavu-core \
  fontconfig shared-mime-info poppler-utils poppler-data adwaita-icon-theme \
  libgdk-pixbuf2.0-bin libdbus-glib-1-2 libgl1 libglx-mesa0 libegl1 libasound2 \
  libnss3 libxss1 libxt6 libxinerama1 libc-bin libglib2.0-bin libgtk-3-common \
  python3 python3-gi gir1.2-gtk-3.0 firefox-esr ncurses-base ncurses-term \
  grub-pc-bin grub-efi-amd64-bin grub-common xorriso zstd binutils mtools cpio
# Debian's container defaults can omit locales or manual pages. We use C.UTF-8.
dpkg-query -W -f='${Package}\t${Version}\t${source:Package}\t${source:Version}\n' | sort > out/debian-packages.tsv
/usr/bin/python3 -m unittest discover -s tests -v
./build/iso.sh out/first.iso
./build/iso.sh out/linden-live-amd64.iso
cmp out/first.iso out/linden-live-amd64.iso
echo "Two independent image assemblies are byte-identical."
./ci/inspect.sh
