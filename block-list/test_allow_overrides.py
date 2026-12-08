from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compile_adguard_domains import compile_categories


class AllowOverrideTests(unittest.TestCase):
    def test_parent_child_and_equal_domains_remove_whole_block_records(self):
        cases = [
            ("||abc.d.com^", "@@||d.com^"),
            ("||d.com^", "@@||abc.d.com^"),
            ("||T.CO^", "@@||t.co^"),
            ("||D.COM.^", "@@||abc.d.com^"),
            ("abc.d.com", "@@||d.com^"),
            ("0.0.0.0 abc.d.com", "@@||d.com^"),
            ("||d.com", "@@||abc.d.com^"),
            ("||d.com^", "@@||abc.d.com"),
        ]
        for block, allow in cases:
            with self.subTest(block=block, allow=allow), TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "rules.txt"
                source.write_text(f"{block}\n{allow}\n||unrelated.example.net^\n")
                output = root / "data"
                report = compile_categories(source, output, "adguard-github")
                self.assertEqual(
                    (output / "adguard-github").read_text(), "domain:unrelated.example.net\n"
                )
                self.assertEqual(report["allow_overrides"]["removed_records"]["block"], 1)

    def test_siblings_and_partial_labels_do_not_overlap(self):
        cases = [
            ("||abc.d.com^", "@@||xyz.d.com^"),
            ("||notd.com^", "@@||d.com^"),
            ("||d.com.evil.example^", "@@||d.com^"),
            ("||d.com^", "@@||notd.com^"),
        ]
        for block, allow in cases:
            with self.subTest(block=block, allow=allow), TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "rules.txt"
                source.write_text(f"{block}\n{allow}\n")
                output = root / "data"
                report = compile_categories(source, output, "adguard-github")
                self.assertEqual(report["allow_overrides"]["removed_records"]["block"], 0)
                self.assertTrue((output / "adguard-github").read_text().strip())

    def test_allow_override_also_applies_to_important_blocks(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "rules.txt"
            source.write_text(
                "||d.com^$important\n@@||abc.d.com^\n"
                "||second.example^ \n@@||second.example^$important\n"
                "||unrelated.example.net^\n"
            )
            output = root / "data"
            report = compile_categories(source, output, "adguard-github")
            self.assertEqual((output / "adguard-github").read_text(), "domain:unrelated.example.net\n")
            self.assertFalse((output / "adguard-github-important-block").exists())
            self.assertEqual(
                report["allow_overrides"]["removed_records"], {"block": 1, "important-block": 1}
            )
            self.assertTrue((output / "adguard-github-allow").exists())
            self.assertTrue((output / "adguard-github-important-allow").exists())

    def test_disabled_and_conditional_exceptions_do_not_become_global_overrides(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "rules.txt"
            source.write_text(
                "||d.com^\n@@||d.com^\n@@||d.com^$badfilter\n"
                "@@||d.com^$client=192.0.2.5\n"
            )
            output = root / "data"
            report = compile_categories(source, output, "adguard-github")
            self.assertEqual((output / "adguard-github").read_text(), "domain:d.com\n")
            self.assertEqual(report["allow_overrides"]["allow_domain_count"], 0)

    def test_other_sources_keep_their_existing_policy(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "rules.txt"
            source.write_text("||d.com^\n@@||abc.d.com^\n")
            output = root / "data"
            report = compile_categories(source, output, "other-source")
            self.assertEqual((output / "other-source").read_text(), "domain:d.com\n")
            self.assertNotIn("allow_overrides", report)

    def test_fully_removed_blocking_category_cannot_replace_a_working_publication(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "rules.txt"
            source.write_text("||t.co^\n@@||t.co^\n")
            with self.assertRaisesRegex(ValueError, "no block rules after allow overrides"):
                compile_categories(source, root / "data", "adguard-github")
            self.assertFalse((root / "data").exists())
