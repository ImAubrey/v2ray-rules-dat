#!/usr/bin/env bash
# The caller supplies a community checkout and an empty publication directory.
set -euo pipefail
community="$(realpath "${1:?community data directory}")"
output="$(realpath -m "${2:?output directory}")"
mkdir -p "$output"
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
python3 -B block-list/pcdn_ads.py --adguard "$output/category-pcdn.txt"
python3 tools/adguard/build.py block-list/adguard "$output/adguard" --pcdn "$output/category-pcdn.txt"
python3 block-list/generate_bank.py "$community" "$work/data" block-list/category-bank-legacy
python3 block-list/compile_adguard_domains.py block-list/adguard-sources.json "$work/data" "$output/block-list-report.json" \
  --generated-adguard "$output/adguard/rule/all.txt" \
  --local-sources block-list/extra-sources.json --merges block-list/extra-merge.json
(
  cd tools/geosite
  go run -mod=readonly ./ --datapath="$work/data" --outputpath="$output" --datname=block-list.dat --exportlists= --excludeattrs= --togfwlist=
  go run -mod=readonly ../../block-list/verify_dat.go "$output/block-list.dat" "$output/block-list-report.json"
)
install -m 0644 block-list/licenses/proxyware-community-MIT.txt LICENSE "$output/"
install -m 0644 tools/adguard/LICENSE "$output/adguard/"
cd "$output"
sha256sum block-list.dat > block-list.dat.sha256sum
sha256sum category-pcdn.txt > category-pcdn.txt.sha256sum
cd adguard
sha256sum rule/*.txt single-custom-list.txt > SHA256SUMS
