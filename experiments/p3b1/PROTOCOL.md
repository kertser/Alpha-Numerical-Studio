# P3B1 predeclared review checks

Baseline 5858c3cac4dad921d5a9383ddb452a4482f75090. Scope is native geometry in SI and native geometry units. Test before promoting any parity row. Display tessellation is excluded from numerical comparisons.

* A. Start with no component. Author the seven tutorial parameters and the ordered three-plane sequence through the same commands as the manual editor. Compare with a separate native tutorial build at 50 mm. Require identical domain, boundary, edge and point numbers, adjacency, object membership, native signatures, dependency edges within geometry, ordered features, sketch coordinates and plane frames. Compare floating bounds and SI measures with relative tolerance 1e-10 and absolute 1e-12. Check the three exposed contacts independently with the existing tutorial detector.
* B. Cut a centred through-hole of radius 0.2 m through a 2 × 1 × 1 m block, translate and vary the width. Verify volume (width minus pi times radius squared) and translated bounds with the same tolerances. Inspect prefixes, swap independent features, reject invalid dependency order, test copy, delete, undo and lost or tied references. Failed builds must leave the last successful scene accessible. Test two-dimensional area separately.
* C. Generate a two-body STEP with independent 10 mm cubes, import into mm geometry, expect two domains and 2e-6 cubic metres total with the above tolerances. Verify transform, repair record, byte equality and reopen. Reject missing, damaged or oversize input without replacing good geometry.
* D. Keep P2 protocol 1 and all six widths unchanged. Re-run service, browser and native references. No claim of physical validation. Keep the deferred FULL durability latency gate.

Record sample context and failures alongside successes. Check stale commands, replay, ownership, revoked or foreign access, resource bounds and restart. Report rendering, interaction, native evaluation, transfer, remote and sustained performance separately. Hardware and owner acceptance remain independent gates.

## Compatibility addendum

Use Gmsh 4.15.2 on Linux. Retain the native test_step_import.py cases, volumes and tolerances for the two-cavity sphere, a box with a void and IGES surfaces bounding separate, touching and nested regions. Compare every native number, signature, adjacency and feature owner across independent service and direct builds and reopen. Require material domain and thermal boundary assignments to survive native archive relocation and require CAD domain and boundary sets to resolve unchanged after reopening the private workspace. A surface import without the required repair must produce no volumetric claim. Windows process exit is a separate platform check.

## Additional coverage before palette checks

Require the default sphere, cone, cylinder, torus and ellipsoid as five separated native volumes. Compare all five to a separate direct geometry build with the same SI criteria as A. Use a unit box pair displaced by 0.5 m for union and intersection. Require 1.5 and 0.5 m³ respectively when interior partitions are removed. Also check three 0.5 m³ regions for partitioned union. Rotate, scale, mirror and array boxes without overlaps and require four bodies of 0.125 m³. Revolve a 1 × 1 m profile starting at radius 1 m and require 3π m³. For STEP and IGES short extensions and BREP require the C cube counts, measures and original bytes. Test closed profile creation from a polygon and planar conversion from a four-edge curve loop by area. A miss or failure leaves that case open.
