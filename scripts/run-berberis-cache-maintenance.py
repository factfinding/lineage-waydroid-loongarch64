#!/usr/bin/env python3
"""Compare private cache maintenance policies on LA64; never deploy a library.

Run the ordinary correctness suite first. Each benchmark also reloads and
compares all 256 newly persisted records. Both modes use the same executable;
legacy selects the former worker, mapping and small-I/O policies.
"""

import argparse
import hashlib
import json
from pathlib import Path
import shlex
import statistics
import subprocess
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--host", default="la64-root")
    args = parser.parse_args()
    if not 1 <= args.rounds <= 20:
        parser.error("--rounds must be in 1..20")
    args.output.mkdir(parents=True, exist_ok=False)
    remote = f"/data/local/tmp/cache-maintenance-{time.time_ns()}"
    lxc = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--"]

    def run(command, **kwargs):
        return subprocess.run(
            ["ssh", args.host, shlex.join(lxc + command)],
            timeout=300, check=True, **kwargs
        )

    sha = hashlib.sha256(args.binary.read_bytes()).hexdigest()
    metadata = {"binary": str(args.binary.resolve()), "sha256": sha,
                "remote": remote, "rounds": args.rounds, "rows": []}
    (args.output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    uploaded = False
    try:
        with args.binary.open("rb") as stream:
            run(["/system/bin/sh", "-c",
                 f"cat > {shlex.quote(remote)} && chmod 0700 {shlex.quote(remote)}"], stdin=stream)
        uploaded = True
        actual = run(["/system/bin/sha256sum", remote], capture_output=True, text=True).stdout.split()[0]
        assert actual == sha, (actual, sha)
        for trial in range(args.rounds):
            order = ["legacy", "batch"] if trial % 2 == 0 else ["batch", "legacy"]
            for mode in order:
                log = args.output / f"round-{trial + 1}-{mode}.log"
                command = ["/system/bin/timeout", "240", "/system/bin/env",
                           "BERBERIS_CODE_CACHE=0", "BERBERIS_PROFILING=0",
                           f"BERBERIS_CACHE_MAINTENANCE_BENCH={mode}", remote,
                           "--gtest_filter=PersistentCodeCacheTest.MaintenanceBatchBenchmark"]
                with log.open("w") as stream:
                    run(command, stdout=stream, stderr=subprocess.STDOUT)
                rows = [json.loads(line.removeprefix("CACHE_MAINTENANCE "))
                        for line in log.read_text().splitlines()
                        if line.startswith("CACHE_MAINTENANCE ")]
                assert len(rows) == 1 and rows[0]["mode"] == mode, str(log)
                assert "[  PASSED  ] 1 test." in log.read_text(), str(log)
                metadata["rows"].append(dict(trial=trial + 1, **rows[0]))
                (args.output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
                print(json.dumps(metadata["rows"][-1]), flush=True)
        comparison = {}
        for key in ["cpu_us", "wall_us", "mapping_scans", "shard_rewrites", "shard_write_bytes",
                    "read_syscalls", "write_syscalls", "write_bytes", "wchar", "admission_retries"]:
            old = statistics.median(r[key] for r in metadata["rows"] if r["mode"] == "legacy")
            new = statistics.median(r[key] for r in metadata["rows"] if r["mode"] == "batch")
            comparison[key] = {"legacy_median": old, "batch_median": new,
                               "change_percent": 100 * (new / old - 1) if old else None}
        (args.output / "comparison.json").write_text(json.dumps(comparison, indent=2) + "\n")
        print(json.dumps(comparison, indent=2))
    finally:
        if uploaded:
            run(["/system/bin/rm", "-f", remote])
            (args.output / "cleanup.json").write_text(json.dumps({"removed": remote}) + "\n")


if __name__ == "__main__":
    main()
