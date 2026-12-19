#!/usr/bin/env bash
# Update an existing output branch using an isolated index. Never replace history.
set -euo pipefail
branch="${1:?expected branch}"
output="$(realpath "${2:?expected folder}")"
case "$branch" in
  release) files=("$output"/*) ;;
  block-list) files=("$output"/{LICENSE,proxyware-community-MIT.txt,category-pcdn.txt,category-pcdn.txt.sha256sum,block-list.dat,block-list.dat.sha256sum,block-list-report.json,adguard}) ;;
  *) echo "Unexpected output branch: $branch" >&2; exit 1 ;;
esac

git_dir="$(git rev-parse --absolute-git-dir)"
ref="refs/heads/$branch"
git fetch --no-tags --depth=1 origin "$ref"
parent="$(git rev-parse FETCH_HEAD)"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
export GIT_INDEX_FILE="$tmp/index"
git read-tree --empty
git -C "$output" --git-dir="$git_dir" --work-tree="$output" add -- "${files[@]}"
tree="$(git write-tree)"
if [[ "$tree" == "$(git rev-parse "$parent^{tree}")" ]]; then
  echo "Snapshot unchanged"
  exit 0
fi
commit="$(git -c user.name='github-actions[bot]' -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
  commit-tree "$tree" -p "$parent" -m "Publish $branch from $(git rev-parse --short HEAD)")"
git push origin "$commit:$ref"
