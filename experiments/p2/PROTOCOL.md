# W2 busbar protocol 1

Pinned before service qualification. The oracle is the accepted
[3D tutorial](../../tests/test_tutorial_busbar.py) at 6bfee70, including its
original mesh and coupled stationary Elmer settings. The documentation
example called busbar has different geometry. Never substitute it.

* Record the solver return code, StudyRunner convergence judgment, declared
  convergence criteria and diagnostics independently of the following checks.
  Missing output, missing status or contradictory source metadata cannot support
  a positive finding. A nonconverged solution may be inspected with that label.
* Pin the study and step, original mesh and point association, scalar T in K,
  stationary frame zero, all domains, undeformed. Use native Solution.evaluate
  nodal extrema and Solution.integrate with average=True for the volume mean.
  Keep the arithmetic nodal mean separately for headless comparisons.
* At the tutorial inputs (upper contact positive, two lower contacts grounded,
  20 mV, 293.15 K, h = 5 W/(m² K), 50 mm width), require seven domains,
  maximum strictly above 300 K and maximum minus minimum strictly below 10 K.
  This supports a single-case finding only. For the full tutorial require
  50, 60, 70, 80, 90 and 100 mm, in order, and strictly decreasing volume
  means. Never pass the series from a subset. Record measured differences
  against native runs without introducing a new tolerance.
* For the separate analytical strip control run tests/qualification/test_busbar.py
  unchanged, including reversed polarity, short circuit, reduced cooling
  and the changed variant's relative tolerance of 1e-6 on both temperature
  rises. This cannot certify the 3D field. Neither case provides experimental
  observations, design acceptance, a mesh convergence study or uncertainty bounds.
* On a disposable copy substitute an incompatible unit or a different field
  association while keeping the values. Expect refusal of the finding. Replay
  the unchanged reference as a positive control. This check cannot detect a
  plausible but physically incorrect array with consistent metadata and hashes.
* Faults, edited inputs outside the stated conditions, missed checks, uncertain
  process ownership or lost integrity must not yield an acceptance claim.
  Changing this protocol requires a new version and distinct evidence.
