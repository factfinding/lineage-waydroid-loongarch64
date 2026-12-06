#!/bin/bash
# In the AOSC test VM as root (files in /root/fresh): rehearse the real-device
# fresh install with fresh-aside.sh and fresh-restore.sh, user tester, suffix
# 20261205t. The VM was installed by the desktop, the device was not, so its
# /var/lib/waydroid-desktop is moved aside around the run. The installer runs
# from the command line as root (images from /root/images-20261205b); Android
# is not started.
set -eux
cd /root/fresh
s=20261205t
apps=/home/tester/.local/share/applications
before=$(ls $apps | grep -c '^waydroid\.' || true)
mv -T /var/lib/waydroid-desktop /var/lib/waydroid-desktop.vmtest-$s
bash fresh-aside.sh $s tester
systemctl is-enabled waydroid-container.service || true
# The VM's earlier desktop install held waydroid; the device has no hold.
apt-mark unhold waydroid
apt-get remove -y waydroid-desktop waydroid
dpkg-query -W waydroid waydroid-desktop || true
apt-get install -y ./waydroid-desktop_0.9.2_aosc_loongarch64.deb
/usr/libexec/waydroid-desktop-helper install --images /root/images-20261205b --locale zh-CN
tail -n 12 /var/log/apt/history.log
apt-mark showhold
systemctl is-enabled waydroid-container.service
systemctl is-active waydroid-container.service
ls -l /etc/waydroid-extra/images
bash fresh-restore.sh $s tester
mv -T /var/lib/waydroid-desktop.vmtest-$s /var/lib/waydroid-desktop
ls -d /var/lib/waydroid* /etc/waydroid-extra/images* /home/tester/.local/share/waydroid* \
    "/home/tester/.config/Waydroid Desktop"* /home/tester/.local/state/waydroid-desktop*
ls /home/tester/.local/share/waydroid-launchers.fresh-$s | wc -l
echo "launchers before=$before after=$(ls $apps | grep -c '^waydroid\.' || true)"
grep -E '^(images_path|system_ota)' /var/lib/waydroid/waydroid.cfg || true
systemctl is-enabled waydroid-container.service
systemctl is-active waydroid-container.service
echo rehearsal-ok
