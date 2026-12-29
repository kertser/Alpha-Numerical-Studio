# P3B2 owner walkthrough

See the [final integration checklist](FINAL.md), [Studio Manager launch and update guide](MANAGER.md) and [P3C proposal](P3C.md). These supersede earlier launch and availability notes.

**Start with [the engineering workflow checklist](workflow/README.md)** for the current candidate, rendered examples and remaining limits. Earlier walkthroughs below describe the baseline.

[Decisions](DECISIONS.md) · [Controls](PROTOCOL.md) · [Capability register](PARITY.md) · [Rejected build evidence](REPORT.md) · [Updated results](recovery/README.md) · [Owner issues](recovery/register.md) · [Windows and Linux launch](recovery/START.md) · [Development manager](DEVELOPMENT.md)

This candidate uses the P3B1 workbench and its command service. Keep the workspaces
private. Use a different new directory for each exercise. A directory containing
project.sqlite is an existing workspace. Reopen it at its original path. The
writer lock prevents two owners. Do not relocate the database with a file copy.

## Linux workbench

Use a checkout of phase3/p3b2-scientific-modeling. See the existing
[remote prerequisites](../p3a/REMOTE.md) for graphics, SSH and Solver Manager.
On a new machine run the following once with network access. Use Node 22.18+
in the 22 line and Python 3.12. Skip setup on the prepared review checkout.

```bash
./setup-workbench.sh
command -v ElmerSolver || .venv/bin/python -I -m studio.core.solvers install elmer
```

Use the clean [pinned checkout](recovery/START.md) for this review.
After setup no model provider or internet connection is needed.

```bash
cd "$HOME/studio-review-41a2756571f1f9d0d2bcbd6b7c92bed139bb2c47"
umask 077
mkdir -p "$HOME/studio-review"
./review-studio.sh "$HOME/studio-review/heat" --cad
# Close the first project before continuing.
./review-studio.sh "$HOME/studio-review/coupled" --cad
```

Append `--software` for software graphics. The original tutorial workspace
still uses the launcher without `--cad` and retains its own sweep and checks.

## Development selector and SSH

Follow [Development connections](DEVELOPMENT.md) for new, open, independent copy,
candidate activation and rollback. Use the same verified SSH alias and keep the
existing [remote prerequisites](../p3a/REMOTE.md). The manager owns only projects it
creates under the managed root. Close the workbench before switching projects.

## Optional Model Wizard

Start in a blank project and open **Project → Model Wizard**. Choose 3D,
2D planar or 2D axisymmetric. Choose an available physics interface or coupled
route and a compatible study. **Create model settings** saves the selection
as one revision. Draw or import the geometry next. To start with geometry,
add just the component, build the geometry with F8 and return to the wizard.
The wizard picks up the current component and built geometry. Use Ctrl+Z to
restore the preceding model state.

## A · Heat conduction

1. Select **3D component**. In **Parameters** choose **Text entry**, enter
   `length = 100[mm]`, choose **Use in table**, then **Apply parameters**.
   Select Geometry 1 → Block. Enter width `length`, depth `20[mm]`, height
   `10[mm]`, retain the default origin and choose **Add feature**.
2. **Build all** (F8). Check the block in metres with one domain and six
   exterior faces. Select **Physics → Physics catalogue → Use final geometry** and add **Heat
   Transfer in Solids**. The solid interface covers all domains.
   Open **Materials → Material**, pick the domain in the viewport,
   use custom properties and **Apply input**. Use k = `10[W/(m*K)]`,
   rho = `1000[kg/m^3]` and Cp = `800[J/(kg*K)]`. Leave sigma empty.
3. Confirm the x = 0 and x = 0.10 m faces with native selection and measurements.
   Right-click **Heat Transfer in Solids** and choose **Temperature** for each face.
   Pick the face, check the target and choose **Apply input**. In the recorded construction
   these were 1 at `310[K]` and 6 at `290[K]`. Check the remaining insulation
   default. Inspect **Study** after any step for missing inputs.
4. In **Mesh** select **Free tetrahedra · quadratic**. Set maximum `5[mm]`,
   minimum `2.5[mm]`, retain curvature 0.2. **Mesh → Generate mesh** and **Mesh → View mesh**.
   Inspect the mesh, expand **Lowest minSICN** and select a cell to view its
   four-corner hull. Choose **Inspect mesh** to return. The download is the
   native quadratic NPZ.
5. Select **Study → Create stationary study**, then **Study → Preflight** and **Solve** (F9). Read execution
   status and convergence separately. Open **View temperature** and check
   extrema of 290 and 310 K and a 300 K volume mean. Expand **Native solver
   input** and **Full precision and provenance**. Download the solved ESM.
   Repeat with maximum/minimum 10/5 and 2.5/1.25 mm, regenerating each time.
   The independent verifier below computes heat flow and energy balance.
6. After the reference run, try **Definitions → Variable or function**. Save an analytic
   function `ramp` with `290[K]+20[K]*x` and plot 0 to 1. For linear
   interpolation enter `0[s], 290[K]` and `1[s], 310[K]` on separate lines.
   Plot from `0[s]` to `1[s]`, then try `2[s]` and check the refusal.
   A component variable `hot` with expression `310[K]` can supply a
   Temperature entry. Expand **Saved values and source** for dependencies.
   Undo creates a new revision. Previous attempts keep their original inputs.

