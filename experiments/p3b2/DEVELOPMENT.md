# Review connections and development candidates

[Start with the pinned review instructions for Linux and Windows](recovery/START.md).

This opt-in tool is separate from installed Studio and production updates. Use a trusted clean
checkout that contains these tools on both computers. The rejected revision alone lacks the
helper. Select the branch in Git once and record the exact 40-character commit you have
reviewed. A profile pins that commit. A moving branch name cannot activate code.

## Prepare once

Follow [Linux setup](README.md#linux-workbench). A remote Linux server runs
`./setup-workbench.sh --server-only` and needs a working solver. Check dependencies as
the SSH account, including Git, Python 3.12 with venv, Node 22.18+ in the 22 line and npm
on the noninteractive PATH for staging. Check the SSH fingerprint independently. Configure
the alias, existing known hosts and a key or agent. Batch authentication and strict host
checking must work. Install no credentials in the profile.

The graphical client needs Python 3.10+ with Tk, Git and Node as above. In the client checkout
run `npm --prefix web ci --ignore-scripts --no-audit --no-fund` and
`node web/node_modules/playwright/cli.js install chromium` if not already prepared.
Local Linux setup includes web dependencies. Run from the root of the client checkout.

* Linux launches the selector with `python3 tools/development.py`.
* Windows launches it with `py -3 tools/development.py`. For a separate desktop shortcut,
  run `.\Install-StudioDevelopment.ps1` with pythonw.exe on PATH. An existing shortcut at
  this destination is preserved. The old remote shortcut and profiles are independent.

Enter a new profile name, SSH alias (empty for local Linux), absolute Linux checkout and
its full SHA. Choose **Add profile**, then **Check** to view pins, protocol, staged builds
and Elmer discovery. For another checkout or alias, create a different profile. Stored
profiles take precedence over the entry fields after creation. **List projects** fills the
project chooser. Enter a new short name and choose **New blank** or **Example** for the
Busbar tutorial. **Open / reconnect** opens an existing project. After a disconnect, close
the old launcher if still connected, reconnect to the same project and inspect attempts
before submitting any job. The GUI waits for the launcher to finish before re-enabling
actions. Close the project window to return. Resolve drafts first. Running jobs can outlive
the window.

## Repeatable Linux example

Use new names for each creation. Set the local pin only after verifying the checkout.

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

Obtain the desired full commit from the trusted review branch. Enter it in **Pin**,
then choose **Stage**. Close active projects and wait for jobs to finish before **Activate**.
Use **Rollback** to return to the preceding profile target. CLI equivalents follow.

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
protocol p3b2-owner-v1 and schema 1. Compatible client and server commits may differ.
The checks report both commits. They do not negotiate arbitrary future workbench protocols
or guarantee a successful solve. Activation and rollback check both readers, the simulation
gate, managed writer locks, locations and active attempts. Activation only switches the
profile for future launches. These are point-in-time checks across separate invocations.
Do not start concurrent profile changes. No service port is published. On a trust failure,
verify the actual host and credentials independently. On a lock or unknown attempt, inspect
the project and reconcile through the normal service. Leave locks, recovery data, existing
installations, project schemas, Solver Manager and TUF untouched.
