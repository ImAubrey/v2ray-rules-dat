import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import build


class AdGuardTests(unittest.TestCase):
    def test_classification(self):
        for kind, rules in {
            None: ["", "# example", "! comment", "[Adblock Plus 2.0]"],
            "domain": ["||example.org^", "@@||example.org^$important", "test.example"],
            "hosts": ["0.0.0.0 ads.example"],
            "regex": ["||foo.example-*"],
            "modify": ["##.ad-panel", "||ads.example^$third-party", "||*^$dnstype=HTTPS"],
        }.items():
            for rule in rules:
                with self.subTest(rule=rule):
                    self.assertEqual(build.classify(rule), kind)

    def test_formats_and_exceptions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.write_text("||example.com^\n||example.com^\n0.0.0.0 ad.test\n##.ad\n")
            local = root / "mylist.txt"
            local.write_text("@@||t.co^\n||example.com^\n")
            groups, report = build.collect([("upstream", source), ("mylist.txt", local)])
            self.assertEqual(len(report), 2)
            build.export(groups, root / "out")
            all_rules = (root / "out/all.txt").read_text().splitlines()[1:]
            self.assertEqual(all_rules.count("||example.com^"), 1)
            self.assertIn("@@||t.co^", all_rules)
            self.assertIn("##.ad", all_rules)
            self.assertIn("0.0.0.0 ad.test", all_rules)
            self.assertEqual((root / "out/adgh.txt").read_text().splitlines()[1:], ["@@||t.co^", "||example.com^"])
            self.assertEqual(len(list((root / "out").glob("*.txt"))), 6)

    def test_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "upstreams.txt"
            for value in ("http://bad.test", "https://a.test\nhttps://a.test", ""):
                src.write_text(value)
                with self.assertRaises(ValueError):
                    build.read_urls(src)
            src.write_text("https://test.example/ads")
            with patch("build.download", side_effect=OSError("offline")), self.assertRaises(OSError):
                build.build(root, root / "out")
            self.assertFalse((root / "out").exists())
            for invalid in ("<html>404</html>", "!", "", "abc\x00xyz"):
                src.write_text(invalid)
                with self.assertRaises(ValueError):
                    build.collect([("remote", src)])
