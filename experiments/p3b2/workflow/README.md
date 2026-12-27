# P3B2 engineering workflow review

Independent technical review and manual owner acceptance are pending. [Draft PR 21](https://github.com/kertser/Alpha-Numerical-Studio/pull/21) identifies the publication commit. This increment starts at `6e6eee3d476c5902b685e225bc350636fed0d75d`. Application through `bd0848eab2907b88ccb14b4fa46b1bec4ee33742` includes the final cut export and replay. See [prior recovery and full sweeps](../recovery/README.md) and [prior issue register](../recovery/register.md) for the preserved baseline. No checkpoint or release.

[Windows and Linux launch](../DEVELOPMENT.md) · [Numerical checks](qualification.md) · [Capabilities](../PARITY.md) · [Library and licenses](materials.md) · [CAD transfers](CAD_IMPORT.md) · [Connection and project replay](MANAGERS.md)

## Review on a fresh checkout

Obtain the full reviewed commit from PR 21. In the directory where a new checkout should be created, run the following in Bash or PowerShell. Use a new directory for each review. Compare the printed commit with the reviewed pin before running any code. For an existing profile, follow the side-by-side instructions in the [launch guide](../DEVELOPMENT.md).

```
git clone --single-branch --branch phase3/p3b2-scientific-modeling https://github.com/kertser/Alpha-Numerical-Studio.git Studio-P3B2-review
cd Studio-P3B2-review
git rev-parse HEAD
git status --short
```

On Linux run `./setup-workbench.sh`, or add `--server-only` for a headless server. Check Elmer as described in the guide. Run `python3 tools/development.py` for the local manager. On Windows run the following from the clean client checkout.

```powershell
npm --prefix web ci --ignore-scripts --no-audit --no-fund
if ($LASTEXITCODE) { throw 'Client dependency setup failed' }
node web/node_modules/playwright/cli.js install chromium
if ($LASTEXITCODE) { throw 'Browser setup failed' }
py -3 tools/development.py
```

## Owner scenarios and issue register

Pass denotes the stated exercise on this host. The screenshots show Chromium with software rendering or Linux Tk. Check fonts, touch targets, monitor placement and GPU behavior on the physical machines.

| Scenario | Result | Manual exercise and evidence |
|---|---|---|
| A · project lifecycle | Pass | Connect, New blank, close untouched, New blank again, add 3D component and close. Save the edited draft, rename it, use Save as, reconnect, search, move a disposable project to Trash and restore. The title opens Project actions. [Manager](projects.png) |
| B · domain and materials | Pass | In Model Wizard create a 3D component. Add a block and Build all. Create the heat settings. Pick Domains, select the block and right-click Assign material. Search Aluminum, use its fields and Apply input. Verify 238 W/(m K), 2700 kg/m³ and 70 GPa. Duplicate a template, edit, export, delete the unused draft, import and acknowledge before Apply. [Library](material-library.png) · [checks](material-checks.json) |
| C · definitions | Pass | In a new 3D component set length to 100[mm] and use it as block width. Set depth to 20[mm] and height to 10[mm]. Build all and use Physics → Physics catalogue → Use final geometry. Definitions → Variable or function → Analytical function. Insert π via ƒx, then enter warm with argument x and expression `300[K]+5[K]*x`. Apply and Plot values from 0 to 1. Endpoint 305 K. [Catalogue](functions.png) |
| D · physical features | Pass | Continue C. Add Heat Transfer in Solids, use a custom solid with k 10 W/(m K), density 1000 kg/m³ and heat capacity 800 J/(kg K). View −X and +X, pick boundaries and right-click Temperature on each. Set 310 and 290 K. Check both tree nodes and Initial Values. Use Pick boundary or Use selection to retarget a saved feature. Try editing and removing only after G. [Inspector](physics.png) |
| E · mesh | Pass | Use Mesh to set maximum 5 mm and minimum 2.5 mm. On face 6 choose Local size, cancel, repeat and apply 3 mm, then change it to 2.8 mm. Generate and inspect. Switch longest edge and minSICN. Delete Size 2 after G to see mesh reuse invalidated. [Quality](mesh.png) |
| F · study | Pass | Study → Preflight → Create stationary study. Configure solver, select Direct and apply. Right-click Study 1 → Solve. Open Solver monitor, check actual observations and final status. After the first result, start another solve and Request stop. Wait for cancelled. [Monitor](monitor.png) |
| G · results | Pass | View temperature. Choose Cut plane, YZ, then move from 50% to 25%. Expect area means 300 K and 305 K. Try XZ, contours, outline and an oblique normal. Save, restore and export. Reopen the same project and load a saved cut for that dataset. Edit and remove the second condition and local size, then reopen the original completed attempt via Results. [Cut](cut.png) · [history](history.json) |
| H · development connection | Partial | Add profile, discover and confirm the exact reviewed pin, Check, Connect, select a project, create another and reconnect. [Authenticated checks](MANAGERS.md) used isolated loopback SSH. Repeat on the owner's Windows and Linux pair. Hardware, route and account were unavailable. |
| CAD · large import | Pass within scope | [Transfer and recovery](CAD_IMPORT.md) cover cancellation, retry, authenticated 5,345,649-byte STEP import, exact download and independent copy. Default per-file ceiling 32 MiB. No assembly scalability claim. |

## Scope of the remaining requests

- **Library (§2)**. The [manifest](engineering.json) records source-specific coverage. 1,498 records include 1,087 distinct reported crystal formulas, 122 fluid identifiers, six stone specimens, 27 Studio presets and 256 optical compositions. Records across sources can overlap. 12 reviewed solids support heat, 11 support coupled use without overrides and six measured thermal templates require acknowledgment. Missing properties are left missing. The library UI supports scalar solid input, provenance, overrides and optical inspection. Tensor and temperature or pressure laws, automatic conversion of arbitrary reference records into solver materials, and synchronized personal catalogues remain open. Export private drafts before leaving.
- **Definitions (§3)**. Catalogue entries use the bounded evaluator. Ctrl+Space still completes partial identifiers and replaces literals. Analytical functions take one argument. Tables represent continuous piecewise-linear segments without extrapolation. Units check dimensions, values use SI. Function bodies can reference parameters. Function nesting in definitions, discontinuous branches, arbitrary logic, special functions, solution-dependent constitutive laws and reuse in CAD or mesh expressions remain outside this route. Prepare geometry before authoring these definitions.
- **Builder and selection (§§4–6)**. View contains alternate tree inspections, panel commands and layout history. The primary tree groups actual scientific children. Symbols convey configuration or execution only. Picking supports multi-entity input by level. Named sets require a current final build. Physics menus group applicable exterior conditions by interface. Available and All capabilities separate the admitted stationary paths from legacy and planned work. No stand-alone current solve, new multiphysics adapter, domain source editor or general migration of legacy solvers.
- **Mesh and study (§§7–8)**. Native Gmsh controls and measured quality apply to quadratic tetrahedra. The minimum requested local size wins subject to global clamps and growth. Regenerate after edits. No error estimator, adaptive FEM loop, swept or hex mesher. Stationary physics participation follows the configured interfaces. Solver controls expose supported serial settings only. No arbitrary study combinations, transient steps, parallel settings or residual estimates.
- **Results (§9)**. The current plot family is temperature on a surface or a planar cut. Area means on cuts, native volume means, nodal means and comparison remain distinct. Cuts are piecewise linear through the quadratic nodes. Contours and original outline are optional. View settings do not mutate solution data. Other field plots, a general plot-object tree, vector glyphs, arbitrary integration and probe tools remain open.
- **Interaction (§§10–11)**. Measurements, docked panels, popovers, scientific controls, desktop handoff and representative cancellation paths were exercised. Named selections and some expert tools still use native entity numbers. Some toolbar actions are panel-specific. No claim of exhaustive dialog or multi-monitor coverage. The earlier interaction latency target is still open.
- **Projects and connections (§§12–14)**. Applied edits remain durable. An untouched blank is kept in Drafts. Trash is reversible, with no automatic purge. Save as forks the model. Native interchange is limited to the bounded tutorial format. CAD histories and arbitrary archives cannot be exchanged as complete projects. SSH identity, explicit pins, running-job protection and production trust remain separate from the development shortcut.

Interaction references included [COMSOL material browsing](https://doc.comsol.com/6.0/doc/com.comsol.help.matlib/MaterialLibraryUsersGuide.pdf#page=12), [SolidWorks mesh controls](https://help.solidworks.com/2022/english/SolidWorks/cworks/idc_help_mesh_control.htm), [FreeCAD mesh regions](https://github.com/FreeCAD/FreeCAD-documentation/blob/main/wiki/FEM_MeshRegion.md), [PrePoMax](https://prepomax.fs.um.si/wp-content/uploads/2026/03/PrePoMax-v2.5.0-manual.pdf#page=26), [ParaView filters](https://docs.paraview.org/en/latest/UsersGuide/filteringData.html) and [Gmsh fields](https://gmsh.info/doc/texinfo/). Studio retains its own components and engineering services.
