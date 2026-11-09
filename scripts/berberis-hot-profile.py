#!/usr/bin/env python3
"""Build/verify portable hot-region hints; never load or execute cached code."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


FORMAT = "berberis-arm64-hot-profile-v1"
MAX_JOURNAL = 4 * 1024 * 1024
MAX_RECORDS = 65536
MAX_MODULES = 128
MAX_PROFILE = 32 * 1024 * 1024


class Source:
    def __init__(self, path):
        self.file = open(path, "rb")
        self.before = os.fstat(self.file.fileno())
        header = self.file.read(64)
        if (len(header) != 64 or header[:6] != b"\x7fELF\x02\x01"
                or int.from_bytes(header[18:20], "little") != 183):
            self.file.close()
            raise ValueError("source is not a little-endian ARM64 ELF")
        self.file.seek(0)
        digest = hashlib.sha256()
        for data in iter(lambda: self.file.read(1024 * 1024), b""):
            digest.update(data)
        self.sha256 = digest.hexdigest()

    def stable(self):
        after = os.fstat(self.file.fileno())
        return all(getattr(self.before, key) == getattr(after, key)
                   for key in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))

    def read(self, offset, size):
        return os.pread(self.file.fileno(), size, offset)

    def close(self):
        self.file.close()


def read_json(path, limit):
    with open(path, "rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("JSON input exceeds size limit")
    return json.loads(data)


def module_map(path):
    mapping = read_json(path, 1024 * 1024)
    if (not isinstance(mapping, dict) or len(mapping) > MAX_MODULES
            or any(not isinstance(k, str) or not k.startswith("/")
                   or not isinstance(v, str) for k, v in mapping.items())):
        raise ValueError("module map must map absolute Android paths to local ELF files")
    return mapping


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def build(journals, mapping):
    if len(journals) > 128:
        raise ValueError("too many journals")
    modules, sources, rejected = {}, {}, {}
    records = 0

    def reject(reason):
        rejected[reason] = rejected.get(reason, 0) + 1

    try:
        for path in journals:
            with open(path, "rb") as stream:
                data = stream.read(MAX_JOURNAL + 1)
            if len(data) > MAX_JOURNAL:
                raise ValueError("journal exceeds runtime size limit")
            for raw in data.splitlines(keepends=True):
                records += 1
                if records > MAX_RECORDS:
                    raise ValueError("too many records")
                if len(raw) > 8192 or not raw.endswith(b"\n"):
                    reject("truncated_or_oversized_record")
                    continue
                try:
                    version, offset, code, android_path = raw[:-1].decode("utf-8").split("\t")
                    if (version != "BERBERIS_HOT_V1" or not re.fullmatch(r"[0-9a-f]{1,16}", offset)
                            or not re.fullmatch(r"[0-9a-f]{8,2048}", code)
                            or len(code) % 8 or not android_path.startswith("/")
                            or any(c in android_path for c in "\x00\r\n")):
                        raise ValueError("invalid record")
                    offset, code = int(offset, 16), bytes.fromhex(code)
                except (ValueError, UnicodeError):
                    reject("invalid_record")
                    continue
                if android_path not in mapping:
                    reject("unmapped_module")
                    continue
                if android_path not in sources:
                    try:
                        sources[android_path] = Source(mapping[android_path])
                    except (OSError, ValueError):
                        sources[android_path] = None
                source = sources[android_path]
                if source is None:
                    reject("unsupported_source")
                    continue
                if offset > source.before.st_size - len(code) or source.read(offset, len(code)) != code:
                    reject("live_bytes_differ_from_file")
                    continue
                module = modules.setdefault(android_path, {
                    "path": android_path, "sha256": source.sha256,
                    "size": source.before.st_size, "regions": {},
                })
                key = (offset, len(code))
                region = module["regions"].setdefault(key, {
                    "file_offset": offset, "size": len(code),
                    "sha256": hashlib.sha256(code).hexdigest(), "observations": 0,
                })
                region["observations"] += 1
        for path in list(modules):
            if not sources[path].stable():
                del modules[path]
                reject("source_changed_during_build")
        result = []
        for path in sorted(modules):
            module = modules[path]
            module["regions"] = [v for _, v in sorted(module["regions"].items())]
            result.append(module)
        return {"format": FORMAT, "kind": "observed-gear-up-hints", "modules": result,
                "input_records": records, "rejected": rejected}
    finally:
        for source in sources.values():
            if source is not None:
                source.close()


def verify(profile, mapping):
    if (not isinstance(profile, dict) or profile.get("format") != FORMAT
            or profile.get("kind") != "observed-gear-up-hints"):
        raise ValueError("unsupported profile format")
    modules = profile.get("modules")
    if not isinstance(modules, list) or len(modules) > MAX_MODULES:
        raise ValueError("invalid module list")
    verified, seen = 0, set()
    for module in modules:
        if not isinstance(module, dict):
            raise ValueError("invalid module")
        path = module.get("path")
        if not isinstance(path, str) or path not in mapping or path in seen:
            raise ValueError("unmapped or duplicate module")
        seen.add(path)
        source = Source(mapping[path])
        try:
            if source.sha256 != module.get("sha256") or source.before.st_size != module.get("size"):
                raise ValueError("module content changed")
            regions = module.get("regions")
            if not isinstance(regions, list) or len(regions) > MAX_RECORDS - verified:
                raise ValueError("invalid region list")
            offsets = set()
            for region in regions:
                if not isinstance(region, dict):
                    raise ValueError("invalid region")
                offset, size = region.get("file_offset"), region.get("size")
                count = region.get("observations")
                if (type(offset) is not int or type(size) is not int or type(count) is not int
                        or offset < 0 or size < 4 or size > 1024 or size % 4
                        or count < 1 or count > MAX_RECORDS
                        or offset > source.before.st_size - size or (offset, size) in offsets):
                    raise ValueError("invalid region bounds or count")
                offsets.add((offset, size))
                if hashlib.sha256(source.read(offset, size)).hexdigest() != region.get("sha256"):
                    raise ValueError("region content changed")
                verified += 1
            if not source.stable():
                raise ValueError("source changed during verification")
        finally:
            source.close()
    return verified


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("build")
    create.add_argument("--journal", nargs="+", required=True)
    create.add_argument("--module-map", required=True)
    create.add_argument("--output", required=True)
    check = commands.add_parser("verify")
    check.add_argument("--module-map", required=True)
    check.add_argument("--profile", required=True)
    args = parser.parse_args()
    try:
        mapping = module_map(args.module_map)
        if args.command == "build":
            result = build(args.journal, mapping)
            atomic_json(args.output, result)
            print(json.dumps({"modules": len(result["modules"]), "rejected": result["rejected"]}))
        else:
            print(json.dumps({"verified_regions": verify(read_json(args.profile, MAX_PROFILE), mapping)}))
    except (OSError, ValueError) as error:
        parser.exit(1, f"profile error: {error}\n")


if __name__ == "__main__":
    main()
