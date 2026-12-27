# P3D engineering state

Branch `phase3/p3d-full-workbench-parity`. Current checkpoint resolves with
`git log -1 --format=%H -- experiments/p3d/STATE.md`. Base 9e9d962a.

## P3D.0 inventory checkpoint

Regenerate from a clean P3C checkout using
`python experiments/p3d/inventory.py /path/to/main /path/to/extended`
with the pinned trusted ElmerStudio trees. Run `python -m pytest experiments/p3d`.

Ledger keys cover the union of registered nodes and feature contributors,
source and test file leads, examples and P1 register IDs. Historical backend
qualification and limits are retained under historical by branch. A node has
no individual qualification inferred from its parent. The baseline column
locates reusable core code. No UI or solver parity inferred from matching keys.
All keys remain pending. File leads still need function-level review, including
unregistered workflows, UI actions, example factories and historical checkpoints.
The extended tree adds 17 nodes absent in P3C, including internal electrodes,
electrochemical heating, geometric selections and function types.

Next implement revision-safe Build All handoff, single-domain assignment and
material snapshot provenance. Physical Windows, GPU and SSH acceptance pending.
