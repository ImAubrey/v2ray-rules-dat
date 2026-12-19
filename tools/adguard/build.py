#!/usr/bin/env python3
"""Build the six ImAubrey/AdGuard-Rule lists from the same checked input set.

Port of AdGuard-Rule 5bb6de3, RuleType + Util.clearRule. See LICENSE.
"""
import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit


COMMENT = re.compile(r"^!|^#[^#,^@,^%,^\$]|^\[.*\]$")
STRIP = re.compile(r"^@@\|\||^\|\||^@@|\$important$|\s#[^#]*$")
DOMAIN = re.compile(r"([\w,-]+\.)+[\w,-]+\^?", re.ASCII)
HOSTS = re.compile(r"\d+\.\d+\.\d+\.\d+\s+.*", re.ASCII)
MODIFIER = re.compile(r"[/,#,&,=:]|^[*,@,._&?-]|[$^]\S")
FORMATS = {
    "domain": ("domain",), "hosts": ("hosts",), "regex": ("regex",),
    "modify": ("modify",), "adgh": ("domain", "regex"),
    "all": ("domain", "hosts", "regex", "modify"),
}


def classify(line):
    text = line.strip()
    if not text or COMMENT.match(text):
        return None
    text = STRIP.sub("", text).strip()
    if not text:
        return None
    if DOMAIN.fullmatch(text):
        return "domain"
    if HOSTS.fullmatch(text):
        return "hosts"
    return "modify" if MODIFIER.search(text) else "regex"


def read_urls(path):
    urls = [s.strip() for s in path.read_text().splitlines() if s.strip() and not s.lstrip().startswith("#")]
    if not urls or len(set(urls)) != len(urls):
        raise ValueError("empty or duplicate AdGuard source list")
    for url in urls:
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or any(c.isspace() for c in url):
            raise ValueError(f"invalid AdGuard source {url!r}")
    return urls


def download(url, path):
    subprocess.run(["curl", "-fsSL", "--retry", "3", "--max-time", "90",
                    "--proto", "=https", "--proto-redir", "=https", "-o", str(path), url], check=True)


def collect(sources):
    buckets = {k: set() for k in ("domain", "regex", "hosts", "modify")}
    provenance = []
    for name, path in sources:
        raw = path.read_bytes()
        text = raw.decode("utf-8-sig")
        if not text.strip() or "\x00" in text or re.search(r"(?i)<(?:!doctype html|html[ >])", text[:512]):
            raise ValueError(f"invalid list from {name}")
        count = 0
        for line in text.splitlines():
            kind = classify(line)
            if kind:
                # Preserve original syntax, including @@ and $important.
                buckets[kind].add(line)
                count += 1
        if not count and name != "mylist.txt":
            raise ValueError(f"no rules from {name}")
        provenance.append({"source": name, "sha256": hashlib.sha256(raw).hexdigest(), "records": count})
    return {k: sorted(v) for k, v in buckets.items()}, provenance


def export(buckets, output):
    output.mkdir(parents=True, exist_ok=True)
    for filename, groups in FORMATS.items():
        with (output / (filename + ".txt")).open("w", encoding="utf-8", newline="\r\n") as f:
            f.write("# ImAubrey/AdGuard-Rule | ImAubrey/v2ray-rules-dat/block-list/adguard\n")
            for group in groups:
                for rule in buckets[group]:
                    f.write(rule + "\n")


def build(config, output, pcdn=None):
    urls = read_urls(config / "upstreams.txt")
    with TemporaryDirectory() as tmp:
        sources = [(url, Path(tmp) / str(i)) for i, url in enumerate(urls)]
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(download, urls, (path for _, path in sources)))
        if pcdn is not None:
            sources.append(("category-pcdn.txt", pcdn))
        buckets, provenance = collect([*sources, ("mylist.txt", config / "mylist.txt")])
    if len(buckets["domain"]) < 1_000_000 or any(not rules for rules in buckets.values()):
        raise ValueError("refusing to replace the existing AdGuard lists with incomplete data")
    export(buckets, output / "rule")
    shutil.copyfile(config / "mylist.txt", output / "rule/mylist.txt")
    shutil.copyfile(config / "single-custom-list.txt", output / "single-custom-list.txt")
    report = {"inputs": provenance, "unique": {key: len(val) for key, val in buckets.items()}}
    (output / "sources.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["unique"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pcdn", type=Path, help="Validated PCDN policy in AdGuard DNS syntax")
    args = parser.parse_args()
    build(args.config, args.output, args.pcdn)
