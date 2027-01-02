# P3D engineering state

Branch `phase3/p3d-full-workbench-parity` on draft PR #23. Get this checkpoint
with `git log -1 --format=%H -- experiments/p3d/STATE.md`. Base 9e9d962a.
[Previous evidence and reproduction commands](CHECKPOINTS.md) cover graphical
assignment repair, materials, shared editors, stationary and transient heat,
Joule heat, electrostatics, structural dynamics, modes, finite deformation,
buckling, harmonic response, species and flow. All are bounded workflows.

[Ledger](ledger.json) contains source pins, limitations and remaining IDs.
List them with `python -c 'import json; print(*[(k,v["state"]) for k,v in json.load(open("experiments/p3d/ledger.json"))["rows"].items()])'`.
378 partially qualified and 418 migration-pending entries include discovery leads. Thirty entries are verified within their stated scopes. Function-level
coverage remains incomplete. Physical Windows and GPU acceptance, packaging
and full remote regression remain open.

## Resumption from 3c335c3

[Signed Preview 3c335c3](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-3c335c32df9ea50ddd89459c8620ef1ee902b059) published at 07:23 UTC on 31 December 2026. Source checks and Manager packages passed for d72251f. The first approved publication signed the packages but received GitHub HTTP 500 while replacing the channel timestamp. The [approved retry](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52924377765/attempts/2) restored the canonical pointer and published the signed channel for d72251f. Draft PR #23 then advanced to 25dc40b for conjugate heat transfer, report assembly, scientific figures and native wall summaries.

[Source CI for 25dc40b](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52929957896) found a comparison regression. The frame comparison in the compatible-solution list indexed the newly extended physical basis as a fixed tuple. It now reads the named frame coordinate. The full targeted sweep regression passed locally, including the reopened comparison and its analytical temperature statistics.

Source CI and Manager packages passed on 802280a, which includes the approved application icon and native wall face analysis. The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-802280a1d319eeec64e7a634710d1e4c3c07c332) published at 09:09 UTC on 31 December 2026. The canonical channel referenced that exact source before draft PR #23 advanced to 62c9ceb with illustrated reports, conforming optical media, the LED condenser lesson, OpenFOAM face inspection and named plot views.

Source CI and Manager packages passed on 62c9ceb, including the Windows install, Repair, Reinstall and removal smoke test. The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-62c9cebe342204e01848a6043a1273cfdbea55e8) published at 09:42 UTC on 31 December 2026. The canonical channel referenced the approved revision before draft PR #23 advanced to 13e55eb with the independent domain spectra and absorption, optical interface detectors and emitters, and the Gmsh rebuild workflow.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52942703508) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52942695017) passed on 13e55eb. The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-13e55eb252ee310b21cfabdc1e033ac561553bac) published at 10:04 UTC on 31 December 2026. The protected signing job completed successfully, and the canonical Preview metadata points to this exact revision.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52945574884) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52945564807) passed on 15337cc. The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-15337cc6970b6337f2c9608c1f873eb04fcea881) published at 10:23 UTC on 31 December 2026. After checking the canonical channel, draft PR #23 advanced to 85a0e4e with independent emitter spectra, wall friction and consistent nested dialog behavior.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52947785101) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52947777275) passed on 85a0e4e. GitHub returned an incomplete JSON response during the first asset publication. The [owner-approved retry](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52948876923/attempts/2) published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-85a0e4e7d349df6d0a22f6b59c15b6241a134ced) at 10:42 UTC on 31 December 2026. The protected job completed and the canonical channel matches this revision.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52950592532) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52950582181) passed on b07653a. The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-b07653a8bb4ecd18e64e9e46da508593dcf3e524) published at 11:10 UTC on 31 December 2026. The [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52952235653) and canonical channel were verified before draft PR #23 advanced to ff7a219. That revision adds native mesh range comparisons and structural velocity, acceleration and elastic stress from archived harmonic solutions.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52954175120) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52954166432) passed on ff7a219. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-ff7a219db922eea814f6035f91f1095b69252714) published at 11:36 UTC on 31 December 2026. The [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52955594049) and canonical channel were verified before draft PR #23 advanced to 8761998 with the native OpenFOAM mesh check and forked instrument mount.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52958158597) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52958151508) passed on 8761998. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-8761998a6f0fafdb9ab3d94deb820ed3a050176f) published at 11:53 UTC on 31 December 2026. After the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52959367248) and canonical channel were verified, draft PR #23 advanced to d9a4d66 with transient structural motion and spatial reductions across saved frames.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52960390408) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52960382677) passed on d9a4d66, including the Windows installer smoke. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-d9a4d66d152e9cca37b8e11f1d741461a3e41bf0) published at 12:10 UTC on 31 December 2026. After checking the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52961715993) and canonical channel, draft PR #23 advanced to 059a115 with transient conjugate heat transfer, compact Workbench commands and wavelength-dependent optical scattering.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52963016627) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52963009586) passed on 059a115. The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-059a115595d4ecd4f67c79c9f98c7a0e0dc51ed4) published at 12:42 UTC on 31 December 2026. After the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52964429199) and canonical channel were verified, draft PR #23 advanced to f345118 with the turbidity lesson, complex acoustic impedance, nodal expressions and outward acoustic power.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52966903940) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52966899212) passed on f345118. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-f345118fc484366b1c8b8d15382dffff2990cfad) published at 13:24 UTC on 31 December 2026. After the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52968359057) and canonical channel were verified, draft PR #23 advanced to 464fc41 with OpenFOAM boundary histories, per-band exposure modulation, Elmer heat reaction histories, axisymmetric startup and native ray interactions.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52972736415) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52972729094) passed on 464fc41. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-464fc412652cb38c874ee9e8a180780a44fe5aab) published at 13:42 UTC on 31 December 2026. The [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52974474974) and canonical channel were verified before draft PR #23 advanced to f1555f4 with terminal optical path ranking and signed detector surface maps.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52975403359) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52975396137) passed on f1555f4, including the Windows installer smoke. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-f1555f40f16aedae717769ea43bafac344858b3f) published at 14:17 UTC on 31 December 2026. The [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52976976394) and canonical channel were verified before draft PR #23 advanced to a0b222b with archived magnetic force, imported Foundation 13 STEP flow and native wall histories.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52980668658) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52980659565) passed on a0b222b, including the Windows installer smoke. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-a0b222bb8dc58ecbab9f27a8ae217bbbba49a5fc) published at 14:45 UTC on 31 December 2026. After the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52982905718) and canonical channel were verified, draft PR #23 advanced to 7b5276d with archived particle tracing, directional heat conductivity, and the laminated spreader tutorial.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52984688435) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52984678727) passed on 7b5276d, including the Windows installer smoke. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-7b5276d8b13851d5db8cf2de3e95d935905de1b8) published at 15:01 UTC on 31 December 2026. After the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52986188587) and canonical channel were verified, draft PR #23 advanced to 1e3d9fa with recoverable material drafts and signed field differences.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52987011964) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52987003318) passed on 1e3d9fa, including the Windows installer smoke. Its [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-1e3d9faeaff23a7df63dc9292947ff4b8656d6e6) published at 15:25 UTC on 31 December 2026. After the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52988268338) and canonical channel were verified, draft PR #23 advanced to ab25c0c with parallel scalar sections, transient heat and species sweeps and bounded animation clips.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52990589349) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52990583509) passed on ab25c0c, including the Windows installer smoke. The [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52991888163) published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-ab25c0c89497200a201f95498c329725ad6e759a) at 16:17 UTC on 31 December 2026. After the canonical channel was verified, draft PR #23 advanced to ae765a6 for principal stress axes, masked scalar volumes, spatial streamlines, material orientation and structural sweeps. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52998442994) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52998431260) passed for ae765a6. The [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52999912077) published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-ae765a67f074944d9933eae73d90c8584847a9f2) at 16:38 UTC on 31 December 2026. After the canonical channel was verified, draft PR #23 advanced to 7c38d41 with acoustic frequency sweeps, fixed-point sweep comparisons and recoverable case assignment drafts. The first Windows installation smoke returned code 2. Retrying the failed job with the same revision passed the full [Windows maintenance smoke](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53001826345/attempts/2). The first attempt did not expose the cause. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53001833276) also passed. The approved [protected publication](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53003261461) published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-7c38d418f6b1d93bb52f581fde8816235b9b545c) at 17:41 UTC on 31 December 2026. The canonical channel matches that exact revision. The next draft candidate includes archived time-varying UV exposure, multiple isosurfaces, paired thermal contact, spatial field distributions, native boundary heat monitors and volume cropping.

[Manager packages for 5af55cb](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53011137811) passed. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53011146120) rejected the crop component and helper because their module names differed only by case. The helper now uses the distinct name volumeCropBounds, and the existing browser client suite passes locally. The signed channel continues to serve 7c38d41 until a replacement passes the protected gate.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53011928373) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53011919636) passed on the corrected candidate a3ca358, including the Windows maintenance smoke. After owner approval, the [protected Preview workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53013315777) published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-a3ca358d0cf801efd2c4e384e3721b47d4c82a95) at 18:24 UTC on 31 December 2026. After canonical channel verification, draft PR #23 advanced to 119f3f6 with the temporal maps, time-varying UV tutorial, native cell distributions and Gmsh boundary layers. The [Manager package and Windows maintenance workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53017196309) passed on 119f3f6.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53017205880) also passed on 119f3f6. The owner-approved [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53018595811) published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-119f3f6dbec74a2c8378439324b143df23498ae0) at 19:08 UTC on 31 December 2026. After canonical channel verification, draft PR #23 advanced to 8eb61f7 with independent section orientations, axisymmetric acoustics, the lined silencer lesson, CAD partition and composed selections. Its [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53022958844) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53022948899) passed, including Windows maintenance. The [protected workflow on main](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53024394600) verified that exact revision.

After owner approval, the protected workflow published [signed Preview 8eb61f7](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-8eb61f75dfe252466853f32921e6b20f72e5c172) at 19:52 UTC on 31 December 2026. Canonical channel verification passed. Draft PR #23 advanced to 3d9514e with Elmer heat schedules, the slotted carrier tutorial, archive-bound selections and OpenFOAM native cell results over saved times. Its [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53028953064) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53028946915) use the exact new revision.

Both workflows passed for 3d9514e, including Windows maintenance. After owner approval, the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53030396717) published [signed Preview 3d9514e](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-3d9514e2eccb3e07e0b11a0a5ec8bbc81eee22f5) at 20:54 UTC on 31 December 2026. Canonical channel verification passed. Draft PR #23 advanced to 65ba4f9 with two independent dissolved species, their hydrogel cassette tutorial, archived comparisons, Cartesian field sampling and native convective and radiative thermal schedules. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53037193784) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53037185379) are using the exact source revision.

Source CI and Manager packages passed for 65ba4f9, including Windows installer maintenance. After owner approval, the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53038641527) published [signed Preview 65ba4f9](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-65ba4f97145509c194be81a73a426c190467eb15) at 21:47 UTC on 31 December 2026. Canonical channel verification passed. Draft PR #23 advanced to aff4e87 with nested editor return, temporal profile overlays, personal optical spectra, plot annotations and prescribed advection for two dissolved species.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53043724801) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53043717471) passed on aff4e87. The owner-approved [protected signing job](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53044838683) published [signed Preview aff4e87](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-aff4e87724850f6efa00d0b25db007df2f7fb117) at 22:23 UTC on 31 December 2026. The canonical channel points to the approved revision.

The material editor can stage a library choice over unsaved material values and restore the previous draft directly in Properties. A rejected assignment leaves the attempted card editable. Chromium exercised restoration of an unsaved conductivity tensor after browsing and after a rejected revision, followed by a successful assignment with one new model revision.

The cyclone trial progressed to a [qualified lesson](#cyclone-flow-and-circulation). Real Windows installation and SSH update, coordinated rollback, GPU acceptance and the remaining capability ledger are still open. Axisymmetric k–ε remains restricted pending convergence evidence.

## Planned pause and P3D-V1 visual handoff

The owner paused P3D on 1 January 2027. The last implementation commit is `b1937f4fb9fb419619b6a3c71aff7f3db41a2493`. It completes and checks stationary linear elasticity on reviewed STEP solids. This checkpoint commit is the recommended starting revision for a separate local P3D-V1 visual branch. Draft PR #23 remains at `aff4e87724850f6efa00d0b25db007df2f7fb117`, whose Source CI, Manager packages and protected Preview publication passed. The signed release and canonical channel were confirmed for that exact revision. The accumulated implementation and pause commits remain local. The pause triggered no CI or Preview job.

The local series adds shared-flow solute transport, fluid-domain volume rendering, structural time tables, stable playback units, the pulse-loaded latch lesson and isolated STEP heat and elasticity workflows. Exact scientific scopes and browser evidence are recorded in the feature entries below. The capability ledger has 364 partially qualified rows and 420 pending rows. Physical Windows and Linux SSH acceptance, coordinated rollback, hardware GPU acceptance and owner visual and scientific acceptance remain open.

### Architecture and invariants for the visual branch

- `tools/dev_manager.py` owns the native Tk Manager, its navigation, the project and tutorial galleries and connection and update surfaces. Preserve the shared catalogue from `tools/tutorial_models.py` and the approved small icon and original large logo. Keep the installer, repair, updates, signing and rollback logic on the established service and package paths.
- Workbench composition lives in `web/src/CadStudio.tsx`, `Dock.tsx` and `Science.tsx`. Start visual work with `studio-tokens.css`, `workbench.css`, `engineering-form.css` and the shared `EngineeringField`, `EngineeringDialog` and `ToolOptions` components. Preserve one editor instance per context, stable panel and tree identities, the current model and run selection, keyboard and focus restoration, dirty drafts and the return path from a child editor. Keep Manager and Workbench visual conventions aligned while retaining their native component frameworks.
- The project revision is server-owned. Keep model preview and commit transactions, Undo/Redo, named selection membership, the exact Study input and solver binding, request idempotency and background job ownership across layout changes. `studio/engineering/contracts.py` and the generated `experiments/p2/contracts.json` and `contracts.d.ts` define the wire boundary. `web/src/resultView.ts` and `web/host.py` persist the viewport state separately from the versioned plot and analysis records. Preserve existing stored definitions and readers when editing the UI. Background completion keeps the user's current archive and focus when follow is inactive.
- `web/src/scene.ts`, `Viewport.tsx` and `render.worker.ts` carry authoritative scene and render identities. VTK.wasm renders through a WebGL2 worker. Preserve binary packet checks, canvas ownership, lifecycle and camera synchronization. Use `PlotControls`, `AnalysisWorkbench`, `FramePlayer`, `ProjectPlot` and `figureExport` to present the same checked fields and transforms across interactive views, named plots and reports. Chromium evidence uses software WebGL2. Real hardware GPU and WebGPU acceptance remain open.
- Preserve sealed archive IDs, field and mesh digests, dataset and frame provenance, physical versus display deformation, original node and cell association, dimensional units, and the distinction between sampled visualizations and quantitative integration. Keep SI in machine exports. Use the existing scientific field catalogue and analysis queries for scalars, vectors, probes, sections, isosurfaces, masked volumes, streamlines and playback. Presentation controls use archived results and retain the ability to return to an earlier dataset without recomputing.
- In the compact viewport the Plot options overlay can cover the Graphics options trigger until it is closed. Improve the clarity of that handoff and the visibility of the dismissal action. The Current CAD button under a historical Result view is easy to read as a status label. The compact Manager gallery still uses independent scrolling in the list and detail panes. Verify these patterns with long labels, keyboard navigation, Windows scaling and actual rendered views. Inspect archived placements and scientific plots alongside the physics editors and first-run screens.

### Resumption point

The owner resumed functional P3D from `0065a443e59608f6fb81f6b625bffc4f3611a341` on 1 January 2027 and deferred the P3D-V1 visual handoff to the next checkpoint. Continue science, Results and engineering workflows in the same worktree. P3E is a separate phase. The protected [renewal check](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53106538196) found the signed `aff4e87` timestamp valid through 7 January at 22:21:59 UTC. The next Preview remains subject to exact-source CI, matching packages and owner approval on protected main.

### Physical contour levels on archived results

Results accepts up to 19 distinct physical values in the field's native units. The values stay fixed across colour limits, frames and plane offsets. Named plots and portable cut settings restore the entered levels. Lines interpolate the displayed triangles independently on each disconnected region, preserve the source mesh and omit levels without a crossing. A bounded overlay prevents partial output when the segment budget is exceeded. The figure caption records the contours drawn and animation metadata carries the requested levels.

Chromium reopened named plots from sealed archives at 825 × 680 and restored 320.25 and 326.75 K on the [planar result](design-review/explicit-contours-planar.png) and 302.25 and 311.75 K on the [three-dimensional STEP cut](design-review/explicit-contours-cut.png). The STEP field satisfies `T = 320 − 500 x` K with `x` in metres. The two cut lines are at 16.5 and 35.5 mm and stop at the opening. The client geometry check also covers exact mesh edges, clipping-independent coordinates and an over-budget overlay. The browser replay submitted no mesh or solve jobs.

### Imported STEP dynamics and reversible Study type

Small-strain Elmer models with one imported STEP solid support unloaded modal, harmonic and time-dependent studies on the existing isolated Tet10 handoff. Study can switch between these types and stationary analysis. It checks the backend, available physics and sweep state, retains the archived runs and restores the authored controls of each type after reopening. The transient load still uses the native Elmer time schedule. Imported multibody dynamics, prestress, buckling and finite deformation remain open.

On the same mesh of a 400 × 20 × 20 mm clamped rod, the two first bending modes were 1.008146 and 1.008154 Hz versus the 1.009625 Hz beam reference. Rayleigh-damped 8 and 22 Hz axial phasors differed from their analytical values by at most 2.41 × 10⁻⁷ relative. The largest error in the four archived transient tip values was 0.018 µm against the integrated wave-impedance reference. The reopened project retains all three solution sources with the same mesh digest. Chromium recorded the [study switch](design-review/step-dynamics-study.png), [saved mode](design-review/step-dynamics-mode.png) and [time frames](design-review/step-dynamics-time.png).

### Review candidate and subsequent local work

Draft [PR #23](https://github.com/kertser/Alpha-Numerical-Studio/pull/23) advanced to `9f368f6dd002e1203bfb327232c7560c07438c83` with the prior local STEP heat and static elasticity qualification, explicit contours, STEP dynamics and Study switching. The [Manager package workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53141542140) passed the Windows maintenance smoke, and all four package entries identify that exact revision. The [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53141549065) passed on the same SHA. The publisher started automatically on protected main and [awaits the owner's approval](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53142995157) in `preview-signing`. The work below follows that candidate locally at `f188b8b4dea5f6ce2533f4400d0b616f52f36e00`.

The owner approved the protected job and [signed Preview 9f368f6](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-9f368f6dd002e1203bfb327232c7560c07438c83) published at 13:20 UTC on 1 January 2027. The canonical timestamp resolves to metadata version `53142995157001`, which lists all four packages under that source revision. The timestamp is valid through 8 January at 13:19:28 UTC. The following planar and STEP electrical block is ready for its own exact-source CI and package review.

The [planar channel](design-review/planar-shared-species-flow.png) transports two neutral species in one stationary laminar Elmer field. The native velocity is 0.002 m/s. At 33 positions, the largest differences from the analytical exponential profiles are 0.001238 and 0.0002581 mol/m³. Refining the linear triangular mesh from a 2 mm to a 1 mm target reduced the first field's maximum error from 0.004762 to 0.001238 mol/m³. Both native concentrations remain separately selectable. Chromium switched to the second archive field at 825 × 680 without solving. Time-dependent coupled flow remains restricted to 3D.

Connected STEP solids also support stationary Elmer electric currents and electrostatics. Two 10 mm square layers of lengths 10 and 20 mm use permittivity ratios or conductivities of 2 and 4. A 1 V drive gives 0.5 V at the shared interface. The maximum native nodal voltage errors were 1.30 × 10⁻¹⁴ V for electrostatics and 4.78 × 10⁻¹⁵ V for conduction on the analytical layer model. Native capacitance was 88.542 fF. The DC potential slopes give the same normal current density of 100 A/m² on both sides. The current check uses the one-sided gradients and material conductivities. Chromium exported the [65-point dielectric profile](design-review/step-electrical-profile.png) from the sealed solution and checked the voltages at compact width.

Stationary Joule heating on one imported STEP solid shares the same pinned electrical and thermal mesh. The 10 mm cube benchmark applies 1 V across opposite 300 K faces, with electrical conductivity 80 S/m and thermal conductivity 1 W/(m·K). The native solution follows the 310 K midplane maximum and the quadratic profile to 2.22 × 10⁻¹² K at the mesh nodes. Transient and multibody Joule heating on imported geometry remain open.

The Linux NV106 check identified the physical Mesa/ANGLE renderer in Chromium. The VTK.wasm worker stopped on `WebGL2 background readback failed` before loading the archived STEP field. Chromium with SwiftShader passed the compact contour and archive replays. Hardware Workbench and WebGPU acceptance remain open, alongside physical Windows–Linux updates and coordinated rollback.

### P3D continuation from c33b642

Draft PR #23 advanced to `4d97f170b3625db66175a8952816acf4924c7974` for the planar shared-flow and imported STEP electrical block. [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53144641143) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53144633235) passed for that exact SHA. The protected [Preview job](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53146048729) verified the candidate and reached owner approval. Keep the candidate pinned during review while developing the next block locally.

After the owner's approval, the protected publisher completed and published [signed Preview 4d97f17](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-4d97f170b3625db66175a8952816acf4924c7974). The canonical timestamp version `53146048729001` expires on 8 January at 14:15:51 UTC. Its snapshot, targets and release manifest link the same revision to all four package identities. The next reviewable block includes the thermal field transfer, the layered Joule and thermoelastic routes, the electrical and support balances, and bonded STEP dynamics described below.

Draft PR #23 advanced to `49ade54c156dbb36abdf35b29e5a1618da7ff3ad` with that block. The [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53150771034) passed Windows install, repair, reinstall and removal. [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53150777163) passed for the same SHA. The automatic [protected Preview run](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53151864594) verified the candidate and awaits the sole owner's approval. The next local block starts with the multiple-contact thermal assembly.

The owner approved that run, which published [signed Preview 49ade54](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-49ade54c156dbb36abdf35b29e5a1618da7ff3ad). The canonical timestamp is `53151864594001` and expires on 8 January at 14:32:22 UTC. The snapshot, targets and manifest match the exact revision and four package identities. The next reviewable block covers stationary and transient thermal assemblies with several contact pairs and stationary and transient conjugate heat transfer on imported STEP solids.

The exact draft PR head `2a79c578fe35011523620507b9c86def204c6692` passed [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53152791345) and [Manager packaging with the Windows maintenance smoke](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53152785580). The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53154160811) verified the revision and awaits its sole reviewer. Local development continues with the PR head pinned.

After owner approval, [signed Preview 2a79c57](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-2a79c578fe35011523620507b9c86def204c6692) was published. The canonical timestamp version `53154160811001` expires on 8 January at 14:56:34 UTC. The snapshot, targets and manifest bind all four package identities to the exact release. The next reviewable block includes the temperature-dependent viscosity workflow and preheater lesson, native support moments and per-project Manager Trash outcomes.

Draft PR #23 advanced to `d07e108b32372dd21f8c596c1eca3d65f7c5535b`. Its exact [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53155470620) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53155459540), including Windows install, repair, reinstall and removal, passed. The [protected Preview run](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53156897723) verified the candidate and awaits its sole reviewer. The revision stays pinned while local implementation continues.

The owner approved [signed Preview d07e108](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-d07e108b32372dd21f8c596c1eca3d65f7c5535b). The canonical timestamp version `53156897723001` expires on 8 January at 15:14:40 UTC. The snapshot, targets and manifest match the exact SHA and four package identities. The next reviewable block covers transient thermoelasticity, native cell and face discovery in Results, and signed conductive heat flow at material interfaces.

Candidate `cdf274fa6fb12512349bd49db0e03d7e81d9b312` passed [Manager packaging and Windows maintenance](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53157515539). [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53157522497) found that the thermoelastic catalogue read the spatial dimension before an empty project had a component. Publication stayed skipped. The component check is now conditional and all three affected guided-model, function and pending-physics scenarios passed locally. The fix is queued as a replacement exact-source candidate.

Draft PR #23 is pinned to the replacement candidate `0af90adca3d551532eb3d1b682055bb7ccb8d536`. Its [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53158535891) and [Manager packages with Windows maintenance](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53158527573) passed. The owner approved its [protected publication](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53159827808). The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-0af90adca3d551532eb3d1b682055bb7ccb8d536) was verified against canonical timestamp `53159827808001` and all four package identities. The timestamp expires on 8 January at 15:42:31 UTC. The next candidate covers stationary and transient closed radiation with the vacuum capsule lesson and heat balances for tensor and tabulated conductivities.

Draft PR #23 advanced to `49d9473222401036b8da2bfa6397bc469823fe39` for that thermal block. [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53160952345) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53160943561) passed, including Windows install, repair, reinstall and removal. The owner approved the [protected signing workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53162265236). The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-49d9473222401036b8da2bfa6397bc469823fe39) matches the canonical timestamp `53162265236001`, which identifies four packages and expires on 8 January at 15:58:58 UTC. The next candidate includes the 3D STEP electrode stack, phase-resolved current and the full electrochemical heat budget.

Draft PR #23 advanced to `0e1a44b0c127f118d80dcbcd4efc49c3601e6f1f`. The [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53162847860) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53162839544) passed. The owner approved the [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53164047439) for the exact head. The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-0e1a44b0c127f118d80dcbcd4efc49c3601e6f1f) matches canonical timestamp `53164047439001` and all four package identities. The timestamp expires on 8 January at 16:21:35 UTC. The next candidate includes the cooled coupon lesson, acoustic transmission, sound damping and planar and spatial acoustic power balances.

Transient Joule heating on one imported STEP solid reuses a mesh built under the stationary study. An insulated 10 mm cube begins at 300 K. A 1 V drive with temperature-dependent conductivity raises the volume mean to 301.574635 K at 2 s. The maximum difference from the analytical feedback balance over the four outputs is 0.000038 K. At the final frame, the archived ohmic density integrates to the reference total power. Disabling Electric Currents preserves the time settings and mesh and yields 300 K in the uncoupled check. Imported stationary small-strain thermoelasticity also uses the same native mesh handoff. In the restrained 20 mm STEP cube, a uniform 10 K increase gives −40 MPa in all three normal stresses and less than 1 µPa shear. The constraints prescribe a uniform 1 µm translation.

[Conductive heat balance](design-review/step-conductive-balance.png) integrates Fourier heat flow on the two sides of a shared boundary using each adjacent tetrahedron's own temperature gradient, conductivity and outward surface measure. In the imported two-layer reference, 1.25 W leaves the hot-side domain and enters the cool-side domain. The exterior sum and interface imbalance agree with zero to within 10⁻⁸ W. An analytical quadratic field on an affine tetrahedron and an affine physical field on a curved tetrahedron independently verify the face gradients. The result filters by domain or shared boundary and exports the original run, temperature and mesh identities. Chromium verified the signed interface values and CSV on the saved study. This calculation covers stationary 3D Elmer conduction with constants, conductivity tensors or temperature tables from the sealed material deck.

The rotated orthotropic block uses the full tensor in the model coordinate system. The recovered rates on all six faces match the analytical projections, including the transverse parts and their signs, within 10⁻⁷ W. For the homogeneous wall with k(T), conductivity is evaluated at the interpolated face temperature at each quadrature point. The two clamps give −0.079985 W and +0.079228 W against ±0.08 W from the integral of k(T) between 290 and 310 K. [Chromium Results](design-review/temperature-law-heat-balance.png) shows the solved material law and exports the signed rates with the archive, mesh and field identities.

Study → Time stepping can [select a stationary temperature archive](design-review/restart-study.png) to initialize a new transient heat-conduction run. The service binds the converged field, source revision and mesh hash, then writes the verified nodal temperatures in native order to an Elmer restart input. The new timeline starts at zero. Its seal records the starting field digest. An incompatible or unavailable source blocks Solve and points back to Initial temperature. The 3D insulated cooling benchmark preserves a 310 K volume mean to 10⁻⁷ K, with a maximum difference of 0.021 K from the analytical transient extrema. The [laminated heat spreader lesson](design-review/restart-cooldown.png) reuses the rotated stationary field and turns the heater off. The volume mean falls from 324.85 K at shutdown to 324.15 K after 40 s. Chromium displays the archived source in Study and Results and replayed the first and last frames at compact width without submitting another solve. [Elmer restart semantics](https://ftp.csc.fi/pub/files/index/org/cc/CSC/software/elmer/doc/ElmerSolverManual.pdf#page=18)

The NV106 diagnosis reproduced the transparent default framebuffer in both headed and headless Chromium. Matching VTK's context attributes with a preserved drawing buffer advanced past startup on that GPU, then lost the context in the archived scene. The production worker retains the pixel check. Manager provides **Open with software graphics** under **Project actions** for a remote project, including while a job is active. An unavailable managed hardware viewport points to that command, which relaunches the same SSH project using the established SwiftShader path.

Results now recovers a separate potential gradient for each material of a stationary conforming 3D tetrahedral electrical solve. The [current balance](design-review/step-current-balance.png) and [electric charge balance](design-review/step-charge-balance.png) integrate each side with its own outward normal. The STEP and native-block layer benchmarks give equal and opposite interface rates of 10 mA and 88.542 fC, respectively. The integrated ohmic power is 10 mW and stored electric energy is 44.271 fJ. The panel filters by domain or shared boundary. Chromium checked both reports at compact width and exported signed side values with the run, revision, artifact, potential and mesh identifiers from the sealed archives. These results cover positive constant isotropic electrical properties.

The stationary electrical balance also covers conforming planar and meridional triangles. It evaluates the normal potential gradient from the triangle that owns each side. The [planar current balance](design-review/planar-current-balance.png) gives equal and opposite interface currents of 1 A/m and a total of 1 W/m for two conducting layers under 1 V. The corresponding dielectric has 8.85419 pC/m of interface displacement flux and 4.42709 pJ/m of stored energy.

The [revolved dielectric balance](design-review/revolved-charge-balance.png) gives about 1.06997 pC on the shared cylinder and 0.535072 pJ of stored energy. On the same annular geometry the conducting materials dissipate 0.120863 W. The exterior charge or current residual is below 0.06% of the reference rate. The axisymmetric cases use the full 2πr measure. Chromium filtered by shared boundary and by domain and exported the original potential and mesh checksums with the appropriate SI units.

Conforming imported STEP solids support stationary and transient Joule heating. In the two-layer 1 V reference, the maximum temperature is 325 K. The current balance finds 0.5 W per material and the native thermal reactions recover 1 W across the clamps. After removing the clamps, two separate conductivity tables drive the insulated transient on the identical mesh. The four saved temperature fields agree with the analytical temperature feedback to within 0.000061 K. The editable [layered ceramic heater lesson](design-review/ceramic-heater-balance.png) uses the stationary case and compares the current balance, native heat reactions and the centreline temperature. Chromium replayed the sealed lesson and displayed the shared-boundary current and both power totals.

Stationary thermoelasticity now accepts connected 3D STEP solids with different materials. The preflight checks the six rigid modes for distributed Cartesian displacement constraints. In a restrained two-layer stack at 310 K, the axial stress is −15 MPa and the interface moves −0.5 µm. The opposing clamps report +1500 N and −1500 N from the Elmer nodal reactions. The independent 16 N mechanical pull gives a −16 N fixed-end reaction. Results shows [support forces](design-review/step-support-reactions.png) for fixed and prescribed Cartesian displacements in stationary 3D small-strain runs. Chromium checked the signed CSV and confirmed that changing the displayed deformation scale to 1500× leaves every exported value and source identifier unchanged. [Elmer nodal loads](https://www.nic.funet.fi/pub/sci/physics/elmer/doc/ElmerSolverManual.pdf#page=58)

Results also computes moments of the native support reactions about a chosen point in the undeformed mesh. Each Cartesian constrained component contributes once, including components shared by several supports. The 16 N axial pull at 2 mm offsets gives support moments of −0.032 and +0.032 N·m at the global origin. On the existing 1500 N restraint archive, Chromium selected (0.015, 0.001, 0.002) m and exported the two clamps' opposite moments of ±4.5 N·m about Y and ∓6.0 N·m about Z. The CSV includes the reference point and the original load and mesh checksums. Changing display deformation to 1500× preserves the exported readings. [Support moments](design-review/step-support-moments.png)

Small-strain thermal expansion runs in time-dependent 3D Elmer studies, including bonded STEP assemblies. Heat Transfer advances before each Bossak mechanical step. The Results archive carries temperature, displacement and native stress at every saved output, with the selected stress component preserved across playback. The insulated two-material stack heats uniformly from 300 to 304 K at 2 K/s. The fixed exterior gives normal stresses from −1 to −4 MPa over four outputs, with normal stress errors below 4 µPa and negligible shear. The native reference uses a quadratic tetrahedral mesh and matched thermoelastic tractions at the interface. [Transient STEP thermal stress](design-review/transient-step-thermoelastic.png)

The heat-first BDF and Bossak sequence also runs in planar small-strain and axisymmetric models. In the single-domain, fixed-support controls, insulated heating from 300 to 303 K at 2 K/s produces −8 MPa in-plane stress for plane stress and −12 MPa normal stress for plane strain and axisymmetry. The latter uses separately named radial, axial and hoop components. Chromium applied a thermal scheme in the planar Study form, then selected the archived out-of-plane and hoop stresses across saved times and exported 65 spatial samples at 1.5 s. Each sample agreed with −12 MPa within 5 Pa. [Plane strain](design-review/thermal-stress-plane-strain.png) · [Axisymmetric hoop stress](design-review/thermal-stress-axisymmetric.png)

Initial temperature can also transfer a sealed stationary field to a different mesh of the same conforming CAD geometry. [Study](design-review/remeshed-start-study.png) identifies the interpolation path when it offers the source. The worker checks the source field and both meshes, evaluates the original finite-element interpolant at the target nodes, and requires full coverage. [Results](design-review/remeshed-start-results.png) records the target mesh and the interpolated field checksum alongside the original source. The coarse-to-fine reference maps a 300–320 K analytical profile to 8669 nodes with a maximum initial error of 3.13 × 10⁻¹² K. All four Elmer outputs met the cooling benchmark's mean and extrema tolerances. Chromium checked the interpolation label and replayed the first and last saved frames. The transfer uses nodal temperature interpolation in the original coordinate frame.

Conforming bonded STEP solids now reuse one Tet10 mesh in unloaded modal, linear harmonic and linear time-dependent studies. The two-material cantilever's [first bending modes](design-review/bonded-step-dynamics.png) are 0.731982 and 0.731995 Hz, within 0.13% of the stepped Euler–Bernoulli reference. The complex tip response agrees with the two-layer axial transfer solution at 8 and 22 Hz to a relative error below 5 × 10⁻⁸. In the pulse case, the material interface reflects part of the wave back to the driven end. The predicted and measured tip displacements agree within 27 nm over four archived frames, including after the reflection arrives. Chromium switched Study back to Frequency Domain, displayed the original mode and 22 Hz frame, then replayed the time archive at compact width. This scope uses bonded, small-strain elastic solids and unloaded mode shapes.

Transient Joule heating now accepts an archived stationary temperature. The imported resistor benchmark changes from standalone conduction at 305 K to temperature-dependent electric heating. Elmer recomputes the electric potential while the heat step starts from the sealed 305 K field. At 2 s the temperature is 306.417172 K. The maximum mean error across the four frames is 0.000034 K. Switching off Electric Currents preserves the archived starting field and produces a constant 305 K. Chromium checked Study and replayed the [warm-start result](design-review/joule-preheat-results.png).

Draft PR #23 is pinned at `da8a676e1bb45ebbcfc514f835e0a57f063ebd2c`. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53165923754) and the [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53165914727) passed for the cooled coupon, layered acoustics and damping block. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53167293284) completed with `kertser`'s approval. The canonical Preview channel reports version `53167293284001`, expiring at `2027-01-08T17:18:31Z`. The release manifest and signed channel metadata verify the exact revision and all four Windows and Linux packages.

The next Preview candidate includes the archived acoustic spectrum, layered revolved acoustics, transient planar solute transport, planar and meridional forced convection and saved histories, the oil preheater startup, electrical and thermal section balances, and stationary radial electrodes with coupled electrochemical heating and phase-resolved current.

Draft PR #23 is pinned at `b6b87991efb055980026f815dd5c7489b7803266` for this block. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53172726734) and the [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53172720122) passed. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53174156866) completed with the approval of `kertser`. The canonical Preview channel reports version `53174156866001`, expiring at `2027-01-08T17:38:08Z`. The manifest and signed channel metadata verify the exact revision and all four packages.

The next candidate includes stationary and BDF2 revolved multispecies transport, archived advective rates and mixed concentrations for both species, and planar and meridional conjugate heat transfer with fluid-scoped fields, port balances and reaction histories.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53175029069) and the [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53175021971) passed for `d4071620f0aec32302f6bc8e08247d756ab08032`. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53176273274) completed with `kertser`'s approval. The canonical Preview channel reports version `53176273274001`, expiring at `2027-01-08T18:37:05Z`. The published manifest and signed channel metadata match the exact revision and all four packages.

The next candidate includes the capillary jacket lesson, archived advected heat, buoyancy in open and sealed sections and spatial cavities, physical heat rates at solver steps, revolved volume distributions and thermal contacts, and planar and axisymmetric transient thermoelasticity.

Candidate `5316b4f494f5a12bb2c4f0ac540187e4fcfdc817` passed the [Windows and Linux Manager package checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53182170981). [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53182178722) found that validation expected a layout key in older ordinary field records. Publication did not start. Field validation once again accepts those records and still checks explicit layouts for derived quantities. The affected scientific archive test passed locally. The replacement includes the qualified structural section dynamics, meridional time statistics, sleeve pulse lesson and Foundation 14 free-surface tank.

Replacement revision `aa063cefbda41b70fb05684053fb16883dcb2e71` passed [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53185226414) and the [Windows and Linux Manager package checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53185219863). The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53186744406) published it after `kertser` approved. The canonical Preview is version `53186744406001`, expiring at `2027-01-08T19:22:10Z`. The signed manifest matches the exact revision and all four package targets.

The next candidate adds native phase cell maps and statistics, the editable tank lesson, equivalent-depth profiles and the atmospheric top boundary with independent liquid and gas face rates.

Revision `3afc487443e709dedc065a3011a993956e21d128` passed [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53187595147) and the [Windows and Linux Manager package checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53187588354). The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53189075013) published it after `kertser` approved. The canonical Preview is version `53189075013001`, expiring at `2027-01-08T19:39:08Z`. The signed manifest matches the exact revision and all four package targets.

The next candidate adds section harmonic response with Rayleigh damping, unloaded modes and in-plane deformation, plus planar prestressed frequencies and linear buckling.

Revision `adf6cb3077752ecfcefed3f5bb78fdfa21890429` passed [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53189656574) and the [Windows and Linux Manager package checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53189650342). The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53190922629) published it after `kertser` approved. The canonical Preview is version `53190922629001`, expiring at `2027-01-08T20:01:29Z`. The signed manifest matches the exact revision and all four package targets.

Revision `8911c857605d8ee179a0b2f8062f18e43c9a578f` adds time-dependent prescribed displacement and body force tables, three-dimensional block tanks, spatial free-surface flow and hexahedral Results. It passed [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53192291163) and the [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53192284138). The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53193579976) completed after `kertser` approved. Canonical Preview version `53193579976001` expires at `2027-01-08T20:17:40Z`. The canonical manifest matches the approved revision and all four package targets.

Revision `fe6ab0af01ed28abc6f1a8ca609c39bb98507cfb` includes parallel free-surface transport on the vented spatial tank and archived hexahedral scalar volume rendering with physical crops. It passed [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53194343451) and the [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53194336175). The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53195842967) completed after `kertser` approved. Canonical Preview version `53195842967001` expires at `2027-01-08T20:37:23Z`. The canonical manifest matches the approved revision and all four package targets.

Draft candidate `2336d6d5849dc981a974e16c9a0020a607cc1e3b` adds conforming 3D OpenFOAM fluid domains with native interface balance, Elmer species conversion and the editable diffusion-cell lesson. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53196869466) and the [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53196861139) use that exact revision. Both passed. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53198339281) completed verification and reached owner approval for the exact draft head.

After approval by `kertser`, the [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53198339281) published [signed Preview 2336d6d](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-2336d6d5849dc981a974e16c9a0020a607cc1e3b). Canonical timestamp `53198339281001` expires at `2027-01-08T21:31:21Z`. The manifest, snapshot and targets match the exact approved revision and all four package identities.

The next reviewable block includes saved native conforming-domain flow histories, layered scalar PDE coefficients and transient diffusive flux histories, independent scalar PDE time tables, native monopole acoustics with complex power and saved spectra, the vented source-cavity lesson, and conversion on fixed meridians and with computed Elmer flow. The local finite-deformation section experiments follow this candidate.

The draft PR is pinned to `2d13fb501cb14ba91f05352ac996ade621d39f05` for that block. [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53203302602) and [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53203296326) run on that exact revision.

Both qualified on that exact head. After approval by `kertser`, the [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53204530867) published [signed Preview 2d13fb5](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-2d13fb501cb14ba91f05352ac996ade621d39f05). Canonical timestamp `53204530867001` expires at `2027-01-08T21:50:01Z`. The signed manifest and target identities match the exact revision and four Windows and Linux packages.

Draft candidate `1f42429b775d230b51accab0623eff67113a9019` includes stationary finite planar and revolved solids, native support reactions and the spatial spherical-drop benchmark. Its [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53205548486) and [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53205539662) passed. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53206947786) completed after `kertser` approved. The [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-1f42429b775d230b51accab0623eff67113a9019) has canonical timestamp `53206947786001` and expires at `2027-01-08T22:16:22Z`. The manifest, snapshot and targets match the exact revision and all four package identities. The next candidate adds the compressible neo-Hookean law and native stationary load continuation.

Draft PR #23 next advanced to `3dc6e1ebbfcd0cc8a2bffdf70c5dfdbef1ee69d6`. Its [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53208492130) passed. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53208498609) passed on the same revision. After `kertser` approved the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53209934476), it published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-3dc6e1ebbfcd0cc8a2bffdf70c5dfdbef1ee69d6). Canonical timestamp `53209934476001` expires at `2027-01-08T22:34:49Z`. The manifest, snapshot and targets match the exact revision and four package identities. The next reviewable block adds the elastomer bushing lesson, paired electrical contact and contact Joule power from archived fields.

Draft PR #23 is pinned to `798e517c7e51398a47f5aed1d112a94a6ddd5b60` for that block. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53210685722) and the [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53210679984) passed at the exact candidate. The [automatic publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53212113058) verified it on protected main and reached owner approval in `preview-signing`. The paired bulk Joule solve and local volume ratio qualification continue locally.

After approval by `kertser`, the protected publisher completed the [signed Preview for 798e517](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-798e517c7e51398a47f5aed1d112a94a6ddd5b60). Canonical timestamp `53212113058001` expires at `2027-01-08T23:04:17Z`. The manifest, snapshot and targets identify the exact revision and four packages. The next reviewable block contains stationary and transient Joule heat through paired thermal joints, archived local volume ratio, scheduled quasistatic electrical drives and native energy histories with the pulsed-resistor lesson.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53214048218) and the [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53214041506) passed on `826af3e670e642c5a257da3b645e6914e247b66c`. After `kertser` approved the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53215315492), it published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-826af3e670e642c5a257da3b645e6914e247b66c). Canonical timestamp `53215315492001` expires at `2027-01-08T23:45:01Z`. The manifest, snapshot and targets identify the exact revision and four packages. The next candidate brings Maxwell relaxation, native support-force histories, thermal restraint, shared-face resultants, axisymmetric harmonic eddy currents and induction heating.

Draft PR #23 qualified `d5e7d47caf050dcbefe291d41e88fd4bdae18262` in [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53218725454) and the [Windows and Linux Manager builds](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53218718993). After `kertser` approved, the [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53220094076) published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-d5e7d47caf050dcbefe291d41e88fd4bdae18262). Canonical timestamp `53220094076001` expires at `2027-01-09T00:03:45Z`. The manifest, snapshot and targets identify that exact revision and the four packages. The next candidate adds the induction sleeve lesson, temperature-dependent induction heating and native J2 plasticity in plane strain and 3D.

The [Windows and Linux Manager builds](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53220673527) passed on `78785187d8ec594aabcac557416cea02546257d2`, with [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53220680361) on the same revision. The checksum-pinned portable Elmer 26.2.1 lacks the J2 plastic routine. The follow-up candidate includes solver-capability preflight and retains the archive reader on either installation.

The draft pins `edddb7c4d6a1ab24a07382e2ce2985a3a64f4244`, with axisymmetric J2 and the implementation check for UMATLib. The [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53221712346) and [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53221719508) passed. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53222720124) verified the exact revision and received owner approval.

After `kertser` approved, the protected workflow published [signed Preview edddb7c](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-edddb7c4d6a1ab24a07382e2ce2985a3a64f4244). Canonical timestamp `53222720124001` expires at `2027-01-09T00:32:21Z`. The manifest, snapshot and targets identify the exact revision and four packages. The next block adds the editable tensile-coupon lesson, native rigid stops in planar, revolved and spatial solids, and the planar two-body frictionless contact route.

Draft PR #23 pinned that block at `3bd84c13f3c7001356fda246c29adf53678bef41`. The [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53223847810) and [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53223854676) passed. After `kertser` approved, the [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53224949143) published the [signed Preview](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-3bd84c13f3c7001356fda246c29adf53678bef41). Canonical timestamp `53224949143001` expires at `2027-01-09T00:47:13Z`. The exact revision and all four packages match the signed channel. The next candidate adds archive-based contact profiles and the tapered shoe lesson.

The [package build](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53225613727) for `e1952f3a57ebde4b74417d137772e9ab8c2b82c2` caught a TypeScript type mismatch in the edge profile retry button. The browser replay had used the preceding built bundle. The button now passes an explicit Boolean to the HTML control. The [protected workflow](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53225663927) skipped the failed candidate before owner review.

The replacement draft head is `43dc49b3d6694345e731ef879e78f3a6de70c71b`. The [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53226070802) and [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53226076769) run on that pinned revision. A fresh Workbench build reopened both tapered-shoe archives and exported the verified profiles.

The replacement passed [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53226076769), the [package set](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53226070802) and the [verify-only publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53226476272). An additional bundled-solver replay found that Elmer 26.2.1 assembles axisymmetric current per radian. The newer system build assembles full-revolution current. The [earlier publication attempt](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53227126712) reached the owner gate. The next candidate supersedes it before signature review to correct the electrical result and includes stationary planar resistive-contact heat transfer.

Draft PR #23 pins the corrected candidate at `cf02bd05ff833880d2914b1abb166099fee82168`. The [Windows and Linux Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53227210836) and the [verify-only publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53227639248) passed. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53227216852) runs on the same head. Meridional contact Joule heat continues locally.

[Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53227216852) passed on `cf02bd0`. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53228338462) verified the signed-candidate inputs and reached owner review. The obsolete waiting run for `43dc49b` was cancelled so it would release the signing slot. The draft retains the exact corrected SHA while local work progresses.

After owner approval, the [protected publication](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53228338462) published [signed Preview cf02bd0](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-cf02bd05ff833880d2914b1abb166099fee82168). The canonical timestamp `53228338462001` expires at `2027-01-09T09:29:46Z`. All four package digests and the signed source match the exact approved revision. The following candidate includes the locally qualified work on contacts, shell and beam mechanics, optics, flow, project reports, tutorials, native MPI supervision and detached graphics. The axisymmetric turbulence trial continues locally.

Draft PR #23 tested `9757424e7c796541734ce0c961df3f76320b3548`. [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53279013733) passed. [Source CI](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53279016139) rejected changed defaults in legacy `.esm` files and local CAD workplanes that failed before numbering their entities. The replacement preserves legacy serialization of zero clearance and inactive default roughness, and uses the owning component and evaluation context to classify workplane geometry. Seven local archive and CAD regression checks passed. The spatial initial-clearance control also passed with the serialization and CAD fixes. The replacement goes through the normal exact-source gate before owner review.

The replacement `a3cfc08839bc396c5c964f60a6a1b434d6da518e` passed [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53279913019) and [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53279918459) on the exact SHA. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53281190275) received owner approval. The canonical channel now serves this source, timestamp serial `53281190275001` and all four matching package digests. The timestamp expires `2027-01-09T10:10:55Z`. The next candidate adds the developed 3D duct workflow and stationary conductivity feedback on resistive contacts.

Draft PR #23 pins that candidate at `b10ca8a33a840172da56eaefd57a3008b619a4b6`. Its exact runs are [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53283328699) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53283320016). Both passed on the pinned SHA. The [protected publisher](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53284374183) completed after owner approval. The [signed Preview b10ca8a](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-b10ca8a33a840172da56eaefd57a3008b619a4b6) has canonical timestamp `53284374183001`, which expires at `2027-01-09T12:11:07Z`. The manifest matches the exact candidate and all four packaged digests. The following candidate includes the flat and cylindrical shell stability studies, pressure acoustics and the ring contact lesson, and stationary temperature-dependent resistive joints in planar, meridional and spatial assemblies.

Draft PR #23 now pins `aeec4100a2a3319b530d2a6683d7dbca131dfa49`. [Source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53295918844) and [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53295912913) passed on that SHA. The automatic [protected publication](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53297039446) verified the four package identities and waits for owner approval. The transient contact feedback and annular acoustic work continue locally.

The owner approved [signed Preview aeec410](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-aeec4100a2a3319b530d2a6683d7dbca131dfa49). The canonical timestamp `53297039446001` expires at `2027-01-09T12:32:19Z`. Its snapshot, targets and manifest identify the exact revision and all four package digests. The following candidate contains the 64-frame transient resistance feedback, forced radial pressure waves in a positive-radius annulus and the annular cavity eigenmodes.

### Completion-oriented checkpoint

The owner requested measured completion against the agreed scope on 2 January. There are 45 unique mandatory outcomes at the baseline. Four are qualified, three have confirmed equivalent architecture, two await qualification, 32 are partial, two are unimplemented and two depend on owner equipment or approval. One of 13 packages is closed. The remaining active-work estimates are 169, 405 and 872 hours. Progress includes transient joint feedback, annular waves and eigenmodes and a bounded resistive termination. These advances satisfy portions of the grouped requirements. The first execution package starts with recoverable CAD attempts and the distinction between a still-running or interrupted build and a missing response. Results and scene contracts support the later WebGPU and native scientific dependencies. The [full frozen plan](../../P3D_COMPLETION_PLAN.md) includes the source mapping, estimates, critical path and physical acceptance protocol.

The next candidate in draft PR #23 is `23f36e05be16a23d046c7511b2a33564b8afdc4c`. Its [Manager packages](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53298523572) passed. The [source checks](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53298528833) passed on the same SHA. The early publisher verification did not open signing. The completed source workflow triggered the [protected signing run](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/53299799550), which the owner approved. [Signed Preview 23f36e0](https://github.com/kertser/Alpha-Numerical-Studio/releases/tag/studio-preview-23f36e05be16a23d046c7511b2a33564b8afdc4c) has canonical timestamp `53299799550001` through `2027-01-09T12:52:12Z`. Its four package records match the exact revision. The following candidate adds qualified transient resistive terminations and the frozen completion plan.

The local handoff archive is `/home/mike/.codex/p3d-checkpoints/c4fe-2027-01-01`. Its project index identifies the preserved scientific replays, including the failed coarse STEP mesh and the successful refined result. The tank and section-response replays preserve the original directory identity and archived solution checksums. The two entries ending in `archive-snapshot` are historical read-only copies. The existing `P3B2-review/` working files were left in place.

## Prioritized completion backlog

New owner feedback updates the applicable entry, its priority and its
acceptance evidence. The [capability ledger](ledger.json) is the feature-level
inventory. Local AI_GUIDELINES remain the owner acceptance specification.

The [completion plan](../../P3D_COMPLETION_PLAN.md) freezes the mandatory outcomes, maps all 74 historical register entries to package owners and records the completion gates. The [2 January capability audit](CAPABILITY_AUDIT_RU.md) separates historical evidence from functional requirements, classifies the checked scenarios by qualification and lists the remaining engineering packages and P3D-V1 handoff conditions.

| Priority | Requirement | Dependencies | Implementation and acceptance |
|---|---|---|---|
| Critical | Persistent execution, Stop, Force terminate and recovery (DS07) | Linux supervisor, attempt and deployment leases, owner authorization in Manager and Workbench | Durable Stop deadline and verified-owner force requests. The disposable mesh replay closes the project, stops its tree including a detached child, preserves an independent job and retries the same revision through Manager. Retry checks the original attempt lock, model revision and resolved settings. Local Linux OpenFOAM Foundation 13 MPI Stop and Retry are qualified. Physical Windows/SSH and durable admission for remaining expensive operations are open. |
| Critical | Permanent deletion and integrity after interruption | Verified project identity and revision, writer and attempt locks, sealed completed results | Interrupted and terminated attempts are eligible terminal states. Active or unknown attempts, incomplete archive records, held or replaced leases, invalid completed evidence and unsafe files block purge. A disposable mixed history qualified the lease and integrity checks before deletion. [Manager](design-review/manager-trash-batch-outcomes.png) shows each project's outcome after a batch and retains blocked entries in Trash. |
| Critical | Preview approval and coordinated update (A02, DS09) | Protected main workflow, exact PR #23 head and package artifacts, owner-only environment approval | The [owner-gated retry](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52924377765/attempts/2) restored the canonical timestamp for d72251f. Physical Windows/SSH, coordinated rollback and deferral acceptance remain open. |
| High | Global Studio Design System (DS01–DS06, DS08–DS12) | Shared Web components, equivalent native Manager controls, Chromium and Windows review | Both Workbenches use the same shell and command groups. The compact dock keeps direct navigation and a persistent selector for other panels. Shared fields and dialogs cover CAD, science and study inputs. Manager shares its filtered catalogue and project selection between Table and Gallery and retains saved previews offline. Finish migration and visual audit of all editor instances, reports and advanced modes. Obtain owner acceptance of real before/after captures. |
| High | Physics, lifecycle, defaults and Multiphysics (A06, A07, A09) | Native routes, model scope and inheritance, reversible edits and consistent SI units | Foundation RANS inlets support independent hydraulic-length, viscosity-ratio and prescribed-value settings. Connected coplanar patches of one inlet share one hydraulic diameter. Elmer heat transfer evaluates tabulated conductivity and heat capacity. Explicit stationary couplings support disable, enable, removal with dependent settings and Undo. Study can isolate a compatible member of an Elmer pair. Recheck compatibility on step changes and improve dependency diagnostics. Finish implicit coupling mappings, interface/default coverage and applicable axisymmetric turbulence. |
| High | Mesh quality (A08, DS06) | Native mesh, geometry and entity identity | Gmsh provides minSICN, sections and corner edge ratios. A saved reference carries the metric, section and camera through local sizing and rebuild. OpenFOAM isolates faces by an inclusive quality range and compares the selected share with a pinned compatible archive. Native 3D wall diagnostics open Local size on the original CAD boundary. Build mesh runs OpenFOAM checkMesh before solving. A completed rebuild opens the pinned range comparison for the same CAD topology. Native face selections use the dedicated inspector. One rectangular 3D block can set independent Y and Z symmetric grading. |
| High | Results, visualization and engineering analysis (A10–A17, DS08) | Sealed data, unit-safe analysis, study output settings and VTK.wasm | Saved results open with dataset and frame controls, searchable fields and probes. Results lists named nodal scalar views with their original archive, camera and display settings. Engineering Analysis saves profiles, fixed-point histories and CFD calculations. Project reports preserve exact analysis versions and render their graphs and maps. Analysis CSV and JSON can travel in an offline HTML report. Extend monitor coverage, multi-layer plots, field associations and additional reportable result types. |
| High | Materials and tutorials | Authoritative property sources, domain and study requirements, editable projects and benchmarks | Shared library compares constants and curves with their conditions and sources. Manager separates 17 verification benchmarks from 58 engineering tutorials, including the square turbulent duct, the graded electrode, the sampling duct, plastically loaded tensile coupon, induction-heated flanged sleeve, pulse-heated annular resistor, diffusion-cell conversion lesson, cyclone, conjugate finned plate, cylindrical LED condenser, staggered-pin coolant insert, optical turbidity monitor, laminated heat spreader, clamped cold rail joint, tapered lined silencer, slotted thermal calibration carrier, two-tracer hydrogel cassette, layered ceramic heater and sudden water release. Complete legacy optical and engineering catalogue reconciliation, scoped constitutive requirements and a verified lesson for each physics. |
| High | Remaining scientific parity and owner acceptance | Outstanding capability ledger entries and physical Windows → SSH/Linux and GPU equipment | Implement the outstanding native paths. Verify new numerical routes against analytical or established benchmarks. Review T01–T52/A01–A17, DS01–DS12 and paired packages. Keep PR #23 open and draft for the owner. |

Later evidence in the same archive covers power and species coupling,
particle releases, electrochemistry, acoustics, planar elasticity and plates.

The archive also includes magnetics, circuits, flow, optics, moving
electrodes, planar electrical fields and Joule heating.

### Trash batch outcomes

Manager reports confirmed deletion, a host refusal and an unconfirmed workstation outcome separately. The outcome panel stays visible after the catalogue refresh. The native Tk replay used an isolated workstation catalogue with three disposable projects. It verified that the eligible project disappeared, the interrupted project with an incomplete archive stayed in Trash with recovery guidance, and a simulated lost workstation reply stayed explicitly unconfirmed. The disposable job-supervision regression verifies that a mixed completed, interrupted, failed and terminated history with a held attempt lease returns the specific refusal, that damaged completed evidence blocks deletion, and that a valid archive can be deleted after the lease is released. [Manager outcome panel](design-review/manager-trash-batch-outcomes.png)

### GUI audit coverage

| Area | Runtime evidence | Acceptance still needed |
|---|---|---|
| Manager, projects, Jobs, connections, solvers, updates, settings and tutorials | Linux Tk review, isolated job recovery and Trash details, catalogue refresh, Table and Gallery with real saved CAD thumbnails. Gallery selection and filtering were checked online, and saved views and preferred layout survived an offline restart. [Gallery](design-review/manager-project-gallery.png) · [Offline gallery](design-review/manager-project-gallery-offline.png) | Physical Windows and SSH/Linux and complete tutorial coverage |
| Model Wizard, model tree, CAD, materials, physics and boundaries | Chromium project and form review. Physics picker, scope and material reassignments, inlet overrides, and actual authoring at narrow and regular widths. [Workbench replay](completion-review/) | Advanced forms, contextual quantitative defaults, native scope transitions and docking across the full set of editors |
| Mesh, Study and monitors | Chromium mesh controls, native checkMesh diagnostics, cell quality histogram and native face range comparison, committed output schedule and real jobs. [Mesh inspector](completion-review/mesh.png) · [Native face comparison](design-review/native-face-comparison.png) · [Native wall size](design-review/native-wall-sizing.png) · [Pre-solve check](design-review/native-mesh-preflight.png) | Configurable monitor profiles and native face selection in the main viewport |
| Results, reports, export, and Help | Archived profiles and quantities, saved A/B analysis, deformation, contextual Help and export with provenance. A saved beam at 1024×640 exercises the new project header, provenance above the canvas and anchored plot settings. The compact dock and field search were exercised at 790×640. [Before](design-review/workbench-before.png) · [After](design-review/workbench-after.png) · [Plot options](design-review/workbench-plot-options.png) | Remaining result objects, scientific graphics inventory, physical GPU and owner visual acceptance |

#### Return from Workbench editors

Study keeps its selected step when leaving solver settings or cancelling an input opened by Preflight. When one input has several diagnostics, each Fix names and focuses its field. Cancelling restores the invoking button. Local size opened from a mesh cell returns to the original histogram range, mesh section and cell action. Back to plot from an input restores the same archive, field, time, cut and camera. Mesh and geometry selections are tied to the original revision and build. Chromium used the archived radiation cycle at 1366 × 768 and 825 × 680. It restored a 60 s cut, the four isolated elements of a 32-cell section and the two radiation diagnostics without writing a model revision or starting a job. [Study](design-review/return-study.png) · [Preflight](design-review/return-preflight.png) · [Mesh](design-review/return-mesh.png) · [Results](design-review/return-result.png)

### Completion workstream replay

- A12–A13. A fixed-point species history reused ten archived samples between
  0.05 and 0.5 s. It reproduces exponential decay and the time integral to
  within 1%. The archived harmonic bar supplies the 1 Hz and 1 kHz response.
  Chromium saved and exported both queries and opened the selected 3D frame.
  [Time history](design-review/point-history.png) · [Frequency response](design-review/frequency-response.png)
- A06. Native Elmer reproduced transient heating with tabulated heat capacity
  within 0.04 K and reached 310 K at 5 s. Preflight identified an initial
  temperature above the table range. A split 3D inlet returned 4A/P using the
  connected rim. Two independent inlet conditions did not reuse that rim.
  [Native heat-capacity result](design-review/heat-capacity.png)
- DS04. Material Library displayed Aluminum and Copper constants with common
  unit columns and reference conditions. Manager showed the illustrated decay
  lesson and created two distinct project copies. [Materials](design-review/material-constants.png) ·
  [Tutorial](design-review/tutorial-species-decay.png)
- A08. Elements and Quality share one mesh view and section plane. Quality
  uses native Gmsh minSICN, count or share, a logarithmic scale, percentiles
  and range isolation. The 2,648-cell bar retained the same 129 intersected
  cells when switching between Elements and Quality. [Mesh inspector](completion-review/mesh.png)
- A08. The archived planar channel has 7,780 shared faces and both face metrics
  are within numerical roundoff of zero. The archived tetrahedral solution has
  4,309 internal faces, with maximum non-orthogonality 63.305° and maximum
  skewness 0.71655. The inspector labels these as interior statistics next to
  the archived checker summary. [Internal face quality](design-review/openfoam-internal-faces.png) ·
  [OpenFOAM Foundation definitions](https://cpp.openfoam.org/v13/primitiveMeshCheck_8C_source.html)
- A12. The archived 40 mm bar displaced 0.400 µm at 1× and 4 mm in Auto.
  The verified von Mises field hash was identical at 0×, 1× and Auto.
  Saved deformation reopened from project plot history. Chromium exercised
  1366×768 at 100% and a 1280×720 logical viewport at
  150% with software WebGL2. [Deformed surface](completion-review/deformation.png)
- A06/A09. The picker authored RNG k–ε before geometry in one undoable
  operation. A separate stationary planar Foundation 14 k–ω SST run
  finished on 4,000 cells from the Physics setting. The nominal inlet
  intensity was 5%. [Add Physics](completion-review/rans-picker.png) ·
  [SST result](completion-review/sst.png)
- A09. Foundation 14 k–ω SST converged on the 4,000-cell reference channel
  with an inlet viscosity ratio of 20. The resolved molecular kinematic viscosity was
  1.003807 × 10⁻⁶ m²/s and the initial turbulent viscosity was
  2.007614 × 10⁻⁵ m²/s. This method uses the fluid's viscosity and inlet
  speed. Pressure inlets require an explicit operating speed.
  [Inlet editor](design-review/inlet-viscosity-ratio.png) ·
  [Resolved inlet values](design-review/inlet-viscosity-resolved.png)
- A07. A standalone Solid Mechanics interface can be disabled, re-enabled or
  removed with a preview of its affected settings. The replay removed the
  clamp after an unrelated parameter edit and restored the exact IDs with
  Undo after reopening. Redo preserved the independent stationary step.
  Chromium used Delete and confirmed the listed effects. [Physics removal](completion-review/lifecycle.png)
- A07/DS03. Removing Electric Currents from the saved Joule Heating pair
  removes its settings and the dependent coupling. The stationary step and
  Heat Transfer remain available. Undo restores the original IDs and revision
  hash. Disabling the interface or coupling blocks solve until it is enabled
  or the model is changed. [Coupled physics removal](design-review/multiphysics-removal.png)
- A08. The sealed 4,000-cell OpenFOAM SST mesh has an in-plane edge ratio of
  7.3153–8.7784 and a median of 8.0140. The cell area range is
  1.82265–2.18719 × 10⁻⁶ m². Browser inspection located cell 3809 from the
  original archive. [OpenFOAM mesh quality](design-review/openfoam-mesh-quality.png)
- A08/DS06. Foundation 14 checkMesh reported 0° mean and maximum
  non-orthogonality and maximum skewness of 1.66534 × 10⁻¹³ on the
  4,000-cell rectangular channel. The histogram accounted for all native
  cells. Chromium reopened this report after a model revision change.
  [Native checker and distribution](design-review/openfoam-checkmesh.png)
- A10/DS08. Results opened the archived bar when entering the Results tree,
  searched for displacement, plotted the X component and navigated to the
  coordinate probe and archive export. No solver request was made.
  [Results before](design-review/results-before.png) · [Results after](design-review/results-after.png)
- A10/A13/DS08. The same archived bar at two load levels yielded
  0.200 and 0.400 µm in the centre, with 9 of 13 sample positions in common.
  Results, captions and exports bind the exact run, frame, mesh and field.
  Chromium compared, saved, reopened, exported and removed the analysis
  without submitting a job. [Study output settings](design-review/study-output.png) show the current schedule beside archived jobs.
  [Engineering Analysis](design-review/results-analysis.png)
- DS01/DS10. The Linux Tk replay retained the selected project through loss of
  connection and process restart. It showed the timestamped status in read-only
  mode and enabled project actions after reconnecting.
  [Earlier Projects screen](ux-review/manager-projects.png) ·
  [Projects online](design-review/manager-projects-online.png) ·
  [Projects offline](design-review/manager-projects-offline.png)
- DS01/DS10. A final CAD build saved a revision-tagged preview without a
  model edit. Manager displayed the source image as a row thumbnail and
  selected preview after an offline restart. [Project thumbnails](design-review/manager-project-thumbnails.png)
- DS07. Manager retried a disposable interrupted mesh from Jobs → History.
  The current revision finished under a new job ID, with the original attempt
  retained as Interrupted. The supervisor replay also refused retry while
  the original attempt lock was held, replayed the same receipt and preserved
  an unrelated worker. [Retry in Jobs](design-review/job-retry.png)
- A12/A13. Grouped scalar expressions use the final archived OpenFOAM cell
  arrays and original geometry. The 4,000-cell SST result gave a
  measure-weighted mean speed of 4.015215 m/s and mean static plus dynamic
  pressure of 11,166.61 Pa using the run's pressure reference. The
  original rectangular mesh measure was 0.008 m² per unit depth. The
  imported tetrahedral archive also reopened and evaluated against its
  original 3.5e−6 m³ measure. Chromium exported the group with provenance
  and displayed the invalid sum of pressure and speed.
  [Cell calculation](completion-review/cell-calculations.png)
- A10/A13. The archived 4,000-cell SST channel yielded 8,137.743 Pa weighted
  mean dynamic pressure, 11,184.335 Pa mean incompressible total pressure
  at the archived pressure reference, and 0.0910798 Pa·s turbulent dynamic
  viscosity. Independent array evaluation verified the weighted spread and
  inverse weighted CDF quantiles. Chromium opened a new orthographic XY plot
  and exported a derived report with the original run and cell hash.
  [Native cell statistics](design-review/cell-statistics.png)
- A02. The isolated signed update replay exercised staged download
  progress, deferral, recovery of a lost activation response and rollback.
  Local streamed transport reported the bytes consumed by the installer.
  Physical Windows and SSH transfer reporting still require acceptance.
  [Separate draft Preview publisher repair](https://github.com/kertser/Alpha-Numerical-Studio/pull/29)

These changes cover bounded workflows. The next Results implementation
step is a unified quantity catalog and reusable evaluation groups across
archived associations and cases. Study output profiles and monitors,
native cell visualization, coordinate probes, comparisons, persistence
of named report definitions, WebGPU and remaining scientific formulations
are open. The ledger retains the remaining workflow and adapter limits.


### Owner UX amendment

Studio Manager opens on Projects, remembers the last available workstation and
reopens recent projects directly. Connections, Solvers, Updates and Settings
have separate native pages. Linux Manager replay passed with the real project
host and Chromium. [Rendered review](ux-review/) includes Projects,
Connections and Solvers. Cached thumbnails, offline project inventory,
physical Windows review and packages remain open.

The Workbench increment adds searchable Physics and Multiphysics dialogs,
contextual feature menus, and a single undoable revision for supported pairs.
Engineering and Ray Optics use the same Material Library. Nine NIST grade
records contribute 16 temperature fits, separate from the existing optical
datasets and aliases. The library compares published temperature and index
curves and exports their samples. NIST fits and external optical datasets
remain reference data. Built-in optical indices can be selected and applied.

The viewport draws batched, non-pickable symbols for supported saved 3D face
assignments. Outward planar normals and evaluated values distinguish inward
pressure, normal inflow and inward heat flux from Cartesian traction.
Occluded symbols have an explicit visibility option. Reviewed scope is
required. Live draft previews, curved normal vectors, local frames,
time-varying and volumetric symbols remain open.

Built the frontend, ran 51 web tests and the targeted inventory and history
checks. Linux browser review covered material search, assignment, comparison
and CSV, physics pair undo/redo, structural resultant and overlay toggles,
flow and thermal glyphs, mesh inspection, and reopening the thermal result.
The N-BK7 reference slab completed through the unified library. Review
packages use the existing native Manager installer workflow.

Remaining priorities include complete grade and source reconciliation,
per-assignment constitutive requirements, full symbol coverage and Manager
thumbnails. The original parametric studies, remeshing, solver, CAD,
multiphysics, particles, dose, Results and reporting gaps remain in the
ledger.

### Prescribed normal mesh velocity

Planar time-dependent species models can add Prescribed Normal Mesh
Velocity to use the legacy quasi-static moving mesh solver. Supports signed
constant speeds, dissolution driven by inward molar flux times molar
volume, and the opposite of the mean dissolution speed on another edge.
The average is tied to one dissolution selection. No general operator editor,
automatic remeshing or wavy-anode qualification yet.

The flat limit of tests/test_deforming.py gave recession 0, 1.42 and 2.84 µm
at 0, 10 and 20 seconds. The 50 µm layer retained its thickness and linear
concentration profile after reopening and reading frames out of order.
[Chromium result](diffusion-layer.png). Electrical and open-flow checkpoint
regression passed 25 cases. Schema, inventory and Web checks passed.

```sh
python -m pytest -qs experiments/p3d/test_motion.py::test_diffusion_layer
node web/qualify-authoring.mjs "$(mktemp -d)/case" diffusion-layer
```

### Persistent model history

Edit > Undo / Redo and Ctrl Z / Ctrl Shift Z traverse model changes through
the typed model-history command. Each step appends a revision. Reopening
preserves the redo chain and a new edit branches without erasing old
revisions. Existing undo clients retain the single compensation operation.
This covers the CAD scientific workbench. Layout and plot histories remain
independent.

The diffusion-layer browser run undid both moving edges and restored both
before meshing and solving at revision 17. The service regression checked
reopening, stale requests, retries, branching and identity. The layer and
species regression passed 11 cases, Web 50, contracts and inventory 5.

```sh
python -m pytest -q experiments/p3d/test_history.py
node web/qualify-authoring.mjs "$(mktemp -d)/case" diffusion-layer
```

### Transport-limited levelling

The extended 963fb45 benchmark and the supervised planar solve both passed
the original 1% slope and 0.2% layer-gap tolerances. The sinusoidal anode
has wavelength 200 µm, amplitude 1 µm, mean gap 50 µm, and 8 Heun output
intervals. The two meshes differ. These are independently measured results.

| Run | Recession (µm) | Gap variation (nm) | Log amplitude slope (1/m) |
| --- | ---: | ---: | ---: |
| Extended, 40 × 24 mapped | 16.0028753 | 2.39250 | −34265.0546 |
| Studio, 3 µm quadratic triangles | 16.0028756 | 2.39604 | −34253.5619 |
| Linear theory | | | −34253.7715 |

Convert to Solid now uses the middle of the CAD tolerance band for the
splitting plane. The lower bound displaced planar mesh nodes by 0.1 µm
and failed the VTU coordinate check. No field tolerance changed. The shorter
[browser run](levelling.png) constructed the spline and polygon, converted
them to a solid, edited motion, solved and selected initial and final fields.
The model/history/handoff suite passed 16 tests.

```sh
(cd /tmp/p3d-ref && python -m pytest -qs tests/test_deforming.py::test_transport_limited_levelling_with_prescribed_mesh_velocity)
python -m pytest -qs experiments/p3d/test_motion.py::test_wavy_species experiments/p3b1/test_palette.py::test_profile_conversion
node web/qualify-authoring.mjs "$(mktemp -d)/case" levelling
```

### Gmsh edge distributions

Mesh > Distribution supports explicit and named planar boundaries or 3D
edges. Each selected edge receives a whole count and geometric ratio.
Reversing direction reversed the measured spacing on a 40 mm edge,
from 2.76040 to 5.52079 mm over ten elements. Checked invalid dimensions,
counts, overlap, deletion, undo and mesh invalidation in both dimensions.
The [planar capacitor](graded-plates.png) with 20 graded elements on each
long edge retained 8.854188e-12 F/m. Gmsh checks actual counts on extraction.
Arithmetic and symmetric Gmsh grading remain open.

```sh
python -m pytest -q experiments/p3d/test_distribution.py experiments/p3b2/test_science.py::test_independent_mesh
node web/qualify-authoring.mjs "$(mktemp -d)/case" graded-plates
```

### Mapped quadrilaterals

Mesh > Mapped and Distribution now reproduce extended's 40 × 24 grid on the
wavy layer. Recession 16.0028753 µm, gap variation 2.39250 nm and log slope
−34265.0546 per metre agree with the original at the reported precision.
[Rendered moving concentration](mapped-layer.png) uses all nine samples
per native element. The quality test checks histogram population and
constant cell values on all eight display triangles, rejects mismatched
opposite counts and switches back to a triangular mesh.

One four-sided domain only. Additional mapped electrical tests passed
for the annular capacitor and conductor and both planar and radial heaters.
The radial temperature error was 1.026e-6 K or less. No mixed-mesh claim.

```sh
python -m pytest -qs experiments/p3d/test_distribution.py 'experiments/p3d/test_motion.py::test_wavy_species[True]'
python -m pytest -qs experiments/p3d/test_electrical.py -k True
node web/qualify-authoring.mjs "$(mktemp -d)/case" mapped-layer
```

### Charge, current density and Electric Infinity

One stationary domain. On a 40 mm grounded planar slab, the maximum error
in the linear or quadratic potential was below 9e-14 V for [fixed voltage](fixed-voltage.png),
[surface charge](surface-charge.png), [space charge](space-charge.png) and
[inward current](inward-current.png). The [isolated sphere](isolated-sphere.png)
of radius 0.1 m in vacuum gave 11.127192 pF, compared with 11.126501 pF
analytically. Maximum error in the 1/r field was 0.001039 V. Electric
Infinity is restricted to a closed 3D outer sphere centered at the origin.
The 40 mm trial mesh failed the quality gate. The passing case used 25 mm.
Five source, two scope/acoustic, five mapped regression, five inventory
and contract, and 50 Web tests passed. Browser runs used software rendering.

```sh
python -m pytest -qs experiments/p3d/test_electrical.py experiments/p3d/test_sphere.py
for case in isolated-sphere surface-charge space-charge fixed-voltage inward-current; do
  node web/qualify-authoring.mjs "$(mktemp -d)/case" "$case"
done
```

### Moving electropolishing profile

Ported extended 768664d electrolyte records, example, electrode solvers,
domain masks and profile measurements. The solid stack, terminal effect
and heating have core controls only. The workbench supports one planar
electrolyte with mapped quads and a single graph-like moving edge.
Detrended roughness is a profile diagnostic, without ISO certification.
Reopened supervised Elmer case at 0, 60, 120 and 180 s held 2000 A/m².
Ra fell from 3.18258 to 2.10589 µm, Rz from 10 to 6.61883 µm and
peak/mean from 1.16432 to 1.10678. Initial analytical Ra is 10/π µm.
[Chromium capture](polishing.png). Build, 50 web and 5 contract/inventory tests passed.

```sh
python -m pytest -qs tests/test_solid_electrode.py tests/test_phase2_meshing_and_kpis.py experiments/p3d/test_motion.py::test_electropolishing
node web/qualify-authoring.mjs "$(mktemp -d)/case" polishing
```

### Solid electrode stack

Stationary planar two-domain Current Distribution supports an electrode,
a shared kinetic interface and exterior solid potential, ground or inward
current density. The phase potentials retain global node numbers, with
domain-specific extrema, probe checks and display triangles. The solver
uses coupling tolerance 1e-9. [Chromium capture](stack.png) covers the
linear voltage case through both plots. Other terminal controls are API only.

Reopened Elmer series currents in A/m (analytical → measured) at 0.5 V

- Linear 1.9726753251 → 1.9726753250
- Butler–Volmer 2.8989181353 → 2.8989181305
- With 0.0005 Ω m² film 2.1564299271 → 2.1564299263

The side-fed thin strip has peak error 0.006802 V at 1 V drive against
the historical cosh solution (limit 0.025 V). Ground and imposed 100 A/m²
passed. Wrong-side and nonshared assignments are covered. Five inventory
and contract tests, 51 web tests and 35 legacy, motion, electrode and ion
regressions passed.

```sh
python -m pytest -qs experiments/p3d/test_stack.py
node web/qualify-authoring.mjs "$(mktemp -d)/case" stack
```

### Concentric solid electrode and electrolyte

[Current Distribution](design-review/revolved-solid-electrode.png) solves separate electrode and electrolyte potentials in a stationary meridional stack. The original internal edge represents a cylindrical interface. ModelPDE uses radius-weighted conductivity, Robin terms and imposed normal current. Published current density uses the physical conductivity and the integrated interface current is reported in amperes.

At 250 mV, the concentric layers with radii 10, 20 and 40 mm carry 93.38665 mA for a linear interface and 105.02886 mA for Butler–Volmer kinetics. Both match an independent logarithmic series-resistance model within 0.1%. Prescribing inward current on the inner terminal recovers 250.00022 mV and the same linear current. Chromium selected the historical Butler–Volmer dataset, checked current over the full revolution, and exported the solid potential profile. The profile retains gaps outside the solid. This qualification covers the unheated stationary stack.

[Electrochemical Heating](design-review/revolved-stack-heating.png) also couples the concentric phases to stationary heat transfer. It includes 12.169223 mW of solid Joule heat, 6.084612 mW of electrolyte Joule heat and 8.003379 mW of irreversible activation heat. With both terminals at 300 K, the maximum reaches 300.944889 K. The largest nodal temperature difference from the logarithmic radial heat solution is 0.000011 K. The native full-revolution terminal reactions recover the 26.257215 mW generated by the stack.

The solid StatCurrent solve uses scalar assembly to give the same radial measure to the bulk and normal-current terms. In the installed build, the vector assembly trial gave different full-turn factors and an inconsistent current. Chromium reopened the converged temperature field and heat report and exported the 65-point temperature profile. [Elmer static current assembly](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/StatCurrentSolve.F90)

[Current density on each phase](design-review/revolved-electrode-current-flux.png) uses the archived Elmer projection on that phase's own elements. The boundary integral projects the vector on the outward normal of the selected phase. On the concentric Butler–Volmer interface the two projected rates are +105.0067 and −105.0080 mA against 105.0289 mA from the kinetic law. The planar control gives opposite rates of 1.9726753 A/m. Chromium opened the archived solid-current field, selected the shared radius and exported the full-revolution rate with the original field identity at 825 px.

### Electrolyte heating across a conducting interface

Two-domain stationary stack with 1.5 V, Butler–Volmer interface and 293.15 K
at both ends. Explicitly choose electrolyte heating only and set the Current
Distribution nonlinear relative tolerance to 1e-11. Default 1e-7 failed to
converge in 60 outer passes. A trial at 120 diverged and was discarded.
With the tighter inner tolerance Elmer converged in 23 outer iterations.
Measured 35.263420318 A/m against 35.263420311 analytical. Peak 295.794528906 K
against 295.794528905 K at mesh nodes. Relative temperature rise error
4.26e-10 or less. No metal losses, internal activation heat, film or current
drive in this coupled route. The heat source is confined to the electrolyte.
[Chromium capture](heated-stack.png) includes the derived heating field.

```sh
python -m pytest -qs experiments/p3d/test_stack.py::test_stack_heating tests/test_solid_electrode.py experiments/p3d/test_ech.py
node web/qualify-authoring.mjs "$(mktemp -d)/case" heated-stack
```

### Stationary coupling controls

Study > Configure solver > Stationary coupling uses configure-coupling.
Outer iteration cap, relative tolerance and relaxation are independent of
the per-interface settings. Available on stationary Elmer multiphysics
couplings and solid electrodes. Turbulence, transient and coupled species
retain their specialized policies. The minimum cap for solid electrodes
is 60. Changing relaxation can destabilize a nonlinear solve. At 1.5 V the
heated stack diverged with 0.9, while 1 converged. Use 80, 1e-9 and 1
with the tighter 1e-11 inner tolerance above. The linear 0.5 V stack also
converged using 90, 1e-10 and 0.8. History covers undo and redo across
reopen. Build, 51 Web and 9 inventory, contract, history and solver tests passed.
Chromium solved the heated stack at revision 20 and displayed electrolyte
heating. Five native controls passed including both stacks, constrained
thermal expansion, convection and buoyancy.

```sh
python -m pytest -qs experiments/p3d/test_history.py experiments/p3b2/test_solver_controls.py experiments/p3d/test_stack.py
node web/qualify-authoring.mjs "$(mktemp -d)/case" heated-stack
```

### Completion matrix

States apply to the named workflow. The source ledger also indexes discovery
files, tests and registry entries. A row count is not a workflow count.

| Workflow | Executable coverage | Remaining scope |
| --- | --- | --- |
| Heat | Native stationary and transient conduction, prescribed advection, radiative balance, temperature-dependent conductivity, oriented orthotropic solid conduction and paired stationary thermal contact | General contact geometry, spatially varying material orientation and other temperature-dependent properties |
| Structures | Native elasticity, plane stress/strain, plates, finite deformation, modes, buckling, harmonic and transient controls | General shell/beam, contact and constitutive coverage |
| Electrostatics and currents | Native planar, radial and qualified 3D routes with charges, terminals and selected derived quantities | Broader terminal, interface and integration workflows |
| Magnetics and circuits | Native planar and bounded axisymmetric fields, harmonic loss and series circuits | General networks and field-circuit scope |
| Electrochemistry | Native kinetic, resistive-film, current-controlled and moving planar electrodes, two-domain stationary stacks and heating | Wider geometry and coupling scope |
| Fluid flow | Elmer flow, planar Foundation 13/14, and single-domain tetrahedral CAD laminar flow on both Foundation versions. Foundation 14 supports 3D RANS. RNG and realizable k–ε passed native wall-function channel checks on Foundation 14 | Multidomain interfaces, multiphase and additional turbulence models |
| Species and PDE | Native diffusion, advection, reactions and scalar PDE, including separately prescribed transport velocities for two independent species in one Cartesian domain | Computed flow for multiple species, coupled chemistry, migration and coupled expressions |
| Acoustics | Native frequency-domain pressure and selected exterior pressure evaluation | Wider formulations and complete analysis workflows |
| Particles | Passive and linear-drag trajectories, delayed inlet, line and box releases, viewport path inspection, RTD and CSV export. The imported Foundation 14 duct verified outlet detection and residence time | Additional force laws and broader wall interaction |
| Optics | Native source, spectral, detector, ray and surface models, including single-domain imported CAD | General optical media, optimization and complete analysis |
| Exposure | Static exposure and the native CFD, passive trajectory and spectral dose chain on matching STEP geometry. Up to four archived optical fields on a common mesh can vary over the flow clock. | Simultaneous multi-study authoring, moving optical geometry and wider exposure analysis |
| Multiphysics | Qualified Joule heating, thermal expansion, nonisothermal flow, flow-to-species and electrochemical routes | General sequencing, multi-interface authoring and remaining couplings |
| Sweeps | Paired and Cartesian plans, per-case remeshing, graphical case reassignment, archived results and supervised queue | Parameter-response comparison and wider sweep admission |
| Materials | Shared browser, property references, curve comparison, pre-physics assignment and graphical domain picking | Complete catalogue and dataset reconciliation, constitutive requirements by domain |
| Workspace | Guided setup using shared physics and study admission. Shared Solve eligibility, targeted assignment issues, saved solver drafts and historical plot restoration | Full T01–T52 acceptance and physical Windows/GPU review |
| Deployment | Versioned slots, owner-gated signed Preview publication and discovery, verified staging, recoverable pair activation and rollback | Physical Windows-to-Linux acceptance and coordinated rollback on owner equipment |

Foundation 14 was checked against the installed Foundation tutorial and
module layout. The 4,000-cell stationary channel converged in 104 iterations,
with a reconstructed outlet peak of 0.00149254 m/s versus 0.0015 m/s analytic.
The k–ε channel measured skin friction 0.00473 from both pressure drop and
wall shear. The transient channel reopened at 1, 2 and 3 s after 15 time
steps, with centreline speeds of 0.001234, 0.001347 and 0.001408 m/s.
The Workbench transient solver settings passed separately with custom linear
tolerance, iteration limits, pressure corrections and non-orthogonal corrections.
The imported 35 mm STEP duct ran on two MPI ranks with 2,415 tetrahedra,
and all three reconstructed transient frames reopened in the Workbench.
The imported 80 mm STEP duct passed Foundation 14 `checkMesh` with 9,281
tetrahedra. The archived cell velocity passed the developed laminar-flow
check, and the Workbench reopened both the surface and a transverse section.
Its passive centreline release reached the outlet in the expected residence
time range. For RNG and realizable k–ε, respectively, pressure-drop skin
friction was 0.00459 and 0.00455, and native wall shear gave 0.00458 and 0.00453.
The imported duct's native face flux was 7.7373 × 10⁻⁸ m³/s and its mean
pressure drop was 0.030859 Pa. The boundary flow table reopened with both
measurements. The Foundation 13 and 14 planar channels both matched their
prescribed flow per unit depth and closed their flux balance.
The [Foundation duct](step-duct.png) and [particle inspection](particle-exposure.png)
were opened in Chromium. Six native CFD trajectories crossed an unattenuated
two-line beam at 254 and 280 nm. Each accumulated exposure agreed with 1,000 W/m²
times the measured residence time within the benchmark tolerance. Results stores
both input run identities, optical coverage, band-resolved exposure and optical
batch uncertainty. The imported STEP duct was evaluated on independently
prepared flow and optical tetrahedra in two project revisions.
The sealed dose result also stores cumulative per-band histories at the
original tracking times. Chromium opened the archived 254 nm trace for an
individual particle and displayed its 83 samples in the chart and table.
The Elmer plug-flow benchmark also verified delayed line and volume
releases in two pulses. Each outlet time agreed with distance divided by
the independently solved flow speed.
These checks ran on Linux. [Workbench pressure field](foundation14.png).
The [guided electrostatics setup](guided-capacitor.png) was exercised in
Chromium at 1366×768. The split-beam replay followed the Study preflight
repair to the loaded face editor and checked keyboard focus before fixing
the saved selections.

The Preview updater consumes `studio-updates-preview`. It verifies the signed
release set with an enrolled Preview root. One atomic connection record binds
the Manager and service slots. Prepared packages survive a restart or an
active-job deferral. An isolated test exercised a corrupt download, fresh
download, deferral, lost activation response and rollback.
Managed services with the activation protocol hold their simulation and
project locks through the Manager's atomic connection switch. Manager then
restarts directly from the selected client slot.
The CI-built Linux packages at `deb9f17` and `a0b7d93` also passed isolated
loopback bootstrap, authenticated staging, live-lease deferral, launcher
selection, reconnect and rollback. This used test signing keys and a local
transport harness. The Windows download archive passed ZIP inspection.

A sweep case that needs selection repair now retains its own graphical
snapshot. The case editor saves explicit assignments against that snapshot,
and the retry consumes the pinned repair. The thermal sweep confirmed a
repaired case without changing the base model or its sibling case. Chromium
confirmed graphical selection, a return to Study with the draft and Cancel.
The OpenFOAM settings draft survives navigation and reopening without
enabling Solve before the draft is applied or discarded. Chromium also
reopened the geometry of a loaded boundary from Results and returned to
the selected pressure plot with its manual color limits.
The [Material Library picking panel](material-graphics.png) preserves the
selected record, query, category, comparison and focus through graphical
selection. Chromium used two distinct domains to check Cancel and Assign.
The planar acoustic and Foundation 14 benchmarks also confirmed assigning
the fluid before adding physics. Incompatible electrical conductivity
routes to the assigned material property during preflight.

The nonlinear wall tutorial links a conductivity table to the solved
temperature. Its Elmer field matched the analytic wall profile within
0.045 K. Study preflight routes a prescribed temperature outside the
table range to its boundary field.

The protected publisher is maintained on main. Draft PR #30 adds automatic
initiation and approval checks. The
Workbench branch uses test keys and a disposable signed mirror for its
updater replay. The Manager bootstrap can also install its matching
service from an offline package.

```sh
python -m pytest -q experiments/p3d/test_foam.py experiments/p3d/test_sweep.py tests/test_review_updates.py
OPENFOAM_REVIEW_VERSION=14 node web/qualify-authoring.mjs "$(mktemp -d)/channel" openfoam
```

### A01–A02 · Manager recovery

- Windows Setup uses an exclusive new stage, checks the extracted Manager and offers Repair (compare installed files with the payload) or Reinstall (retain the displaced slot). Finish can open the installed build even with a different saved pair. NSIS compiled on Linux. Native Windows installation, interruption and locked-file acceptance are open.
- [Edit connection](design-review/manager-edit.png) and [Repair connection](design-review/manager-repair.png) were opened in Tk at 880×575. Repair proves a missing checkout independently and checks again under the candidate activation lease. A missing path is excluded from rollback. Existing checkouts still need to pass activation.
- The automated and offline paths now stream binary stdin without inspecting the SSH process file position. A disposable Linux OpenSSH loopback transferred 33,554,436 bytes in each mode with identical SHA-256. Windows OpenSSH remains an owner replay. Run tests/test_manager_review_pair.py and tests/test_review_updates.py for profile, integrity, activation and rollback regressions.


### Local follow-up after eff3a6c

- A01–A02. A manually installed version and a previously staged version both require a matching payload before reuse. The XDG installer checks the runtime and executable bits. Repeated installation of a disposable Linux distribution with the new installer and the isolated startup check passed. The NSIS build was checked with a fixture. No physical Windows or signed release acceptance is implied.
- A08. [Archived OpenFOAM faces](design-review/openfoam-boundary-faces.png) include 4,309 internal and 1,042 exterior faces on the reviewed Foundation 14 model. Maximum internal skewness was 0.7165531548785403 versus 0.716553154878541 in checkMesh. Empty caps are excluded.
- A10–A17. [Time statistics](design-review/time-statistics.png) integrate a piecewise linear interpolant on the recorded interval, including unequal steps. Gaps suppress the time reduction. Replayed ten decay frames and the archived harmonic response. The keyboard moves the sample cursor.
- [Detector spectrum](design-review/detector-spectrum.png) retains response and direction. On the two-line slab, 450 and 650 nm contributed 0.220727665 and 0.4 W. [Orthogonal sections](design-review/optical-section.png) show full voxel averages on a fixed volume scale, including any void. A browser reload retained the run, band, XZ section and selected voxel. CSV contained all 512 measurements and errors. The point-source check against voxel quadrature gave 2.73% relative RMS outside the 0.2 m exclusion radius.
- [Outlet distributions and history](design-review/outlet-history.png) use selected recovered weight as denominator. Missing exposure stays out of the statistics. Replayed six Foundation 14 trajectories and inspected the third particle at 254 nm. [Photochemistry](design-review/photochemistry.png) uses explicit quantum yield and attribution across the full grid. The synthetic 10 s example gave 1.426711 µmol, including zero from the unabsorbed 650 nm line. A changed artifact, invalid share or incomplete table is rejected. Field feedback and reaction kinetics are outside this model.
- [Manager gallery](design-review/engineering-gallery.png) and [compact layout](design-review/engineering-compact.png) use native solved previews. Run the lesson tests and regenerate a thumbnail with `python experiments/p3d/tutorial_preview.py KEY RESULTS_DIRECTORY`. The sink rejects 480 W/m, the fixed bracket tip deflects about 2.10 µm downwards and the copper link reaches 307.25 K. The seven-frequency silencer was compared against a plane-wave transfer matrix with 8% relative tolerance. Its solver status was unknown despite completed output. This comparison does not establish numerical convergence.

Reproduce the numerical and client checks in the engineering environment.

```sh
python -m pytest -q tests/test_manager_review_pair.py tests/test_review_updates.py
python -m pytest -q experiments/p3d/test_engineering_tutorials.py experiments/p3d/test_particle_dose.py
python -m pytest -q experiments/p3d/test_optical.py -k 'two_lines or point_inverse_square'
python -m pytest -q tests/test_openfoam_complete.py experiments/p3d/test_transport_time.py -k 'face_quality or archived_time_statistics'
python -m experiments.p2.schema --check
(cd web && npm test && npm run build)
```

[Phase response](design-review/frequency-phase.png) was inspected at all seven silencer frequencies. The optional complex point evaluation interpolates the real and imaginary fields before computing peak amplitude, RMS and phase. Wrapped phase uses individual markers and omits zero-amplitude values. The axial rod comparison in `experiments/p3d/test_harmonic.py` covers six frequencies including the first resonance. Saved queries preserve the component and reduction. A completed job can have unestablished convergence.

[Integral and mean](design-review/boundary-integral.png) reopens the mesh IDs with the sealed dataset. The finned section measured 0.000688 m² and its full perimeter measured 0.38 m, including the 0.08 m heated base. The coaxial voltage checks in `experiments/p3d/test_electrical.py::test_coaxial` cover planar and revolved wall measures, revolved volume, the analytical potential mean, duplicate IDs and missing boundaries. The UI uses VTK integration on the nodal representation. Shared interface nodes retain the solver output.

[Workbench tutorial guide](design-review/tutorial-guide.png) keeps the original inputs, expected result and steps available in the project. Only catalogued IDs resolve to packaged instructions. The copper-link project opened through the Manager launch metadata at 1366 × 768 and 860 × 610. The Results shortcut opened the linked archive and the guide could be reopened from the toolbar.

[Deferred activation](design-review/staged-recovery.png) checks the inventory of the prepared Manager before probing or switching a connection. The local checksum detects changes during the wait. Repository authentication remains with TUF. Staged requests created without an inventory need fresh preparation. “Discard staged update” clears only the matching activation request under the deployment lock. The signed mirror test changes a prepared launcher, verifies refusal, discards, restores and prepares again before simulating active work and a lost response. Manager was checked at 880 × 575, including malformed activation metadata.

An incomplete or redirected previous launcher falls back to the installed Manager without changing the saved pair. A Linux subprocess test covers an intact pair, explicit installed-version launch, missing files and a linked tools directory. The Windows uninstaller shares Setup's mutex and checks the generated directory list before removing shortcuts or files. Local NSIS compilation used a sample removal list. Execution on Windows remains an owner acceptance item.

[Line statistics](design-review/line-statistics.png) use piecewise linear interpolation between samples and exact segment moments. The 65-sample centreline of the copper link gave 27.47448 K·m over 90 mm and the bracket edge mean was −2.08332 μm. CSV, HTML and JSON exports were read back from Chromium. For the archived bar at revisions 14 and 16 the mean difference was 2.00000014 × 10⁻⁷ m and the RMS difference was 2.30940088 × 10⁻⁷ m over 40 mm. Both direct sampling and Engineering Analysis withheld full-line totals when only 9 of 13 samples were available. Gaps narrower than the sampling interval may be missed. The method excludes sound levels and normalized modes.

[Shielded high-voltage bushing](design-review/bushing-compact.png) is an axisymmetric solid dielectric with a flared grounded shield. Elmer converged on 3,634 quadratic triangles. Within ±5 mm of midspan the maximum difference from the long-coax limit was 1.38 V for 10 kV applied. At 20 mm radius the radial profile gave 5,001.2 V at midspan and 5,526.4 V at 85 mm. This excludes external air, surface leakage and dielectric breakdown. Chromium evaluated and exported the 61-sample preset. The separate 1 V capacitor benchmark now correctly uses the unit terminal mode and gave a 0.500000001 V line mean. At 860 × 540 the gallery kept the selected project in view after reflow and allowed scrolling away.

Windows maintenance is now a required job of the Manager package workflow. It consumes this run's Windows artifact on a fresh hosted Windows desktop. The exercise covers a retained legacy stage, shortcut recovery, changed and intact payloads, explicit reinstall, removal and preservation of sibling versions and user files. The installer uses Repair by default in silent mode and accepts /S /REINSTALL for full replacement. Local checks covered workflow wiring, artifact checksum refusal and NSIS compilation with an archived distribution containing 917 directories. The [Windows job](https://github.com/kertser/Alpha-Numerical-Studio/actions/runs/52732062446/job/163204781204) passed on 0bfc64b. Native Windows acceptance, including the interactive screens and SSH to the owner's Linux service, remains open.

[Planar flow distributor](design-review/distributor-flow.png) uses a tapered splitter, two bends and equal pressure outlets. Elmer converged with 15,468 linear triangles and no-slip walls. The inlet carried 1.9384903 × 10⁻⁴ m²/s per unit depth. Signed outlet integrals were 9.6917846 × 10⁻⁵ and 9.6931184 × 10⁻⁵ m²/s. At x = 150 mm the upper branch line integral was 9.645492 × 10⁻⁵ m²/s. The centre speed of 0.024234 m/s is 1.507 times the mean. The 121-point profile, including the numerical reduction, was exported from Chromium. The model excludes sidewall drag in the depth direction.

T43 and T45. [Output time](design-review/time-playback.png) and [frequency](design-review/frequency-playback.png) use the archived coordinates and one VTK canvas for each series. A MutationObserver verified the rendered sequence of all ten decay frames and seven silencer frequencies in Chromium. The replay preserved the chosen frame and fixed limits across reload without submitting a solve. Frame dwell is independent of physical time. Complex amplitude limits use a conservative component envelope. Playback currently applies to the primary field.

Animated PNG export used the same two archived solutions in Chromium. An independent PNG decoder loaded 10 distinct time frames and 7 distinct frequency frames at 500 ms per frame, one play. The image includes the physical coordinate, quantity, scale and unit. Source metadata includes revision, run, field hashes and camera. Export restores the starting frame. The browser limits compressed frame inputs to 96 MiB.

[Electrostatics](design-review/layered-capacitance.png) and [steady current](design-review/layered-conduction.png) support conforming, connected materials with continuous potential. Six Elmer cases compared every nodal value against the piecewise planar, Cartesian 3D and coaxial resistance laws. Maximum absolute error at 1 V was below 2 μV. Capacitance was checked per metre, in 3D and for a full revolution. Two further tests rejected separated bodies. Chromium evaluated 61 samples from each 3D archive, with a slope change at 10 mm and a mean of 0.416667 V over 30 mm (exact 5/12 V). CSV, HTML and JSON were exported. These cases do not establish finite contact impedance, nonconforming interfaces or coupled thermal accuracy.

T43, T47 and T49. In Chromium the copper link reopened with its Manager title. The edited profile name survived navigation through Electric Currents, the material, [mesh](design-review/mesh-workspace.png), Study and geometry. Engineering Analysis left the canvas free in those editors and returned with the draft on Results. The [compact Study](design-review/compact-study.png) was exercised at 860 × 610. The mesh inspector filters native Elmer mesh attempts separately from solutions. Unsaved profile forms remain session-local.

The [offset LED guide](design-review/led-guide.png) uses an extruded folded duct with a widening aperture, idealized Lambertian cone and neutral reflective walls. Native ray tracing with 48,000 packets gave 0.372750 W and 0.248870 W at 450 and 630 nm. The detector read 0.621620 W with a 0.000278 W batch standard error. The emitted power was 1 W, closure error below 10⁻¹² W. The [gallery image](design-review/led-gallery.png) uses the calculated XY fluence-rate slice. The [33-point outlet profile](design-review/led-profile.png) at x = 75.5 mm includes void voxels. Chromium verified cursor motion, CSV and immediate reload. A reload within the preference debounce interval initially lost the selected axis. Pending changes now flush on pagehide and explicit close. On the two-line slab the [integrated absorbed power](design-review/optical-power.png) was 0.379272 W, consistent with 0.6 × (1 − exp(−1)) W. The volume integral excludes wall losses.

Optical surface qualification used the same archived light guide. The [escaped flux and ray](design-review/led-ray.png) view preserves 1,228 exterior triangles and one constant tally per triangle. Integrated escaping power was 0.621620236 W, equal to the aperture reading with the same batch standard error. The [630 nm absorbed flux](design-review/led-absorption.png) integrated to 0.151130 W. Surface incidence includes repeated reflections. Chromium selected boundary 14 from the power table and verified the model selection, exported 159 samples of ray 1 with batch packet power, reloaded the saved sample and removed the overlay when switching away from the recorded band. These paths illustrate individual histories and do not estimate power. Orthographic fitting uses the projected geometry extents to accommodate elongated parts.

In the final light guide exercise, applying wall reflectance of 0.85 marked the parameter-dependent geometry stale. Build all revalidated the detector and walls without reassigning them. The retrace measured 0.310931 W with a 0.000330 W batch standard error and absolute closure below 10⁻¹² W. The instructions now include the rebuild and the expected power.

The default Chromium CAD scenario exercised Undo and Redo, through-hole volume, section drag, inversion, context recovery, multi-component isolation and saved camera restoration. An intermittent rejected pick exposed a layout change when the hover hint disappeared. The hint now overlays the scene. A separate replay of the two-component project verified an invariant canvas rectangle over hover and the first click on the second block.

The [polar frequency response](design-review/pressure-phasor.png) uses the complex pressure or displacement component interpolated at a fixed point. The seven silencer frequencies were reopened as a saved analysis in Chromium. At 200 Hz the response was 0.8466804 Pa at 176.0026°. The table and cursor select the actual frame. CSV retains both components and HTML includes the plot. Zero amplitude has no assigned phase. The damped bar benchmark checked the real and imaginary tip response against its analytical solution.

The [circular profile](design-review/circular-profile.png) evaluates archived nodal fields along XY, YZ or ZX arcs. The layer benchmark checks 73 samples in the linear part of the potential against 0.75 − 0.2 cos θ V in XY, 0.75 V in YZ and 0.75 − 0.2 sin θ V in ZX. Chromium reported 0.749999812 V around a 4 mm radius and an integral of 0.018849551 V·m. The polar chart, angle and arc length share a cursor and export coordinates, angles and values. A [partial arc outside the mesh](design-review/arc-gap.png) leaves gaps and excludes the incomplete curve from integration. The spatial polar radius is available for one nonnegative quantity. Angle and distance plots also support signed values and compatible comparisons.

The [interdigitated cell](design-review/cell-gallery.png) subtracts six tapered electrode fingers from the electrolyte. Native Elmer on 5,530 quadratic triangles gave equal and opposite electrode currents of 1.51361 A/m. A planar electrode reaction is per metre of depth. New planar results and targets carry the per-depth key. The reader uses the archived field dimension to correct units in older planar results. The total current input in planar models refers to a one metre depth. A 3D Butler–Volmer reference retained A.

At 0.10 V applied bias, rotation by 180° exchanges the symmetric electrodes. On the [central circle](design-review/cell-profile.png) of radius 0.4 mm the pair sum differed from 0.10 V by less than 1 µV. The 73-point mean was 50.000006 mV. Chromium exercised CSV, JSON, HTML, save and reopen. On [860 × 610](design-review/cell-compact.png) and 1366 × 768 the form and plot scroll independently, with both actions outside the input scroll area. A failed settings request displayed Retry settings. Retrying loaded the same revision and both currents from the earlier archive. Tk showed eight engineering cards, separate verification cases, search and retained selection.

[Axisymmetric secondary current distribution](design-review/annular-electrode.png) supports stationary single-electrolyte studies with fixed electrodes. The 1–4 mm annulus and 2 mm conductive gap used σ = 20 S/m. Four native solves verified full-revolution electrode area, potential and signed current. At 100 mV the primary current was 47.12389 mA and the symmetric Butler–Volmer current was 10.27676 mA. Controlling total current to 18.84956 mA gave 147.63713 mV. Prescribing −250 A/m² gave −11.78097 mA and −109.64323 mV. A guided setup test excluded moving interfaces and time stepping. Moving electrodes remain planar. See the separate heating and ion migration qualifications below.

A [181-point meridional circle](design-review/annular-profile.png) opened directly from the archived electrolyte field. The centre and initial radius use the actual field extent. Chromium exported CSV, JSON and HTML and checked 10, 20 and 30 mV against the analytic profile. Native field bounds also seed line profiles. The model tree wraps the interface name and displays an unspecified material without assuming the solid phase.

[Reopening the saved profile](design-review/restored-analysis.png) in Chromium restored its last evaluated plot from the archive. The local bookmark holds the saved analysis ID, version and evaluation flag. Simulating a changed version in the catalogue suppressed the automatic query. Explicit selection evaluated that version once. Unsaved drafts remain session-local.

[Parametric response](design-review/bias-response.png) uses the last attempt for each case at one archived revision. Stationary responses use converged, integrity-checked solutions. The [compact case list](design-review/sweep-attempts.png) preserves failed attempts, including their expressions in CSV. Cartesian slices hold other SI coordinates fixed. Paired designs show discrete samples and offer case number for repeated coordinates. The selected measure, axis and case survive restart. Chromium verified keyboard selection, opening the corresponding field, CSV and reload. A damaged archive seal caused rejection.

### Transient heat sweep

Pure Elmer heat transfer on native geometry can run paired and Cartesian cases with independent time schedules. A case evaluates its time expressions before submission, pins the resulting output plan and repeats the check inside the worker. The study keeps its authored settings. Results groups recorded outputs by physical time and defaults to the latest time with the largest case coverage. Cases with no output at the selected time show a gap. Export includes the original time, frame and checksum. Complete transient outputs with an unverified convergence status retain that status in the response.

Two insulated plate cases supplied 2 and 4 MW/m³, with 50 and 100 ms output intervals. Their domain means at 100 ms were 300.2 and 300.4 K, at different archived frame indices. All eight means matched the adiabatic balance within 10⁻⁶ K. The first case alone has a 50 ms output, and a request at 80 ms is rejected. The regression reopened the archive and checked its common-time response without rerunning it.

The [Workbench response](design-review/transient-heat-sweep.png) uses the original frame when opening a selected case. Chromium switched between shared and unavailable outputs, exported the time and frame provenance, and restored the shared time at 825 px.

Single-species Elmer transport on a fixed mesh shares the transient sweep workflow. Archived domain monitors provide the measured area or volume mean when available. At 150 ms, the [first-order decay response](design-review/transient-species-sweep.png) gives 1.721606 and 1.482249 mol/m³ for rates of 1 and 2 s⁻¹. Both means agree with the exponential benchmark within 0.05%. The archive exposes the matching nodal extrema and the exact concentration frame. The graph uses engineering prefixes for display and retains SI values and frame hashes in CSV.

Three-dimensional linear solid dynamics now admits paired and Cartesian sweeps with each case's saved output schedule. In the [mass-damped rod response](design-review/structural-sweep.png), the 1 and 2 MPa cases use 0.15 and 0.30 ms output intervals. At the common 0.60 ms output, their maximum X displacements are 6.438658 and 12.877898 µm. The amplitudes agree with linear scaling within 0.01%. Open case shows the archived fourth or second frame respectively. At 0.15 ms only the first case has a stored result. Chromium verified the missing-output status, the CSV in SI units with both frame hashes and reopening the selected response at 825 px. The native runs returned successfully and the solver status retains unverified convergence. Coverage includes archived displacement and stress extrema on fixed native geometry.

The [harmonic rod sweep](design-review/harmonic-sweep.png) compares native 3D linear solid phasors at shared saved frequencies. Each case resolves its own list before reservation and again before solving. A nodal component amplitude comes from its real and imaginary components at the same node. The peak vector norm comes from the same complex vector over a physical cycle. At 1 kHz the 1 and 2 MPa cases give 11.518615 and 23.037230 µm axial peak amplitudes, within 0.05% of the damped-rod solution. The 600 and 800 Hz outputs each exist in one case. Chromium checked the missing frequency, the selected 1 kHz view after reopening at 825 px, and the CSV frequency, frame and field hash. Native attempts returned successfully with convergence unverified in their status.

Frequency sweeps now also admit planar and spatial pressure acoustics. The reader reports nodal extrema of linear pressure amplitude and RMS in pascals, calculated from the native complex pressure. A matched duct verifies the 1 and 2 Pa amplitudes and the corresponding RMS values to within 0.1% in both dimensions.

The [expansion chamber lesson](design-review/silencer-sweep.png) compares 60 and 40 mm chamber half-heights from the same plan. The smaller case exercises graphical selection repair for the inlet, matched outlet and air domain. At 286 Hz the measured outlet amplitudes are 0.44853 and 0.67363 Pa for the respective widths. The case response shows the whole-duct nodal minima of 0.14898 and 0.33654 Pa. These quantities have separate interpretations. Chromium opened the last tutorial steps, exported both cases with the repair revision, selected the repaired archived frame and reopened the response at 825 px. The plane-wave transfer control checks both outlet amplitudes within 8%.

[Compare at a point](design-review/sweep-point-response.png) evaluates one physical coordinate in each available archived case at the selected time or frequency. It also works for stationary cases. It interpolates the native scalar or vector components on each original Cartesian mesh. The acoustic amplitude and RMS follow interpolation of the complex pressure components. CSV records SI coordinates, probe field and mesh checksums, frame and any unavailable sample. The selected probe and display unit restore with the response.

At X = 580 mm, Y = 0 the silencer cases reproduce both outlet amplitudes from the independent point profiles. At X = 300 mm, Y = 55 mm only the wider chamber contains the point. Chromium showed the missing sample for the narrower case, restored the outlet point and millimetre units at 825 px, and checked the exported checksums. Archive replays gave 300.2 and 300.4 K at 100 ms in the heat sweep, and 300 and 310 K at the stationary bar midpoint. A failed bar case supplied no sample. No solver was submitted in these replays.

[Case assignment repair](design-review/sweep-repair-editor.png) opens the assignment list in Properties, shows the current entity IDs and highlights their correct geometric level. A second archive view is available from the editor on narrow screens. Returning from Save restores the initiating Study control.

In the [compact conflict replay](design-review/sweep-repair-conflict.png), another authenticated request saved a case selection before the active draft submitted. The server rejected the older version. Workbench read the new record for the same verified case geometry, preserved all three local choices and showed the conflict before the user saved again. The reopened case retained all three saved choices and identified the selected outlet as boundary edge 12 in Graphics.

The copper link lesson now includes a voltage sweep. Four native coupled runs at 5, 10, 15 and 20 mV gave peak temperatures 300.4531, 301.8125, 304.0781 and 307.2500 K respectively. The largest departure from the exact rise σU²/(8k) was below 0.001 K. The original single solve and nodal potential-temperature check also passed.

The ninth [engineering lesson](design-review/magnet-gallery.png) models a cup electromagnet with a chamfered winding, stepped armature and 2 mm air gap. Its 23,955 quadratic triangles resolve the meridian. The linear fixed-armature model gave 4.99814 mJ from Elmer and 5.00420 mJ from revolved energy density. The test checks the independent current–potential work integral, halves the current density, rebuilds and verifies quarter energy and half flux density. Chromium checked all 121 [air gap samples](design-review/magnet-profile.png) and the exported JSON at radii 4, 17 and 23 mm. The gallery mirrors the native field magnitude about the axis and crops the surrounding air. Saturation and armature motion remain open.

All nine named engineering recipes passed independent creation, geometry preparation and preflight. [First open](design-review/guided-study.png) shows the procedure beside the geometry when no layout exists. [Compact guide](design-review/guided-study-compact.png) uses the same workspace tabs. Chromium marked steps, opened Physics Settings, returned and reloaded. Changing one step in the supplied guide cleared just that mark. Checkmarks are user annotations, independent of solver status.

[Electric insulation](design-review/ec-natural.png) and [zero charge](design-review/es-natural.png) highlight effective exterior edges after verifying the geometry. Ground and prescribed data on edges 1 and 4 left 2 and 3 selected in Chromium. Four stationary planar cases verified a [375 mV starting potential](design-review/es-initial.png) in the Elmer input and final linear or quadratic voltage fields within 1 μV. For a domain charge with no right boundary prescription the natural set includes edge 4. The [acoustic initial values](design-review/acpr-initial.png) explain the frequency-domain constraint. The planar duct regression and the three editor replays passed.

[Cross-case profile](design-review/sweep-profile.png) compared two original copper-link archives created before the component was recorded on sweep intents. The sealed field supplies its component, resolved against the pinned model. The 5 and 20 mV cases shared all 65 locations. Maximum absolute difference was 6.796874 K at distance 45 mm, mean absolute difference 4.942520 K and RMS 5.142504 K. Chromium restored the difference chart with both inputs after reload, moved to the largest sampled difference and exported HTML, CSV and JSON including the two case parameters. A separate Cartesian check compared two linear slab solutions. The absolute integral splits sign-changing intervals at zero. Tests cover nonuniform sampling, gaps, extreme scales and signed zeros.

The [mirrored section](design-review/mirrored-magnet.png) uses the archived meridian for point evaluation and full-revolution energy. Chromium checked the toggle, reload and return to the native section. Replaying the electromagnet verified reflected coordinates, triangle orientation, boundary connectivity, domain IDs and unchanged scalar values. The native packet was byte-identical after reflection. A planar electrical solution rejected reflection.

[Planar contours](design-review/labyrinth-field.png) use triangle-local intersections with levels inside the displayed limits. The worker draws a separate unpickable actor. Chromium displayed 19 levels on the species solution, restored the saved setting on reload, switched to three and disabled the overlay. The tests check coordinates, fixed limits, isolated vertices, uniform fields and the segment budget.

The tenth [engineering tutorial](design-review/labyrinth-gallery-compact.png) models an open labyrinth diffusion seal with four alternating chamfered baffles. The thumbnail uses the native Elmer concentration. The [97-point central profile](design-review/labyrinth-profile.png) satisfied the half-turn complement condition within 2.4 × 10⁻⁶ mol/m³. The test widens the clearance from 4 to 6 mm and explicitly reassigns both ports following the geometry change. Transfer rises from 0.550098 to 0.700933 µmol/(m·s).

The [port report](design-review/labyrinth-ports.png) sums disjoint fixed-concentration nodal reactions directly on the pinned solution. The independent reconstructed field integral must restrict the lumped weights to the fixed-concentration boundaries, since including insulated edges dilutes corner contributions. Both methods agreed. The 3D verification slab gave 2.5 × 10⁻¹⁰ mol/s, matching Fick’s law. The reopened 3D channel test queries an earlier revision after later transport edits. Convection, source reactions, shared nodes between ports, axisymmetric, nonstationary, moving, sweep and coupled cases are excluded. Chromium checked the CSV against the archived solution. The gallery replay exercised the ten cards, category, filter, selection and compact reflow.

[Streamlines](design-review/streamlines.png) on the twin-outlet distributor used 12 seeds at x = 18 mm. Six paths reached each branch. Chromium moved the seeds to x = 149.4 mm, restored the result after reopening, and switched to [velocity arrows](design-review/velocity-arrows.png). The UI reports peak nodal speed (0.0249765 m/s). Arrows scale with local velocity and omit samples below 3% of the peak. Colors adapt to the underlying scalar field. The worker integrates unit tangents in both directions using midpoint steps of 1/650 of the longest side, stopping at the mesh boundary, stagnation, loop closure or two span lengths in each direction. Tests cover straight flow, solid rotation, stagnation and incomplete domains. Velocity and pressure match the archived arrays. Separate edge integrals check mass balance. These curves do not quantify discharge or particle travel times.

[Optical power schedule](design-review/optical-power-schedule.png) reuses a stationary spectral shape and a piecewise-linear power fraction on the common CFD clock. Batch accumulation integrates each traversed optical cell interval split at power knots. A second pass clips incomplete segments to candidate tetrahedra, preserving entry times across uncovered gaps. A two-cell control checks delayed release, time weighting and the independent band contributions. A disconnected optical mesh checks entry, exit and re-entry in both directions.

Replaying six archived Foundation 14 trajectories at 25% power gave 5879.09 J/m² versus 23516.35 J/m² at full power. Both bands and optical batch errors scaled by 0.25 with identical coverage. A triangular 0–100–0% profile at 0, 10 and 20 s gave 9916.46 J/m². Chromium checked the editor, invalid times, saved settings, [flow clock](design-review/exposure-clock.png), graph and power CSV. Old archives without a stored clock retain elapsed time. The calculation excludes changes to the optical spectrum, geometry and material response.

[Particle release](design-review/particle-form.png) keeps separate point, line, region and inlet drafts with a shared tracking clock. Chromium checked coordinate, population and sampling retention and the 1080-step estimate for two six-particle pulses. The [ray editor](design-review/ray-editor.png) preserves the current text when a file cannot be read and offers one-step restoration after successful import. The measured-ray browser scenario tested recovery and solved the optical slab. Both forms and the eigenmode editor use the shared engineering fields.

The eleventh [engineering lesson](design-review/flow-cell-gallery-compact.png) builds a 40 mm flow cell with a diffuser, two passages around a tapered support and a collector. The thumbnail is a mid-depth slice of native cell speeds. The [initial plan view](design-review/cell-verified.png) exposes the support. The 6 mm depth and support half-width are editable. A single undoable operation on the reviewed geometry replaces the active flow setup with a normal two-line source on the upper window, an editable medium and a detector on the lower window. The service checks the build and requires exactly one face at each Z extreme. Undo restored the flow study while retaining the two archives.

Foundation 14 converged in 143 iterations with 5942 cells. Of 16 flux-weighted releases, 15 reached the outlet, one stagnated. The recovered mean residence was 27.27 s. The 521 mm² detector received 86.03 mW from a 100 mW source. The emitted power balance closed to within 10⁻¹⁰ W. Full-power exposure at the outlet was 5013.45 J/m² with a 15.09 J/m² optical batch standard error. This error excludes trajectory sampling and discretization effects. The [paired observations](design-review/exposure-pairs.png) include only recovered tracks with complete exposure. Chromium selected a particle at 51.887 s, changed to 254 nm, opened its history and checked the [compact layout](design-review/pairs-compact.png). The tutorial uses illustrative optical absorption and a small sample.

The lesson now compares two opposed illumination windows and a linear 20 s transition between their sealed fields. Upper and lower windows were each traced at 100 mW on the same optical mesh. The opposite detectors measured 86.027 and 86.023 mW. The original Foundation 14 tracks gave means of 5.013, 4.971 and 4.986 kJ/m² in the upper, lower and timed cases. The mean outlet residence remains 27.274 s. Particle 11 in the plot changed from 7.225 to 6.569 kJ/m². Both optical setups keep the editable parametric diffuser, support and collector, and Undo restores the flow setup. Chromium checked the named archive selectors and restored the calculated transition at 825 px. [Window editor](design-review/reactor-bank-editor.png) · [Timed fields](design-review/reactor-bank-reopen.png)

On this model a near-coplanar set of six tetrahedral centres produced an invalid pressure of −5.29 × 10¹⁰ Pa in the previous nodal reconstruction. The converter now expands through shared faces when rank is deficient or the sum of absolute weights exceeds eight. A local inverse-distance fallback preserves constants when an affine fit is unavailable. Fixed boundary values keep priority. The new nodal range is 0 to 0.05768 Pa, compared with −0.000237 to 0.05101 Pa in the native cells. Old archives remain intact. Results warns when the maximum absolute nodal pressure exceeds eight times the native value at the final saved frame. This is a diagnostic heuristic. Regression checks cover the oblique stencil, planar channels on Foundation 13 and 14 and a 3D STEP duct on 14.

[Exterior pressure patterns](design-review/acoustic-pattern.png) evaluate the Kirchhoff–Helmholtz integral over a sealed 3D spherical radiation boundary. Analysis uses the model revision of the selected frequency frame and checks the original complex receiver pressure before returning magnitudes. Every sample must lie outside the sphere. This is a finite-distance response. No far-field limit or directivity index is inferred. The archived 500 Hz monopole was within 2% of the analytical magnitude at all 73 angles on the 2 m XY and 4 m YZ circles. Chromium exercised receiver choice, invalid radius recovery, polar cursor, save, reopen, CSV and HTML. Polar scale text now sits outside the data. An incoming analysis can replace an unedited saved query while it is being read. Pending writes and unsaved edits remain protected.

The twelfth [engineering lesson](design-review/vent-panel-gallery-compact.png) models a 240 × 160 mm enclosure panel with eight punched vents. A normal acceleration of 3 g produces a static load of 119.1915 Pa at the initial gauge. The clamped outside perimeter leaves the slots free. Elmer Smitc predicted a peak of 8.70475 µm on 8450 triangles and 8.72906 µm on 18284 triangles. The [81 point profile](design-review/vent-web.png) through the web gave 8.64950 and 8.67218 µm at the centre. This mesh comparison applies to deflection. The lesson does not predict local stresses or shock response.

[Plate shapes](design-review/vent-shape.png) displace the displayed midsurface along Z. The archived clamped plate modes and both stationary meshes were checked against signed nodal values. The reference outline and visible exaggeration help distinguish geometry from amplified displacement. The primary sealed field can be saved directly from Results. Stationary length legends and profile charts adapt their display units while numeric tables, archived values and manual limits stay in SI. Chromium checked the shape, outline, scale caption, project save, return to reference and profile cursor.

[Project plot history](design-review/overlay-restore.png) retains planar contour intervals and the velocity display, including density, seed axis and station. A restore reuses the verified scene for style changes and keeps the controls available. Saving validates the secondary field against the same artifact, mesh and component. The splitter archive rejected an altered velocity digest. Chromium saved 11 levels and 12 streamlines at X = 149.4 mm, switched to arrows and three levels, reloaded the workspace and reopened the project plot. Both the rendered caption and the controls recovered the original settings.

The thirteenth [engineering lesson](design-review/drive-shaft-gallery-compact.png) estimates the Saint-Venant torsion constant of a solid, simply connected six-tooth drive section. Six rotated teeth unite with a circular core. Elmer solves for the dimensionless Prandtl function with homogeneous Dirichlet data on all 54 edges. Twice the [area integral](design-review/drive-integral.png) times the squared reference length gives 13 654.7 mm⁴ at 0.4 mm and 13 658.1 mm⁴ at 0.25 mm. Both exceed the inscribed disk result and lie below the equal-area disk bound. The [polar trace](design-review/drive-polar.png) repeats every 60° at 8.5 mm radius on both meshes. This section model excludes end effects, tooth contact and failure assessment.

Engineering Analysis brings an evaluated report into view within the dock and provides a return to inputs in stacked layouts. Chromium verified the integral, return to inputs, result recall and a second polar query. The splitter also offers both outlet profiles without retyping coordinates. Manager checked 13 engineering lessons, selection, filter and category navigation at 860 × 540.

[Circuit response](design-review/circuit-ac.png) uses verified per-frame branch phasors for magnitude, resistance, reactance and voltage phase relative to current. Source voltage gives whole-loop impedance. Undefined ratios are gaps. [Time histories](design-review/circuit-rl.png) preserve the signed branch samples. Branch and metric are restored only for the same run and artifact. Chromium checked two archived studies, exported both CSV files in SI and selected the corresponding magnetic fields. The example loop gave 10.8762 Ω at 100 Hz and the separate RL step gave 0.0712781 A at 0.65 ms. No new circuit topology is implied.

The fourteenth [engineering lesson](design-review/gapped-core-answer.png) drives a chamfered winding inside a split linear magnetic yoke. It uses a 1 m active depth, a stranded winding and a nonconducting core. The model excludes hysteresis, end effects, external return flux and saturation. Seven frequencies from 10 to 800 Hz gave a total resistance of 2.246 Ω and inductance near 27 mH. The test checks copper resistance, voltage balance and inductance from magnetic energy. At 100 Hz the [reactance](design-review/yoke-reactance.png) was 16.968 Ω on 8840 quadratic triangles and 16.987 Ω on 19418 triangles. Doubling the gap from 2 to 4 mm gave 11.270 Ω on 8798 elements. The finer solution was repeated on its saved mesh after the service rejected a runtime change.

[Magnetic point response](design-review/yoke-phase.png) now interpolates real and imaginary Az before reducing to amplitude, RMS or phase. The centre phase tracked the winding current within 0.01° for all seven frequencies. Chromium exercised branch response, opening the field, amplitude and phase. The Manager gallery at 860 × 540 checked navigation to Steps, Results and Overview, search within lesson text, clearing search, selection by caption, switching collection and return to the last lesson.

[Planar harmonic fields](design-review/em-B.png) expose B, H and J directly from sealed Elmer frame files. Native nodal real and imaginary components, component amplitudes and the complex vector norm have separate digests. [Frequency response](design-review/em-response.png) interpolates the complex component before reduction. [Playback](design-review/em-play.png) keeps the projected quantity and series range across the seven frequencies. The archived split yoke test rejects a changed checksum and checks current density against winding ampere-turns divided by area. It verifies the original job remains intact.

### Axisymmetric harmonic eddy currents

The [Frequency Domain setup](design-review/p3d-revolved-eddy-physics.png) prescribes real azimuthal potential on a cylindrical wall and zero tangential magnetic field on the end edges. Magnetic insulation keeps the potential zero at the axis. The 10 mm radius, 20 mm high conductor uses 1 MS/m and a 100 µWb/m outer amplitude. At 1 and 4 kHz, the analytical regular Bessel solution independently checks the complex potential, axial B and H, and the signed azimuthal current J. Native loss density agrees within 1.5% at the nine sampled radii. Full-volume quadrature of the native density gives 0.619121593 W and 9.675368845 W, within 10⁻⁵ relative of the analytical totals. [Elmer MagnetoDynamics2D](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/MagnetoDynamics2D.F90)

At 825 px Chromium plotted the [signed azimuthal current](design-review/p3d-revolved-eddy-current.png) and saved the [two-frequency power integral](design-review/p3d-revolved-eddy-power.png). The CSV records the full-revolution measure, watts, solution artifact, mesh and native loss checksum of each frame. The qualifying control uses a homogeneous conductor. Axisymmetric circuit excitation and loss jumps across material interfaces remain open.

### Induction heating with stationary conduction at each frequency

[Induction Heating](design-review/p3d-induction-physics.png) runs the complex magnetic solve and the native loss projection before the heat equation at each selected frequency. The archived dataset retains the eddy loss and the resulting stationary temperature on the same mesh. At 4 kHz the plane section reaches 302.423846 K and dissipates 198.435870 W/m. The cylinder reaches 301.900374 K and dissipates 9.675369 W. The largest temperature discrepancy at 1 and 4 kHz is 1.91 µK against independent integration of the analytical loss profile. The signed heat-reaction residual stays below 0.5 nW/m in the plane and 12 pW in the cylinder. [Elmer heat source assembly](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/HeatSolve.F90)

Chromium at 825 px selected both original frequencies, exported the [generated and outward power with the native loss digest](design-review/p3d-induction-balance.png), and opened the [stationary temperature field at 4 kHz](design-review/p3d-induction-temperature.png). This control uses one conducting section, constant electrical conductivity and prescribed-temperature or insulated thermal edges.

The [editable flanged-sleeve lesson](design-review/p3d-induction-sleeve-gallery.png) uses a 32 mm meridian, 5 mm bore and 14 mm flange. With the same 50 µWb/m wall potential, calculated power is 0.214377, 3.306575 and 39.751651 W at 0.5, 2 and 8 kHz. At a point 3 mm inside the nominal wall, loss relative to the sample 0.2 mm inside the wall decreases from 0.2233 to 0.1659 across that range. With half the potential, power at 8 kHz falls to 9.937913 W and the peak falls from 327.696287 to 306.924072 K on the same 731-element mesh.

Manager displayed the original temperature thumbnail at 1230 × 690 and 860 × 540. Chromium opened both archives through the five-step guide at 825 px, evaluated the [radial loss profile](design-review/p3d-induction-sleeve-profile.png), and exported the [frequency response in watts](design-review/p3d-induction-sleeve-power.png) with the loss checksum at each frequency.

Temperature-dependent conductivity makes the solver iterate the magnetic field and heat equation at each frequency. The solver requires native coupling convergence and checks that the final temperature remains inside the submitted positive conductivity table. The maximum is 40 coupling passes and the relative solver-change tolerance is 10⁻⁸. The 270–330 K illustrative table drops by 30 kS/(m·K) from 1 MS/m at 300 K. At 4 kHz the cylinder gives 9.429612307 W and 301.828047018 K, versus 9.429616581 W and 301.828047753 K from an independent radial finite-volume reference. A separate 4 kHz run reproduces the sweep power within 2 nW. Chromium verified the [feedback balance and original source checksums](design-review/p3d-feedback-balance.png) at 825 px. The planar feedback path and time-dependent induction heating remain open.

The [point probe](design-review/em-interface.png) lists original cell values where Elmer provides both complex parts and material identifiers. At the pole face at 100 Hz the interpolated nodal Hx amplitude was 606 A/m. Air and core elements gave 1328 and 5.45 A/m and B/H recovered relative permeabilities of 1 and 250. The cell values represent the adjacent elements. Contours and continuous profiles use the smoothed nodal field. Check mesh sensitivity before interpreting peaks.

[Ray inspection](design-review/ray-bend.png) links the recorded batch packet to geometric distance, incoming unit direction and turning angle. The slider, chart, sample table and jumps between turns of at least one degree move the same marker in the 3D view. In the original offset LED guide, Ray 1 at 450 nm has 159 recorded points and 114.765 mm geometric length. Sample 11 at 5.28536 mm changes direction by 19.733° and retains 0.141 of the original 0.150 mW, matching the 94% wall reflectance. The CSV includes every point and leaves undefined directions, turns and ratios empty. No material interaction classification or optical path length is inferred from coordinates. The LED guide now asks learners to check the first turn.

New optical archives record [native ray interactions](design-review/ray-native-events.png) alongside each sampled path. Refraction, Fresnel and total internal reflection, authored reflection laws, volume scattering, surface absorption and exterior transitions come from the transport events. Mesh cell crossings remain visible in the sample table and the interaction controls skip them. The optical path integrates the trace wavelength's refractive index along finite sampled segments. Older archives keep their existing geometric histories and CSV. The plane-interface test verifies Snell refraction, the analytical optical length and total internal reflection. Serial and parallel wave schedules produce the same histories and interaction data.

Ray 1 of the condenser crosses the lens entrance at 15.000 mm optical path and leaves its convex face at 22.3874 mm. Its exit path is 46.6613 mm optically and 44.1171 mm geometrically. The complete 36,000-packet trace retains 0.8230778 W at the slit and the original balance. Chromium selected the native refraction, exported the event, entity and optical length, reopened the chart with the same distance axis and cursor and checked the compact layout. The condenser lesson now includes this inspection sequence.

[Ranked optical paths](design-review/optical-path-ranking.png) reuse the terminal tallies from the selected sealed trace. Users can page through ranked sequences, select a band and export the page with native event codes and artifact identity. Terminal totals preserve the shared optical batches. Longer sequences group by their recorded prefix. Study exposes the path depth, with 0 disabling the tally.

The condenser archive has 51 contributing sequences across both bands. The dominant two carry 0.412033 and 0.411044 W through the slit. At 630 nm they carry 0.167711 and 0.166000 W. The full 630 nm terminal power is 0.400000 W, including baffle absorption. Chromium changed pages and bands, exported the original values and reopened the saved 630 nm view. The comparison reused the existing trace. The native lesson test also verifies the index-matched control with path sorting disabled.

[Compact layout](design-review/ray-small.png) keeps the maximized or most recently used pane when resizing. Chromium selected the first turn by button, checked its ratio in the downloaded CSV, restored the sample after reload and resized from 1366 × 768 to 940 × 580 without losing the report. The screen-space ring tracks the projected sample on both optical and particle paths.

[Photochemical volume](design-review/chemical-volume.png) uses the calibrated yield and species share on the full measurement grid. Inspect three orthogonal sections, the selected point, axial profiles, slice integrals and the volume total. JSON retains the complete volume. Profile and volume CSV include duration and the two calibration digests. The workspace remembers section, profile axis and voxel only for the exact saved analysis version. Chromium rejected an invalid share without erasing the input, exported the ten samples and reopened XZ at x = 15 mm.

The two-line verification recovered 1.42671 µmol and the analytic attenuation average in each voxel, ranging from 0.0536961 to 0.0218312 mol/m³. Optical batch errors for the amount and absorbed power are evaluated after integrating each slice or volume, preserving correlations. A cancellation test recovered zero total uncertainty from nonzero slab uncertainties. The calculation holds the fields fixed. It excludes surface absorption, reaction feedback and species transport.

[Exposure history](design-review/history-bands.png) compares one band to the broadband sum at each original trajectory sample. [Interval fluence rate](design-review/rate.png) divides the exposure increment by the duration only for positive, fully covered intervals. These are interval means at the midpoint. CSV preserves both endpoints and covered time. The UV flow cell archive matched the sum of its two bands along all 16 tracks. Integrating the 151 exported intervals of particle 3 gave 2270.682866 J/m² at 254 nm and 3880.779871 J/m² overall. Chromium reloaded the exact artifact with particle 3, 254 nm, five bins and interval 151 still selected. The shared spectrum plot adapts to the available width without enlarging tick labels.

[Field shortcuts](design-review/field-quick.png) can plot a native field immediately or pin the selected component from the extrema inspector. Recent quantities and pins contain a field description and component name. Recall requests fresh statistics and checks the run, revision, artifact, mesh, frame, field digest and component before display. Chromium pinned Re y of B at 100 Hz, switched to H, moved to 25 Hz and reopened the project. Results remained selected. Both the pin and recent H opened at 25 Hz. The field and component inputs now take the full property panel width.

[Acoustic particle velocity and intensity](design-review/acoustic-vector.png) are recovered from sealed pressure frames and the archived solver input. For one Cartesian fluid with constant density, peak pressure and exp(+iωt), v = i∇p/(ρω) and complex intensity is p v*/2. VTK recovers nodal gradients in metres. Signed components of active and reactive intensity are evaluated at nodes before interpolation. Missing or ambiguous density leaves the pressure data available without these quantities. Accuracy depends on mesh resolution, especially near corners.

In a plane duct and its 3D extrusion, the relative nodal L2 errors of axial velocity and complex intensity were below 0.06% at 100 and 200 Hz with a pressure release. The 3D matched outlet test also passed this threshold. In the silencer at x = 0.58 m, y = 0, [active axial intensity](design-review/acoustic-intensity.png) agreed with the plane wave estimate |p|²/(2ρc) within 0.01% at seven frequencies. The estimate applies in the matched outlet away from the expansion. It does not define transmission loss. Chromium switched fields and frequencies and compared 0.24344 and 1.21010 mW/m² at 286 and 572 Hz. Numeric exports retain SI units.

[Integral selection](design-review/edge-map.png) uses physical coordinates of the selected frame. Mesh entity bounds are in metres. The planar outline joins edge nodes in local order and the selectable rows include the archived IDs. Numeric selection remains available beyond the drawing limits. The silencer lesson integrates the axial intensity component over the 40 mm inlet and outlet at 572 Hz. The two values were 48.41925 and 48.41945 µW per metre of depth. This comparison uses a common positive x direction. Summing the components does not give the net outward flux.

[Inertial particle tracking](design-review/inertia-setup.png) integrates position, particle velocity, arclength and optional pressure exposure together with adaptive RK3(2). The user supplies a constant response time τ and initial slip v − u. The one-way law dv/dt = (u − v)/τ + a assumes linear drag at low relative Reynolds number. The optional constant acceleration is supplied by the user. It omits automatic buoyancy, added mass, history forces, collisions and feedback. The service limits the maximum step to τ/2. The analytical tests include still fluid, an unsteady ramp and a uniform stream with scalar exposure. The archived particle velocity is distinct from the fluid velocity.

In a native 3D Stokes flow of 1 mm/s the [initially resting particle](design-review/inertia-exit.png) traversed 30 mm in 32 s with τ = 2 s. Initial transverse slip of 5 mm/s produced [first wall contact](design-review/inertia-wall.png) after 1.38628 s against 2 ln 2 s. The recovered outlet fraction excluded this impact. Chromium checked component selection, the keyboard cursor and trajectory marker, invalid time steps and retained slip after switching models. New surface plots use mesh patch outlines with unlit quantitative colours. Saved visibility choices take precedence.

The fifteenth [engineering lesson](design-review/offset-bend-answer.png) uses a parametric 3D offset duct in zero gravity. The inlet speed is 10 mm/s. A line in the midplane releases nine equal-weight particles into steady laminar air with τ = 0.35 s and zero slip. Seven reached the inclined wall. [Particle 5](design-review/bend-wall.png) stopped at 0.88135 s. [Particle 9](design-review/bend-out.png) passed both turns. The two outlet times averaged 2.366 s on 2773 quadratic tetrahedra and 2.343 s on 4659. The finer mesh was reused after a runtime change invalidated its first solve. The same seven trajectories reached the wall on both meshes. These samples do not estimate a bulk collection efficiency.

[Independent particle releases from Results](design-review/archived-particle-release.png) use the sealed velocity frames and boundary assignments of a fixed 3D flow solution. A release can use an interior point, line or box, or the assigned inlets. The saved analysis binds the motion, release schedule and source identity. CSV and JSON carry the velocity frame hashes. OpenFOAM uses its archived nodal reconstruction. A RANS release follows the mean velocity field. [One-way flow and particle study setup](https://doc.comsol.com/6.4/doc/com.comsol.help.particle/particle_ug_modeling.05.14.html)

The offset duct lesson now includes a three-particle passive midplane release. The 4659-element Elmer archive gave 2.0821, 1.8595 and 2.0382 s with all parcels reaching the outlet. The targeted native lesson confirmed the same three exits on its coarser mesh. The archived Foundation 13 duct reproduced the original 37.9878 s trajectory. A fresh release on a 3D time-dependent archive with no initial particle solution started at 1.2 s from the first saved velocity time of 1 s, and stopped at 2.9 s under its 1.7 s tracking limit. Chromium corrected a coincident line, retraced with a fourth particle, saved and reopened the analysis, and rendered the path in the original 3D field without submitting a flow solve.

Compare passive tracers replays the injection on the sealed solution without a new CFD run. It checks the revision, input hash, artifact, mesh and identical initial positions, times and statistical weights. The reference is regenerated on demand. The original trajectory remains unchanged. All nine passive trajectories exited with mean times of 2.224 and 2.186 s on the two meshes. The XY, XZ and YZ projections preserve aspect ratio. Tracked time to contact and time to an outlet have different meanings. Chromium selected trajectories 5 and 9 and verified the 18-row comparison CSV. The Manager gallery was also checked at 860 × 540.

[Particle inspection](design-review/restore-particle.png) restores the last particle, sample, component, projection plane and marker visibility against the reopened run and artifact. Stored preferences never supply path coordinates. Chromium revisited Study and returned to the comparison without repeating passive tracking. Reload restored trajectory 9 at sample index 180 with the Y component and the marker. The one-entry passive comparison cache lasts for the current session. After reopening, Compare passive tracers rebuilds that reference on demand.

[Saved nodal distributions](design-review/nodal-histogram.png) use equal sample weights. The service returns histogram counts, mean, population standard deviation, RMS for linear quantities, nearest-rank percentiles and exact counts below, equal to and above a threshold. These fractions describe the nodes, independent of bin width. Tests cover tied thresholds, constant fields, adjacent representable values, extreme magnitudes and zero crossings. For axial intensity at 572 Hz, 870 of 3259 silencer nodes exceeded 0.001 W/m². Chromium selected a bin, exported 16 rows, saved the analysis and restored its threshold after reloading.

Distribution integrates by planar area or physical volume on selected fixed Cartesian and meridional domains. For each linear triangle or tetrahedron the service integrates moments and clips the interpolant at the requested thresholds. Quadratic elements use the original midside nodes in linear subdivisions. The histogram gives geometric measure per interval. The threshold separately accounts for constant plateaus. A meridional threshold integrates 2πr over the clipped triangle. Moments include the same radial factor. Moving configurations and native cell fields remain outside this nodal query.

Tests recover analytical triangular and tetrahedral distributions. Reusing the two-body contact archives gave 314.673913 K as the area and volume mean, and half of either measure fell below 310 K. The warm domain median was 328.695652 K. In the archived 4 cm³ species solution, the weighted mean fell from 0.951619 mol/m³ at 0.05 s to 0.606756 mol/m³ at 0.5 s. Chromium opened the distribution directly from the selected field, evaluated both bodies and one domain, verified field and mesh checksums in CSV and restored the evaluated query at 825 pixels. [Volume histogram](design-review/spatial-distribution.png) · [Restored single domain](design-review/spatial-distribution-compact.png)

For the archived ring, a 305 K threshold selects 59.99696% of the revolved volume against 60% from the analytical temperature profile. The entire volume is 31.4159265 cm³. The histogram's mean is 304.331773 K using linear subdivisions of the quadratic mesh. The solver-step monitor uses the full quadratic basis and gives 304.331517 K. A separate exact triangular reference checks both clipping branches, RMS, spread, quantiles and the volume exactly on a constant threshold. Chromium saved and restored the threshold and domain at 825 pixels. The export identifies the full-revolution weighting and keeps the archived field and mesh checksums. [Revolved volume distribution](design-review/revolved-distribution.png)

[Show minimum](design-review/focus-minimum.png) and [Show maximum](design-review/focus-maximum.png) plot the selected quantity and project its first extremal node on the native geometry. The marker may represent an interior node. Chromium alternated between nodes 124 and 204 for axial active intensity at 572 Hz, cleared the marker and changed to 286 Hz. The location belongs only to the selected result frame. It is hidden on cuts, mirrored and deformed displays.

[Surface probe and line placement](design-review/probe-line.png) use the nearest visible display triangle and perspective-correct interpolation. The linear estimate is transient. Evaluated nodal fields can pass the coordinates to a saved point or line analysis on the original elements. Endpoints on the surface do not imply that the entire segment lies in the mesh. Chromium selected two points in the silencer at 572 Hz and exported all 65 locations including both endpoints and the frame description. The first sample was 0.0004032313 W/m² on the original elements. Escape cleared the line.

[Exterior directivity](design-review/directivity-map.png) evaluates the Kirchhoff–Helmholtz integral on one circular arc at each archived frequency. Each frame must match its original complex receiver and pressure phasor descriptor. Relative levels use the sampled peak or a separately evaluated reference direction at the same radius and frequency. Zero denominators and pressure nulls leave the dB value undefined. This finite-distance map does not estimate directivity index. In the spherical monopole benchmark the maximum amplitude errors over 73 angles at 4 m were 0.068%, 0.103% and 0.199% at 500, 550 and 600 Hz. Chromium selected the middle frequency, changed from peak-relative dB to Pa, exported 219 samples and restored the saved analysis.

The sixteenth [engineering tutorial](design-review/twin-driver-gallery.png) uses an editable, chamfered loudspeaker cabinet with two 72 mm pistons, 144 mm apart. Both faces have the same normal acceleration. The [opening XZ section](design-review/twin-driver-section.png) shows the enclosed geometry. The two prepared queries are a frequency map relative to +Z and a [horizontal pattern](design-review/twin-driver-pattern.png) for the selected frame. Compare the pressure at 2 m along +X with that along +Z. The 3360 and 4726 element quadratic tetrahedral meshes gave −3.145 and −3.150 dB at 400 Hz, −8.886 and −8.889 dB at 700 Hz, −17.562 and −17.548 dB at 1 kHz. Maximum left/right differences were below 0.013 dB. Mesh sensitivity does not quantify radiation boundary or cabinet modelling error.

New scalar cuts align the view with the plane normal and retain the previous surface camera when returning. Offset changes preserve zoom. Restored cut controls use the saved normal. Chromium switched surface, XY and XZ, inspected +90° at 1 kHz and opened the corresponding polar response. Manager at 860 × 540 showed the lesson, explanation, steps and results. The checks used local archived models.

Cut planes accept a signed distance in metres along the unit normal. The stored fraction uses the actual projected mesh extrema for that orientation, including meshes whose projected centre differs from the model origin. Tests cover a scaled mesh and reversed normals. In Chromium, the loudspeaker XZ section rejected 5 m without losing the input. After correction to zero the 10629 exported triangle corners had |Y| below 4 × 10⁻¹⁸ m. Moving to 10 mm and restoring the saved cut returned to the origin.

[Compare particle motion](design-review/particle-motion.png) replays archived releases on their fixed mesh with a new τ, initial slip and net constant particle acceleration. It checks source revision, artifact, model, release times, positions and weights. No new flow solution is required. The plot linearly interpolates B at A's physical time within shared coverage. CSV records both parameter sets, source identities and terminal states. The comparison is cached for the session only.

With τ = 0.1 s all nine offset duct particles exited in both meshes, with mean times 2.419 and 2.372 s. With τ = 0.35 s and a = (0, 0, −0.01) m/s² all nine hit walls. Analytical tests verified settling from rest and rejected out-of-plane accelerations on a planar field. Chromium kept the last comparison after rejecting a step budget overflow, exported the changed acceleration and returned to passive tracing.

Result scales have their own layout area. At widths up to 600 CSS pixels or heights up to 145 pixels the scale moves below the graphics, from low on the left to high on the right. Contour markers use the same unit interval in either orientation. Chromium checked the offset duct with the particle marker at the outlet and the colour bar separated from the canvas at five window sizes between 560 × 650 and 1440 × 900.

[Personal optical media](design-review/project-dispersion.png) accept 2–4096 increasing wavelength (nm) and real refractive index pairs alongside optional engineering constants. Studio library exchange retains the source and conditions. Assignment embeds the table and provenance, with linear interpolation and no extrapolation. The browser test changes the personal record, compares both curves and applies the original snapshot directly. The independent native test deletes the personal entry, reopens the project and measures normal-incidence transmission at 550 nm between two samples. With 40,000 packets it obtains 0.93295 versus 0.93278 from Fresnel at n = 1.7. The table is synthetic test data.

[Personal optical cards](design-review/library-spectra-card.png) can add separately sourced absorption or imaginary index and scattering tables to the real refractive index. Studio library exchange retains the original wavelengths, units and sources. The applicable interval is the intersection of the tables. Applying a card copies the tables into an editable optical domain. A Study supplies background absorption. The model interpolates κ before converting it to μₐ = 4πκ/λ and uses a separate scattering coefficient μₛ. [COMSOL optical attenuation models](https://doc.comsol.com/6.3/doc/com.comsol.help.roptics/RayOpticsModuleUsersGuide.pdf#page=84) · [IUPAC scattering albedo](https://goldbook.iupac.org/terms/view/14085)

After the library entry was removed, the native 50 mm slab retained μₐ = 10 and 15 m⁻¹ and μₛ = 0 and 8 m⁻¹ at 550 and 650 nm. Its unscattered power fractions were 0.606530660 and 0.317568097, compared with 0.606530660 and 0.316636769 from the direct-beam exponential. The energy balance closed to 5.0 × 10⁻¹⁴ W. Chromium imported, edited and exported the full card, applied different tables, then exported the [original trace coefficients](design-review/library-spectra-archive.png) with both archived sources at widths down to 825 px. The browser replay reused the existing trace.

[Volume scattering](design-review/phase-density.png) adds explicit isotropic and unpolarized Rayleigh laws and an editable common angular density for the spectral bands. A tabulated density interpolates linearly in cosine. The graph, table and CSV use sr⁻¹. Native phase sampling (200,000 samples per law) reproduced the Rayleigh second moment 0.39908 versus 0.4 and the linear test distribution mean 0.19997 versus 0.2. The service test reopened a narrow forward lobe and traced a collimated beam through one scattering length. The browser exported nine original pairs and reopened the same rows and mean cosine. No automatic normalization.

[Prepared project reopen](design-review/reopen-optical-medium.png) restores the native geometry for saved, current scientific assignments on opening a project, retaining the manual CAD edit preference. The action reuses the supervised construct path without a Prepare, mesh, solve or revision change. It skips active attempts, pending builds, running sweeps and restored result views. A fast click on Optical Medium and a second load retained r9 and the phase plot. An archived twin-driver cut returned at 1000 Hz after inspecting Physics at r27. Compact CAD tools now share the graphics options popover with Results.

The [twin-driver opening view](design-review/twin-driver-first-view.png) looks at the projecting pistons and initially hides the outer acoustic sphere. The guide and View menu switch the radiation faces using reviewed 3D boundary selections. Visibility persists after reload without changing the model, mesh or acoustic domain. The switch is unavailable for unresolved selections or an all-radiation exterior. Chromium checked the fresh tutorial, sphere, reload and XY baffle at 1440 × 900 and 1100 × 720.

The seventeenth [engineering lesson](design-review/cold-plate-gallery.png) solves stationary water flow and energy transport in a three-passage cold plate. The 12 heated fin faces supply 0.12 W. The editable model excludes conduction inside the metal. A [mid-depth section](design-review/cold-plate-section.png), outlet temperature profile and [mixed outlet analysis](design-review/cold-plate-port.png) use the archived fields. The two 3D meshes (3,535 and 7,883 quadratic tetrahedra) gave outlet flows 4.5224 and 4.5892 × 10⁻⁸ m³/s and mixed temperatures 293.78689 and 293.77686 K. Sensible heat gains were 0.120237 and 0.120090 W. The inlet meets stationary walls, with local flow reversals and temperature undershoots of 0.012 and 0.002 K. The coarser preset ran in 76 s locally. These checks establish neither grid independence nor a conjugate heat transfer model.

For a matching native velocity and temperature field, boundary integrals on an axis-aligned mesh end now include signed flow and flux-weighted temperature. A 3 × 3 Gauss rule integrates P1 or P2 products on straight-sided triangles. Reversed flow is flagged, zero net flux has no mixed temperature, and the report includes the velocity hash. Chromium verified X max, X min, the warning, CSV and HTML. Manager gallery navigation passed at 860 × 540 and 1230 × 690.

### Independent bulk absorption in Ray Tracing

The [loss editor](design-review/optical-loss.png) accepts 2–4096 positive increasing wavelengths in nm and nonnegative μₐ (1/m) or κ with a data source. The single homogeneous medium uses linear interpolation inside the supplied range, including coverage of both automatic window endpoints. For κ the conversion to 4πκ/λ uses the actual band centre after interpolation. Boundary Fresnel calculations still use real n. Optical loss tables are stored in the study, independently of the personal index snapshot. Per-line absorption remains available.

A 100 mm slab with a flat source from 390 to 610 nm and a 400–600 nm window matched the analytic transmitted power at 450 and 550 nm to 5 × 10⁻⁹ relative tolerance for both inputs. Chromium verified repair of an incomplete table without losing the draft, the discrete two-line result of 0.62072767 W and per-band coefficients. Reopening at 1440 × 900 and 1100 × 720 restored the table. Film and spectrum editors share grouping and narrow-panel layout.

Opening Study while the saved geometry is being restored now keeps the pending CAD view. Opening Results still takes precedence. The archived 1000 Hz twin-driver result survived Physics → Results navigation at r27. Properties widths 326 and 249 CSS px showed no horizontal overflow on the optical loss form.

### Volume isosurfaces

Results extracts shaded levels of a verified nodal scalar on tetrahedra. Choose the level in native field units. The colour scale uses the volume extrema and the outline provides spatial context. The extractor keeps disconnected domains separate, counts coincident shared faces once and excludes constant fields and levels outside the open nodal range. Quadratic elements use eight linear subcells through the midside nodes. The displayed area is approximate. It excludes zero-area contacts and constant plateaus.

The [cold-plate isotherm](design-review/cold-plate-isotherm.png) at 293.6 K covered 315.960 and 320.863 mm² on the two archived meshes. Chromium rejected an out-of-range edit, exported 5,714 triangles on the first mesh, saved the plot to project history, switched to the exterior and restored the saved level. CSV integration reproduced the area. A stationary temperature plot now resolves the primary T field to the native temperature record with matching units, mesh and field digest. The tutorial explains how to compare both isotherms.

On a fixed mesh, up to three distinct levels share the same plot, scale and archive. Each level retains its own facet count and area, and CSV identifies each facet's level and original field and mesh checksums. The exact linear tetrahedron check recovers the analytical intersection coordinates and areas. The archived cold plate gave 269.614, 392.401 and 165.020 mm² at 293.45, 293.85 and 294.30 K. Combined extraction reproduced each standalone level's facets. Chromium rejected a duplicate level, exported the [annotated figure](design-review/cold-plate-isotherms-figure.png) and CSV, saved the named plot and [reopened all levels](design-review/cold-plate-isotherms.png) at 825 pixels after switching to a cut and reloading. No new solve was submitted. The view uses one nodal scalar and opaque surfaces. Differently sourced layers and independent opacity are open.

### Thermal contact across a paired assembly

Form Assembly supports stationary and transient solid heat transfer across distinct pairs of complete Cartesian rectangular faces or straight planar and meridional edges. Definitions exposes the two sides and the areal thermal resistance in m²·K/W for each contact. Native Elmer mortar constraints apply the signed temperature jump while the meshes keep separate node identities. The worker verifies the cell-domain connectivity before publishing. Results retains both mean temperatures, the contact measure, signed heat flux and rate, and native archive and temperature checksums in the CSV. Planar heat rate is per metre of extrusion. Meridional contact integrates both temperatures with 2πr and reports watts for the full revolution. Partial overlap and curved CAD edges remain open. [ElmerSolver manual](https://ftp.csc.fi/pub/org/net/CSC/software/elmer/doc/ElmerSolverManual.pdf)

The two-material analytical case at 0.1 m²·K/W gave side temperatures 327.391304 and 301.304348 K in both Cartesian 2D and 3D. The heat flux is 260.869565 W/m². The Clamped cold rail joint uses original parameterized CAD with a drilled aluminium spreader and a forked copper adapter around a connector relief. On the same 1,426-element mesh, halving the resistance from 0.0002 to 0.0001 m²·K/W changed the heat rate from 803.300 to 1,072.720 W/m and the temperature jump from 20.0825 to 13.4090 K. Source and sink reactions agreed with the contact rate within 0.2%. The single-body and zero-resistance assembly checks remain covered by the existing regression.

Chromium exercised the two CAD sides, nonnegative resistance validation with draft recovery, archived CSV and the centreline temperature lesson at 825 pixels. Tk displayed the actual native result thumbnail in the compact gallery. [Contact editor](design-review/thermal-contact-editor.png) · [Contact results](design-review/thermal-contact-results.png) · [Tutorial gallery](design-review/thermal-contact-gallery.png)

In a three-layer 3D assembly, the unheated middle layer conducts through two independent contacts. At a 40 K total temperature difference, the two contact jumps are 4.9994 K and 15.0001 K. Both rates agree with the 1 W series-resistance model within 0.00012 W. The native end reactions give 0.999995 W on each side with opposite signs. Chromium selected the exact source and destination faces for each named pair, then exported both rows from [the thermal contact report](design-review/multiple-thermal-contacts.png).

The same assembly starts a transient from the sealed stationary temperature without remeshing. Matching boundary ramps and volumetric heating raise the field at 2 K/s. The saved frames at 1 and 2 s retained both contact jumps and heat rates. At 2 s the net clamp reaction was below 10⁻¹² W in magnitude. Chromium kept the selected pair while changing frames and confirmed that each [contact report](design-review/transient-thermal-contacts.png) exported its own time and temperature checksum. The one-pass transient evidence uses Elmer's native solver iteration records when no segregated coupling iterations are emitted.

The concentric joint at 30 mm radius gave 45.35786756 W for a 40 K clamp difference, against 45.35786726 W from two logarithmic solid resistances and the areal joint resistance. An axial annular joint gave 14.78396543 W, matching the series-resistance solution. The external native heat reactions verified both rates and conservation independently. An archived stationary restart of the radial model warmed both sides by 2 K/s while preserving the 18.047322 K jump and the rate. Chromium switched between the stationary and transient archives, changed the retained time, and exported the revolved area, W and frame-specific temperature checksums at 825 pixels. [Revolved contact results](design-review/annular-thermal-contact.png)

### Bulk Joule heating through a thermal joint

Stationary Electric Currents and Heat Transfer in Solids couple on both independently meshed sides of a complete matching pair. In the bulk-only benchmark, the potential is continuous and the thermal jump is calculated from the authored thermal resistance. [Paired editor](design-review/p3d-paired-joule-editor.png)

The 10 and 20 mm conductors give the analytical 0.75 K contact jump with 2 V across both conductors and 0.002 m²·K/W at the joint. Their exterior reactions and integrated native heat generation balance at 20 W/m in plane and 3.141593 W for the complete annulus. The independently meshed 3D test gives 0.199998987 W for both totals. Its contact transmits 0.037500382 W against the analytical 0.0375 W. The voltage and temperature throughout both bodies agree with the analytical profiles within 2 mV and 1.5 mK. Chromium opened the 3D result at 825 pixels and exported the [native domain heat](design-review/p3d-paired-joule-bulk-results.png) and [joint transfer](design-review/p3d-paired-joule-contact-results.png) with their original field, mesh and solution checksums.

The paired model also runs transient heat conduction on the same meshes with DC potential recomputed at each time step. The three restart benchmarks raise both prescribed temperatures by 2 K/s and add the corresponding volumetric heat storage. The original contact jumps and bulk generation persist through the two saved BDF2 outputs. The largest deviation from the stationary field plus the uniform temperature increment is 0.24 nK. At 2 s the annular standoff transmits 0.589048623 W and the bulk generates 3.141592654 W. Results uses the original field and time in each export. Chromium switched between the stationary run and two saved times at 825 pixels, then checked each CSV against the [retained bulk heat](design-review/p3d-paired-joule-startup-heat.png) and [contact temperature](design-review/p3d-paired-joule-startup-joint.png) checksums.

### Electrical resistance on paired conductors

Form Assembly supports stationary Electric Currents across complete matching rectangular faces and straight Cartesian or revolved edges. Definitions retains the two boundary selections and a nonnegative areal resistance in Ω·m². A zero value enforces continuous potential. Native Elmer mortar constraints preserve separate meshes and the voltage jump of a finite resistance. A short annular current check identifies the selected solver's angular assembly measure before a meridional solve. Results integrates signed current from the mean voltage jump and classifies the two paired sides as internal in the current balance. [Mortar formulation](https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerSolverManual.pdf#page=51) · [Elmer 26.2.1 current solver](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/StatCurrentSolve.F90)

With 1 V and 0.0015 Ω·m², the planar and spatial controls give 2.857143 A/m and 0.02857143 A. The annular control gives 1.13394670 A and a 0.45118306 V jump across the 30 mm radius interface. The original electrode reactions and independent series resistances agree in all three cases. The planar zero-resistance case restores 0.5 V on both sides without remeshing. A prescribed 50 A/m² at the inner wall of a separate axisymmetric conductor matches the radial logarithmic solution within 10 µV. The axial thermal-contact control still gives 14.78396543 W. Chromium checked negative-input feedback, both CAD sides and both CSV files with the native potential checksum at 825 px. [Contact editor](design-review/p3d-electrical-contact-editor.png) · [Archived current](design-review/p3d-electrical-contact-results.png)

The pinned portable and local system Elmer now both give 1.13394670 A at the annular contact and opposite terminal reactions at the same full-revolution current. Their raw reaction conventions differ by 2π. Chromium reopened the corrected portable archive at 825 px and exported its native potential, interface power and side currents. Earlier finite-resistance meridional archives computed with the portable solver need a fresh solve with the corrected normalization. Their original fields and provenance remain available. [Portable annular result](design-review/p3d-portable-revolved-current.png)

Results also integrates contact Joule loss from the squared local voltage jump divided by areal resistance. Native quadrature points on the finer contact mesh sample the potential on the opposing body. The original potential checksum stays attached to the quantity. For the uniform-jump controls, loss is 1.224490 W/m in plane, 0.511618 W in the annulus and 0.012245 W in 3D. A manufactured linear jump on the original planar pair gives 1.0986667 W/m. Squaring the mean jump of that profile would give 1.0666667 W/m. Chromium opened the preserved annular project and exported [contact power](design-review/p3d-electrical-contact-power.png) in watts without another solve. The bulk current balance retains its separate volume dissipation.

### Heat generated at a resistive electrical joint

A stationary serial planar assembly can transfer its contact losses to Heat Transfer in Solids. Elmer first computes the potential on both original contact traces with temperature-independent electrical conductivity. Studio integrates the local squared voltage jump divided by areal resistance, then applies equal shares of the normalized heat-flux table to the two edges. Thermal resistance still controls heat transmitted across the same interface. The final evidence verifies the transferred profile against the native potential and, for the prescribed-temperature controls, balances exterior reactions against the combined volumetric and interface dissipation.

The 2 V control dissipates 4.897959 W/m at the joint and 6.530612 W/m in the volumes. The exterior reactions are 1.964286 and 9.464286 W/m, with a combined imbalance below 2.2 × 10⁻¹¹ W/m. Planar prescribed potential also accepts Cartesian coordinates. With a bilinear potential, contact heating varies along the edge from approximately 490 to 1102 W/m². The interface integral is 7.780182 W/m against an analytical 7.755102 W/m on the 2.5 mm mesh. Combined outward heat is 26.601336 W/m, within 0.01% of the analytical value. The solved heat balances to 0.000210 W/m. Chromium exported the flux split, balance and original predictor, potential, profile and mesh checksums at 825 px. [Uniform contact heating](design-review/p3d-resistive-joule-uniform.png) · [Graded contact heating](design-review/p3d-resistive-joule-graded.png)

The stationary meridional route integrates contact dissipation with the full `2πr` measure. The annular axial joint gives 0.769369629 W of interface heat and 1.795195802 W total outward, within 1.3 × 10⁻¹¹ W of the summed heat sources. The cylindrical radial joint gives 2.046470 W of interface heat and 4.535787 W total outward. The logarithmic radial resistance model verifies the latter within 0.005%. The volume heat recovered from nodal samples accounts for the 0.000921 W reported balance residual. Both controls ran on the checksum-pinned portable Elmer. Chromium verified the full-revolution label and CSV watts on the original axial archive at 825 px. [Full-revolution contact heat](design-review/p3d-revolved-resistive-joule.png)

Definitions lets the engineer send a prescribed fraction of the contact heat to the source side. The default is one half. Changing the fraction to 0.25 on the original planar mesh leaves the potential and total heat generation at the joint unchanged. The source and destination receive 1.224490 and 3.673469 W/m. The exterior reactions follow the analytical thermal conductance model at 1.505102 and 9.923469 W/m. Chromium rejected an input above one, restored the saved field and exported both applied rates and the fraction at 825 px. [Pair editor](design-review/p3d-contact-partition-editor.png) · [Partitioned heat](design-review/p3d-contact-partition-results.png)

A time-dependent section study can start with the archived stationary temperature and an unchanged electrical drive. The electrical predictor supplies the contact load, and each retained BDF2 frame verifies the native potential. In the 2D control, both saved times retain 4.897959 W/m of contact heat. The complete temperature field at 1 and 2 s follows the analytical 2 K/s rise within 1.4 × 10⁻¹² K. Chromium selected both frames and verified their original potential checksums and SI times in the CSV at 825 px. Preflight identifies an incompatible time-dependent electrical drive. [Transient contact heat](design-review/p3d-transient-resistive-joule.png)

### Boundary heat monitors at solver steps

Study records native signed reactions for up to four exterior prescribed-temperature conditions on a fixed planar, meridional or 3D transient Elmer heat study. The monitor groups must have disjoint mesh nodes. A symmetry-axis edge has zero revolved area and cannot be selected. Heat leaving the model is positive. The unit is W for a full revolution or a 3D body and W/m in planar models. Results and reports integrate from the first recorded solver time and retain the native history checksum. A monitor point opens a 3D field only when its time coincides with an archived field frame. [Elmer SaveScalars boundary reaction example](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/tests/radiation2d_spectral/case.sif)

The analytical planar slab gave 15 W/m on each face with opposite signs. The native 3D regression recorded 12 solver steps with three VTU frames and converged to −0.4 and +0.4 W. Chromium submitted and reopened a 16-step variant with four VTU frames and checked the 32 CSV readings, the solver-step cursor and restored analysis at 825 pixels. Cumulative outward heat at the hot boundary was −3.01058 J over the recorded 0.5–8 s window. The provisional live chart was not observed in this short browser run. Adaptive and parallel heat monitoring remain open. [Study settings](design-review/boundary-heat-setup.png) · [Archived analysis](design-review/boundary-heat-analysis.png)

The annular conduction control at radii 20 and 30 mm recorded 12 BDF steps and three VTU frames. A 10 K radial difference gives an analytical rate of 30.992483356 W. Elmer reports 30.992483405 W leaving the cold wall and the opposite rate at the hot wall. Finalization verifies the native reactions at each retained field. Chromium reopened the saved analysis and checked the 24 history rows, integrated energy in J, the full-revolution flag in CSV and field access only at retained times. [Annular study](design-review/annular-heat-monitor-study.png) · [Annular heat history](design-review/annular-heat-monitor-analysis.png)

### Tutorial steps alongside the active editor

The [step menu](design-review/lesson-step.png) shows the first unchecked step, allows browsing and checking individual instructions, and includes the expected result. Both it and the full docked guide read the same project progress by exact instruction text. Chromium at 1100 × 720 verified browsing ahead without completion, returning to the first unchecked step, dismissing with Escape without changing the displayed result, restoring after reload and clearing the mark in the docked guide. These marks are learner notes, independent of the model revision.

### Differential thermal flexure

The eighteenth [engineering tutorial](design-review/flexure-gallery.png) combines heat transfer and small-strain elasticity on a slotted 3D positioning finger. A parametric work plane, Boolean slot and thickness extrusion define the aluminium part. The two prescribed rail temperatures differ by 40 K. The rear clamp restrains motion. The [temperature view](design-review/thermal-flexure.png) uses the verified displacement on the same mesh at 60× with a reference outline. The gallery thumbnail shows a mid-plane section of the native solution at the same scale.

Stationary solutions on 2,123 and 3,979 quadratic tetrahedra gave 313.147 and 313.134 K at (34, 0, 1) mm, within 0.02 K of the symmetry value. Y drift was −65.290 and −65.222 µm and X drift was 16.018 and 16.005 µm. The refinement check concerns displacements only. Sharp corner stress extrema are mesh-sensitive. Both rail profiles and the nose probe passed on the archived datasets. Chromium checked the deformed view and analysis shortcuts. Short stacked reports align at the top of the dock and point values can use the chart's engineering prefix alongside the original table in SI. Manager navigation passed at 860 × 540 and 1230 × 690.

### Empirical outlet recovery

The [recovery chart](design-review/particle-recovery.png) uses exact outlet events from saved particle tracks, optionally alongside a replay on the same velocity field. Time since release and simulation time are distinct. Pulse selection sets the denominator. Outlet filtering changes only the numerator. Arrival quantiles condition on positive-weight exits. Ties make one jump and each series stops at its last observed time. Export includes both motion configurations and run provenance. The binned RTD remains available.

The offset duct gave 2/9 inertial exits and 9/9 passive exits. The last arrivals occurred at 2.461595 and 2.835837 s. Chromium checked event-to-trajectory navigation from a zoomed view, marker visibility, restored axis and expanded chart. Fit applies once on explicit off-screen selection. The original archive remains unchanged. Multiple pulses, boundary filtering and unequal weights are checked separately in web/src/recovery.test.mjs.

### Transport through an opening

[Integral and mean](design-review/advective-flow.png) uses the matching archived velocity after checking its field record. Signed volume flow and scalar flux integrate the P1 or P2 product on planar straight-sided triangles, including inclined supporting planes. Orientation follows the volume side and is independent of face winding. The signed concentration mean is undefined at zero net volume flow even when advection carries solute. Diffusion and migration are excluded.

Both SUPG and Galerkin plug-flow tests recovered −10⁻⁷ m³/s and −10⁻⁷ mol/s at the inlet and zero outlet concentration. Chromium verified CSV and HTML against the archived solution. Both cold plate archives passed the temperature regression. See test_port_temperature.py for the oblique face, balanced counterflow and exact integration cases.

### Picking archived faces for integration

The [face picker](design-review/archived-faces.png) reads only the archived solution mesh after field verification. Visible faces and pointer hits share a depth buffer. P2 triangles use four linear display facets. Preview geometry is requested only for boundary selection and is omitted above 24,000 display triangles or 16,000 vertices, or for unsupported cells. The numeric list and the native integration operator remain available. Wide analysis docks keep both 2D and 3D maps alongside the list. Chromium checked direct selection of the outlet, evaluation, opposite view and rotation with the selection retained at 1440 × 900 and 1100 × 720.

### Y-junction gas mixer

The nineteenth [engineering lesson](design-review/gas-mixer-gallery.png) has a parametric splitter, contraction and two square pressure feeds. It couples laminar flow to one passive tracer with SUPG. A uniform inlet-speed trial produced unequal discrete branch rates around the no-slip edges. The authored version uses equal inlet pressures. Branch flows then differed by less than 0.1% on both meshes. The [mid-depth cut](design-review/gas-mixer-cut.png) and gallery preview use the native concentration field.

On 3,101 and 5,977 quadratic tetrahedra the outlet flow was 2.0636 and 2.0707 mL/s. Signed means were 0.050021 and 0.049986 mol/m³. The advective outlet rate was within 0.01% of the incoming rate. Diffusion is excluded from that comparison. Both 81-point mid-depth traverses show incomplete mixing. Line standard deviations near the junction were 0.04501 and 0.04477 mol/m³ and at the outlet 0.02549 and 0.02560 mol/m³. Local numerical excursions outside the feed range occurred on both grids. Do not infer negative physical concentrations. Chromium checked both profiles and both port selections. Manager checked search, steps, expected results and the independent benchmark category.

### Responsive projected fit

An orthographic fit carries the projected width and height across panel changes. Resizing updates the parallel scale without rescanning the mesh. Pan, orbit, manual zoom, local bounds and perspective clear this behaviour. Older saved cameras retain their explicit scale until Fit. Chromium checked a restored oblique mixer surface with 650 × 585 and 520 × 558 graphics canvases. The fitted scales were 0.022157 and 0.026418. A manual zoom to 0.022066 survived widening and Fit returned to the original scale. See web/src/selection.test.mjs.

### Results navigator and analysis transitions

[Add result](design-review/result-navigator.png) opens the Results tree in the left dock. It uses the same archive addresses and native quantity catalogue as Properties. The list reads only the selected field and checks frame, project revision, artifact, mesh and quantity before enabling actions. Profile, distribution, domain or boundary integral and probe editors open directly. Saved specifications retain their own source, independent of the active plot. A pending analysis change can save the current one and open the requested one in sequence. Failure leaves the original draft in place.

Chromium at 1440 × 900 and 1100 × 720 plotted the X velocity component, evaluated and renamed its profile, opened a concentration distribution, checked Save and open and reopened the profile from the updated tree. The analysis dock takes 40% of the default central split while active and leaves custom layouts alone. The 106 web tests include layout and manual size retention. General expression datasets, independently composed plots and report hierarchies remain open.

### Oblique region emitters

The [region editor](design-review/oblique-emitter.png) shows the origin, span and a symbolic emission direction on the reviewed CAD projection. A separate sketch offers four projections, centre coordinates and the length, area or volume of the source. Near-dependent edges trigger a warning. Unsupported expressions wait for a verified SI evaluation. Display does not establish containment.

With 64,000 packets per run, collimated light from a tilted line and parallelogram in an index-matched absorbing cube gave 0.401749 and 0.372205 W. Integrating the exponential attenuation over independent uniform edge coordinates gives 0.401373 and 0.371849 W. Closure was below 10⁻¹⁰ W. Chromium checked a plane, reducing it to a line, collinear edges and a zero direction. See test_optical.py::test_oblique_region and web/src/emitter.test.mjs.

### Calibrated detector spectra

[Detector signal](design-review/detector-calibration.png) uses raw surface crossings from the selected archived detector. A saved, sourced table gives transmission, responsivity or external quantum efficiency. Integrated bands require explicit centre approximation and coverage through both edges. The estimate requires at least four resolved optical batches. It excludes calibration uncertainty and nonlinear response.

In test_optical.py::test_two_lines the 450 and 650 nm contributions gave 0.284145533 A against 0.28414553294 A by exponential attenuation. The service reopened the saved calibration and evaluated transmission and quantum efficiency. test_detector_band_covariance checks cancellation of opposite weighted deviations and replacement of earlier detector weights. Chromium at 1440 × 900 and 1100 × 720 checked range recovery, contributions and CSV, HTML and JSON exports.

### Detector power optimization

[Study settings](design-review/optical-search.png) drive the existing native golden-section search or bounded Nelder–Mead for up to four direct global parameters. Reviewed native CAD stays fixed. Search trials use the same seed and four optical batches each. The [history and final trace](design-review/optical-trials.png) distinguish parameter tolerance from budget exhaustion. The project retains its starting values. No global minimum or noise-independent optimum is implied.

The offset LED light guide exercise targets 0.50 W. Starting at 0.94 or 0.85, 15 trials of 4000 packets per line selected a reflectance of 0.9121506. The full two-line trace gave 0.500546 W with optical SE 0.000322 W. Applying the selected value and running a new ordinary trace with seed 4567 gave 0.500752 W with SE 0.000442 W. Both runs reopened. The two-parameter source check exhausts three trials and verifies the emitted power at the selected design. See test_engineering_tutorials.py::test_guide_design and test_optical.py::test_detector_simplex_limit.

### Compact workspace and geometry return

The exposed tab of a dock group remains active after restart and a change to single-pane mode. [Light guide at 860 × 610](design-review/compact-guide.png) shows the last exercise with earlier steps retained. Changing an instruction invalidates the matching check only. The mixer, cold plate, offset bend and LED duct open in plan to expose the passages. Saved cameras retain priority. Going from a standalone optical report to Study now resumes the prepared geometry, including a transfer in progress. Chromium checked both the tree and Configure solver at 1440 × 900 and 1100 × 720.

### Surface photochemistry

Pick exterior boundaries in the archived surface view or power table. [Surface amount](design-review/film-amount.png) integrates absorbed photon counts using a spatially applicable yield and species share across the archived spectrum. The [error layer](design-review/film-error.png) shows optical batch error only. Reaction kinetics, depletion, transport and uncertainty in supplied coefficients are excluded. Area and amount totals use all selected faces, even above the 24,000-triangle map and geometry CSV limit.

In test_optical.py::test_static_exposure a two-second monochromatic exposure through an absorbing slab gives 3.075232 × 10⁻⁷ mol on the coated exit. A second side contributes area but no absorption. Chromium rejected an absent boundary, retained input, restored a rotated error map pixel-for-pixel on reload and exported JSON, HTML and all 60 triangles. The independently summed CSV integral agreed with the analytical value within 5 × 10⁻⁹ relative.

### Rebinding exterior faces after a parameter change

[Review of a translated group](design-review/review-translated.png) shows the displacement, draft IDs and picks on the rebuilt model. The suggestion needs one common translation, matching owner IDs, face and edge bounds and measures, and matching adjacent face signatures. It is a heuristic. Repeated or changed patterns can have no candidate. Apply input is required for every invalidated assignment.

Chromium reopened a prepared cavity at r28, reviewed groups of 16, 4, 1 and 1 faces and saved r29–32 without rebuilding between assignments. The client retains picking for the same prepared inventory and displayed scene over consecutive scientific saves. CAD edits still need a fresh build. See test_handoff.py for ambiguous groups, changed areas and partition regressions.

### Faceted light concentrator

The [Manager gallery](design-review/solar-gallery.png) has 20 engineering lessons alongside separate verification models. Its concentrator thumbnail uses the native voxel section with packet paths. The editable model cuts a receiver out of the air above 16 chords of a parabola. Transfer the detector boundary to [surface photochemistry](design-review/solar-coating.png) to evaluate absorption on the active underside. The tutorial supplies example coefficients and asks for confirmation of the physical spectrum.

test_engineering_tutorials.py::test_solar_trough solves the two-line case twice and reopens the initial result. Independent integration over the unshadowed aperture gives 1.08691 W at 22 mm and 0.78224 W at 25 mm. Native traces gave 1.08868 and 0.78341 W with standard errors near 0.00249 W. The energy residual stayed below 10⁻¹³ W. Chromium opened r26 from r32 and evaluated 4.7511 µmol after 10 s, compared with 4.7428 µmol from the aperture integral. The strip is opaque and the synthetic coating does not change the field. Manager search, lesson steps and separation from benchmarks were checked at 1230 × 690 and 860 × 540.

### Exposure from an archived optical grid

[Grid exposure](design-review/grid-exposure.png) uses the dose engine with a fixed field and at least four resolved batches. Choose fluence or absorbed energy density, set duration and select the full spectrum or one band. Threshold coverage compares individual voxel means with the cutoff. The histogram and coverage include voids. The cutoff affects the map only. Profile, slab and grid totals use the unfiltered volume. Optical standard errors preserve correlations within each batch.

test_optical.py::test_two_lines compares the 15 s fluence with integrated exponential attenuation in ten voxels and the absorbed energy with 5.68909 J. Chromium checked coverage of 40% at 30000 J/m² and 50% at 140000 J/m³ on the 450 nm line, three CSV exports and persistence at 1440 × 900 and 1000 × 680. See opticalGrid.test.mjs for all three orientations and equality at the cutoff.

### Plane-wave scattering

Select Spherical Wave Radiation on a closed outer sphere and set a Cartesian propagation direction and positive peak pressure. A single homogeneous 3D fluid domain is required. Rigid obstacles use the default wall. The archived incident phasor uses zero phase at the origin and exp(+iωt). [Scattered level](design-review/scattered-level.png) subtracts the incident wave from total pressure at native nodes before computing RMS relative to 20 µPa. [Exterior patterns](design-review/scattered-pattern.png) remove the incident field at quadrature points on the selected sphere, apply the outgoing condition and integrate the complex field at finite distance.

test_sphere.py::test_rigid_sphere_scattering compares a rigid sphere of radius 0.1 m with the partial-wave series for a 500 Hz, 2 Pa plane wave along −X. At 2 m, the old linearized surface calculation gave 30.2% and 17.9% relative complex error over four receivers on meshes with 6355 and 14331 nodes. Seven-point quadrature on curved tri6 faces reduced these to 7.08% and 2.37%. Over 73 azimuths, relative L2 errors were 4.23% and 1.40% for magnitude, 4.60% and 1.56% for complex pressure. The finer replay used hmax 75 mm instead of 120 mm. A trial at 110 mm was rejected by mesh quality checks. Check convergence of weak scattered fields and sensitivity to the first-order absorbing sphere.

Chromium at 1366 × 768 checked the incident editor, scattered pressure and level plots, rejected samples inside the sphere, polar cursors, CSV, HTML and saved analysis recall. The shared selection panel omits its own assignment and collapses lists longer than two entries.

### Flow on an arbitrary cut

[Streamlines](design-review/mixer-section.png) and [arrows](design-review/mixer-arrows.png) show velocity tangential to the section on the same linear subcells as the scalar. The first fluid cut defaults to the shortest extent when available. Set the seed line in local U or V coordinates. Use Cut CSV for the original three velocity components at each triangle corner. Coverage is limited to stationary native nodal velocities on the same mesh, including coupled temperature or concentration. Streamline arc length does not measure residence time. Particle tracking uses the spatial velocity field.

Chromium on the archived 3101-element gas mixer showed 12 streams extending through both inlets to the outlet at z = 2 mm and 276 arrows at the same sampling setting. Saving the plot, opening it from Surface and reloading preserved the 12 seeds. The area stayed 349 mm². Tests in experiments/p3b2/test_projection.py cover intersections through existing nodes and coincident separate channels. web/src/flowLines.test.mjs checks tilted sections, out-of-plane vectors and outline exclusion.

### Velocity gradients and field comparisons

Results recovers derivatives from the native velocity in physical coordinates,
including isoparametric quadratic triangles and tetrahedra. At a shared node
the local Jacobian determinant weights incident derivatives. Curl, divergence,
shear rate √(2 S:S) and Q = (Ω:Ω − S:S)/2 use that averaged tensor.
These are recovered nodal estimates, sensitive to corners and wall resolution.
Scope is one fixed Cartesian Elmer region, stationary, up to 150000 simplices.
Signed planar curl is the z component. Spatial curl supports vector magnitude
and signed components. Isosurfaces use the existing linear subcell convention.

Rigid rotation on affine and curved elements recovers twice the angular
velocity, zero shear and Q equal to angular speed squared. A quadratic
profile checks signed shear and a two-element patch checks weighting.
Both native inlet controls check vanishing gradients in uniform flow.
Chromium on the archived offset bend retained the XY section when switching
from curl to Q, then drew Q = 2 s⁻² over 3.99468e-4 m². See design-review/bend-vortex.png
and bend-Q.png. Comparison carries the camera, section and flow settings
within a single undeformed all-domain frame. Isovalues and scalar limits
are excluded. Project, mesh, frame and run changes reset comparison.

### Native cell maps and diagnostics

Cell calculations on the final saved OpenFOAM Foundation fields now
include cell measure, corner edge ratio and recovered velocity derivatives.
The least squares fit uses inverse squared distances between centres across
shared faces. A second ring is added where the local Gram matrix has a
minimum to maximum eigenvalue ratio ≤ 1e-8. If any cell still fails, the
whole derivative group is omitted. These are one-sided at walls, independent
of solver gradient schemes. They do not evaluate wall shear stress.
On both 13 and 14, the 4000-cell water channel gives relative L² error
0.00497513 against the derivative of the developed parabolic profile
over 80–99 mm excluding the first and last cell rows.

Map in Analysis draws the selected expression with piecewise-constant
values on planar cells or exact coordinate-plane cuts through tetrahedra.
On an exactly coincident face, the positive side owns the polygon.
The legend uses the full field. Save analysis retains quantity, plane,
station or cell locator, edges and palette with the source and query.
Cell map CSV gives original cell IDs and ordered section vertices.
In Chromium, reload restored XZ at Y = 6.1 mm and the shear-rate field.
The polygons summed to 350 mm² for 465 intersections and 1000 mm²
for 4000 planar cells. Locating maximum shear moved to cell 2066.
Worst corner edge ratio selected cell 2323 at 2.4291241.
See design-review/cell-vorticity.png, cell-shear.png and cell-quality.png.

Distribution in Analysis measures the share of the domain in each interval of a native cell expression. Each original cell contributes its whole volume, or its in-plane area for the planar extrusion. A threshold separates strictly lower cells, exact plateaus and strictly higher cells independently of bin boundaries. The saved query retains the expression, interval count and threshold. Exports include the native cell archive and evaluated array checksums. The query applies to the final native output in the selected archived solve.

Independent geometric integration on both Foundation 13 and 14 planar channels reproduced 1,000 mm² and 39.35% below 1 mm/s. The archived Foundation 14 UV cell has 5,942 tetrahedra and 3.126 cm³, with 83.5433% below 2 mm/s. A density threshold at the archived constant assigned the full volume to equality. Chromium checked the histogram, checksummed CSV, illustrated report and reopening at 825 px. [Volume histogram](design-review/native-cell-distribution.png) · [Restored analysis](design-review/native-cell-distribution-compact.png)
Face isolation, oblique cell planes and cell comparisons remain open.

### Reading flow before comparing trajectories

The offset bend lesson now compares the mean inlet speed with the local
axial speed at release. Across the 6 mm square duct at X = 4 mm, Z = 3 mm
the archived 81-point profile reaches 17.68 mm/s on axis. Signed z curl
is −5.63 and +5.13 s⁻¹ at Y = −1.5 and +1.5 mm. The UV cell lesson opens
a native speed map at Z = 3 mm with pressure, shear rate and curl available.
The archived 1410 cut polygons cover 521 mm² and leave the support clear.
Replayed both controls and inspected both lessons in Chromium. See
design-review/flow-cell-passage.png and bend-signed.png.

### Axisymmetric pressure-driven flow

Stationary Elmer Stokes and laminar flow now accept a single meridional
fluid domain, X radial, Y axial, no swirl. Edges on the axis require
Symmetry. Intersecting normal conditions use axis-aligned Cartesian
components. A uniform inlet next to no-slip walls shares corner nodes,
so compare the realised flux. Planar rates are per metre of depth.
Linear edge integrals include the exact 2πr weight on revolution.

In test_meridian.py the 10 mm bore, 80 mm long water pipe at Δp = 0.0256 Pa
gave 7.871 and 7.875 × 10⁻⁸ m³/s at 0.5 and 0.25 mm mesh sizes. Interior
relative L² velocity errors against Poiseuille with the measured slope
were 0.130 and 0.035%. The revolved outlet integral matched the balance.
The 1 mm/s laminar inlet smoke run is separate from this Stokes benchmark.
Reopened both solutions and checked pressure comparison, mirrored speed
and mL/min CSV in Chromium. See design-review/pipe-balance.png.
Experimental axisymmetric k–ε pipe trials at 5 and 8 m/s oscillated
above the steady tolerance through 800 iterations. Reducing relaxation
in the first case also failed to settle. Stopped these diagnostic runs.
Axisymmetric turbulence remains unavailable.

Time Dependent now runs the same no-swirl meridional formulation in Elmer. The initial radial and axial velocities and pressure are editable. The Stationary and Time Dependent steps retain their settings when switching. Results display signed volume and mass flow and area-mean pressure at each archived time. The linear exterior edges are oriented by their incident triangle and integrated with the full 2πr measure. The symmetry axis contributes zero area. An exterior `Y`-velocity integral recovers the same flow over all saved times on a planar outlet normal to Y.

For the pressure-driven startup from rest, the 0.25 mm mesh gave 3.09419, 4.87679, 5.98755 and 6.68625 × 10⁻⁸ m³/s at 2, 4, 6 and 8 s. Relative L² axial velocity and outlet flow agree with the fully developed Bessel-series solution within 0.31%. The 0.5 mm regression also covers the zero net flow, full ring area, saved integral and restored time settings. [Elmer incompressible flow](https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerModelsManual.pdf#page=25) · [Circular pipe startup solution](https://www.sciencedirect.com/science/article/abs/pii/S0020746204000770)

### Metering sleeve lesson

The 21st engineering tutorial models oil in both relief grooves and the
concentric clearance along a tapered spool. At 12 Pa the 5654 and 12258
triangle runs gave 1.817 and 1.823 mL/min. The 12 mm land accounts for
about 9.30 Pa. Using the pressure gradient over the central 6 mm, the
109-point axial speed profile differs from fully developed annular Stokes
flow by 2.16 and 1.02% in relative L². Replayed both archived mesh sizes
with test_engineering_tutorials.verify_sleeve. Checked the Manager gallery
at two sizes, then the mirrored field and both preset profiles in Chromium.
See design-review/sleeve-mirror.png and sleeve-pressure.png.

The optional startup exercise reuses the refined mesh and 12 Pa supply. The outlet flow rose from 1.06491 mL/min at 2 ms to 1.76818 mL/min at 8 ms, approaching the stationary 1.823 mL/min. The [prescribed tutorial probe](design-review/sleeve-startup-history.png) follows the axial velocity at the centre of the land clearance from 0.92169 to 1.56126 mm/s. Chromium checked the changing boundary values and units, CSV time column and the tutorial plot, then saved and reopened the query at compact width. The native archive leaves solver convergence unclassified for this transient study.

### Switching quantities within a saved run

The VTK worker and canvas now survive field and component changes within
one artifact. Reset field controls and accept the matched field, component,
mesh and frame even when two arrays have the same values. The per-patch
outline uses sorted integer keys. In a local headless Chromium replay on
the 14822-triangle pipe, switching to pressure took 2.20 s (previously
4.46 s) and back to speed 1.32 s (previously 2.94 s). No new worker
started in either transition. These are individual software-rendering
measurements. Hardware GPU acceptance remains open.

### Meridional flow analysis

Recovered gradients use the cylindrical basis (radius, azimuth, axial)
with the hoop term uᵣ/r and its smooth limit on the axis. Azimuthal curl is
positive around +Y by the right-hand rule. On the two saved pipe meshes
the relative L² errors in interior curl reduced from 0.610 to 0.377%
and in shear rate from 0.609 to 0.371% for r < 4.5 mm, 25 < Y < 65 mm.
An incompressible extension fixture checks the hoop term in divergence,
shear and Q. Replayed the sleeve in Chromium with six streamlines across
the land at Y = 18 mm. Only the original meridian has velocity overlays.
See design-review/sleeve-curl.png.

### Axisymmetric linear elasticity and displacement displays

Stationary, isotropic, single-domain small strain with no torsion. Require
an axial restraint and radial regularity on the axis. Elmer xx, yy, zz and
xy in this coordinate system map to radial, axial, hoop and radial–axial
shear. The full orthonormal tensor gives principal and equivalent stresses.
The 10 to 20 mm open cylinder at 3 MPa in test_cylinder.py checks the
[Lamé solution](https://courses.washington.edu/me354a/Thick%20Walled%20Cylinders.pdf#page=4).
On meshes of 1.4 and 0.7 mm the inner mean hoop stress was 5.0083 and
5.0026 MPa against 5 MPa. Checked stress profile, nodal displacement and
both 1× and automatic display coordinates on a separate 1 mm mesh.
The solid rod test exercises symmetry and a sliding axial support.

Results can now select components and invariants before requesting
extrema or opening a profile. The menu order is checked against all
nodal evaluators. Pressure legends and charts use SI prefixes. Planar
and meridional in-plane displacement overlays start face-on, retaining
the original mesh for evaluation. Confirmed hoop stress, reference outline
and scale after reloading in Chromium. Mirroring remains separate from
deformation. See design-review/adapter-hoop.png and adapter-deformed.png.

### Shouldered hydraulic adapter

The 22nd engineering lesson couples a radial wall traverse to a longitudinal
profile of bore expansion. The turned steel section includes a mounting
collar, taper, seal seat and chamfered lip. Open ends, sliding axial datum
and a pressure-only bore isolate barrel compliance. At Y = 12 mm and
6 MPa the two surfaces gave 13.77 and 7.77 MPa hoop stress, compared with
13.69 and 7.69 MPa for a uniform tube. Bore expansion fell from 0.779 µm
at the barrel to 0.578 µm beneath the collar. Both profiles halved at
3 MPa. Checked the two archived runs with test_engineering_tutorials.py,
the lesson controls in Chromium and the Manager gallery at 1230×690 and
860×540. See design-review/adapter-bore.png. The corner stresses do not
qualify the part for service.

### Comparing pressure and voltage profiles

When solution B is selected, pressure and potential are both referenced
to the start of their own path. Positive drop is start value minus local
value. A missing starting sample blocks the comparison. A single solution
still shows the original field. Full coverage and nonzero RMS of A allow
a relative L² difference from the piecewise linear sample interpolants.
No percentage is reported for a zero baseline.

The two sleeve meshes had 109 shared samples and drop differences of
0.003563 Pa at the outlet and 0.02868% in relative L². In Chromium,
selected maximum absolute difference, saved and reopened the B − A chart,
then checked the CSV with start values, source hashes and both profiles.
See design-review/pressure-drop.png. In the archived copper link bias sweep
a 4× voltage drive gave a 4× drop and 300% relative L² difference.

### Common scientific chart readout

On the reopened sleeve comparison in Chromium, hovering at 16 mm read
2.35179 mPa in difference mode. Dragging to 25.333 mm zoomed the sample
range. Escape restored the full range. At 29.667 mm the two-value readout
gave 11.76163 and 11.76358 Pa. Data exports keep original units and sample
locations. See design-review/drop-range.png.

### Computed velocity and species on sections

Both interface orders and both SUPG and Galerkin pass the stationary
manufactured source test on linear triangles in Cartesian and cylindrical
coordinates. See test_meridian_transport.py. The mixed concentration uses
the actual signed normal velocity. The analytic edge integral includes
the cross term of the linear fields and, on revolution, the radius.
Two-way or negligible flow suppresses the mixed value. These are advective
rates, excluding diffusion. Chromium showed six streamlines on the reopened
concentration field. The exported inlet rate was −7.854e−8 mol/s at
4.7124 mL/min and 1 mol/m³. See design-review/transport-ports.png.

### Forced heat convection on sections

A stationary laminar or Stokes velocity now drives Nonisothermal Flow
on a single planar or meridional fluid region. The existing −Z buoyancy
setting remains spatial only. In test_convection.py the nodal temperature
follows 300 + 100y K within 10 µK. Equal conductive rates cancel and
ρCp Q ΔT matches the volume source within 5 ppm on each mesh.
With a single inlet and outlet the comparison opens with both selected.
Chromium at 1240 × 750 showed a 4 K rise and six streamlines on the
temperature plot. See design-review/thermal-ports.png.

### Ribbed oil preheater

The 23rd engineering lesson couples Stokes flow to forced convection in a
48 mm oil jacket with three tapered annular ribs. The heated band spans
28 mm on a 6 mm radius. Its input is 0.264 W. At 8 Pa the mixed return
rose by 2.469 K on 6242 triangles and 2.447 K on 12979 triangles. The
discrepancy between net advected energy and the heater input fell from
0.716% to 0.336%. The comparison neglects conduction through the inlet.
Material properties are constant. No solid conduction is simulated.

Chromium opened both 109-point plots, the mirrored oil passage, streamlines
and boundary filters from the archived model. Manager switched categories
and restored the lesson at 860 × 540. See design-review/cartridge-film.png
and design-review/oil-gallery.png. The preview uses the native temperature.

The port tables now read the selection names in the sealed model. Both
preheater archives returned Oil supply and Oil return with the same IDs.
At 1190 × 720 both tables fit a 270 px content width with all twenty rows
and with only the two ports. Only table headers stick while scrolling.
CSV keeps numeric values and quotes potentially active spreadsheet labels.

The [startup exercise](design-review/oil-preheater-startup.png) starts from oil at 300 K and uses the same 12,979-triangle mesh and temperature-dependent viscosity as the stationary refinement. At 10 s the cartridge probe reads 301.1900 K and the near-return probe reads 300.0326 K. At 60 s the two values reach 301.8715 and 302.2827 K. The volume mean after 60 s is 301.1856 K. Chromium opened step nine of the existing lesson and exported both six-frame traces from the saved archive at 825 px.

### Graphical assignment drafts

The explicit Pick action in the input editor stages target changes in a
compact panel. Escape or Cancel restores the prior selection, text, focus
and scroll. Done changes only the draft. Ordinary graphical preselection
continues to work. On the preheater a canvas pick changed inlet edge 2 to
edge 6 in a draft and kept an incomplete pressure expression. The 3D heat
workflow verified Escape, Clear, Done and the local mesh size before
generating its mesh. See design-review/pick-assignment.png.

The editor now uses the same assignment groups as server preflight. In
the stored heater project, picking the return as a second inlet flagged
Oil return on edge 6 before applying. The thermal default on the same edge
remained informational. Named sets and typed IDs use the same comparison.

### Quality histogram and discrete scale

minSICN on the native mesh uses thirteen classes, including inverted,
invalid and missing values. Each class keeps its colour at zero count.
The Chromium heat replay checked all thirteen swatches against the chart
and the minSICN field on 1179 Tet10 elements. The element size map keeps
its continuous legend. See design-review/mesh-classes.png.

Continuing from the completed heat workflow archive, the restored cut
closed its options automatically. The midpoint and quarter sections gave
300 and 305 K. The cut CSV contained 317668 bytes. Pinning the solution,
opening the mesh and returning to Results retained the comparison.

### Archived profiles with bends

Location > Polyline retains up to 32 intermediate vertices and assigns
additional samples to the longest remaining intervals. The curve uses
cumulative distance and all leg endpoints. Vertex markers, navigation
and exports retain these locations. On the saved heat workflow the 110 mm
path through a 10 mm transverse leg at X = 25 mm gave a mean of
300.454545 K. The maximum error against T = 310 − 200x was 7e−12 K.

VTK's default search tolerance could pick neighbouring tetrahedra. Profiles
and point histories now use a scale-dependent roundoff tolerance and
barycentric P2 evaluation on straight-sided Tri6 and Tet10 cells. They
reject extrapolation outside those cells. Curved cells retain the native
VTK map. Missing values are detected at samples only. See test_polyline.py
and design-review/polyline.png.

### Parametric profiles from archived fields

Use x(s), y(s), z(s) as dimensionless offsets in m, mm or µm about
a fixed origin in metres. The project stores the interval and expressions
alongside the archived field address. The sample table includes s and
cumulative chord distance. For a two-turn helix of radius 4 mm and axial
span 100 mm, the length error fell from 0.129% to 0.0081% on increasing
the count from 33 to 129. The 129 temperatures agree with 310 − 20s K
within 1 µK and the mean is 300 K. See design-review/helix.png.

The first strict pass missed two internal Tet10 locations. A second
bounding-box search on the same mesh now recovers only candidates that
pass the affine geometry, residual and containment checks. A point just
outside a simplex remains unavailable. Curved cells keep the native map.

### Stationary thermal stress in sections

The wizard and Add Physics accept Heat Transfer plus Solid Mechanics with Thermal Expansion in planar and axisymmetric components. The plane selector remains editable after adding heat transfer. One homogeneous isotropic domain, small strain and constant expansion coefficient. With plane strain the tested StressSolve applies thermal strain in the two modelled directions. The equivalent in-plane coefficient is (1 + ν)α. Studio reconstructs σzz = ν(σxx + σyy) − Eα(T − Tref) from sealed run parameters and nodal temperature before calculating stress measures. The original VTU retains the solver's reduced stress output.

Five Elmer controls in test_expansion.py pass. With E = 200 GPa, ν = 0.25 and αΔT = 0.0001 the free 10 mm span extends by 1 µm in plane stress and in a meridian, by 1.25 µm in plane strain with σzz = −20 MPa. Full restraint gives −40 MPa on all three normal components. Checks include reopened archives, von Mises statistics and a 33-point diagonal profile.

### Comparison across the slotted flexure

The Rail expansion preset follows both rails through solid material. On two archived meshes the axial displacements at X = 27 mm were 22.99 and 22.97 µm on the heated side and 2.650 and 2.645 µm on the cooler side. All 157 samples were supported. The lesson identifies the controls by their visible labels. In Chromium the panel now opens on the whole trace at 1440 × 900 docked and maximized and 855 × 560 maximized. Method and statistics remain below. See design-review/rail-expansion.png.

### Dilute ion migration on sections

A stationary Current Distribution and Diluted Species pair admits Nernst–Planck drift from the computed electrolyte potential in one planar or revolved electrolyte. Prescribe potential and concentration on matching edges. No concentration feedback, advection, reaction or moving electrodes in this route. Both interface orders tested.

On a 1 mm, 50 mV axial gradient at 298.15 K the analytical concentration is 1 + expm1(Pe y/L) / expm1(Pe), with Pe = −zFΔφ/(RT). With z = +1 and −2 the peak absolute errors at 921 nodes were 9.33e−8 and 5.07e−7 mol/m³ in the plane, 1.20e−7 and 6.58e−7 mol/m³ in the meridian. Tests also cover assignment admission and archive reopening.

### Archived ion flux vectors

For one stationary migrating species in a supporting electrolyte, Studio combines the native concentration flux with −zDFc∇φ/(RT) at the nodes. The sealed model supplies coefficients, the sealed solution supplies concentration and gradient. Fixed single-domain meshes only. Nodal interpolation does not establish a conservative integrated rate. Missing metadata hides this analysis. See design-review/ion-flux.png.

All nine tests in test_ions.py pass. Six axial traverses at 65 points verify both signed contributions and their sum for z = +1 and −2 on tetrahedra, planar triangles and meridional triangles. Worst relative deviation from the exact constant through-flux was 0.034%. The browser also plotted an older archived solution in µmol/(m²·s) without solving again.

### Parameter edits and mesh reuse

Construction identity now tracks direct and transitive global parameter references in geometry and mesh properties separately. The initial ordered parameter rows preserve existing component and support identities. Evaluations use the live table. A change to sizing disqualifies the previous mesh. A geometry change requires a new build. The native topology, component, kernel, order, mesh settings, revision and archive checks still apply. The regression in test_parameter_reuse.py covers an indirect width, an indirect mesh size, the original and refined meshes, a reopened project and a new temperature result after editing only a load.

### Engineering tutorial 24 · Hourglass migration cell

The editable revolved electrolyte has two stepped reservoirs, seats, tapered transitions and a parameterized metering aperture. Diffusion opposes migration. Four profiles show concentration, total axial flux and the individual contributions. The Manager image uses the computed concentration field, mirrored for display. Review images are design-review/ion-gallery.png and design-review/ion-throat.png.

At 50 mV the centre flux changed from 2.642104 to 2.642129 µmol/(m²·s) on 2886 and 6627 triangles. With 10 mV on the second mesh it was −0.698484 µmol/(m²·s). Along 121 axial samples, the maximum deviation from c = 1 + expm1(Fφ/RT)/expm1(FΔφ/RT) was 6.35e−6 mol/m³ or less. The analytical check assumes constant conductivity, fixed reservoirs and insulating sidewalls. Archived plots independently retained the higher bias after changing the model. The physical model excludes advection, electrode kinetics, space charge and conductivity feedback.

### Coordinate editing and linked profile cursor

The Analysis editor and quick probe share metre, millimetre and micrometre input. Coordinate display units do not rescale archived data or the independent expression offsets of a parametric curve. Polylines accept insertion before the first turn and reversal of all vertices. A Chromium replay changed units twice, inserted and removed vertices, reversed the path twice and re-evaluated an archived heat solution. The SI CSV was byte-identical to the original.

The Project path switch overlays the sampled path and current point on the matching undeformed field view. It compares project, revision, run, archive, mesh, study and frame, and leaves out segments across missing samples. Projection through hidden geometry is intentional and has no depth meaning. No new render command is sent for cursor movement. In the archived hourglass cell the three projected Y positions were 492.65, 381.70 and 270.75 px for 0, 1.2 and 2.4 mm. The switch and a dataset change both removed the projection. See design-review/profile-locator.png.

### Solid electrode and electrolyte across a 3D STEP interface

Stationary Current Distribution solves separate potentials on the metal and electrolyte of a conforming two-body STEP assembly. Assign Internal Electrode Surface to the full common interface. Both phase current densities use the original Elmer nodal vectors. Results keeps the phase selection through plots, sections, samples and boundary integration. Positive outward current is measured from the phase selected, so a shared face has opposite signs for the two phases.

For the 0.3 V, 70 mm² Butler–Volmer cell, Elmer reported 10.85864747 mA on the internal face. The independent series resistance and kinetics equations give 10.85864748 mA. Both terminal reactions match the shared current, and both spatial potential profiles meet a 0.2 µV absolute tolerance. The two outward integrations on the same archived face give +10.85864749 and −10.85864747 mA. [Chromium Results](design-review/spatial-step-electrode.png) reopened the solved solid current and its interface integration. The qualified 3D route is stationary with one solid and one electrolyte.

### Full electrochemical heating in a conforming electrode stack

The stack heating option uses each phase's electric current and potential gradient for bulk Joule heating. The interface adds irreversible activation heat from the current density and overpotential. Both phases share a continuous temperature on the conforming mesh. The damped outer iteration appears in Study and remains editable. The scope is stationary, Cartesian, with constant electrical conductivity and linear or Butler–Volmer interface kinetics without a resistive film or thermal feedback into kinetics.

The heated STEP control reused the mesh of the 0.3 V electrical solution. The solid and electrolyte produce 1.684432 and 0.421108 mW. Interface activation contributes 1.152055 mW. Their sum, 3.257594 mW, matches both electrical input and native heat removal at the two 293.15 K clamps. The peak temperature is 293.176248 K. The largest nodal difference from the independent piecewise conduction solution with the interface flux jump is below 10⁻⁸ K. [Results](design-review/spatial-heated-stack.png) shows all three heat sources and the native cooling reaction on the original archived revision.

The editable [cooled electrochemical coupon lesson](design-review/cooled-coupon-gallery.png) uses a wider electrolyte chamber above a centered coupon. Two Elmer runs on the same 923-tetrahedron mesh gave 18.45596 and 11.93596 mA at 220 and 160 mV. Electrical input, the integrated source terms and the cooling reaction match at 4.060920 and 1.910004 mW. The peak rises are 21.43 and 10.49 mK. The [Workbench replay](design-review/cooled-coupon-profile.png) opens the original through-thickness temperature profile and heat budget. The lesson covers fixed-temperature clamps, insulated side boundaries and constant illustrative material properties.

### Stationary electrochemical heating in revolved electrolytes

ModelPDE for current distribution with heat transfer uses radius in its conductivity, prescribed flux, source and Robin coefficient. The projection uses physical conductivity. The axial cylinder tests in `test_ech.py` check full electrode current, Joule density and temperature with and without activation heat. At 1.5 V the 5 mm radius cylinder carried 0.203742 A and reached 329.964 K including activation heat or 321.189 K with electrolyte heat alone.

With concentric 1 and 4 mm electrodes at 293.15 K, height 2 mm and 100 mV bias, radial conduction gave 3.047253 mA. Against the logarithmic potential solution the maximum error in r|J| was 0.134% and the maximum temperature discrepancy was 0.0027% of the peak rise. These cases use constant properties and a fixed Butler–Volmer reference temperature. They do not verify thermal feedback into kinetics.

### Saved analysis variants

Reports can save an evaluated query to the project. The empty list no longer occupies plot width. Save a copy in the editor gives the current configuration a new identity. Selecting another query while editing offers save, discard or continued editing. The archived hourglass cell was used in Chromium at 1440 × 900 to save the original profile, duplicate it, edit the name, stay in the editor, then save and [reopen the original](design-review/saved-variants.png) against revision 22.

### Engineering tutorial 25 · Twin-land electrode jacket

[Gallery](design-review/sleeve-gallery.png) and [linked loss profile](design-review/sleeve-cell.png) use the solved meridional section. The anode has tapered shoulders, bevels and two lands. The sleeve is an isothermal reference. The conductive heat interface represents a motionless bath. Kinetics use a fixed reference temperature.

The 3204 and 6854 element models gave 0.637272 and 0.637265 A. At radius 4 mm and height 4 mm the Joule density changed from 1.08075 to 1.08062 MW/m³. At the inner wall the land centre reached 300.025 K and the waist reached 300.075 K. Disabling activation heat on the same mesh gave 299.192 and 299.320 K with unchanged current. The script checks both archived and active data. Chromium exercised all four presets and the projected cursor. Manager selection, steps, expected results and category changes were exercised at 1230 × 690 and 860 × 540.

### Archived heat and electrolyte fluxes

Results exposes projected Elmer heat flux and electrolyte current density in stationary single-domain solutions when the native vector is present. Temperature flux excludes advective heat. Data selection and reopening check the vector digest, mesh, solution and frame. The scalar integral remains separate from the outward rate of the full vector. The latter supports exterior line and quadratic edges with one adjacent triangle, including full revolutions, and coplanar supporting faces with straight-sided triangles in 3D. For unsupported topology the scalar result remains available. The direction convention is positive out of the domain.

[Selecting the outer sleeve by maximum radius](design-review/sleeve-power.png) gives 446.1386 mW. The archived CSV gives 0.4461386333584025 W against 0.44608567 W electrical input. With activation heat disabled, the outward rate was 325.8260 mW. The projected outward current was 0.637228 A versus 0.637265 A from the electrode reaction. See test_boundary_rate.py and jacket_balance in test_engineering_tutorials.py.

### Field lines and arrows

Planar and meridional [current-density arrows](design-review/current-arrows.png) and [ion field lines](design-review/ion-lines.png) use verified XY vectors on the same mesh as the selected component or magnitude. Lines describe field direction, not particle trajectories. Mirroring displays even scalars only. The caption takes the mode and seed axis from the rendered frame. The project plot binds its overlay to the vector checksum. The browser exercised heat, electrolyte current, total ion flux, diffusion and drift on existing solutions and saved and reopened the heat overlay. The native packet test verifies the XY arrays and mirrored exclusions.

### Lesson actions inside the current step

The [procedure popover](design-review/lesson-queries.png) shows presets from the selected Results dataset. A profile evaluates on opening. Boundary integrals still ask for a selection. The current step is restored by matching its full text, independently of completed steps. The original editing path remains in Fields and probes. Chromium at 1440 × 900 and 1040 × 700 checked step retention, a pending title edit, keep/discard choices, the transition from r20 to r21 and opening the selector for sleeve power.

### Electrical intensities, energy and loss from saved potentials

The [bushing field and total energy](design-review/electrical-energy.png) use E = −∇V. Triangles and tetrahedra retain their interpolation order. The common derivative implementation supports scalar and vector fields. Gradients are averaged with local Jacobian weights before applying the constitutive law. An unambiguous positive constant from the sealed solver deck enables D = εE, w = ε|E|²/2, J = σE and Q = σ|E|². For the electric and thermal pair, J and Q also support the archived linear interpolation table described below. Eligibility is restricted to one domain and one stationary potential. Terminal data refer to the 1 V basis. The raw energy and loss projections in some old VTUs contained negative values. The new recovery is independent of those projections and leaves the archive untouched.

The 40 mm dielectric benchmark gave 25 V/m, 8.85419e−10 C/m² and 44.27094 fJ at 1 V. Stored energy matched ½CV². The bushing midspan radial profile differed by at most 0.431% from the long-coax approximation over 61 samples. The whole insulator stored 1.397525 mJ. The copper link dissipated 3133.80 W/m at 20 mV. Run test_electric_recovery.py, test_electrical.py::test_potential and test_electrodes.py::test_revolved_annulus. The latter compares the signed outward flux of the projected current with the electrode reaction in four control modes.

### Conductivity feedback and saved functions

[Bolted copper link](design-review/link-table.png) keeps the original constant-property sweep and adds a comparison at fixed 20 mV. Its illustrative linear σ(T) decreases by 0.4% of the 300 K value per kelvin. The peak falls from 307.25 K to about 307.15 K. The exact check integrates k/σ(T) from 300 K to the local temperature and compares against V(0.020−V)/2 throughout the drilled link. See test_engineering_tutorials.py::test_link_conductivity_lesson.

Stationary electric currents coupled to heat accept a positive piecewise linear table. The material editor lists matching tables with their intervals. Definitions shows saved knots at physical abscissae and includes interior knots in sampled curves. Range edits leave the project clean. The linked result uses temperatures and a literal conductivity table from the same archived solution. Missing or out-of-range temperatures suppress recovery of current and heat from the variable law.

In test_conductivity.py::test_conductivity_feedback the largest observed temperature errors were 0.000015 K in the slab, 0.000194 K in the annulus and 0.00191 K in the block. The current check uses the voltage integral of σ(T(V)) and accounts for radial spreading in the annulus. Reopening the annulus showed 0.320 to 1.281 MW/m³ of Joule loss. Chromium exercised point selection, full-range sampling, return to knots and insertion of the material expression at 1366 × 820.

### Strain from reference-mesh displacement

The [adapter at 6 MPa](design-review/hoop-strain.png) shows the selected radial path, linked sample and field in µε. The recovered hoop strain decreases from 77.89 to 38.70 µε. The first value times 10 mm gives 0.779 µm of radial displacement. The bracket and hot rail offer in-plane and 3D principal profiles. Both tutorial entry points immediately evaluate complete presets. A boundary integral waits for a selection.

The material gradient H is recovered on the original stationary simplex mesh. Linear strain is sym(H) and Green–Lagrange strain adds HᵀH/2. Only the in-plane tensor is inferred for planar geometry. In axial symmetry the third diagonal of H is radial displacement over radius with its regular derivative limit at zero. The measures include thermal expansion. Plots and comparisons retain the identified strain measure. Tables and exports remain dimensionless.

Tests cover rigid rotation, shear, 10% uniaxial extension (0.105 Green–Lagrange strain), the Lamé profile and tensile loading on the axis. Run test_strain.py, test_stretch.py and test_cylinder.py. Archived solutions of the adapter, bracket and two thermal flexure meshes were also evaluated. The hot rail at X = 14 mm gave 923 and 939 µε maximum principal infinitesimal strain.

### Boundary forces and moments

[Bracket, saved origin at the edge centre](design-review/bracket-resultant.png). The force integrates σ·n with an outward normal verified against a single neighbouring element. The moment uses a user-selected reference point. The estimate uses projected stresses and can differ from applied loads and support reactions. Full revolution of a torsion-free solid leaves only axial force, with moment transferred to the requested point. The large-deflection solver is ineligible.

The 5 mm bracket gives −49.90 N along Y against −50 N prescribed. Translating the origin from (0, 0) to (120, 40) mm changes the Z moment from −5.99 to −0.00364 N·m. Chromium verified opening the result from the lesson, editing in mm, saving, reopening and exporting SI columns. The 3D bar under tension and pressure returned ±100 N over 100 mm² and zero moment about the face centre. See test_features.py::test_bar_controls, test_traction.py and test_boundary_rate.py.

For integral queries on stationary simplices, Gauss quadrature uses the archived shape functions and physical Jacobian at each quadrature point. This avoids splitting quadratic edges into chords or interpolating the product of radius and field. At the bracket end the scalar xy integral and traction Y component now agree at −9979.897 N/m. Re-evaluating older archives with the new rule gives 1.398013 mJ for the bushing and 3132.68 W/m for the link. The 3D capacitor still matches ½CV². Mesh refinement remains necessary on strongly curved boundaries.

On a conforming stationary 3D elastic mesh, the domain-side selector evaluates force and moment across a shared CAD face. Every native face triangle is checked against its unique incident tetrahedron on the chosen side. The domain's outward normal defines the sign. The joined STEP coupons give +16 and −16 N on opposite sides of their 4 × 4 mm interface. The moments about the model origin are ±0.032 N·m about Y and ∓0.032 N·m about Z. Shifting the origin to the interface centre leaves moments below 10⁻⁹ N·m. Chromium switched sides, reopened a [saved section analysis](design-review/p3d-interface-stress-results.png) and exported the domain side and original mesh, field and solution digests at 825 pixels.

### Axial magnetic force from archived air-side fields

[Magnetic force analysis](design-review/armature-magnetic-force.png) integrates Maxwell stress on the closed revolved exterior of selected stationary axisymmetric bodies. The reader checks that each physical exterior edge borders current-free air or vacuum and uses the archived flux density from that side. Quadrature uses the quadratic boundary, the outward normal and the full 2πr measure. The result is the signed axial resultant. CSV and reports retain the selected bodies, neighbouring air domains and source checksums. [Maxwell stress and virtual work](https://doc.comsol.com/6.3/doc/com.comsol.help.acdc/acdc_ug_theory.05.76.html)

The archived cup electromagnet gives −1.262252 N on the stepped armature. The independent fixed-current coenergy derivative from 1.9 and 2.1 mm gaps gives −1.271128 N, a 0.70% difference. The half-current lesson recovers one quarter of the force at the same gap. Chromium selected the armature in the tutorial, excluded air from the choices, checked the CSV and reopened the saved query at compact width. The evaluation reused the native air-side solution. The independent coenergy check used two rebuilt geometries with the same materials and current density.

### Linked comparisons of reconstructed fields

[Pressure adapter at two pressures](design-review/strain-comparison.png). Profiles resolve other sealed runs for strain, electric quantities, heat and species fluxes and velocity derivatives. The comparison retains the solver, configuration, component, dimensions, basis, layout and physical units. Discovery reads up to four previous solves per page for recovered fields. Queries load older runs by a stable archive cursor. The strain comparison reproduced the expected 50% change across all 73 locations. Three existing bar solves verified paging without repeats.

Show field opens the corresponding archived quantity from a distribution, integral or point and line analysis. For comparisons each solution has its own button. The point or path follows the displayed run and mesh. Chromium switched between revisions 15 and 17 and restored the first sampled location. The saved bracket moment opened the xy stress field in the viewport and Properties.

### Pressure and mass flow from archived incompressible flow

The [metering sleeve](design-review/dynamic-pressure.png) shows signed supply and return mass flows and the pressure across the land. Select Show all to inspect zero-flow walls. Full CSV includes the density and the selected flow unit. The default archive gives ±26.346 mg/s and 1.091 mPa of dynamic pressure at mid-gap. A second, finer mesh gave 26.43 mg/s. A profile of nodal ρ|u|²/2 plus the saved static pressure retains its original gauge. Comparisons therefore use drops from each path's first point. Gravity head is excluded.

Stationary Elmer use requires a single fluid domain with positive scalar density in the archived solver deck. OpenFOAM uses its existing cell-based q and p_total and the archived density for mass conversion of port rates. Tests exercise axisymmetric pipe mass conservation, three velocity components, independence of the pressure datum and both sleeve archives. Three existing 3D bend solutions were also opened to check the generated pressure fields.

### Archived plate bending and Results catalogue

One homogeneous stationary isotropic Smitc plate can expose curvature, moment per unit width, both outer-fibre stress tensors, in-plane principals, face von Mises and bending energy per area. Use the archived thickness and elastic constants. [Elmer Models Manual, chapter 9](https://www.nic.funet.fi/index/elmer/doc/ElmerModelsManual.pdf#page=77) defines the rotations and sign convention. The plane stress stiffness is E h³ / (12 (1 − ν²)) times ((1 − ν) κ + ν tr(κ) I). Recovery averages rotation gradients at mesh nodes. Bending energy integrates the interpolated nodal estimate. Excludes transverse shear, laminates, modes and qualification of local peaks at clamps and reentrant corners.

* On a simply supported 1 m square with 1 kPa pressure, h = 10 mm and ν = 0.3, the Navier series gives centre Mxx = Myy = −47.8864 N·m/m. Elmer recovery gives −47.9887 and −47.9818. Six plate controls passed including antisymmetric rotations, twist, prescribed tip and modal regressions.
* The two existing Vented enclosure panel archives (3 and 2 mm) yielded web Myy of −0.122307 and −0.122729 N·m/m at 80 mm and bending energy of 4.03146 and 4.06357 µJ. The lesson compares the two surfaces and mesh sensitivity. Chromium restored the selected field and traced 81 samples with the linked marker. The energy shortcut reported 4.06357 µJ. See [plate moment](design-review/plate-moment.png).
* Results searches include available derived quantities. Field details identify the source layout. Profile charts include the measured quantity and component. Web tests passed (129).

### Native mesh quality and sections

[Mesh display](design-review/quality-section.png) uses a shared histogram, signed classes, range isolation and section controls for archived minSICN and four geometric measures. The latter use the original corners, irrespective of midside nodes. Scaled Jacobian normalizes the minimum signed corner sine (triangle factor 2/√3) or signed tetrahedron determinant over the largest incident length product (factor √2). Edge ratio uses extreme corner edges. Simplex aspect uses the longest edge over minimum altitude relative to a regular simplex. Equiangular skewness uses the largest normalized angular deviation in planar triangles or convex quads. These measures describe the input finite element mesh. OpenFOAM checkMesh diagnostics retain their separate native source.

Chromium exercised 18,284 Tri3 elements on the panel and Tet10 section views on a bar and offset duct. The YZ midsection of the duct intersects 134 of 2,773 parent elements. Section aspect ratios range from 1.1799 to 3.8544. Four parents fall in [3,4). Changing the metric preserves the plane. A new cut clears the old range. The view opens normal to the plane. Histogram collapse and range reset were exercised. Tests include regular and inverted simplices, a reflex quad, collapsed edges, zero area, histogram labels and clipped parent counts. Counts and statistics are taken before isolation. The section display limit applies before range filtering.

The Results field catalogue searches nodal data, native OpenFOAM cell values and no-slip wall-face values together. Its association filter keeps their locations and numerical methods explicit. [Cell pressure](design-review/native-catalogue-cells.png) opens the existing cell calculation and plane map. [Wall shear](design-review/native-catalogue-faces.png) opens the existing wall analysis with the archived output frame. Chromium reopened a Foundation 14 channel at 1 s, checked both native analyses and exported their source data. The Foundation 13 archive with only final cell values reports that its early cell field is unavailable and still opens its retained wall faces at the selected time.

The [native face inspector](design-review/native-face-inspector.png) shows the worst internal or exterior face for each measure, with the original neighbour geometry, normal, centroid connections and skew offset. The imported straight duct archive had 17,152 internal faces and a worst skewness of 0.7889085 between cells 195 and 255. The reconstructed offset/reference ratio reproduces the maximum. The worst internal angle, 67.03004°, agrees with native checkMesh. The exterior diagnostic shows one adjacent cell. Empty caps are excluded from the planar channel. Chromium replayed the three orthographic projections, planar view and focus restoration at 1440 × 900 and 900 × 650.

[Native face range](design-review/native-face-range.png) filters the sealed cell connectivity for angle or skewness with inclusive bounds. The duct had 348 of 17,152 internal faces and 73 of 2,820 exterior faces with skewness from 0.4 to 0.75. The plotted points retain physical lengths. The full range determines the fit across pages. Each page draws up to 1,200 faces and links to the selected face's normal, centroid connections and skew offset. The Foundation 13 and 14 channel checks confirmed 7,780 internal and 440 physical exterior faces after excluding empty caps. The tests also match the isolated three-dimensional face to its worst-face geometry at the exact stored maximum.

[Local size from a native wall](design-review/native-wall-sizing.png) opens the Mesh editor on the archived CAD boundary when the current 3D Foundation component and topology match. Scoped Workbench sizes retain the global physics-controlled mesh behavior. On the staggered-pin insert, automatic sizing gave 23,062 cells and 534 centre-pin triangles. An added 0.30 mm local target gave 26,301 cells and 770 pin triangles. The P95 triangle edge decreased from 0.5154 to 0.4121 mm. Both meshes passed checkMesh, and the pressure drop changed from 0.186378 to 0.188439 Pa. Chromium assigned a local size to the original imported duct wall and returned to its historical solution.

[Native face comparison](design-review/native-face-comparison.png) pins a solution and the physical metric range in project preferences. The server checks both archived sources, their component and CAD inventory, then counts faces using the same inclusive bounds. It exports both populations with the archived cell checksums. For internal skewness from 0.38 to 0.76, the insert had 1,302 of 43,188 valid faces on the automatic mesh and 1,569 of 49,433 after local refinement, up 0.1593 percentage points. Chromium reopened the project, reused the exact reference and range, compared the complete populations across pages and exported the counts without solving.

### Comparing mesh quality

Mesh display can read a [reference distribution](design-review/mesh-reference.png) from another completed mesh in the project. The two histograms share a metric, classes and vertical axis. Share uses the respective parent population of each mesh. Comparison checks coordinate frame, component, geometry inventory, family, order and section normal and location. A difference is in percentage points. A bar acts on the current mesh only.

Chromium reopened the archived oil metering sleeve. With 5,654 and 12,258 elements, the lower fifth percentile of minSICN rose from 0.93492 to 0.97754. The upper 95th percentile of aspect ratio decreased from 1.3948 to 1.2083. The proportion with aspect in [1.5,2) went from 77/5654 to 29/12258. These are mesh descriptors, independent of solution convergence.

[Rebuild comparison](design-review/mesh-rebuild-comparison.png) pins the exact Gmsh result, measure, camera and section in the project preferences. After applying a local size from the lowest-minSICN list, Build mesh opens the comparison as soon as the new mesh is available. Chromium replayed the finned plate r52 to r53 with a 1.3 mm local maximum. At the same YZ section at 56% of the model span the count went from 277 to 299 and the P95 aspect ratio rose from 2.5862 to 3.2243. The result shows why the sizing change needs review. Browser reload restored the section, reference and camera. The coupled study shows the Elmer settings for its fluid and thermal equations.

### Outlet exposure and arrival thresholds

[Weighted cumulative distribution](design-review/outlet-threshold.png) uses positive arrival weights at the selected outlets. Each step includes all ties at that coordinate. The threshold reads the strict left limit. Incomplete optical paths can count toward the upper bound strictly above their nonnegative measured contribution. Missing exposure contributes no known mass. These bounds concern spatial coverage only. The graph uses the estimated exposure and excludes optical sampling uncertainty. Recovery from released particles is reported separately.

The two existing UV flow cell archives both have 15 outlet arrivals, one stopped track and 9 of 15 below the illustrative 5000 J/m² all-band level. Chromium on r22 gave 60% across both lines, 93.333% for 254 nm and 60% below 25 s. The saved view restored the 254 nm band and 5000 J/m² after switching metrics and reopening. The exported CSV used 15 units of outlet weight and a strict fraction of 0.6. Checked 1440 × 900 and 1130 × 730. Tests cover weighted ties, undefined, partially covered and zero-valued observations. Web tests passed (133).

### Tutorial navigation in Manager

Reviewed all 25 engineering previews. Grouped both collections by physics, difficulty and duration, with short exercises first. The [gallery](design-review/lesson-filter.png) keeps verification benchmarks separate and links each engineering exercise to a simpler constituent mechanism. Returning restores the selected lesson and filters. Keyboard navigation follows the visible card grid. At narrow widths the collection and section controls collapse according to the measured text widths.

The Tk replay selected Fluid flow, Advanced and ≤ 20 min, opened Hydrostatic column from the offset duct, returned to that filtered lesson, cleared the filters and used End. Optics returned three tutorials and persisted the selected UV flow cell across navigation. Checked 1230 × 690, 1280 × 745 and [860 × 540 with 2 px per point](design-review/lesson-filter-compact.png) under Xvfb. This is a high-scale layout check on Linux. Windows owner acceptance remains outstanding.

### Temperature gradient and heat advection

Stationary Elmer solutions on one supported simplex domain expose ∇T in K/m. Recovered gradients use local Jacobian weights, with radial derivative zero on a regular symmetry axis. A coupled computed velocity enables the material rate u·∇T. One archived constant density and heat capacity also enable ρCp u·∇T. Integrating this nodal estimate gives the signed advective contribution, distinct from the conductive flux and external heat supply.

Manufactured 3D, planar and axisymmetric plug flow recovered 100 K/m, 0.1 K/s and 100 kW/m³ with integrated power within 5 ppm of the analytical value. Replayed both [preheater](design-review/parcel-heating.png) archives. Across a 1.3 mm gap at Y = 24 mm the rate vanishes on the two stationary walls and reaches 0.16734 K/s at the midpoint on the fine mesh. Chromium traced the gradient and six streamlines, then evaluated the revolved integral at 263.8964 mW, compared with 263.9076 mW on the coarse mesh. Values include axial conduction effects on the solution.

### Transient Joule heating and serpentine foil

Time Dependent admits Electric Currents with Heat Transfer and Joule Heating. Elmer recomputes quasistatic conduction during the heat solve. Removing Electric Currents retains the thermal schedule. Opening a saved series reconstructs E, J, volumetric loss and ∇T on eligible single-domain meshes. Time and frequency probes can mark their sample location on the matching undeformed viewport frame.

In test_joule_time.py the insulated 10 mm path at 1 V and 80 S/m gave 800 kW/m³ and 0.8 K/s in planar, axial and 3D cases. Integrated power includes the full revolution in the axial case. With σ = 80 − 1.6(T − 300) in SI the planar temperature followed 350 − 50 exp(−0.016 t) within 0.0002 K.

Engineering lesson 26 uses five resistive strips, four circular returns and tapered pads. The 3362-element solution reached 325.66 K in the middle run after 2 s. At the inside bend the temperature initially rose faster but reached only 325.32 K. Integrated reconstructed loss was 17193.5 W/m, or 0.860 W for 50 µm thickness. Chromium verified the 0.2 s probe, loss profile, field transition and integral. See design-review/foil-time.png, foil-power.png and test_engineering_tutorials.py::test_foil_heater.

Electric Potential and Normal Current Density accept signed interpolation tables over the complete transient study. Preflight locates the input for a stationary study or an incomplete time range. In the insulated 10 mm controls, the prescribed planar voltage changes from −1 to +1 V and the annular inward current density changes from −8000 to +8000 A/m². Power vanishes at the zero crossing. The annulus generates 1.884955592 W at 0.5 and 1.5 s and 7.539822369 W at 2 s. Both geometries finish at 300.533203 K against a continuous reference of 300.533333 K and match the discrete BDF2 reference. Chromium checked the [authored current table](design-review/p3d-joule-drive-editor.png), the [submitted schedule](design-review/p3d-joule-drive-schedule.png) and [native power by frame](design-review/p3d-joule-drive-power.png), including exact SI values and checksums, at 825 pixels.

Results exposes the original volumetric heat source where the archive carries a verified bulk Joule heat report. Each field uses the same checksum as the corresponding domain power. The standard Integral and mean workflow saves domain power across retained outputs, including the full 2πr weight on a meridian. The annular drive archive gives 3.298672286 J over 0.5–2 s, using linear interpolation between the four retained powers. The Cartesian section gives 35 J/m over the same interval. These integrals depend on the output interval and spacing. Chromium saved the [annular power history](design-review/p3d-joule-energy-history.png), checked all four native field digests and the SI integral in CSV, and reopened its first source frame at 825 pixels.

### Pulse heating in a shouldered annular resistor

The [editable lesson](design-review/p3d-pulsed-annular-heater-gallery.png) models a 36 mm annular resistor with a narrow section, two different terminal radii and ideal isothermal clamps. It uses illustrative constant ceramic properties and a voltage pulse with a 1.8 V plateau from 0.2 to 0.6 s. The Manager thumbnail shows the [native temperature field](design-review/p3d-pulsed-annular-heater-field.png) at its largest saved maximum, 297.599566 K at 0.9 s. Temperatures continue to redistribute after voltage reaches zero at 0.8 s.

The 584-element solution gives 65.070687 W at 0.6 s, within 4.1% of the 67.808 W axial area-resistance estimate. The 16 retained samples give 34.975494 J over 0.1–1.6 s. A second solve at 0.9 V on the same mesh gives 16.267672 W and 8.743874 J. Its temperature rise above the clamps is one quarter of the original at every saved maximum within 1 µK. Chromium followed all five steps and exported the [revolved pulse history](design-review/p3d-pulsed-annular-heater-history.png) with the original source checksums. Tk displayed the original result thumbnail at 1230 × 690 and 860 × 540.

### Simultaneous time and frequency probes

Up to four fixed locations share one archived field and frame axis. Sampling uses one interpolation pass per frame, including complex components before phasor reduction. Time differences use paired valid readings only. A gap suppresses full-interval statistics for the affected trace. The saved query retains coordinates, inspected probe, and difference view.

Reopened the serpentine foil and expansion silencer archives with test_engineering_tutorials.py. The foil bend minus straight run changed sign between 0.8 and 1 s, from +0.29293 K at 0.2 s to −0.34392 K at 2 s. A fourth point in the gap had no data. Two outlet velocity amplitudes in the silencer agreed to within 0.4% across all seven frequencies. Chromium moved the marker between three locations, exported 30 rows with matching signed differences and added and removed a probe. See design-review/foil-probes.png and foil-delta.png.

### 3D transient nonisothermal flow

The Elmer time study accepts computed laminar or Stokes heat convection in 3D, including Boussinesq buoyancy. A coupled time step survives removal of either interface with the remaining settings. Fixed single-domain thermal series expose local rates by differentiation of saved outputs. The material rate adds the contemporaneous advective contribution. A two-frame series gives a secant only. Instantaneous overlays bind to the selected native frame. New overlays use the dominant projected component weighted by area to avoid collinear seeds.

In test_transient_convection.py six volume means in a 40 mm heated channel were within 0.00234 K of the independent eigenfunction solution at Péclet number 4. The mean local and advective contributions at 30 s were 0.01847 and 0.05820 K/s. A separate vertical plug warmed at 0.1 K/s and gave a 0.1176798 Pa pressure change after 30 s with Boussinesq buoyancy. Both checks use slip walls. In Chromium a saved XZ section at 30 s reopened with 12 distinct instantaneous streamlines. See design-review/transient-convection.png and transient-velocity.png.

The single-fluid forced-convection route also supports time-dependent planar and axisymmetric Elmer studies. The 40 mm heated channel reaches 301.441328 K in the planar section and 301.441333 K in the annulus at 30 s. The largest departure from the independent eigenfunction averages across six frames is 0.002447 K. The annular integrals use the full revolution. The original mesh carries the archived velocity, temperature and local, advective and material temperature rates. Chromium selected the rate field and exported the [5 s and 30 s planar profiles](design-review/transient-planar-heat-convection.png) in K/s. The Boussinesq and conforming conjugate controls below also use planar and meridional Elmer routes.

Time overlays also accept fixed meridional profiles. They sample the original R–Y section at each saved time. The frame identities, nodal field checksums and path are verified before sampling. The [annular temperature-rate overlay](design-review/meridional-time-profiles.png) agrees sample for sample with the two individually evaluated profiles. The direct archive test includes an endpoint beyond the duct and keeps the gap in both curves. Chromium verified the 5 s and 30 s curves and CSV at 825 px.

### Flow and temperature at saved section ports

[Boundary flow and pressure](design-review/transient-section-ports.png) evaluates each saved Elmer frame from the original linear boundary elements. It reports signed flow, area-mean pressure and volume-flow-weighted temperature when present. The planar rate is per unit depth. The axisymmetric rate and area cover the full revolution. One transported scalar can include outward advective molar rate. The two-solute report currently shows the shared hydraulic values. The CSV carries the frame time, original field digests and mesh digest. Eligible earlier archives recover the balance in memory without changing the saved solution.

The two heated channel references give opposite port rates of 10⁻⁵ m²/s and 6.283185 × 10⁻⁷ m³/s, respectively. The largest mixed outlet-temperature error is 0.002239 K across the 12 archived frames. A fresh Elmer run sealed the frame reports, and archived runs reproduced the reported values. Chromium switched the ribbed preheater from 10 to 60 s. The mixed return rises from 300.00894 to 302.17578 K. The export includes the original velocity, pressure and temperature checksums.

[Elmer boundary history](design-review/archived-elmer-port-history.png) opens directly from a port row. It saves the boundary and the chosen outward flow, mean pressure or mixed temperature. Each point opens its original field frame. The flow integral uses the saved time interval. Mixed temperature leaves gaps where the flow reverses across a port or approaches zero. Chromium switched the preheater return from flow to temperature, saved and reopened the graph, and exported the six original times and field checksums at 825 px. The planar and annular controls match the table on every frame and integrate the constant discharge over 25 s.

### Changing the study step

A [Study action](design-review/switch-study.png) changes an eligible Elmer step with one undoable revision. Model and solver identities stay in place. Step-specific settings follow the same interface set and authored time expressions resolve against current parameters. Active sweep axes block the change. Independent preflight still checks for missing stationary constraints or dynamic material data. Moving meshes, nonlinear solids, turbulence, magnetic circuits and changes requiring a different backend are excluded.

In Chromium the foil returned from Stationary to the original sampling parameter. test_study_change.py verifies re-open, undo, retained coupling controls and sweep protection.

### Computed transient species transport and flux sections

One passive species follows 3D Elmer velocity on a fixed grid. Removing flow retains the diffusivity but requires explicit velocity entry. test_transient_species.py compares the 40 mm channel with the same independent scalar series as the thermal case, with zero initial and inlet values. Both Galerkin and SUPG passed. The Galerkin volume mean at 30 s was 1.441708 mol/m³ against 1.441927. The 0.23279 µmol/s advective outlet rate included a separate −0.00036 µmol/s projected diffusive correction for a total of 0.23243 µmol/s. Boundary projections are estimates. Only matching archived FluxSolver arrays and computed velocity decks qualify. Axisymmetric ModelPDE coefficients carry geometric weights and are excluded from this reconstruction.

In Chromium the [saved section](design-review/solute-section.png) reopened from the surface and on reload at 30 s with twelve field lines. The [Y-mixer lesson](design-review/mixer-transfer.png) now plots signed Y components along the same traverse. The diffusive line mean changed from −0.09904 to −0.10002 mmol/(m²·s) on refinement. The archived axisymmetric and 3D Nernst–Planck profiles still matched the analytical flux within 0.005%.

### Independent scalar and field schedules

[Time stepping](design-review/output-profiles.png) offers exact divisor presets for spatial frames and a separate every-step scalar monitor. Each preset keeps the existing number of solver steps and final time. Profiles that cannot meet the requested density within the allowed stride are omitted. The storage estimate covers one uncompressed nodal scalar on a matching mesh. Custom drafts survive preset previews.

For supported fixed planar and 3D serial Elmer studies SaveScalars measures nodal limits and the area or volume mean of temperature, species concentration or pressure. Progress carries completed provisional rows. Finalization checks the column names, schedule, finite data and extrema at matching field frames. Integrated quantities use the solver's int mean operator. Independent checks include linear adiabatic heating, pressure, exponential species decay and coupled Joule heating. Meridional Elmer heat studies on triangles also record full-revolution volume means. Finalization compares every retained-frame mean to independent archive integration using the native shape functions and 2πr. The same quadrature populates Derived values for meridional temperature. Other backends, moving meshes, selected subdomains, arbitrary expressions and internal-step point histories remain open. Meridional quadrilateral and hybrid meshes are outside the solver-step volume monitor.

The [foil run](design-review/foil-monitor.png) at 1.5 V on the previous mesh saved five fields and twenty monitor samples. Live reads showed 1, 6, 10, 14 and 18 complete rows. At 2 s the mean was 321.21981 K and the maximum 325.66116 K. All five means agreed with integration of archived fields within 0.001 K. Chromium exported 20 rows and navigated the graph by keyboard.

The radial bearing ring retained 12 BDF samples and three fields. The final mean was 304.3315173316 K versus 304.3315173119 K from the analytical logarithmic profile weighted by radius. Chromium found the enabled Study option, confirmed the exact 12 rows and full-revolution flag in the CSV, and checked the compact Results chart. [Revolved temperature monitor](design-review/annular-volume-monitor.png)

### Isolating one physics interface

[Study](design-review/study-scope.png) offers compatible single-interface runs. The worker verifies the original snapshot and the selected scope, then removes the inactive interface from an execution copy. The authored model retains the coupling, laws and solver settings. A species equation dependent on computed velocity cannot silently lose its flow. A temperature-dependent conductivity cannot run alone without temperature.

In the foil lesson the heat-only comparison stayed at 300 K through 2 s on the same mesh. Returning to coupled operation retained the terminals. Chromium switched both ways from Study without opening a boundary editor. The planar temperature-dependent Joule test also checks restoration and blocks the unsupported reverse projection.

### Cyclone flow and circulation

The [editable lesson](design-review/cyclone-gallery.png) builds a single connected air domain with a tangential rectangular inlet, tapered chamber, closed lower pot and recessed round outlet. A BiCGStabl solve took 107 s including particles on the 7,116-element quadratic mesh. Minimum quality was 0.209. The 9,008-element check used a 2.1 mm maximum and 0.38 curvature factor with minimum quality 0.151. Both gas solutions converged. The realised inlet was −4.8097 mL/s and the outlet +4.8097 mL/s on both meshes. The mean inlet speed was 0.2004 m/s with the rim held at zero by the no-slip wall.

[Circulation](design-review/cyclone-circulation.png) integrates the native velocity dotted with the tangent in order of increasing angle. The 6 mm ring gave −0.0018390 and −0.0017838 m²/s on the two meshes. The signed signal is sampled in original elements. Missing samples suppress the integral and narrow gaps require finer sampling. The displaced circle in developed Poiseuille flow agrees with the circulation from Stokes' theorem. [Circulation convention](https://www.mit.edu/course/1/1.63/www/Lec-notes/chap1_basics/1-2-kinematics.pdf#page=4).

The round outlet uses quadratic curved triangular edges in one supporting plane. Flux quadrature includes the projected Jacobian and retains the orientation from the rest of the fluid domain. The analytic mapped triangle test checks velocity and scalar flux for both windings. Curved port surfaces that leave the plane still require a different normal integration method.

All nine inertial releases contacted a wall on the lesson mesh. The passive replay had five exits within 3 s, three releases still in the domain and one open boundary termination. These are outcomes for the specified injection line. No collection efficiency or dust load is inferred. Chromium checked the original and passive comparison, signed velocity and circulation presets, and reopening the saved circulation. The Manager gallery and the Results view were also inspected at compact widths.

Run `python -m experiments.p3d.cyclone_trial` for the default lesson or pass `--refine` for a flow-only verification on the finer mesh.

### Results field selection

The [field catalogue and Results tree](design-review/result-field-focus.png) follow the active native or evaluated plot for the same archive and frame. Native amplitudes select their corresponding phasor magnitude, and pressure selects pressure even when velocity is the first stored field. Explicit field browsing leaves the viewport unchanged until the user plots a quantity. Animation through frames of the same quantity does not clear the search. Chromium covered the default cyclone pressure, browsing velocity and plotting its signed Z component. The field catalogue test covers amplitude mapping and mismatched archives, frames and checksums.

### Named views from Results

[Saved plots](design-review/saved-plot-views.png) opens a scalar view from any compatible archived solution in the project. Each entry records the selection, frame, representation, camera, color scale and display controls. Opening checks the selected mesh, field and artifact before rendering. Existing untitled plot versions are listed with their quantity and version. Plot settings still provide access to the history for one quantity. Saves leave the model revision unchanged.

Chromium reopened the finned plate r52 dynamic-pressure section with the rotated camera and twelve streamlines, and the r51 temperature surface with its own camera. The historical surface retained its original artifact after a browser reload. The prior untitled r52 section also reopened. The replay used the archived solutions at 1440 × 900 and 1100 × 720. Geometry, fields and studies were independent of the display saves.

### Buoyancy in planar and meridional sections

[Nonisothermal Flow](design-review/revolved-buoyancy-input.png) now offers Boussinesq buoyancy along −Y in both sections. Y is vertical in the plane and axial in the no-swirl meridian. In the two uniformly heated startup controls the injected velocity stays at 1 mm/s. At 30 s the rise is 3 K and the hydrostatic pressure difference relative to the reference density is 0.117680 Pa. In a stationary annulus with equal end pressures and no prescribed velocity, raising or lowering the fluid temperature by 5 K relative to 300 K yields ±0.132183 mL/s at the upper port. Both axial profiles agree with the annular Stokes solution and the integrated flow differs by 0.13%. Chromium checked the selected gravity direction, the [reversed archived flow](design-review/revolved-buoyancy-reversed.png), and the signed CSV at 825 px.

The [closed-cavity verification lesson](design-review/buoyant-cavity-gallery.png) exercises the planar Boussinesq route with no inlet or outlet. The generated Elmer deck fixes pressure at one geometric vertex and retains the wall constraints. At Rayleigh 1000 and Prandtl 0.71, 4714 linear triangles give hot-wall Nusselt 1.117265 and dimensionless centreline velocity maxima 3.641139 and 3.693339. The de Vahl Davis references are 1.118, 3.649 and 3.697. The pressure at the reference node is zero and all exterior flow rates vanish. Chromium followed the four steps, checked the [gauge and wall heat report](design-review/buoyant-cavity-balances.png), exported conductive heat and displayed the [vertical velocity profile](design-review/buoyant-cavity-profile.png) at 825 px. The pressure and thermal reports coexist under distinct controls. Tk replayed the verification catalogue at desktop and compact sizes. [de Vahl Davis, Table V](https://onlinelibrary.wiley.com/doi/10.1002/fld.1650030305)

Closed meridional and 3D domains now use the same point pressure gauge. The thin [annular enclosure](design-review/revolved-enclosure-heat.png) at 500 mm bore radius gives mean hot and cold Nusselt numbers 1.11624 and 1.11764 using the cylindrical conduction reference. In the [3D enclosure](design-review/spatial-enclosure-heat.png) with symmetry on the depth planes, the corresponding values are 1.11851 and 1.11872 and the dimensionless upward speed peak is 3.69636. Both cases constrain zero pressure at the archived gauge coordinates. Chromium showed the gauge and exported the signed wall heat in watts at 825 px.

### Conjugate heat transfer in one fluid circuit

Nonisothermal Flow can explicitly select one fluid domain in a connected Elmer model. The stationary and time-dependent steps share the material, boundary and fluid selections. All bodies conduct heat with their own material properties. Only the selected body solves laminar or Stokes flow and convects heat. The shared faces are no slip on the fluid side and the temperature is continuous through the conforming mesh. Velocity and pressure fields, extrema, samples, cuts and volume integrals exclude the solids. Isothermal reactions use the signed sum of the Elmer nodal loads across the union of selected temperature boundaries at each saved solution frame. Shared nodes contribute once. [Elmer heat equation](https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerModelsManual.pdf#page=8).

Conforming planar and meridional sections now support stationary and BDF2 conjugate heat with laminar or Stokes velocity restricted to one fluid. The stationary two-layer zero-flow control gives 12 W/m in the plane and 0.52858 W across the full annulus, within 0.05% of the radial resistance reference. The BDF2 derivative of the two domains' stored energy agrees with native temperature reactions within 6 × 10⁻¹¹ W/m or 10⁻¹² W. Driven flow across the same mesh carries 19.0373 W/m or 0.481520 W out of the respective section. Including the inlet temperature reaction closes the energy budget within 0.6% of the known applied flux. Chromium replayed the [fluid-scoped revolved field](design-review/revolved-conjugate-fluid.png), filtered out solid-only boundaries, and exported the [planar reaction history](design-review/planar-conjugate-heat-history.png) with four original nodal checksums, W/m and J/m.

The layered benchmark with no flow gave the exact piecewise temperature and ±0.096 W reactions. Forced heating in the slab gave 0.03079 W of advected heat and 0.12922 W outward reaction at the inlet for 0.16 W input. An archived fluid cut contains no solid nodes.

The [finned plate lesson](design-review/conjugate-gallery.png) contains a drilled aluminium base, two tapered fins, and a shaped coolant passage with clearance above the fins. The two meshes of 6,560 and 9,407 quadratic tetrahedra gave mixed outlet temperatures of 300.8730 and 300.8937 K. Their advected heat rates were 0.6512 and 0.6749 W. The corresponding inlet reactions were 0.7536 and 0.7288 W. The two sums close against the 1.3930 W source within 0.85%. Near the inlet edge the local nodal undershoot changed from 0.264 to 0.224 K. The lesson uses the integral balance and the shared-interface profile rather than those extrema.

Chromium checked the [fluid-only cut](design-review/conjugate-fluid-cut.png) and [through-thickness temperature](design-review/conjugate-temperature.png) on the saved model. The Manager gallery was inspected at compact width. Multiple coolant circuits, thermal contact resistance, conjugate turbulence and particle tracking in this configuration remain unqualified.

The [capillary jacket lesson](design-review/capillary-jacket-gallery.png) models a 20 mm sleeve bonded to a surrounding coolant domain at its 6 mm outer radius. The editable Stokes model uses 974 linear triangles and a 0.503 W heat input over the revolved bore. Raising the pressure from 0.2 to 0.4 Pa increases the return flow from 0.271980 to 0.543959 mL/s and lowers its mixed temperature from 300.421530 to 300.211796 K on the identical mesh. Outward advected heat plus the inlet reaction agrees with the bore heat input within 0.6% in both cases. Chromium followed all five steps, switched between the two original archives, and opened the [temperature profile through the sleeve and coolant](design-review/capillary-jacket-profile.png) at 825 px. Tk displayed the lesson under Heat transfer at 1230 × 690 and 860 × 540.

Results now integrates outward heat carried by flow from the archived product of velocity and temperature and the sealed fluid density and heat capacity. An editable common reference temperature defines the sensible heat on each boundary. At a 300 K reference, the planar startup outlet carries 23.28603 W/m at 30 s and 387.56340 J/m between the first and last saved frames. The analogous annular outlet carries 1.46310 W and 24.35131 J. The ribbed oil preheater return carries 0.245504 W at 60 s and 5.49244 J over 10–60 s. Chromium checked the [planar boundary values](design-review/planar-advected-heat.png) and saved and reopened the [oil return history](design-review/revolved-advected-heat-history.png) with a 299.5 K reference at 825 px. Its CSV includes the fluid properties, reference value and frame checksums. Existing stationary and transient results replay without solving again.

The [constant section flow chart](design-review/planar-constant-flow-history.png) uses a single ordinate when all visible samples differ by at most 256 scaled double-precision epsilons. The planar startup archive gives 10 mm²/s with a 2.63 × 10⁻¹³ mm²/s numerical span. Chromium checked the horizontal trace and the distinct stored values in CSV. The heat history from the same frames retains its visible physical rise.

Archived conjugate fields now recover the nodal temperature gradient from only the fluid-side elements at the shared wall. The stationary layer controls agree with the piecewise Cartesian and radial derivatives at interior coolant probes. The [heat advection field](design-review/conjugate-coolant-heat-advection.png) scales the coolant temperature advective rate by the recorded fluid density and heat capacity. The fixed-node temperature derivative spans both bodies. The [parcel derivative profile](design-review/conjugate-fluid-material-temperature-rate.png) samples the fluid from its side of the interface and retains gaps through the sleeve. Chromium replayed the stationary field and exported the transient profile with the original temperature frame at 825 px.

### Time-dependent conjugate heat transfer

The layered 3D Elmer benchmark uses 768 quadratic tetrahedra and four saved frames over 2 s. With insulated exteriors and zero flow, the integral of `ρ Cp (T − 300 K)` over both domains recovers the imposed 0.32 W times elapsed time at every frame. At 2 s the volume means are 300.668162 K in the solid and 300.044805 K in the fluid, for a total of 0.640000 J. No solution was rerun to evaluate the two archived temperature histories.

The forced-flow variant preserves signed inlet and outlet flow of 7.78043 × 10⁻⁸ m³/s in magnitude. At 2 s its mixed outlet temperature is 300.002145 K and the outward reaction at the inlet is 0.805067 mW. The first mixed sample is 0.000126 K below the imposed inlet value. Chromium switched the [reaction readout](design-review/conjugate-time-reaction.png) with the active result frame and preserved the four-output schedule and [fluid assignment](design-review/conjugate-time-scope.png) when switching both ways between study types.

The finned plate tutorial includes a laminar startup exercise. On the reused tutorial mesh, volume-mean temperature grew from 300.087746 K at 0.5 s to 300.168866 K at 1 s. The corresponding inlet reactions were 0.069756 W and 0.122167 W. The stationary exercise and its comparison remain available in the same editable model.

The [prescribed-temperature reaction history](design-review/conjugate-reaction-history.png) reads the native Elmer nodal reactions from the sealed startup archive. It plots signed outward power or cumulative outward energy on the union of assigned faces. Cumulative energy begins at the first recorded output and integrates linearly between outputs. It accounts for this boundary contribution only. The four-frame duct replay rises from 0.186756 to 0.805067 mW and gives 0.622567 mJ from 0.5 to 2 s. The finned plate gives 47.9807 mJ from 0.5 to 1 s. Chromium switched quantities, saved and reopened the energy history, checked the export against the native reaction vector checksums and verified the compact layout without another solve. The finned plate guide includes the cumulative energy check.

Conforming STEP assemblies support the same stationary and transient Elmer setup. The imported benchmark assigns one coolant region and one attached solid and reuses the isolated Tet10 mesh in four solves. At zero flow the prescribed ends exchange 0.096 W in opposite directions. In forced flow the outgoing advected heat plus the inlet thermal reaction recover the 0.16 W input within 0.0008 W. The insulated transient recovers the input energy within 0.5% at every saved frame. Chromium reopened the archived 2 s result as a [fluid-only velocity cut](design-review/step-conjugate-fluid.png) with the native inlet heat reaction.

### Temperature-dependent viscosity in coupled flow

Elmer laminar and Stokes nonisothermal studies accept a positive tabulated dynamic viscosity as a function of absolute temperature. The job records the evaluated fluid temperature interval and checks it against the table. The stationary 120 × 12 × 6 mm pressure-driven channel applies opposite walls at 300 and 320 K, with viscosity varying from 0.01 to 0.02 Pa·s. Across the developed section the maximum temperature difference from the linear profile is 0.0012 K. The velocity differs from the analytical variable-viscosity slit solution by at most 0.104 mm/s, with a maximum of 7.811 mm/s at 2.653 mm above the low-viscosity wall. Chromium opened the [archived viscosity section](design-review/thermoviscous-viscosity.png) and checked the material-law provenance and table coverage. This numerical qualification covers stationary single-domain 3D Stokes flow.

The [ribbed oil preheater lesson](design-review/oil-viscosity.png) adds an editable axisymmetric exercise with an illustrative 295–320 K viscosity table. On the same refined mesh at an 8 Pa pressure drop, the return flow increases from 3.9271 to 4.0956 mL/min while the mixed return temperature falls to 302.3467 K. The minimum viscosity is 0.058192 Pa·s and the oil carries 0.264780 W of sensible heat. Chromium selected the viscosity field and displayed the submitted table range and archived nodal extrema. The lesson retains the original constant-property starting point for direct comparison.

### Compact Workbench commands

The central contextual group wraps within the space between revision history and the selection control. Physics, Materials, Mesh, Study and Results keep both side groups visible as commands become available or the geometry rebuild starts. Chromium opened all five areas at 640, 800, 1024 and 1320 CSS pixels at 125% device scale. The toolbar used at most two rows at 640 and 800 pixels and one row in the wider views. [Physics while restoring the finned plate](design-review/contextual-commands-compact.png)

### Wavelength-dependent volume scattering

The background optical medium and each conforming domain override accept independent nonnegative scattering coefficient tables in m⁻¹. The solver evaluates them at trace wavelengths, with linear interpolation and coverage checks through the edges of finite bands. Constant absorption, an absorption spectrum or the imaginary-index table supplies the independent absorption coefficient. The authored angular phase law is common to the bands. [NASA radiative transfer reference](https://ntrs.nasa.gov/api/citations/19860018367/downloads/19860018367.pdf#page=20)

A 1 W, three-line beam crosses two index-matched regions, each 50 mm thick. With 24,000 packets per band, at 450, 550 and 650 nm the unscattered fractions were 0.9277435, 0.5355399 and 0.3090159. The Beer–Lambert predictions for the two media were 0.9277435, 0.5352614 and 0.3088190. The full trace retained scattered paths and closed the energy balance to 3.8 × 10⁻¹⁴ W with zero event-limited and numerical losses.

The [scattering editor](design-review/spectral-scattering-editor.png) exports the authored wavelength samples. The [domain report](design-review/spectral-scattering-archive.png) plots absorption, scattering and their sum and tabulates single-scattering albedo where extinction is positive. Its CSV includes the band bounds when applicable, the recorded optical constants, sources and archive identity. Chromium changed the authored spectrum and reopened the earlier report at its saved wavelength. It recovered both original data sources and validated the exported 550 nm coefficients without tracing.

### Dual-channel optical turbidity monitor

The [32nd engineering tutorial](design-review/turbidity-gallery.png) models a 32 mm chamfered liquid chamber with tapered launch and receiver ports, black baffles and a side aperture. It uses an index-matched synthetic liquid and three equally powered lines. The native 872- and 1,775-tetrahedron traces give inline powers of 103.22/105.01, 141.89/141.25 and 193.81/194.54 mW at 450, 550 and 650 nm. Side powers are 21.09/20.99, 18.12/16.70 and 12.37/12.10 mW. The unscattered fractions agree with exponential extinction within 0.006 absolute on both meshes. At 550 nm the archived coefficients give μₐ = 2 m⁻¹, μₛ = 25 m⁻¹ and μₜ = 27 m⁻¹.

The zero-scattering control gives 0.938005 W inline and zero side power. The [lesson report](design-review/turbidity-workbench.png) opens the sample coefficient plot at 550 nm and gives access to both detector channels and the XY fluence section. Chromium replayed the guide and switched between the two archived solutions without tracing. The native Manager displayed the illustrated lesson and its benchmark link at 1260 × 710 and [875 × 560](design-review/turbidity-gallery-compact.png).

### Complex acoustic termination

The Impedance boundary condition accepts specific impedance `Z = R + iX` on a planar edge or 3D face in a single homogeneous pressure-acoustic domain. The [editor](design-review/impedance-editor.png) uses the outward-normal velocity and the exp(+iωt) convention. Resistance is nonnegative, reactance may have either sign, and zero impedance uses the Sound Soft boundary. A frequency table interpolates real and imaginary components independently and keeps its source. The study stops at preflight when a requested frequency falls outside the table or interpolates to zero. [Frequency-domain impedance](https://doc.comsol.com/6.4/doc/com.comsol.help.aco/aco_ug_pressure.05.023.html)

The Elmer duct check uses `Z = 600 − 180i`, `450 − 10i` and `300 + 160i` Pa·s/m at 100, 200 and 300 Hz. The complex pressure agrees with the analytical reflected plane wave to below 0.2% relative L² on each frame. A purely reactive 200i Pa·s/m control meets the same tolerance, and the existing 3D matched-resistance duct passes. The [archived Results](design-review/impedance-archive.png) track the resistance, reactance and original source at the active frequency. Chromium checked table draft recovery, the frequency controls and the historical frame after editing the current model.

### Nodal expressions in spatial analysis

Integral and mean accepts a dimension-checked scalar expression over the selected entities. Expressions can use the active scalar projection, other compatible archived scalars and vector components, and the mesh coordinates in metres. The evaluated nodal field uses the same spatial quadrature as a selected quantity. The query can be evaluated at the active frame or over the saved time or frequency series on a fixed mesh. CSV and reports retain the formula, result unit, exact input field checksums and evaluated sample checksum.

The [archived species history](design-review/nodal-expression-history.png) of `2*concentration + value*x/40[mm]` has the analytical volume mean `2.5*exp(−t)` mol/m³. The replay agrees within 0.3% at all five times. A native laminar flow check combined `pressure` and `velocity_x` and recovered 1.0005 Pa. Chromium corrected an incompatible-unit expression without losing the query, saved the valid history, verified the CSV provenance and reopened the same formula and graph at compact width. The archive was reused throughout the graphical replay.

### Outward acoustic power across saved frequencies

Integral and mean can integrate active or reactive intensity against native exterior normals in a fixed planar or 3D acoustic solution. The signed real component is the active acoustic power and the signed imaginary component is the reactive power. Planar results are per metre of out-of-plane depth. The 3D frequency query assembles vector quadrature weights once from the archived tetrahedra and boundary triangles. The [Workbench spectrum](design-review/acoustic-power-history.png) saves the selected boundary and original frequencies. Chromium verified the frame selection, report recovery and CSV in W/m without solving. [Acoustic intensity and power](https://doc.comsol.com/6.4/doc/com.comsol.help.aco/aco_ug_pressure.05.143.html)

The impedance duct recovers complex outward power within 0.6% relative L² over three frequencies, including a purely reactive termination. The 3D matched duct gives active power within 0.4% of the analytical plane-wave value. On the coarse spherical archive at 500 Hz, the recovered-gradient integral gives 1.2760 µW versus 1.1941 µW inferred independently from the exterior pressure. Curved-surface power needs further gradient-recovery and mesh qualification.

### Transmission across conforming acoustic domains

The frequency-domain Helmholtz route now accepts connected Cartesian fluid domains, including imported STEP solids in 3D. Density and sound speed are assigned per domain. A common pressure field and the density-weighted weak form carry normal velocity across each shared boundary. Impedance and normal acceleration resolve the adjacent material separately for each selected exterior boundary. [Elmer Helmholtz formulation](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/HelmholtzSolve.F90#L486-L564)

The stepped-density planar and imported 3D ducts reproduce the complex transfer-matrix pressure solution at 1800 and 3200 Hz within 0.2% in nodal L² norm. The 3D pressure gradient is evaluated inside each incident tetrahedron at the face quadrature points. [Acoustic power balance](design-review/layered-acoustic-power.png) displays active and reactive power on both sides of the interface. The STEP case transports 0.6445 µW and 0.1882 µW at the two frequencies, with complex interface residuals below 1.36 nW and exterior active imbalances below 1.34 nW. Chromium switched frequencies and exported signed side values with the original pressure, mesh, frequency and run identities. Existing homogeneous acoustic velocity and intensity remain available on the same solver path. The [planar power report](design-review/planar-acoustic-power.png) uses the gradient in the owning triangle and integrates along each side. It reports per metre of out-of-plane thickness. Across the two frequencies the planar interface residual is below 97 nW/m.


### Material sound damping

A fluid material can specify Elmer's nonnegative sound damping coefficient in 1/m. The linear Helmholtz mass term is `−k² + i kβ` with `exp(+iωt)`. The coefficient β enters the equation directly. The axial pressure attenuation follows from the imaginary part of the complex wavenumber. For 3D linear and quadratic tetrahedra, [Acoustic power balance](design-review/damped-acoustic-power.png) integrates the irreversible volume absorption and reports the difference against net active boundary power in the same frequency frame.

The matched 160 mm duct uses β = 8 m⁻¹ and the analytical complex characteristic impedance. Its pressure agrees within 0.2% in nodal L² norm. Absorption at 1800 and 3200 Hz is 0.25572 and 0.25508 µW. The residuals are below 0.66 and 2.12 nW respectively. Chromium checked the absorption and residual fields and their CSV export. Spherical radiation and the corresponding exterior-pressure integral use lossless fluids. The planar damped control absorbs 17.048 and 17.006 µW/m, with active balance residuals below 0.151 µW/m.


### Frequency spectra from acoustic power balances

Results opens a saved Engineering Analysis spectrum for either side of a physical boundary or for absorption summed over the fluid domains. The side selector retains its owning domain and switches between active and reactive power. The chart links each sample to its original pressure frame. CSV records the side identifiers, frequency in Hz, power in W or W/m and the exact complex pressure checksum.

The four saved duct solutions reproduce the archived powers at every output without submitting new runs. The [STEP interface spectrum](design-review/acoustic-interface-spectrum.png) shows reactive powers of −43.5918 and −42.8768 nW at 1800 and 3200 Hz on one side. Chromium reopened the saved analysis, selected the original 3200 Hz frame and exported the spectrum. The 825 px planar absorption view exported 17.0482 and 17.0057 µW/m in SI units.

### Axisymmetric pressure acoustics

The frequency-domain Helmholtz route uses the original meridian with X radial and Y axial. An edge at X = 0 retains the regularity condition. On the closed-cylinder verification at 280 Hz, pressure follows J₀(kr)/J₀(kR) and differs by at most 1.99 × 10⁻⁷ Pa from the analytical curve. The pressure at the axis is 1.415543 Pa. The recovered velocity has zero radial component at the axis and zero azimuthal component throughout. [Elmer Helmholtz implementation](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/HelmholtzSolve.F90) · [NIST Bessel functions](https://dlmf.nist.gov/10.2)

The annular verification uses an axial wave and a passive complex impedance at the annular outlet of 0.13194689 m². The relative pressure errors at 280 Hz and 420 Hz are below 2 × 10⁻⁶. Active power is 112.215 and 129.427 µW. Reactive power is −22.862 and 29.858 µW. The Results integral projects the recovered intensity onto the outward edge normal and includes 2πr at quadrature points. Chromium selected the axial outlet, exported the original frequencies in watts and [reopened the saved graph](design-review/axisymmetric-acoustic-power.png). The recovered vectors and rates are qualified for one homogeneous fluid. Exterior radiation and azimuthal modes remain open.

Connected axisymmetric fluids can transmit acoustics across a shared edge with independent density and sound speed. The [Results balance](design-review/revolved-acoustic-interface.png) evaluates the pressure gradient inside each adjacent meridional triangle and integrates with 2πr. The symmetry axis has no physical boundary area. A 20 mm-radius stepped duct transmits 2.6996 and 0.7885 µW at 1800 and 3200 Hz. The shared disk area is 0.001256637 m², with complex residuals below 6.08 nW. Pressure differs from the transfer solution by less than 0.2% in nodal L² norm.

A matched annular duct between 10 and 30 mm radii absorbs 2.14234 and 2.13701 µW. The difference from the independent damped-wave volume integral is below 0.3%, and the active balance residual is below 15.8 nW. Chromium selected a frequency and exported power in watts with boundary area in square metres.

### Tapered lined silencer

The [engineering lesson](design-review/lined-silencer-gallery.png) uses an original 380 mm air passage. A tapered entry and exit connect 18 mm radius pipes to a 52 mm radius lined chamber. The model assumes zero mean flow, a 1 Pa peak prescribed pressure and a locally reacting passive liner. The thumbnail shows the computed 560 Hz pressure mirrored about the axis. The lesson links to the straight-duct verification example.

The 1,300-element lesson mesh gives 162.073 nW entering at 560 Hz. The liner absorbs 156.186 nW and the outlet transmits 5.844 nW. Active-power imbalance stays below 0.18% over the five frequencies. The 2,677-element check changes the reported liner and outlet power by less than 0.03% at 560 Hz. Raising the liner resistance on the same mesh to 10⁶ Pa·s/m gives 0.270 nW absorbed and 46.718 nW transmitted at that frequency. Elmer completed each frequency and archived the finite fields. Its log lacks a steady-state convergence record, so the Workbench retains the unknown convergence label. The analytical verification and the power-balance and mesh-refinement checks qualify the selected quantities.

Chromium exercised all five guide steps, the [archived axial pressure](design-review/lined-silencer-pressure.png) and both bound power histories, including a [liner result](design-review/lined-silencer-power.png) at 560 Hz and CSV in watts. The Manager displayed the lesson under Acoustics and kept the selected card visible when resizing to [860 × 540](design-review/lined-silencer-gallery-compact.png). The verification example remains in its own collection.

### Closed free-surface tank

Study can configure a fixed planar tank with a rectangular initial liquid region, constant liquid and gas properties, interfacial tension and gravity along −Y. The assigned fluid material supplies the liquid density and viscosity. The native Foundation 14 `incompressibleVoF` module advances the two phases on one blockMesh process with first-order time stepping. The closed perimeter has no-slip walls. The solution shows reconstructed nodal liquid fraction, velocity and physical pressure. The history integrates the native cell fractions to obtain volume per unit depth and centroid, retaining the original compressed native field and checksum at each output and at initialization. Further inlet and outlet configurations, overflow qualification, MPI and turbulent or moving-interface meshes remain open. [OpenFOAM free-surface solver](https://cpp.openfoam.org/v14/classFoam_1_1solvers_1_1incompressibleVoF.html)

The sealed flat-fill control recovered the 490.5 Pa pressure change over 50 mm of liquid and kept the largest displayed velocity component below 10⁻¹² m/s. In the collapse control the 120 × 120 mm column in a 320 × 160 mm tank moved from centroid (60.000, 60.000) mm to (97.648, 33.162) mm at 150 ms. Volume per unit depth stayed within 1.1 × 10⁻⁸ relative of 0.0144 m². Both checks used 512 cells, 150 fixed time steps and five archived fields. Chromium edited the fill width, returned to the exact prior archive, opened an earlier phase field from the history cursor and exported all six native timestamps and checksums at 825 pixels. [Study settings](design-review/free-surface-study.png) · [Archived phase and history](design-review/free-surface-results.png)

Cell calculations and the Fields & probes catalogue offer exact archived cell fractions and mixture density beside the reconstructed display. At 90 ms the native area integral of the fraction was 0.0144 m² and the mean mixture density was 282.1125 kg/m³. Dynamic pressure uses density in each cell. Physical pressure is available in pascals. Cell time statistics use the retained solution times with piecewise-linear interpolation. The integral of the mean fraction map from 30 to 150 ms agrees with the trapezoidal average of the conserved area. Chromium saved and exported the map at 825 pixels with the five input cell checksums. Both native two-phase controls and the Foundation 13 single-phase channel test passed. [Time mean map](design-review/free-surface-native-cells.png)

The editable **Sudden water release in a test tank** lesson follows the phase, conservation history and exact cell integrals. The user changes the initial width from 120 mm to the full 320 mm for a hydrostatic control on the same mesh. Both native tests now use the authored lesson. Linux Tk displayed its cell-based thumbnail in the Fluid flow gallery at 1230 × 690 and 860 × 540. Chromium checked the five guide steps, saved the full-width draft and returned to the unchanged 120 mm archive to inspect and export the phase field. [Manager gallery](design-review/tank-release-gallery.png) · [Workbench lesson](design-review/tank-release-tutorial.png)

Equivalent liquid depth integrates the original fractions over vertical strips and divides by the strip width. The exported interval bounds and depth reproduce the liquid area exactly, including the dry intervals. The flat-fill control gives 120 mm in all 32 strips. The collapse case gives 41.588 mm in the 150–160 mm strip at 150 ms. The corresponding rightmost depth is 0.01394 mm. The archived grid and phases are checksummed. Chromium stepped the depth cursor by keyboard, switched between initialization and saved output times, and exported the 32 SI rows at 825 pixels. [Equivalent-depth profile](design-review/tank-depth.png)

Assign an Outlet with Pressure to the top edge to open the tank to the atmosphere. OpenFOAM applies the specified static pressure, a velocity condition that allows both directions and zero liquid fraction for incoming gas. The 75 Pa hydrostatic control matches the analytical pressure including the air head within 0.02 Pa. At 150 ms in the vented collapse, inward and outward gas rates are both approximately 0.0623782 m²/s. The liquid area changes by 1.27 × 10⁻⁸ relative and the centroid reaches (97.769, 33.139) mm. Native mixture and liquid face fluxes at all five outputs are sealed in the model archive. The CSV reports the four directional rates, the pressure and the flux checksum. Preflight rejected the bottom outlet, two vented cases and the closed collapse passed, and Chromium opened both directions at 825 pixels. [Atmospheric opening](design-review/tank-vent.png) · [OpenFOAM static pressure boundary](https://cpp.openfoam.org/v14/classFoam_1_1PrghPressureFvPatchScalarField.html) · [OpenFOAM velocity inlet and outlet](https://cpp.openfoam.org/v14/classFoam_1_1pressureInletOutletVelocityFvPatchVectorField.html)

The spatial rectangular tank uses original blockMesh hexahedra and no-slip side walls. The initial fill spans the depth in Z. The closed 512-cell collapse retains 0.001152 m³ within 2.44 × 10⁻⁸ relative and reaches centroid (97.650, 33.763, 40.000) mm at 150 ms. The 25 Pa atmospheric case recovers 490.5 Pa over 50 mm of water. Volumetric phase rates are in m³/s. Results offers the hexahedral boundary, a linearized field cut and the exact cellwise fractions on a physical section. The native 128-cell XY section at Z = 40 mm exports four vertices per cell with the original IDs and scalar values. Chromium verified both views, the volume and centroid CSV, and the keyboard cell inspector at 825 pixels. This block passed both spatial native controls and the existing closed planar case. [Interpolated cut](design-review/spatial-vof-cut.png) · [Native cell section](design-review/spatial-vof-cells.png)

Foundation 14 Study accepts MPI process counts for rectangular free-surface tanks. The two-process vented collapse reconstructs the fields at all five outputs on the original 512-cell mesh. At 150 ms the gas inflow and outflow are 0.010160065 and 0.010159902 m³/s. The native liquid volume decreases by 1.17647 × 10⁻⁸ m³, consistent within 2 × 10⁻⁹ m³ with trapezoidal integration of the retained liquid outlet rates. That rate integral is an estimate from five saved times. The original per-face `phi` and `alphaPhi.liquid` at each output reproduce the exported directional gas rates and remain independently checksummed. Chromium reopened the saved process count and the volumetric phase history at 825 pixels. Larger process counts and planar MPI free-surface cases have yet to receive separate native qualification. [MPI Study](design-review/spatial-vof-mpi-study.png) · [Reconstructed vent history](design-review/spatial-vof-mpi-vent.png)

The Results volume renderer samples the archived nodal quantity on the same hexahedral subcells used by the field cut. The disconnected-box control recovers a linear field to 10⁻⁷ in normalized values and masks the gap. From the sealed hydrostatic tank, a 64 × 33 × 17 pressure grid recovers the water head within 0.000034 Pa along its central profile between 25 and 85 mm. The native 512-cell archive and pressure checksum are retained. Chromium saved and reopened the phase volume with a physical crop ending at X = 150 mm and a 0.35 liquid-fraction threshold. The figure carries the exact field and 150 ms frame. [Compact volume controls](design-review/spatial-vof-volume-compact.png) · [Exported figure](design-review/spatial-vof-volume-figure.png)

### Capillary drop in a sealed tank

Study can place a spherical liquid region inside a fixed 3D tank. The initial cell fractions integrate the intersection with each native hexahedron. A drop that touches or crosses a wall is rejected. Results compares volume-weighted pressures in cells with at least 95% liquid and at most 5% liquid, and exports the original phase digest and peak cell speed at each output. The analytical Laplace reference appears for the closed zero-gravity case. [Study inputs](design-review/p3d-spherical-drop-study.png) · [Pressure and speed](design-review/p3d-spherical-drop-results.png) · [Laplace pressure](https://farside.ph.utexas.edu/teaching/336L/Fluid/node42.html)

The off-centre 12 mm radius drop in a 40 mm cube uses 0.072 N/m surface tension and two MPI ranks. The 32³ grid starts within 0.0017% of the analytical 7.238229 mL. At 6 ms its relative volume drift is 3.51 × 10⁻⁹ and the centroid stays within 0.3 µm per coordinate. The 6 ms pressure jump improves from 9.85663 Pa on 20³ cells to 10.07388 Pa on 32³ cells against 12 Pa. Across three fine outputs the error is 16–18% and the peak cell speed reaches 0.17506 m/s. The native curvature retains a pressure bias and parasitic gas currents. This benchmark qualifies the initial fill and saved diagnostics. Accurate stationary interface curvature and wall wetting remain open. Chromium reopened the phase history, verified both CSV checksums and rendered the original 6 ms result as an [XY cut](design-review/p3d-spherical-drop-cut.png) at 825 px. The vented rectangular hydrostatic control also passed.

### OpenFOAM flow through conforming domains

Form Union can retain shared faces between regions of one fluid in a 3D OpenFOAM model. The Gmsh tetrahedra retain one native cell zone per CAD domain. A shared triangle must join the reviewed domains according to its two incident cells. All tagged exterior triangles remain patches. OpenFOAM advances a common pressure and velocity across the internal faces. Results sums native oriented `phi` over the shared faces of each domain pair and keeps the final per-face values, native IDs, sign and grouping in its sealed archive. The CSV names both directions, units, source time and native checksums. [OpenFOAM owner and neighbour ordering](https://doc.cfd.direct/openfoam/user-guide-v14/mesh-files)

The 80 mm split channel passed `checkMesh` with 2,886 tetrahedra and 42 shared faces. At a uniform inlet speed of 2 mm/s, the Foundation 14 stationary MPI run recovered 1.9999999995 × 10⁻⁷ m³/s at the interface and 1.99999999996 × 10⁻⁷ m³/s at the outlet. The inlet-to-outlet pressure drop including profile development is 0.0226273 Pa. Foundation 13 reconstructed distinct native flux fields at 0.2, 0.4 and 0.6 s. The interface rate at all three outputs agrees with 2 × 10⁻⁷ m³/s within 4 × 10⁻¹⁸ m³/s. Both used two processes. The existing single-domain imported STEP control on Foundation 13 also passed. Chromium exported the original flux checksum in a stationary view, and exports for transient datasets follow the selected output. The route retains one constant fluid law across the domains. Nonconforming and material interfaces remain open. [Stationary domain flow](design-review/conforming-flow-domains.png) · [Selected transient output](design-review/conforming-flow-transient.png)

Engineering Analysis opens a native flow history from the Results domain-pair table. Net and both directional quantities evaluate on the same sealed interface and original output times. For the Foundation 13 split channel, the net volume crossing between 0.2 and 0.6 s is 8 × 10⁻⁸ m³ and the reverse flow is zero. Chromium changed the chart cursor, exported all three flux checksums and saved the domain pair and quantity on the original archive. Reopening the analysis preserves the dataset revision and source. The earlier exterior boundary history still reproduces the original inlet flow. [Archived domain history](design-review/domain-flow-history.png)

### Native OpenFOAM boundary histories

The worker seals signed boundary flux and area-mean static pressure for every available saved time. Three-dimensional models report volume flow. Planar models divide by the actual extrusion depth. The source pressure and flux checksums and native time directory travel with each sample. Existing archives with only final boundary values still show that final table.

In the 100 × 10 mm channel, Foundation 13 serial and Foundation 14 MPI both preserve the signed inlet flow of −10⁻⁵ m²/s at 1, 2 and 3 s, with opposing outlet flow to within 10⁻⁹ m²/s. On Foundation 13, inlet-minus-outlet pressure decreases from 0.0182342 to 0.0133520 Pa. The Foundation 14 final drop is 0.013364 Pa. The [archived history](design-review/foam-native-flow-history.png) saves the endpoints and native source. Chromium checked the 1 s boundary readout, signed flow, pressure comparison, CSV checksums and reopening at compact width without solving. [Foundation incompressible fluid fields](https://github.com/OpenFOAM/OpenFOAM-14/blob/master/applications/modules/incompressibleFluid/incompressibleFluid.C)

### Native OpenFOAM cells at saved times

[Cell calculations](design-review/native-cell-time-frame.png) follows the selected output time when the archive contains original cell data. Expressions, extrema, sections and weighted distributions use the native cell order and the shared mesh. Saved analyses retain that frame. CSV and HTML carry the saved time, original output directory and native cell data checksum. Earlier archives expose their final native frame. New fixed-mesh transient archives allow 64 MiB of uncompressed intermediate cell fields and keep the final frame when the budget is exceeded. The output-time selector and native availability stay visible to the user.

On the 100 × 10 mm channel, the native area remains 0.001 m² at 1, 2 and 3 s. Area-weighted static pressure falls from 0.0090317133 to 0.0064160823 Pa across the window. Foundation 13 serial and Foundation 14 MPI agreed within 2.1 × 10⁻¹¹ Pa for the three means. The cell hash and speed distribution distinguish the early and final solutions. Chromium compared the two times, saved the 1 s speed histogram, exported the original time and checksum, and restored the analysis at 825 px. Moving meshes and transient 3D qualification remain open.

[Cell time statistics](design-review/native-cell-time-statistics.png) integrates each original cell's pressure, speed or one velocity component between consecutive archived times. It returns the time mean or RMS deviation about that mean. Sections and distributions use the computed cell statistic and the original spatial cell measure. Project reports retain the original time directories and their checksums. Map and distribution CSVs carry the window coordinates and aggregate input and output digests. Arbitrary expressions over a window and motion of native cell control volumes remain open.

For the three saved channel fields over 1–3 s, Foundation 14 gives an area-weighted mean pressure of 0.007384323 Pa and an area mean of the cellwise pressure RMS deviation of 0.000780106 Pa. The maximum cellwise RMS deviation is 0.001507363 Pa. Independent integration of the original samples reproduced all 1,000 cells on both Foundation 13 serial and Foundation 14 MPI. Chromium switched between full and shorter windows and restored the pressure fluctuation section at 825 px. The check used the existing native archives.

### Spectral power schedules for particle exposure

Particle exposure supports independent piecewise-linear relative power for each archived wavelength band. Each table uses the absolute flow clock and holds its last value. Unscheduled bands use their full archived power. Integration uses the original optical cells, trajectory segment dwell times and matching optical batches. The archive retains the original spatial field of each band and the input trace identity. This scaling mode uses a fixed spatial shape.

An analytical two-cell check covers delayed release, independent ramps and an unscheduled band. On the original flow-cell archives, applying 25% at 280 nm changed the mean recovered exposure in that band from 2075.3370 to 518.8343 J/m². The unchanged 254 nm band gave 2938.1142 J/m² in both cases. The resulting total was 3456.9484 J/m². The earlier common schedule gave the expected factor on both bands and their batch standard errors. Chromium validated independent drafts and the [source power report](design-review/spectral-dose-power.png), exported 254 nm power with the original knots and [restored the run's settings](design-review/spectral-dose-compact.png) at 825 pixels. Neither CFD nor ray transport was repeated.

### Particle exposure between archived optical fields

Results integrates on the original particle chords and optical tetrahedra. Select two to four sealed ray solutions at increasing points on the flow clock, beginning at zero. Fluence rate is linear between points and holds its final field after the last time. Spatial and spectral contributions can vary between states with identical meshes, bands and batch counts. The report and CSV retain each source revision and checksum. Error estimates use the summed exposure of each paired batch, including covariance when ray solutions share random draws. Moving optical geometry, mismatched spectral bins and temporal error estimates remain open.

The analytical check covers changing spatial profiles, a delayed release, and cancellation of shared batch fluctuations. The native replay reused six Foundation 14 tracks and a sealed 100 mW ray solution, traced a second 25 mW state on the original mesh, and recovered 6815.3358 J/m² mean exposure over both bands. Every batch and all 525 history samples agreed with the independent common power ramp from 100% to 25% at 2.5 s within relative tolerance 10⁻¹⁰. Chromium submitted the query using the archived states, checked the original ray checksum in the export, and restored the saved settings at 825 pixels. [Report](design-review/archived-optical-exposure.png) · [Restored inputs](design-review/archived-optical-inputs.png)

### Fluid-only derived results and comparisons

The scoped pressure and velocity catalogue now recovers dynamic pressure, total pressure, vorticity, shear rate, divergence and Q. Density comes from the fluid body's material in the sealed solver deck. Gradient recovery uses only the selected fluid elements, including at shared nodes. Samples outside the fluid remain missing. The manufactured affine velocity check confirms that recovery at shared nodes ignores the adjoining solid.

The [saved dynamic-pressure cut](design-review/conjugate-streamlines.png) reopened after reload with its original plane and twelve streamlines. These lines follow the projected field inside the fluid section. The two archived meshes compared at all 129 positions above the fins, with a 1.885% relative L² difference in axial velocity. The scoped comparison requires identical authored geometry and fluid membership. Each value comes from the respective original mesh.

### Exporting scientific figures

Graphics options offers an annotated PNG alongside the raw viewport image. The [dynamic-pressure figure](design-review/scientific-figure.png) uses the archived plot's active scale and engineering units, the cut normal and offset, the orientation axes, the streamline count and the sealed run and field identity. Time, frequency, mode and deformation details appear when present. A clipped colour range is labelled as such.

Chromium exported a 672 × 536 raw scene and a 720 × 785 annotated PNG from the same saved view. The figure retains the exact rendered scene with a separate legend and caption.

### Project reports

Engineering Analysis groups up to twelve saved analyses or named spatial views into an ordered [project report](design-review/project-report.png). Saving captures each definition and source revision. Later edits or removal leave the selected report section intact. On export, the worker re-evaluates analyses from the original archived solutions. HTML sections include methods, data with units, source identity and rendered graphics when available. Browsing earlier report versions and attaching other files remain open.

The stationary heat regression checks archived evaluation, snapshot isolation, stale write protection, replay and removal. Chromium saved a report from the finned plate archive with the mixed outlet temperature first and the through-fin profile second, reopened it after reload and checked the section order, escaped title and sealed artifact identity in the exported HTML.

### Native wall diagnostics in OpenFOAM

After a converged flow study, Foundation 13 and 14 evaluate the exact final saved fields with `foamPostProcess`. Results shows shear magnitude and signed mean tangential traction on no-slip walls. RANS also exposes [wall y⁺](design-review/native-wall-yplus.png). The calculation projects the solver's native traction under its inward-normal convention onto each face and converts kinematic stress to Pa using the archived density. Histograms and means are weighted by physical area or planar length. The archive stores original native face indices, wall boundary IDs, coordinates, native stress and the evaluated quantities, with a separate checksum. The CSV summary carries the run, artifact, native utility and wall face archive identities.

The 4,000-cell planar channel passed against the fully developed Poiseuille traction of 0.6012 mPa on both Foundation versions. It gave a lower end of 0.59757 mPa and a mean of 0.63979 mPa over each wall including the developing entrance region. The two RANS tests checked pressure-derived and native friction, the first cell and wall y⁺. Foundation 14 k–ω SST gave y⁺ from 39.76 to 51.73 and an area-weighted mean of 44.34. Foundation 14 also passed the final saved time check on a two-rank transient channel and the wetted area check on an imported tetrahedral duct. Chromium checked both quantity modes, selection of the opposite wall and the CSV export.

### Native wall histories and maps by time

OpenFOAM evaluates the no-slip faces at each stored time in a single native post-processing pass after reconstruction. Each available output retains its own face values and native field hashes with the original wall geometry. Results opens the map at the active output time or the [wall history](design-review/native-wall-history.png). Early archives retain their final-output maps. If the jobs exceed one million wall-face samples across their outputs, Workbench keeps the final diagnostics and explains the scope.

The history averages native shear magnitude, friction velocity, skin-friction magnitude or y⁺ after evaluating the quantity on each face. Planar cases are weighted by wall length and 3D cases by wall area. The Foundation 14 two-rank laminar channel gave 0.919050, 0.725411 and 0.664668 mPa at 1, 2 and 3 s on its 100 mm wall. The time integral from 1 to 3 s was 1.517270 mPa·s under linear interpolation. In the two-rank Foundation 13 imported duct, the 226-face wall gave 1.016843, 0.906451 and 0.866638 mPa. The independent Foundation 13 k–ω SST startup gave mean native y⁺ of 43.3413, 42.8963 and 41.7748 at 10, 20 and 30 ms. Every archived chart sample matched a weighted reduction of its own wall map. [OpenFOAM post-processing CLI](https://doc.cfd.direct/openfoam/user-guide-v14/post-processing-cli)

In Chromium, the wall editor opened the selected 1 s face map and the weighted history without a new solve. Both exported the native source digests. Saving in the analysis panel and immediately reloading restored Results, the same analysis, and its logarithmic plot scale at compact width. Navigation away from Results can still park the analysis panel with its selection retained.

Inspect wall faces opens a saved-capable Engineering Analysis from the sealed face array. The [planar chart](design-review/wall-profile.png) uses unsmoothed native face-centre samples. The [3D wall map](design-review/wall-traction-map.png) uses the original boundary triangles and can orient to the maximum on the selected wall. Each native face has a location, measure, scalar value and signed tangential traction. The interactive map supports up to 24,000 faces per wall. Statistics use all selected faces. The analysis retains the chosen boundary, quantity and source. CSV, JSON and reports include the archived face checksum and native utility provenance.

The redisplay checks used the archived 200-face RANS wall and the imported duct's 2,618-triangle wall. The latter had wetted area 0.00250615 m² and mean shear 0.95491 mPa. Browser tests located the peaks, exported the face data and reopened saved analyses from both archives. No new solve was needed. Wall histories and replay for solutions without native wall data remain open.

[Friction diagnostics](design-review/wall-friction.png) evaluate friction velocity √(|τwall|/ρ) and skin-friction magnitude |τwall|/(ρ Uref²/2). The archive supplies the density and each face's tangential traction and measure. Friction velocity is evaluated per face before averaging. The chosen reference speed, density, dynamic pressure and face identifiers are in the exported data. [Friction velocity](https://doc.cfd.direct/notes/cfd-general-principles/turbulent-boundary-layers) · [Skin-friction reference convention](https://turbmodels.larc.nasa.gov/Other_DNS_Data/Separation_bubble_2d/NASA-TM-20210020762.pdf#page=11)

The archived Foundation 13 laminar channel gave developed Cf = 1.19857534 from both wall stress and the independently fitted cell pressure gradient at a bulk speed of 1 mm/s. Foundation 14 k–ω SST gave 0.00473806 from the wall and 0.00473173 from the gradient at 4.0152274 m/s. The SST wall's full measure-weighted friction velocity was 0.1953883 m/s. Chromium changed quantity, restored the declared reference after reopening the saved analysis, located the maximum and exported the exact archived faces.

### Approved application icon

The [approved PNG](../../studio/identity/studio.png) and [signed-off multi-resolution ICO](../../studio/identity/studio.ico) are the shared source for the Tk Manager, Qt application, Chromium launch and startup surfaces, web favicon, platform shortcuts and installer assets. The full [wordmark](../../web/public/identity/alpha-numerical-studio.jpeg) stays on the pairing screen. Installed Linux Manager launchers keep their existing file path for switching between older and newer slots.

The browser and launcher use square image boxes. Chromium checked the served asset bytes and loaded the header at 2× device scale. Tk checked the Linux window icon sizes and header at 1× and 2×. Qt loaded the PNG and ICO. The NSIS build was checked locally for the approved embedded icon frames. Physical Windows taskbar appearance remains part of owner acceptance.

### Illustrated analytical reports

Report graphics reuse the Engineering Analysis renderer with a fixed capture width. Legends retain colours and line styles, and captions carry the chart axes and units. Saved profile and history queries retain logarithmic values and frequency scales where the data admit them. Tables allow local horizontal scrolling for wide calculations in narrow browser windows. Individual HTML analysis exports use the same figure assembly.

The [finned plate report](design-review/illustrated-report.png) reopened with the saved logarithmic temperature scale, then exported the 920-pixel temperature curve alongside a mixed outlet integral. Chromium inspected the standalone file at 1,140 and 400 pixels. The duct wall report rendered the saved surface map and included the complete 2,618-face table and face-archive checksum. Both checks used the original solution artifacts.

[Reports with spatial views](design-review/report-with-spatial-views.png) preserve the plot hash and exact version alongside saved analysis sections. The export renders the verified field with its camera, cut, deformation and colour scale using the Workbench VTK pipeline. The finned plate report retained the r52 pressure section with twelve streamlines, the mixed outlet integral and the r51 temperature surface in order. The two rendered figures were 920 × 723 and 920 × 747 pixels. Chromium reopened the report and inspected the HTML at 1120 and 400 pixels. No solve was submitted. The service test checks old plot versions and rejects missing section references.

The desktop launcher now retains report HTML in the project's private exports directory. Chromium routed the complete report through the launcher and reopened the local file with both figures embedded. The launcher accepts international report titles. The rendered HTML has a content security policy for its embedded PNGs and styles.

### Optical media at conforming interfaces

Ray Optics supports a background medium and non-overlapping assignments to selected optical domains. Authored domain media have their own refractive index, attenuation, scattering coefficient and phase settings. The background can use the study's spectral absorption or extinction table. Domain overrides can supply independent absorption or extinction tables with provenance. Shared conforming faces use the native Fresnel path. The archived report reads index and transport coefficients at the actual trace wavelengths without rerunning. The [scoped editor](design-review/led-condenser-medium.png) protects the background assignment and rejects overlapping domain overrides.

The [scoped optical spectrum](design-review/domain-loss-spectrum.png) interpolates the supplied κ before calculating μₐ = 4πκ/λ. For the synthetic 450, 550 and 650 nm benchmark, it gave 0, 14.18182 and 24 m⁻¹ in the slab and zero outside it. Native absorption was 0.145252 W against 0.145195 W from the multiple-pass series, with closure below 3 × 10⁻¹⁴ W. Preflight blocks wavelengths outside the table. Chromium verified draft recovery, scalar fallback and source citation retention in an older archive after the medium was edited.

[Domain absorption](design-review/domain-absorption.png) groups the native tetrahedron tallies before taking batch averages. The slab received 0.03942736 W at 550 nm and 0.1058245 W at 650 nm. Its 1.44 × 10⁻⁶ m³ optical mesh volume gives a mean absorbed power density of 100869.3 W/m³. Summing the two bands within each batch gives a 0.0001970664 W standard error on the total. The surrounding domains and three earlier LED condenser archives give zero bulk absorption. Unit tests check cross-band covariance and agreement with each native power balance. Chromium restored the selected domain and 550 nm cursor and read back the exact all-band power in the CSV without solving again.

At normal incidence, a 10 mm slab with index 1.5 and attenuation 12 m⁻¹ transmitted 0.817574 W, reflected 0.070124 W and absorbed 0.112302 W of the 1 W input. The Fresnel and exponential series for multiple passes gives 0.818416, 0.069035 and 0.112549 W respectively. Absolute closure was 3.4 × 10⁻¹⁴ W. The pre-existing homogeneous two-line regression also passed. Interface orientation and unpolarized Fresnel power follow the established refraction model. [Material discontinuity theory](https://doc.comsol.com/6.4/doc/com.comsol.help.roptics/roptics_ug_optics.6.63.html)

The 29th [engineering tutorial](design-review/led-condenser-gallery.png) uses original CAD for a baffled housing, cylindrical N-BK7 lens and a 2.5 mm slit. Its XY thumbnail is made from the native fluence grid. A collimated 1 W two-line LED surrogate gives 0.82308 W on 6,747 optical tetrahedra and 0.84276 W on 29,203 tetrahedra. The two lesson mesh line powers are 0.48937 and 0.33371 W. The index-matched control gives 0.24878 W, against 0.25 W from the aperture ratio. The mesh difference concerns geometric resolution and is larger than the optical batch errors. The [archived result](design-review/led-condenser-results.png) shows the detector, domain dispersion and default section. The lens model uses the catalogue dispersion at 450 and 630 nm with zero bulk attenuation. [SCHOTT N-BK7 data sheet](https://media.schott.com/api/public/content/41e799d0bf874807a0bb8e702fbb75b5?v=54856406#page=1)

### Directional interface detectors

The [lens entrance detector](design-review/lens-entrance-spectrum.png) measures signed net transmission through the flat air–glass interface along +X. The N-BK7 run gave 0.92643 W there and 0.82308 W at the slit. With the lens index matched to air, the entrance gave 1 W and the slit 0.24878 W. Directional modes orient crossings by the face normals. The detector axis must cross every selected face.

At the absorbing slab entrance the +X forward and backward powers were 0.9594979 and 0.0275658 W. Taking the opposite reference axis gave −0.9319321 W, matching reflected minus emitted power to 10⁻¹² W. The slab test also checks the neutral effect of the detectors, rejected exterior selections for directional modes, and surface exposure on the two exterior detectors. Chromium reopened the slab and lens detectors, checked signed spectra and exported the reference axis with the exact archived powers.

[Detector surface maps](design-review/interior-detector-map.png) show the archived detector response on its original triangles. Interior detectors use the directional tallies and retain the signed reference axis. The net map uses a zero-centred colour range. Boundary totals and the batch error use the same optical samples as the detector spectrum. Chromium opened the historical absorbing slab from the Detector spectrum, switched to 550 nm and recovered −0.27887462 W over the 144 mm² entrance with a 0.000310664 W batch standard error. Export retains the detector, axis, band, area and signed power. Reopening restored the detector and band. The native regression compares the map integral and error with the spectrum at 550 nm and over all bands. The replay used the original trace.

### Surface emission into an adjacent medium

The [Surface Source editor](design-review/interface-source.png) assigns an emitting side on a shared CAD face. The chosen domain must touch every selected face. The CAD inventory validates the association when rebuilding. If the side loses its verified identity, the editor asks for a new selection. Each archived trace records its emitting domain and face IDs.

For a 12 × 12 mm interface at 1000 W/m², the native trace launched 0.144 W. Emission into a 30 mm absorbing domain gave 0.10667782 W transmitted and 0.03732218 W absorbed, matching 0.144·exp(−0.3) W for the transmitted power. Emission into the lossless domain produced 0.144 W at its detector. Chromium changed the side and reopened both archives. The test also enlarged the shared face and verified that the previous source requires reassignment.

### Independent emission spectra

Surface and region sources can specify their own physical line weights or tabulated density. The Ray Tracing study defines the calculation wavelengths or band edges and provides the default spectrum. Finite bands integrate a piecewise-linear density. A discrete study requires the nonzero lines to match its wavelengths. Each source can normalize to its full radiant power or to the selected interval when the study has finite bands.

The [archived source spectrum](design-review/optical-source-spectrum.png) reports the specified, launched and excluded power with the input citation. A surface source specified 2 W across 480 and 520 nm. The 500–600 nm window retained 1 W. A region source with constant density from 480 to 620 nm launched its specified interval power of 0.7 W and had 0.28 W of inferred power outside the interval. Native emission and the lossless outlet detector both gave 1.35 W in 500–550 nm and 0.35 W in 550–600 nm. A discrete trace gave 2 W at 520 nm, 0.7 W at 570 nm and zero at 650 nm. Measured ray files and the shared default spectrum passed their existing regressions. Chromium changed the draft spectrum, restored it after switching modes and exported the earlier archived native spectrum without tracing. [Geometrical optics source wavelength settings](https://doc.comsol.com/6.4/doc/com.comsol.help.roptics/roptics_ug_optics.6.60.html)

### Staggered-pin coolant insert

The [30th engineering lesson](design-review/pin-insert-gallery.png) follows water through an original tapered passage with five parameterized pins. The thumbnail is the piecewise-constant original cell speed at mid-depth. Study uses steady, incompressible, isothermal Foundation 14 flow. The lesson provides a [native cell section](design-review/pin-insert-section.png) and a [centre-pin friction map](design-review/pin-insert-friction.png) from the selected archive. The wall shortcut identifies a unique pin in the archive by its physical location and measure.

At 6 mm/s both native meshes gave 12.96 mL/min and a net volume imbalance below 2 × 10⁻¹⁶ m³/s. The 6,581-cell mesh gave 0.189502 Pa pressure drop and centre-pin mean Cf of 0.214869. The 14,153-cell mesh gave 0.211917 Pa and 0.245543. The archived triangular wall measures are 45.791 and 46.217 mm², against the cylindrical CAD area of 47.124 mm². The lesson compares the pressure and wall results across meshes while holding inlet speed and coefficient reference fixed. Tk displayed the lesson under the Fluid flow filter at regular and compact sizes. Chromium opened both archived lesson views and exercised the guided steps without another solve.

### Structural vibration from archived results

Results recovers the structural velocity and acceleration phasors from the original displacement at every sealed frequency. The convention is exp(+iωt) with v = iωU and a = −ω²U. Component amplitudes, real and imaginary parts, vector cycle peak and vector RMS are available on the original mesh. The vector peak allows different component phases. A circular vector has equal peak and RMS norms. A linearly oscillating vector has a peak √2 times its RMS norm.

The damped rod regression solved six frequencies, then compared the complex tip acceleration and velocity with the analytical displacement derivatives to relative tolerance 2 × 10⁻⁴. The 1261.886 Hz tip acceleration was about 2125.92 m/s² with a 91.715° X phase. The 1135.698 Hz frame gave 989.41 m/s² at the tip. Chromium opened the mapped peak, saved the X component [polar response](design-review/structural-motion.png), exported its six original frame hashes and reopened the query at compact width. The workflow reuses the fixed 3D archive. Prestressed harmonic response remains open. [Frequency-domain conventions](https://doc.comsol.com/6.3/doc/com.comsol.help.sme/sme_ug_theory.06.053.html)

[Elastic stress from the harmonic archive](design-review/harmonic-elastic-stress.png) recovers the six complex tensor components from small strains and the two isotropic constants in the sealed Elmer input. It uses Jacobian-weighted gradients on the original tetrahedra. The stress accounts for the damped displacement and excludes viscous stress. Nodal von Mises peak and RMS reduce the complete stress cycle. The equivalent stress has no phasor phase. Evaluation is restricted to one homogeneous elastic domain on the fixed reference mesh.

Frequency Domain also runs native Elmer harmonic elasticity on fixed plane-stress, plane-strain and axisymmetric sections with optional Rayleigh damping. Stress recovery applies the matching section law. The axisymmetric hoop strain uses the radial gradient on the axis. A nonzero-Poisson-ratio control distinguishes the three constitutive relations. The 400 mm clamped specimen passed comparisons of complex displacement, acceleration and axial stress at 10, 25, 32 and 48 Hz within 0.05%. The axisymmetric stress phase at Y = 200 mm was −112.8298° at 32 Hz, compared with −112.8292° analytically. Chromium mapped the exact 32 Hz frame, exported the four complex samples and reopened the saved phase response at 825 pixels. [Section frequency response](design-review/section-harmonic.png)

Native unloaded modes are available for fixed planar and axisymmetric sections. The slender planar cantilever gave 1.00798 and 6.25633 Hz, within 2% of the first two Euler–Bernoulli modes. The fully revolved rod gave 31.25000 and 93.75000 Hz, matching the first two axisymmetric longitudinal modes with the expected signed midpoint displacement. The Results renderer applies in-plane deformation to modal and harmonic section vectors and keeps the original scalar and field checksum. Chromium opened the second axial mode, exported its metadata, applied automatic deformation and displayed the reference outline at 825 pixels. A 32 Hz archived planar phasor also retains its source when display phase changes. [Section eigenmode](design-review/section-modes.png)

Planar Cartesian sections now admit prestressed eigenfrequencies and linear buckling. With 500 Pa axial compression, the 400 × 20 mm plane-stress cantilever gives 0.79928 Hz in its first mode, down from 1.00798 Hz unloaded. The first load factor is 2.56574 against the Euler value of 2.57021. The loaded studies reuse one native mesh. Chromium compared the saved frequency and load factor, exported the latter as dimensionless metadata and displayed its reference outline at 825 pixels. Axisymmetric eigenfrequency admission remains scoped to unloaded modes. [Planar buckling mode](design-review/planar-buckling.png)

At the rod midpoint, the complex axial stress and cycle peak matched the analytical damped solution at six frequencies within 4 × 10⁻⁴ relative error. Pure hydrostatic stress gave zero von Mises. Out-of-phase normal and shear components with individual equivalent amplitudes of 100 and 80 Pa gave a combined peak of 100 Pa and RMS of 90.554 Pa. A general six-component tensor was also checked against direct evaluation at 65,536 phases. Chromium restored the saved XX component phase and exported the matching six native frame digests. [Frequency-domain stress and cycle maxima](https://doc.comsol.com/6.4/doc/com.comsol.help.sme/sme_ug_modeling.05.007.html)

### Native mesh checks before flow solve

Build mesh on an OpenFOAM study generates the native cells and runs the selected Foundation checkMesh as a supervised mesh job. Its archive contains topology, the original cell centres and connectivity, and the verified checker log. Show mesh renders the native Quad4 or Tet4 mesh, with corner-based quality and sections where applicable. Native mesh checks expose geometry and face measures. Flow quantities require a solved archive. Solve continues to validate the mesh with its own case input and exact selected installation.

The planar channel verifies 4,000 cells, 7,780 internal and 440 physical exterior faces on Foundations 13 and 14. The 26,301-cell Foundation 14 coolant insert returned maximum non-orthogonality 68.13535° and maximum skewness 0.98936. Chromium opened the [archived native check](design-review/native-mesh-preflight.png) in Mesh. The scope was checked separately from the Study solver settings. After a local size change the completed rebuild opened the pinned face range. The [comparison](design-review/native-mesh-preflight-comparison.png) gave 1,063 of 46,232 versus 1,169 of 49,406 internal faces in skewness [0.4, 0.75]. The difference was −0.06684 percentage points. Chromium re-opened the saved comparison, exported both archive hashes and checked the compact layout. The preflight replays submitted no new flow solves.

### Imported STEP with Foundation 13

Study offers installed Foundations 13 and 14 for a single-domain, laminar tetrahedral project. A saved study retains its explicit version. For a new compatible study the configured default applies. The selected installation must provide its native `checkMesh` before a CAD mesh can run. Its executable digest is part of the resolved job profile. Three-dimensional RANS and the RNG and realizable k–ε models continue to require Foundation 14. [Foundation 13 mesh description](https://doc.cfd.direct/openfoam/user-guide-v13/mesh-description) · [Foundation 13 checkMesh](https://cpp.openfoam.org/v13/applications_2utilities_2mesh_2manipulation_2checkMesh_2checkMesh_8C.html)

The stationary 80 mm duct passed the same native assertions on both versions with 9,281 tetrahedra. Foundation 13 gave a 0.03085880 Pa pressure drop, 7.7373233 × 10⁻⁸ m³/s inlet flow and absolute imbalance of 3.40 × 10⁻¹⁷ m³/s. Its native checker reported 67.03004° maximum non-orthogonality and 0.78891 maximum skewness. The derived velocity, native wall area, particle residence time and sectional rendering each passed their checks. A separate Foundation 13 run on two MPI ranks reused the authored 35 mm STEP startup. It preserved outputs at 1, 2 and 3 s and closed the final 10⁻⁷ m³/s flow to 5.50 × 10⁻¹⁸ m³/s. Both controls used the original editable STEP input.

Chromium switched the [imported STEP study](design-review/foundation-13-step-study.png) from Foundation 13 to 14 and back. Each commit cleared its applied draft before exposing the saved revision. A page reload preserved the bound version and reopened the archived native boundary measurements, including at a compact viewport, without another solve.

### Stationary Elmer conduction on an imported STEP solid

A single 3D STEP solid can use stationary Heat Transfer in Solids. The isolated CAD worker builds and optimizes curved Tet10 elements. The native handoff checks the inventory, original asset digest, mm units, topology, positive minSICN and archived mesh digest. The solver reads the verified mesh and reviewed geometry inventory from the project. Unsupported studies report their scope in preflight. The existing isolated Tet4 handoff produced the original boundary groups in a separate compatibility check. [Gmsh high-order meshing](https://gmsh.info/doc/texinfo/gmsh.html#Other-mesh-commands)

The [imported control](design-review/step-conduction-import.png) is a 40 mm bar drilled along its axis. Its coarse curvature mesh was rejected for inverted elements. Resolving the bore produced 8,383 quadratic tetrahedra with minimum minSICN 0.26423. The stationary Elmer [solution](design-review/step-conduction-result.png) gave 309.999997 K as the volume mean. The [axial profile](design-review/step-conduction-profile.png) differed from the 320–300 K analytical line by at most 3.04 × 10⁻⁶ K. Outward heat rates were −0.65717033 and +0.65717026 W, against ±0.65716815 W from the CAD area and conductivity. Chromium inspected the import, opened the field and exported the checked profile at widths down to 825 px.

### Shared thermal interfaces in imported STEP

Elmer conducts across conforming shared faces in a connected STEP solid set. Each body retains its material, load and mesh region. The isolated mesher builds the same Tet10 mesh for the stationary and time-dependent studies. The mesh validator checks element quality in every preserved region.

The [two-body section](design-review/step-interface-result.png) uses conductivities of 10 and 25 W/(m·K) and has a 100 mm² shared face. The heat-transport solution on 915 quadratic tetrahedra reaches 309 K at the interface. The [axial profile](design-review/step-interface-profile.png) agrees with the analytical slopes of −1,250 and −500 K/m to within 10⁻⁷ K at all 31 checked positions. In a time-dependent study on the same mesh, each region receives heating proportional to its own volumetric heat capacity. Four outputs match the uniform 0.25 K/s rise within 10⁻⁷ K, ending at 300.5 K. The previous stationary archive remains available. Imported contact assemblies remain open.

### Finite deformation of planar and axisymmetric sections

Standalone stationary solids now accept Saint Venant–Kirchhoff finite deformation in plane strain, plane stress and full axisymmetry. The restrained 40 mm section reaches 4.8 mm axial extension and 0.1272 axial Green–Lagrange strain in all three controls. Displacements match the affine analytical fields to within 2 × 10⁻¹⁶ m. The plane-strain and axisymmetric sections have 170.9568 kPa axial native stress. The plane-stress section has 151.9616 kPa axial native stress and zero out-of-plane stress. Chromium inspected the [plane stress](design-review/finite-plane-stress-input.png) and [axisymmetric](design-review/finite-axisymmetric-input.png) settings at 825 pixels and plotted the [original axisymmetric strain at physical deformation scale](design-review/finite-axisymmetric-result.png). [Elmer ElasticSolver](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/ElasticSolve.F90)

Native nodal reactions are available for fixed and prescribed-displacement supports in stationary small-strain and finite-deformation studies. The planar report uses force and moment per metre of section depth. The axisymmetric report integrates the axial reaction over the full revolution. Finite-deformation moments use the deformed nodal positions. The 3D bar gives −11.55 N in both kinematic formulations. The finite plane-stress clamp gives −1519.616 N/m and changes its moment to +4.558848 N·m/m when the origin shifts to Y = 2 mm. The full cylinder gives −53.707663 N along the axis. Chromium verified both scoped exports at 825 pixels, including the original loads digest and the moment origin. [Planar clamp](design-review/planar-support-reactions.png) · [Full-revolution support](design-review/revolved-support-reactions.png)

### Compressible neo-Hookean solids

Finite Elastic Material selects the native displacement-only compressible neo-Hookean law in stationary 3D, plane strain and axisymmetry. It uses the assigned Young’s modulus and Poisson’s ratio. An authored total force uses the original loaded area and keeps its resultant as the face deforms. Results labels the archived material law and the Cauchy stress measure. [Material law](design-review/p3d-neo-hookean-input.png) · [Elmer finite elasticity](https://www.nic.funet.fi/index/elmer/doc/ElmerModelsManual.pdf#page=64)

The 40 mm extension controls impose 2.5% transverse contraction and reach 12% axial extension. Every native displacement matches the affine solution within 20 nm. All three normal Cauchy stresses match the analytical law within 0.2 Pa. The 3D and full-revolution axial stresses are 120.669877 kPa, and the axisymmetric hoop stress is 6.543832 kPa. The plane-strain axial and out-of-plane stresses are 128.436630 and 35.249817 kPa. The reactions are −11.471180 N in 3D, −36.037775 N in the full revolution and −1252.257143 N/m in plane strain. Chromium changed the authored law and reopened the original result, exported the [reaction checksums](design-review/p3d-neo-hookean-results.png), and plotted the [Cauchy stress at 1× deformation](design-review/p3d-neo-hookean-stress.png) at 825 px. The previous Saint Venant–Kirchhoff control also passed. Nearly incompressible mixed elements, neo-Hookean plane stress and path-dependent inelasticity remain open.

Load increments in stationary Solver settings advances the authored forces, pressure and prescribed displacements from their zero-load values. Each converged field initializes the next increment on the same native mesh. A failed increment stops the study and identifies its load fraction. The archive contains the full-load field, all completed fractions and the last native nonlinear relative change per increment. Single-increment studies keep their existing behavior.

The 40 mm 3D control reaches 25% axial extension and 10% transverse contraction in eight equal increments. It converges in four Newton iterations per increment, with relative change between 9.5 × 10⁻¹² and 3.3 × 10⁻¹¹. The axial Cauchy stress is 227.191358 kPa and the original support reaction is −18.402500 N. Both agree with the analytical deformation gradient and nominal traction. Chromium read the [eight-increment setting](design-review/p3d-load-continuation-study.png) and exported all fractions and the full-load mesh and solution digests from [Results](design-review/p3d-load-continuation-results.png) at 825 px. Adaptive increments and separate intermediate field datasets remain open.

### Local volume ratio in finite deformation

Results recovers the signed nodal volume ratio J = det(I + H) from the physical displacement gradient H on the original mesh. Plane strain retains unit out-of-plane stretch and axisymmetry includes hoop stretch, including its regular limit on the symmetry axis. The native archived input identifies eligible stationary finite 3D, plane strain and revolved solids on one simplex domain. Plane-stress archives have no recovered thickness stretch. A zero or negative J flags a singular or inverted recovered gradient. Display deformation leaves the numerical field unchanged.

The 12% neo-Hookean tensile extension with transverse contraction gives J = 1.0647 in 3D and on the axisymmetric mesh, and J = 1.092 in plane strain. All recovered nodes agree within 2 × 10⁻⁶. The eight-increment 3D test gives J = 1.0125. In the waisted bushing, the 80 kPa archive gives a minimum J of 0.91056 and the 40 kPa archive gives 0.96255 on the original mesh. The refined 80 kPa run gives 0.90152, so the pointwise minimum remains sensitive to mesh refinement. Chromium exported the dimensionless extrema with the original mesh, field and solution digests and opened the [1× bushing field](design-review/p3d-finite-volume-ratio.png) at 825 pixels.

### Compression of a waisted elastomer bushing

The [editable engineering lesson](design-review/p3d-elastomer-bushing-gallery.png) uses a 20 mm axisymmetric bushing with a through bore, tapered shoulders and a bonded mounting seat. Six load increments apply 80 kPa to the deforming upper face. The 343-element solution gives a 52.47745 N seat reaction, 1.54491 mm mean nodal shortening on the upper face and 113.9625 µm radial travel at the waist probe. Independent integration of the deformed face area reproduces the reaction to within 10⁻⁵ relative. At 40 kPa on the same mesh, the reaction is 24.97647 N and the probe travels 81.1047 µm. The graph shows the nonlinear change along the complete meridian.

Refining from 343 to 600 elements changes the original reaction by 0.01091 N, the mean shortening by 1.224 µm and the waist reading by 0.0824 µm. The gallery thumbnail uses signed radial displacement on the native 1× deformed shape. Chromium exercised all five guide steps at 825 px and exported both [radial profiles](design-review/p3d-elastomer-bushing-profile.png) and the [full-revolution reaction](design-review/p3d-elastomer-bushing-reaction.png) with their original archive checksums. Tk displayed the lesson at 1230 × 690 and 860 × 540. A 150 kPa trial lost convergence at the 125 kPa increment.

### Small-strain elasticity on imported STEP

Stationary linear elasticity uses the same isolated STEP mesh handoff and preserves conforming bonded interfaces. Two imported 4 mm coupons with different moduli carry a 16 N end load through a 16 mm² shared face. Native axial stress agrees with 1 MPa within 10 Pa. The axial displacement is 40 nm at the interface and 60 nm at the loaded end, with all 33 profile samples within 10⁻¹² m of the analytical solution. Chromium opened the historical [deformed view](design-review/step-elasticity-shape.png) with a factor of 10,000 and reference outline. The [PNG](design-review/step-elasticity-figure.png) shows the displacement scale and exact deformation factor. Imported finite deformation, transient elasticity and contact remain open.

### Orthotropic solid heat conduction

The [material editor](design-review/directional-thermal-material.png) switches between scalar conductivity and a model-aligned orthotropic tensor. It keeps both definitions in the project. The native Elmer material uses a 2 × 2 tensor in a planar solid and a 3 × 3 tensor in a spatial solid. The same tensor determines the native heat-flux result. The current formulation uses positive constant axis values and Cartesian solid domains. [Elmer Models Manual](https://www.nic.funet.fi/pub/sci/physics/elmer/doc/ElmerModelsManual.pdf#page=8)

[Material axes](design-review/rotated-conductivity.png) now accept a fixed orientation for each Cartesian solid material assignment. Planar models rotate about component Z. Spatial models rotate about fixed component X, Y and Z, in that order, using the right-hand convention. Elmer receives the symmetric tensor formed by rotating the principal values. The material draft and committed revision retain the angles as well as the principal values. [Elmer conductivity tensor input](https://elmerfem.org/elmerice/wiki/lib/exe/fetch.php?media=courses%3A2020%3A2020_11_elmersif.pdf#page=7)

The 45° planar control returns (2500, 1500) W/m² with a linear 200 K/m temperature gradient. The spatial control uses 30° about Y followed by 45° about Z and gives (2050, 1050, −1102.27038) W/m². Both native vector fields match the imposed solution within 2 × 10⁻⁵ W/m². Chromium rejected an out-of-range value, restored the unsaved −45° rotation after browsing the library, then reopened the saved 90° assignment at 825 px. The numerical scope is constant positive principal conductivities and a constant orientation.

With a 20 K difference, the 50 mm planar model returned 2,000 W/m² along Y for kᵧᵧ = 5 W/(m·K). The 100 mm spatial model returned 4,000 W/m² along X for kₓₓ = 20 W/(m·K). The transverse heat-flux components were zero to within 0.00001 W/m². The planar BDF2 run reused the mesh and matched the analytical Fourier series at its midpoint within 0.014 K at 50, 100 and 150 s. Workbench retained the inactive scalar and directional values when switching modes and reopening the project. The rendered property panel was also checked at compact width.

### Laminated heat spreader

The [33rd engineering tutorial](design-review/laminated-spreader-gallery.png) has an editable power-module contact, a chamfered laminate and two cooling tabs around a parameterized connector relief. The gallery thumbnail uses the solved temperature field. The model delivers 24 W/m through its heater edge and loses the same heat at two tabs. Their mean temperature matches 318.15 K for both material orientations.

The original 25 and 5 W/(m·K) directional values give a peak of 320.889 K. Rotating the material by 90° about Z gives 330.598 K on the same mesh. The [tutorial plot](design-review/laminated-spreader-comparison.png) compares both solutions at all 81 common positions along the upper branch. Chromium opened the guide, selected the archived solutions and exported the comparison. Native Manager rendered the card at regular and compact widths.

### Signed field differences

Fields & probes opens a saved analysis that subtracts the selected nodal scalar B − A. Both solutions must carry the identical sealed mesh, component, study, solver, field semantics, physical units and stationary or time coordinate. The query reads both original archives and compares corresponding nodes directly. The Cartesian fixed-mesh scope covers temperature, displacement, stress, small strain, plate deflection, velocity and concentration defined throughout the mesh. A saved result restores the original pair, cut, camera and colour scale. CSV, JSON and reports retain the two sources and the signed field checksum. The map uses a symmetric zero-centred scale by default. Plot exports use the graphics PNG command. Report export includes the nodal extrema and their provenance.

The [laminated spreader difference](design-review/laminated-spreader-difference.png) has 2,336 nodes. The minimum is −0.082677 K and the maximum is +9.773205 K. Both were verified against the original solved temperature arrays. A 3D bar sweep with a 20 K change at one end gives 10 K at its midplane and 20 K at the end. A third result with a different bar length is excluded. Chromium verified candidate selection, both extrema, CSV provenance, the zero-centred map and reopening at 825 px. The graphical checks reused the existing archives.

The [second-species comparison](design-review/species-difference-compact.png) matches the authored interface ID in both saved revisions. Increasing its prescribed 3D inlet concentration by 1.5 mol/m³ shifts all 512 nodes by 1.5 mol/m³ within 10⁻⁸ mol/m³ on the same mesh. The archived paired and isolated solutions give an exact zero difference for the same species. The reference list and direct query reject the reused symbol `c` when it belongs to a different interface after deletion. Chromium saved the c2 analysis, exported both source IDs and the difference checksum, and reopened its map at 825 px.

### Cartesian sampling grids

Fields & probes can sample a fixed Cartesian solution on an orthogonal plane or through a volume. Bounds are editable in physical units and each axis has its own sample count. Every value is interpolated on the original elements. Points outside the available field are stored as empty and shown in grey. The volume view changes slice orientation and position on the same evaluated grid. Grid data, source and sample digests are available as CSV, JSON and HTML with a figure. The saved query restores the source, bounds and counts, and Workbench remembers the current slice and selected sample. Reusable arbitrary plot group datasets, moving grids and native cell quantities remain open.

The existing 2D and 3D diffusion archives cover 10 of 28 and 20 of 112 test locations, respectively. Each valid sample follows the independent analytical concentration profile within 10⁻⁸ mol/m³, and all other locations are empty. The [cassette plane](design-review/cartesian-grid-plane.png) contains 399 valid points out of 625. Chromium inspected the plane and the [3D sampling grid](design-review/cartesian-grid-volume.png), exported each figure and dataset, restored the selected Y slice on reload and checked the 825 px layout. These graphical checks reused sealed solutions.

### Spatial profiles at saved times

Line profile overlays two to four saved times at the same physical positions on one fixed Cartesian mesh. The chart uses a shared scale, draws gaps for samples outside the field and opens the selected field and path at their exact archive frame. The analysis keeps the source, path, sampled times and sample count. Reopening the same saved version restores the inspected time, cursor and distance unit. CSV, JSON and the illustrated HTML report include the source revision and the original field checksum for each time. Moving, revolved and scoped domains remain open for this comparison.

The radiative-cycle replay used 41 points across a 40 mm line spanning a 30 mm solid. Each of the curves at 20, 60 and 80 s matched its single-frame profile at all 31 valid positions. The five points beyond each end stayed empty. Temperature at the midpoint was 295.745629, 302.971547 and 302.884811 K. The service rejected repeated, unordered and out-of-range frames. Chromium checked the 65-position plot and all three export formats, then restored the 60 s selection, millimetres and the 5.625 mm cursor at 825 px. The replay used the existing solve. [Profile controls](design-review/time-profiles-settings.png) · [Overlay](design-review/time-profiles-chart.png) · [Compact overlay](design-review/time-profiles-compact.png)

### Archived surface annotations

Locate extrema can add a named nodal minimum or maximum to a saved surface plot. The annotation stores the archive address, node and label. When reopening the named plot or restoring the last view, the service recomputes the coordinates and value on the verified field and selects the first node on ties. PNG and HTML report exports include the marker, saved value and source. Free spatial annotations and annotations on cut, deformed or volume views remain open.

In the archived radiative cycle, the maximum at 80 s is 302.893084 K at node 16, at (0, 6.25, 4) mm. The service rejected a different node and retained the original note after the next plot version omitted it. Chromium saved the annotation, reopened the project and exported the [annotated figure](design-review/extremum-export.png) and an HTML report. The original solver revision and run count stayed fixed. [Saved Workbench view](design-review/extremum-saved.png)

### Parallel scalar sections

The Cut plane controls add up to two parallel or independently oriented planes on one fixed tetrahedral field. Each plane reports its physical offset, area and area-weighted mean, and all planes share one colour scale. The project plot stores their offsets, normals, palette and camera. CSV identifies the plane, normal and sealed mesh and field for each display triangle. Each slice evaluates the same scalar on linear display subcells. Native cell data, moving meshes and per-plane vector overlays remain open. Related CAE conventions for coordinate-based section entry and a common contour range are documented in [COMSOL Multislice](https://doc.comsol.com/6.3/doc/com.comsol.help.comsol/comsol_ref_results.37.145.html) and [Ansys CFD-Post contour ranges](https://ansyshelp.ansys.com/public/Views/Secured/corp/v271/en/cfd_post/CIHCBBEE.html).

The [conductive bar replay](design-review/parallel-thermal-sections.png) gives 320 K, 310 K and 300 K at 25, 50 and 75 mm, respectively. Each plane has an area of 0.0002 m². The combined mesh has 282 display triangles and reproduces each separate cut. Chromium corrected a duplicate position, exported all three planes, saved the named plot and reopened it at 825 px. Moving or adding a plane refits the view to include the full stack.

The [independent sections replay](design-review/independent-thermal-sections.png) uses the same 100 × 20 × 10 mm archive. The X plane at 50 mm and the Y plane at 4 mm both give an area mean of 310 K. The oblique plane has normal (1, 0, 1)/√2 and signed offset 58.3363 mm. Its area is 0.000282843 m² and its mean is 299 K. Each result agrees with an individually requested section. Chromium corrected a coincident plane and an out-of-range offset, verified every exported vertex against its plane, then restored the named view at [825 px](design-review/independent-thermal-sections-compact.png). A tetrahedron benchmark checks analytical areas and means and validates duplicate rejection with reversed normals.

### Archived scalar volume rendering

Volume draws a whole-domain scalar from a sealed stationary or fixed transient tetrahedral field. The reader samples linear tetrahedra or the same linear subdivisions used for Tet10 cuts. The grid has 32, 48 or 64 samples on its longest axis. Its binary mask omits points outside the mesh, and nearest interpolation in the volume renderer keeps the transfer function inside that mask. The camera, palette, opacity, lower threshold and sampling resolution are retained in the named view. Changing opacity or threshold repaints the loaded texture. The method supports up to 100,000 parent tetrahedra and preserves native values for quantitative queries. [VTK binary volume mask](https://vtk.org/doc/nightly/release/9.6/html/classvtkGPUVolumeRayCastMapper.html)

The archived 3D bar reproduced its linear temperature field to within 3 × 10⁻⁶ K at the sampled centreline points. In the [offset duct](design-review/offset-duct-volume.png), the velocity magnitude draws the high-speed core around both turns and leaves the space outside the sealed fluid mesh transparent. Chromium monitored scene requests during opacity changes, switched to the surface, then opened the named volume at 64 samples and retained its settings after reopening at 825 px. This replay used software WebGL2 and the existing flow solution.

Crop volume retains a global axis-aligned box in metres. The VTK GPU mapper crops the existing masked texture inside six planes, preserving the full mesh outline and scalar range. Chromium isolated the inlet bend at X ≤ 16 mm, rejected reversed bounds, verified that editing the crop requested no new samples, restored the named coordinates in the 825 px viewport and reset to the full duct. The annotated figure carries the grid dimensions, physical box and original field checksum. Quantitative queries use the full original archive. [Crop controls](design-review/offset-duct-volume-crop.png) · [PNG export](design-review/offset-duct-volume-crop-figure.png) · [VTK cropping coordinates](https://vtk.org/doc/nightly/release/9.6/html/classvtkVolumeMapper.html)

[Fluid-domain volume](design-review/fluid-pressure-volume.png) uses only the tetrahedra and scalar range of a field archived on the fluid in conjugate heat transfer. The analytical two-tetrahedron control recovers the linear values in the selected domain and masks out the adjacent tetrahedron. The finned plate archive produces 8,425 valid samples on a 48 × 20 × 11 grid, with dynamic pressure spanning 0 to 12.64694 mPa on the original fluid nodes. The plot records the existing archive address and verifies that a crop intersects the selected domain bounds. Chromium recovered the named 64-sample view and its opacity and threshold at 825 px. The [PNG](design-review/fluid-pressure-volume-figure.png) identifies the fluid domain and carries the evaluated field checksum. Native cell averages and moving mesh volumes remain open.

### Time-weighted field maps

Fields & probes opens a map of the mean or RMS deviation at every node of a sealed Cartesian or meridional field. The chosen start and end times include every archived frame between them. The calculation integrates the linear interpolant and retains each input field checksum and the output hash. A missing or incompatible frame rejects the query. The saved analysis restores the window, quantity and map, and Project Reports embeds the annotated figure. This measures variation resolved by the saved frames. Moving meshes, native cell averages and unresolved turbulence remain open.

An irregular time grid with a linear reference recovered the analytical mean and RMS, including a small variation on a large offset. The archived species decay gave a mean of 0.7822197 mol/m³ and an RMS variation of 0.06770460 mol/m³ over 0.1–0.4 s. The foil heater over 0.4–1.6 s gave nodal means of 300–312.9704 K and RMS deviations of 0–4.444644 K. Independent integration matched all archived nodes. Chromium exercised the two statistics, linked map, checksummed CSV, saved analysis at 825 px and HTML report with its field image. [Foil map](design-review/temporal-field-map.png) · [Restored analysis](design-review/temporal-field-analysis.png)

The insulated thermoelastic cylinder gives 302 K and 0.5773502692 K RMS deviation at each meridional node over the 0.5–1.5 s window. Both agree with the constant 2 K/s ramp. Chromium verified the original three field hashes, rendered the [meridional map](design-review/temporal-meridian-map.png), and reopened the [saved window](design-review/temporal-meridian-analysis.png) at 825 pixels. The exported HTML report includes the figure and the archived times.

### Spatial streamlines from saved CFD

Results opens one point or up to eight equally spaced line seeds inside the sealed fluid mesh. It traces either or both directions of the local velocity using adaptive arc-length integration and native finite-element interpolation. The result reports signed distance, interpolated speed and the exterior boundary or the reason integration stopped. The query preserves the velocity field, mesh and exact frame. The report and CSV include their provenance and the calculated line checksum. Three-dimensional curves use a translucent velocity surface. The speed chart and sample table select the same marker in Graphics.

Three archived [offset-duct curves](design-review/spatial-duct-streamlines.png) crossed both bends, hitting inlet Boundary 1 in reverse and outlet Boundary 14 in the forward direction. From the central seed at X = 4 mm the forward arc length was 35.195 mm and the end point was X = 36 mm. An analytical control with spatially varying speed verifies both integration signs and the separate length cap. The archived Foundation 13 startup gives outlet speeds of 1.544 and 1.907 mm/s at saved times of 1 and 3 s on the same seed and mesh. Chromium exercised the linked marker and CSV, then reopened the saved analysis at [825 px](design-review/spatial-streamline-analysis.png) without submitting a solve. The route covers up to 100,000 fixed Cartesian tetrahedra in one fluid region. OpenFOAM uses the archived cell-to-node reconstruction. Native cell-centred, scoped multiregion and moving-domain integration remain open.

### Partition with work-plane faces or planar curves

[Geometry > Partition](design-review/partition-editor.png) divides selected solids with cutting faces from a work plane or divides planar regions with curves. OpenCASCADE preserves the original measure and creates conforming interior interfaces. The portion of the cutter outside the resulting domains is removed. An operand that misses the selected objects leaves a diagnostic and the previously verified build remains accessible. [Gmsh OpenCASCADE fragment](https://gmsh.info/doc/texinfo/#gmsh_002fmodel_002focc_002ffragment)

The 3D control cuts a 100 × 20 × 10 mm bar at X = 35 mm. It produces 7 and 13 cm³ domains and one 200 mm² [shared face](design-review/partition-interface.png). The equivalent 2D control produces 700 and 1300 mm² regions and a 20 mm shared edge. Both checks reject a cutter beyond the body and find no orphan boundaries. Preparing a previously authored heat model after the split asks for review of the former material and end-face assignments because the original object's identity has changed. The confirmed assignments produced 303 K at the shared face on 307 tetrahedra. The maximum error against the analytical linear profile was 6.4 × 10⁻¹² K. Chromium used the original model tree to pick both operands and inspected the resulting interface.

### Composed geometry selections

[Geometry > Combine Selections](design-review/composed-selection-editor.png) evaluates the union, intersection, difference or complement of earlier geometry selections at a common entity level. Evaluation uses the final CAD topology. The Selection pane shows the current members by label and can capture a [reviewed snapshot](design-review/composed-selection-review.png). Physics can also choose a geometry selection directly as the assignment source. A build that changes its membership returns the affected condition for explicit review while preserving its entered values. A mesh that uses the original configuration and remains compatible is reused.

The planar verification recomputes a two-edge union as six edges after moving an independent rectangle. The difference preserves the bottom edge and the complement tracks the remaining entities. A previously reviewed snapshot retains its two source members. In a separate heat model, editing only the union updates the prepared selection without changing the CAD topology digest or mesh. The temperature assignment requests review and commits the new edge only after it is selected again.

### Ball and cylinder CAD selections

[Geometry](design-review/radial-selection-editor.png) can select a sphere or planar disk, a finite principal-axis cylinder, or an annular band. Select entities by their native geometric centroid, by full containment of their bounding box or by overlap with the box. The form identifies the calculation. The selection leaves CAD topology intact and can be combined with other named sets. [Selection](design-review/radial-selection-members.png) displays and can save the resulting entity numbers. Arbitrarily oriented cylinders and exact intersections with curved faces remain open.

For a 20 × 10 × 10 mm block, a 1 mm sphere contains the end-face centroid and overlaps its box. The face is outside the fully-contained test. Moving the sphere centre by 20 mm selects the other end on the original topology. A transverse, 6–8 mm annulus includes the four points at the first end. The invalid axial interval leaves a build diagnostic. In a planar heat model, expanding the disk from 1 to 60 mm increases the selected boundaries from one to three. The applied 316 K condition retains its value and requests assignment review. The original mesh remains compatible.

### Integral and mean on archived named sets

[Results](design-review/archived-named-integration.png) opens Integral and mean directly from the field catalogue. The Integration editor lists named domain and boundary sets from the exact submitted model revision. Saving records the members and checksum. A manual change switches to explicit entity numbers. After the planar disk expands from one to three edges, the previous solution still evaluates the original 40 mm edge at 316 K. The server rejects the three new edges under the old name and checksum. Chromium used the original set in the current project, exported CSV and reopened the saved analysis at 825 px. Sets for sweep cases and other Results associations remain open.

### Planar and axisymmetric boundary layers

[Mesh > Boundary Layers](design-review/boundary-layer-editor.png) applies one Gmsh layer operation to selected exterior edges of a single domain. The first layer can use a parameter expression in physical units or the global maximum element size divided by 20 times an adjustment factor. A committed change invalidates the previous mesh for new solves. The archived mesh remains accessible. The [quality view](design-review/boundary-layer-quality.png) counts the original triangles and quadrilaterals once each. The element display draws their native edges. Mapped grids, 3D, multiple domains and OpenFOAM layers remain open. [Gmsh BoundaryLayer field](https://gmsh.info/doc/texinfo/#Gmsh-mesh-size-fields)

The 2D reaction–diffusion verification uses 12 layers with a 0.2 mm first layer and a 1.3 growth factor. The measured total is 14.86539008 mm. All layer corners agree with the geometric thicknesses within 5 × 10⁻¹⁴ m. Gmsh generated 48 Quad9 and 212 Tri6 elements with minimum minSICN 0.0080. Elmer solved the stationary species equation on that exact mesh. The seven samples over the first 3 mm differed from the analytical exponential by at most 0.000351 mol/m³. The automatic sizing route generated 16 Quad4 and 216 Tri3 elements on both the 2D and axisymmetric meshes, with first-layer target 1.25 mm and total target 7.20703125 mm. The axisymmetric check covers mesh generation and display.

### Transient thermal loads from engineering time tables

[Physics](design-review/heat-schedule-editor.png) can select a compatible Definitions interpolation table for prescribed temperature, inward heat flux or volumetric heating. The study preflight checks power, flux or temperature dimensions and requires coverage from zero through the final simulation time. The solver uses native Elmer `Variable Time` interpolation. A time table that fails coverage reports the affected field before submission. [ElmerSolver Manual](https://ftp.csc.fi/index/elmer/doc/ElmerSolverManual.pdf#page=15)

The 228-element 3D bar uses 0.05 s BDF2 time steps. A 16 to 48 kW/m³ ramp and a 400 to 800 W/m² end-face ramp give a mean of 300.095042 K at 2 s. The maximum difference from the integrated heat balance over all four saved frames is 4.22 × 10⁻⁵ K. On the same mesh, Elmer applies the temperature table with a knot at 0.7 s between saved solution frames and reproduces the interpolated end-face values at the four saved times to within 10⁻⁸ K. The boundary reaction monitor retains 40 substep samples. [Submitted heat schedules](design-review/heat-schedule-results.png) reads the sealed inputs and exports their SI values with the schedule and source digests. Chromium selected the table, inspected the 307 K knot at 0.7 s, downloaded the CSV and checked the 825 px layout.

[Convective heat flux](design-review/thermal-film-editor.png) accepts separate tables for the positive film coefficient and external absolute temperature. The planar strip, annular axial section and 3D bar apply 40 to 110 to 65 W/(m²·K) and an ambient cycle from 293.15 to 335.15 to 285.15 K. The heat flux reverses as the ambient cools below the solid surface. At 80 s the bulk mean is 298.338409 K and the film surface mean is 297.551381 K. Across four outputs in each dimension, the maximum difference from an independently refined cell-balance reference is 0.00321 K. Chromium selected both inputs and exported the [submitted film schedule](design-review/thermal-film-results.png) with the 7.1 s knot and archive digest. [Elmer heat boundary assembly](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/HeatSolve.F90)

[Surface-to-Ambient Radiation](design-review/thermal-radiation-editor.png) accepts independent tables for emissivity in [0, 1] and positive radiative ambient temperature. The native nonlinear boundary law heats a 30 mm solid from a bath at up to 650 K and then cools it at 270 K. The planar, annular axial and 3D bulk and radiating-surface means at 80 s are 302.875331 K and 302.820868 K. Across four saved outputs the largest difference from an independent nonlinear cell balance is 0.00348 K. Halving the reference step and cell size changes the reference temperatures by at most 0.000282 K. Chromium checked the table selectors, the 650 K knot at 10.3 s and the 0.9 emissivity knot at 47.2 s in the checksummed [Results export](design-review/thermal-radiation-results.png) at widths down to 825 px. This boundary models exchange with an ambient bath. The enclosure formulation below covers opaque surfaces across a non-participating gap.

### Conductive heat through layered sections

[Conductive heat balance](design-review/planar-conductive-balance.png) now evaluates both sides of a shared edge from their original temperature gradients and conductivity laws. The planar two-layer wall carries 45 W/m across the joint, with a shared-side residual below 5 × 10⁻¹² W/m. The rotated planar tensor gives opposite rates of 125 and 150 W/m on the two edge pairs, within 10⁻⁶ W/m of independent projections. Cartesian tensor conductivity and temperature-dependent scalar conductivity use the same material-aware integration.

The [radial wall](design-review/revolved-conductive-balance.png) conducts about 5.438 W through its cylindrical interface of area 0.001884956 m². The interface residual is 0.0286 mW and the exterior residual is 3.51 mW. Chromium filtered each archive by material and exported the signed values with the original temperature and mesh identities. Planar CSV reports edge length and W/m. Axisymmetric CSV reports full surface area and W.

### Closed surface-to-surface thermal radiation

Stationary and transient 3D Elmer heat conduction supports [one closed diffuse-gray enclosure](design-review/closed-radiation-enclosure.png) with separate surface emissivities. The native mesh check verifies closed shells and an enclosing wall around any separate radiating bodies. Elmer computes radiation factors on linear triangular faces. The Workbench selects linear tetrahedra for this route. An invalid exterior-facing pair is refused before the solver starts. [Elmer radiation formulation](https://ftp.csc.fi/index/elmer/doc/ElmerModelsManual.pdf#page=20)

The editable [vacuum capsule lesson](design-review/vacuum-capsule-gallery.png) separates the powered sphere, evacuated gap and cooled shield. The 1456-node solution gives an area-weighted capsule temperature of 317.6533 K and a shield inner surface of 300.0387 K. Elmer's prescribed-temperature reaction removes 9.8403 W. Using this native power, the concentric-sphere reference predicts 317.5115 and 300.0392 K. Chromium inspected the gap in an XY section and verified the surface table and cooling reaction without repeating the calculation. The Manager lesson includes a comparison at lower shield emissivity. The scope is opaque exchange with fixed geometry. Openings, transmitting surfaces and participating media remain open.

At startup the capsule and shield begin at 300 K. Eight native steps give four archived outputs through 8 s. At the last output the capsule surface reaches 301.81375 K and the clamp removes 0.91580 W. The maximum differences from an independent lumped transient reference are 0.00218 K and 0.00247 W across all four outputs. Chromium reopened the sealed dataset, changed the frame and opened the [cooling-rate history](design-review/transient-radiation-enclosure.png) from Results. The history validates each nodal reaction against the archived frame and integrates energy between saved outputs.

### Transient species schedules

[Physics](design-review/species-schedule-editor.png) can select time tables for prescribed concentration, inward molar flux and volumetric molar source. The input validator checks units, full study-time coverage and nonnegative prescribed concentration. Elmer evaluates the piecewise-linear inputs on its native time axis. [Results](design-review/species-schedule-report.png) shows the submitted tables and exports their values with the schedule and solution digests. Moving meshes and electrochemical coupling remain open.

The planar and 3D mass-balance checks start at 1.2 mol/m³. As the domain source ramps from 0.2 to 0.4 mol/(m³·s) and the end flux ramps from 0.01 to 0.03 mol/(m²·s), the mean reaches 2.200375 mol/m³ at 2 s. The continuous balance gives 2.2 mol/m³. The backward-Euler first step followed by BDF2 accounts for the 0.000375 mol/m³ difference. Archived means agree with the discrete balance within 10⁻⁹ mol/m³. A separate prescribed concentration table is reproduced on the selected boundary to within 10⁻⁸ mol/m³ in planar, 3D and axisymmetric models. Chromium checked the assignment dropdown, the 0.7 s concentration knot and checksummed CSV at 825 px.

An axisymmetric annulus with 10 and 30 mm radii and a 20 mm height uses the full 2πr measure. Its outer surface area per volume is 75 m⁻¹. Elmer evaluated two 64-knot schedules for the wall flux and volume source with the correct radial weight. The final volume mean is 2.40046875 mol/m³. All four saved values agree with the discrete balance within 10⁻⁹ mol/m³. Compact MATC functions keep the weighted inputs within Elmer's line limit.

### Two independent dissolved species

Planar and 3D Elmer models can add a second dissolved species in the same domain for stationary or time-dependent advection–diffusion. The concentration, inward molar flux, symmetry, diffusivity and prescribed velocity inputs belong to their own interface. Study supplies separate linear solver settings. In a transport-only model, disabling one interface projects only that interface out of the solve. Removing the first assigns the default symbol `c` to the remaining interface for future studies and keeps the previous solution fields sealed. Migration and coupled chemistry remain open.

The 100 mm planar and spatial verification models use diffusivities of 10⁻⁴ and 4 × 10⁻⁴ m²/s, inward fluxes of 0.002 and −0.004 mol/(m²·s), and boundary concentrations of 3 and 7 mol/m³. Both native fields agree with the opposite analytical gradients of 20 and −10 mol/m⁴ to within 10⁻⁸ mol/m³ at every node, with spatial means of 4 and 6.5 mol/m³. A solve with the first species disabled reproduces the second field checksum exactly. The surviving interface after deletion gives 6 mol/m³ at its minimum and the original solution retains both fields. [Elmer advection–diffusion boundary assembly](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/AdvectionDiffusion.F90)

Chromium opened and cancelled a new concentration input in the second interface, returned to the same interface and reopened its assigned 7 mol/m³ [boundary value](design-review/independent-species-input.png) at 1366 × 768. Fields & probes opened the independent [c2 concentration map](design-review/independent-species-result.png) at 825 × 680 from the existing sealed solution.

The transient checks use initial concentrations of 1.2 and 3.5 mol/m³, independent constant volume sources, and inward wall fluxes ramping from 0.01 to 0.03 and from 0.04 to 0 mol/(m²·s). With 0.05 s time steps, both integrated means agree with their BDF2 molar balances to within 10⁻⁸ mol/m³ at each of four outputs in both dimensions. The 2 s means are 2.0001875 and 4.099625 mol/m³. A schedule too short for the study produces a diagnostic for each affected species. [Archived playback and submitted fluxes](design-review/independent-species-time.png) show the second species at 1.5 s and export its table with per-species and source digests. The player reads the stored checksums of native scalar frames directly and retains the selected species while seeking.

[Separate velocities](design-review/countercurrent-input.png) support prescribed one-way transport for both species. The 100 mm benchmark uses velocities of +0.003 and −0.008 m/s and diffusivities of 10⁻⁴ and 4 × 10⁻⁴ m²/s. Across 41 positions per profile in both dimensions, the maximum stationary departure from the analytical exponential is 0.000329 mol/m³. The four BDF2 outputs at 5, 10, 15 and 20 s agree with an independent Dirichlet eigenfunction solution within 0.000677 mol/m³. Changing the study reused the mesh and the archived stationary fields stayed available. Chromium inspected the authored velocity and exported [c2 at saved times](design-review/countercurrent-result.png) at widths down to 825 px. [Elmer advection–diffusion model](https://ftp.csc.fi/pub/files/index/elmer/doc/ElmerModelsManual.pdf#page=34)

[Computed velocity](design-review/common-flow-input.png) advects both neutral species through a single fixed 3D Elmer domain. Each interface retains its own molecular diffusivity, boundary and initial concentrations and solver settings. The slip-wall control archived 0.002 m/s along the duct. At 33 profile locations the largest error from the steady analytical profiles was 0.0008662 mol/m³. The four BDF2 outputs at 4, 8, 12 and 16 s differed from their independent Dirichlet eigenfunction profiles by at most 0.003638 mol/m³. Deleting Flow preserves the species diffusivities and the time schedule, and preflight asks the engineer to set both prescribed velocities. Deleting the first species preserves the second input and both archived fields. Chromium inspected the second transport input, evaluated [archived time profiles](design-review/common-flow-result.png) and exported the 825 px plot data without running the solver.

A fixed planar Elmer domain also advects one or two neutral solutes in stationary and time-dependent studies. Study preserves the same mesh, boundary assignments and saved output schedule when switching types. The 40 mm planar channel uses a computed 0.002 m/s velocity and two molecular diffusivities. The largest differences from the independent Dirichlet eigenfunction solutions over four BDF2 outputs are 0.004793 and 0.002899 mol/m³. Chromium switched both ways, recovered four outputs with ten substeps each, and exported the [sealed c2 profiles](design-review/planar-transient-species.png) at 825 px. Deleting Flow preserves each diffusivity and requests replacement prescribed velocities. Turbulent transport and reacting mixtures remain open.

The same two [species inputs](design-review/revolved-shared-species-flow.png) now run with stationary or BDF2 Elmer velocity on a fixed meridional mesh. The 40 mm annular channel has inner and outer radii of 2.5 and 12.5 mm and no swirl. Its native axial speed is 0.002 m/s. The largest deviations from the independent analytical concentration profiles are 0.004809 and 0.002895 mol/m³ across the four transient outputs. The same archived mesh supplies the stationary reference. Removing and reattaching flow retains the separate diffusivities and study schedule. Chromium switched Study both ways and exported the [4 s and 16 s c2 profiles](design-review/revolved-transient-species.png) over the original R–Y section at 825 px.

The [planar port balance](design-review/planar-species-port-balance.png) and [revolved outlet history](design-review/revolved-species-port-history.png) preserve both concentrations at each boundary. Results integrates the product of nodal normal velocity and concentration over each native edge. The revolved rate uses the full radial weight. At the outlet, c and c2 contribute 160 and 40 µmol/(m·s) in the planar benchmark and 7.53982 and 1.88496 µmol/s in the annular benchmark. The corresponding mixed concentrations are 8 and 2 mol/m³. Integration over the archived 4–16 s window yields 22.61947 µmol of revolved c2. These rates quantify advective transport. Chromium switched species, saved and reopened a four-frame c2 history and exported both native concentration digests from existing archives at 825 px.

### Coefficient Form PDE on layered domains

Domains of one scalar PDE can override diffusion, absorption, source, time derivative and convection coefficients on the original conforming mesh. Default coefficients cover the remaining domains. Planar, meridional and spatial controls use a fourfold diffusion change at the shared section. The analytical value at that section is 0.8 in the Cartesian cases and approximately 0.895862 in the meridional case. The tests compare the piecewise linear or logarithmic profile at every node and reconstruct matching normal diffusive rates from both sides. The meridional model also reproduces uniform exponential decay with two time derivative coefficients and proportional absorption on the same native mesh. Chromium inspected the explicit coefficient assignment to domain 2 and reopened the sealed scalar profile at 825 pixels. [Domain coefficients](design-review/pde-domains-input.png) · [Archived profile](design-review/pde-domains-profile.png)

Stationary Results integrates the diffusive flux on each side of a boundary from the saved scalar gradient and the coefficient on that domain. The spatial benchmark gives −4 × 10⁻⁶ and +4 × 10⁻⁶ m³/s, with a residual of 1.16 × 10⁻¹⁹ m³/s. For the full revolved annulus the rates are −5.1229361 × 10⁻⁵ and +5.1229511 × 10⁻⁵ m³/s. The planar rate is per unit depth. Chromium switched to domain 2 and exported both sides with the original scalar field and solution artifact checksums at 825 pixels. [Diffusive flux in Results](design-review/pde-diffusive-flux.png)

Time-dependent Results reports the diffusive rates at each retained field. A 40 mm specimen with fixed values at both ends and an initially empty field gives the independent axial Fourier transient. Across 0.1–0.4 s the largest relative difference in the two end rates is 0.95% in 3D and 0.35% over the full annular revolution. At 0.1 s the annular inlet and outlet rates are −5.318877 × 10⁻⁵ and +1.941076 × 10⁻⁶ m³/s. The mesh-side map is prepared once per solution, and each sample uses its original scalar values. Chromium switched to the 0.1 and 0.4 s outputs and exported both rate tables with their original field checksums at 825 pixels. [Transient diffusive flux](design-review/transient-pde-flux.png)

Engineering Analysis saves the outward diffusive rate of one boundary side or the net rate of a domain over the original time outputs. Each row retains the mesh association, coefficient and original scalar checksum. The annular outlet history integrates to 3.709829 × 10⁻⁶ m³ over the archived 0.1–0.4 s interval. Its signed integral uses linear interpolation between retained times. Chromium reopened the saved analysis, checked all four rates and field checksums in CSV, and returned to the 0.1 s field without recomputing at 825 pixels. [Saved diffusive flux history](design-review/pde-diffusion-history.png)

A time-dependent scalar PDE accepts interpolation tables for the volume source, prescribed scalar value, inward flux and Robin transfer coefficient. Preflight locates a table whose time range ends before the study. A meridional control combines separate source and inward flux ramps. Its volume integral of the dimensionless scalar reaches 1.198282 × 10⁻⁶ m³ at 0.4 s and agrees with the discrete BDF2 balance at all four outputs. On the same mesh, a prescribed value ramp and balanced time-varying Robin condition reproduce the uniform solution u = t/2 within 3.5 × 10⁻¹⁵. Chromium checked both Robin inputs and exported the two transfer-coefficient knots with the original SI unit and schedule and solution checksums at 825 pixels. [Time-table input](design-review/scheduled-pde-input.png) · [Submitted schedules](design-review/scheduled-pde-result.png)

### Frequency-domain monopole sources

Monopole Domain Source prescribes signed real and imaginary components of peak volume injection per unit fluid volume in 1/s. The solver uses the exp(+iωt) convention and the native complex pressure forcing on each assigned domain. Zero injection alone leaves the study without excitation. Pressure and normal velocity remain continuous across conforming fluid interfaces. [Elmer Helmholtz assembly](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/HelmholtzSolve.F90) · [Monopole editor](design-review/monopole-cavity-input.png)

The closed 3D cavity with material damping reproduces the analytical complex pressure at every node within 3.4 × 10⁻¹³ Pa at 240 and 480 Hz. Active source work and volume absorption agree at 5.747 nW and 1.754 nW, with active balance residuals below 9 × 10⁻²¹ W. In the lossless meridian with two fluids, the 480 Hz pressure is approximately 0.145892 + 0.072946 i Pa. The full-revolution active work is below 10⁻¹⁹ W and the reactive work is −101.666 nW. The power report includes the native pressure checksum, applied injection, frequency and per-domain complex work. Chromium inspected the signed source inputs and exported the two original source-work rows at 825 pixels. [Archived pressure and source work](design-review/monopole-cavity-result.png)

Engineering Analysis saves active or reactive source work over the original frequency outputs. The source can be one selected domain or the total of all monopoles. The spectrum verifies the native pressure record of every frame and exports its checksum with the power values. Chromium saved and reopened [reactive source work for the outer cavity](design-review/source-work-spectrum.png), checked both original pressure digests in the CSV and moved Results to 480 Hz without another solve.

### Vent loading of an acoustic source cavity

This editable engineering tutorial uses an asymmetric tapered air chamber with a conforming offset vent, a distributed 0.02 s⁻¹ volume injection in the chamber and a 500 + 120 i Pa·s/m exit load. At 280 Hz the two pressure probes read 1.202 and 1.182 Pa. Source work is 132.612 µW/m, measured outward active power is 18.737 µW/m and volume damping absorbs 114.667 µW/m. Balance residuals stay below 0.62% of active work across all five frequencies. Reducing the mesh size from 6 to 4 mm at 280 Hz changes absorbed power by 0.0025 µW/m and exit power by 0.351 µW/m, with the balance residual dropping from 0.793 to 0.442 µW/m. Doubling damping from 4 to 8 m⁻¹ on the same mesh lowers the two probes to 0.825 and 0.811 Pa, exit power to 8.806 µW/m and absorption to 108.146 µW/m. The thumbnail uses the original pressure magnitude at 280 Hz. Chromium checked the five steps and both archived probe responses and exported the edited source work with the original pressure checksum at 825 pixels. Linux Tk displayed the lesson at 1230 × 690 and 860 × 540. [Gallery](design-review/vented-source-cavity-gallery.png) · [Pressure response](design-review/vented-source-cavity-probes.png) · [Power balance](design-review/vented-source-cavity-balance.png)

### First-order conversion between dissolved species

Add Reactions to c2 and select First-order conversion. One positive constant rate k consumes c and produces c2 at the same local molar rate kc. Elmer solves the reacting precursor with Galerkin and feeds its native concentration to the receiving species through the namespaced AdvectionDiffusion source. A model parameter named `c` does not override the native concentration used by the reaction. Disabling the precursor blocks the dependent solve. Removing it removes the dependent reaction and retains the saved solution fields. This route covers one fixed planar or spatial domain with prescribed transport velocities. [Native source assembly](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/AdvectionDiffusion.F90) · [Conversion editor](design-review/species-conversion-input.png)

At 1 s the closed planar control gives 0.000179766799 and 0.000300233201 mol/m of c and c2 at k = 0.8 s⁻¹. The four BDF2 frames match the discrete exponential and preserve 0.00048 mol/m to roundoff. In the 20 mm spatial steady control, the centre concentrations are 0.147238 and 1.352762 mol/m³. The largest precursor profile error is 0.001228 mol/m³ against the analytical diffusion–reaction solution. The two concentrations sum to the analytical linear profile within 6 × 10⁻¹⁵ mol/m³. Chromium used the keyboard to select two saved outputs and exported the four integrated amounts and rates with both original field checksums at 825 pixels. [Archived conversion results](design-review/species-conversion-result.png)

The editable **Tracer conversion in a diffusion cell** lesson uses the stationary spatial control with two reservoirs and no-flux side walls. Changing `conversionRate` from 0.8 to 0.4 s⁻¹ reuses the native mesh. The centre precursor concentration rises from about 0.147 to 0.332 mol/m³ while the combined amount stays at 3 µmol. Linux Tk showed the original nodal concentration sections in the gallery at 1230 × 690 and 860 × 540. Chromium checked all five steps and exported the archived product profile from the original study and the precursor profile from the edited study at 825 pixels. [Manager lesson](design-review/tracer-conversion-gallery.png) · [Workbench](design-review/tracer-conversion-tutorial.png)

The conversion also runs on a fixed meridian. In the 10–30 mm annulus, the steady radial precursor profile differs from the Bessel-function solution by at most 0.000167 mol/m³. The two concentrations sum to the logarithmic diffusion profile within 7.71 × 10⁻⁶ mol/m³. The closed BDF2 case reuses the same mesh and retains 60.318579 µmol across four outputs. At 1 s it contains 22.590162 µmol of c and 37.728417 µmol of c2. Results integrates the native scalar fields with the full radial weight. Chromium sought between saved outputs and exported the amounts in moles and both original field checksums at 825 pixels. [Full-revolution conversion](design-review/revolved-species-conversion-result.png)

A computed Elmer laminar or Stokes field can also advect both converting species on the fixed mesh. The same native velocity drives the Galerkin precursor and the SUPG product. A 40 mm channel with a 0.002 m/s slip-wall flow verifies both concentration profiles against the stationary advection–diffusion–reaction solution. The largest errors are 0.001771 mol/m³ in the plane, 0.002392 mol/m³ in the meridian and 0.000803 mol/m³ in 3D. The annular BDF2 case reuses the stationary mesh. Its two outputs at 2 and 4 s differ from the independent eigenfunction solution by at most 0.002510 mol/m³. Chromium checked the [computed precursor velocity](design-review/computed-conversion-input.png) and exported the [two original full-revolution conversion outputs](design-review/computed-conversion-history.png) with both scalar checksums at 825 pixels.

### Two-tracer hydrogel cassette

The [engineering lesson](design-review/gel-cassette-gallery.png) models a 9 mm molded cavity with tapered wells and an offset neck. In the planar uniform-depth approximation, the stagnant gel holds two independent tracers with diffusivities of 8 × 10⁻¹⁰ and 3 × 10⁻¹⁰ m²/s. Separate ports prescribe a sustained left dose and a right dose followed by washout. The thumbnail and [field view](design-review/gel-cassette-field.png) use the native second concentration at 3600 s.

On 771 quadratic triangles, the neck reaches 0.223906 mol/m³ of c and 0.026673 mol/m³ of c2 after three hours. Refinement to 1,628 triangles changes the six scheduled probe readings by at most 8.72 × 10⁻⁵ mol/m³ for c and 1.20 × 10⁻⁵ mol/m³ for c2. Widening the neck by 0.4 mm, reviewing the two dosing boundaries and solving on 1,668 triangles gives 0.211929 and 0.024626 mol/m³ at the same probe. The preconfigured [three-probe histories](design-review/gel-cassette-profiles.png) show the concentration near the right port falling while the delayed dose still arrives at the neck. Chromium checked all five steps and exported both histories without another solve. Tk rendered the selected lesson at 1230 × 690 and 860 × 540 with the separate verification benchmark available.

### Slotted thermal calibration carrier

The [lesson](design-review/sensor-carrier-gallery.png) uses an original 56 mm tapered carrier with a rounded cable opening, two conducting rails and a raised sensor seat. A prescribed jaw ramps from 293.15 to 343.15 K, holds from 15 to 50 s and returns to ambient at 65 s. A constant 12 W/(m²·K) film models the exposed surfaces. Geometry, table, material, film and study can all be edited. The analytical wall case is linked separately as the verification benchmark.

At 50 s the seat is at 329.35 K. Its maximum saved value is 330.75 K at 55 s, and it cools to 297.95 K by 110 s. At the first recorded step, about 3.32 W flows in through the jaw. At 110 s about 1.05 W flows out through it. The 66-step monitor records this sign change. Lowering the plateau to 328.15 K and refining from 2,287 to 3,603 tetrahedra gives a 319.466 K peak. The sampled seat temperatures differ from the linear scaling of the baseline by at most 0.0045 K. The central opening probe is outside the solid. Chromium checked all five guide steps, the [temperature field](design-review/sensor-carrier-temperature.png), the [three-probe chart](design-review/sensor-carrier-probes.png) and the [native heat history](design-review/sensor-carrier-monitor.png), including CSV and 825 px layout. Linux Tk retained the selected Heat transfer card on resize to 860 × 540.

### Archived animation clips

The [animation export](design-review/animation-clip-options.png) chooses a range and stride from the original saved frames. The endpoints are included. Frequency sequences use a fixed dwell. Time sequences can scale each transition in proportion to the archived interval. APNG metadata carries the frame checksums, dwell, camera, cut and colour scale. The workstation restores the frame selected before export and remembers the clip settings with the project view.

Chromium exported the 50, 150 and 200 ms heat frames using a 500 ms mean hold and proportional timing. The APNG contained exactly three frames with 667, 333 and 500 ms dwells. The original 100 ms view returned after export and the settings reopened at 825 px. Resize and incomplete-frame checks reject a partial file. The export used the existing solution and graphics resolution.

The [structural playback](design-review/transient-engineering-scale.png) uses milliseconds for the saved times and micrometres for the colour legend. The unit follows the complete checked series even when the colour limits adapt per frame. A manual range controls the printed legend when applied. The [PNG](design-review/transient-engineering-figure.png) carries the active scale, while APNG metadata records the display factor and the exact SI frames. Chromium advanced from 3 to 6 ms, checked changes to the tick values and exported the 3, 9 and 12 ms frames. Reopening at 825 px retained the selected frame and clip settings.

### Forked instrument mount

The [31st engineering tutorial](design-review/instrument-fork-gallery.png) uses an original parametric, chamfered fork with two clamped feet, narrow rails and an instrument pad. The nine-frequency Elmer study uses a transverse end traction of 1.2 kPa on linear isotropic aluminium with Rayleigh damping. The thumbnail is calculated peak elastic von Mises stress at 485 Hz on the upper face. The lesson links to the simpler axial verification model.

At the 485 Hz sampled resonance the pad probe reached 79.60 µm displacement and 739.18 m/s² acceleration. The 2,009-element check gave 743.38 m/s² against the 3,809-element lesson mesh, a 0.57% difference. Increasing the mass-proportional Rayleigh coefficient from 100 to 200 s⁻¹ reduced the same 485 Hz probe to 418.10 m/s² with the exact same mesh. The default rail profile started at 7.55 MPa and reached 8.24 MPa near the transition. Tk showed the lesson in Mechanics at 1230 × 690 and 860 × 540. Chromium opened the [polar response](design-review/instrument-fork-response.png) and [rail stress field](design-review/instrument-fork-stress.png) at the exact saved frame, verified all five guide steps and exported the response without another solve.

### Structural boundary load time tables

[Boundary Load](design-review/structural-load-table.png) accepts independent time tables for Cartesian traction and total force components or for normal pressure. Preflight checks the load dimensions and total study duration and locates a conflicting sinusoidal drive in Study. Elmer evaluates the piecewise-linear history within the native Bossak integration, including the physical face-area factor for total force. [Elmer Linear Elasticity](https://www.nic.funet.fi/index/elmer/doc/ElmerModelsManual.pdf#page=51)

A 400 mm elastic bar with wave speed 50 m/s tests equivalent force, traction and inward-pressure histories. At four outputs before the reflected wave returns, the largest difference from the integrated wave-impedance reference is 0.082 μm. The final analytical displacement is 36.15 μm. Each [submitted schedule](design-review/structural-load-archive.png) retains its original physical unit, face, time knots and digest. Chromium inspected the 4.2 ms knot, verified the CSV with the solution and schedule digests and checked the compact layout. Standalone Bossak studies also accept time-dependent traction and pressure on planar and meridional linear solids. The planar control uses a fixed end. The solid of revolution uses a fixed end and radial symmetry on the axis. Nonlinear dynamics remains open.

The prescribed-displacement editor now accepts independent time tables in native Bossak studies. A 4 mm/s axial drive reaches 48 µm at 12 ms. The midpoint of the 400 mm specimen has a 4 ms wave travel time and reaches approximately 32 µm. Both planar and axisymmetric native checks match the imposed face within 10⁻¹¹ m and the interior history within 1.3 µm. Chromium checked the selected Physics table and the archived motion plot at 825 pixels. The CSV retains seconds, metres and the original table and solution checksums. [Prescribed motion](design-review/prescribed-motion.png)

The Body Load editor also accepts a force-density table in each supported direction. In the 400 mm solid of revolution, ramping the axial density from zero to 2000 N/m³ over 6 ms moves the free face by about 12 µm. The three retained displacements match the integrated uniform acceleration within 0.35 µm before the clamp wave arrives at 8 ms. The clamped probe stays at zero. Chromium checked the named table in Physics and exported the original domain schedule in N/m³ with both archive checksums. [Volume load schedule](design-review/body-force-schedule.png)

### Pulse-loaded cantilever latch

The [engineering tutorial](design-review/pulse-latch-gallery.png) uses an original 44 mm tapered latch with two drilled mounting bores, an offset ligament and a chamfered load tab. The editable force table moves from 0 to −2 N in 0.3 ms and returns to zero at 0.8 ms. Fixed bore surfaces represent the fasteners. The two bores retain the cylindrical surface area from the CAD model. The thumbnail uses the signed native displacement on the upper face at the largest saved downward travel.

The 1,190-tetrahedron solution gives −83.345 μm at the tab, −19.337 μm in the ligament and −0.353 μm near the pad at 0.4 ms. The tab reaches +50.531 μm at 1.6 ms after the force stops. A 2,135-tetrahedron check at half the load gives −41.874 μm at the tab. The scaled peak differs by 0.404 μm, and the largest difference over all 16 saved frames is 4.43 μm. Chromium exercised the [field](design-review/pulse-latch-field.png), five guide steps and the [three-probe history and CSV](design-review/pulse-latch-probes.png) at widths down to 825 px. Linux Tk displayed the lesson in Mechanics at 1230 × 690 and 860 × 540.

### Axial pulse in a compliant sleeve

The [editable lesson](design-review/sleeve-pulse-gallery.png) measures wave arrival in a parameterized axisymmetric 400 mm hollow sleeve. A triangular-sided traction pulse reaches 300 Pa in 4 ms and ends at 10 ms. The material values are illustrative and give an axial wave speed of 50 m/s. The midpoint responds about 4 ms after the loaded face. At 12 ms the native face and sensor readings are 36.00005 and 32.84910 µm against incident-wave references of 36 and 33 µm. Reducing the amplitude to 150 Pa halves both histories on the same mesh. Chromium opened both archived runs through the five-step guide and exported the two-probe histories. Tk displayed the signed native displacement thumbnail at 1230 × 690 and 860 × 540. [Archived sensor history](design-review/sleeve-pulse-tutorial.png)

### Transient structural velocity and acceleration

Fixed planar, meridional and 3D solids recover velocity and acceleration from saved nodal displacements in metres. At interior frames the local polynomial uses up to five times. Near the ends it uses a quadratic to limit amplification. Two outputs yield a secant velocity. The method handles unequal times and rejects ill-conditioned windows. Nodal fields and components retain the digest of the corresponding recorded motion frame.

In the 60-frame damped rod archive, the three settled interior samples near 18 ms gave relative L² differences of 6.80% for velocity and 2.33% for acceleration from the analytical harmonic limits. The archive has five saved outputs per excitation period. These derivatives resolve the captured motion with sampling error. A polynomial benchmark also verifies exact unequal-time derivatives of low-degree input. Chromium rendered the [acceleration field](design-review/structural-time-acceleration.png), advanced the verified frame with fixed colour limits and saved the [60-frame X response](design-review/structural-time-history.png). A short time axis uses milliseconds in the chart and table. Machine-readable exports retain SI seconds. No new solve was submitted for this replay.

The planar bar and solid cylinder propagate a 300 Pa traction ramp along the 400 mm specimen. Over six outputs and 24 Bossak steps, the center of either loaded face follows the incident-wave displacement to within 3.5 nm before reflection. At 12 ms both tips are at about 54 μm and 6 mm/s. Chromium played the axial acceleration on the original meridian and exported the six-point SI history. The first two saved accelerations at the unloaded wave impedance are about 0.999895 m/s² against 1 m/s². [Archived acceleration map](design-review/section-wave-field.png) · [Saved history](design-review/section-wave-history.png)

### Maxwell stress relaxation

The Solid Mechanics material laws include Maxwell Viscoelasticity for one stationary-geometry solid in a time-dependent small-strain study. The domain assignment uses positive viscosity and the existing elastic modulus and Poisson ratio. Study identifies the first-order backward differentiation used by native Elmer. Results opens displacement and native support reactions for the selected output. The VTU stress projector gives the elastic trial stress, so its projection is excluded for this material law. Spatial stress recovery and multi-domain models remain open. [Elmer model documentation](https://www.nic.funet.fi/index/elmer/doc/ElmerModelsManual.pdf#page=55)

A 40 mm solid reaches 0.4 mm extension at 0.1 s and then holds that displacement. With shear modulus 400 kPa and viscosity 200 kPa·s the relaxation time is 0.5 s. The planar reaction changes from −106.378515 to −18.367039 N/m between 0.1 and 1 s. The axisymmetric solid cylinder gives −3.341980 to −0.577018 N over the full revolution. The 3D section gives −1.063785 to −0.183670 N. Each reaction matches the analytical backward-Euler recurrence within 2 × 10⁻⁷ relative. Chromium checked the [viscosity assignment](design-review/p3d-maxwell-material.png), saved time and [native support export](design-review/p3d-maxwell-reaction.png) with the original field and solution checksums at 825 pixels.

Engineering Analysis saves one available force component at a named restraint or at the shared constrained nodes through the original outputs. The planar fixed-edge history gives −45.239981 N·s/m over 0.1–1 s. The corresponding revolved and spatial histories give −1.421256 and −0.452400 N·s. The integral uses linear interpolation between the retained forces. Chromium reopened the [saved history](design-review/p3d-maxwell-history.png), checked all ten native force and displacement checksums in the CSV, and returned to the 0.1 s field without solving at 825 pixels.

### Thermal expansion of a Maxwell solid

Heat conduction supplies the temperature at each step of the native Maxwell material update. Both equations use first-order backward differentiation in this coupled study. The [Study editor](design-review/p3d-thermal-maxwell-study.png) identifies the integration method. The original thermoelastic integration settings are retained if the Maxwell feature is removed.

In the restrained controls, volumetric heating raises the temperature from 300 to 301.6 K in 0.8 s. The two axial faces give opposite reactions. At 0.8 s the absolute values are 10.431612 N/m in plane stress, 15.647417 N/m in plane strain and 0.156474173 N in 3D. All four outputs agree with the analytical backward-Euler recurrence for thermal strain and Maxwell relaxation. Chromium reopened early and late temperatures and exported the [3D reactions](design-review/p3d-thermal-maxwell-results.png) with the original mesh, solution and reaction digests at 825 pixels. The coupling transfers heat to the stress response. Dissipation and deformation feedback into heat conduction remain open.

### Small-strain J2 plasticity

[Solid Mechanics](design-review/p3d-j2-plastic-input.png) assigns native Elmer von Mises plasticity in plane strain and 3D. The editable law uses initial yield stress, isotropic hardening modulus and the equivalent plastic strain at the last point of the hardening curve. A zero modulus gives perfect plasticity. Bossak advances displacement and the constitutive state. Each submitted step must report completed native nonlinear convergence. [Elmer J2 material](https://github.com/ElmerCSC/elmerfem/blob/devel/fem/src/modules/UMATLib.F90)

The 40 mm specimens use 1 MPa Young's modulus, 4 kPa initial yield stress and 50 kPa hardening. Extension reaches 0.4 mm at 0.5 s and returns to zero at 1 s. The reference equivalent plastic strain is 0.0032 after loading and unloading. Both meshes retain a maximum of 0.00320157. At peak load the 3D restraint gives −0.94416873 N, versus −0.944 N analytically. At the end the signed force rises to +0.25622353 N, versus +0.256 N analytically. The corresponding plane-strain values are −94.416873 and +25.622353 N/m.

Chromium at 825 px checked the [native element extrema and checksum](design-review/p3d-j2-plastic-cells.png) before yield, at peak load and after unloading. The [nodal field](design-review/p3d-j2-plastic-field.png) averages the incident native element values for plotting and point histories.

The same displacement cycle in a 10 mm radius cylinder gives −2.96619353 N axial reaction at peak loading and +0.80494997 N after unloading, over the full revolution. It retains 0.00320157 equivalent plastic strain. The [UMAT von Mises field](design-review/p3d-revolved-j2-field.png) comes from the native invariant and follows the analytical stress at all ten saved times. The tested Elmer axisymmetric UMAT tensor export exchanges axial and hoop labels. This route publishes the scalar invariant, equivalent plastic strain and native reactions. Chromium verified the [cell export](design-review/p3d-revolved-j2-cells.png) and displayed the projected invariant at 825 px. Plane stress and finite-strain plasticity remain open.

The checksum-pinned portable Elmer 26.2.1 can open existing J2 archives. To compute, select an Elmer installation that includes the `plastic` routine in UMATLib. Preflight and Compute check the selected installation. The local qualified Elmer 26.2 build supplies the routine. The line search enables converged stepping through localized yielding in the shouldered coupon.

The [editable tensile coupon](design-review/p3d-plastic-tensile-coupon-gallery.png) compares two load cycles on a 520-element meridional mesh. The 90 µm drive gives −4.243538 kN fixed-grip reaction and a maximum equivalent plastic strain of 0.004504 at 0.5 s. When travel returns to zero, reverse loading gives +4.288466 kN and a maximum strain of 0.006485. The 18 µm control stays elastic, with −2.417436 kN at maximum travel and a final reaction below 11 µN. Manager displayed the original projected field in its 1230 × 690 and 860 × 540 galleries. Chromium opened both original archives, checked the native state export and evaluated the [residual strain profile](design-review/p3d-plastic-coupon-profile.png) at 825 px.

### Unilateral contact against a rigid stop

[Rigid Stop](design-review/p3d-rigid-stop-physics.png) accepts one exterior end at a Cartesian extreme and an initial clearance in metres. It uses Elmer's native unilateral displacement limiter. The stationary solid keeps tangential motion free at the stop. Preflight checks the selected orientation and overlapping normal restraints at common edges or corners. [Elmer soft limiters](https://ftp.csc.fi/index/elmer/webinar/02-ElmerWebinar-Multiphysics.pdf#page=46)

At the 40 µm stop, both Cartesian and axisymmetric confined-bar controls give 600 Pa mean compressive pressure. The load is 6 N/m for the planar section with the stop on its negative side, 0.06 N in 3D and 0.188495559 N on the full axial end of the cylinder. The lighter 3D case retains 20 µm clearance with zero compressive load on the same mesh. Displacements agree with the analytical axial profile to within 2 nm on the checksum-pinned portable Elmer. Chromium checked both archives and their signed direction, force, clearance and original load and displacement checksums at 825 px. [Open](design-review/p3d-rigid-stop-open.png) · [Engaged](design-review/p3d-rigid-stop-engaged.png)

### Frictionless planar contact between two solids

Form Assembly creates a pair of coincident Cartesian edges on two independently restrained bodies. The stationary Solid Mechanics route uses native mortar slip contact and linear elasticity. Preflight checks the separate rigid-body restraints and keeps the contact normal free at the edge endpoints. The contact report balances the integrated pressure against the native loads on both sides and retains the archive and array checksums. The route covers small sliding and a single matching planar pair. [Elmer mortar contact](https://ftp.csc.fi/pub/files/index/org/cc/CSC/software/elmer/doc/ElmerSolverManual.pdf#page=53)

On the checksum-pinned portable Elmer, the confined two-bar control gives 48 N/m and 4.8 kPa for 100 µm of prescribed closure. Both supports carry the same force in opposite directions on the original and refined meshes. Reversing the displacement on the original mesh opens the interface by 100 µm with zero contact load. Chromium checked both archived states and exported the pair, gap, active node count, force and original checksums at 825 px. [Engaged](design-review/p3d-mortar-engaged.png) · [Open](design-review/p3d-mortar-open.png)

Inspect edge profile reopens the source-side normal pressure and current normal gap from the original fixed mesh. It verifies the archived revision, pair, mesh and native arrays before plotting. The CSV includes original coordinates, pressure, gap, weights and active set, so the pressure integral can be checked independently. At 825 px Chromium loaded both profiles from the previous Preview archives, recovered 48 N/m from the CSV and verified the 100 µm gap on every original source node without another solve. [Pressure profile](design-review/p3d-mortar-profile-engaged.png) · [Gap profile](design-review/p3d-mortar-profile-open.png)

### Frictionless seating of a tapered shoe

The 51st engineering tutorial uses an original 42 mm section with separate tapered parts and an offset guided actuator. On the 1,422-element mesh, the native pressure varies from 185 to 692 kPa across the 10 mm edge. The integral is 2.393218 kN/m and agrees with the opposite outer support reactions. Refining to 2,792 elements gives 2.392862 kN/m. Pressure rises to 743 kPa at the sharp end on the finer mesh. The weak mortar trace has local gap residuals below 1.2 nm in both engaged runs. Reversing the drive opens the whole edge by 85 µm with zero load on the original mesh.

Chromium checked the five steps and exported the original pressure and gap samples at 825 px. Manager displayed the native axial stress thumbnail with the contact location at 1230 × 690 and 860 × 540. [Gallery](design-review/p3d-seating-shoe-gallery.png) · [Pressure](design-review/p3d-seating-shoe-pressure.png) · [Gap](design-review/p3d-seating-shoe-gap.png)

### Stationary Timoshenko beam in global XYZ

A 1D component authors a straight axis from two Cartesian endpoints. Elastic Beam Section accepts area, principal second moments, torsional constant, shear correction factor and a reference vector projected onto the cross-section plane. Preflight requires one clamped end and places any point force and moment on the free end. Gmsh retains two-node segments with the original endpoint IDs and reports their lengths. The model uses the native stationary Elmer BeamSolver3D. It covers small displacement, a constant isotropic section and a single member. Frames, nonuniform line loads and forced or transient beam dynamics remain open. [Elmer reference material and stiffness assembly](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/SolidMechanicsUtils.F90#L151-L299)

On the bundled Elmer 26.2.1, a 600 mm aluminum cantilever with 48 elements and a transverse load of 1.5 N gives 264.702988 µm tip deflection and 0.661375661 mrad tip rotation. The Timoshenko comparison includes the finite-mesh slope integration term. The clamp carries 1.5 N and 0.9 N·m. A separate oblique control applies 5 N axial force and 0.2 N·m torque. Its 0.198412698 µm extension and 0.870857143 mrad twist agree with the axial and torsional closed forms, and the global balance residuals are below 10⁻¹² N and N·m. The controls also reject a parallel reference in preflight and reopen native fields from a pinned archive. [Controls](test_beam.py)

Results colors the line by original nodal displacement or rotation and can overlay the original axis on a scaled shape. The endpoint CSV retains global components, residuals, model revision, artifact and native reaction checksum. Chromium at 825 px verified the endpoint export and auto-scaled shape. The local checkpoint archives retain runs `837778b333b14a37b1dcd4d371faa981` and `f8fa3e928b5344feb0762e89ec2441c8`. [Endpoint results](design-review/p3d-beam-endpoints.png) · [Deformed axis](design-review/p3d-beam-shape.png)

### Offset sensor-arm tutorial

The 52nd engineering tutorial uses a 240 mm aluminum arm with a constant 8 × 12 mm rectangular section. An 8 N sensor load at a 15 mm eccentricity is applied as a global endpoint force and a 0.12 N·m couple. The clamp carries the opposite couple and 1.92 N·m of bending. The native tip deflects 1.029372 mm and twists 0.904463 mrad. Setting the offset to zero gives zero twist with the same tip deflection and unchanged mesh. Workbench stores exact CAD point coordinates for the beam endpoints, so the authoring procedure can pick them by position. Chromium walked the five tutorial steps and exported both original endpoint summaries at 825 px. Manager showed the native deflection thumbnail in the Mechanics gallery at 1230 × 690 and 860 × 540. The local checkpoint retains both runs, `24c6966a98dd4405ae1c3378615f8a08` and `17e814b0005d4985909f4e0452547b8c`. [Tutorial controls](test_engineering_tutorials.py) · [Gallery](design-review/p3d-offset-sensor-arm-gallery.png) · [Workbench](design-review/p3d-offset-sensor-arm-guide.png)

### Distributed load on a straight beam

Distributed Line Load prescribes a uniform global force per metre of reference axis, alone or together with the existing tip force and couple. The bundled Elmer assembles it along the original line elements. Results displays the prescribed load, its force and its moment about the clamp, alongside the native clamp reactions and equilibrium residuals. The export retains the original solution and reaction checksums. More general load laws and distributed couples remain open. [Elmer assembly](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/SolidMechanicsUtils.F90)

With 4 N/m axial and −10 N/m transverse load on a 600 mm aluminum beam, the 96-element solution gives 0.047619 µm of extension and 397.173901 µm of transverse tip deflection. The latter differs by 0.014353 µm from the exact Timoshenko value and has 16 times less discretization error than the 24-element control. With an additional −1.5 N point force, the clamp carries 7.5 N transversely and 2.7 N·m of bending, with native deviations below 10⁻⁸ in SI. At 825 px Chromium reopened the Physics editor from the Model Builder and checked the exported vectors against the original archive. Beam and Shell assignments now route to their Physics editors and appear in the corresponding command groups. Local replay retains `a663e6d9b5574463b0f68668a3e639b0`, `7ed3bf8bc26444578ecd10ceae9ea13c` and `dd522374e83c4a568d7d4d339680681c`. [Numerical controls](test_beam.py) · [Input](design-review/p3d-distributed-beam-authoring.png) · [Results](design-review/p3d-distributed-beam-results.png)

### Unloaded eigenfrequency of a straight beam

The 1D beam can switch from Stationary to Eigenfrequency while preserving geometry, material, section, clamp and mesh. The mode study calls the bundled Elmer Timoshenko solver with its consistent translational and rotary mass. Preflight rejects applied tip or line loads for unloaded modes. Results retains native Cartesian translations and rotations in arbitrary units for each original frequency. It omits centerline deformation when the translation magnitude is below 10⁻⁸ of the span times the mode rotation magnitude and offers the original rotation field to inspect twist. Prestress and buckling remain open for beams. [Elmer BeamSolver3D](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/BeamSolver3D.F90)

On the 48-element, 600 mm aluminum cantilever, the first four bending frequencies are 27.410252, 41.099286, 171.629919 and 256.746375 Hz. They agree within 0.39% with the slender Euler–Bernoulli limits. The 1025.614755 Hz torsional mode is within 0.005% of the 1025.568944 Hz fixed-free torsion reference. Its normalized rotation follows the analytical sine profile at every archived node. Chromium reopened the original flexural outline and the torsional rotation at 825 px and checked the native field hashes. The local replay retains `34b81191e3b1477c9aefe0b49a05b933`. [Numerical control](test_beam.py) · [Bending](design-review/p3d-beam-flexural-mode.png) · [Torsion](design-review/p3d-beam-torsional-mode.png)

### Section forces and moments from archived beams

Results recovers axial force, two shears, torque and two bending moments on the original nodes of a statically determinate, stationary straight beam. The method balances the tip and uniform line loads distal to each section. Positive axial force denotes tension. The recovered force and moment act on the clamp side. Local axis 1 points from clamp to tip, axis 2 is the projected section reference, and axis 3 completes the right-handed frame. The root actions balance the native clamp reactions sealed in the archive. Graphical deformation uses the original displacement independently. Profiles interpolate the retained nodal resultants; they do not evaluate stress over the cross section.

The archived line-load and tip-load case gives bending moments of −2.7, −0.9 and 0 N·m and shear forces of −7.5, −4.5 and −1.5 N at the root, midpoint and tip. The oblique beam retains 5 N in tension and 0.2 N·m torque along its axis. A new analytical point-load check verifies the original 0.9 N·m reaction and signed three-point moment profile. Chromium at 825 px colored the deformed axis by bending moment, then evaluated and exported the same archived values in a line profile. Both prior projects reopen without solving. [Numerical control](test_beam.py) · [Deformed axis](design-review/p3d-beam-resultant-shape.png) · [Profile](design-review/p3d-beam-resultant-profile.png)

### Stationary cylindrical shell under normal pressure

A Shell surface component builds an open quarter-cylinder in global XYZ. Shell authoring uses constant isotropic thickness, a uniform normal pressure and symmetry on the three coordinate planes bounding the benchmark. Gmsh retains the cylindrical mid-surface and creates mapped linear quadrilaterals. The Elmer input and archived mesh preserve the axial coordinates. Results reads native displacement and director change and projects displacement along the radial direction about Z. Graphics uses the original quadrilateral edges and labels the deformation scale. General shell surfaces, layered laws, arbitrary edge restraints and shell dynamics remain open. [Elmer ShellSolver](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/ShellSolver.F90)

On the bundled Elmer, an open cylinder of radius 250 mm and thickness 2.5 mm under 30 kPa expands radially by 10.699–10.702 µm on 384 elements and 10.707–10.710 µm on 1080 elements. The membrane value is 10.7143 µm. The refined native axial shortening of 7.7110 µm compares with 7.7143 µm from the Poisson contraction. The test checks each node and the native archive and verifies the radial field visualization against its hash. Chromium reopened the radial field and displaced mid-surface with the reference outline at 825 px. Local replay includes `623bafd96b204fb991f969e4b5d10349` and `98ca39eeda604dbbaa5a246d39e284c0`. [Analytical control](test_shell.py) · [Radial field](design-review/p3d-shell-radial-shape.png)

### Frictionless spatial contact between two blocks

The spatial assembly route accepts two independently restrained Cartesian solid blocks and one complete, coincident rectangular contact pair. Native mapped linear bricks preserve separate node sets on both sides. The stationary small-strain solver uses Elmer's plane mortar projection with one process. Preflight checks each body's independent restraints and leaves the contact-normal displacement free around the face perimeter. Friction, trimmed or curved contact faces and large sliding remain open.

The bundled Elmer gives 0.48 N and 4.8 kPa on the 100 mm² face for 100 µm closure. The two remote restraints carry 0.48 N in opposite directions. Both the 192-cell control and the 1536-cell refinement agree within 10⁻⁸ N. Reversing the drive on the original mesh opens a 100 µm gap and gives zero contact load. The native run records are `37cab8b12b0e4c01953db13f83654251`, `3c3948260ebc49d49a53f81ee23933b2` and `4e33fe988b864d16a04a15b81983b2a9`.

Results loads the original source quadrilaterals and nodal data from a verified archive. It displays pressure or gap over two physical axes and exports area weights in m², coordinates, active-set values and the original array hashes. Chromium at 825 px reopened both states and reconstructed the total force and area from the exported rows. [Numerical contact controls](test_structural_contact.py) · [Contact pressure](design-review/p3d-spatial-mortar-engaged.png) · [Open gap](design-review/p3d-spatial-mortar-open.png)

### Initial clearance between spatial contact faces

For two Cartesian blocks, Form Assembly can search up to a specified clearance for one complete facing rectangular pair. The authored block positions define the clearance. Workbench verifies the faces, rejects use of a gapped pair outside stationary small-strain Solid Mechanics and checks the initial separation directly on the original native boundary nodes. The existing Elmer mortar solver uses both independent brick meshes. Results and CSV retain the initial clearance and the final gap, pressure and force. The default assembly preserves the previous matching behavior and saved mesh identities.

With initial clearance 50 µm, a 25 µm approach leaves 25 µm of open gap and zero compressive load. A 100 µm approach of the same model on the same mesh closes the interface and gives 0.24 N and 2.4 kPa over 100 mm². The native reactions are +0.24 N and −0.24 N. Chromium at 825 px read the Form Assembly setting and reopened both native results. Local replay retains `7d72e085de19439eb2f54b7acf3f6016` and `d37cf8ffe73242149e34b13254711ea9`. [Numerical controls](test_structural_contact.py) · [Assembly](design-review/p3d-initial-gap-editor.png) · [Open](design-review/p3d-initial-gap-open.png) · [Engaged](design-review/p3d-initial-gap-engaged.png)

### Stationary spatial resistive contact with Joule heating

Stationary Cartesian resistance heating now accepts a complete rectangular face on two independent quadratic triangular boundary meshes. Workbench integrates the squared jump of the original native potentials on the overlapping polygons of both meshes. A quadratic voltage fit represents the spatial heat distribution in Elmer. Each side is normalized with its original nodal basis so the specified heat split preserves the integrated contact power. Results reports the original face area, the maximum fit residual at native nodes, power in watts and the balance against the exterior heat reactions. More general spatial heat distributions and nonrectangular interfaces remain open.

The 100 mm² uniform joint gives 0.048980073 W of contact heat and 0.114286135 W exterior heat on the bundled Elmer. With voltage varying along both face directions, the refined control gives 0.094002642 W of contact heat, within 0.134% of the closed form. It rejects nonrepresentable potential traces before running the thermal stage. The full exterior heat reaction is 0.325353500 W. The native thermal balance residual is below 5 × 10⁻¹³ W in both controls. Chromium at 825 px reopened the two original archives and checked the exported watts, area, fit residual and native provenance. The local replay retains `f009b69e3169472db7a6d061c9338172` and `6b023fd6d11043c096cc9993736b52c6`. [Numerical controls](test_handoff.py) · [Uniform contact](design-review/p3d-spatial-joule-heat-0.png) · [Graded contact](design-review/p3d-spatial-joule-heat-1.png)

### Scheduled voltage across a thermally resisting contact

Transient section Joule Heating supports one common prescribed voltage table with grounded reference and temperature-independent electrical conductivity. Workbench solves a native reference potential at the table knot of largest absolute voltage. For a uniform heat distribution on each joint, Elmer scales its thermal boundary flux by the square of the instantaneous voltage ratio. The archive retains the reference potential. Each saved frame verifies its own native potential against the scaled reference and reports the original time, voltage, field hashes and heat split. Independently biased or current-driven programs, nonuniform scheduled contact heat and transient spatial deposition remain open.

On the bundled Elmer, the planar test gives 7.653061224 W/m at 2.5 V and 11.020408163 W/m at 3 V. Integrating the saved temperatures over the native quadratic bulk mesh verifies the two actual BDF energy balances within 6 × 10⁻¹¹ W/m, including bulk Joule heat, contact heat, the volumetric source and exterior reactions. The fixed-drive case retains its original temperature history and power. Chromium at 825 px selected both saved times and checked voltages, heat shares and source hashes in CSV. The local replay retains run `97481bb4999c4fbab49c79f7dcbebfc4`. [Numerical controls](test_handoff.py) · [Results](design-review/p3d-scheduled-resistive-joule.png)

### Reuse of grouped calculations on native cell datasets

A saved cell calculation can open a copy on another archived output of the same CFD component and study. The picker lists sealed stationary runs and available native transient frames. It carries expressions, the section's relative position and the distribution settings. A selected cell number belongs to its original mesh. The new copy evaluates the target's original native cells and physical weights and keeps its own version. CSV adds the mesh digest, measure and source query. A versioned project report can place both independent calculations side by side with the original run, archive, mesh and native-cell checksums.

For the same coolant expressions, the independent tetrahedral integrations on the 14,153-cell and 6,581-cell Foundation 14 meshes give weighted mean speeds of 0.003624416660 and 0.003636387692 m/s and mean static plus local dynamic pressures of 0.1197844785 and 0.1094729388 Pa. Chromium at 825 px reopened the original calculation, copied it to the second mesh, exported both CSVs and reopened the comparison report. The project still has eight jobs. The local replay retains both saved analysis versions and solution runs `d84c7149eaee477a9f61ad0091d1f57d` and `6ecfba75514d4e939d10eb5579f02dcb`. [Dataset picker](design-review/p3d-cell-analysis-targets.png) · [Copied analysis](design-review/p3d-cell-analysis-copy.png) · [Comparative report](design-review/p3d-cell-analysis-comparison.png)

### Inertial particle rebound on an archived wall

Linear inertial tracking can retain the tangential velocity and reverse the normal component by a specified restitution coefficient on identified flat stationary wall facets. The integrator records the physical impact point and both velocities, then restarts just inside the native mesh. An unresolved corner or curved facet stops with a diagnostic. The default behavior still stops a track at its first wall impact. Archived velocity frames, release time, integration limits, and outlet versus incomplete outcomes retain their original meanings. Results locates each rebound in the saved track and exports its source, boundary, time, position, normal, velocities and restitution.

The analytical uniform-flow control checks the impact time, both velocity components, subsequent trajectory, scalar exposure and outlet recovery. On an existing transient Foundation 13 channel, a particle hits boundary 5 at 1.240639078 s. With restitution 0.4 the normal speed changes from +0.033991182 to −0.013596473 m/s. The tangential components match exactly and the trajectory continues through 2.9 s. Chromium at 825 px reopened the saved analysis, checked the wall law, selected the impact and exported the original source and event values. The local replay retains velocity run `8d4f1bf677694464b819ec8c2719fa10`. [Analytical control](../../tests/test_particles.py) · [Wall law](design-review/p3d-particle-rebound-editor.png) · [Impact](design-review/p3d-particle-rebound-results.png)

### Physical WebGL2 follow-up

The STEP contour replay on the accelerated Mesa NV106 workstation reached two failure points. ANGLE OpenGL ES returned a transparent pixel with no OpenGL error after the startup render, with drawing-buffer preservation disabled. ANGLE desktop OpenGL advanced to VTK shader compilation before losing the context. The kernel recorded a Nouveau write fault and closed the Chromium graphics channel. Software Chromium replays remain valid for archived scientific results. Physical hardware WebGL2, WebGPU and Windows acceptance remain open.

### Principal stress axes at extrema

At each reported extremum of a Cartesian 3D nodal principal stress, the inspector evaluates the symmetric archived tensor and projects its unsigned principal axis into Graphics. Separation must exceed 10⁻⁸ of the largest absolute principal stress at the node. Values within that tolerance show an unresolved axis. CSV preserves coordinates, the raw signed representative of the axis and the source field checksum. The glyph indicates orientation on the reference mesh.

The archived bar gives +1 MPa in tension and −1 MPa in compression. The corresponding unique axes agree with the global X axis within 10⁻¹⁰. The repeated transverse values leave their axes unresolved. A rotated tensor test verifies the eigenvector equation and the repeated-value case. The [Chromium view](design-review/extremum-principal-axis.png) exercised the glyph, omitted it for coincident values and exported both statuses without solving.

### Spatial means and integrals across archived frames

Engineering Analysis can evaluate a selected domain or boundary over saved time or frequency frames. The same fixed geometry, region identities and field basis are verified for each frame. Simplex quadrature assembles the nodal weights once for the complete series. A time integral uses the archived sample times and omits full-interval statistics when a frame has no field. Saved analyses restore the selection, spatial reduction and chart scale. Exports retain the exact sources, measure and numerical samples.

The [whole-domain decay history](design-review/global-time-history.png) matches exponential decay to within 1% on the ten saved frames. The domain has 4 × 10⁻⁶ m³ volume. The archived mean and total agree through that measure. The [mount frequency response](design-review/global-frequency-history.png) shows a 1.16918 MPa whole-solid mean of the nodal cycle-peak elastic von Mises values at 485 Hz. Chromium reopened the logarithmic view, switched between mean and integral, selected an exterior boundary and exported the graph with the scientific table. The targeted transport checks cover 3D volume and surface, planar area and edge, and full axisymmetric revolution against analytical measures and the original snapshots.

### Transient resistive contact heating on spatial faces

Transient Joule Heating in a serial 3D assembly uses the same native face integration and conservative power partition as the stationary route. With fixed DC inputs, the electric precursor supplies the two heat fluxes throughout the study. With one prescribed voltage table, Elmer evaluates the squared drive factor and the original spatial profile together on each opposing face. Every output verifies the native potential against the scaled reference. The joint must have one complete matching Cartesian rectangle per pair, linear electrical properties and a representable potential jump. Independent voltage biases and scheduled currents remain open.

In the 100 mm² control, contact heat is 0.076531365 W at 2.5 V and 0.110205165 W at 3 V. The balance of contact heat, bulk Joule heat, the volumetric source, exterior heat reactions and the measured discrete energy storage closes within 1.7 × 10⁻¹² W. The separate fixed-drive run preserves 0.048980073 W and the prescribed 2 K/s temperature rise to within 6 × 10⁻¹⁰ K at every node. Chromium at 825 px reopened both scheduled frames and verified voltage, heat partition and native identities against the original run `a95f07cd46894ef789c6da5415326106`. [Numerical control](test_handoff.py) · [Saved 3D result](design-review/p3d-spatial-scheduled-resistive-joule.png)

### Graded spatial voltage in the transient contact study

On a 3D Joule Heating assembly, each prescribed potential can use a common voltage table multiplied by a fixed dimensionless coordinate expression, such as `driveRamp(t)*(1+y/20[mm]+z/40[mm])`. Independent time laws and nonzero static biases are still inadmissible. The reference solve recovers the spatial shape. The thermal solve combines it with the squared drive, and each archived electrical frame verifies the corresponding scaled potential. Results identifies the fit error measured at the reference voltage.

In the analytical case varying along both face directions, the 8060-element Tet10 mesh gives 0.146879129 W at 2.5 V and 0.211505945 W at 3 V. Both agree within 0.134% of the exact spatial integral. The archived discrete energy balance closes within 1.4 × 10⁻¹² W. Chromium at 825 px verified both voltages and both exported heat partitions and reopened the original run `1d1301478aaf4872a33928d3e9879645`. [Numerical control](test_handoff.py) · [Graded result](design-review/p3d-graded-scheduled-resistive-joule.png)

### Pulse heating in a resistive contact tutorial

Manager and Workbench open the same editable 3D project with two independently meshed blocks, a 96 mm² electrical and thermal contact, an explicit 65% heat allocation to the source side, and an authored voltage pulse. The guide compares the contact and bulk losses and asks the user to rerun on the same mesh with half the drive. It explains that the constant material properties and isothermal clamps are illustrative. Links from the engineering catalogue now give the sensor arm, tank release, plastic coupon and induction sleeve actual verification benchmarks in their topics.

The native control gives 0.216002169 W of contact heat at 3 V and 0.054000542 W at 1.5 V. The two blocks generate about the same power in their volumes as at the contact. At 3 V the peak temperature rises by 1.195057 K at 2 s. It is still 0.879686 K above the clamp when the drive goes to zero at 3 s. The power balance and the quarter-scaled temperature rise are checked at all four output times. The saved project retains runs `ddb0fe19852c4b81bd6ccc416e19ecc3` and `5dafdef5bdfc44d280110566c27b51b3`. Manager found the lesson and Chromium traversed all five guide steps at 825 px, opened both retained runs and verified the original contact heat CSV. [Numerical control](test_engineering_tutorials.py) · [Manager](design-review/p3d-resistive-joint-lesson-gallery.png) · [Guide](design-review/p3d-resistive-joint-lesson-guide.png) · [Results](design-review/p3d-resistive-joint-lesson-results.png)

### Undamped beam frequency response

A straight 1D cantilever can switch to Frequency Domain on its existing mesh. Elmer assembles the native Timoshenko stiffness and consistent mass and solves the undamped response directly for the prescribed in-phase force and moment amplitudes. Results exposes Cartesian displacement and rotation phasors in metres and radians. A deformation phase changes the line coordinates independently of the quantity used for color. Frequency response in Engineering Analysis interpolates the archived phasor before selecting its component, amplitude or phase. The frequency-response qualification covers off-resonance forcing without damping of a single fixed–free member. [Elmer BeamSolver3D](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/BeamSolver3D.F90)

On the 96-element aluminum beam, the signed transverse tip displacement is −288.686 µm at 12 Hz, −660.464 µm at 32 Hz and +697.634 µm at 48 Hz. Native axial and torsional responses agree with fixed-free wave solutions at every node across all five frequencies. The tip twist changes from +1.491590 mrad at 700 Hz to −0.628849 mrad at 1400 Hz. Chromium at 825 px reopened the 48 Hz outline at phase 180° and exported the complete signed axial-rotation spectrum, with the exact field and solution identities from run `70e80ee619164809ae5fa1af5b62e395`. The existing stationary and unloaded-mode tests passed alongside this control. [Numerical controls](test_beam.py) · [Phase view](design-review/p3d-harmonic-beam-shape.png) · [Signed twist](design-review/p3d-harmonic-beam-torsion-response.png)

### Transient axial and torsional waves on a straight beam

The existing straight cantilever Study uses native Bossak integration from zero displacement and velocity. It supports constant components and interpolation functions for point forces, point moments and uniform forces per unit length. Preflight requires time tables to cover the complete interval and blocks solving them in a stationary or harmonic step. The archived result retains its original time grid and all submitted load tables for display and CSV export. Results and point histories use the same native translations and rotations. The qualification covers an undamped beam with one clamp and one constant section.

The 96-element beam ran eight outputs from 25 to 200 µs with internal steps of 1 µs. A tip-force ramp, distributed axial-force ramp and torque ramp give 0.415524 µm of axial tip motion and 0.357245 mrad of twist at 200 µs. Across all native nodes and saved times the deviations from exact wave solutions, including the axial reflection at the clamp, are below 0.029 nm and 0.088 µrad respectively. Chromium at 825 px verified the two tip authoring selectors, all three submitted schedule CSVs, the native rotation field and the exported eight-frame history from run `80e6a23c3d564653b5b23cb68210e162`. [Numerical control](test_beam.py) · [Tip inputs](design-review/p3d-beam-wave-input.png) · [Point history](design-review/p3d-beam-wave-history.png)

### Grouped dimensional nodal integrals on archived results

Integral and mean evaluates two to eight expressions over the same selected domains or boundaries on one saved frame. Each expression has its own units, integral, weighted mean, input identities and evaluated-node checksum. The group shares the native measure and quadrature weights where available. CSV, JSON and the report table retain the original archive and mesh. A saved group can be copied to another frame of its dataset or a compatible solution at the same coordinate on the study axis. Explicit entity lists require the same mesh. The earlier single-expression history remains available.

The transported-species control checks three expressions with distinct dimensions, exact linear coordinate integration and changing concentrations at both ends of the saved history. It rejects an incompatible sum of pressure and concentration. At 825 px Chromium saved a three-expression group on the resistive-joint tutorial, evaluated a copy at 3 s and a separate copy at 2 s on the lower-voltage archive. The measured coordinate remains 12 mm. The 3 V mean temperature rise is 0.216786587 K at 2 s and 0.246696286 K at 3 s. The 1.5 V copy gives 0.054196647 K at 2 s, within numerical tolerance of one quarter of the original. The exports preserve both archive identities without another solve. [Numerical control](test_transport_time.py) · [Copied group](design-review/p3d-nodal-expressions-group.png)

### Prescribed steady sliding on a native contact pair

A pair in serial stationary small-strain Solid Mechanics accepts a kinetic friction coefficient and a source-relative sliding direction along the original Cartesian edge or rectangular face. Zero friction retains the previous native contact path. The solver applies the prescribed sliding law while the faces are engaged. Positive clearance permits separation. The Results panel reads native shear magnitudes and weights from the original mesh, checks both contact-side tangential resultants, and displays a shear profile or map. CSV retains the coefficient, prescribed direction, integrated resistance and native-field provenance. Automatic stick–slip and large sliding remain open. [Elmer sliding law](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/SolverUtils.F90#L4451)

With coefficient 0.08 the 3D control integrates 0.032046843 N of sliding shear under 0.400585605 N of compression. The planar control gives 3.204777114 N/m and 40.059712528 N/m. Reversing the direction reverses the native tangential support reactions with the same resistance. Opening each joint removes both normal load and shear. Chromium at 825 px verified the authored pair and all three archived contact states per dimension. It independently integrated the exported shear and weights and checked the native array hashes. Both original frictionless states also reopened with their previous fields. [Numerical controls](test_structural_contact.py) · [Pair](design-review/p3d-sliding-contact-pair.png) · [Edge shear](design-review/p3d-sliding-contact-edge.png) · [Face shear](design-review/p3d-sliding-contact-face.png)

A native automatic-friction prototype was also checked. A lateral displacement of 1 µm with initial stick iterations stopped in Elmer with a segmentation fault. The larger displacement controls did not satisfy the established normal-gap acceptance bound. Automatic stick–slip remains an active P3D scientific requirement.

### Stationary normal pressure on a clamped rectangular shell

A Shell component can use the shared Rectangle geometry and a Clamped Shell Edge. Gmsh maps the XY mid-surface to linear quadrilaterals. Elmer constrains both displacement and director change on the selected edge and solves small-deflection bending under uniform normal pressure. Results displays the native displacement and director change plus signed displacement along the plane normal. Graphics uses the original quadrilateral edges and the independently scaled deformation field. Qualification covers a homogeneous isotropic rectangular shell. [Elmer ShellSolver](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/ShellSolver.F90)

The 600 × 240 × 5 mm cantilever under 100 Pa gives a peak displacement of 2.221910 mm on the refined mesh. The analytical strip prediction with zero Poisson ratio, including shear, gives 2.221838 mm. The maximum nodal deviation decreases from 0.673 µm to 0.179 µm when the target element size halves from 30 to 15 mm. Both clamped vectors are identically zero at the restrained nodes. Chromium at 825 px reopened the signed field, displaced shell and reference outline and checked the original field checksum. Replay retains runs `d06373a2e8b14ebda7590f219e272c03` and `da0e029350814f7eb68fd42e8b497cf7`. [Numerical controls](test_shell.py) · [Normal displacement](design-review/p3d-flat-shell-bending.png)

### Unloaded eigenfrequencies on a clamped rectangular shell

Study can retain the mesh while switching the rectangular Shell component to Eigenfrequency. Preflight requires a clamp and disables the solve while Normal Pressure is enabled. Elmer assembles native mass and stiffness and exports a displacement and director vector for each requested eigenmode. Results keeps both fields in arbitrary units and uses displacement to draw the deformed mid-surface and reference outline. This covers unloaded homogeneous isotropic rectangles. Shell buckling, prestressed eigenfrequencies and curved modal geometry remain open. [Elmer ShellSolver](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/ShellSolver.F90#L2323)

The first mode of the 600 × 240 × 5 mm cantilever is 11.424047 Hz against 11.423913 Hz from the thin-strip reference. The maximum deviations in the tip-normalized displacement and director profiles are 0.0055% and 0.013% of their corresponding tip values. The archive retains all five requested modes and zero translation and director change on the clamp. Chromium at 825 px reopened the first displacement mode and the third director mode, verified their native checksums and displayed the deformed outline. Replay retains run `9e2b5eacff774f61b22b362a0b303101`. [Numerical control](test_shell.py) · [First flexural mode](design-review/p3d-shell-flexural-mode.png) · [Third director mode](design-review/p3d-shell-mode-director.png)

### Undamped shell response to harmonic pressure

Frequency Domain computes the native response of a clamped, isotropic rectangular mid-surface under a spatially uniform pressure amplitude. Each frequency uses the native mass and stiffness with a direct complex solve. The archive requires the relative linear residual at every submitted frequency and retains the residual values and tolerance. Results opens displacement and director phasors, phase-dependent deformation independently of the field displayed, and the signed point spectrum from the archived arrays. Qualification covers the undamped response away from resonance. [Elmer ShellSolver](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/ShellSolver.F90#L2757) · [Elmer linear residual](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/SolverUtils.F90#L11414)

For the reference cantilever under 100 Pa, the signed tip deflections are +2.755269 mm at 5 Hz, +5.905209 mm at 9 Hz and −1.550528 mm at 18 Hz. Every node agrees within 0.270 µm with the forced Euler–Bernoulli strip solution. The native relative linear residual stays below 1.1 × 10⁻⁸ across the three frequencies. Chromium at 825 px reopened the outline at 18 Hz and phase 180°, verified the director field checksum and exported all three signed director samples at the free-edge midpoint. Replay retains run `1a5e5f70cf1e4eaa9d755c37cdb98205`. [Numerical control](test_shell.py) · [Phase view](design-review/p3d-harmonic-shell-shape.png) · [Signed response](design-review/p3d-harmonic-shell-director-response.png)

### Time-dependent shell response to a pressure ramp

Time Dependent drives the same rectangular mid-surface from zero displacement and velocity using native Bossak integration. Normal Pressure accepts a uniform constant or a piecewise-linear table in pascals. Preflight requires table coverage through the last output. Results retains the submitted schedule, nodal displacement, signed deflection and director change. The archive checks the native linear residual at every internal step, including those between saved fields. Qualification covers a homogeneous clamped rectangle without material damping or geometric nonlinearity. [Elmer ShellSolver](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/ShellSolver.F90#L2359)

The native run ramps from 0 to 100 Pa in 40 ms and holds through 80 ms. Eight outputs at 10 ms intervals use 80 internal steps. The tip reaches 3.719447 mm at the 60 ms output and returns to 2.838450 mm at 80 ms. The maximum nodal difference from the independently forced cantilever modal series is 3.872 µm. Chromium at 825 px verified the pressure-table selector, exported the original schedule and reopened the director field and signed history of the free-edge midpoint. Replay retains run `56c441169d8e4ca093ab3ffe3bafc5b0`. [Numerical control](test_shell.py) · [Pressure table](design-review/p3d-shell-ramp-input.png) · [Tip history](design-review/p3d-shell-ramp-history.png)

### Electronics cover vibration tutorial

Manager and Workbench share an editable aluminum-shell lesson. The five-step guide starts with the 1 mm cover and its first unloaded bending mode, then switches to Frequency Domain and uses a 30 Pa normal pressure on the same mesh. The lesson plot evaluates signed Z displacement at the free-edge midpoint using each archived result. The final step increases the thickness to 1.2 mm. The model uses an ideal clamp and an undamped off-resonance response.

The unloaded numerical mode is 58.637269 Hz. At 25, 45 and 90 Hz the 1 mm cover gives +155.269, +310.784 and −96.615 µm. At 45 Hz the thicker cover gives +124.823 µm, about 60% less, on the original mesh. Manager opened the lesson and Chromium at 825 px traversed the guide, reopened the first mode and exported both signed responses. The local tutorial replay retains the modal run `028da416ca924a2792d67ce2052342c1` and frequency runs `739cb9bbb2bd47c4944e144085261bba` and `6e7fab8c689542e48398fdb49895b6cc`. [Numerical controls](test_engineering_tutorials.py) · [Manager gallery](design-review/p3d-cover-gallery.png) · [Guide](design-review/p3d-cover-guide.png) · [Signed response](design-review/p3d-cover-results.png)

The [capability audit](CAPABILITY_AUDIT_RU.md#implemented--qualified) records the reclassified shell, beam, contact and Results scenarios without changing the original snapshot or ledger mechanism.

### Breathing modes and driven vibration of a quarter-cylinder

The quarter-cylinder can reuse its mapped mesh for Eigenfrequency, Frequency Domain and Time Dependent. The existing plane symmetries constrain the unloaded structure, and the linear pressure response uses the reference cylindrical geometry. Results keeps the archived Cartesian modes and phasors, signed radial displacement in Time Dependent, and separate deformation and outline controls. The numerical control uses zero Poisson ratio so the uniform breathing motion has an independent radial membrane solution. More general curved CAD, clamps on arbitrary curves, coupled layer laws and prestressed shell stability remain open. [Elmer ShellSolver](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/ShellSolver.F90#L2757)

The breathing mode near the requested 3240 Hz search is 3242.423701 Hz versus the membrane value 3241.509218 Hz. Under a 30 kPa harmonic pressure the means are +11.835518 µm at 1 kHz, +17.286901 µm at 2 kHz and −20.521477 µm at 4 kHz. Every node agrees within 0.123% of the independent response. A pressure ramp reaches 30 kPa at 100 µs and holds through 200 µs. At 200 µs the native mean radial displacement is 19.626006 µm. All eight fields are within 80 nm of the radial oscillator reference. Maximum native relative residuals are 3.09 × 10⁻¹² across frequencies and 5.09 × 10⁻¹⁶ over the 80 internal time steps. Chromium reopened the breathing mode with reference outline, the driven 4 kHz view and the final signed radial field at 825 px. Replay retains `7f2be1af5c8f4b499b1a8fe62f36157a`, `77c59cdaead145b2a50634042d1fd0c7` and `2a5466d4231e4fa687a7eba4960337ff`. [Numerical controls](test_shell.py) · [Breathing mode](design-review/p3d-curved-shell-breathing-mode.png) · [Radial displacement](design-review/p3d-curved-shell-breathing-ramp.png)

### Grouped spatial expression histories

Integral and mean now evaluates a group of two to eight nodal expressions across saved time or frequency frames. The expressions share one selection and one fixed mesh measure, with common native quadrature weights where available. The chart switches among formulas with separate units. CSV, JSON and the report retain both spatial reductions, each native frame identifier and mesh checksum, and each formula's input and evaluated-array checksums. A saved history can be reopened without recomputing the solution. Moving meshes, side-specific fields and outward vector flux remain outside this group workflow.

The transient species control checks five frames against concentration decay, integrates the position exactly and verifies the input checksums at every time. Chromium at 825 px exercised the original contact-heating archive over four times. Mean excess temperature grows from 0.109769 K at 1 s to 0.251686 K at 4 s while the selected centroid stays at 12 mm. The cover's undamped frequency archive gives a mean displacement phasor magnitude of 121.804 µm at 45 Hz, with the selected centroid at 60 mm across all three frequencies. Chromium switched formulas and verified CSV, JSON and report export on both archives. [Numerical control](test_transport_time.py) · [Time history](design-review/p3d-expression-history-time.png) · [Frequency history](design-review/p3d-expression-history-freq.png)

### Current-driven transient resistive contact

Normal Current Density can drive a paired resistive contact through a shared piecewise-linear table. The predictor solves native linear electric conduction at the largest signed drive magnitude. The heat source uses the square of the signed drive ratio, and every output checks the original potential against the scaled predictor. Results and CSV retain the current density, reference density, table, partition and native potential checksum. Qualification covers a uniform current on matched planar or Cartesian spatial contact regions with grounded, constant-property conductors. Independent voltage and current schedules, mixed biases and general contact faces remain open.

At +1000 and −1500 A/m² the planar contact generates 12 and 27 W/m. The spatial control gives 0.096001925 and 0.216004331 W against 0.096 and 0.216 W. The native inlet potential changes from about +2 V to −3 V, with absolute deviations across the spatial nodes below 1.6 mV. At zero current both contact and bulk Joule heating vanish, and the thermal discharge continues. The independently integrated BDF balance closes within 3.8 × 10⁻¹¹ W/m in the planar case and 2.1 × 10⁻¹² W in the spatial case. Workbench at 825 px verified the authoring table and all six original CSV rows. Replay retains runs `6683ac441d0d4142bff4c9a754401a94` and `24d5f1091e374246aa3fea5ac898988f`. [Numerical controls](test_handoff.py) · [Authoring](design-review/p3d-current-heat-authoring.png) · [Spatial report](design-review/p3d-current-heat-results-1.png)

### Stationary shell edge force and face stresses

A rectangular shell accepts Shell Edge Load in global XYZ as force per metre of the selected edge. It can act alongside pressure. The Results catalogue recovers membrane force and bending moment per width and top and bottom in-plane stress from the archived displacement and director fields. It uses the original quadrilateral interpolation and Jacobian-weighted nodal derivatives. The top and bottom faces are at +h/2 and −h/2 in the reference XY configuration. This recovery uses homogeneous isotropic plane stress and small deflection. General laminates, transverse stress and curved-surface stress recovery remain open. [Elmer shell formulation](https://www.nic.funet.fi/pub/sci/physics/elmer/doc/ElmerModelsManual.pdf#page=66)

With 2 kN/m of axial edge load and 100 Pa of transverse pressure, the 600 × 240 × 5 mm shell has an axial tip extension of 3.428571 µm and recovers the 2 kN/m membrane force. On the refined mesh the signed top and bottom stress at the restraint is −3.813350 and +4.613350 MPa. The maximum bending moment error falls from 0.877500 N to 0.444375 N when the target mesh size halves. Away from the end edges the refined maximum error is 0.005625 N. Chromium at 825 px verified the edge load, both face stress fields, the deformed shape with its reference outline, and the signed 65-point profile and its original checksums. Replay retains `5ad2a63feaba46baba25cce88027f91c` and `893c177d2e5644b2911ebe7163fe51da`. [Numerical controls](test_shell.py) · [Top face](design-review/p3d-shell-layer-stress.png) · [Bottom face profile](design-review/p3d-shell-layer-profile.png)

### Stationary membrane tension on a polygonal shell

Shell surface components can use a filled Polygon in the common CAD editor. The free linear triangular mesh carries the original vertices and edges through ShellSolver, deformation, stress recovery and numerical queries. The mapped rectangle and quarter-cylinder retain their quadrilateral routes. The control uses a homogeneous stepped outline with one clamped edge and a uniform global force per length on two separated edge segments. Polygon-specific qualification covers stationary small-strain membrane response. General imported curved surfaces and multilayer constitutive laws remain open.

The native 415-element model recovers 1,000 N/m of membrane force and 0.833333 MPa on both faces with zero bending. The long edge extends by 1.428571 µm. The area integrated from the native triangles is 0.0075 m². Chromium at 1366 × 768 reopened the deformed original triangular mesh and reference outline and exported a 65-point membrane stress profile with its original field and mesh checksums. Replay retains run `2ff89e3566a14fcea912cbaa2ecdceac`. [Numerical control](test_shell.py) · [Triangular mesh](design-review/p3d-polygon-shell-shape.png) · [Stress profile](design-review/p3d-polygon-shell-profile.png)

### Sand-grain roughness on OpenFOAM RANS walls

Wall accepts an equivalent sand-grain height in length units and a dimensionless roughness coefficient between 0.5 and 1.0. It uses the [Foundation rough wall function](https://cpp.openfoam.org/v14/classFoam_1_1nutkRoughWallFunctionFvPatchScalarField.html) with a no-slip velocity condition. Study requires a Foundation RANS closure. Results shows the exact submitted settings next to the native wall data.

On Foundation 13 and 14, the same 4,000-cell k–ε channel converges at a bulk Reynolds number of about 39,992 with a 50 µm equivalent height and coefficient 0.5 on both walls. The developed skin-friction coefficient is about 0.00600 from the native face tractions and 0.00601 from the independent pressure gradient. The dimensionless sand-grain height is 10.858–10.866. The native wall viscosity agrees with the transitionally rough log law evaluated from the saved near-wall cells to about 0.001%. The [Workbench replay](design-review/p3d-sand-grain-wall-results.png) opens the submitted settings and [exports the original friction faces](design-review/p3d-sand-grain-wall-friction.png). The Foundation 13 archive is `f550accf21cc49489336cab12a02aaba` and the Foundation 14 archive is `efc7f2e0f4a64dceaaf531c4d5bec708`.

The numerical control covers uniform stationary planar k–ε rough walls. Spatial and transient rough-wall cases and other closures still need their own reference controls. The native wall function uses a sand-grain equivalent rather than resolved surface geometry.

### Stress concentration around a circular shell cutout

In Shell surface, build a rectangular or polygonal face, add a circular tool and apply Difference. The remaining face uses the existing linear triangular shell route, and the original void remains in the result mesh. Newly prepared embedded meshes use the implicit element family. The Workbench labels older shell and beam meshes by their actual element family when they retain the earlier tetrahedral placeholder.

In the 160 × 80 mm shell with a 10 mm diameter opening, a 1.2 mm section and an edge force of 1200 N/m give a 1 MPa far-field stress. Refinement from 6,700 to 40,168 native triangles raises the recovered peak from 2.582359 to 2.909816 MPa. The [Kirsch infinite-panel reference](https://mechanics.ju.se/SolidMechanics/StressConcentration.html) is 3 MPa. The error in the triangulated area falls from 0.6575 to 0.1261 mm². Both surfaces agree within 0.01 Pa for the in-plane loading. A 50 mm archived profile across the opening returns gaps at all 19 samples strictly inside the hole in the 101-point control. Workbench reopens the [stress field](design-review/p3d-shell-cutout-stress.png) and [the gapped profile](design-review/p3d-shell-cutout-profile.png) on the same original mesh. The coarse and refined archives are `fc63e39ba8734a268cacc886935c90ba` and `b3f6322a90d14056ab126e56b578875a`.

The control covers a stationary linear homogeneous planar shell with one connected face. The clamp and finite panel width limit comparison with the infinite-panel solution. Arbitrary curved cutouts and layered sections remain open.

### Sampled coverage of profiles across gaps

A partial profile reports the requested path length, the length represented by intervals with a value at both ends, and the percentage. JSON retains the separate distance ranges. Workbench and CSV and HTML reports show coverage for A, B and the shared difference when a comparison crosses a void. Whole-path totals remain unavailable for any incomplete curve. Spacing determines which gaps the samplers detect.

The [two-mesh shell comparison](design-review/p3d-shell-path-coverage.png) samples a 50 mm path at 65 points. Both archives have 52 valid samples, with 39.0625 mm (78.125%) covered by adjacent valid samples. The 101-point control hits both hole edges and returns 40 mm sampled length. Chromium verified both immutable source hashes, empty values across the gap and the same coverage in CSV, JSON and HTML at 825 px. The independent bent-profile control retains its full 110 mm length and temperature integral.

### Two prescribed terminal potentials on a resistive contact

A serial transient Cartesian assembly can prescribe two uniform electric potentials, each using its own interpolation table or a constant. At least one terminal uses a time table. The difference of the terminal laws drives the heat while their common offset remains in the native potential field. Elmer resolves one reference electric field at the largest absolute difference over the combined table knots. Every saved frame verifies the full potential including the offset. The Workbench and the contact CSV show each terminal, its submitted law and the signed difference.

The two tables in the planar and spatial controls use distinct time knots. The terminal levels are 3 and 1.5 V, then both 2 V, then −1 and 2 V. Contact heating in the planar control is 6.75, 0 and 27 W/m. The spatial control gives 0.054000542, 0 and 0.216002169 W. Both specimens retain a uniform nonzero potential and continue cooling at the equal-voltage output. The discrete energy residual stays below 3.1 × 10⁻¹⁰ W/m and 2.6 × 10⁻¹² W. The [common-voltage frame](design-review/p3d-two-terminal-common-voltage.png) and [reverse-voltage frame](design-review/p3d-two-terminal-reverse-voltage.png) retain the terminal values, all four frame hashes and the original heat partition through Results and CSV. The planar archive is `61965e43bc3a4fc5b43115402140aa74` and the spatial archive is `b746bcc526c04c3c8a58fb11cd53838c`. The earlier grounded current-density control also passes.

The numerical control uses temperature-independent conductivity and matching Cartesian contacts. The independent-shape extension is qualified on planar edges and Cartesian 3D faces in the controls below. Additional electrodes and mixed current and voltage inputs remain open.

### Simple supports on a flat shell

Simply Supported Shell Edge fixes the transverse displacement and the tangential component of director change on a Cartesian edge. Its in-plane setting leaves the edge free or restrains normal translation. Four simple supports can model a simply supported panel. Two restrained orthogonal edges remove the in-plane rigid motions in the qualified case. The Workbench names shell boundaries as edges and shows the actual triangular or mapped shell mesh in the sizing editor. [Hard simple support in the Reissner–Mindlin model](https://www-users.cse.umn.edu/~arnold/papers/rmexamples.pdf#page=4)

A 120 × 120 mm panel with a 1.2 mm section and 100 Pa normal pressure gives 7.608531 µm at the centre on 1,600 quadrilaterals. The Navier reference with transverse shear gives 7.608664 µm. The maximum difference over all native nodes is 1.025 nm. The first unloaded bending mode on the same mesh is 403.479503 Hz versus 403.389366 Hz in the thin-plate limit. The control verifies zero transverse displacement and tangent director change at the supported edges and nonzero director change normal to the edge. Workbench restores the [support settings](design-review/p3d-simply-supported-editor.png) and the [first mode](design-review/p3d-simply-supported-mode.png) with the original undeformed outline. The stationary archive is `be65fbc973e44b4680db95017256a427` and the modal archive is `ef4bcd7e18f644ffae1a9be969c7d33a`.

The numerical qualification covers linear bending and the first unloaded mode on one homogeneous flat square. Curved simple supports and shell stability remain open.

### Straight beam with piecewise-constant sections

Build connected collinear Line Segments and assign the base Elastic Beam Section. Beam Segment Section can override area, second moments, torsional constant and shear correction on selected segments. All sections share the transverse reference axis. The native mesh checks that each CAD joint has a shared node, the clamp and tip are exterior endpoints, and element lengths sum to the chord. Results shows segment distances from the clamp, submitted section properties and the original field and mesh identities in the section CSV.

The two-segment control uses lengths of 40 and 80 mm, cross-sectional areas of 100 and 40 mm² and two elastic materials. A 10 N axial force and 0.003 N·m torque give 257.143 nm of tip extension and 25.3192 µrad of twist. The native displacement and rotation agree with the piecewise axial and torsional integrals at all 31 original nodes. The original section profiles give 10 N and 0.003 N·m across the joint. Chromium reopens the [two section intervals](design-review/p3d-two-section-beam-sections.png) and the [continuous axial profile](design-review/p3d-two-section-beam-profile.png) from archive `49595180191748fe9c0aa80b319b85d8`. The earlier uniform-section cantilever passes on the same reader.

The numerical control covers a stationary straight beam with one clamp and a common section orientation. The distributed force feature currently acts on the full beam. Bent frames, general joints and dynamic sectional load recovery remain open.

### Spherical Stokes settling on archived flow

Results → Release particles on saved flow accepts spherical particles by diameter, density and gravity for a 3D single-phase OpenFOAM archive. It resolves the response time from the original molecular viscosity and derives buoyancy from the original fluid density. The analysis caps the integration step at half the response time, keeps the archived velocity hashes and reports the peak relative Reynolds number at matched trajectory samples. The authored sphere inputs and resolved carrier properties enter JSON, CSV and HTML. [Spherical Stokes response and its low-Reynolds assumptions](https://link.springer.com/article/10.1007/s00348-021-03274-9) · [Weight and buoyancy in terminal settling](https://www.sciencedirect.com/topics/engineering/settling-rate)

In the Foundation 14 control, a 25 µm sphere of density 1000 kg/m³ falls 3.746160 mm in 0.2 s through archived laminar air. The molecular viscosity is 1.8 × 10⁻⁵ Pa·s, the response time is 1.929012 ms and the terminal slip is −18.900903 mm/s. All 241 trajectory samples locate carrier velocity, with peak relative Reynolds number 0.0315014. The numerical test compares every saved position and vertical velocity with the independent settling curve and bounds the perturbation from the carrier cross-flow. The [Workbench replay](design-review/p3d-stokes-settling-result.png) authors the release, tracks and exports from archive `1c6d384481974fe890f327e1c800fb4f`.

The calculation uses a dilute one-way point-particle model. Added mass, turbulence dispersion, finite-radius wall contact and higher-Reynolds drag remain open.

### Signed transient heat balance for a resistive contact

Results reports stored sensible heat relative to the first archived temperature. It integrates the original temperature arrays with constant material heat capacity and the mesh quadrature of each solid. The signed power balance combines bulk and contact Joule heating, volumetric heating, outward prescribed-temperature reactions and the native BDF storage rate. CSV retains the time, reference time, temperature, mesh and archive identities, time integrator settings and each available term.

In the planar and spatial two-terminal controls the first complete BDF2 history occurs at 3 s. The planar storage rates at 3 and 4 s are +46.533666 and −6.534168 W/m. The spatial rates are +0.37223706 and −0.05223077 W. The largest absolute residual over these outputs is 9.30 × 10⁻¹² W/m and 2.59 × 10⁻¹² W, respectively. The spatial stored heat change at 3 s is +0.27698867 J relative to 1 s. The [compact Workbench replay](design-review/p3d-contact-heat-balance.png) verifies the signed terms, the original temperature hashes and the blank rate and balance cells in the first two CSV rows. Replay retains planar run `8adaf79fffc645ac884e6c8ecddc943e` and spatial run `8ea38a91464a41b9ac6b9eeb13a70d7f`. [Numerical controls](test_handoff.py)

The qualified balance covers planar and spatial Cartesian resistive contacts with constant capacity, Joule sources and prescribed-temperature reactions. A discrete rate requires the complete native stencil. Saving every second or later step retains stored heat and suppresses the rate and residual.

### Line loads on selected beam segments

Stationary Distributed Line Load applies each constant global force density to its selected CAD segments. Preflight identifies overlapping assignments and links to the conflicting feature. The reported clamp balance and section actions integrate the distal portion of each loaded span. Results lists the loaded intervals and exports their submitted vectors, distances from the clamp, native reaction hash, mesh and solution identities. The reader continues to reproduce the section arrays of older uniformly loaded archives.

The 120 mm cantilever uses separate axial and transverse loads on the outer 40 mm segments. The middle 40 mm is unloaded. Elmer returns clamp forces of −0.400000 and −0.240000 N and a moment of −0.062400 N·m. On the 120-element mesh, axial, shear and bending resultants agree with independent equilibrium at all 121 nodes within 10⁻¹⁰ in their respective SI units. The transverse tip displacement is 5.152789 µm. Its error relative to the Timoshenko reference decreases from 0.357 nm at 2 mm element length to 0.089 nm at 1 mm. Workbench verifies the [two submitted intervals](design-review/p3d-segment-beam-loads.png) and the [continuous shear profile](design-review/p3d-segment-beam-shear.png) across the unloaded span. Replay retains `6813f83ad36c415c9ecb6f69a54c912e`. The uniform-load and piecewise-section controls also pass. [Numerical controls](test_beam.py)

Distributed couples and general frame joints remain open.

### Tutorials for distributed loads and contact heating

The [sensor rail lesson](design-review/p3d-loaded-sensor-rail-gallery.png) starts an editable three-segment beam with separate near- and far-end loads. It uses the archived shear field to populate a [61-point traverse](design-review/p3d-loaded-sensor-rail-lesson-shear.png). Removing the far-end transverse load on the same mesh reduces the middle-span shear from 0.72 N to zero and changes the clamp's transverse reaction from −0.24 N to +0.48 N. The tip moves +5.152789 µm before the change and −0.245634 µm after it. The Linux Manager gallery and Chromium at 825 px verified the lesson, both archive identities and the plotted values. The source runs are `537c157950db4fa4bbad984b06917899` and `5376ddfcb81e47afba777a03530c607c`.

The [resistive joint lesson](design-review/p3d-pulsed-resistive-joint-guide.png) now follows the signed heat balance at 3 s after switch-off. At 3 V and 1.5 V peak drive, the BDF2 storage rates are −31.866503 and −7.966626 mW. Each matches its outward heat in magnitude with residual below 6.7 × 10⁻¹³ W. Both control runs share the mesh, and Chromium verifies both exported balances and their original temperature hashes. The source runs are `ceef36e3bf7146c68e14123665941d49` and `8713f461355545ce8f5c79b94f7662ff`. [Tutorial controls](test_engineering_tutorials.py)

### Wall-resolved Spalart–Allmaras in OpenFOAM Foundation 14

Single-Phase Flow offers Spalart–Allmaras with an inherited or inlet-specific ratio of modified to molecular kinematic viscosity. The native setup transports `nuTilda` and uses zero modified viscosity at smooth no-slip walls. Results exposes the submitted ratio, both original viscosity fields and the native wall diagnostics. The modified field opens directly from the field catalogue as a native cell map and exports with its cell and solution identities. Foundation evaluates the damping factor from the preceding turbulence iterate. Results retains both original arrays. [Foundation 14 implementation](https://cpp.openfoam.org/v14/SpalartAllmaras_8C_source.html)

The 9,600-cell stationary channel converged at a bulk Reynolds number of about 39,969. The coefficient of skin friction is 0.00515 from wall traction and 0.00513 from the independently fitted pressure gradient. Dean's value is 0.00516. The developed first-cell y⁺ is 0.751 and agrees with u⁺ in the viscous sublayer. A preliminary mesh with y⁺ around 14 missed the friction criterion. The qualified mesh used 60 cells across the gap with a centreline-to-wall cell size ratio of 100. The [inlet settings](design-review/p3d-spalart-allmaras-inlet.png) and [cell evaluation](design-review/p3d-spalart-allmaras-cells.png) reopen run `a39a476c10214918a4e58c60080b51ba` at 825 px. [Dean correlation](https://www.ndl.iitkgp.ac.in/re_document/asme_dl/1234567_asme_journal_JFEGA4/5160) · [Numerical controls](test_foam.py)

The separate planar startup retains three native steps at 2 ms spacing. It verifies the eddy viscosity against each preceding modified-viscosity field, checks flux closure and reads a distinct original cell hash at each time. The measure-weighted modified viscosity evolves from 4.613100 to 4.395697 mm²/s. Its run is `7f944dbd463d434780f3b3d4a50df940`. The Foundation 14 k–ε channel and RANS settings regressions also pass. The spatial startup control is recorded below. Fully developed spatial turbulence, external-flow controls and rough walls for the one-equation model remain open.

### Sticking on an engaged Cartesian contact

Select Stick while engaged in the identity pair. Elmer reuses the reference projection of the coincident Cartesian boundaries while updating the unilateral contact state. Sticking restrains tangential motion only at engaged nodes. Qualification verifies matching source and destination mesh nodes, equality of their tangential displacements, agreement between native point loads and traction, and the shear resultant balance. Results exports each stick flag and the original traction, stick and mesh identities. [Elmer projector initialization](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/SolverUtils.F90#L24369)

The planar and spatial controls impose axial compression and uniform shear on two linear elastic blocks. The analytical interface stresses are 4,000 Pa normal and 20 Pa tangential. The spatial resultant is 0.400 N normal and 0.002 N tangential. The planar resultant is 40 N/m and 0.200 N/m. The maximum tangential jump on the 81 spatial source nodes is 2.98 × 10⁻¹⁵ m. Both dimensions retain zero traction and zero sticking nodes after opening. The [contact face replay](design-review/p3d-sticking-contact-face.png) shows the original native traction at 825 px. Planar archives are `9e8d2122df0146babe761c9b7a0cf00c` and `0f7d53909c294eb18332d9f4acf89cd5`. Spatial archives are `9fe6b33e10f241ddb7e558e48290b55e` and `01b936b814f64f2ead9f4f415813464f`. [Numerical controls](test_structural_contact.py)

The automatic-friction investigation reproduced a projector rebuild failure in the pinned release. A local test of the tangent-index correction and fixed projection found complete sticking and sliding states. Its sliding state still exceeded the existing bound on native contact distance, and the diagnostic module was confined to the disposable solver experiment. Automatic transitions remain active work. The shipped sticking mode uses the unmodified pinned Elmer package.

### Automatic Coulomb contact with one tangential state

Automatic Coulomb contact uses the existing native stick and sliding routes with the unmodified Elmer package. A sticking trial tests the local shear against the Coulomb limit at the engaged nodes. The same solution is retained when the pair opens or every engaged node satisfies that limit. If every engaged node exceeds it, a frictionless trial resolves the source motion direction and the final model solves sliding. Results checks the final local shear, relative slip and normal gap. The original trial files are retained in the solution archive and their hashes enter the contact CSV. A mixed trial produces a specific failure and remains available in the attempt history.

The spatial control uses a coefficient of 0.08 and a 100 µm axial closure. The low tangential load sticks with a 0.002 N shear resultant. The high load exceeds the sticking limit at all 81 contact nodes. The final run gives 0.399928 N in compression and 0.0319942 N in shear, with slip from 81.4829 to 81.8970 µm along +Y and minimum native gap −1.66 nm. Opening the contact removes its tractions. The [Workbench replay](design-review/p3d-automatic-coulomb-result.png) verifies all three states and the exact hashes of both archived trials. The spatial runs are `91edfd21140b46bcbd89837e6ff93c1f`, `eb0be714be554d349903f8452786b507` and `8579bb4ab671441e8e328b1e3f22c549`. [Numerical controls](test_structural_contact.py)

The planar controls also select sticking, opening and whole-edge sliding. With coefficient 0.01 the sliding case gives 39.997242 N/m compression and 0.399972 N/m shear. Relative slip spans 46.3854 to 46.8130 µm across 21 nodes. A separate planar load with coefficient 0.08 produces mixed cone membership and the managed attempt returns the mixed-zone diagnostic without a completed solution. The planar runs are `a635c3859c5e41bd8e022191f50b72d8`, `0185c4f26e8440f8af9bd3db9f4fbf58` and `c5e9b678e3e8405d82d821f2c7c4aec9`. The mixed-load attempt is `857b3c28f33445b8a55921914ab9a924`.

The route uses a serial stationary Cartesian pair with matching tangential mesh coordinates and one static and kinetic coefficient. Mixed local states, reattachment and friction history remain open.

### Initial clearance under tangential contact load

Explicit sticking and single-state automatic Coulomb contact use the assembly's initial clearance for matching spatial block faces. In the control, a 25 µm closing displacement reduces the initial 50 µm gap to 25 µm with zero normal and tangential reactions. Applying 100 µm axial displacement uses 50 µm to close the gap. The remaining elastic displacement gives 0.200 N compression. Both sticking paths carry the expected 0.002 N shear with a maximum relative tangential motion of 1.71 × 10⁻¹⁴ m.

With stronger shear, the automatic route selects sliding and gives 0.199991 N in compression and 0.0159992 N in shear at a friction coefficient of 0.08. The native slip spans 41.3361 to 41.4412 µm and the remaining gap stays within 0.46 nm of zero. All automatic cases use one preserved mesh. The [Workbench replay](design-review/p3d-clearance-contact-result.png) checks the original clearance, gap, reactions and both trial hashes in the CSV at 825 px. The explicit runs are `94ba93a43fdb410f87780b85d2ef5cdb` and `da2976031f864ceaa5ea92232337f0c0`. The automatic runs are `cb04877031fc4ab681871dbcd3756824`, `ee94471b65fa40098945ad8f31177fa4` and `094deb0149864d11995de636b7a94a10`. Clearance authoring remains limited to the supported spatial assembly faces. [Numerical controls](test_structural_contact.py)

### Harmonic and transient line loads on separate beam segments

Frequency Domain and Time Dependent use the native force density for each selected beam segment. Independent time tables retain their domain assignments in Results and the original table and artifact digests in CSV. The existing diagnostic identifies overlapping assignments. Section resultants for dynamic studies, general frame joints and distributed couples remain open.

The shared 600-element mesh has two 100 mm axial load spans with opposite signs and three unloaded spans. The 400 and 1,600 Hz fields differ from the cantilever Green function by at most 0.050 nm at all 601 nodes. Four transient outputs from 3 to 12 µs agree with the ramped distributed-force wave solution to 0.138 nm before end reflections. Chromium at 825 px verified the original harmonic displacement phasor, [both time tables and domain selections](design-review/p3d-dynamic-segment-schedules.png) and the [signed axial profile](design-review/p3d-dynamic-segment-profile.png). The native runs are `d344aa6d9ec746bf8dffb27e1e93a434` and `7d220ad5d51541f08bdeeb99fbb47646`. [Numerical control](test_beam.py)

### Spherical drag at finite slip Reynolds number

Particle Analysis can select Schiller–Naumann drag on a saved three-dimensional single-phase OpenFOAM solution. It evaluates the Reynolds number from the local fluid–particle slip at each integration stage and includes buoyancy from the original fluid density. The correlation takes the quadratic branch from Re = 1,000. The method and report preserve the original fluid properties and field hashes, particle inputs, still-fluid terminal slip and peak sampled Reynolds number. Earlier spherical releases continue to use Stokes drag. [Correlation](https://cpp.openfoam.org/dev/SchillerNaumannDrag_8C_source.html)

The 250 µm sphere falls 5.560318 mm in 35 ms in the Foundation 14 archive `8dcb31235b504546b24ccbbecb5c22c5`. Its peak sampled Re is 5.06866 and its computed still-fluid terminal speed is 0.946149 m/s. Independent quadrature bounds the whole trajectory against the still-fluid differential equation. A second release from 80 m/s initial slip starts at Re 1,333.33 and matches the analytical quadratic decay of speed and displacement. The 25 µm Stokes control and the existing wall-rebound regression pass. Chromium at 825 px authored the sphere on the saved flow and checked CSV, JSON and HTML exports without a carrier solve. The model is one-way and assumes a spherical point particle. Added mass, lift, turbulence dispersion and finite-size wall interaction remain open. [Numerical control](test_particle_dose.py) · [Workbench](design-review/p3d-schiller-naumann-result.png)

The editable sampling duct tutorial solves the low-speed air flow once and opens both droplet analyses on the same archive from Results. At 35 ms the 250 µm droplet drops 5.654549 mm with Stokes drag and 5.560318 mm with Schiller–Naumann drag. The exercise also lets the user edit diameter and duration to examine the low-Reynolds-number limit. Linux Tk verified the lesson in the Particles catalogue. Chromium at 825 px replayed all four steps and exported both original trajectories and their shared velocity hash from `c231fb4b81134360bc3ac903660b4ca7`. [Manager](design-review/p3d-settling-duct-gallery.png) · [Guide](design-review/p3d-settling-duct-guide.png) · [Results](design-review/p3d-settling-duct-lesson-result.png)

### Scheduled exterior and volume heat in the contact balance

The transient resistive-contact balance evaluates prescribed inward flux, convection and volumetric heat on the original mesh at each saved time. It uses the submitted constants or time tables for flux, film coefficient, ambient temperature and volume sources. The native temperature loads use the bulk equations. At shared prescribed-temperature nodes, the balance subtracts the adjacent flux contribution integrated against those nodes' shape functions. CSV preserves the corrected temperature reaction and the shared contribution separately. The ambient radiation and tabulated capacity extensions below use their native quadrature. [Elmer load assembly](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/SolverUtils.F90)

The planar and spatial two-terminal studies reverse the direction of both imposed surface power and convection between 3 and 4 s. The spatial model gives −6.720 mW prescribed inward power and +15.8924 mW convective outward power at 3 s, then +14.400 mW and −37.1795 mW at 4 s. The full balance closes to 3.47 × 10⁻¹¹ W/m in the planar control and 4.36 × 10⁻¹² W in the spatial control. Chromium verified the three exterior terms, the shared-node correction, the signed CSV and the temperature digests at 825 px. The native runs are `c5d2e595b5f54eb49b022d821dde2d7f` and `4a28125c3715474cb9da7834c3b24a4f`. [Numerical control](test_handoff.py) · [Results](design-review/p3d-contact-external-heat.png)

### Graded scheduled voltage on a planar resistive edge

Planar assemblies can multiply a shared voltage table by a stationary spatial expression on each electrode. The reference solve recovers the native potential jump along a full matching Cartesian edge. A checked quadratic fit of that jump supplies nonnegative heat flux. Both applied sides conserve the original quadrature power, accounting for each side's boundary interpolation. The editor retains the multiplier when switching the table. Results exports the submitted multiplier, potential fit error, applied partition and original native checksums. Additional independent spatial drives remain open.

The manufactured bilinear potential gives contact heat of 4.363634, 12.121206, 0 and 17.454536 W/m at +1.5, −2.5, 0 and +3 V. The 3.297 mV reference fit error and contact heat agree with the acceptance limits on the original mesh. Complete BDF2 history gives residuals below 1.99 × 10⁻¹⁰ W/m. Chromium at 825 px verified the table and multiplier in the authoring and Results workflows, then checked all four archive exports from `461c0d2571b34ca88e2cba4f79a99f4f`. The existing planar current and spatial two-terminal controls pass. [Numerical control](test_handoff.py) · [Results](design-review/p3d-graded-planar-result.png)

### Reuse of saved native wall analyses

Engineering Analysis can copy an archived no-slip wall query to another compatible output. The choices require the same authored CAD topology, component, Study and wall measure. Each target must contain the selected boundary and quantity. The copy retains the requested normalization and carries the whole saved wall history when the source analysis uses time. A single-output analysis can select a specific available target frame. Each copy evaluates the target's own native faces and source hashes. Cross-geometry wall matching remains open.

For the pin passage, the same reference speed of 6 mm/s gives area-weighted skin friction of 0.677420 and 0.569119 on 90 and 44 native faces of the original and revised meshes. Their archives are `d84c7149eaee477a9f61ad0091d1f57d` and `6ecfba75514d4e939d10eb5579f02dcb`. The conforming duct replay copies all three saved times from a 2 mm/s to a 4 mm/s inlet case. At 0.6 s the wall mean changes from 0.108499 to 0.218890 at the fixed reference speed. Runs `7ce87c24a56942bba2d81834baf6301b` and `927c618dac7d46388f787b50cf2d5e9a` retain both histories and their face digests. Chromium at 825 px saved and reopened each copy without a solve, verified its CSV and report, and checked the existing cell workflow. The Foundation 13 MPI control checks output enumeration and rejects a shared domain face. [Picker](design-review/p3d-wall-reuse-targets.png) · [Stationary result](design-review/p3d-wall-reuse-stationary-result.png) · [History](design-review/p3d-wall-reuse-history-result.png) · [Control](test_foam.py)

### Reuse of native cell time windows

A saved native cell mean or fluctuation can run on another compatible CFD archive covering the same physical interval. The picker resolves both endpoints to their saved indices on the target, checks the complete sequence of native fields and excludes runs without either saved endpoint. The copy retains the expression and relative section and distribution settings. Its statistics use the target's own original cells, measures and time grid.

The conforming duct exercise uses 0.2–0.6 s on two Foundation 13 meshes. Three source frames at indices 0–2 map to five target frames at indices 1–5. Independent integration of the original cell arrays gives 1.990582 and 4.008156 mm/s for the volume-weighted mean axial velocity. The shorter 0.1–0.5 s window excludes the coarse archive. Chromium verified the new indices and five original cell hashes in the saved analysis and CSV at 825 px. The source runs are `7ce87c24a56942bba2d81834baf6301b` and `d1f8d6d791b84df596e9981a362cd5b1`. Relative sections transfer to compatible CFD geometries. Each reduction itself uses one fixed native mesh and saved interval endpoints. [Controls](test_foam.py) · [Results](design-review/p3d-cell-window-reuse-result.png)

### Tabulated Young’s modulus in 3D thermoelasticity

Linear 3D thermoelastic studies can use a positive Young’s modulus table with temperature in kelvins and values in pascals. The existing material editor selects the table. Elmer reads the temperature field in the elastic material law. Preflight checks the initial and prescribed temperatures against the table, and the archive verifies the range on the original thermomechanical frames. Results also reports the range of evaluated modulus values. The qualified scope uses stationary and transient small-strain thermoelasticity. Inelastic and reduced-dimensional variants remain open.

Uniform heating of a fixed block gives stresses of −3.8, −7.2, −9.9 and −12.0 MPa from 301 to 304 K. The modulus changes from 190 to 150 GPa on the original time frames. At the stationary 303.5 K output the stress is −11.025 MPa. A separate stationary axial pull with a 300–304 K gradient and zero thermal expansion matches the integrated variable compliance within 0.028 nm across the mesh. Chromium at 825 px verified the authored table and temperature and modulus ranges, and exported the original −12 MPa stress profile. The native runs are `1365d474f06e4cc49921eddf99417385`, `de6800bb606d4837af22dda0257cf419` and `723f98973cb447f09380d7b2c89b3ba4`. [Controls](test_expansion.py) · [Transient stress](design-review/p3d-thermoelastic-modulus-transient.png) · [Gradient result](design-review/p3d-thermoelastic-modulus-gradient.png)

### Connected flat shell regions with different thicknesses

Union with interior edges retains conforming domains in a stationary planar shell. Local Shell Section overrides the default thickness on selected domains. Gmsh shares the interface nodes, and Elmer uses the native thickness of each region. Edge loads and supports use the existing exterior-selection rule. Results exports the compiled section thicknesses with the original mesh and artifact digests.

A 60 × 10 mm shell with regions of 20 and 40 mm and thicknesses of 1 and 2 mm gives 0.571429 µm longitudinal motion under a 1,000 N/m edge force. The original nodal field follows the piecewise membrane compliance and remains continuous at the shared edge. Chromium at 825 px checked both exported sections and the [signed displacement profile](design-review/p3d-segmented-shell-profile.png) from `ef625aa5fce64f41a0f7d95a49c00b54`. The polygonal single-region membrane control also passes. Layered sections remain open. The forced dynamic qualification follows below. [Numerical control](test_shell.py) · [Section export](design-review/p3d-segmented-shell-sections.png)

### Membrane and bending resultants by shell region

Results derives area-weighted membrane forces, bending moments and top and bottom face stresses independently on each connected flat region. Each recovery uses its own isotropic material and thickness and integrates its own triangular elements. The exported table includes the region area, section thickness and original source and mesh digests.

The original 60 × 10 mm stepped shell mesh gives a longitudinal membrane force of 1,000 N/m in each region with tensile face stresses of 1 and 0.5 MPa. Under a separate 10 N/m transverse edge force the mean longitudinal bending moments are 0.5000000004 and 0.2000000001 N, with top-face stresses of −3 and −0.3 MPa and opposite bottom-face stresses. The analytical section means follow moment equilibrium using the lever arm from each region centroid to the loaded edge. The membrane and bending archives are `427c526a2340415ea61e97229d262630` and `88f7a95196a646ba8e9d48cbcdfcb473`. Chromium at 825 px reopened the membrane archive and checked the displayed sections, signed CSV values and both source digests. These are stationary region averages. Local interfacial and through-thickness stress fields, laminated sections and dynamic resultants remain open. [Numerical controls](test_shell.py) · [Results](design-review/p3d-shell-regional-resultants.png)

### Unloaded modes of a flat shell with local thickness

Eigenfrequency can reuse the conforming mesh of an assembled flat shell with multiple thicknesses. The fixed-free 60 × 10 mm strip gives an axial mode at 17,039.779621 Hz against 17,039.574051 Hz from the analytical continuity of displacement and axial force across the thickness step. The archived normalized axial displacement differs from the piecewise analytical mode by at most 2.246 × 10⁻⁵. The same test covers the stationary membrane and bending states on that mesh.

Chromium at 825 px reopened mode `425b937e0bf947c09a7609e7271a453c`, checked the deformed mode and undeformed outline against the sealed frame and its field digest, and exported the two thicknesses with the original archive and mesh digests. The study is linear, isotropic, unloaded and uses one process. The forced response qualification follows below. Laminates and preloaded shell modes remain open. [Numerical controls](test_shell.py) · [Mode view](design-review/p3d-shell-segment-mode.png)

### Two independent shaped voltage programs on a planar resistive contact

Separate interpolation tables drive linear quasi-static Electric Currents with transient Heat Transfer on a planar assembly. Each table can multiply a time-independent, dimensionless potential shape. Two native predictor solutions on the original mesh determine the two potential responses. The heat flux on each side is the square of the combined voltage jump divided by the contact resistance, with its authored heat fraction. The edge fit conserves integrated power for all combinations of both programs, including their cross term. The study rejects dependent tables over its time interval and detects contact traces that cannot represent two independent smooth shapes.

The two-pad control uses 10 S/m conductivity, a 20 mm edge and a 0.0015 Ω·m² contact. A cosine component at one terminal gives 0.083690584 W/m when both table values are 1 V. The independent Laplace solution gives 0.083690545 W/m. The other frames give 22.375579, 22.040816 and 2.532670 W/m, including a sign reversal. The maximum relative trace fit error is 3.159 × 10⁻⁵ and the archived BDF2 energy residual is below 2.46 × 10⁻¹⁰ W/m. Chromium at 825 px reopened `0ba3cfe0161943f7a8fb31c8ef9770f6`, checked the editor's selected table and multiplier, and exported both programs and the original potential, predictor, profile and mesh digests at all four saved times.

The qualified case uses temperature-independent conductivity, coincident straight Cartesian edges, two temporally and spatially independent contact responses and one solver process. The 3D extension is qualified separately below. Mixed current and voltage constraints and temperature feedback remain open. [Numerical control](test_handoff.py) · [Equal-amplitude Results](design-review/p3d-independent-contact-result.png)

### Graded-electrode tutorial

The shared Manager and Workbench catalogue includes Contact heating with a graded electrode. The model opens as an editable planar assembly with independent Left Bias and Right Bias interpolation tables, a 20 mm resistive edge and two isothermal clamps. The five steps lead from the authored electrical shape to the archived two-program CSV and a parameter change on the existing mesh.

The original and half-amplitude runs `9ba6a7666f284613a7258885a255374e` and `cf10033aea084fa78292346764ee3ae2` share one mesh. At 2 s both programs evaluate to 1 V in both archives. Contact dissipation changes from 0.083690584 to 0.020922646 W/m, the expected square-law factor of four. The exact source and potential hashes were checked in the Chromium exports at 825 px. Tk Manager displayed the lesson under Coupled physics and Chromium reopened all five steps and both variants. [Native control](test_engineering_tutorials.py) · [Manager](design-review/p3d-graded-contact-pad-gallery.png) · [Guide](design-review/p3d-graded-contact-pad-guide.png) · [Compared result](design-review/p3d-graded-contact-pad-lesson-result.png)

### Stop and Retry on a real local MPI solver

The transient Foundation 13 duct ran with two MPI ranks. The qualification made the actual solver tree unresponsive after both ranks started and closed the Workbench before requesting Stop. Manager observed the expired Stop deadline, then forced termination of the confirmed attempt. Both ranks, the launcher and worker drained. The terminated attempt retained no result or sealed artifact. The test uses a shortened deadline for the disposable job.

An independent project built its mesh while the first project was stopped. Manager then retried the same input revision and OpenFOAM profile. The repeated two-rank calculation passed checkMesh and retained source-pinned frames at 0.2, 0.4 and 0.6 s. The terminated attempt is `72b11e3b4fab465e94cd5d3596c13718`, the successful retry is `53c00e69f8d64bb7bda59413ee442958` and the independent mesh is `3b3804f567b149b79888de29003ac34a`. Physical Windows-to-Linux SSH, coordinated rollback and additional expensive operation lifecycles remain open. [Native replay](test_job_supervision.py)

### Offline analysis files in project reports

Project reports can include CSV and JSON downloads for evaluated saved analyses. The standalone HTML carries the same data and query used by direct Analysis export. Each file identifies its section and saved analysis version. Saved plot images, report versions and the existing HTML export remain available. Embedded files use no scripts or external connections. When an archived analysis is unavailable, its explanation appears in the section without links to missing data.

Chromium at 825 px reopened the existing coolant report with two OpenFOAM 14 meshes. After closing the Workbench server it opened the HTML offline and downloaded all four files. Both CSV and JSON files matched their original archive, mesh and native cell digests. The JSON also retained the query, quantity and cell count. The test reused sealed runs `d84c7149eaee477a9f61ad0091d1f57d` and `6ecfba75514d4e939d10eb5579f02dcb`. Raw solver archives and user-supplied documents are outside the qualified analysis attachment workflow. [Report option](design-review/p3d-report-with-data-dialog.png) · [Offline report](design-review/p3d-report-with-data-offline.png)

### Contact heat balance with tabulated heat capacity

During a transient resistive-contact solve, one or more solid materials can use a temperature table for specific heat. Results integrates the nodal enthalpy change relative to the first saved temperature and separately applies Elmer's temperature-dependent mass operator to the discrete BDF temperature derivative. The latter enters the balance. The two rates can differ at a finite step. The native Tet10 heat mass repeats Elmer's 27-point reference quadrature, while enthalpy storage uses the physical volume interpolation. Each export carries both rates and the original temperature, mesh and artifact digests.

At 3 s the planar assembly gives a native storage rate of 45.193295 W/m and an enthalpy derivative of 44.709586 W/m. Its energy balance includes prescribed heat, convection and an internal source, with residual below 1.91 × 10⁻⁹ W/m. The spatial assembly gives 0.372903210 W and 0.369002942 W, with residual below 1.60 × 10⁻¹¹ W. The controls independently integrate the analytic heat-capacity ramp and compare it with the original nodal fields and boundary reactions. The runs are `721f89467f1446b1abc36ac3e306db65` and `88acdd6cf5f54b17b4e9f78ebb330371`. Chromium exported both rates at the archived times and left the unavailable earlier rates empty. The bounded qualification covers constant density, fixed planar and Cartesian spatial contact meshes and fully saved BDF histories. It leaves latent heat and adaptive time integration open. Ambient radiation is qualified in the next control. [Elmer thermal assembly](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/HeatSolve.F90#L872) · [Numerical controls](test_handoff.py) · [Planar Results](design-review/p3d-contact-capacity-0.png) · [Spatial Results](design-review/p3d-contact-capacity-1.png)

### Graded native hexahedra for a rectangular 3D duct

Configure solver can prescribe X, Y and Z cell counts for a single axis-aligned 3D block. Y and Z have independent symmetric expansion ratios. The existing native blockMesh route uses the reviewed CAD inventory and checks the mesh before solving. Adaptive CAD tetrahedra remain available through the maximum size input. The controller checks the dimension, total count, even subdivision of each graded axis and incompatible Gmsh overrides.

The 200 × 10 × 10 mm pressure-driven square duct uses 64 × 20 × 24 cells, with Y and Z centreline-to-wall ratios of 3 and 4. Foundation 14 verified 30,720 native hexahedra, zero non-orthogonality and mesh volume 2.0 × 10⁻⁵ m³. At a measured gradient of 0.5 Pa/m, the converged mean axial velocity is 1.769976 mm/s versus 1.757213 mm/s from the square-duct separation-of-variables solution. The net signed flow is −7.07 × 10⁻²⁰ m³/s. Chromium at 825 px checked the saved solver counts and ratios, refused an odd graded Z count and exported the pressure cells from `c6f2cf60d99e45ca9c88b53acbb1f308`. The control covers a single Cartesian block, laminar flow and Foundation 14 with two ranks. Multiblock grading and fully developed spatial turbulent benchmarks remain open. [Numerical control](test_foam.py) · [Solver settings](design-review/p3d-graded-square-duct-study.png) · [Native cells](design-review/p3d-graded-square-duct-cells.png)

### Spatial Spalart–Allmaras startup and submitted grading in Results

Foundation 14 ran three 2 ms steps of smooth-wall Spalart–Allmaras flow in a 60 × 10 × 8 mm duct with four no-slip walls and 17,280 native hexahedra. The original modified and eddy viscosity arrays satisfy the damping relation using the preceding saved modified viscosity. The measure-weighted modified viscosity falls through 4.215504, 4.018307 and 3.868836 mm²/s. Native wall histories retain all four walls at all three outputs. The signed port flow closes within the qualified absolute tolerance of 2 × 10⁻⁸ m³/s. The separate planar startup regression passes on the same source.

Results retains the exact submitted block counts and expansion ratios. Chromium changed the current Z count from 20 to 22 and reopened `13f5088e97e1419d98affe7dcaa9c7fc`, which still reports 36 × 24 × 20 with both expansion ratios 18. The native 4 ms cell export matches the archived modified viscosity and source digests. This remains a fixed-mesh transient startup control with one solver process. Developed square-duct turbulence, external flow and rough walls for this closure remain open. [Numerical control](test_foam.py) · [Submitted grading](design-review/p3d-sa-spatial-submitted-grid.png) · [Intermediate native cells](design-review/p3d-sa-spatial-startup-cells.png)

### Forced response of a flat shell with local thickness

Frequency Domain and Time Dependent can reuse a flat shell mesh with conforming local sections. Shell Edge Load uses signed force per unit length and can select an independent time table for each Cartesian component. Unloaded Eigenfrequency still rejects active loads. Results retains the local thicknesses, submitted schedules and original signed response fields.

The 60 × 10 mm fixed-free strip uses 1 and 2 mm thicknesses. Under a 1,000 N/m axial edge force, the original complex response gives real tip displacements of +0.599903 µm at 4 kHz and −0.841084 µm at 21 kHz. The independent two-region wave solution matches nodal values within 0.127 nm. With the 10 µs load ramp, the tip moves 0.181844 µm. A wave reflected and transmitted at the thickness change gives a maximum nodal error of 0.021 nm before the first clamp return.

The harmonic and transient runs `c258ef5124eb465ea2f2fbd3e03d0854` and `8b7ba2b848c14cada184a5c3853ea1ac` use one sealed mesh. Chromium at 825 px verified the signed frequency response, the phase-dependent silhouette and the exact authored ramp CSV. The qualification uses linear isotropic flat shells, a serial solver and axial edge excitation. Regional resultants are qualified below. Local interface stresses, arbitrary curved edges, layers and prestress remain open. [Numerical controls](test_shell.py) · [Harmonic response](design-review/p3d-forced-segmented-shell-spectrum.png) · [Submitted ramp](design-review/p3d-forced-segmented-shell-ramp.png)

### Transient contact heat balance with ambient radiation

The resistive-contact energy report includes signed idealized surface-to-ambient radiation with scheduled emissivity and ambient temperature. These contact solves start with Elmer's Newton radiation linearization. The report recovers the native boundary mass and load at the original quadrature points. Radiation shared with prescribed-temperature nodes contributes to the correction to the bulk temperature reaction. Workbench and CSV show radiation as its own term alongside the electrical sources, prescribed flux and storage.

At 3 s the planar case emits 0.2289433 W/m. At 4 s it absorbs 0.3496703 W/m. It combines the radiative boundary with tabulated heat capacity, a scheduled flux and a volume source. The energy residual stays below 2.01 × 10⁻⁹ W/m. The 3D model emits 1.833409 mW, then absorbs 2.795873 mW, with residual below 2.08 × 10⁻¹² W. The original runs are `9a2c75c874a94eb79d0f906b726da6d6` and `e9529b86f0d844e48b25d53eaaabfe5f`. Chromium at 825 px checked both reversals, all archived temperature digests and the shared-boundary term in each export. The prescribed-flux and convection regression also passes. Coupled surface-to-surface exchange and histories with unarchived integration steps remain open. [Elmer ambient exchange](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/HeatSolve.F90#L1477) · [Numerical controls](test_handoff.py) · [Planar Results](design-review/p3d-contact-radiation-0.png) · [Spatial Results](design-review/p3d-contact-radiation-1.png)

### Regional shell forces and stresses by frequency and time

Results recovers signed, area-weighted membrane force, bending moment and top and bottom stress separately within each flat shell region. It integrates the archived displacement and director gradients through their linear edge traces. Internal element edge contributions cancel within the region. The recovery uses the region's own isotropic section and preserves both components of each complex phasor. The selected-frame CSV and history CSV carry the actual frequency or time, domain, thickness and original displacement, director, mesh and artifact digests.

The 4 kHz stepped shell gives mean axial forces of 1,065.354 and 1,034.307 N/m. At 21 kHz they become −2,329.302 and −614.488 N/m. At the 10 µs ramp output they reach +38.999 and +597.458 N/m. Independent piecewise axial-wave solutions verify both regions on one mesh. In the rectangular pressure control, mean bending moments at 5, 9 and 18 Hz are +7.488190, +16.269960 and −4.532757 N. The greatest difference from the independently forced beam-strip reference is 0.004246 N. The eight transient bending outputs differ from the separate modal solution by at most 0.017845 N.

Four native controls passed, including the existing stationary and unloaded modal regression. Chromium at 825 px reopened `a37ae0dde91d4cdcbbfb73f0d286e332` and `f3a25af9b4464d3c860334855a3d6d64`. It checked signed real and imaginary components, per-frame and complete-history exports and exact field hashes. The pressure controls retain `070ab74f8cc34167a669a47f7c05f63b` and `13b378c4e3b14c2ab9d0d73bc2e03b60`. Qualification covers fixed linear flat single-layer shells with linear triangular or mapped quadrilateral elements. Curved-section recovery, local interface stress, laminates and prestress remain open. [Numerical controls](test_shell.py) · [Frequency Results](design-review/p3d-dynamic-shell-sections-frequency.png) · [Time Results](design-review/p3d-dynamic-shell-sections-time.png)

### Two independent shaped voltage programs on a 3D resistive contact

The two terminal schedules can drive distinct spatial potential shapes on coincident Cartesian faces. Two native electrical predictors provide the original voltage jumps on the separately meshed P2 faces. Integrating their products across the common face refinement preserves the contact's square-law power for every combination of the table values. Each thermal side receives the authored fraction of a nonnegative reconstructed flux. Results and CSV keep both samples, the fitted trace error, contact area and the original artifact, mesh, potential and precursor digests.

The 20 × 20 mm contact uses separate cosine components along the two face coordinates. At equal 1 V samples, the remaining spatial variation gives 2.272350 mW against 2.276383 mW from the independent Laplace solution. The relative power error decreases from 0.367% on the initial mesh to 0.177% on the 31,419-node mesh. Across all four outputs the peak nodal voltage error is 2.931 mV, the peak away from the contact is 0.869 mV and the largest nodal RMS is 0.198 mV. The relative native trace fit error is 0.461%. The BDF2 heat balance closes within 4.04 × 10⁻¹² W with the heat system configured at relative tolerance 10⁻¹⁴. The 2D independent schedules and existing spatial uniform two-terminal controls also passed.

Chromium at 825 px checked both authored spatial multipliers, all four native samples and each CSV's original digests for run `351dd92ceed443208a5e4deab2ceb23d`. The coarse comparison is retained as `a3b14d8e43d8484186509c72491852b5`. Qualification covers two temporally and spatially independent drives, rectangular matching Cartesian regions, linear electric conductivity and one solver process. The mixed current and voltage extension is qualified below. General contact shapes and temperature feedback remain open. [Numerical controls](test_handoff.py) · [Spatial contact Results](design-review/p3d-independent-spatial-contact-result.png)

### Separate Graphics window

View → Open graphics in new window moves the current graphics surface to a same-origin Workbench page. The existing canvas and render worker move with it. The main Workbench retains the project, archive selection and current revision. The graphics window can change frames and camera, and the parent Properties can select a frame while graphics are separate. Returning from either window or closing the graphics window puts the same surface back in its pane. A blocked popup leaves the inline view available with a status message.

The local Workbench serves the static graphics page through its existing origin checks and content policy. It carries no project credentials. Chromium at a compact 825 px parent view opened the original shell run `a37ae0dde91d4cdcbbfb73f0d286e332` at 4 kHz, detached it, and selected the 21 kHz frame from Properties. The renderer received the exact original artifact and field hashes. Camera input changed the detached image without replacing the canvas. The same canvas survived explicit return, manual window close and a simulated refusal. The existing scene and result-view suites also passed. Real hardware, Windows multi-monitor placement and independent detached editors remain open. [Graphics interaction](design-review/p3d-detached-graphics-result.png) · [Scene controls](../../web/src/scene.test.mjs) · [Saved view controls](../../web/src/resultView.test.mjs)

### Independently scheduled current and voltage on a resistive joint

A shaped terminal voltage and a uniform inward current density can use separate time tables on a Cartesian resistive assembly. A voltage condition fixes the electrical reference. The native predictor basis normalizes each drive by its own peak in SI units. The boundary heat source uses both normalized amplitudes and conserves the trace-product power on each side. Results and CSV retain the signed current in A/m², the voltage in V, the original profile and the sampled schedules.

At the 3 s output the voltage is zero and the inward current density is −1,250 A/m². The planar contact releases 46.875 W/m and the spatial contact 0.375 W. With a 1 V table sample and zero prescribed current the shaped electrode produces 1.311134 mW against 1.311763 mW in the independent constant-plus-cosine solution. Its applied local jump at both faces is within 0.088% of the analytical peak. The BDF2 balance closes within 4.61 × 10⁻¹⁰ W/m and 6.99 × 10⁻¹² W respectively. Two exploratory 3D setups exceeded the native trace fit bound. The qualified compact pads pass the unchanged 2% native trace guard. The original spatial archive was checked directly against the local analytical jump on 1,681 points per face.

Chromium at 825 px reopened `1192151a16534cc2a43f41d056c019eb` and `657828e5cda74f7baa313ad491789a08` and checked the exact source digests and both SI values in all four exported frames. The graded electrode lesson now replaces its return potential with a current table and recomputes on the original mesh. Run `20ce156585924ad7a683f0e06280a040` verifies 46.875 W/m. The setting covers linear conductors, one shaped voltage program and one uniform current density on matched Cartesian contacts. More general electrical networks, temperature feedback and arbitrary face geometry remain open. [Numerical controls](test_handoff.py) · [Lesson control](test_engineering_tutorials.py) · [Planar Results](design-review/p3d-mixed-contact-2d.png) · [Spatial Results](design-review/p3d-mixed-contact-3d.png)

### Contact power history and frame-specific electrical averages

Contact Joule heat plots the original total contact power at each saved time. Choosing a chart sample selects the corresponding archived field and contact values. The history CSV retains each pair, power partition, original field and fit digests and the voltage or current inputs in their submitted units. The existing frame CSV remains available.

The electrical-contact panel had reused the first-frame voltage and current averages at later times. New runs derive each average from its own native potential field. The electrical CSV records its actual potential checksum and time. Older archives expose the original first-frame averages at that frame and still show the available contact-power history. Stationary electrical resistance results retain their original physical measures.

The planar replay `696fd1d222894346aebd3d5abcb6cc25` reports +25 A/m at 3 s and −10 A/m at 4 s across the source-to-destination interface. Its contact power is 46.875 and 7.512349 W/m at those times. The stationary control `test_paired_electrical_contact_resistance[2D]` also passed. Chromium at 825 px checked each current and potential hash, keyboard sample selection and all four exact history rows in the new planar archive and the earlier spatial archive `657828e5cda74f7baa313ad491789a08`. [Native controls](test_handoff.py) · [Contact history](design-review/p3d-contact-power-history.png)

### Developed wall friction on the archived native faces

Engineering Analysis accepts an inclusive X, Y or Z range for native OpenFOAM wall faces. It weights the full original faces whose centres fall in that range. The retained native IDs, physical areas, tractions and checksums are unchanged. On a structured 3D block each quadrilateral is drawn as two triangles with a single face identity. The same selection applies to every saved transient output. The earlier 3D startup archive `13f5088e97e1419d98affe7dcaa9c7fc` selects 220 faces from 25 to 44 mm with mean y⁺ of 3.286730, 2.693723 and 2.306130. Chromium exported the bounds, all three original field hashes and the weighted values. The laminar graded duct archive additionally checks inclusive bounds, original face IDs, the empty-range diagnostic and the two display triangles per face. [Native control](test_foam.py#test_foundation_spatial_graded_block_duct)

The Foundation 14 k–ε control uses two MPI ranks, a 10 × 10 mm square duct and a bulk Reynolds number of 40,000. The native mass imbalance is below 2.3 × 10⁻¹⁴ m³/s on both meshes. From 0.68 to 0.93 m the 64,000-cell run gives a Darcy friction factor of 0.019786 from the pressure gradient and 0.019784 from measured wall traction. Their difference is 0.012%. The 46,656-cell comparison gives 0.019831 from the wall. Changing the wall spacing removes the sub-30 y⁺ region within the comparison window. All four refined walls lie between 38.18 and 51.46. The two downstream sections change by 0.023% in velocity profile L² norm. Both mean-friction estimates are within 12% of the published Darcy value 0.02228, calculated as four times the reported skin-friction coefficient. The linear eddy-viscosity model leaves the corner secondary motion unresolved. The runs are `c496832ce6de449abc48fb8d68a189df` and `f26dde9a63734a26ab7b5a3b2960b936`. [Square duct DNS at Re 40,000](https://arxiv.org/pdf/1803.07699#page=2)

The editable Turbulent loss in a square duct lesson uses the refined settings and includes native cell pressure and speed, the centreline pressure trace and the matching wall range. Its centreline pressure falls by 3.957571 kPa across 0.25 m. Chromium verified all five guide steps, the archived profile, the empty-range message, 800 selected original faces and repeatable JSON and CSV export after reopening the saved analysis. Linux Tk showed the lesson in the Fluid flow catalogue. The archive index entry is `square-duct-rans`. [Workbench wall analysis](design-review/p3d-square-rans-wall-range.png)

### Axisymmetric k–ε qualification remains open

The disposable 26.2.1 annular trial converged with under-relaxation reduced from 0.75 to 0.35. Prescribing the inlet in Cartesian components removed the diagonal corner velocity and brought the developing mean flow within 0.1% of the 2 m/s inlet in the short case. The 1.6 m extension on the same radial resolution remained steady from 0.8 to 1.5 m. Its two velocity profiles differ by 0.044% in L² norm, and native normalized coupling changes reach 9.73 × 10⁻⁶ and 1.23 × 10⁻⁷. The developed pressure gradient still gives Darcy friction 0.09928, compared with about 0.02238 for a smooth duct at the same hydraulic Reynolds number. The Workbench admission remains limited to the qualified meridional laminar and Stokes routes. Wall traction and coordinate normalization require further native investigation.

### Stationary bulk conductivity feedback at resistive contacts

A stationary serial Joule Heating assembly can use tabulated bulk electrical conductivity against local temperature with a fixed areal electrical resistance at the joint. A coupled Elmer solve provides the potential jump for the next heat distribution. The outer iteration reuses the native temperature and potential state and solves both interfaces again. The original mesh and contact pair stay in place. Results checks the final potential and the potential that generated the applied contact flux against the trace, and reports the outer solves, final change and tolerance in CSV. The heat solver now retains the native reactions for electrically resistive but thermally continuous joints. Constant-radius cylindrical contact quadrature uses a vector of full-revolution weights on the paired edge.

The independently integrated half-slab control at 1.15 V uses 300 K cooling clamps and a linear conductivity table. The 2D and 3D joint powers are 10.4536976 W/m and 0.104537011 W against 10.4536976 W/m and 0.104536976 W. The annular half-length uses the logarithmic radial coordinate. This contact releases 1.4981126 W over the cylinder and has a total outward heat of 4.9897065 W. The heat residuals are 8.59 × 10⁻⁹ W/m, 1.29 × 10⁻¹¹ W and 5.71 × 10⁻⁵ W for the planar, spatial and revolved tests. Each solve took nine outer iterations. The earlier linear planar and radial resistive controls still pass.

Chromium reopened projects `stationary-contact-feedback-planar`, `stationary-contact-feedback-spatial` and `stationary-contact-feedback-revolved`, with runs `9872c3c73ffe4577a0c9c84696910ee1`, `18efecddeadc49f0a64c27fc9d0a6d69` and `1c79b6cf6574412ba1c0b78eac5094e9`. It verified each balance export and both native potential digests. Transient two-way resistance heating, a temperature law for the areal interface resistance itself and more general contact shapes remain open. [Numerical qualification](test_handoff.py#test_stationary_contact_conductivity_feedback) · [Results](design-review/p3d-spatial-joule-contact-feedback.png)

### Linear buckling of a flat shell

Study offers linear buckling for a flat isotropic mid-surface. An in-plane Shell Edge Load can share its edge with the transverse simple support. The packaged FacetShellSolve obtains the membrane stress from the applied load and uses it in the stability eigenproblem. Studio reports the signed multiplier of the authored load and retains the original Elmer eigenvalues. The native solver stores modes with negative raw eigenvalues on its imaginary axis. The sealed VTU retains both components and Studio selects the actual mode by its native sign. The director change is the cross product of the original rotation with the surface normal. [FacetShellSolve](https://raw.githubusercontent.com/ElmerCSC/elmerfem/release-26.2.1/fem/src/modules/FacetShellSolve.F90) · [Native eigenvector convention](https://raw.githubusercontent.com/ElmerCSC/elmerfem/release-26.2.1/fem/src/EigenSolve.F90)

The 120 mm square with 1.2 mm thickness and simple supports uses a 1,000 N/m reference edge load. The four factors are 30.370966, 47.498051, 84.685787 and 121.519154. Their largest deviation from the analytical thin-plate spectrum is 0.392%. All four original transverse shapes have absolute correlation above 0.9999 with their corresponding sine modes. Reversing the same load on the exact mesh reverses the sign of the four factors. The existing pressure and unloaded mode control still passes. [Numerical qualification](test_shell.py#test_simply_supported_shell_linear_buckling)

Chromium at 825 px reopened the signed compression `d66c3dcf16514a89b0978c6c7147934a` and tension `c9cbf5b6b028492faa68aac31b68f077` results. It checked the exact load factor, native field names, reference outline and archived deformation source. The archive index entry is `simply-supported-shell-buckling`. The current route is flat, serial and linear. Curved and laminated buckling and prestressed shell eigenfrequencies remain open. [Workbench](design-review/p3d-facet-shell-buckling-results.png)

### Transient pressure waves in Cartesian ducts

A Cartesian Pressure Acoustics study advances the real pressure with the bundled Elmer WaveSolver and Bossak time integration. An authored interpolation table can supply pressure or inward normal acceleration. Hard boundaries apply zero normal pressure gradient, a pressure-release boundary applies zero pressure and plane wave radiation applies a first-order absorbing condition. Results show signed pressure in Pa, submitted excitation and a physical probe history linked to each native time frame. A nonzero Helmholtz sound damping coefficient or a frequency-only boundary produces a linked setup diagnostic. [Elmer source](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/WaveSolver.F90)

The 160 mm duct uses 16 outputs 0.08 ms apart and ten internal steps per output. The 2D pressure drive and 3D acceleration drive have 519 and 3,546 mesh nodes. The maximum discrepancies against the retarded boundary table and its analytical time integral are 0.025139 Pa and 0.025033 Pa for a 5 Pa pulse. The largest residuals after passage are 0.000363 Pa and 0.000507 Pa. Replacing the matched outlet with zero pressure on the same 2D mesh gives a signed reflection with a 0.054778 Pa maximum error against the analytical image waves. The axisymmetric harmonic impedance and power control also passed.

The archived runs are `3c23038184c14b54b2eb2f34d50b947c` and `b6653c00871b43cb91f8e3bdca357561` under `transient-acoustic-duct-planar`, and `5bddf367642144278fdd50d83c42ae1c` under `transient-acoustic-duct-spatial`. The present work qualifies initially quiescent lossless Cartesian propagation and axial plane wave absorption in a straight duct. Transient axisymmetric weighting, frequency-dependent terminations, exterior radiation, source volumes and acoustic–structure coupling remain open.

The conforming two-fluid control `76bc4c66aa8b4ab6b2b58025f14819bf` in `transient-acoustic-duct-layered` uses sound speeds 343.2 and 260 m/s. The pressure reflection coefficient is 0.203225 and the transmission coefficient is 1.203225. The original nodal histories agree with independently summed incident, reflected and transmitted pulses to 0.021272 Pa before the joint and 0.035446 Pa after it.

Chromium reopened the planar and spatial archives at 825 px. It matched the signed native field at 0.64 ms with the scene checksum, exported all 32 excitation samples with the submitted schedule digest and matched each of the 16 probe values and its field hash in JSON and CSV. [Native field](design-review/p3d-acoustic-pressure-pulse.png) · [Probe history](design-review/p3d-acoustic-pressure-history.png)

The editable Pressure pulse and reflection in an acoustic duct tutorial uses the same planar mesh for a matched outlet and a pressure-release outlet. At the midpoint the captured incident peak is 4.893764 Pa. The reflected trough is −4.778033 Pa with the pressure-release outlet. The midpoint trace with the matched outlet has returned to within 0.000055 Pa of zero at the final saved time. The probe agrees with the retarded planar reference to 0.00831 Pa and 0.02926 Pa in the two cases. Chromium checked all five steps and the 16 exported points against the two original archives `ba73c3f291fa4867a6ea2a12c805a6d9` and `b9e042ceb8474402a173e0e470fdc7c7` in `duct-pulse`. [Reflected pulse](design-review/p3d-duct-pulse-tutorial-echo.png)


### Source-temperature dependence of planar joint resistance

Stationary serial Joule Heating accepts a positive interpolation table in the identity pair’s areal electrical resistance. The bundled mortar solver evaluates the law at the local temperature of the source edge. The contact heat profile integrates the two original potential traces divided by the local resistance. The outer iteration solves both fields and checks the maximum change of both temperature and potential. Each result retains the source temperature range, the resistance range, the integrated current and the two native temperature digests used for the converged heat transfer.

The self-heated symmetric joint at 1.15 V has source contact temperature 310.233360 K, resistance 0.0002267502 Ω·m² and dissipation 13.193548 W/m. Eight coupled solves reduce the maximum potential and temperature changes to 1.53 × 10⁻¹² V and 3.82 × 10⁻¹⁰ K. The independent one-dimensional solution verifies the original voltage and temperature fields and the total outward heat. The heat residual is −8.99 × 10⁻¹¹ W/m.

The transverse control prescribes 300 K and 340 K at the two lateral boundaries. Its resistance varies from 0.00015 to 0.00045 Ω·m². The recovered current is 0.100001504 A/m and the contact dissipates 0.0003000072 W/m against 0.100000 A/m and 0.000300000 W/m. The refined native fields agree with the independent profiles within 0.000118 K and 0.926 µV. Elmer’s bulk reaction omits the part of the imposed contact load applied directly at prescribed-temperature nodes. Integration of the native nodal boundary basis recovers 2.38238 × 10⁻⁶ W/m at these clamps. The combined heat residual is −5.67 × 10⁻¹¹ W/m. The test independently verifies this contribution using the two original end elements of each edge.

The archives are `c2125322ea684ee6a693fef2ec0e00dd` in `temperature-dependent-joint-resistance-uniform` and `80f991246f44401492c9895ccb0df884` in `temperature-dependent-joint-resistance-gradient`. Chromium at 825 px verified the resistance law, range, electric loss and the thermal CSV with the original field digests. The existing stationary bulk-conductivity regression passed. This route covers coincident Cartesian edges. Transient feedback, spatial and revolved joint laws and pressure-dependent resistance remain separate P3D work. [Results](design-review/p3d-contact-resistivity-temperature.png)


### Viscous attenuation in transient pressure acoustics

A Cartesian time-dependent material can supply a nonnegative viscous acoustic diffusivity in m²/s. WaveSolver adds the corresponding pressure-gradient damping term. Workbench preserves the harmonic coefficient in inverse metres as a separate input and checks the selected study against the authored coefficient. Viscous time studies support pressure-controlled, hard and pressure-release boundaries. Their Results report the submitted diffusivity by native domain.

The independent standing-wave calculation expands the forced duct response in sine modes. It gives the exact modal response for a sinusoidal pressure drive with the same initial pressure and rate. The 2D and 3D meshes with 7.5 m²/s agree with it within 0.00509 Pa over all 16 native outputs. On the same planar mesh, the final maximum falls from 4.059774 Pa for zero diffusivity to 2.968453 Pa. The two-run control reflects at a pressure-release end. The coefficient is illustrative and the route assumes a linear viscous wave equation.

The 2D runs `c40de5d515b148cfb505345ca7667e4c` and `d8a97d0d49f74fefae9d7f2da1f049d8` are archived in `viscous-acoustic-duct-2d`. The 3D run `a99dcb4432974098b3c419597ae56d37` is in `viscous-acoustic-duct-3d`. Chromium switched between the two original planar datasets, verified the pressure checksum at 1.28 ms and displayed 7.5 m²/s for the viscous case. Attenuating axisymmetric waves and absorbing or impedance terminations in the viscous formulation remain open. [Results](design-review/p3d-viscous-acoustic-archive.png)


### Authored acoustic initial pressure and rate

Initial Pressure and Rate sets two independent Cartesian expressions throughout the transient pressure component. Workbench records the submitted expressions and exposes the native time derivative of pressure in Pa/s. Existing models without an explicit initial state still start at rest. The pressure rate measures the scalar time derivative of pressure.

The 160 mm fluid section has two pressure-release ends. The initial pressure is 2 Pa × sin(πx/L) and the initial pressure rate is −5,000 Pa/s × sin(πx/L). An independent standing-mode solution gives the time history after release with no boundary drive. At 4 µs internal steps the native 2D and 3D pressures are within 0.027387 Pa. The pressure rates agree within 184.673 and 190.363 Pa/s over all 16 saved frames. The archives are `9e07ac841a8e432b8e1943400f23355c` in `acoustic-initial-state-2d` and `05c56e56040249a3a2084a5a9f668d44` in `acoustic-initial-state-3d`. Chromium at 825 px verified the two submitted expressions, the rate scene at 0.32 ms and the archived point history. The initial state requires a Cartesian Time Dependent study. [Results](design-review/p3d-acoustic-native-pressure-rate.png)

### Unforced acoustic cavity modes

Cartesian Pressure Acoustics uses the bundled WaveSolver to extract undamped pressure eigenmodes with hard or pressure-release boundaries. Results shows signed native pressure shapes in arbitrary units with physical eigenfrequencies in Hz. For an entirely hard cavity the solver uses a small negative default shift and retains its constant-pressure eigenvector. Studio recognizes the uniform shape and publishes 0 Hz while preserving the original root of 8.994059 × 10⁻⁷ s⁻² in the archive.

The 160 mm planar and spatial cavities with one hard and one pressure-release end agree with the four analytical quarter-wave frequencies to 0.0055%. On the original planar mesh, switching to two hard ends gives 0, 1072.500040, 2145.002442 and 3217.516653 Hz. The signed native pressure shapes agree with the corresponding cosine functions up to arbitrary scale and sign, with absolute correlation above 0.9999. The planar runs are `85da205309ef4c10a76c328440d49001` and `012dc200214e42be827e51993172c7fb`. The spatial run is `f85c208ea32a4195a135d1ac5f607633`. Chromium at 825 px selected the uniform and oscillatory modes and checked the native scene and exported field metadata. The scope is serial lossless Cartesian cavities with hard and pressure-release walls. [Numerical qualification](test_acoustics.py#test_acoustic_cavity_modes_include_the_closed_uniform_mode) · [Uniform mode](design-review/p3d-acoustic-uniform-mode.png) · [Pressure mode](design-review/p3d-acoustic-pressure-mode.png)

### Axial buckling of a cylindrical shell

Workbench supports linear stability of the built-in quarter-cylinder under an axial edge force. The two straight sides use shell symmetry. The two end diaphragms restrain transverse displacement and one fixes axial translation. The force acts on the other diaphragm. FacetShellSolve retains the native rotation and displacement. The radial plot projects the signed displacement onto the original surface normals. The director change uses the same normals.

The 250 mm radius, 600 mm length and 2.5 mm wall control uses a 100 kN/m reference load. Under refinement from 15 to 10 mm nominal edge spacing, the first factor changes from 10.737943 to 10.584920. The ideal thin-cylinder value is 10.591482, which differs from the refined result by 0.062%. The four refined factors reverse sign on the same mesh under the opposite load. Each signed radial field vanishes on both diaphragms. The run IDs are `5570c3901d6945299ef300eee10d01ba`, `1a04870c8c014c0382cad317705ac159` and `49015a038a5e43b48041ce56e55ce105` in `cylindrical-shell-buckling`. Qualification covers linear stability of the perfect isotropic quarter-cylinder. General curved supports, imperfection sensitivity, laminated stability and prestressed frequencies remain open. [Thin-cylinder reference](https://ntrs.nasa.gov/api/citations/20205011530/downloads/20205011530%20Rev%202FINALa%201-2023.pdf?attachment=true#page=41) · [Two-mesh control](test_shell.py#test_quarter_cylinder_axial_buckling)

Chromium at 825 px reopened both signed results, matched the radial scene and metadata CSV to the archived native field, and displayed the reference outline with symmetric color limits. The flat shell stability and quarter-cylinder breathing regressions passed. [Workbench](design-review/p3d-cylindrical-shell-buckling.png)

### Transient acoustic volume injection

Transient Monopole Source sets the signed time derivative of volume injection per unit fluid volume on selected Cartesian domains. WaveSolver uses the local density when converting it to its native Sound Source. Domains without an assignment receive explicit zero forcing because a missing body-force entry can leave the preceding domain's source value active. The submitted constant or table is archived with its domain scope and checksum.

The 160 mm planar hard-wall cavity drives one of two conforming fluid domains. An independent cosine expansion of the retarded response agrees within 0.003041 Pa over 16 outputs. At 1.28 ms the native field ranges from 0.311380 to 2.411461 Pa. A spatial rigid cavity under constant volume excitation agrees with the uniform pressure solution within 0.000819 Pa at 0.78125 µs internal steps and retains spatial uniformity throughout. The archived runs are `8e38ae04b0174f919191670b23a5b550` and `31694626ef9a4007b4855f57d7e2d0b1` in `acoustic-volume-injection-2d` and `acoustic-volume-injection-3d`. Chromium verified a sealed pressure sample in each archive, all seven signed input knots in the planar CSV and both endpoints of the constant spatial input. The current scope is Cartesian pressure waves with piecewise spatially uniform source regions. [WaveSolver](https://github.com/ElmerCSC/elmerfem/blob/release-26.2.1/fem/src/modules/WaveSolver.F90) · [Numerical control](test_acoustics.py#test_transient_monopole_volume_source) · [Workbench](design-review/p3d-acoustic-volume-excitation.png)

### Temperature-dependent resistance over a full revolution

A stationary meridional Joule Heating assembly uses the source-side temperature to evaluate the resistance of coincident cylindrical or annular contacts. The reconstructed loss, current and weighted mean resistance integrate the original traces with the full-revolution measure. Stationary coordinate-dependent electric potentials support the manufactured gradient control. When the contact meets a prescribed-temperature edge, the native nodal load going directly into the temperature clamp is included in the heat balance and exported in W.

The coaxial control at 1.15 V gives 4.053089 A, contact temperature 310.763675 K and joint loss 2.010808 W. Eight coupled solves reach the certified tolerance. The outward heat is 4.661052 W with a residual of −4.94 × 10⁻⁵ W. The closed-form logarithmic radial solution checks the native potential and temperature. The transverse annular control imposes 300–340 K across the radius. The resistance ranges from 0.00015 to 0.00045 Ω·m² and the current and loss are 0.040841077 A and 0.000110720607 W. Independent integration of the original end basis functions verifies 5.414463 × 10⁻⁷ W of directly prescribed-node heat. The heat residual is −4.70 × 10⁻¹⁰ W.

The archives are `0df78d74b3544c7fad1b4785d30757b7` in `revolved-joint-resistance-uniform` and `4d6c4ede422e46c79462191b1513a90a` in `revolved-joint-resistance-gradient`. Chromium at 825 px verified the resistance law, native field digests, full-revolution current and heat CSV. The planar gradient regression passed. General spatial resistance laws, contact pressure dependence and transient feedback remain open. [Numerical controls](test_handoff.py#test_revolved_joint_resistance_temperature_law) · [Workbench](design-review/p3d-revolved-contact-resistivity.png)

### Editable lesson on ring contact feedback

Self-heating of a concentric electrical joint authors the two 10 mm-high meridians, their cylindrical identity pair, two isothermal radial terminals and the source-side resistance table. The five steps compare the coupled temperature law against a constant 300 K resistance on the same mesh. With the law the joint carries 4.053089 A and releases 2.010808 W. With constant resistance the values are 4.773628 A and 1.813374 W. The two original result archives `3d4a199936f044ff97a3b011d3257dad` and `ef90d2a1f4ca4d27860922663bd7e7e6` retain the shared mesh and show why current and local joint loss can move in opposite directions.

Linux Tk displayed the lesson in the Coupled physics gallery. Chromium at 825 px verified all five guide steps, switched between both archived datasets and compared the exported contact power and potential hash. [Editable recipe](../../tools/tutorial_models.py) · [Tutorial control](test_engineering_tutorials.py#test_ring_contact_feedback_tutorial) · [Workbench](design-review/p3d-ring-contact-tutorial-results.png)

### Temperature-dependent resistance on spatial joint faces

A stationary spatial assembly can use a source-side temperature table on coincident rectangular faces. The contact reconstruction integrates the original quadratic potential and temperature traces on overlaps of the two triangular meshes. The solver applies a continuous face flux fitted from the source temperature and the signed voltage jump. Its integral is conserved separately on each face. Preflight and Results retain the law, original digests, and the measured departure of the applied shape from the native flux density. The directly prescribed-node contribution uses the native face quadrature.

Under the transverse 300–340 K gradient, the resistance range is 0.00015–0.00021 Ω·m². The refined spatial model gives 0.000800370937 A and 1.153050184 × 10⁻⁶ W at the joint. The maximum fit error relative to peak flux is 0.663%. The temperature and original voltage agree with the independently imposed profiles to within 0.0003 K and 5 µV. The voltage bound required refinement to the 0.9 mm nominal size. Independently integrating the native clamped basis against the analytical heat flux verifies the direct heat of 2.675661 × 10⁻⁸ W. The heat residual is −8.41 × 10⁻¹³ W.

Run `69ad1441ccf44aa8bd85c2407e594db3` is in `spatial-joint-resistance-gradient`. Chromium at 825 px verified the native potential and temperature digests and the electrical and thermal exports. Re-evaluating the existing 3D conductivity-feedback archive kept its 0.104537011 W contact loss and 1.29 × 10⁻¹¹ W balance residual. Spatial qualification covers coincident Cartesian rectangles and smooth native traces. General contact surfaces, pressure-dependent resistance and transient feedback remain open. [Numerical control](test_handoff.py#test_spatial_joint_resistance_temperature_gradient) · [Workbench](design-review/p3d-spatial-contact-resistivity.png)

### Transient electrothermal contact feedback

A planar Joule Heating study now solves electric current first at each coupled time step. HeatSolve derives the paired interfacial load from the native normal volume current and evaluates the authored resistance against the evolving contact temperature. A temperature-dependent joint law requires continuous contact temperature in this route. The saved result independently checks the applied heat on each side against the voltage jump and local resistance. The report retains the original current, potential and temperature digests at every output and the existing discrete heat-balance calculation uses the applied joint power.

The 20 mm slab at 1.15 V gives 28.569677 A/m and 12.449447 W/m at 0.25 s. At 16 s the current falls to 26.596633 A/m and the joint loss rises to 12.901606 W/m. An independently stepped finite-volume half-slab gives a maximum temperature discrepancy of 0.04119 K over 64 outputs and 0.001086 K from 2 s onward. All 62 available BDF2 balances close within 4.57 × 10⁻⁷ W/m. The earlier prescribed mixed current and voltage regression still passes. The fixed-voltage control qualifies a coincident planar pair. Revolved and 3D transient feedback, a simultaneous thermal jump with a temperature-dependent electrical law, and general geometries remain open.

Archive `86f5bd544b694bde91aebe2797575c2b` is in `transient-joint-feedback`. Chromium at 825 px verified all 64 rows of contact power and the three native checksums. [Numerical control](test_handoff.py#test_transient_joint_resistance_with_native_current) · [Workbench](design-review/p3d-transient-contact-power.png)

### Radial pressure waves in an annular meridian

Time Dependent Pressure Acoustics accepts a meridional fluid with positive inner radius. WaveSolver uses the radius-weighted weak form through its inverse-density coefficient. The material editor and acoustic source conversion retain the physical density. X is radius and Y is axial. The preflight identifies the axis-touching domain and links Plane Wave Radiation on a radial wall to its boundary assignment. Axis-touching transient fluid and circumferential waves remain open.

The manufactured radial solution (p=r^2(10+5000t)) drives the inner and outer walls at 20 and 180 mm with two exact linear tables. A separate signed volume injection cancels the radial Laplacian, and the initial pressure rate is prescribed throughout the fluid. With 16 outputs at 80 µs and internal steps of 4 µs, pressure and pressure-rate errors on the 4 mm mesh are 1.235 × 10⁻⁷ Pa and 0.00778 Pa/s. On the 2.5 mm mesh they fall to 2.755 × 10⁻⁸ Pa and 0.00144 Pa/s. The pressure and rate results use the original native arrays and the meridional coordinate descriptor. The two archives are `cb566ba8b55c4d69af3bf43e59107902` and `e71b871f1c544beb95b5d9c2b1c3eda2` in `annular-acoustic-wave`. Chromium at 825 px verified all three exact input tables, selected frame eight and matched the native pressure-rate digest. [Manufactured control](test_acoustics.py#test_annular_transient_acoustic_radial_wave) · [Workbench](design-review/p3d-annular-wave-pressure-rate.png)

### Radial eigenmodes in an annular cavity

The same meridional WaveSolver formulation extracts unloaded lossless modes with hard or pressure-release walls. Both controls use one quadratic mesh of the 20–180 mm annulus. The independent cell-centred radial eigenproblem integrates the radius-weighted cell masses and face conductances. For a hard bore and pressure-release outer wall, the first four native frequencies are 745.907959, 1750.734034, 2786.320821 and 3836.199714 Hz. The largest relative discrepancy is 0.00163%. Closing the outer wall retains the uniform zero-frequency pressure mode and the next three radial frequencies agree within 0.00116%. Every signed shape has absolute correlation above 0.9999 with the independent radial eigenvector.

Runs `5f03fc1a5c3849cdb18d9bbab7ffb641` and `098d49deea2e43f697f972d00c6945b6` are in `annular-acoustic-modes`. Chromium at 825 px selected the fundamental mode and the uniform closed-cavity mode, verified the scene frequencies and original field hashes, and exported matching result metadata. The scope is serial, positive-radius, zero-azimuthal-order modes. [Numerical control](test_acoustics.py#test_annular_acoustic_cavity_modes) · [Workbench](design-review/p3d-annular-acoustic-pressure-mode.png)

### Resistive terminations for transient pressure waves

A time-dependent impedance uses a constant positive specific resistance and zero reactance. WaveSolver adds the correction to its implicit plane-wave damping through the native pressure rate. The submitted resistance, adjacent fluid impedance and signed normal-incidence reflection are archived by boundary. The standard nonlinear convergence gate checks the boundary iteration. The bounded route accepts resistance from 0.5 to 2 times the local characteristic impedance. The broader impedance and reactive transient laws remain open under P7.

In the 160 mm duct, native pressure from 16 output frames matches the retarded incident/reflected solution within 0.024647 Pa at 0.5 ρc and 0.030779 Pa at 2 ρc. The recovered planar reflection coefficients are −0.332926 and +0.333211 against −1/3 and +1/3. The spatial 2 ρc run gives 0.030477 Pa maximum discrepancy and +0.333221. The planar runs `8ad496262a264202ac4f625badbeb581` and `846c9b3d6ca54f5c86f71bf58bd3bcff` share the same mesh. The spatial run is `352337398c4c41c899d1dfe6ef015999`. The harmonic impedance table regression passes. Chromium at 825 px switched between the two planar datasets, verified the submitted signed terminations and compared the original frame and exported hashes. [Numerical control](test_acoustics.py#test_transient_resistive_termination) · [Workbench](design-review/p3d-resistive-acoustic-termination.png)
