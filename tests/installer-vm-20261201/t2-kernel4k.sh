#!/bin/bash
# In the VM as root: make the 4 KiB kernel entry the saved default, as
# choosing it once in the GRUB menu does with GRUB_SAVEDEFAULT=true.
grub-set-default "AOSC OS (4KiB Kernel Page Size)"
grub-editenv list
