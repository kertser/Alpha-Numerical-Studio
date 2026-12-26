# Numerical controls · version 1

Pinned before running the new cases. Require intact artifacts, valid metadata,
successful native execution and observed convergence for a positive finding.
No experimental validation or uncertainty claim.

* A. Homogeneous Cartesian block 0.10 × 0.02 × 0.01 m. Constant isotropic
  k = 10 W/(m K), insulated sides, 310 K at x = 0 and 290 K at x = 0.10 m.
  No sources. The exact affine solution is 310 − 200x K. Outward fluxes
  integrate to −0.4 and +0.4 W by Fourier's law. Check all nodes within
  1e-5 K, each end and net imbalance within 1e-5 W. Refine maximum size
  10, 5, 2.5 mm with minimum half maximum. Require increasing cell counts
  and spread in outlet power below 1e-5 W. This is an affine reproduction
  test, unsuitable for estimating an asymptotic rate.
* B. Apply [P2 protocol 1](../p2/PROTOCOL.md) unchanged after independently
  comparing geometry, effective materials, BCs, coupling, mesh and solver
  settings. Require all six widths in order, report raw differences without
  imposing a new tolerance. An unrelated successful solve is ineligible.
* C. Use tests/qualification/test_laminar_channel.py default Poiseuille
  case. Compare peak outlet velocity to 1.5 U within 1%, inlet and outlet
  integrated mass per unit depth to rho U H within 1%, imbalance within
  1% of that reference. Pressure is Elmer mechanical pressure in Pa.
* D. Use the qualification rod at stationary load, plane stress with zero
  Poisson ratio, fixed left, roller sides and end traction F. Require axial
  tip displacement FL/E and axial stress F within 1e-4 relative. Retain
  existing dynamic tests and their tolerances unchanged.
* Controls. Reject incompatible units and association even with identical
  samples. Reject missing, duplicate, stale and ambiguous assignment targets,
  invalid connectivity, corrupted blobs and incompatible studies. No result
  promotion on incomplete or failed convergence. Replayed keys must address
  the original attempt. A stop request alone never proves termination.
