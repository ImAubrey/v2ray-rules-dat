import tempfile
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from refresh_wechat_rules import MEDIA_LIBRARY, refresh, render_rules


CURRENT_URL = "https://dldir1v6.qq.com/weixin/android/weixin8081android3240_0x28005131_arm64_1.apk"


class RefreshWeChatRulesTest(unittest.TestCase):
    def test_adds_exact_media_hosts_and_preserves_older_hosts(self):
        rules = render_rules(
            CURRENT_URL,
            ["full:oldmmsns.qpic.cn"],
            {
                "newmmsns.qpic.cn": {MEDIA_LIBRARY},
                "wxappthumb.tc.qq.com.cn": {MEDIA_LIBRARY},
                "mail.qq.com": {MEDIA_LIBRARY},
                "assetmmsns.qpic.cn": {"assets/example.js"},
                "qpic.cn": {MEDIA_LIBRARY},
            },
        )
        self.assertEqual(
            [line for line in rules.splitlines() if not line.startswith("#")],
            [
                "full:newmmsns.qpic.cn",
                "full:oldmmsns.qpic.cn",
                "full:wxappthumb.tc.qq.com.cn",
            ],
        )

    def test_stops_when_expected_media_domains_are_missing(self):
        with self.assertRaisesRegex(ValueError, "No matching"):
            render_rules(CURRENT_URL, ["full:oldmmsns.qpic.cn"], {"mail.qq.com": {MEDIA_LIBRARY}})

    def test_unchanged_or_older_apk_skips_download(self):
        older_url = CURRENT_URL.replace("android3240_", "android3220_")
        same_version_url = CURRENT_URL.replace("dldir1v6.qq.com", "dldir1.qq.com")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "wechat-apk"
            original = f"# APK: {CURRENT_URL}\nfull:oldmmsns.qpic.cn\n"
            output.write_text(original, encoding="utf-8")
            for url in (CURRENT_URL, same_version_url, older_url):
                with (
                    self.subTest(url=url),
                    patch("refresh_wechat_rules.official_apk_url", return_value=url),
                    patch("refresh_wechat_rules.download_official") as download,
                ):
                    refresh(output, output.parent, "apksigner")
                    download.assert_not_called()
                    self.assertEqual(output.read_text(encoding="utf-8"), original)

    def test_new_apk_changes_rules_only_after_verification(self):
        older_url = CURRENT_URL.replace("android3240_", "android3220_")
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "wechat-apk"
            original = f"# APK: {older_url}\nfull:oldmmsns.qpic.cn\n"
            output.write_text(original, encoding="utf-8")
            apk = output.parent / "signed.apk"
            with (
                patch("refresh_wechat_rules.official_apk_url", return_value=CURRENT_URL),
                patch("refresh_wechat_rules.download_official", return_value=(apk, CURRENT_URL)),
                patch("refresh_wechat_rules.verify_signer") as verify,
                patch("refresh_wechat_rules.scan", return_value=({"newmmsns.qpic.cn": {MEDIA_LIBRARY}}, set())) as scan,
            ):
                verify.side_effect = subprocess.CalledProcessError(1, "apksigner")
                with self.assertRaises(subprocess.CalledProcessError):
                    refresh(output, output.parent, "apksigner")
                scan.assert_not_called()
                self.assertEqual(output.read_text(encoding="utf-8"), original)

                verify.side_effect = None
                refresh(output, output.parent, "apksigner")
                verify.assert_called_with(apk, "apksigner")
                scan.assert_called_once_with(apk)
                updated = output.read_text(encoding="utf-8")
                self.assertIn(f"# APK: {CURRENT_URL}\n", updated)
                self.assertIn("full:newmmsns.qpic.cn\n", updated)
                self.assertIn("full:oldmmsns.qpic.cn\n", updated)
