# Development connection and project replay

[Windows and Linux instructions](../DEVELOPMENT.md) · [Connection Manager](connection.png) · [Project Manager](projects.png) · [Focused results](manager-results.json)

## Design and recovery boundaries

Use the native manager to choose a trusted Linux project before the workbench
has an authenticated owner session. A browser file picker cannot select a
server account or safely grant itself a new project. The desktop passes a title
and accepts an allowlisted close intent from its paired main frame. The native
client resolves that intent after releasing the session. No browser command can
select a server path, stage a build or submit an SSH invocation.

An automatically named blank owns a normal service workspace from its first
revision. The title, draft flag and Trash flag are private manager metadata,
keyed to the immutable project ID. Renaming a directory would break reconnect
by its old path. A database copy would bypass service lineage checks. The
manager writes a small atomic sidecar instead. **Save as…** uses the service
fork. Neither a title change nor Trash rewrites the model or revision history.
Trash is reversible and bounded by count. It never purges data. Direct owner
access outside the manager still exists. Use operating-system permissions to control access.

Development updates stay separate from production TUF. Approved hashes pin
code after the operator verifies it. They carry no publisher signature.
The stage environment requires network access for missing dependencies.
Activation and rollback inspect both checkouts and the managed inventory,
including drafts and Trash. These are point-in-time checks. Coordinate owner
launches and profile changes across machines. A failed activation leaves the
previous local profile in effect.

## Focused evidence

The screenshots show real Tk 8.6 windows on Linux x86-64 under Xvfb with
Python 3.12.3. The desktop replay uses sandboxed Chromium with software rendering.
The SSH screenshot used client Node 26.10.0 and server Node 22.23.5. The
short-lived loopback alias is intentionally unusable outside the test.
Commit IDs identify the local implementation checkpoints before integration.

- In the SSH replay, Tk added a disposable profile, read the full checkout
  revision using Git over strict batch SSH, checked compatibility, connected,
  listed five existing projects and removed the profile. The replay supplied
  the confirmation responses. It left project contents untouched.
- In a separate Linux home the ordinary launcher opened two successive
  auto-named blanks in Chromium. The repeatable replay below automates a real
  3D component edit and revision 2 save, rename, independent fork, reconnect,
  title handoff, search, confirmed Trash and restoration of the original ID.
  It supplies dialog decisions and replaces the launcher callback with a
  Playwright driver around the same desktop and host. It also checks that
  the desktop rejects an unknown close action.
- A separate local run used a fresh detached Git candidate and cached,
  previously built assets. A held service writer and a real open Chromium
  session each prevented activation. With both closed, activation, reopen
  and rollback preserved the selected ID and revision. This test exercised
  local staging without dependency installation.
- A Windows desktop, Windows shortcut execution, remote WAN, hardware DPI,
  external GitHub fetch, fresh candidate installation and a performance
  budget were not qualified here. Supervisor recovery under link loss has
  separate [earlier evidence](../recovery/LEASE.md). This replay checks
  reconnect and manager protections, without rerunning a solve.

## Repeat from a clean prepared checkout

Run the following on Linux with Tk, Pillow, the installed Playwright browser,
the prepared Python environment and Xvfb. The Tk replay redirects HOME to
a disposable directory and writes its screenshot to
`.cache/manager-replay/projects.png`. If the browser cache is elsewhere,
set `PLAYWRIGHT_BROWSERS_PATH` to its absolute location before launching.

```bash
.venv/bin/python -m pytest -q experiments/p3b2/test_development.py
node --test web/src/desktop.test.mjs web/src/remote.test.mjs
xvfb-run -a .venv/bin/python -m experiments.p3b2.workflow.manager_smoke
```

For the SSH check, configure your own verified alias as described in the
[setup guide](../DEVELOPMENT.md), then add a new profile, compare the
discovered hash independently, run **Check**, **Connect** and **Refresh**,
return to **Connections** and remove only that disposable profile.
