# P3D engineering state

Branch `phase3/p3d-full-workbench-parity` on draft PR #23. Get this checkpoint
with `git log -1 --format=%H -- experiments/p3d/STATE.md`. Base 9e9d962a.
[Previous evidence and reproduction commands](CHECKPOINTS.md) cover graphical
assignment repair, materials, shared editors, stationary and transient heat,
Joule heat, electrostatics, structural dynamics, modes, finite deformation,
buckling, harmonic response, species and flow. All are bounded workflows.

[Ledger](ledger.json) contains source pins, limitations and remaining IDs.
List them with `python -c 'import json; print(*[(k,v["state"]) for k,v in json.load(open("experiments/p3d/ledger.json"))["rows"].items()])'`.
59 partial and 723 pending entries include discovery leads. Function-level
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
types, animation and dose remain open.

## Stationary thermal expansion

Shared interface compatibility and material requirements now admit HT and
small-strain Solid Mechanics on one 3D domain. Edit strain reference temperature
in Physics > Thermal Expansion. At 313.15 K with a 303.15 K reference, E 200
GPa, ν 0.25 and α 10⁻⁵/K, the restrained cube and [browser bar](expansion.png)
gave −40 MPa in all normal directions. A uniform 1 µm displacement on all faces
keeps strain zero while avoiding an ill-conditioned relative convergence test.
The earlier zero-displacement control reached the same stresses but exhausted
30 iterations near a displacement norm of 10⁻²⁰. No tolerances changed.

```sh
python -m pytest -qs experiments/p3d/test_expansion.py
node web/qualify-authoring.mjs "$(mktemp -d)/expansion" expansion
```

Dynamics, transient heat, harmonic and modal solver regression passed (5).
Stationary and transient CFD with particle unit tests passed (22, one skip).
Next implement node:mp.nitf with computed convection and a heat balance control.
