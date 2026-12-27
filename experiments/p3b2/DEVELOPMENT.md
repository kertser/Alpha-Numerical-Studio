# Earlier review checkout instructions

**Historical developer reference.** For current startup, prerequisites, profiles, approval and recovery use the [Studio Manager guide](MANAGER.md). The previous exact Node pin and workflow below are superseded.

Use a clean, independently reviewed checkout of this candidate on each computer.
The [manager replay](workflow/MANAGERS.md) covers the current controls. The
[recovery walkthrough](recovery/START.md) applies to the earlier pinned revision.
Studio Development has separate shortcuts, project storage and profiles. Installed
Studio, Studio Remote, Solver Manager and production TUF updates keep their settings.

## Prepare once

The reference runtime is Node 22.18 or later in the 22.x line. Node 26.10.0 is
also admitted. The manager and Linux setup look on PATH, then in common nvm and
fnm installations. Set `STUDIO_NODE` to the absolute path of `node` or `node.exe`
to select an installation explicitly. Put the same installation on PATH for manual
npm commands. Future Node versions require separate validation.

**Linux workstation or server** uses Git, Python 3.12 with venv, npm and curl.
Run the following from the reviewed checkout. For a headless server add
`--server-only` to setup and omit the last line. A workstation also needs Python Tk.

```bash
./setup-workbench.sh
command -v ElmerSolver || .venv/bin/python -I -m studio.core.solvers install elmer
python3 tools/development.py
```

To add a Linux application-menu entry, run
`python3 tools/development.py --install-shortcut`. This writes a new desktop
entry under the current user’s XDG applications directory.

**Windows client** uses Python 3.10+ with Tk, Git, OpenSSH, Node and npm.
Use PowerShell from the reviewed client checkout. A Linux SSH client can use
the same client-only installation with `python3` in place of `py -3`.

```powershell
npm --prefix web ci --ignore-scripts --no-audit --no-fund
if ($LASTEXITCODE) { throw 'Client setup failed' }
node web/node_modules/playwright/cli.js install chromium
if ($LASTEXITCODE) { throw 'Chromium setup failed' }
py -3 tools/development.py
```

Run `.\Install-StudioDevelopment.ps1` for the optional **Studio Development**
desktop shortcut. Both installers refuse to overwrite existing links.

## Connect and check

1. For SSH, independently verify the server fingerprint and configure a known
   host, SSH alias and key or unlocked agent. Test
   `ssh -o BatchMode=yes -o StrictHostKeyChecking=yes studio-linux true`
   with your alias. The Linux account needs the setup tools in its noninteractive
   environment to stage updates. See [remote prerequisites](../p3a/REMOTE.md).
2. Choose **Add profile**, enter a short profile name, SSH alias and absolute
   Linux checkout. Leave the alias empty for local Linux. **Discover revision**
   reads HEAD using Git. Confirm the displayed server, path and complete commit
   against your trusted review before allowing the checkout to run. No SHA typing
   or credentials in the profile are required.
3. **Check** shows client and server revisions, protocol, schema, runtime and
   dependency diagnostics. **Connect** checks again and lists managed projects.
   **Refresh** reloads the profiles and checks the selection. **Edit** rediscovers
   the checkout. **Remove** forgets the local profile after confirmation and leaves
   server files intact. If an older profile lacks manager support, use a prepared
   checkout of this candidate.

## Create, save and recover

- **New blank** assigns an unused name each time. **Busbar example** starts the
  tutorial. Close the workbench to return to the manager. Untouched blanks stay
  in **Drafts**, outside the main list. On closing an edited draft, choose Yes
  to save under a title, No to move it to Trash, or Cancel to reopen it. Active
  attempts keep the draft recoverable. Resolve unapplied editor inputs in the
  workbench before closing.
- **Save** names the existing project. **Rename** changes its display title.
  Both preserve the original directory, project ID, revisions and attempts.
  Applied edits are already durable. **Save as…** forks an independent project
  at the selected revision. Rebuild and review its assignments before solving.
  The original keeps its builds and attempts.
