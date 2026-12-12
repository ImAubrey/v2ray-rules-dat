from copy import deepcopy
import json
from pathlib import Path
import unittest

from filter_ip_geo_detect import narrow_to_websites, DEFAULT_POLICY

POLICY = json.loads(DEFAULT_POLICY.read_text())
MARKER = "# " + POLICY["internal_api_marker"]


class WebsiteOnlyTests(unittest.TestCase):
    def filter(self,lines):
        return narrow_to_websites("\n".join(lines),POLICY)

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
        result,_=narrow_to_websites('whatismyip.example\nippure.com\n'+MARKER,policy)
        self.assertNotIn('whatismyip.example',result)

    def test_preserves_exact_host_without_adding_www_alias(self):
        result,_=self.filter(['full:whatismyip.example @cn',MARKER])
        self.assertIn('full:whatismyip.example @cn',result)
        self.assertNotIn('www.whatismyip.example',result)

    def test_rejects_upstream_format_changes_or_empty_results(self):
        for source in ['ippure.com\n',MARKER+'\nregexp:.*',MARKER+'\nipinfo.io']:
            with self.subTest(source=source),self.assertRaises(ValueError):
                narrow_to_websites(source,POLICY)
