# Full system/vendor deployment — 2026-09-26

The latest local source was built with `m -j8 systemimage vendorimage` and the
paired images were installed at **19:10:52 CST**. Final verification completed
at **19:18:37 CST**. This incorporates the recent Berberis/Instagram, native
unwinder/APEX and Mesa per-app GPU identity work into the base images. No new
release was published and no source changes were committed.

## Artifacts and packaging

| Artifact | SHA-256 |
| --- | --- |
| system.img | `73e264204667589729bf8b846a448bff04085ac9b5dbec79dbb7b33194fcc79c` |
| vendor.img | `6b55e9495a7ce053b6d82292905e2b36190e41c19f2d9c29f65a7fe80f40701d` |
| Installed libberberis_arm64.so | `ff75cbca2b503eea9a09cc974d7a80994a31fb654de8a5c70ac10a61852d4dec` |

Both partition incremental versions are `1790420521`; the build timestamp is
2026-09-26 19:02:01 CST. Berberis build ID remains
`e050522a27d0ca0b0b3829e148678da0`, matching the validated Instagram fix.
The local pair and pinned manifest are in
`lineage-waydroid-23.2/out/full-images-20260926-185749/`.
The manifest pins commits; substantial existing uncommitted source remains.
Before/final tracked diffs and the product configuration snapshot accompany
the local evidence. They are not a claim that the manifest alone reproduces
this dirty development tree.

Preflight caught that the previously deployed `/system/bin/unwind` was absent
from the product package list. The LoongArch64 product now explicitly includes
`unwind`. This is the only new product source change in this deployment task.
The stale generated vendor build.prop was regenerated with the same build
timestamp as system; no platform timestamp-generation code was changed.

EROFS extraction/integrity checking and read-only ext4 checking passed. All
13 previous overlay files are represented in the images: the 12 binary files
match exactly, while system/build.prop retains its capability configuration
and updates build metadata. There are no removed effective system/vendor
files. Temporary extracted copies were removed after verification; the image
pair, manifests, hashes, logs and backups remain.

## Deployed verification

- Boot completed, graphical session/container RUNNING. All 59 audited runtime
  file hashes match, including mounted APEX payloads. The writable overlays
  contain no files. `/vendor/waydroid.prop` remains the unchanged per-instance
  host bind mount, checked against its pre-deployment hash rather than the
  factory placeholder inside vendor.img.
- All 30 third-party package names and UIDs are unchanged. Application data,
  JIT caches, fallback profiles, per-app GPU choices and the private Helper
  installation were preserved. Original profiles were archived, not cleared.
- Berberis: **3,623 passed**, two opt-in cases skipped in the ordinary suite;
  the separate cross-exec relocation/cache reuse case passed. All eight
  installed-library ARM workload checksums passed.
- Graphics/media: **14 native EGL/GLES controls**, **8 native media cases**
  and **10 Java media probe groups** passed. H.264 buffer/surface, VP9 surface
  and native AV1 surface decoding each produced all 60 frames and EOS. AAC
  selection and the Instagram process-local decoder policy passed.
- Instagram: two cold launches, cleanup between launches and Home/resume
  passed. Main PIDs were 5832 and 6375 with no replacement or orphan detected.
  The first screenshot was covered by the notification shade; after collapsing
  it, the second screenshot visibly confirms the loaded Instagram home feed.
  This does not claim two independent visual feed checks.
- Final crash buffer is empty. Zygote 207, system_server 484 and SurfaceFlinger
  262 remained stable across the tests. Host boot ID remained
  `bf0f7a04-7d87-4288-89b5-39e104a55ff8`; the host was not rebooted.

The user's **64 MiB / ahead=1** trial was restored and read back: disk=128 MiB,
cache/prewarm/fallback_monitor/integer_ir/region_bundles=1 and
mode=lite-translate-or-interpret. These runtime properties remain nonpersistent;
restore them after a future Waydroid restart. Native RenderScript remains
disabled, the ARM64 guest library remains available, and the GPU capability
and Instagram native decoder properties remain enabled.

No game benchmark, Genshin scene/performance test, long-session stability run
or new all-app fallback baseline was performed. The earlier ahead-install
Genshin crash remains unexplained; this image task does not claim to fix it.

## Backup and rollback

Complete backup:
`/var/lib/waydroid/deploy-backups/20260926-191039-full-images/`.
It contains the old matched image pair, original overlay_rw/overlay_work,
instance configuration, hashes, manifests and **86 fallback profiles**.
Old image and overlay hashes were rechecked after moving them. The profile
archive was downloaded and verified both as an archive and per member.
All earlier backups were retained.

To roll back, stop the graphical session as noctis, then run the saved
`rollback-images.sh` as root with this exact backup directory as its argument.
It verifies the current pair and backup hashes, stops the container, preserves
the new images/overlays under `rolled-back-new-<timestamp>`, and restores the
old pair and overlays together. Then start the graphical session as noctis,
verify boot and restore the saved runtime properties. It does not clear data.
The helper was syntax checked and saved; rollback was not exercised.

Local evidence: `logs/full-images-20260926-185749/`, notably
`verified-images.json`, `runtime-verification.json`, `backup-verification.json`,
`FINAL_SUMMARY.json`, full test logs, final screenshots and deployment helpers.
Raw application logs/screenshots remain local and were not published.
