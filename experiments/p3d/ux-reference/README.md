# Alpha-Numerical Studio · P3D visual brief

Open the four PNGs at full size. Editable SVGs sit alongside them. These are proposed designs with illustrative data. Implement real controls in the existing product. Preserve the approved logo, project compatibility, manual workflows and fast local rendering over SSH. Continue on the implementation branch of PR #23. Keep this branch for references.

Use the same typography, icon family, selection states and spacing across surfaces. Keep the primary action visible at 1366 × 768 and 1920 × 1080 with Windows scaling. Support keyboard navigation, focus indication and resizable panels. Use real capability and project state. No dummy commands or raw JSON in everyday workflows.

## 1 · Studio Manager

![Project launch screen](manager.png)

Start on recent projects for the active workstation. Reopen in one action. Use cached thumbnails with a lightweight fallback. On first use offer local or SSH setup, host verification, discovery and a clear next step. Show reconnect and switch options when offline. Keep solver management, updates, diagnostics and recovery accessible separately. Preserve the existing trust checks and the ability to repair a broken installation independently of the workbench.

## 2 · Material Library

![Fused silica dispersion and missing absorption](materials.png)

One searchable hierarchy for standard, optical, imported and personal materials. Group metals by family, alloy, grade and temper, polymers by family and grade. Keep distinct sources for one substance together. Index aliases. Preserve source, version, usage rights, units, conditions and validity range. Port legacy data and expand with redistributable datasets.

Show real curves with cursor readout, table and comparison. Example [Malitson 1965](https://doi.org/10.1364/JOSA.55.001205). Never invent curves from single constants. Here the study requires absorption. Determine requirements from active interfaces, domain and study. Allow incomplete draft assignments, flag missing properties and block only affected solves. Keep provenance visible without a consent checkbox. Preselect the only eligible domain, otherwise allow picking directly. Reuse current geometry and review ambiguous topology changes graphically.

## 3 · Add Physics

![Searchable physics tree and compatible selection](physics.png)

Replace the long Add menu with one searchable tree. Separate focus from checked items. Keep selections through filtering. Show requirements, applicable dimensions, study types, backend and compatible couplings. Add the selected set in one undoable action. Reconcile all legacy interfaces with the capability ledger. Only offer executable combinations. Make every model node open its editor or explain its derived state.

## 4 · Boundary conditions

![Axial traction and fixed support](boundaries.png)

Pick a face or tree item to highlight both and edit immediately. Preview changes before Apply. The far face is shown through the beam for clarity. Use an explicit visibility mode for occluded symbols. Keep symbols attached during camera motion and out of the picking path. Cache geometry locally and adjust density to screen space.

Uniform Cartesian traction of +1 MPa along X on 100 mm² gives +100 N. Distinguish it from pressure along local normals and from total force. Show sign, coordinate frame, units and legend. Use separate symbols for supports, moments, inlet velocity, heat flux, temperature, electrical ground and other conditions. Never imply a direction for a scalar constraint.

## Review

Inspect the actual four screens against these references and fix visible gaps. Use targeted checks for changed logic, one representative end-to-end workflow and existing CI. Avoid repeated full suites for styling changes. Attach real screenshots and concise remaining gaps to the implementation review. Keep the broader P3D backlog active. No merge or release.
