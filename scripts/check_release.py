"""Validate a complete release locally and, optionally, against its GitHub draft."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ASSETS = (
    "china-list.txt", "direct-list.txt", "direct-tld-list.txt",
    "geoip.dat", "geoip.dat.sha256sum", "geosite.dat", "geosite.dat.sha256sum",
    "gfw.txt", "greatfire.txt", "ip-geo-api-catalog.json", "proxy-list.txt",
    "reject-list.txt", "rules.zip", "rules.zip.sha256sum", "unwelcome-domain.dat",
    "win-extra.txt", "win-spy.txt", "win-update.txt",
)
TLD_LISTS = ("proxy-tld-list.txt", "reject-tld-list.txt")
ARCHIVE_FILES = {"geoip.dat", "geosite.dat", "direct-list.txt", "proxy-list.txt", "reject-list.txt"}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(folder, assets=None):
    for name in ASSETS:
        path = folder / name
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"missing or empty release asset {name}")
    # These two optional lists have historically been empty on the raw branch.
    for name in TLD_LISTS:
        if not (folder / name).is_file():
            raise ValueError(f"missing raw branch file {name}")
    for name in ("geoip.dat", "geosite.dat", "rules.zip"):
        digest = (folder / (name + ".sha256sum")).read_text().split()
        if digest != [sha256(folder / name), name]:
            raise ValueError(f"bad checksum for {name}")
    with zipfile.ZipFile(folder / "rules.zip") as archive:
        if set(archive.namelist()) != ARCHIVE_FILES or len(archive.namelist()) != len(ARCHIVE_FILES):
            raise ValueError("incorrect rules.zip contents")
        for name in ARCHIVE_FILES:
            with archive.open(name) as member:
                if hashlib.file_digest(member, "sha256").hexdigest() != sha256(folder / name):
                    raise ValueError(f"mismatched ZIP member {name}")
    if not json.loads((folder / "ip-geo-api-catalog.json").read_text()):
        raise ValueError("empty IP API catalog")
    files = [folder / name for name in ASSETS + TLD_LISTS if (folder / name).stat().st_size]
    if assets is not None:
        by_name = {a["name"]: a for a in assets}
        if set(by_name) != {path.name for path in files}:
            raise ValueError("draft asset names differ from the build")
        for path in files:
            a = by_name[path.name]
            if (a["state"] != "uploaded" or a["size"] != path.stat().st_size
                    or a["digest"] != "sha256:" + sha256(path)):
                raise ValueError(f"incomplete draft upload for {path.name}")
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--assets", type=Path)
    args = parser.parse_args()
    for file in verify(args.folder, json.loads(args.assets.read_text()) if args.assets else None):
        print(file)
