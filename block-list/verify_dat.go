package main

import (
	"encoding/json"
	"fmt"
	"os"
	"regexp"
	"strings"

	"github.com/v2fly/v2ray-core/v5/app/router/routercommon"
	"google.golang.org/protobuf/proto"
)

type domainKey struct {
	kind  routercommon.Domain_Type
	value string
}

func covered(domain *routercommon.Domain, rules map[domainKey]bool) bool {
	kind, value := domain.GetType(), domain.GetValue()
	if rules[domainKey{kind, value}] {
		return true
	}
	if kind != routercommon.Domain_Full && kind != routercommon.Domain_RootDomain {
		return false
	}
	for {
		if rules[domainKey{routercommon.Domain_RootDomain, value}] {
			return true
		}
		_, parent, found := strings.Cut(value, ".")
		if !found {
			return false
		}
		value = parent
	}
}

func hostnameRule(domain *routercommon.Domain) (string, bool) {
	value := domain.GetValue()
	switch domain.GetType() {
	case routercommon.Domain_RootDomain, routercommon.Domain_Full:
		return strings.ToLower(value), true
	case routercommon.Domain_Regex:
		const prefix = `(^|\.)`
		if strings.HasPrefix(value, prefix) {
			host := strings.ReplaceAll(strings.TrimPrefix(value, prefix), `\.`, ".")
			if host != "" && !strings.ContainsAny(host, `\^$*+?[](){}`) {
				return strings.ToLower(host), true
			}
		}
	}
	return "", false
}

func verifyAllowOverrides(name string, tags map[string][]*routercommon.Domain) error {
	allowed := make(map[string]bool)
	ancestors := make(map[string]bool)
	for _, suffix := range []string{"-ALLOW", "-IMPORTANT-ALLOW"} {
		for _, domain := range tags[strings.ToUpper(name)+suffix] {
			if host, ok := hostnameRule(domain); ok {
				allowed[host] = true
				for {
					ancestors[host] = true
					_, parent, found := strings.Cut(host, ".")
					if !found {
						break
					}
					host = parent
				}
			}
		}
	}
	for _, suffix := range []string{"", "-IMPORTANT-BLOCK"} {
		for _, domain := range tags[strings.ToUpper(name)+suffix] {
			host, ok := hostnameRule(domain)
			if !ok {
				return fmt.Errorf("%s has a block rule whose hostname cannot be verified", name)
			}
			overlap := ancestors[host]
			for !overlap {
				if allowed[host] {
					overlap = true
					break
				}
				_, parent, found := strings.Cut(host, ".")
				if !found {
					break
				}
				host = parent
			}
			if overlap {
				return fmt.Errorf("%s block %q overlaps its allow list", name, domain.GetValue())
			}
		}
	}
	return nil
}

func verifyProtectedDomains(name string, protected []string, tags map[string][]*routercommon.Domain) error {
	if len(protected) == 0 {
		return nil
	}
	for _, suffix := range []string{"", "-IMPORTANT-BLOCK"} {
		for _, domain := range tags[strings.ToUpper(name)+suffix] {
			value := domain.GetValue()
			for _, target := range protected {
				var matches bool
				switch domain.GetType() {
				case routercommon.Domain_RootDomain:
					matches = target == value || strings.HasSuffix(target, "."+value)
				case routercommon.Domain_Full:
					matches = target == value
				case routercommon.Domain_Plain:
					matches = strings.Contains(target, value)
				case routercommon.Domain_Regex:
					pattern, err := regexp.Compile(value)
					if err != nil {
						return err
					}
					matches = pattern.MatchString(target)
				default:
					return fmt.Errorf("%s has an unsupported protected-domain rule", name)
				}
				if matches {
					return fmt.Errorf("%s rule %q blocks protected domain %s", name, value, target)
				}
			}
		}
	}
	return nil
}

