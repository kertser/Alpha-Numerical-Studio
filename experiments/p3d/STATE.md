# P3D engineering state

Branch `phase3/p3d-full-workbench-parity` on draft PR #23. Get this checkpoint
with `git log -1 --format=%H -- experiments/p3d/STATE.md`. Base 9e9d962a.
[Previous evidence and reproduction commands](CHECKPOINTS.md) cover graphical
assignment repair, materials, shared editors, stationary and transient heat,
Joule heat, electrostatics, structural dynamics, modes, finite deformation,
buckling, harmonic response, species and flow. All are bounded workflows.

[Ledger](ledger.json) contains source pins, limitations and remaining IDs.
List them with `python -c 'import json; print(*[(k,v["state"]) for k,v in json.load(open("experiments/p3d/ledger.json"))["rows"].items()])'`.
58 partial and 724 pending entries include discovery leads. Function-level
coverage remains incomplete. Physical Windows and GPU acceptance, packaging
and full remote regression remain open.

## Repeated inlet release

Signed pressure correction changes Elmer traction for prescribed physical
pressure. Uniform −2 and +3 Pa controls passed. The 40 mm plug flow gave
39.99999990 s weighted residence vs 40 s V/Q and 40 Pa s integrated pressure
at +1 Pa. Two flux-weighted pulses of six reached the outlet. A shortened
area-weighted run censored all twelve with no mean. [Browser evidence](pulse.png)
covers a blank project through solve, RTD and trajectory inspection. Flow and
cancellation checks passed (7), web tests passed (48). Reproduce after web build.

```sh
python -m pytest -q experiments/p3d/test_{flow,release,transport_time}.py
node web/qualify-authoring.mjs "$(mktemp -d)/pulse" pulse
```

Limits include 64 parcels across all assigned inlets and eight pulses.
Independent wall controls, reuse of historical solutions, additional source
types, animation and dose remain open. Next integrate node:mp.te using
the existing thermal strain law and constrained expansion benchmark.