## B · Reconstruct the coupled Busbar

Start with another empty 3D component in metres. Enter this parameter table.

```text
L = 9[cm]
rad_1 = 6[mm]
tbb = 5[mm]
wbb = 5[cm]
mh = 3[mm]
htc = 5[W/(m^2*K)]
Vtot = 20[mV]
```

Use **Add feature** for each row. Select the indicated parent first. Use
**Build selected** (F7) before the steps that reference a corner or a face.
The numeric IDs below describe this particular build with Gmsh 4.15.2.
Inspect the owners and geometry each time. Do not copy IDs to a different model.

| Parent | Feature | Inputs and review |
|---|---|---|
| geom1 | wp1 | Work plane xz |
| wp1 | r1 | Rectangle width L+2*tbb, height 0.1 |
| wp1 | r2 | Rectangle width L+tbb, height 0.1-tbb, y = tbb |
| wp1 | dif1 | Difference r1 minus r2, then F7 |
| wp1 | fil1 | 2D fillet corner 3, radius tbb, then F7 |
| wp1 | fil2 | 2D fillet corner 6, radius 2*tbb, then F7 |
| geom1 | ext1 | Extrude wp1 by wbb, then F7 |
| geom1 | wp2 | Face work plane on face 8 |
| wp2 | c1 | Circle radius rad_1 |
| geom1 | ext2 | Extrude wp2 by -2*tbb, then F7 |
| geom1 | wp3 | Face work plane on face 4 |
| wp3 | c2 | Circle x = -L/2+1.5[cm], y = -wbb/4, radius rad_1 |
| wp3 | copy1 | Copy c2 by dy = wbb/2 |
| geom1 | ext3 | Extrude wp3 by -2*tbb, then F8 |

Check seven domains and 43 boundaries including internal contacts. **Physics → Physics catalogue →
Use final geometry**. Add Electric Currents, Heat Transfer in Solids and Joule
heating. Use **Materials**, the interface context menus and **Mesh** to add the inputs.

| Input | Native targets | Values |
|---|---|---|
| Copper | 1 | Library values, largest domain |
| Titanium beta-21S | 2–7 | Library values, all six bolt regions |
| Electric potential | 43 | Upper contact, Vtot |
| Ground | 7,14 | Lower contacts |
| Convective heat flux | `1-6,10,11,13,17,18,20,22,24,26,28-32,37,39-42` | All other exterior faces, htc and 293.15[K] |
| Free tetrahedra | Entire geometry | Maximum mh, minimum mh-mh/3, curvature 0.2 |

Generate and inspect the mesh, create the stationary study and solve as in A.
Check the electrical and thermal equations in the native input. For 50 mm,
expect about 322.750177 K volume mean and 330.449784 K maximum.

Change wbb to `60[mm]`. Rebind the supports in order. Build dif1 with F7,
select fil1, check corner 3, then **Apply changes**. Repeat for fil1 → fil2,
ext1 → wp2 and ext2 → wp3. F8 and **Use final geometry**. Review the previous
memberships, explicitly reassign both materials and the three boundary inputs
and regenerate the mesh. Solve again. In **Results** select the first solve under
**Attempts**, choose **Pin for comparison** and select the latest solve. The
volume mean change should be about −4.235383 K. Each temperature view retains
its own revision. The full six-width protocol is run from the service below.

## Repeatable checks

Use fresh paths under a private parent. Run from the checkout after setup.

```bash
export PATH="$PWD/.venv/bin:$PATH" PYTHONPATH="$PWD" ALPHA_NUMERICAL_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 QT_QPA_PLATFORM=offscreen
out=$(mktemp -d)
python -m pytest -q experiments/p3b2
python -m experiments.p3b2.check_inputs "$out/inputs"
python -m experiments.p3b2.qualify "$out/heat" heat
python -m experiments.p3b2.qualify "$out/widths" coupled
python -m experiments.p3b2.recheck "$out/heat" > "$out/heat-review.json"
python -m experiments.p3b2.recheck "$out/widths" > "$out/widths-review.json"
python -m experiments.p3b2.fixtures "$out/fields"
python -m experiments.p3b2.monitor "$out/monitor"
STUDIO_HEADLESS=1 node web/qualify-cad.mjs "$out/gui-a" "$out/images-a" heat
STUDIO_HEADLESS=1 node web/qualify-cad.mjs "$out/gui-b" "$out/images-b" coupled
STUDIO_HEADLESS=1 node web/qualify-cad.mjs "$out/gui-b" "$out/images-b" history resume-disposable-replay
python -m experiments.p3b2.parity "$out/gui-a"
python -m experiments.p3b2.parity "$out/gui-b"
```

For the 2× remote replay first create an unused blank project on the server as
above. Set REMOTE_PROJECT and REMOTE_CHECKOUT to absolute server paths and SSH_ALIAS to your configured alias. Then run on the client.

```bash
STUDIO_HEADLESS=1 STUDIO_SCALE=2 node web/qualify-cad.mjs "$REMOTE_PROJECT" "$out/remote" heat none "$SSH_ALIAS" "$REMOTE_CHECKOUT"
```

C and D use the existing channel and rod fixture builders. Inspect the JSON,
VTU and original solver inputs under the fields directory. Only the qualification
harness constructs those fixtures. There is no new flow or structural editor.
