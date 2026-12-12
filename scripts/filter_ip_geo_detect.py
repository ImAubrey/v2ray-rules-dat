#!/usr/bin/env python3
"""Conservatively narrow an upstream IP category to exact browser-site hosts."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import tempfile

DEFAULT_POLICY = Path(__file__).with_name("ip_geo_detect_policy.json")


def hostname(value):
    value = value.rstrip(".").encode("idna").decode("ascii").lower()
    if len(value) > 253 or "." not in value or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?",part) for part in value.split(".")):
        raise ValueError("invalid upstream hostname")
    return value


def narrow_to_websites(text, policy):
    marker = policy["internal_api_marker"]
    if marker not in text:
        raise ValueError("upstream internal API section marker is missing; keep the previous release")
    service_roots = {hostname(value) for value in policy["service_domains"]}
    services = [re.compile(value,re.I) for value in policy["service_host_patterns"]]
    websites = [re.compile(value,re.I) for value in policy["website_host_patterns"]]
    exceptions = {hostname(value) for value in policy["website_host_exceptions"]}
    no_www = set(policy["no_www_alias_prefixes"])
    internal = False
    output = {}
    source_rules = []
    removed = Counter()
    input_hosts = 0
    for raw in text.splitlines():
        if marker in raw:
            internal = True
        line = raw.split("#",1)[0].strip()
        if not line:
            continue
        tokens = line.split()
        value = tokens[0]
        if value.startswith("include:"):
            removed["included_service_or_connectivity_category"] += 1
            continue
        kind, value = value.split(":",1) if ":" in value else ("domain",value)
        if kind not in {"domain","full"}:
            raise ValueError("unsupported upstream rule type: " + kind)
        value = hostname(value)
        attributes = set(tokens[1:])
        if any(not token.startswith("@") for token in attributes):
            raise ValueError("invalid upstream attribute")
        input_hosts += 1
        source_rules.append((kind,value))
        if any(value == root or value.endswith("."+root) for root in service_roots) or any(pattern.search(value) for pattern in services):
            removed["api_provider_echo_or_mixed_service"] += 1
            continue
        if internal and value not in exceptions:
            removed["internal_api_or_probe_host"] += 1
            continue
        if value not in exceptions and not any(pattern.search(value) for pattern in websites):
            removed["uncertain_site_role"] += 1
            continue
        output.setdefault(value,set()).update(attributes)
        if kind == "domain" and not value.startswith("www.") and value.split(".")[0] not in no_www:
            output.setdefault("www."+value,set()).update(attributes)
    if not output:
        raise ValueError("website-only filter produced an empty category")
    # Every emitted exact host must already have been covered by the original
    # category. This also checks derived www aliases without probing DNS.
    for host in output:
        if not any((kind=="full" and host==value) or (kind=="domain" and (host==value or host.endswith("."+value))) for kind,value in source_rules):
            raise ValueError("filter expanded upstream scope")
    result = "# Website-only view of upstream category-ip-geo-detect.\n# Exact hosts only; API, mixed-use and probe services are omitted.\n"
    result += "".join("full:"+host+(" "+" ".join(sorted(output[host])) if output[host] else "")+"\n" for host in sorted(output))
    report = {"mode":"website_only","input_direct_host_rules":input_hosts,
              "output_exact_hosts":len(output),"output_suffix_rules":0,
              "removed_source_rules":dict(removed),"candidate_requests":0,
              "api_catalog_revision":policy["api_catalog"]["revision"],
              "limitations":["Hostname rules cannot distinguish a browser page and an API on the same host.","Role selection uses source metadata and conservative name rules, not live functional verification."]}
    return result, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_file",type=Path)
    parser.add_argument("--policy",type=Path,default=DEFAULT_POLICY)
    args = parser.parse_args()
    policy = json.loads(args.policy.read_text(encoding="utf-8"))
    result, report = narrow_to_websites(args.data_file.read_text(encoding="utf-8"),policy)
    with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=args.data_file.parent,prefix=".ip-sites-",delete=False) as stream:
        stream.write(result)
        temporary = Path(stream.name)
    temporary.replace(args.data_file)
    print(json.dumps(report,ensure_ascii=False,sort_keys=True))


if __name__ == "__main__":
    main()
