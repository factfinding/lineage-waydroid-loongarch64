import importlib.util
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location(
    "hot_profile", Path(__file__).resolve().parents[1] / "scripts/berberis-hot-profile.py")
PROFILE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROFILE)


class HotProfileTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.elf = self.root / "module.so"
        code = bytearray(4096)
        code[:6] = b"\x7fELF\x02\x01"
        code[18:20] = (183).to_bytes(2, "little")
        code[256:260] = bytes.fromhex("200080d2")
        self.elf.write_bytes(code)
        self.mapping = {"/app/lib.so": str(self.elf)}
        self.record = "BERBERIS_HOT_V1\t100\t200080d2\t/app/lib.so\n"

    def build(self, text):
        path = self.root / "journal.tsv"
        path.write_text(text)
        return PROFILE.build([path], self.mapping)

    def test_round_trip_and_merge_without_absolute_addresses(self):
        result = self.build(self.record * 2)
        region = result["modules"][0]["regions"][0]
        self.assertEqual(region["observations"], 2)
        self.assertEqual(region["file_offset"], 256)
        self.assertEqual(PROFILE.verify(result, self.mapping), 1)
        self.assertNotIn("pc", region)

    def test_changed_module_outside_region_still_rejects(self):
        result = self.build(self.record)
        data = bytearray(self.elf.read_bytes())
        data[2048] = 1
        self.elf.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "module content changed"):
            PROFILE.verify(result, self.mapping)

    def test_decrypted_or_modified_code_is_not_persisted(self):
        result = self.build(self.record.replace("200080d2", "210080d2"))
        self.assertEqual(result["modules"], [])
        self.assertEqual(result["rejected"], {"live_bytes_differ_from_file": 1})

    def test_truncation_bounds_and_invalid_records(self):
        result = self.build(self.record.replace("100", "ffffffffffffffff") +
                            self.record.replace("100", "-1") + "invalid\n" + self.record[:-1])
        self.assertEqual(result["modules"], [])
        self.assertEqual(sum(result["rejected"].values()), 4)

    def test_schema_and_region_corruption(self):
        result = self.build(self.record)
        result["modules"][0]["regions"][0]["size"] = True
        with self.assertRaises(ValueError):
            PROFILE.verify(result, self.mapping)
        result["format"] = "next-version"
        with self.assertRaises(ValueError):
            PROFILE.verify(result, self.mapping)

    def test_non_arm64_and_missing_mapping_are_rejected(self):
        self.elf.write_bytes(b"\0" * 4096)
        result = self.build(self.record)
        self.assertEqual(result["rejected"], {"unsupported_source": 1})
        result = self.build(self.record.replace("/app/lib.so", "/another.so"))
        self.assertEqual(result["rejected"], {"unmapped_module": 1})

    def test_atomic_json_can_be_read_and_verified(self):
        result = self.build(self.record)
        target = self.root / "out" / "profile.json"
        PROFILE.atomic_json(target, result)
        self.assertEqual(PROFILE.verify(PROFILE.read_json(target, PROFILE.MAX_PROFILE), self.mapping), 1)
        self.assertEqual(list(target.parent.iterdir()), [target])


if __name__ == "__main__":
    unittest.main()
