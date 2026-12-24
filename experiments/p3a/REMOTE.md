# Operating Studio through SSH

Use the Linux checkout for the project, P2 owner, Gmsh and Elmer. The Windows or Linux workstation runs the same web bundle and VTK-Wasm in its own sandboxed Chromium. The server does not need a display, window manager, client browser or GPU. The two machines must be trusted, including their local user accounts, checkout, browser, SSH configuration and installed dependencies. This is a single-owner development workflow.

## Prepare the Linux host once

Use the [normal Linux prerequisites](README.md#install-on-another-linux-workstation), including the native shared libraries and solver, with an existing authenticated OpenSSH service. Use a private account and local filesystem. Example paths below assume a checkout at /home/mike/Alpha-Numerical-Studio-p3a. Substitute your actual absolute paths. The remote account must be able to find Elmer from a noninteractive SSH command.

```bash
cd /home/mike/Alpha-Numerical-Studio-p3a
command -v ElmerSolver
./setup-workbench.sh --server-only
mkdir -p -m 700 local-data
```

This builds the normal frontend and skips the browser install. The client launcher starts the server on demand. Leave any existing owner of the same project closed. Use a new directory name for a new busbar. Parent directories must exist.

## Prepare the client once

Install Node 22.18+ in the Node 22 line and OpenSSH client. Use a verified checkout of the same branch. Keep the web directory and the three Studio PowerShell scripts together on Windows. In the checkout run the following in PowerShell or Bash.

```text
node --version
npm --prefix web ci --ignore-scripts --no-audit --no-fund
node web/node_modules/playwright/cli.js install chromium
```

On Windows use npm.cmd if local policy prevents running npm.ps1. The remote application does not require Python, Elmer or a compiler on the client. Keep the Playwright browser cache. Chromium needs a normal graphical client session.

Configure your existing OpenSSH alias, here named studio-linux, with HostName, User, optional Port and IdentityFile. Verify the server host-key fingerprint independently with its administrator before trusting it. Provision the key in known_hosts and use key-based authentication with the private key unlocked in the local SSH agent. Forwarding that agent is unnecessary. The following check must succeed without prompting.

```text
ssh -T -o StrictHostKeyChecking=yes -o BatchMode=yes studio-linux "command -v ElmerSolver"
```

Use a dedicated alias without startup commands or other forwards. The server must allow SSH local forwarding to its own 127.0.0.1. The launcher uses no fixed service port, proxy service or firewall change. Never enable a public bind or disable verification to resolve a connection error.

## One-click Windows startup

Update the client checkout and the server build together. Keep the client in a stable, trusted directory and use the normal PowerShell execution policy. For a new connection, open PowerShell 7 in the client checkout and run

~~~powershell
.\Install-StudioRemote.ps1
~~~

At the prompts supply your verified SSH alias, absolute Linux checkout directory and absolute Linux project directory. Choose the existing project to reopen its computations. The [installer](../../Install-StudioRemote.ps1) creates **Studio Remote** on your desktop. It saves those three strings in %LOCALAPPDATA%\Alpha-Numerical Studio\remote.json. Host, account, key selection and port may live in your user OpenSSH config. Keep credentials in the SSH agent. The shortcut contains only local launch information. The installer prints the selected executable. It prefers the running PowerShell 7 installation, then the standard Program Files PowerShell 7 installation, then pwsh.exe on the trusted user PATH. When those are unavailable it warns and uses the system Windows PowerShell if installed. The P3B1 shortcut invokes the local startup script with `-NoProfile -WindowStyle Hidden -File`. Normal execution policies apply. Node and OpenSSH must be on the normal user PATH.

1. Open **Studio Remote**. The application window reports connection, authentication and project loading. The shortcut keeps PowerShell in the background. The same authenticated frontend opens in a disposable Chromium app window. No independent server startup is needed.
2. Check **Remote · SSH** in the footer. Use **Studies** to resume inspection of a running job. Use Ctrl+R for a client reload while connected.
3. On connection failure, close the error surface. Check SSH, dependencies and the project lock. Use **Retry** or **Cancel** in the launcher dialog. For detailed errors run the direct client command below. Use **Reconnect** inside Studio to request a fresh session while the host is connected. After clean shutdown, open the shortcut again. Never retry an uncertain computation until you have checked its recorded state.
4. To change connection details rerun the installer without switches. To move the checkout or repair an existing link while keeping your settings, use the instructions below. To remove the shortcut delete it and its remote.json. Retain project data and any client exports.

### Repair an existing shortcut

Refresh an existing link once to enable quiet launch in P3B1. Open your approved **PowerShell 7** session (the owner used 7.6). In the updated client checkout run

~~~powershell
$PSVersionTable.PSVersion
.\Install-StudioRemote.ps1 -ReuseSettings
~~~

Verify the printed executable and the shortcut's **Properties → Target**. The repair reuses the saved connection file without rewriting it. If settings are missing, configure a new connection. If no suitable executable is available, install an approved PowerShell 7 or use the direct Node launch below. If policy blocks the script in your chosen shell, check **Get-ExecutionPolicy -List** with your administrator. Leave the policy and SSH verification intact. A script-policy error occurs before connection to the engineering server.

## Desktop and browser modes

The default is a maximized Studio window on first launch. Resize and position it, then leave it settled for a second before closing. The launcher samples placement in the client home under `.alpha-numerical-studio/workbench-window.json`. Invalid or unavailable positions fall back to maximized where the window manager permits. Close Studio and move this file aside to reset placement. This file carries no credentials, project data or panel layout. See [desktop scope and physical checks](../p3b1/REFINEMENT.md).

Append `-Browser` to the direct PowerShell command or `--browser` to the Node command for a managed browser window. The normal GPU path and optional software rendering switch are independent of this choice.

## Connect on Windows without a shortcut

From the client checkout in PowerShell run

```powershell
$Studio = @{
    Server = 'studio-linux'
    Checkout = '/home/mike/Alpha-Numerical-Studio-p3a'
    Project = '/home/mike/Alpha-Numerical-Studio-p3a/local-data/p3a'
}
.\Connect-Studio.ps1 @Studio
```

Use an approved local PowerShell execution policy. The direct Node command below is also portable to Windows when entered on one line.

## Connect on Linux

```bash
node web/remote.mjs studio-linux /home/mike/Alpha-Numerical-Studio-p3a /home/mike/Alpha-Numerical-Studio-p3a/local-data/p3a
```

The review machine already contains this project. On another server this creates a fresh tutorial at that path. Use simple absolute paths with letters, numbers, spaces, dots, underscores, plus signs or hyphens. The validated paths do not expand tilde or variables. Keep the launching terminal open. The shell and client use the server's build, regardless of local build products. Neither launch command forces software graphics. Use the information icon to inspect the pixel check, adapter, driver when available, frame times, losses and scene size. Opt into software on a failing workstation with `-Software` on PowerShell or `--software` on Node. Check the button for rebuilding a failed view. Model and numerical operations remain available.

Downloads go to the **client** user's .alpha-numerical-studio/exports directory. Keep the home directory private, including its Windows ACL. Save before disconnecting. Check the exported file on the client. Direct launches also print a saved-file confirmation. There is no background upload.

## Disconnect and reconnect

Close the Studio window. When using a terminal, wait for the launcher to exit before closing it. This closes browser and SSH, sends EOF to the headless owner and releases its project lock. Closing the client never sends Stop. Use Studies → Stop job to request scientific cancellation explicitly. On a tunnel outage, wait for SSH connection cleanup, then repeat the same client command with the same absolute project directory. A port collision also requires a fresh launch. If the previous owner still holds the project, reconnect after it exits. Never remove lock files. Inspect Studies and Revisions before retrying any action whose receipt was lost. There is no automatic compute submission. Run history and completed artifacts belong to P2. Provisional edits survive normal tab reloads within one owner process only. A lost SSH session may lose unsaved drafts.

P2 launches the worker in a separate session with independent file descriptors. Use a server whose session policy permits independent jobs after logout. Verify the forced disconnect test below on the intended host before relying on long jobs. Host shutdown, session-wide process cleanup and administrative job termination can still interrupt execution. Reconcile unknown attempts before retrying.

## Connection and benchmark details

The [launcher](../../web/remote.mjs) reserves a dynamic client loopback port, selects a separate high server port and uses one SSH process with strict host-key validation, batch authentication, forwarding failure checks, keepalives and agent/X11 forwarding disabled. The server starts through `./review-studio.sh --server-only PROJECT --forward-port REMOTE --client-port LOCAL` over private standard streams. The server binds 127.0.0.1 only and compares Host and Origin with the exact forwarded browser origin. No proxy headers are trusted. Both ports fail closed on collision. The local listener serves only the SSH forward. The server exposes fixed public assets and the authenticated P2 endpoints.

A one-time invitation is sent through SSH stdout into the trusted launcher and delivered in memory once the exact loopback page signals readiness. There is no password form. SSH still requires a verified host and a working non-interactive key. Never redirect that control stream to a log. Never send a credential in a URL, command argument, screenshot or pasted transcript. The invitation expires after 60 seconds. The resulting P2 session uses CSRF and expires after an hour. Reload to re-pair. No remote debugging socket, Vite server or CSP exception is needed.

For a repeat on the Quadro RTX 5000 or a new GTX 1660 Ti measurement use a new benchmark project, a consistent window and display scaling, and an idle local desktop. Keep the benchmark window visible. Run these sequentially on the Windows client.

```powershell
$Studio.Project = '/home/mike/Alpha-Numerical-Studio-p3a/local-data/gpu-review'
.\Connect-Studio.ps1 @Studio -Benchmark
.\Connect-Studio.ps1 @Studio -Benchmark -Software
```

Linux uses the same Node invocation with `--benchmark`, then `--benchmark --software`. Each writes a unique studio-gpu-*.json under the client home directory. Each records the observed device and browser, startup, viewport dimensions, worker and action timings over 40 orbit steps, p50 and p95, or a graphics failure with exit code 2. The transfers array records Wasm HTTP status, encoding, declared compressed size, browser completion or network error without credentials. A failure here precedes VTK rendering. Keep the JSON from both runs. Compare matching viewport sizes. The action timer includes automation and two animation frames. This benchmark changes no model and launches no solver. Confirm the actual browser adapter and GPU activity with local OS tools. A detected NVIDIA adapter alone cannot qualify hardware acceleration or scientific correctness.

For a destructive **test of the connection only** use the following command. It creates a unique disposable project under the specified existing directory, runs real Elmer, kills only its own client SSH process during solving, reconnects and checks the same single completed attempt and its temperature result. It requests software graphics to isolate connection testing. Allow several minutes.

```bash
node web/qualify-ssh.mjs studio-linux /home/mike/Alpha-Numerical-Studio-p3a /home/mike/Alpha-Numerical-Studio-p3a/local-data
```
