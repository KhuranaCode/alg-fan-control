#!/bin/bash
# Run once with: sudo bash install.sh
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ $EUID -ne 0 ]]; then
    echo 'Run this installer with sudo bash install.sh' >&2
    exit 1
fi
if [[ $(cat /sys/class/dmi/id/sys_vendor) != Acer ||
      $(cat /sys/class/dmi/id/product_name) != 'Aspire Lite AL15G-52' ||
      $(cat /sys/class/dmi/id/bios_version) != '1.07.01RAC2' ]]; then
    echo 'Stopped: this package only supports Acer AL15G-52 BIOS 1.07.01RAC2.' >&2
    exit 1
fi
command -v apt-get >/dev/null || { echo 'Kali/Debian apt-get is required.' >&2; exit 1; }
echo 'Installing Tkinter, PolicyKit, DKMS and kernel headers...'
apt-get update
apt-get install -y python3 python3-tk pkexec polkitd dkms build-essential "linux-headers-$(uname -r)" linux-headers-amd64

# Bundled, pinned upstream sources. DKMS rebuilds for normal kernel upgrades.
version=1.0.0
source_dir="/usr/src/acer-al15g52-$version"
if dkms status -m acer-al15g52 -v "$version" | grep -q .; then
    dkms remove -m acer-al15g52 -v "$version" --all
fi
install -d -m 0755 "$source_dir"
install -m 0644 driver/acer_al15g52.c driver/acer_controls.h driver/acer_protocol.h driver/Makefile driver/dkms.conf "$source_dir/"
chown -R root:root "$source_dir"
dkms add -m acer-al15g52 -v "$version"
dkms build -m acer-al15g52 -v "$version" -k "$(uname -r)"
dkms install -m acer-al15g52 -v "$version" -k "$(uname -r)" --force
depmod -a
printf '%s\n' acer_al15g52 > /etc/modules-load.d/alg-fan-control.conf
modprobe acer_al15g52

install -d -m 0755 /usr/local/lib/alg-fan-control /var/lib/alg-fan-control
install -m 0644 app.py sensors.py icon.svg /usr/local/lib/alg-fan-control/
install -m 0755 fan-helper.py /usr/local/lib/alg-fan-control/fan-helper
chown -R root:root /usr/local/lib/alg-fan-control /var/lib/alg-fan-control
install -m 0644 org.algfan.control.policy /usr/share/polkit-1/actions/org.algfan.control.policy
install -m 0644 alg-fan-control.desktop /usr/share/applications/alg-fan-control.desktop
install -m 0755 launcher.sh /usr/local/bin/alg-fan-control
install -m 0644 alg-fan-restore.service /etc/systemd/system/alg-fan-restore.service
# Preserve the current mode on first install. Never silently switch to Max.
/usr/local/lib/alg-fan-control/fan-helper init
systemctl daemon-reload
systemctl enable alg-fan-restore.service
systemctl restart alg-fan-restore.service
systemctl is-active --quiet alg-fan-restore.service
if command -v update-desktop-database >/dev/null; then
    update-desktop-database /usr/share/applications
fi
printf '\n%s\n' 'Installed. Open ALG Fan Control from the app menu (System).' 
printf '%s\n' 'Mode and Auto boost are saved after each successful change and restored on boot.'
printf '%s\n' 'Admin approval may appear when you change settings. The app itself runs as your user.'
