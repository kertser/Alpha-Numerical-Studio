# Material Library

The [library view](material-library.png) combines **1,498 records**. This counts source
records, not distinct grades across datasets. Water, for example, has separate
Studio, fluid-model and optical records. No synonyms, user files or missing properties
contribute to the totals.

| Source | Records | Contents | Stationary solid use |
|---|---:|---|---|
| Studio native | 27 | Handbook constants at nominally 20 °C and eight optical definitions | Original 12 reviewed presets for heat, 11 complete for currents. Concrete needs an electrical override. |
| [de Jong et al.](https://doi.org/10.5061/dryad.h505v) | 1,087 | One relaxed crystal per distinct reported formula. Calculated Voigt–Reuss–Hill bulk and shear moduli in GPa and dimensionless Poisson ratio | Reference only. No conductivity or heat capacity inferred. |
| [CoolProp 7.2.0](https://github.com/CoolProp/CoolProp/tree/98b3523d5daa98454618d381d2ae53f7471d216b) | 122 | HEOS predictions for 122 fluid IDs at 293.15 K and 101325 Pa. Density, specific heat, speed of sound, 65 viscosities and 61 thermal conductivities | Reference only. Heat data alone do not establish a solid. |
| [RIBuild](https://doi.org/10.5281/zenodo.3834309) | 6 | Natural stone specimens with bulk density, specific heat, thermal conductivity and porosity | Explicit acknowledgment allows custom constant thermal snapshots. No electrical constants. |
| [RefractiveIndex.INFO](../recovery/library.md) | 256 | Existing CC0 data, including tabulated and formula sections | Optical reference only. Extinction coefficients never enter thermal fields. |

The 1,215 additional engineering records include 1,093 solids. These are **not**
1,093 verified thermal solids. Heat and coupled qualification boundaries remain
unchanged. No general mechanical solve, new solver or automatic material validation
is claimed. See the [coverage manifest](engineering.json), [notices](../../../NOTICE.md)
and [importer](../../../tools/import_engineering.py).

The three new sources contribute **3,777 scalar property values** across 1,215 records.
These comprise 3,261 crystal, 492 fluid and 24 stone values. Each source record
has a unique name within its dataset. Cross-source equivalence is not assumed.
The 256 optical compositions include 259 spectral sections. See the
[optical inventory](../recovery/library.md) for the breakdown. Of the native
records, 12 are reviewed solid presets and the remaining 15 are references.
Together with the new records, the 256 optical references give 1,480 reference
records, six measured but unverified and 12 reviewed. Custom drafts are excluded.

## Use

Select Materials → Material, select the domains and open **Browse material library**.
Search by formula, alias, grade, source, property or name. Filter on route availability
or on a property family. Arrow keys, Home and End navigate the windowed list.
**Use in Properties** fills an editable draft. **Apply** sends an assignment directly
through the existing preview and commit transaction. A missing domain or incomplete
required property set disables direct Apply. In Properties, explicit incomplete
drafts can still be saved for later review by the existing study preflight.

The material source selector loads the native SI fields, including mechanical and
electromagnetic properties. An unedited preset keeps the exact source strings.
Changed fields are marked as overrides. Restore returns to the original saved value.
Fields outside the active route remain project data. Their presence does not activate
new physics. New snapshots retain the original preset independently of future catalogue
changes. Older saved inputs retain their resolved values. In an older record whose
source digest no longer matches, a previously overwritten original is unavailable.

**Add custom material** or **Duplicate** creates a personal solid draft. Duplicate
copies only fields representable in the solid editor. Bulk and shear moduli,
porosity, optical records and fluid models have no solid input mapping. New custom
constants require source attribution and explicit acknowledgment before use.
Names, grades, citations and conditions are stored as user claims. Operator-entered
values in Properties are project inputs. They are not promoted to reviewed presets.
Edits never update assigned copies. Deletion checks for the same draft name in the
editor and in current project assignments. Names are fixed during Edit. Use Duplicate
for a new name. Hidden records can be restored. Favorites, hidden IDs and recent
choices use browser presentation storage for this origin. Private names remain
session-only. Browser storage may be ephemeral in managed launches.

Custom drafts live in page memory. **Export** writes a versioned SI JSON library for
reuse through **Import**. Only explicitly assigned snapshots enter the server model.
The importer accepts up to 500 drafts per session and files up to 2 MB. Values are
strings containing decimal or exponential literals. Property names and SI units
are those shown in the editor. A malformed record or duplicate name rejects the
entire import. The separate **Preview optical JSON** control retains its existing
private, temporary, read-only behavior.

## Reproduce data

The data build runs offline once two source files and build dependencies have
been obtained. No data-build packages are required to run the workbench.

```bash
mkdir -p .cache
curl -fLsS https://ndownloader.figshare.com/files/13220603 -o .cache/elastic.json.gz
curl -fLsS 'https://zenodo.org/api/records/3834309/files/D2.1_Mat%20prop_Hist%20materials_final.xlsx/content' -o .cache/stone.xlsx
uv venv .cache/prop --python 3.12
uv pip install --python .cache/prop/bin/python CoolProp==7.2.0 openpyxl==3.1.5
.cache/prop/bin/python tools/import_engineering.py .cache/elastic.json.gz .cache/stone.xlsx
git diff --exit-code -- web/src/engineering.json experiments/p3b2/workflow/engineering.json
```

- Dryad [metadata](https://datadryad.org/api/v2/datasets/doi%3A10.5061%2Fdryad.h505v)
  declare CC0. The [matminer conversion](https://api.figshare.com/v2/articles/7108787)
  identifies the source. Only original scalar facts and structure IDs are selected.
  Of 1,181 structures, the lowest numeric MP identifier per formula supplies one
  example. This deterministic choice gives no preference to a particular polymorph.
- CoolProp inputs use a pinned build and HEOS only. Temperatures outside the
  model bounds are skipped. Missing transport properties stay absent. The fluid
  ID can be a model identifier for a blend. The importer preserves bibliographic
  keys where available. Processed predictions and moduli use eight significant
  digits for a stable export, without claiming this level of accuracy.
- The RIBuild [record](https://zenodo.org/api/records/3834309) declares CC BY 4.0.
  Only the RTU measurement block in rows 174–179 of the historic materials workbook
  is used. J/(g K) was multiplied by 1000 to give J/(kg K). Temperature, moisture
  and uncertainty remain unspecified. Other rows referencing third-party datasets
  or standards are excluded. FreeCAD Supplemental cards have varying per-card
  licenses and upstream references. No FreeCAD, Elmer, ASHRAE or commercial
  property tables were ingested.

## Focused checks

From the repository root with the workbench environment and VTK assets prepared,
use a fresh path for the browser project.

```bash
export PATH="$PWD/.venv/bin:$PATH" PYTHONPATH="$PWD" ALPHA_NUMERICAL_OFFLINE=1
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2 QT_QPA_PLATFORM=offscreen
python -m pytest -q experiments/p3b2/test_materials.py
node --experimental-strip-types --test web/src/materials.test.mjs web/src/optical.test.mjs
npm --prefix web run build
node web/qualify-materials.mjs "$PWD/.cache/material-case" "$PWD/.cache/material-images"
```

The focused server tests exercise native values, source revision changes, restoring
snapshots, invalid units and ranges, custom acknowledgment and missing conductivity.
The [browser replay](../../../web/qualify-materials.mjs) starts with a blank project
and builds a real solid. It exercises a viewport Assign material action, a saved Aluminum assignment, the Ag spectrum,
a Titanium override, export/import, an acknowledged custom update, deletion guards
and snapshot independence. This replay uses headless Chromium with software rendering.
It does not run a solve or qualify hardware acceleration.

At the material implementation checkpoint (`e957965`, integrated as `744832e` before the final workflow
changes), all four Python and five Node tests passed. The data rebuild reproduced the
checked-in bytes. TypeScript and Vite completed with existing optical chunk size and
Lucide directive warnings. The [recorded replay](material-checks.json) reached
revision 7 after integration, checked the compact 980 × 720 dialog and captured the 1360 × 920 view.
Timings include browser, service startup and rendering under shared host load.
They are not isolated interaction latency measurements. Run from the repository
root because a native build subprocess starts with a deliberately narrow environment.
