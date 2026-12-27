# Material inventory and data rights

The browser offers 283 cards. The counts below are overlapping sets. No personal files, water UVT presets, solver defaults or aliases contribute to the imported count.

| Inventory | Count | Meaning |
|---|---:|---|
| Studio property cards | 27 | Existing named records, including Vacuum. See the [per-card key inventory](../evidence/owner/coverage.json). |
| Heat keys present | 26 | Conductivity, density and heat capacity. This includes fluids. |
| Electrical key present | 25 | Includes zero values. |
| Reviewed heat / coupled presets | 12 / 11 | The unchanged stationary-solid/1 set. Concrete needs conductivity for currents. |
| Native optical definitions | 8 | Indices and dispersion models, including air and vacuum. Missing losses require independent measurements. |
| Additional optical records | 256 | One distinct composition directory per record, with 256 distinct content digests. No extra grades counted. |
| Tabulated optical sections | 130 | 116 n,k pairs, 10 n-only, 4 k-only. Wavelength is in micrometres. Optical k is the extinction coefficient. |
| Formula sections | 129 | RI.info formula IDs, coefficients and validity interval, preserved as data. |
| Records with multiple sections | 3 | 259 sections in the 256 imported records. CdF2 provides only extinction. |
| New heat / electrical configurations | 0 | Optical references supply no qualified thermal or electrical constants. |

The optical group has 59 single-element symbols and 197 molecular or compound entries.
It includes water and heavy water as distinct isotopic compositions. The displayed symbol
CO denotes carbon monoxide, distinct from Co. The upstream directory for CO is CO1.
These records alone establish hundreds of distinct compositions. Do not add 27 to that
count. There are overlaps such as copper, silver, water and silica. Native materials also
include generic and specific grades, such as two titanium alloys, stainless steel 304
and HDPE. Acrylic and PMMA, and the two silica labels, are not asserted to be distinct.
The Studio cards have no universal grade IDs. We do not claim a deduplicated grade
total, a hundreds-solid thermal library or independent validation of measurements.

## Provenance and use

The public [database and license](https://github.com/polyanskiy/refractiveindex.info-database/tree/e6d15e364f70de1cad8a96a20f75689f2fba8b21)
state CC0 1.0 for the database itself. The generator reads that Git object directly,
checks the license and individual CC0 headers, follows catalog-nk.yml on the main shelf,
takes the first listed research page per material directory and preserves all DATA
sections. D2 is omitted because its primary attribution is explicitly uncertain.
Selection order supplies a reference example, not a recommendation for a particular
sample. No manufacturer or commercial shelf was ingested. See [NOTICE](../../../NOTICE.md)
and the [machine-readable inventory](../../../web/src/optical.json). Each record includes
the relative source path under database/data, SHA-256 of the upstream YAML, original
bibliography, aliases, supplied comments and conditions. HTML was converted to text.
A missing condition, range or uncertainty remains unspecified. No equation is evaluated
by the browser. Check the original paper, specimen, direction and temperature before use.

Reproduce with PyYAML in a disposable checkout and the source Git object available.

```bash
python tools/import_optical.py /path/to/refractiveindex.info-database
git diff --exit-code -- web/src/optical.json
npm --prefix web test
```

The [earlier comparison](../OWNER_REVIEW.md#material-source-and-license-manifest)
records the alternatives considered. FreeCAD, Elmer, NIST and CoolProp data are excluded
pending card-specific rights and physical scope checks. No new production dependencies.

Open Materials → Material → Browse material library. Search by formula, synonym,
grade, category, heat, currents or property. Expand the source and wavelength sections.
Only reviewed presets have Use buttons. Assignments and overrides remain native project
snapshots. Choose Preview personal optical library to inspect a local Studio
optical_materials.json. The preview is memory-only with a 2 MB, 500-entry limit.
The owner selects the file explicitly. It is never uploaded, evaluated, favorited or
added to solver inputs. Use native Studio for permanent personal edits, optical
interpolation and spectra. No new scientific route is admitted.
