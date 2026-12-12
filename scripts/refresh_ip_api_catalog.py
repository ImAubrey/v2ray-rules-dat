#!/usr/bin/env python3
"""Refresh the IP provider catalog using only GitHub's public source files."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from filter_ip_geo_detect import DEFAULT_POLICY, catalog_roots, hostname


REPO = "public-apis/public-apis"
SNAPSHOT = "ip-geo-api-catalog.json"
ROW = re.compile(r"^\s*\|\s*\[([^\]]+)\]\((https?://[^)\s]+)\)\s*\|\s*([^|]+)\|", re.I)
IP_TOPIC = re.compile(r"\bIP(?:v[46])?\b|geoip|geolocation", re.I)
SERVICE_LABELS = {"www", "docs", "api", "developer", "developers", "help"}


def github(path, *, missing_ok=False):
    # Only fixed GitHub API paths are requested. URLs from Markdown stay data.
    response = subprocess.run(
        ["gh", "api", "--hostname", "github.com", path],
        capture_output=True, timeout=30,
    )
    if response.returncode:
        if missing_ok and b"HTTP 404" in response.stderr:
            return None
        raise OSError("GitHub source unavailable")
    return json.loads(response.stdout)


def contents(blob):
    if not isinstance(blob, dict) or blob.get("encoding") != "base64":
        raise ValueError("GitHub did not return a file")
    data = base64.b64decode("".join(blob["content"].split()), validate=True)
    digest = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if digest != blob["sha"]:
        raise ValueError("GitHub blob checksum mismatch")
    return data.decode("utf-8")


def read_public_apis():
    revision = github(f"repos/{REPO}/commits/master")["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("invalid source revision")
    blob = github(f"repos/{REPO}/contents/README.md?ref={revision}")
    return contents(blob), revision, blob["sha"]


def parse_entries(markdown, upstream):
    # The upstream file is the only source of routable names. Match an exact
    # directory host or a conventional docs/www hostname of a listed suffix.
    allowed = set()
    suffixes = set()
    for raw in upstream.splitlines():
        line = raw.partition("#")[0].strip()
        if not line:
            continue
        token = line.split()[0]
        kind, value = token.split(":", 1) if ":" in token else ("domain", token)
        if kind in {"domain", "full"}:
            host = hostname(value)
            allowed.add(host)
            if kind == "domain":
                suffixes.add(host)

    found = {}
    count = 0
    for line in markdown.splitlines():
        match = ROW.match(line)
        if not match or not IP_TOPIC.search(match[1] + " " + match[3]):
            continue
        try:
            url = urlsplit(match[2])
            if not url.hostname or url.username is not None or url.port is not None:
                continue
            host = hostname(url.hostname)
        except ValueError:
            continue
        label, _, parent = host.partition(".")
        if host in allowed:
            root = host
        elif label in SERVICE_LABELS and parent in suffixes:
            root = parent
        else:
            continue
        count += 1
        found[root] = min(found.get(root, host), host)
    return [{"host": found[root], "root": root} for root in sorted(found)], count


def validate(snapshot):
    if snapshot["repository"] != REPO or not all(
        re.fullmatch(r"[0-9a-f]{40}", snapshot[key]) for key in ("revision", "readme_blob_sha")
    ):
        raise ValueError("invalid catalog provenance")
    return catalog_roots({"api_catalog": snapshot})


def refresh(upstream, seed, repository):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise ValueError("invalid release repository")
    try:
        blob = github(f"repos/{repository}/contents/{SNAPSHOT}?ref=release", missing_ok=True)
        previous = json.loads(contents(blob)) if blob is not None else seed
        old_roots = validate(previous)
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError, KeyError, AttributeError) as exc:
        # Never overwrite an unknown last-good catalog with the older seed.
        raise RuntimeError("cannot validate release catalog, keeping previous release") from exc
    try:
        readme, revision, blob_sha = read_public_apis()
        entries, count = parse_entries(readme, upstream)
        current = {
            "repository": REPO, "revision": revision, "readme_blob_sha": blob_sha,
            "source_url": f"https://github.com/{REPO}/blob/{revision}/README.md",
            "provider_entries": entries, "source_rows": count,
        }
        new_roots = validate(current)
        if len(old_roots & new_roots) * 4 < len(old_roots) * 3:
            raise ValueError("more than one quarter of previous providers disappeared")
    except (OSError, subprocess.TimeoutExpired, ValueError, TypeError, KeyError, AttributeError) as exc:
        source = "release" if blob is not None else "seed"
        print(f"::warning::Public APIs refresh failed ({type(exc).__name__}), using {source} catalog")
        return previous, source
    return current, "live"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_file", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    seed = json.loads(DEFAULT_POLICY.read_text(encoding="utf-8"))["api_catalog"]
    snapshot, source = refresh(args.data_file.read_text(encoding="utf-8"), seed,
                               os.environ["GITHUB_REPOSITORY"])
    args.output.write_text(json.dumps(snapshot, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    summary = f"Public APIs: {source}, {len(validate(snapshot))} providers, README revision {snapshot['revision']}"
    print(summary)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as stream:
            stream.write(summary + "\n")


if __name__ == "__main__":
    main()
