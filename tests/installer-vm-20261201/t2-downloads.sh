#!/bin/bash
# In the VM as root: move the release files into the desktop user's XDG
# download directory, where a browser saves them (~/下载 on a Chinese AOSC).
set -eu
user=${1:-tester}
dir=$(su - "$user" -c "xdg-user-dir DOWNLOAD")
echo "download dir: $dir"
if [ -d "/home/$user/Downloads/waydroid" ]; then
    mv /home/$user/Downloads/waydroid/*.img.zst "$dir/"
    rmdir /home/$user/Downloads/waydroid /home/$user/Downloads
fi
ls -la "$dir"
