# P3B2 final integration • owner gate

Baseline 4bc815fc488209982427d32c4a51a0d49fae2c38, draft PR [#21](https://github.com/kertser/Alpha-Numerical-Studio/pull/21). Review the [GUI guide](MANAGER.md), [parity register](PARITY.md) and [proposed P3C scope](P3C.md). The owner decides acceptance. No release, production update or merge.

## What changed and what to check

| Owner check | Review path | Evidence or remaining boundary |
|---|---|---|
| 1–2 | Add connection, verify host, discover or prepare, check and connect | Strict OpenSSH and explicit approval. Direct new host enrollment supports Ed25519 on port 22. Physical Windows to Linux replay pending |
| 3 | Open multiple projects, switch via Project, use Recent and Favorites | Local Tk and real Chromium bridge exercised. One active workbench per Manager |
| 4–6 | Trash disposable copies, permanently delete one, empty the remainder with a locked project present | Only previously confirmed identities and revisions in the private server inventory. Suspicious entries and interrupted attempts require inspection |
| 7 | Check client runtime in Manager | Actual Linux Node 26.15.1 launcher and Chromium probe passed. Node 22.23.5 reference build. Windows qualification separate |
| 8 | Right-click Materials and an assignment, review a source, save and export a personal library | Project snapshots persist. Unexported personal drafts last for the page session |
| 9 | Browse all capabilities, search for turbulence and inspect availability | Legacy and planned rows are informational. Experimental is reserved for a limited working adapter. No new solver claims |
| 10 | Apply Coarse to a 100 mm long solid and switch m, cm, mm | Browser replay checks 0.015, 1.5, 15 and back. Symbolic input is retained |
| 11 | Add, edit, cancel, disable, remove and undo a local control. Build, show, hide and clear a mesh | Browser lifecycle and one real native generation with invalidation and undo. Historical attempts retained |
| 12–14 | Right-click in tree and viewport, move across menu groups, use arrows, Escape and title | Shared handler preserves text editing. Browser replay checks default suppression, direct switching, keyboard focus and compact title |
| 15 | Compare a blank project and Busbar, then use Editable copy | Same menu bar and manager actions. Legacy inspectors and scientific edit scope remain for accepted native projects. Explicit generalized copy passed build and preparation with five assignments held for review |

## Change-based verification

- Manager suite, permanent deletion tests, tutorial conversion and targeted scientific tests in this increment. Tested lock refusal, stale identity/revision, unsafe links, interruption, terminal uncertainty and active jobs. The hidden deletion directory is the commit point. Cleanup interruption requires inspection.
- Node 22 frontend build and 43 tests, generated schema and capability ledger checks. Sandboxed Chromium replay in [qualify-final.mjs](../../web/qualify-final.mjs). [Interaction record](final/owner.json).
- [Project management](final/projects.png) · [Physics browser](final/physics.png) · [Busbar](final/busbar.png).
- No solver translator change, numerical tolerance change, six-width sweep or production trust enrollment. The copy exercises CAD preparation and blocks unreviewed solves. Numerical equivalence of a subsequently reassigned copy has not been asserted.
- The Linux GUI checks used disposable workspaces. Network bootstrap, remote provisioning, actual Windows desktop/SSH, installer repair and a live channel update remain owner or packaging checks. Existing trusted updates require a separately installed Phase 2 deployment. Full CI status belongs to the PR checks.

### Follow-up verification

The live Linux SSH smoke used an isolated loopback account environment and a pinned temporary host key. Node 26.15.1 opened the same disposable remote project twice through fresh SSH tunnels. A separate Tk replay confirmed Favorites, batch Trash and Empty Trash with one writer-protected project.

The first CI attempt hit a broken pipe during an intentionally oversized CAD request. The client now reads the server response even when the rejected body was still being sent, retaining the HTTP 413 and JSON checks. The focused transfer test passed. The next attempt found a stale export button name in the browser replay. The corrected empty-project heat workflow passed locally including a 62,294-byte native NPZ download, the solve and result checks. This run used existing numerical criteria.
