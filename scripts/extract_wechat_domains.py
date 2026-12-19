#!/usr/bin/env python3
"""Extract Tencent-related domain strings and their locations from a WeChat APK."""

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


OFFICIAL_SITE = "https://weixin.qq.com/"
OFFICIAL_APK = re.compile(
    r"https://dldir1(?:v6)?\.qq\.com/weixin/android/[\w.-]*arm64[\w.-]*\.apk"
)
SIGNER_DIGEST = "0fe4ff85c215918396dadc7cd8ce6963339af33d37751a56e54c7206b63a3c7c"
DOMAIN_SUFFIXES = (
    "qq.com.cn", "qq.com", "wechat.com", "wechatlegal.net", "wechatpay.cn",
    "weixin.com", "weixinbridge.com", "weixinsxy.com", "servicewechat.com",
    "qpic.cn", "qlogo.cn", "tenpay.com", "tencent.com", "qcloud.com",
)
SUFFIX = re.compile(b"|".join(re.escape(item.encode()) for item in DOMAIN_SUFFIXES))
HOST_BYTES = frozenset(b"abcdefghijklmnopqrstuvwxyz0123456789.-")
LABEL = re.compile(rb"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
SCAN_TYPES = {".dex", ".so", ".xml", ".json", ".js", ".html", ".txt", ".conf", ".cfg"}
OVERSEA_CONFIG = "r/s/domain_oversea.json"


def check_apk(apk):
    with zipfile.ZipFile(apk) as archive:
        if "AndroidManifest.xml" not in archive.namelist():
            raise ValueError(f"找不到 APK 清单: {apk}")


def official_apk_url():
    request = Request(OFFICIAL_SITE, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=30) as response:
        page = response.read(4 * 1024 * 1024).decode("utf-8")
    match = OFFICIAL_APK.search(page)
    if not match:
        raise ValueError("微信官网没有返回可识别的 ARM64 APK 链接")
    return match.group()


def download_official(directory, apk_url=None):
    apk_url = apk_url or official_apk_url()
    directory.mkdir(parents=True, exist_ok=True)
    apk = directory / Path(urlsplit(apk_url).path).name
    if apk.exists():
        check_apk(apk)
        return apk, apk_url

    with tempfile.TemporaryDirectory(dir=directory) as temporary:
        staged = Path(temporary) / apk.name
        with urlopen(apk_url, timeout=45) as response, staged.open("wb") as output:
            if not OFFICIAL_APK.fullmatch(response.geturl()):
                raise ValueError("APK 下载跳转到了未识别的地址")
            shutil.copyfileobj(response, output)
        check_apk(staged)
        staged.replace(apk)
    return apk, apk_url


def verify_signer(apk, tool):
    result = subprocess.run(
        [tool, "verify", "--print-certs", str(apk)],
        check=True, capture_output=True, text=True,
    )
    digests = re.findall(r"certificate SHA-256 digest:\s*([0-9a-f]{64})", result.stdout, re.I)
    if SIGNER_DIGEST not in {digest.lower() for digest in digests}:
        raise ValueError("APK 签名证书与已知的腾讯微信证书不一致")


def domains_in(data):
    data = data.lower()
    for match in SUFFIX.finditer(data):
        start, end = match.span()
        if start and data[start - 1] in HOST_BYTES and data[start - 1] != ord("."):
            continue
        while start and data[start - 1] in HOST_BYTES:
            start -= 1
        if end < len(data) and data[end] in HOST_BYTES:
            if data[end] != ord(".") or end + 1 < len(data) and data[end + 1] in HOST_BYTES:
                continue
        domain = data[start:end].lstrip(b".")
        if len(domain) <= 253 and all(LABEL.fullmatch(part) for part in domain.split(b".")):
            yield domain.decode("ascii")


def overseas_domains(archive):
    if OVERSEA_CONFIG not in archive.namelist():
        return set()
    try:
        config = json.loads(archive.read(OVERSEA_CONFIG))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return set()
    if not isinstance(config, dict):
        return set()
    domains = set()
    for value in config.values():
        if not isinstance(value, str):
            continue
        for domain in domains_in(value.encode()):
            domains.add(domain)
    return domains


def scan(apk):
    locations = defaultdict(set)
    with zipfile.ZipFile(apk) as archive:
        overseas = overseas_domains(archive)
        for item in archive.infolist():
            name = item.filename
            if item.is_dir():
                continue
            if Path(name).suffix not in SCAN_TYPES and not name.startswith("assets/"):
                continue
            for domain in set(domains_in(archive.read(item))):
                locations[domain].add(name)
    return locations, overseas


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--apk", type=Path, help="本地微信 APK")
    source.add_argument("--official", action="store_true", help="下载官网当前 ARM64 APK")
    parser.add_argument(
        "--output", type=Path, default=Path("wechat-domains.tsv"), help="输出 TSV 路径",
    )
    parser.add_argument("--apksigner", default=shutil.which("apksigner"), help="可选的签名校验工具")
    args = parser.parse_args()

    try:
        if args.official:
            apk, url = download_official(args.output.parent)
            print(f"APK 来源 {url}", file=sys.stderr)
        else:
            apk = args.apk
            check_apk(apk)
        if args.output.resolve() == apk.resolve():
            raise ValueError("输出文件不能覆盖 APK")
        if args.apksigner:
            verify_signer(apk, args.apksigner)
            print("已验证腾讯微信 APK 签名", file=sys.stderr)
        locations, overseas = scan(apk)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output, delimiter="\t", lineterminator="\n")
            writer.writerow(("domain", "overseas_config", "apk_entries"))
            for domain, entries in sorted(locations.items()):
                writer.writerow((domain, "yes" if domain in overseas else "", ",".join(sorted(entries))))
        print(f"{len(locations)} 个域名，{len(overseas)} 个来自海外配置。已写入 {args.output}")
    except (OSError, ValueError, URLError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
