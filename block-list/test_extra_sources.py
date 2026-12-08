import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from compile_adguard_domains import download_and_compile, load_local_sources


class ExtraSourceTests(unittest.TestCase):
    def test_combines_downloaded_and_local_sources_without_merging_their_policies(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            remote = root / "remote.json"
            remote.write_text('{"adguard-github": "https://example.org/all.txt"}')
            local = root / "extra.json"
            local.write_text('{"category-proxyware": "proxyware.txt"}')
            content = "||traffmonetizer.io^\n||traffmonetizer.com^\n"
            (root / "proxyware.txt").write_text(content)

            def download(command, **kwargs):
                self.assertTrue(kwargs["check"])
                destination = Path(command[command.index("--output") + 1])
                destination.write_text(
                    "||ads.example.org^\n||blocked.example.net^\n@@||safe.ads.example.org^\n"
                )

            with patch("compile_adguard_domains.subprocess.run", side_effect=download) as fetch:
                output = root / "data"
                report = download_and_compile(remote, output, local)
            fetch.assert_called_once()
            self.assertEqual((output / "adguard-github").read_text(), "domain:blocked.example.net\n")
            self.assertEqual((output / "adguard-github-allow").read_text(), "domain:safe.ads.example.org\n")
            self.assertEqual(
                (output / "category-proxyware").read_text(),
                "domain:traffmonetizer.com\ndomain:traffmonetizer.io\n",
            )
            entry = report["sources"]["category-proxyware"]
            self.assertEqual(entry["source"], {"type": "local", "path": "proxyware.txt"})
            self.assertEqual(entry["input_sha256"], hashlib.sha256(content.encode()).hexdigest())
            self.assertEqual(entry["tags"]["block"], "ext:block-list.dat:category-proxyware")
            self.assertEqual(
                report["sources"]["adguard-github"]["source"],
                {"type": "https", "url": "https://example.org/all.txt"},
            )

    def test_local_paths_are_relative_to_the_manifest_and_cannot_escape_it(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            lists = root / "lists"
            lists.mkdir()
            (lists / "rules.txt").write_text("||example.org^\n")
            manifest = lists / "extra.json"
            manifest.write_text('{"EXTRA": "rules.txt"}')
            self.assertEqual(load_local_sources(manifest), {"extra": lists / "rules.txt"})
            (root / "outside.txt").write_text("||outside.example^\n")
            (lists / "escape.txt").symlink_to(root / "outside.txt")
            for path in ("../outside.txt", "escape.txt", str(root / "outside.txt"), "", "missing.txt"):
                with self.subTest(path=path):
                    manifest.write_text(json.dumps({"extra": path}))
                    with self.assertRaises(ValueError):
                        load_local_sources(manifest)

    def test_duplicate_tags_are_rejected_before_download_or_output(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "rules.txt"
            source.write_text("||example.org^\n")
            remote = root / "remote.json"
            remote.write_text('{"ADGUARD-GITHUB": "https://example.org/rules.txt"}')
            local = root / "local.json"
            local.write_text('{"adguard-github": "rules.txt"}')
            output = root / "data"
            with patch("compile_adguard_domains.subprocess.run") as fetch:
                with self.assertRaisesRegex(ValueError, "duplicate remote/local"):
                    download_and_compile(remote, output, local)
                fetch.assert_not_called()
            self.assertFalse(output.exists())
            for contents in (
                '{"extra": "rules.txt", "extra": "rules.txt"}',
                '{"extra": "rules.txt", "EXTRA": "rules.txt"}',
                '{"all": "rules.txt"}',
                '{"../extra": "rules.txt"}',
                '{"extra": 123}',
                "[]",
            ):
                with self.subTest(contents=contents):
                    local.write_text(contents)
                    with self.assertRaises(ValueError):
                        load_local_sources(local)

    def test_checked_in_lists_keep_compute_and_provider_access_out_of_proxyware(self):
        base = Path(__file__).parent
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            remote = root / "remote.json"
            remote.write_text("{}")
            output = root / "data"
            report = download_and_compile(remote, output, base / "extra-sources.json")
            main = (output / "category-proxyware").read_text().splitlines()
            self.assertIn("domain:traffmonetizer.io", main)
            self.assertIn("domain:traffmonetizer.com", main)
            self.assertIn("domain:pawns.app", main)
            self.assertNotIn("domain:fluidstack.io", main)
            self.assertNotIn("domain:loadteam.com", main)
            self.assertNotIn("domain:brightdata.com", main)
            self.assertIn("domain:loadteam.com", (output / "category-compute-sharing").read_text().splitlines())
            self.assertIn("domain:brightdata.com", (output / "category-proxy-provider").read_text().splitlines())
            for entry in report["sources"].values():
                self.assertEqual(entry["skipped_rules"], {})
            # Only explicit policy categories are created, with no implicit ALL.
            self.assertFalse((output / "all").exists())
