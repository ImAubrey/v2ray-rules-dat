import tempfile
from pathlib import Path
import unittest
import zipfile

from check_release import ASSETS, TLD_LISTS, ARCHIVE_FILES, sha256, verify


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ASSETS:
            (self.root / name).write_text('{"data":1}')
        for name in TLD_LISTS:
            (self.root / name).touch()
        with zipfile.ZipFile(self.root / "rules.zip", "w") as archive:
            for name in ARCHIVE_FILES:
                archive.write(self.root / name, name)
        for path in self.root.glob("*.sha256sum"):
            path.write_text(sha256(path.with_suffix("")) + "  " + path.stem + "\n")

    def test_draft_must_match_all_assets(self):
        paths = verify(self.root)
        self.assertEqual(len(paths), 17)
        uploaded = [{"name": p.name, "size": p.stat().st_size, "state": "uploaded",
                     "digest": "sha256:" + sha256(p)} for p in paths]
        self.assertEqual(verify(self.root, uploaded), paths)
        with self.assertRaises(ValueError):
            verify(self.root, uploaded[:-1])
        uploaded[0]["digest"] = "sha256:deadbeef"
        with self.assertRaises(ValueError):
            verify(self.root, uploaded)

    def test_block_incomplete_release(self):
        for name in ("geoip.dat", "geosite.dat", "ip-geo-api-catalog.json", "proxy-tld-list.txt"):
            p = self.root / name
            old = p.read_bytes()
            p.unlink()
            with self.assertRaises(ValueError):
                verify(self.root)
            p.write_bytes(old)
        (self.root / "geoip.dat").write_bytes(b"unverified")
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify(self.root)

    def test_archive_matches_individual_files(self):
        (self.root / "reject-list.txt").write_text("stale")
        with self.assertRaisesRegex(ValueError, "ZIP member"):
            verify(self.root)
