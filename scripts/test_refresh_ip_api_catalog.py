import base64
import hashlib
import json
import subprocess
import unittest
from unittest.mock import patch

import refresh_ip_api_catalog as catalog
from filter_ip_geo_detect import DEFAULT_POLICY, split_categories

POLICY = json.loads(DEFAULT_POLICY.read_text())
RELEASE_REPO = "owner/rules"


def blob(data):
    raw = data.encode()
    return {"encoding": "base64", "content": base64.b64encode(raw).decode(),
            "sha": hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()}


def snapshot(*roots):
    return {"repository": catalog.REPO, "revision": "1" * 40, "readme_blob_sha": "2" * 40,
            "provider_entries": [{"root": root, "host": root} for root in roots]}


class RefreshTests(unittest.TestCase):
    def test_table_intersection_and_deduplication(self):
        readme = """| [One](https://docs.api-example.co.uk/v1) | Locate an IP | No |
| [Two](https://api-example.co.uk/) | IPv6 lookup | Yes |
| [General](https://unrelated.org/?q=ip) | Email validation | No |
| [Other](https://other.example.com/) | IP database | No |
| [Lookalike](https://evilapi-example.co.uk/) | GeoIP | No |
| [Shared](https://tenant.example.net/) | IP API | No |
| [User](https://user@bad.example/) | IP data | No |
| [Docs](https://docs.full-only.net/) | IP data | No |
| [Direct](https://geo.site.net/) | IP data | No |
"""
        upstream = ("api-example.co.uk @cn\nunrelated.org\nexample.net\n"
                    "bad.example\nfull:full-only.net\nfull:geo.site.net\ninclude:external\n")
        entries, rows = catalog.parse_entries(readme, upstream)
        self.assertEqual(rows, 3)
        self.assertEqual(entries, [{"root": "api-example.co.uk", "host": "api-example.co.uk"},
                                   {"root": "geo.site.net", "host": "geo.site.net"}])

    def test_new_and_removed_services_follow_the_live_catalog(self):
        old = snapshot("a.org", "b.org", "c.org", "retired.org")
        upstream = "a.org\nb.org\nc.org\nretired.org\nwhatismyip.example @cn\nippure.com\n# " + POLICY["internal_api_marker"]
        live = "\n".join(f"| [Test](https://{host}/) | IP info | No |"
                         for host in ["a.org", "b.org", "c.org", "whatismyip.example"])
        with patch.object(catalog, "github", side_effect=[
            blob(json.dumps(old)), {"sha": "a" * 40}, blob(live)
        ]) as github:
            current, source = catalog.refresh(upstream, snapshot("seed.net"), RELEASE_REPO)
        self.assertEqual(source, "live")
        self.assertEqual(current["revision"], "a" * 40)
        self.assertTrue(github.call_args.args[0].endswith("README.md?ref=" + "a" * 40))
        sites, api, _ = split_categories(upstream, {**POLICY, "api_catalog": current})
        self.assertNotIn("whatismyip.example", sites)
        self.assertIn("domain:whatismyip.example @cn", api)
        self.assertNotIn("retired.org", api)

    def test_unavailable_source_or_corruption_reuses_previous_release(self):
        old = snapshot("a.org", "b.org", "c.org")
        corrupt = blob("readme")
        corrupt["sha"] = "0" * 40
        for outcome in [OSError(), subprocess.TimeoutExpired("gh", 30),
                        corrupt, blob("<html>blocked</html>"),
                        blob("| [Test](https://a.org/) | IP info | No |")]:
            with self.subTest(outcome=outcome), patch.object(catalog, "github", side_effect=[
                blob(json.dumps(old)), {"sha": "a" * 40}, outcome
            ]), patch("builtins.print") as notification:
                self.assertEqual(catalog.refresh("a.org", snapshot("seed.net"), RELEASE_REPO),
                                 (old, "release"))
                self.assertIn("::warning::", notification.call_args.args[0])

    def test_seed_only_on_first_build(self):
        seed = snapshot("seed.net")
        with patch.object(catalog, "github", side_effect=[None, OSError()]), patch("builtins.print"):
            self.assertEqual(catalog.refresh("seed.net", seed, RELEASE_REPO), (seed, "seed"))
        for error in [OSError(), blob("{}")]:
            with self.subTest(error=error), patch.object(catalog, "github", side_effect=[error]):
                with self.assertRaisesRegex(RuntimeError, "keeping previous release"):
                    catalog.refresh("seed.net", seed, RELEASE_REPO)