- Filter **Projects**, **Drafts** or **Trash** by title, model, project ID or
  last attempt. Select and **Open** or double-click. After a dropped session,
  **Refresh** and **Reconnect** to the selected or last project. Inspect the
  existing attempt before submitting another. Jobs can outlive the window.
- **Move to Trash** requires confirmation and keeps the original files. **Restore**
  returns the same ID to Projects. Trash holds at most 100 entries and never
  purges data. The manager refuses destructive changes while a writer or active,
  stopping or uncertain attempt owns the project.
- **Import .esm** and **Export .esm** use the bounded model-only Busbar tutorial
  exchange (256 KiB maximum). Export requires a new destination. Import validates
  the model and assigns fresh identities. CAD project forks use **Save as…**.
  A project outside the managed root still opens through its original launcher.

## Repeatable Linux example

These CLI examples are optional. The CLI uses storage names, which stay fixed
after a display-title change. Omit `--project` on `new` to allocate a draft name.
Set the local pin only after verifying the checkout.

```bash
pin=$(git rev-parse HEAD)
python3 tools/development.py profile local --pin "$pin"
python3 tools/development.py check local
python3 tools/development.py new local --project plate
python3 tools/development.py copy local --project plate --copy plate2
python3 tools/development.py projects local
python3 tools/development.py open local --project plate2
```

## PowerShell example over SSH

Use a matching client checkout for initial setup. Verify that the server is already at
the same commit. Replace the alias and server checkout to suit the installation.

```powershell
$Pin = git rev-parse HEAD
py -3 tools/development.py profile lab --server studio-linux --checkout /home/mike/Alpha-Numerical-Studio-p3b2 --pin $Pin
py -3 tools/development.py check lab
py -3 tools/development.py new lab --project remote-heat --no-open
py -3 tools/development.py open lab --project remote-heat
```

Use the same arguments after `python3 tools/development.py` on Linux. The optional
`--no-open` creates or inspects the project without opening Chromium. **Copy** calls
Service.fork at the saved revision and creates a new identity. It excludes run history.
Rebuild, confirm topology and reassign inputs in the fork. Keep the original for pinned
results. No live database copy or arbitrary path discovery is involved. Existing projects
outside `~/.alpha-numerical-studio/development/projects` still use their original launcher.

## Side-by-side update

In Connection Manager choose **Check** and select a commit. The list includes
the active and staged versions, the client checkout and up to 32 recent commits
known to server Git. It does not poll a public branch or change an existing
checkout. Review the full selected hash and choose **Stage**. Wait for owners
and jobs to finish, select the staged build and choose **Activate**. **Roll back**
returns to the previous checkout. Each action asks for confirmation.
For client updates, prepare another clean checkout and keep the original available.
The following commands are the optional CLI equivalents.

```powershell
$Next = Read-Host 'Reviewed full candidate SHA'
py -3 tools/development.py stage lab --pin $Next
py -3 tools/development.py activate lab --pin $Next
py -3 tools/development.py open lab --project remote-heat
py -3 tools/development.py rollback lab
```

Stage creates a fresh directory under the private development candidates root, fetches
a known local commit or uses the repository's GitHub SSH URL, verifies HEAD and runs the
existing setup. Network access, server-side Git authentication and dependency availability
are needed for a fresh installation. Only stage trusted source. A commit identity alone
cannot establish publisher trust. No partial installation is replaced or cleaned. Inspect
a failed stage manually before choosing another pin.

Checks require a clean server tree, prepared web assets, matching server SHA, management
protocol p3b2-owner-v1, project-manager-1 capabilities and schema 1. Compatible client and server commits may differ.
The checks report both commits. They do not negotiate arbitrary future workbench protocols
or guarantee a successful solve. Activation and rollback check both readers, the simulation
gate, managed writer locks, locations and active attempts. Activation only switches the
profile for future launches. These are point-in-time checks across separate invocations.
Do not start concurrent profile changes. No service port is published. On a trust failure,
verify the actual host and credentials independently. On a lock or unknown attempt, inspect
the project and reconcile through the normal service. Leave locks, recovery data, existing
installations, project schemas, Solver Manager and TUF untouched.
