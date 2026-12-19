from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compile_adguard_domains import download_and_compile


class MergedAdGuardTests(unittest.TestCase):
    def test_generated_main_and_separate_custom_group(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            manifest = root / "remote.json"
            manifest.write_text("{}")
            local = root / "local.json"
            local.write_text('{"adguard-aubrey-custom":"personal.txt"}')
            (root / "personal.txt").write_text("||test.example^$important\n")
            source = root / "all.txt"
            source.write_text("||t.co^\n@@||t.co^\n||ad.example^\n")
            out = root / "data"
            report = download_and_compile(manifest, out, local, generated_adguard=source)
            self.assertEqual((out / "adguard-github").read_text(), "domain:ad.example\n")
            self.assertEqual(report["sources"]["adguard-github"]["source"]["type"], "generated")
            self.assertEqual((out / "adguard-aubrey-custom-important-block").read_text(), "domain:test.example\n")
            manifest.write_text('{"adguard-github":"https://example.org/all.txt"}')
            with self.assertRaisesRegex(ValueError, "duplicate generated"):
                download_and_compile(manifest, out, local, generated_adguard=source)