func verify(file, reportPath string) error {
	raw, err := os.ReadFile(file)
	if err != nil {
		return err
	}
	if len(raw) == 0 || len(raw) > 100*1024*1024 {
		return fmt.Errorf("block-list.dat is empty or exceeds the 100 MiB Git limit")
	}
	var data routercommon.GeoSiteList
	if err := proto.Unmarshal(raw, &data); err != nil {
		return err
	}
	tags := make(map[string][]*routercommon.Domain)
	for _, entry := range data.GetEntry() {
		tag := strings.ToUpper(entry.GetCountryCode())
		if _, exists := tags[tag]; tag == "" || tag == "ALL" || exists {
			return fmt.Errorf("unexpected or duplicate block-list tag %q", tag)
		}
		tags[tag] = entry.GetDomain()
	}
	for _, name := range []string{"ADGUARD-GITHUB", "ADGUARD-AUBREY-CUSTOM", "ADGUARD-DOH", "CATEGORY-PROXYWARE-ALL"} {
		if len(tags[name]) == 0 {
			return fmt.Errorf("missing subscribed tag %s", name)
		}
	}
	if err := verifyProtectedDomains("ADGUARD-GITHUB", []string{"t.co"}, tags); err != nil {
		return err
	}
	// An unregistered or overbroad PCDN union must never replace a
	// snapshot already referenced by a production firewall.
	if len(tags["CATEGORY-PCDN"]) == 0 {
		return fmt.Errorf("missing category-pcdn aggregate")
	}
	if err := verifyProtectedDomains("CATEGORY-PCDN", []string{
		"music.163.com", "m801.music.126.net", "d3.music.126.net", "xycdn.com",
		"pan.baidu.com", "d.pcs.baidu.com", "videopan.baidu.com",
		"v.qq.com", "vv.video.qq.com", "stun.qqlive.qq.com", "apd-pcdnvodstat.teg.tencent-cloud.net",
		"api.bilibili.com", "api.live.bilibili.com", "tracker.chat.bilibili.com", "stun.chat.bilibili.com",
		"bilivideo.cn", "www.douyin.com", "v9.douyinvod.com", "www.youku.com", "www.iqiyi.com",
	}, tags); err != nil {
		return err
	}
	bank := make(map[domainKey]bool)
	for _, domain := range tags["CATEGORY-BANK"] {
		bank[domainKey{domain.GetType(), domain.GetValue()}] = true
	}
	if len(bank) == 0 || len(tags["CATEGORY-BANK-LEGACY"]) == 0 {
		return fmt.Errorf("missing bank aggregate or legacy bank rules")
	}
	for tag, domains := range tags {
		if !strings.HasPrefix(tag, "CATEGORY-BANK-") {
			continue
		}
		for _, domain := range domains {
			if !covered(domain, bank) {
				return fmt.Errorf("category-bank lacks %s from %s", domain.GetValue(), tag)
			}
		}
	}

	reportBytes, err := os.ReadFile(reportPath)
	if err != nil {
		return err
	}
	var report struct {
		Sources map[string]struct {
			Tags           map[string]string `json:"tags"`
			AllowOverrides *struct {
				Policy string `json:"policy"`
			} `json:"allow_overrides"`
			ProtectedDomains []string `json:"protected_domains_checked"`
		} `json:"sources"`
		Merges map[string]struct {
			Members []string `json:"members"`
			Tag     string   `json:"tag"`
		} `json:"merges"`
	}
	if err := json.Unmarshal(reportBytes, &report); err != nil {
		return err
	}
	for name, source := range report.Sources {
		for _, reference := range source.Tags {
			tag, ok := strings.CutPrefix(reference, "ext:block-list.dat:")
			if !ok || len(tags[strings.ToUpper(tag)]) == 0 {
				return fmt.Errorf("%s references missing block-list tag %q", name, reference)
			}
		}
		if source.AllowOverrides != nil {
			if source.AllowOverrides.Policy != "same-or-parent-or-child" {
				return fmt.Errorf("%s has an unsupported allow override policy", name)
			}
			if err := verifyAllowOverrides(name, tags); err != nil {
				return err
			}
		}
		if err := verifyProtectedDomains(name, source.ProtectedDomains, tags); err != nil {
			return err
		}
	}
	for name, merge := range report.Merges {
		aggregate := tags[strings.ToUpper(name)]
		if merge.Tag != "ext:block-list.dat:"+name || len(aggregate) == 0 || len(merge.Members) == 0 {
			return fmt.Errorf("invalid merged category %q", name)
		}
		patterns := make(map[domainKey]bool)
		for _, domain := range aggregate {
			patterns[domainKey{domain.GetType(), domain.GetValue()}] = true
		}
		memberPatterns := make(map[domainKey]bool)
		for _, member := range merge.Members {
			domains := tags[strings.ToUpper(member)]
			if len(domains) == 0 {
				return fmt.Errorf("%s references missing merged member %q", name, member)
			}
			for _, domain := range domains {
				memberPatterns[domainKey{domain.GetType(), domain.GetValue()}] = true
				if !covered(domain, patterns) {
					return fmt.Errorf("%s lacks %s from %s", name, domain.GetValue(), member)
				}
			}
		}
		for _, domain := range aggregate {
			if !covered(domain, memberPatterns) {
				return fmt.Errorf("%s contains unexpected rule %s", name, domain.GetValue())
			}
		}
	}
	fmt.Printf("Verified block-list.dat with %d tags and %d aggregate bank rules\n", len(tags), len(bank))
	return nil
}

func main() {
	if len(os.Args) != 3 {
		fmt.Fprintln(os.Stderr, "usage: verify_dat BLOCK_LIST REPORT")
		os.Exit(2)
	}
	if err := verify(os.Args[1], os.Args[2]); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
