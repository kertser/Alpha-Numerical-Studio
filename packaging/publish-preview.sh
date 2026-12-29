#!/usr/bin/env bash
# GitHub transport for the protected Preview publisher. This script has no signing keys.
set -euo pipefail
umask 077

work=$2
channel=studio-updates-preview
timestamp=tuf-metadata_stimestamp.json
repo=$GITHUB_REPOSITORY
[[ "$repo" == kertser/Alpha-Numerical-Studio && "$GITHUB_REF" == refs/heads/main ]]
[[ "$OPERATION" == publish || "$OPERATION" == refresh ]]
mkdir -p "$work"

find_release() {
  local tag=$1
  gh api --paginate "repos/$repo/releases?per_page=100" |
    jq -s --arg tag "$tag" 'add | map(select(.tag_name == $tag))' > "$work/releases.json"
  if jq -e 'length == 0' "$work/releases.json" >/dev/null; then
    return 1
  fi
  jq -e 'if length == 1 and .[0].prerelease == true and (.[0].id | type == "number")
         then .[0] else error("Unexpected Preview release state") end' "$work/releases.json" > "$work/release.json" ||
    exit 1
}

read_assets() {
  local id
  id=$(jq -er '.id' "$work/release.json")
  gh api --paginate "repos/$repo/releases/$id/assets?per_page=100" |
    jq -s 'add | map({key: .name, value: {size, digest}}) | from_entries' > "$work/assets.json"
}

download() {
  gh release download "$channel" --repo "$repo" --pattern "$1" --output "$2"
}

read_chain() {
  if ! find_release "$channel"; then
    [[ "$OPERATION" == publish ]] || { echo 'There is no published Preview to refresh.' >&2; exit 1; }
    return
  fi
  jq -e '.immutable != true' "$work/release.json" >/dev/null ||
    { echo 'The existing Preview channel release is immutable.' >&2; exit 1; }
  if jq -e '.draft' "$work/release.json" >/dev/null; then
    [[ "$OPERATION" == publish ]] || { echo 'Publish the first Preview before refreshing.' >&2; exit 1; }
    return
  fi
  read_assets
  local current=$timestamp version
  if ! jq -e --arg name "$current" 'has($name)' "$work/assets.json" >/dev/null; then
    # A failed timestamp replacement can leave a gap. Prefer the newest archived pointer.
    current=$(jq -er 'keys | map(select(test("^tuf-metadata_s[1-9][0-9]{0,15}\\.timestamp\\.json$")))
                      | max_by(ltrimstr("tuf-metadata_s") | split(".")[0] | tonumber)' "$work/assets.json")
  fi
  mkdir "$work/previous"
  download "$current" "$work/previous/timestamp.json"
  version=$(jq -er '.signed.meta["snapshot.json"].version | tostring |
                  select(test("^[1-9][0-9]{0,15}$"))' "$work/previous/timestamp.json")
  download "tuf-metadata_s$version.snapshot.json" "$work/previous/$version.snapshot.json"
  version=$(jq -er '.signed.meta["targets.json"].version | tostring |
                  select(test("^[1-9][0-9]{0,15}$"))' "$work/previous/$version.snapshot.json")
  download "tuf-metadata_s$version.targets.json" "$work/previous/$version.targets.json"
}

upload_immutable() {
  local tag=$1 file=$2 name checksum
  name=${file##*/}
  if jq -e --arg name "$name" 'has($name)' "$work/assets.json" >/dev/null; then
    checksum=$(sha256sum "$file")
    jq -e --arg name "$name" --arg digest "sha256:${checksum%% *}" '.[$name].digest == $digest' \
      "$work/assets.json" >/dev/null ||
      { echo "Existing Preview asset differs: $name" >&2; exit 1; }
  else
    gh release upload "$tag" "$file" --repo "$repo"
  fi
}

publish() {
  local file tag new release_target archive_pointer refs
  local output="$work/signed"
  if [[ "$OPERATION" == publish ]]; then
    [[ "$REVISION" =~ ^[a-f0-9]{40}$ ]]
    gh api "repos/$repo/pulls/23" |
      jq -e --arg sha "$REVISION" --arg repo "$repo" '
        .state == "open" and .draft and .head.sha == $sha and .head.repo.full_name == $repo and
        .head.ref == "phase3/p3d-full-workbench-parity"' >/dev/null
    tag="studio-preview-$REVISION"
    if ! find_release "$tag"; then
      gh release create "$tag" --repo "$repo" --target "$REVISION" --draft --prerelease \
        --latest=false --title "Studio Preview ${REVISION:0:12}" --notes-file "$output/bootstrap/release-notes.txt"
      find_release "$tag"
    fi
    new=$(jq -r '.draft' "$work/release.json")
    if [[ "$new" == true ]]; then
      jq -e --arg revision "$REVISION" '.target_commitish == $revision' "$work/release.json" >/dev/null
    fi
    refs=$(gh api "repos/$repo/git/matching-refs/tags/$tag")
    if jq -e --arg ref "refs/tags/$tag" 'any(.[]; .ref == $ref)' <<< "$refs" >/dev/null; then
      release_target=$(gh api "repos/$repo/commits/$tag" --jq '.sha')
      [[ "$release_target" == "$REVISION" ]]
    else
      [[ "$new" == true ]]
    fi
    read_assets
    for file in "$output"/bootstrap/*; do
      [[ "$file" == */release-notes.txt ]] || upload_immutable "$tag" "$file"
    done
    if [[ "$new" == true ]]; then
      gh release edit "$tag" --repo "$repo" --draft=false --prerelease --latest=false
    fi
    release_target=$(gh api "repos/$repo/commits/$tag" --jq '.sha')
    [[ "$release_target" == "$REVISION" ]]
  fi

  if ! find_release "$channel"; then
    [[ "$OPERATION" == publish ]]
    gh release create "$channel" --repo "$repo" --target "$GITHUB_SHA" --draft --prerelease \
      --latest=false --title "Studio Preview updates" --notes "Signed Preview update channel."
    find_release "$channel"
  fi
  jq -e '.immutable != true' "$work/release.json" >/dev/null
  new=$(jq -r '.draft' "$work/release.json")
  read_assets
  if [[ "$OPERATION" == refresh ]]; then
    [[ "$new" == false ]]
    jq -e --slurpfile expected "$output/retained-assets.json" '
      . as $available | all($expected[0] | to_entries[]; $available[.key] == .value)
    ' "$work/assets.json" >/dev/null ||
      { echo 'A retained Preview asset is missing or differs from signed metadata.' >&2; exit 1; }
  fi
  archive_pointer=$(find "$output/channel" -maxdepth 1 -name 'tuf-metadata_s*.timestamp.json')
  [[ -f "$archive_pointer" ]]
  for file in "$output"/channel/*; do
    [[ "$file" == "$output/channel/$timestamp" || "$file" == "$archive_pointer" ]] ||
      upload_immutable "$channel" "$file"
  done
  upload_immutable "$channel" "$archive_pointer"
  gh release upload "$channel" "$output/channel/$timestamp" --clobber --repo "$repo"
  if [[ "$new" == true ]]; then
    gh release edit "$channel" --repo "$repo" --draft=false --prerelease --latest=false
  fi
}

case "$1" in
  read) read_chain ;;
  write) publish ;;
  *) exit 2 ;;
esac
