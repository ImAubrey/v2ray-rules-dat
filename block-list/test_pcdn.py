import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compile_adguard_domains import compile_sources, load_local_sources, merge_categories, rules


BASE = Path(__file__).parent
# Explicit policy: review a zone expansion or a new supplier separately.
VENDORS = {
    "xy": {"sd-gl.xinqiucc.com", "seeds-open.xinqiucc.com", "sd-glsky.xycdn.com",
           "xyp-n.kuiniuca.com"},
    "tencent": {"apd-vodp2plogin.teg.tencent-cloud.net", "apd-vodp2pnat.teg.tencent-cloud.net"},
    "baidu": {"alltbcsp2p.baidu.com", "nj.t.bcsp2p.baidu.com"},
    "bilibili": {"ks-sh-tracker-02.biliapi.net", "||mcdn.bilivideo.cn^"},
}


class PCDNTests(unittest.TestCase):
    def test_policy_union_and_scope(self):
        tags = {"category-pcdn-" + v: hosts for v, hosts in VENDORS.items()}
        all_sources = load_local_sources(BASE / "extra-sources.json")
        subset = {name: source for name, source in all_sources.items() if name.startswith("category-pcdn")}
        self.assertEqual(set(subset), set(tags))
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            report = compile_sources(subset, out)
            groups = json.loads((BASE / "extra-merge.json").read_text())
            self.assertEqual(set(groups["category-pcdn"]), set(tags))
            self.assertEqual(len(groups["category-pcdn"]), len(tags))
            self.assertFalse(any(name.startswith("category-pcdn") for name in groups["category-proxyware-all"]))
            manifest = out / "merge.json"
            manifest.write_text(json.dumps({"category-pcdn": groups["category-pcdn"]}))
            union = merge_categories(manifest, out)["category-pcdn"]
            self.assertEqual(union["tag"], "ext:block-list.dat:category-pcdn")
            for tag, hosts in tags.items():
                self.assertEqual(sorted(rules(subset[tag])), sorted(hosts))
                expected = {"domain:" + h[2:-1] if h.startswith("||") else "full:" + h for h in hosts}
                self.assertEqual(set((out / tag).read_text().splitlines()), expected)
                self.assertEqual(report["sources"][tag]["skipped_rules"], {})
            self.assertFalse((out / "all").exists())

    def test_unverified_sources_are_not_published(self):
        sources = load_local_sources(BASE / "extra-sources.json")
        for vendor in ("bytedance", "ali", "iqiyi"):
            self.assertNotIn("category-pcdn-" + vendor, sources)
            self.assertEqual(list(rules(BASE / "extra-data" / "pcdn" / (vendor + ".txt"))), [])


class PCDNAdIntegrationTests(unittest.TestCase):
    def test_ads_and_plain_text_share_one_policy(self):
        from pcdn_ads import policy, add_geosite, write_lines
        groups = policy()
        with TemporaryDirectory() as td:
            out = Path(td)
            for name in ("category-ads", "category-ads-all"):
                (out / name).write_text("ad.test")
            reject = out / "reject.txt"
            reject.write_text("ad.test\n")
            deny = out / "deny"
            deny.touch()
            add_geosite(groups, out, reject, deny)
            for name in ("category-ads", "category-ads-all"):
                self.assertEqual((out / name).read_text(), "ad.test\ninclude:category-pcdn\n")
            self.assertEqual(len((out / "category-pcdn").read_text().splitlines()), 4)
            self.assertEqual(len(reject.read_text().splitlines()), 11)
            self.assertEqual((out / "category-pcdn-bilibili").read_text().splitlines(),
                             ["domain:mcdn.bilivideo.cn", "full:ks-sh-tracker-02.biliapi.net"])
            adguard = out / "category-pcdn.txt"
            write_lines(adguard, (v for group in groups.values() for v in group.values()))
            self.assertEqual(set(adguard.read_text().splitlines()), set.union(*VENDORS.values()))

    def test_ad_exclusion_does_not_erase_independent_rules(self):
        from pcdn_ads import add_geosite, policy
        with TemporaryDirectory() as td:
            out = Path(td)
            for name in ("category-ads", "category-ads-all", "reject.txt"):
                (out / name).write_text("ad.test\n")
            deny = out / "deny"
            deny.write_text("sd-gl.xinqiucc.com\nxy.mcdn.bilivideo.cn\n")
            add_geosite(policy(), out, out / "reject.txt", deny)
            for name in ("category-ads", "category-ads-all", "reject.txt"):
                ruleset = (out / name).read_text()
                self.assertNotIn("include:category-pcdn", ruleset)
                self.assertNotIn("sd-gl.xinqiucc.com", ruleset)
                self.assertNotIn("mcdn.bilivideo.cn", ruleset)
                self.assertIn("nj.t.bcsp2p.baidu.com", ruleset)
            self.assertIn("sd-gl.xinqiucc.com", (out / "category-pcdn-xy").read_text())
