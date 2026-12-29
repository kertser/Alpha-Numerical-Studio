# Attribution and scientific data

Alpha-Numerical Studio is independently maintained and derived from [ElmerStudio](https://github.com/AltElmer/ElmerStudio) and the [ElmerStudio Extended development line](https://github.com/kertser/ElmerStudio/tree/extended). Copyright for inherited work remains with the respective authors and contributors. Preserve the existing in-source notices and attribution when distributing modifications. The source license is GPL-2.0-or-later. See [LICENSE](LICENSE).

The starting snapshot is ElmerStudio Extended commit [534b1e0ee61f650ae27b825c79ca94d5ae5148b2](https://github.com/kertser/ElmerStudio/commit/534b1e0ee61f650ae27b825c79ca94d5ae5148b2), tagged `elmerstudio-s1`. It directly follows the scientific library checkpoint `00773a44c65447e2fc0e527aa9bbff0408987934` and contains the upstream v1.3.0 integration, Extended optical, particle and dose work, and stabilization through S1. The legacy repositories record individual author and commit attribution. The original application and complete development history are preserved separately.

The supplied Alpha-Numerical Studio artwork is used in this project. Historical example screenshots and the two-ball STEP tutorial are inherited ElmerStudio examples. They illustrate the workflow in the source application.

## Scientific data

- TracePro is a third-party product. Import support and schemas are included. Local databases, converted commercial records, user projects and measurements remain private unless the applicable rights explicitly allow redistribution.
- CIE photopic and scotopic inputs are local imports. Preserve CIE attribution and the [CC BY-SA 4.0 terms](https://creativecommons.org/licenses/by-sa/4.0/) when redistributing those data or their adaptations. [CIE data tables](https://www.cie.co.at/data-tables).
- The [Setlow TUV parameterization](https://docs.r4photobiology.info/photobiologyWavebands/reference/SetlowTUV.spct.html) is imported from a verified local copy. It is an energy-based cell-free DNA response with validity from 256 to 364 nm. Separate review of the dataset's rights is required before bundling it.
- The laboratory yeast control data in the survival import workflow are attributed to [Selvam et al., supporting data](https://doi.org/10.1371/journal.pgen.1010085.s014), CC BY 4.0. The aqueous hydrogen peroxide references retain attribution to [Petković et al.](https://doi.org/10.1088/1361-6463/ad31e1) for absorptivity under CC BY 4.0 and [Goldstein et al.](https://doi.org/10.1021/es071379t) for hydroxyl radical quantum yield. Their applicability and units are described in the response guide. These references do not establish reactor efficacy.

## Distribution

Platform installers and embedded solver archives are outside the initial source release. Before distributing a binary, inventory the exact Qt/PySide, VTK, Gmsh, Python, PyInstaller, native compiler runtimes and solver components. Supply the required notices and corresponding source for those exact versions. The existing Elmer archive pins describe the inherited build inputs. Use the distribution terms of each external solver independently.

### Scientific color scales

The Viridis and Cividis samples in `web/src/colors.ts` were obtained from Matplotlib 3.11.2 at 17 equally spaced positions. Viridis is by Nathaniel J. Smith and Stefan van der Walt. Cividis is by Jamie R. Nuñez, Christopher R. Anderton and Ryan S. Renslow. The application interpolates the samples locally. See the [Matplotlib license](web/MATPLOTLIB-LICENSE.txt) for the sampled tables.

### Optical reference records

The workbench includes selected optical constants from M. N. Polyanskiy,
[Refractiveindex.info database of optical constants](https://doi.org/10.1038/s41597-023-02898-2),
Scientific Data 11, 94 (2024). The [database](https://github.com/polyanskiy/refractiveindex.info-database/tree/e6d15e364f70de1cad8a96a20f75689f2fba8b21)
is dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
Each reference card identifies the original publication. See tools/import_optical.py for selection and transformations.

### Engineering references

- M. de Jong, W. Chen, T. Angsten et al., [Charting the complete elastic properties of inorganic crystalline compounds](https://doi.org/10.1038/sdata.2015.9).
  The original [Dryad data](https://doi.org/10.5061/dryad.h505v) are [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).
  We extracted only scalar properties, formula and structure identifiers through the
  [matminer conversion](https://doi.org/10.6084/m9.figshare.7108787.v2), selecting one structure per formula.
- I. H. Bell et al., [CoolProp](https://doi.org/10.1021/ie4033999).
  [CoolProp 7.2.0](https://github.com/CoolProp/CoolProp/tree/98b3523d5daa98454618d381d2ae53f7471d216b)
  generated the single-state fluid predictions. See the [MIT notice](web/COOLPROP-LICENSE.txt).
  Where available the cards retain the model reference keys from the CoolProp bibliography.
- L. Vanhoutteghem, T. K. Hansen, A. Blumberga et al.,
  [RIBuild material properties for historic building materials and insulation materials](https://doi.org/10.5281/zenodo.3834309),
  Zenodo (2020), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Six RTU stone specimens were selected. Specific heat was converted from J/(g K) to J/(kg K)
  and sample identifiers separated from names.

The [generator](tools/import_engineering.py) records source pins and transformations.
The [inventory](experiments/p3b2/workflow/engineering.json) reports property coverage by source.

## FreeCAD Standard material data

The separate data file `studio/engineering/grades.json` is an adaptation of
[FreeCAD Standard materials](https://github.com/FreeCAD/FreeCAD/tree/main/src/Mod/Material/Resources/Materials/Standard)
from Git tree `a753246dfd070aa72a21c32cccf16f83d85fb105`, distributed under
[LGPL-2.0-or-later](studio/engineering/LGPL-2.txt). Each row identifies its author,
source file and Git blob. Credit to M. Münch, Joe Da Silva and FreeCAD contributors.
Copper series values credit the [Copper Development Association](https://copper.org/publications/pub_list/pdf/144-8-mechanical.pdf).
The AlZn4,5Mg1F35 card lists no author. The December 2026 adaptation selects
constant properties, converts to SI, records grade identifiers and groups cards.
It carries no warranty. The editable data and [conversion script](experiments/p3c/grades.py)
are supplied separately from the application code. No inherited properties were filled.

### NIST cryogenic reference fits

Nine material datasets retain coefficients, property units, fit and measurement
ranges, and the source page digest. Reprinted courtesy of the National
Institute of Standards and Technology, U.S. Department of Commerce.
See the [Cryogenic Materials Properties Index](https://trc.nist.gov/cryogenics/materials/materialproperties.htm)
and [NIST copyright policy](https://www.nist.gov/copyrights-disclaimers).
The catalogue displays samples of the published fits within both ranges.
Regenerate the normalized records with `python tools/import_nist_cryogenic.py`.
