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
    jq -es --arg tag "$tag" 'add | map(select(.tag_name == $tag))' > "$work/releases.json" ||
    { echo "Could not inspect Preview releases for $tag." >&2; exit 1; }
  if jq -e 'length == 0' "$work/releases.json" >/dev/null; then
    return 1
  fi
  jq -e 'if length == 1 and .[0].prerelease == true and (.[0].id | type == "number")
         then .[0] else error("Unexpected Preview release state") end' "$work/releases.json" > "$work/release.json" ||
    exit 1
}

resolve_release() {
  local tag=$1 target=$2 title=$3 notes=$4 id created_id='' delay
  if find_release "$tag"; then
    jq -e --arg target "$target" '(.draft | not) or .target_commitish == $target' "$work/release.json" >/dev/null ||
      { echo "Existing Preview draft targets a different commit for $tag." >&2; exit 1; }
    return
  fi
  local payload
  payload=$(jq -n --arg tag "$tag" --arg target "$target" --arg title "$title" --arg body "$notes" '
    {tag_name:$tag, target_commitish:$target, name:$title, body:$body,
     draft:true, prerelease:true, make_latest:"false"}')
  if gh api --method POST "repos/$repo/releases" --input - <<< "$payload" > "$work/created.json"; then
    created_id=$(jq -er --arg tag "$tag" --arg target "$target" '
      select(.tag_name == $tag and .target_commitish == $target and .draft and .prerelease) |
      .id | select(type == "number" and . > 0 and . == floor)' "$work/created.json") ||
      { echo "Preview draft creation returned an unexpected identity for $tag." >&2; exit 1; }
  else
    echo "The creation response for $tag was uncertain. Checking for the draft." >&2
  fi

  # Uploads use a tag lookup. Wait for the created ID to appear in that lookup
  # before any updates. A lost POST response is reconciled without another POST.
  for delay in 0 1 2 4 8; do
    if (( delay )); then sleep "$delay"; fi
    if find_release "$tag"; then
      id=$(jq -er '.id' "$work/release.json")
      if [[ -n "$created_id" && "$id" != "$created_id" ]] ||
         ! jq -e --arg target "$target" '.draft and .target_commitish == $target' "$work/release.json" >/dev/null; then
        echo "Preview draft identity or target changed for $tag." >&2
        exit 1
      fi
      return
    fi
  done
  echo "Preview draft $tag (ID ${created_id:-unknown}) was not visible after five reads." >&2
  exit 1
}


read_assets() {
  local id
  id=$(jq -er '.id' "$work/release.json")
  gh api --paginate "repos/$repo/releases/$id/assets?per_page=100" |
    jq -es 'add | group_by(.name) | map(
      if length == 1 then .[0] | {key: .name, value: {size, digest}}
      else error("Ambiguous Preview asset name") end) | from_entries' > "$work/assets.json"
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
  local tag=$1 file=$2 name
  name=${file##*/}
  if jq -e --arg name "$name" 'has($name)' "$work/assets.json" >/dev/null; then
    asset_matches "$file" ||
      { echo "Existing Preview asset differs: $name" >&2; exit 1; }
  else
    gh release upload "$tag" "$file" --repo "$repo"
  fi
}

asset_matches() {
  local file=$1 checksum size
  checksum=$(sha256sum "$file")
  size=$(stat -c %s "$file")
  jq -e --arg name "${file##*/}" --arg digest "sha256:${checksum%% *}" --argjson size "$size" '
    .[$name] == {size: $size, digest: $digest}
  ' "$work/assets.json" >/dev/null
}


publish_draft() {
  local id
  id=$(jq -er '.id' "$work/release.json")
  gh api --method PATCH "repos/$repo/releases/$id" -F draft=false -F prerelease=true -f make_latest=false \
    --jq '.html_url'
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
    resolve_release "$tag" "$REVISION" "Studio Preview ${REVISION:0:12}" \
      "$(cat "$output/bootstrap/release-notes.txt")"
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
      publish_draft
    fi
    release_target=$(gh api "repos/$repo/commits/$tag" --jq '.sha')
    [[ "$release_target" == "$REVISION" ]]
  fi

  if [[ "$OPERATION" == publish ]]; then
    resolve_release "$channel" "$GITHUB_SHA" "Studio Preview updates" "Signed Preview update channel."
  else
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
  if ! asset_matches "$output/channel/$timestamp"; then
    gh release upload "$channel" "$output/channel/$timestamp" --clobber --repo "$repo"
  fi
  if [[ "$new" == true ]]; then
    publish_draft
  fi
}

case "$1" in
  read) read_chain ;;
  write) publish ;;
  *) exit 2 ;;
esac
