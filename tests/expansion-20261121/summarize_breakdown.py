#!/usr/bin/env python3
"""Summarizes the breakdown lines of CompileTimeBenchmark output files."""
import json
import sys

for path in sys.argv[1:]:
    for line in open(path, errors="replace"):
        line = line.strip()
        if not line.startswith('{"file"'):
            continue
        r = json.loads(line)
        mode = r.get("mode")
        name = r["file"].split("/")[-1]
        if mode == "aot-file":
            total, guest = r["file_bytes"], r["guest_bytes"]
            print(f"\n== {name} AOT v{r['version']} file: {total / 2**20:.2f} MiB, "
                  f"guest {guest / 2**20:.2f} MiB, {total / guest:.1f}x")
            for key in ("unit_code", "code_alignment", "source_copies", "reference_bytes",
                        "recovery_bytes", "index", "header_and_padding"):
                print(f"  {key:20s} {r[key] / 2**20:8.2f} MiB {r[key] / total:6.1%} {r[key] / guest:6.2f}x")
            print(f"  references {r['references']}, recovery records {r['recovery_records']}")
            continue
        if mode not in ("aot-v2-code", "units-code", "windows-code"):
            continue
        guest, host, attributed = r["guest_bytes"], r["host_bytes"], r["attributed_bytes"]
        instructions = guest / 4
        print(f"\n== {name} {mode}: guest {guest / 2**20:.2f} MiB, host {host / 2**20:.2f} MiB "
              f"({host / guest:.1f}x), attributed {attributed / host:.1%}")
        costs = {}
        print(f"  {'area':18s} {'MiB':>8s} {'share':>6s} {'x guest':>7s} {'pieces':>9s} {'B/piece':>8s}  costs")
        for area, v in r["areas"].items():
            pieces = v.pop("pieces")
            total = sum(v.values())
            for c, b in v.items():
                costs[c] = costs.get(c, 0) + b
            if not total:
                continue
            detail = ", ".join(f"{c} {b / total:.0%}" for c, b in sorted(v.items(), key=lambda x: -x[1]))
            per = f"{total / pieces:8.0f}" if pieces else "       -"
            print(f"  {area:18s} {total / 2**20:8.2f} {total / host:6.1%} {total / guest:7.2f} {pieces:9d} {per}  {detail}")
        print("  costs over all areas: " + ", ".join(
            f"{c} {b / host:.1%}" for c, b in sorted(costs.items(), key=lambda x: -x[1])))
        nodes = r["nodes"]
        node_bytes = sum(b for _, b in nodes.values())
        node_count = sum(n for n, _ in nodes.values())
        print(f"  IR nodes: {node_count} ({node_count / instructions:.2f} per guest instruction), "
              f"inline {node_bytes / 2**20:.2f} MiB = {node_bytes / host:.1%} of host, "
              f"{node_bytes / node_count / 4:.1f} host insns per node")
        for op, (n, b) in sorted(nodes.items(), key=lambda x: -x[1][1])[:14]:
            print(f"    {op:20s} {n:9d} nodes {b / 2**20:7.2f} MiB {b / host:6.1%}  {b / n / 4:5.1f} insns/node")
