# Review from a clean checkout

Use the full reviewed application commit `41a2756571f1f9d0d2bcbd6b7c92bed139bb2c47` on client and server. Keep review installs separate from the working server. See [development prerequisites](../DEVELOPMENT.md) and [SSH setup](../../p3a/REMOTE.md). Use your own absolute path and verified SSH alias. The temporary integration-test alias is intentionally unavailable.

## Linux workstation or SSH server

Use Python 3.12 with venv, Linux x86-64, Git, Node 22.18+ in the 22 line, npm and an installed Elmer. For a first installation use an unused directory. A server used only over SSH can pass `--server-only` to setup.

```bash
set -e
pin=41a2756571f1f9d0d2bcbd6b7c92bed139bb2c47
git clone --branch phase3/p3b2-scientific-modeling --single-branch git@github.com:kertser/Alpha-Numerical-Studio.git "$HOME/studio-review-$pin"
cd "$HOME/studio-review-$pin"
git switch --detach "$pin"
test "$(git rev-parse HEAD)" = "$pin" && test -z "$(git status --porcelain)" || exit 1
./setup-workbench.sh
command -v ElmerSolver || .venv/bin/python -I -m studio.core.solvers install elmer
python3 tools/development.py
```

On a headless server omit the last line. Use Tk on the computer displaying the manager. For local Linux enter a new profile name, leave SSH alias empty, use the checkout shown and paste the full pin. Choose **Add profile**, enter an unused project name and choose **New blank**. The Project menu's **Close project** returns to the selector. Use **List projects** and **Open / reconnect** to resume or switch. For a separate identity use Copy with a new name. Copy leaves historical attempts in the original.

## Windows SSH client

Prepare the Linux checkout first. Verify the host fingerprint independently, provision a normal SSH alias and key, and confirm that strict batch login works. Use Git, Python 3.10+ with Tk, Node 22.18+ in the 22 line and PowerShell. These commands stop on a failed native command.

```powershell
$Pin = '41a2756571f1f9d0d2bcbd6b7c92bed139bb2c47'
$Dir = Join-Path $HOME "studio-review-$Pin"
git clone --branch phase3/p3b2-scientific-modeling --single-branch git@github.com:kertser/Alpha-Numerical-Studio.git $Dir
if ($LASTEXITCODE) { throw 'Clone failed' }
Set-Location $Dir
git switch --detach $Pin
if ($LASTEXITCODE -or (git rev-parse HEAD) -ne $Pin) { throw 'Unexpected candidate' }
npm --prefix web ci --ignore-scripts --no-audit --no-fund
if ($LASTEXITCODE) { throw 'Client setup failed' }
node web/node_modules/playwright/cli.js install chromium
if ($LASTEXITCODE) { throw 'Chromium setup failed' }
py -3 tools/development.py
```

Enter the SSH alias and the absolute Linux checkout path in the manager. Use the same full pin and a new profile name. Check the displayed server and client commits, protocol and Elmer discovery. The optional Windows shortcut installer is `./Install-StudioDevelopment.ps1`. Never store a password in a profile.

## Updating either client

Use the first-install commands with the independently reviewed next pin in a new directory to refresh the client. Retain the old installation. For an existing compatible server profile choose **Check**, paste the next full pin, then **Stage**. Staging requires the server to have that commit locally or authorized GitHub SSH access. Wait for jobs and owners to finish, then **Activate**, **Check**, select the project and **Open / reconnect**. **Rollback** switches future launches to the preceding installation. Check the project ID and revision. Never remove a lock to override an uncertain attempt. An interrupted or partial installation needs inspection. See the [manager guide](../DEVELOPMENT.md) for CLI equivalents and protocol limits.

## Manual decision

Run the [heat and coupled walkthroughs](../README.md) in two blank projects. Use the wizard on heat and explicit physics creation on Busbar. Verify the actual IDs and units, mesh identity, status, field and historical comparison. Repeat at the owner's normal display scale and narrowest usable layout. Record any unexpected selection, obscured control or lost draft. Review remains open pending independent evaluation and manual owner acceptance.
