import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import refresh_unwelcome_domains as unwelcome


def script(origins, fallback="https://api.smartrecoedge.com"):
    config = {"fallbackOrigin": fallback, "domainPool": {"origins": origins}}
    return f"window.__SMART_AD_CONFIG__={json.dumps(config)};window.other={{}};"


class RefreshUnwelcomeDomainsTest(unittest.TestCase):
    def test_reads_registrable_domains(self):
        accepted, refused = unwelcome.pool_domains(
            script(["https://api.getsmartreco.cc", "https://api.adreco.cc", "https://a.b.smartxreco.com:8443"])
        )
        self.assertEqual(
            accepted, {"getsmartreco.cc", "adreco.cc", "smartxreco.com", "smartrecoedge.com"}
        )
        self.assertEqual(refused, set())

    def test_leaves_out_unrelated_hosts(self):
        hosts = ["www.google.com", "smartreco.cc.example.com", "notsmartreco.cc", "1.1.1.1", "com"]
        accepted, refused = unwelcome.pool_domains(
            script(["https://api.smartreco.cc"] + [f"https://{host}" for host in hosts])
        )
        self.assertEqual(accepted, {"smartreco.cc", "smartrecoedge.com"})
        self.assertEqual(refused, set(hosts))

    def test_rejects_pages_without_a_usable_pool(self):
        for page in ("<html></html>", script([]), script(["https://example.com"], "https://example.com")):
            with self.subTest(page=page), self.assertRaises(ValueError):
                unwelcome.pool_domains(page)

    def test_keeps_known_domains_and_writes_only_changes(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            output = Path(folder) / "list"
            output.write_text("# header\nsmartrecoold.com\n", encoding="utf-8")
            with mock.patch.object(unwelcome, "fetch", return_value=script(["https://api.adreco.cc"])):
                unwelcome.refresh(output)
                first = output.read_text(encoding="utf-8")
                output.write_text(first.replace("# Generated", "# Kept"), encoding="utf-8")
                unwelcome.refresh(output)
            self.assertEqual(
                first.splitlines()[1:], ["adreco.cc", "smartrecoedge.com", "smartrecoold.com"]
            )
            self.assertTrue(output.read_text(encoding="utf-8").startswith("# Kept"))

    def test_uses_urlscan_when_the_fixed_site_fails(self):
        def fetch(url, user_agent=unwelcome.PAGE_USER_AGENT):
            if url == unwelcome.URLSCAN_SEARCH:
                self.assertNotIn("Mozilla", user_agent)
                pages = [{"domain": "a.mirror.cc", "apexDomain": "mirror.cc"}, {"domain": "b.other.cc"}]
                return json.dumps({"results": [{"page": page} for page in pages]})
            if "b.other.cc" in url:
                return script(["https://api.smartrecox.com"])
            raise OSError("unreachable")

        with mock.patch.object(unwelcome, "fetch", side_effect=fetch), contextlib.redirect_stderr(io.StringIO()):
            with contextlib.redirect_stdout(io.StringIO()):
                accepted, _ = unwelcome.read_pool()
        self.assertEqual(accepted, {"smartrecox.com", "smartrecoedge.com"})


if __name__ == "__main__":
    unittest.main()
