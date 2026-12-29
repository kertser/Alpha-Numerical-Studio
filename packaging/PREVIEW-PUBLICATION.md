# Trusted Preview publication

The publisher runs by manual dispatch on protected `main`. It checks draft PR #23 and the exact qualifying GitHub runs before accessing the reviewer-gated signing environment. The release actions use the protected workflow and signing scripts. They download packages from the CI build as data.

## Generate the Preview trust material once

From this publisher checkout on a trusted Linux x86_64 workstation with Python 3.12 and Git, run the following in a regular interactive shell. Choose a fresh private location outside any checkout. Use a strong passphrase kept with the offline root backup.

```bash
set +x
umask 077
preview_home="$HOME/.config/alpha-numerical-studio/preview"
python3.12 -m venv "$preview_home-venv"
"$preview_home-venv/bin/python" -m pip install --require-hashes --only-binary=:all: \
  -r packaging/requirements-preview.lock
"$preview_home-venv/bin/python" packaging/bootstrap_preview.py "$preview_home"
```

| File | Handling |
| --- | --- |
| `offline-root.pem` | Encrypted root signing key. Keep a protected offline backup of the key and its passphrase. |
| `github-preview-signing-keys.json` | Online targets, snapshot and timestamp keys for the GitHub environment secret. Keep a protected backup for recovery. |
| `preview-root.json` | Public TUF root for the GitHub variable and Manager enrollment. |
| `preview-root.sha256` | Public fingerprint. Distribute it over an independently verified channel. |

The utility refuses an existing destination. Files have mode 0600 inside a directory with mode 0700. The command prints only the public root fingerprint. Keep the root and online secret payload outside Git, chat and job logs. This creates distinct Ed25519 keys for all four roles. The root expires after 365 days. Arrange root renewal separately before that date.

## Protect the GitHub environment

1. In the repository, open **Settings → Environments → New environment** and create `preview-signing`.
2. Under **Deployment branches and tags**, choose **Selected branches and tags** and add the exact branch `main`. Keep `main` protected and require review for changes to the publisher workflow and its scripts.
3. Configure **Required reviewers**, enable **Prevent self-review**, and disable administrator bypass. Use different authorized accounts to dispatch and approve.
4. Confirm that GitHub permits the dedicated `studio-updates-preview` prerelease to receive new assets. The installed Manager uses this fixed release tag for TUF metadata. An immutable-releases policy that covers this tag blocks refresh. Keep production release and trust policy under the owner's control.
5. Authenticate GitHub CLI locally with the authorized repository account and upload the **public root** and the **online payload** to the protected environment.

```bash
set +x
preview_home="$HOME/.config/alpha-numerical-studio/preview"
repo="kertser/Alpha-Numerical-Studio"
gh variable set STUDIO_PREVIEW_TUF_ROOT --repo "$repo" --env preview-signing \
  < "$preview_home/preview-root.json"
gh secret set STUDIO_PREVIEW_SIGNING_KEYS --repo "$repo" --env preview-signing \
  < "$preview_home/github-preview-signing-keys.json"
```

See [GitHub environment protection](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) and [immutable release behavior](https://docs.github.com/en/code-security/concepts/supply-chain-security/immutable-releases).

## First approved publication

After the owner merges the separate publisher PR, dispatch the workflow with the qualified build below. A separate authorized reviewer approves the `preview-signing` job in the Actions run. The publisher checks the draft PR head again after approval and immediately before publication. If the head advances, select its new successful source and package runs together.

```bash
gh workflow run preview-publish.yml --repo kertser/Alpha-Numerical-Studio --ref main \
  -f operation=publish \
  -f revision=dd7c3469fea53377a5cad20bfe388969b4c06bdf \
  -f package_run=52552625694
```

[Qualified source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52552633974) · [Matching package build](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52552625694)

The publisher creates a versioned bootstrap prerelease and advances the signed Preview channel. The owner can then distribute the public TUF root and independently verified fingerprint. In an installed Preview Manager, select **Updates → Enroll Preview trust**, provide the root JSON and fingerprint, then use **Check for updates**. The root stays the same during normal publishing and metadata refresh. GitHub requires the workflow file on the default branch for [manual dispatch](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

## Review a qualified candidate

A successful Source checks or P3D Manager review packages run starts the admission check on main. The check waits for both successful runs and all four exact-head artifacts. It verifies that the candidate is the current head of draft PR #23. Requests for the same revision are serialized and a candidate already advertised by the channel is skipped.

Set the repository owner as the sole required reviewer under Settings → Environments → preview-signing. The verifier checks the rule before queuing a signing job. The signing job checks the recorded owner approval and revalidates the candidate before using signing credentials. If GitHub blocks the owner from reviewing a run they initiated, use a separately authorized automation identity to initiate it. Keep the existing self-review setting.

## Refresh the published metadata

The daily check queues a reviewer-gated refresh once three days remain on the seven-day timestamp. The Actions run warns when two days remain, including while a refresh waits for approval. A reviewer can also dispatch a refresh manually. This can renew metadata for the same build after its CI artifacts expire. The publisher authenticates the currently published timestamp, snapshot and targets, checks that GitHub still serves the exact signed assets, and uploads fresh targets, snapshot and timestamp metadata. Timestamp replacement happens last. The same signing environment and approval apply.

```bash
gh workflow run preview-publish.yml --repo kertser/Alpha-Numerical-Studio --ref main \
  -f operation=refresh
```

The new targets, snapshot and timestamp expire after 30, 14 and 7 days, respectively. A refresh can recover from a missed deadline while the root remains valid. If timestamp replacement is interrupted, rerun the approved refresh. The publisher can authenticate the most recent archived versioned timestamp and recreate the live pointer. Older versioned metadata and package assets remain available to clients that are still reading them.
