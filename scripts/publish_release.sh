#!/usr/bin/env bash
# No public release until every file (including the caller-facing DATs) is present.
set -euo pipefail
: "${TAG_NAME:?}" "${RELEASE_NAME:?}" "${GITHUB_REPOSITORY:?}"
source_commit="$(git rev-parse HEAD)"
tmp="$(mktemp -d)"
trap 'rm -rf -- "$tmp"' EXIT
python3 scripts/check_release.py publish > "$tmp/files"
mapfile -t files < "$tmp/files"
gh release create "$TAG_NAME" --target "$source_commit" --draft --title "$RELEASE_NAME" --notes "" "${files[@]}"
id=$(gh api "repos/$GITHUB_REPOSITORY/releases?per_page=50" --jq ".[] | select(.tag_name == \"$TAG_NAME\" and .draft) | .id")
[[ "$id" =~ ^[0-9]+$ ]]
gh api "repos/$GITHUB_REPOSITORY/releases/$id/assets?per_page=100" > "$tmp/assets.json"
python3 scripts/check_release.py publish --assets "$tmp/assets.json"
gh release edit "$TAG_NAME" --draft=false --latest
