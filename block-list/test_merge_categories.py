import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from compile_adguard_domains import download_and_compile, merge_categories


class MergeCategoryTests(unittest.TestCase):
    def test_nested_merges_accept_forward_references_and_normalize_members(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "data"
            output.mkdir()
            (output / "leaf").write_text("domain:example.org\n")
            (output / "extra").write_text("full:other.example.org\n")
            manifest = root / "merge.json"
            manifest.write_text(json.dumps({"OUTER": ["INNER", "extra"], "inner": ["leaf", "LEAF"]}))
            report = merge_categories(manifest, output)
            self.assertEqual((output / "inner").read_text(), "include:leaf\n")
            self.assertEqual((output / "outer").read_text(), "include:inner\ninclude:extra\n")
            self.assertEqual(
                report["outer"],
                {"members": ["inner", "extra"], "tag": "ext:block-list.dat:outer"},
            )
            self.assertEqual((output / "leaf").read_text(), "domain:example.org\n")

    def test_invalid_merge_graphs_leave_no_partial_aggregates(self):
        cases = [
            [],
            {"combined": []},
            {"combined": "leaf"},
            {"combined": ["missing"]},
            {"combined": ["empty"]},
            {"combined": ["../leaf"]},
            {"combined": [None]},
            {"combined": ["all"]},
            {"all": ["leaf"]},
            {"leaf": ["extra"]},
            {"combined": ["combined"]},
            {"left": ["right"], "right": ["left"]},
            {"valid": ["leaf"], "invalid": ["missing"]},
            {"MERGE": ["leaf"], "merge": ["leaf"]},
        ]
        for case in cases:
            with self.subTest(case=case), TemporaryDirectory() as temporary:
                root = Path(temporary)
                output = root / "data"
                output.mkdir()
                (output / "leaf").write_text("domain:example.org\n")
                (output / "empty").touch()
                manifest = root / "merge.json"
                manifest.write_text(json.dumps(case))
                with self.assertRaises(ValueError):
                    merge_categories(manifest, output)
                self.assertEqual(sorted(path.name for path in output.iterdir()), ["empty", "leaf"])

    def test_production_merge_includes_all_six_requested_categories(self):
        base = Path(__file__).parent
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            remote = root / "remote.json"
            remote.write_text('{"proxyware-community": "https://example.org/community.txt"}')

            def download(command, **kwargs):
                destination = Path(command[command.index("--output") + 1])
                destination.write_text("||community.example.org^\n")

            output = root / "data"
            with patch("compile_adguard_domains.subprocess.run", side_effect=download):
                report = download_and_compile(
                    remote, output, base / "extra-sources.json", base / "extra-merge.json"
                )
            members = report["merges"]["category-proxyware-all"]["members"]
            self.assertEqual(
                members,
                [
                    "category-proxyware",
                    "category-depin-bandwidth",
                    "category-dvpn-exit",
                    "category-proxy-provider",
                    "category-compute-sharing",
                    "proxyware-community",
                ],
            )
            for member in members:
                self.assertTrue((output / member).is_file())
            self.assertEqual(
                (output / "category-proxyware-all").read_text().splitlines(),
                [f"include:{member}" for member in members],
            )
            self.assertEqual(
                report["merges"]["category-proxyware-all"]["tag"],
                "ext:block-list.dat:category-proxyware-all",
            )
