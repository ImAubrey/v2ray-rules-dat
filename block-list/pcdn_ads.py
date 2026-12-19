"""Project the registered PCDN policy into both ad builds without widening hosts."""
import argparse
import json
from pathlib import Path
from compile_adguard_domains import convert, load_local_sources, record_hostname, rules

BASE = Path(__file__).resolve().parent
GROUP = "category-pcdn"


def policy(base=BASE):
    members = json.loads((base / "extra-merge.json").read_text())[GROUP]
    sources = load_local_sources(base / "extra-sources.json")
    if not members or len(members) != len(set(members)):
        raise ValueError("PCDN group must have distinct members")
    groups = {}
    for tag in members:
        if not tag.startswith(GROUP + "-") or tag not in sources:
            raise ValueError(f"unexpected PCDN member {tag}")
        entries = {}
        for line in rules(sources[tag]):
            kind, converted = convert(line)
            if kind != "block" or len(converted) != 1:
                raise ValueError(f"unsupported PCDN input in {tag}: {line}")
            record = converted[0]
            if not record.startswith("full:") and record != "domain:mcdn.bilivideo.cn":
                raise ValueError(f"unreviewed PCDN suffix or pattern: {record}")
            entries[record] = line
        if not entries:
            raise ValueError(f"empty PCDN source {tag}")
        groups[tag] = entries
    return groups


def write_lines(path, entries):
    path.write_text("".join(item + "\n" for item in sorted(set(entries))), encoding="utf-8")


def add_geosite(groups, data, reject, exclusions):
    # Publish the independent service group even if a default ad policy
    # excludes a particular host. Do not let aggregate includes bypass exclusions.
    denied = {v.strip().lower() for v in exclusions.read_text().splitlines() if v.strip()}
    allowed = set()
    for tag, records in groups.items():
        if (data / tag).exists():
            raise ValueError(f"duplicate category {tag}")
        write_lines(data / tag, records)
        for record in records:
            host = record_hostname(record)
            if host not in denied and not (record.startswith("domain:") and
                                           any(d.endswith("." + host) for d in denied)):
                allowed.add(record)
    if (data / GROUP).exists():
        raise ValueError(f"duplicate category {GROUP}")
    write_lines(data / GROUP, ("include:" + t for t in groups))
    ads = ["include:" + GROUP] if all(set(g) <= allowed for g in groups.values()) else sorted(allowed)
    for name in ("category-ads", "category-ads-all"):
        path = data / name
        if not path.is_file():
            raise ValueError(f"missing upstream category: {name}")
        with path.open("a", encoding="utf-8") as out:
            out.write("\n" + "".join(line + "\n" for line in ads))
    # Keep the plain text contract. GeoSite retains full vs. suffix above.
    write_lines(reject, set(reject.read_text().splitlines()) | {record_hostname(r) for r in allowed})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--adguard", type=Path)
    mode.add_argument("--geosite", type=Path)
    args = cli.parse_args()
    groups = policy()
    if args.adguard:
        write_lines(args.adguard, (v for g in groups.values() for v in g.values()))
    else:
        add_geosite(groups, args.geosite, Path("reject-list.txt"), BASE.parent / "rules/overrides/reject-need-to-remove.txt")
