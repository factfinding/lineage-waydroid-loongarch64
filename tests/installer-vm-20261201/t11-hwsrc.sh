#!/bin/bash
# In the VM as root: how the installed Waydroid answers IHardware.suspend
# (does it reply before or after freezing the container?).
set -u
d=/usr/lib/waydroid/tools
grep -n -B2 -A20 "def suspend" $d/services/hardware_manager.py
echo ----
grep -n -A30 "def response_handler" $d/interfaces/IHardware.py | head -60
