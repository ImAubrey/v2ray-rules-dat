from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from filter_ip_geo_detect import build_categories, split_categories, DEFAULT_POLICY
from generate_all import generate_all

POLICY = json.loads(DEFAULT_POLICY.read_text())
MARKER = "# " + POLICY["internal_api_marker"]


class WebsiteOnlyTests(unittest.TestCase):
    def filter(self,lines):
        sites, _, report = split_categories("\n".join(lines), POLICY)
        return sites, report

    def test_preserves_browser_sites_as_exact_root_and_www(self):
        result,_=self.filter(["whatismyipaddress.com @cn","ippure.com",MARKER])
        self.assertIn("full:whatismyipaddress.com @cn\n",result)
        self.assertIn("full:www.whatismyipaddress.com @cn\n",result)
        self.assertIn("full:ippure.com\n",result)
        self.assertTrue(all(line.startswith(("#","full:")) for line in result.splitlines()))

    def test_removes_public_api_and_same_host_mixed_services(self):
        inputs=["ipinfo.io","ifconfig.me","ifconfig.co","ipify.org","icanhazip.com","ident.me","ip.sb","country.is","ip-api.com","abstractapi.com","dadata.ru","httpbin.org","addr.tools","51degrees.com","iprisk.top","ippure.com",MARKER]
        result,report=self.filter(inputs)
        self.assertEqual([x for x in result.splitlines() if not x.startswith('#')],["full:ippure.com","full:www.ippure.com"])
        self.assertEqual(report['candidate_requests'],0)

    def test_internal_machine_endpoints_are_not_blocked(self):
        result,_=self.filter(["ippure.com",MARKER,"full:checkip.amazonaws.com","full:ip.taobao.com @cn","full:myip.dnsomatic.com","full:ipv4-ip.api.skk.moe","ip.api.skk.moe"])
        for host in ['checkip.amazonaws.com','ip.taobao.com','myip.dnsomatic.com','ipv4-ip.api.skk.moe','ip.api.skk.moe']:
            self.assertNotIn('full:'+host,result)

    def test_known_browser_subdomains_remain_without_parent_expansion(self):
        result,_=self.filter([MARKER,"full:ip.net.coffee","ip.skk.moe"])
        self.assertIn('full:ip.net.coffee\n',result)
        self.assertIn('full:ip.skk.moe\n',result)
        self.assertNotIn('full:net.coffee',result)
        self.assertNotIn('full:skk.moe',result)

    def test_service_includes_and_unknown_roles_are_omitted(self):
        result,report=self.filter(['include:ipip','include:test-ipv6','unclassified.example.com','ippure.com',MARKER])
        self.assertNotIn('include:',result)
        self.assertNotIn('unclassified.example.com',result)
        self.assertEqual(report['removed_source_rules']['included_service_or_connectivity_category'],2)

    def test_api_registry_exclusion_overrides_website_name(self):
        policy=deepcopy(POLICY);policy['service_domains'].append('whatismyip.example')
        result,_,_=split_categories('whatismyip.example\nippure.com\n'+MARKER,policy)
        self.assertNotIn('whatismyip.example',result)

    def test_preserves_exact_host_without_adding_www_alias(self):
        result,_=self.filter(['full:whatismyip.example @cn',MARKER])
        self.assertIn('full:whatismyip.example @cn',result)
        self.assertNotIn('www.whatismyip.example',result)

    def test_rejects_upstream_format_changes_or_empty_results(self):
        for source in ['ippure.com\n',MARKER+'\nregexp:.*',MARKER+'\nipinfo.io']:
            with self.subTest(source=source),self.assertRaises(ValueError):
                split_categories(source,POLICY)


class ApiCategoryTests(unittest.TestCase):
    def setUp(self):
        self.policy = deepcopy(POLICY)
        self.policy["api_catalog"]["provider_entries"] = [
            {"root": "example.com", "host": "docs.example.com"},
            {"root": "example.com", "host": "example.com"},
            {"root": "whatismyip.example", "host": "whatismyip.example"},
        ]

    def test_catalog_intersection_retains_rule_scope_and_attributes(self):
        source = "\n".join(["example.com @cn", "example.com @extra",
                            "full:whatismyip.example @!cn", "ippure.com",
                            "ifconfig.me", "notexample.com", "include:test-ipv6",
                            MARKER, "full:checkip.amazonaws.com"])
        sites, api, report = split_categories(source, self.policy)
        self.assertEqual(api.splitlines(), ["domain:example.com @cn @extra",
                                            "full:whatismyip.example @!cn"])
        self.assertEqual(report["api_rules"], 2)
        self.assertNotIn("whatismyip.example", sites)
        self.assertIn("full:ippure.com\n", sites)

    def test_never_synthesizes_provider_root_from_full_endpoint(self):
        source = "ippure.com\n" + MARKER + "\nfull:api.example.com @cn"
        _, api, _ = split_categories(source, self.policy)
        self.assertEqual(api, "full:api.example.com @cn\n")

    def test_empty_intersection_and_name_collision_leave_sources_intact(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary)
            source = data / "category-ip-geo-detect"
            source.write_text("ippure.com\n" + MARKER)
            before = source.read_bytes()
            with self.assertRaisesRegex(ValueError, "no upstream rules"):
                build_categories(source, self.policy)
            api = data / "category-ip-geo-api"
            self.assertFalse(api.exists())
            api.write_text("existing.example\n")
            with self.assertRaisesRegex(ValueError, "overwrite"):
                build_categories(source, self.policy)
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(api.read_text(), "existing.example\n")

    def test_build_publishes_both_categories_through_all(self):
        with tempfile.TemporaryDirectory() as temporary:
            data = Path(temporary)
            source = data / "category-ip-geo-detect"
            source.write_text("ippure.com\nipify.org\nip99.com @cn\nhttpbin.org\n" + MARKER)
            build_categories(source, POLICY)
            self.assertEqual((data / "category-ip-geo-api").read_text().splitlines(),
                             ["domain:ip99.com @cn", "domain:ipify.org"])
            self.assertEqual(generate_all(data), ["category-ip-geo-api", "category-ip-geo-detect"])
            self.assertNotIn("ipify.org", source.read_text())
