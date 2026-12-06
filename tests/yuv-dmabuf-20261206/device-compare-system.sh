#!/bin/bash
# On the device as root, read-only for Android: compare the installed
# system.img (December 6 pair, 5d1ff2fc) with the one rebuilt for the YUV
# composer (6cff4095, only hardware/waydroid changed, which builds into
# vendor). Both are mounted read-only; content, modes/owners/sizes/links and
# xattrs (SELinux labels) are compared, and files with times after 18:00 are
# listed.
set -u
DL=/home/noctis/下载/waydroid-v0.3.0
OLD=/etc/waydroid-extra/images/system.img
NEW=/root/yuv-dmabuf-20261206/system-new.img
O=/root/yuv-dmabuf-20261206/compare-system
A=/mnt/cmp-system-old
B=/mnt/cmp-system-new
mkdir -p $O $A $B
cleanup() { umount $A 2>/dev/null; umount $B 2>/dev/null; rmdir $A $B 2>/dev/null; rm -f $NEW; }
trap cleanup EXIT
echo "old: $(sha256sum $OLD | cut -c1-16)"
zstd -dc -q $DL/system.img.zst > $NEW
echo "new: $(sha256sum $NEW | cut -c1-16)"
mount -o loop,ro $OLD $A && mount -o loop,ro $NEW $B || exit 1
diff -rq --no-dereference $A $B > $O/content.txt 2>&1
echo "content differences: $(wc -l < $O/content.txt)"
head -10 $O/content.txt
for side in A B; do
    dir=${!side}
    (cd $dir && find . -printf '%p %M %U %G %s %l\n' | sort) > $O/meta-$side.txt
    (cd $dir && getfattr -R -h -d -m - . 2>/dev/null) > $O/xattr-$side.txt
done
echo "metadata differences: $(diff $O/meta-A.txt $O/meta-B.txt | grep -c '^[<>]')"
diff $O/meta-A.txt $O/meta-B.txt | head -6
echo "xattr differences: $(diff $O/xattr-A.txt $O/xattr-B.txt | grep -c '^[<>]')"
diff $O/xattr-A.txt $O/xattr-B.txt | head -6
echo "files: $(wc -l < $O/meta-B.txt)"
echo "== new image, times after 2026-12-06 13:00"
(cd $B && find . -newermt '2026-12-06 13:00' -printf '%p %TY-%Tm-%Td %TH:%TM\n')
echo "== old image, the same files"
(cd $B && find . -newermt '2026-12-06 13:00' -print0 | (cd $A && xargs -0 -r stat -c '%n %y')) | cut -c1-80
