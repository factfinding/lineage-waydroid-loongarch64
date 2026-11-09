#!/usr/bin/env python3
"""Development-host entry point; status/build only, no deployment."""
import argparse, hashlib, json, os, subprocess
from pathlib import Path
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("action", choices=["status", "build"])
p.add_argument("--aosp", type=Path, default=Path(__file__).resolve().parents[2] / "lineage-waydroid-23.2")
a = p.parse_args()
root = a.aosp.resolve()
if a.action == "status":
    manifest = Path(__file__).resolve().parents[1] / "tests/backend-state-20261109/backend-fp-policy-20261103/final-source-hashes.json"
    failures = []
    for name, expected in json.loads(manifest.read_text()).items():
        f = root / "frameworks/libs/binary_translation" / name
        actual = hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None
        if actual != expected:
            failures.append(name)
    print(json.dumps({"reference": "native88d source subset, 2026-11-03", "mismatches": failures}, indent=2))
    raise SystemExit(bool(failures))
if not (root / "build/envsetup.sh").is_file():
    p.error("Android source tree not found")
subprocess.run(["bash", "-c", "source build/envsetup.sh && lunch lineage_waydroid_loongarch64-bp4a-userdebug && m -j8 libberberis_arm64"], cwd=root, check=True)
