# v0.3.0 image pair on the device (2026-12-03)

Release validation of the v0.3.0 images (incremental `1796298495`), built in a
clean `OUT_DIR=out-release` with `scripts/build-images.sh`.

- `build-crash-20261202.txt`, `crash-cleanup.sh`, `clean-build-resume.sh`:
  the WSL VM stopped at 43% of the clean build; how the build directory was
  checked and the build resumed.
- `overlay-diff.txt` (summary), `overlay-elfcmp.txt`, `elfcmp.sh`,
  `symcmp.sh`: the 18 device overlay components against the clean build.
- `system-build-prop.diff`, `vendor-build-prop.diff`: `build.prop` of the
  2026-09-26 images against v0.3.0.
- `device-install-images.sh` and `device-install.log`: the install as the
  release notes describe it (backup, overlay moved aside, pair installed).
- `v030-check.sh` / `device-check.log`, `v030-app2.sh` / `app-launch.log`:
  checks after boot and the Geekbench launch.

The DEVICE.md entry of 2026-12-03 22:26 has the hashes, the backup path and
the rollback.
