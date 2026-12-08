import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compile_adguard_domains import compile_categories


class DoHSourceTests(unittest.TestCase):
    def test_source_is_dibdot_active_domains_with_existing_category_name(self):
        manifest = json.loads((Path(__file__).parent / "adguard-sources.json").read_text())
        self.assertEqual(
            manifest["adguard-doh"],
            "https://raw.githubusercontent.com/dibdot/DoH-IP-blocklists/master/doh-domains.txt",
        )

    def test_plain_domains_keep_exact_host_scope_and_record_guard_checks(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "doh.txt"
            source.write_text("dns.google\ncloudflare-dns.com\n# comment\n")
            output = root / "data"
            report = compile_categories(source, output, "adguard-doh")
            self.assertEqual(
                (output / "adguard-doh").read_text(),
                "full:cloudflare-dns.com\nfull:dns.google\n",
            )
            self.assertIn("github.com", report["protected_domains_checked"])
            self.assertIn("t.co", report["protected_domains_checked"])
            self.assertEqual(report["tags"]["block"], "ext:block-list.dat:adguard-doh")

    def test_protected_domain_regressions_fail_before_creating_output(self):
        for rule in (
            "github.com", "api.github.com", "raw.githubusercontent.com", "t.co",
            "||github.com^", "||githubusercontent.com^", "||github.co",
            "||t.co^$important",
        ):
            with self.subTest(rule=rule), TemporaryDirectory() as temporary:
                root = Path(temporary)
                source = root / "doh.txt"
                source.write_text("dns.google\n" + rule + "\n")
                with self.assertRaisesRegex(ValueError, "protected domain"):
                    compile_categories(source, root / "data", "adguard-doh")
                self.assertFalse((root / "data").exists())

    def test_specific_subdomains_do_not_match_protected_parent_hosts(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "doh.txt"
            source.write_text("resolver.github.com\nnotgithub.com\n")
            report = compile_categories(source, root / "data", "adguard-doh")
            self.assertEqual(report["category_records"]["adguard-doh"], 2)
