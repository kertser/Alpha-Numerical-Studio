#!/usr/bin/env bash
# Trusted-main admission for one exact review candidate.
set -euo pipefail
: "${GITHUB_REPOSITORY:?}" "${GITHUB_OUTPUT:?}"
repo=$GITHUB_REPOSITORY
branch=phase3/p3d-full-workbench-parity
owner=${repo%%/*}
event=${GITHUB_EVENT_NAME:?}
revision=${1:-}
build=${2:-}
read_only=${3:-}
[[ "$repo" == kertser/Alpha-Numerical-Studio ]]

require_reviewers() {
  gh api "repos/$repo/environments/preview-signing" |
    jq -e --arg owner "$owner" '
      [.protection_rules[] | select(.type == "required_reviewers")] as $rules |
      ($rules | length) == 1 and ($rules[0].reviewers | length) == 1 and
      $rules[0].reviewers[0].type == "User" and $rules[0].reviewers[0].reviewer.login == $owner
    ' >/dev/null || {
      echo "::error::Configure the repository owner as sole required reviewer on preview-signing."
      exit 1
    }
}

if [[ "$read_only" == approval ]]; then
  gh api "repos/$repo/actions/runs/$GITHUB_RUN_ID/approvals" |
    jq -e --arg owner "$owner" '
      any(.[]; .state == "approved" and .user.login == $owner and
        any(.environments[]; .name == "preview-signing"))
    ' >/dev/null || {
      echo "::error::This run has no approval from the owner for preview-signing."
      exit 1
    }
  exit
fi

if [[ "${OPERATION:?}" == refresh ]]; then
  require_reviewers
  exit
fi

[[ "$OPERATION" == publish && "$revision" =~ ^[a-f0-9]{40}$ ]]
latest=$(gh api "repos/$repo/pulls/23" | jq -r --arg repo "$repo" --arg branch "$branch" '
  select(.state == "open" and .draft == true and .head.repo.full_name == $repo and
    .head.ref == $branch) | .head.sha')
if [[ "$latest" != "$revision" ]]; then
  if [[ "$event" == workflow_run && "$read_only" != recheck ]]; then exit; fi
  echo "::error::Preview requires the current head of open draft PR #23."
  exit 1
fi

source_ok=$(gh api --paginate "repos/$repo/actions/workflows/source-checks.yml/runs?head_sha=$revision&event=pull_request" |
  jq -rs --arg sha "$revision" --arg repo "$repo" '
  any(.[] | .workflow_runs[]; .head_sha == $sha and .head_repository.full_name == $repo and
    .event == "pull_request" and .conclusion == "success" and
    any(.pull_requests[]; .number == 23 and .base.ref == "main"))')
if [[ "$source_ok" != true ]]; then
  if [[ "$event" == workflow_run && "$read_only" != recheck ]]; then exit; fi
  echo "::error::The exact head has no successful Source checks for this pull request."
  exit 1
fi

if [[ -z "$build" && "$event" == workflow_run ]]; then
  build=$(gh api --paginate "repos/$repo/actions/workflows/manager-review.yml/runs?head_sha=$revision&event=push&status=success" |
    jq -rs --arg sha "$revision" --arg repo "$repo" --arg branch "$branch" '
    [.[] | .workflow_runs[] | select(.head_sha == $sha and .event == "push" and .conclusion == "success"
      and .head_repository.full_name == $repo and .head_branch == $branch)] |
    max_by(.id).id // empty')
  [[ -n "$build" ]] || exit 0
fi
[[ "$build" =~ ^[0-9]+$ ]]
gh api "repos/$repo/actions/runs/$build" |
  jq -e --arg sha "$revision" --arg repo "$repo" --arg branch "$branch" '
    .head_sha == $sha and .head_repository.full_name == $repo and .head_branch == $branch and
    .conclusion == "success" and .event == "push" and .path == ".github/workflows/manager-review.yml"
  ' >/dev/null
gh api --paginate "repos/$repo/actions/runs/$build/artifacts?per_page=100" |
  jq -es --arg sha "$revision" '
    [.[] | .artifacts[] | select(.expired == false and .size_in_bytes > 0)] as $assets |
    all(["Manager-Windows-x64", "Manager-Linux-x64", "Studio-Server-Linux-x64", "Review-update-set"][];
      (. + "-" + $sha) as $name | ([$assets[] | select(.name == $name)] | length) == 1)
  ' >/dev/null || { echo "::error::Preview requires all four exact-head review artifacts."; exit 1; }

if [[ "$read_only" != recheck ]]; then
  releases=$(gh api --paginate "repos/$repo/releases?per_page=100" | jq -cs 'add')
  published=$(jq -r --arg tag "studio-preview-$revision" '
    any(.[]; .tag_name == $tag and .draft == false)' <<< "$releases")
  live_channel=$(jq -r 'any(.[]; .tag_name == "studio-updates-preview" and .draft == false and
    any(.assets[]; .name == "tuf-metadata_stimestamp.json" and .state == "uploaded"))' <<< "$releases")
  # A bootstrap may already exist if the first channel write was interrupted.
  if [[ "$published" == true && "$live_channel" == true ]]; then
    timestamp=$(gh release download studio-updates-preview --repo "$repo" \
      --pattern tuf-metadata_stimestamp.json --output -)
    sequence=$(jq -er '.signed.meta["snapshot.json"].version | select(type == "number")' <<< "$timestamp")
    snapshot=$(gh release download studio-updates-preview --repo "$repo" \
      --pattern "tuf-metadata_s$sequence.snapshot.json" --output -)
    sequence=$(jq -er '.signed.meta["targets.json"].version | select(type == "number")' <<< "$snapshot")
    targets=$(gh release download studio-updates-preview --repo "$repo" \
      --pattern "tuf-metadata_s$sequence.targets.json" --output -)
    if jq -e --arg prefix "channels/preview/review-set/$revision/" '
        any(.signed.targets | keys[]; startswith($prefix))' <<< "$targets" >/dev/null; then
      exit
    fi
  fi
fi

require_reviewers
printf 'revision=%s\npackage_run=%s\nshould_sign=true\n' "$revision" "$build" >> "$GITHUB_OUTPUT"
