# P3B2 remediation · historical recovery record

For the current candidate and disposition see the [qualification report](recovery/README.md) and [updated issue register](recovery/register.md). The following records the state before recovery and publication.

**Hold at P3B2.** The local code under test is
`1763eeed96cf59d7fcf4d54a636d2ccd63ea63ee`. Subsequent documentation and evidence commits
are separate. The work continues from rejected `bba8a74f7ea111a44bc277f337ce87f80d0aa219`
on phase3/p3b2-scientific-modeling. [Draft PR 21](https://github.com/kertser/Alpha-Numerical-Studio/pull/21)
still points at the rejected revision. GitHub writes require unavailable approval and direct
Git network access failed. Neither the server worktree nor main was changed.

[Initial parity and design](REMEDIATION.md) · [Owner walkthrough](README.md) ·
[Development manager](DEVELOPMENT.md) · [New evidence only](evidence/owner/) ·
[Unchanged protocol](PROTOCOL.md). The historical REPORT and all images outside
evidence/owner predate the repair. They cannot qualify this build.

## How the engineering workflow changes

The old web inspector had one Science switch and private Model and Study tabs. A tree event
could change the CAD focus independently of the scientific form. The workbench now derives
the inspector context from the actual node kind and an explicit creation intent. The command
list in CadStudio supplies the menu, search, quick actions and scientific context actions.
Additional context filters limit commands to the selected family. The service projects the
reviewed geometry, admissible interfaces, assignments, diagnostic messages, compatible mesh
and solver binding. Availability in the renderer is advisory. Every change still goes
through preview, revision checks and transactional commit. No client copy of the model can
authorize a solve. Parameters remain a dedicated sheet.

The [COMSOL expression editor](https://doc.comsol.com/6.3/doc/com.comsol.help.comsol/IntroductionToCOMSOLMultiphysics.pdf#page=115)
informed the distinction between replacing a value and inserting a token. The
[SOLIDWORKS mesh selection workflow](https://help.solidworks.com/2024/english/SolidWorks/cworks/t_Applying_Mesh_Control_to_Multiple_Components.htm)
informed the editable region list. See the initial parity table for Advisor, property editing
and wizard references. Qt references include main_window actions and build_all_context,
model_builder, wizard, settings, material_browser and graphics. The native registry, model,
units, cards, mesh, studies and result artifacts determine which of those patterns transfer.
The guideline and decision review used selected passages and inventories across the source
sets. A full line-by-line reread of every historical document is outstanding.

### Task comparison from code paths

Each menu click or shortcut counts as one action. Counts start from a prepared project with
the appropriate branches visible and exclude scientific data entry. These are static shortest
paths. No participant times, failure rates or rendered usability observations were collected.

| Task | Qt | Rejected web | Current implementation |
|---|---|---|---|
| Solve a ready study from geometry | 1, Ctrl+= | 3, Science → Study → Solve | 1, F9 or quick action |
| Generate from geometry | 2, select Mesh then F8 | 3, Science → Study → Generate | 1 quick action |
| Open Temperature from the heat interface | contextual feature menu | no reliable interface context route | 2, right click then Temperature |
| Replace literal with an available parameter | native value picker | cursor could produce 1depth | 2, value picker then depth |
| Move between scientific and geometry settings | tree selection | separate inspector mode and return control | 1 tree selection, draft resolution when needed |

The solve and generate paths remove two explicit navigation actions. A disabled command
still needs its scientific prerequisites. Satisfaction and actual discoverability await
owner walkthroughs. Timings below measure commits only.

## Command and issue register

“Blocked” below includes implemented controls with no rendered acceptance evidence.
Rows cross-reference the request sections and scenarios. No open item is waived.

| Scope | Implemented and checked | Disposition and remaining review |
|---|---|---|
| 1–3, 22–24 · baseline and gates | Checked clean server branch and PR head, main and prior checkpoint ancestry. Design recorded before implementation. Preserved historical worktrees, production channels and tolerances. | Blocked for publishing, CI, exhaustive guideline review, independent acceptance and physical workstation validation. |
| 4–5, 7, I · navigation | Node dispatch, search, contextual groups, quick build, generate, solve, stop, F1, F9, revision history and engineering icons. Composition and sequence remain selectable. CAD drafts persist locally. A scientific draft prompts for resolution. | Browser blocked. Existing CAD handlers still include direct shortcuts. Remaining menu consistency, simultaneous drafts, multi-select, Undo, search, docking and reordering require actual interaction tests. No fabricated solver or dataset nodes. |
| 6, A · projects | CLI created blank and tutorial projects, listed, forked and reopened saved identities. Project exposes properties, revisions, close, persistence help, parameters and viewport export. | New, open, example, independent copy and update live in the separate owner selector to keep server paths out of browser commands. No browser recents, full in-window switcher or portable archive. Window close, disconnect recovery and active job behavior need live verification. |
| 8–9, A · wizard and physics | Heat or currents plus heat and Joule coupling, optional single stationary study in one undoable edit after final construction. 13 registry entries with native dimensions, route admission distinct from installed Elmer. | Service wizard tested. Full template-first guided journey, per-family installation/experimental status and documentation require review. Other native families have no new web admission. Only one supported Cartesian 3D component. |
| 10, B · parameters | Add, Enter to next Name, table filtering, selection, duplicate, move, remove, paste, draft import/export, server evaluation and duplicate hints. 64 rows retained. | Browser blocked including focus, paste and error recovery. No thousands-row rendering claim. Model Undo remains revision based. |
| 11–12, C–D · expressions and units | Replacement, partial symbols, selected text, parentheses and caret covered by pure tests. Service tests cover functions, affine temperature, length, voltage and invalid inputs. | Owner browser scenarios added but unexecuted. Unit choice limited to specified assignment fields. No universal delta-temperature model, new solver-time translation or large-catalogue benchmark. |
| 13, E · materials | Search native cards by text, grade, family and property key, local favorites, source notes, snapshot overrides and required keys. Busbar inputs matched. | Partial. No hundreds-card expansion, personal library transfer, recents, full spectra or independent qualification of all card properties. See manifest below. |
| 14, E–F · selections | Domain picker for material and local size. Exterior faces for temperature, convection, potential and ground. Existing named sets and direct viewport picks feed drafts. Native references checked against reviewed inventory. Defaults and overrides exposed. Initial guesses cover all domains. | Service memberships checked independently of highlights. Both pick directions, rectangle behavior, modifiers, hidden geometry, clipped surfaces, effective condition readability and visual assignment remain browser gates. Edge/point physics, arbitrary initial faces, imposed heat-flux density and restricted coupling regions are outside this formulation. |
| 15, G · mesh | Mesh menu, size, domain local sizing, quadratic tetrahedra, generate, view, native NPZ, low-minSICN inspection, matching mesh key and historical runs. | Real meshes and reopening checked. Browser blocked. Explicit retirement, richer stale explanations and live local-size visualization require review. No qualified boundary layers, edge sizing or alternative element options in this route. |
| 16, H · study | Stationary creation, effective solver profile, preflight links, Solve, stop request, polling, attempts, result artifact inspection and comparison. | Blocked by MPI and browser. No arbitrary solver tuning, extra study steps, automatic remeshing, transient or nonlinear authoring. Live cancellation, disconnect, reconnect, result comparison and convergence need testing. |
| 17–18, I · presentation | Selection moved into forms, activity/measurements recoverable, history and help on demand, quiet no-change handling, persistent errors and existing panel layout storage. | Visual review blocked. No new screenshots, recordings, viewport continuity, narrow/wide, emulated DPI, remote GPU or physical evidence. No new detached windows. |
| 18–19, J · operations | Scoped manager, SSH arguments, pin verification, strict trust, dirty checks, locks, staged checkout and profile rollback. | CLI tests and cached local activation only. Tk, real SSH, fresh network installation, graphical Windows shortcut, running-job switch and remote recovery remain blocked. No live branch browser or in-place self-update. |
| 20–21 · numerical and owner gates | Nine native input audits, fault controls, contract checks and benchmark samples below. | Full solver, security, manual owner scenarios A–J and hosted CI remain open. Existing scripts cover portions of scenarios and do not constitute all requested automation. |

## Expressions and units

Use ƒx on a simple value to replace the entire literal or name. Ctrl+Space edits the token
or selected span. Arrows navigate, Enter accepts a suggestion before any row action and
Escape dismisses suggestions. Search uses name and description. Unit matching ranks
suggestions. The native engine checks dimensions. Parameters are global. Mesh sizes
use global parameters. Scientific assignments can also use saved component variables.
The service descriptor exposes 16 real unary functions with signatures and 13 real constants.
The existing bounded grammar, range and reserved-name checks still apply. Sampled analytic
and ordered interpolation tables are definition-time tools. Arbitrary user functions,
multiargument expressions, unrestricted code and field-dependent solver functions have
no new admission.

For scientific assignments only a signed decimal or exponent literal inherits a declared
unit. The service normalizes that literal. A chosen display unit is attached explicitly
when applying a bare value. The typed display-value operation converts bare values across
m/mm/cm/um, V/mV/kV or K/degC/degF and preserves explicit units and symbolic text. Explicit
compatible quantities win. Negative affine literals are normalized to Kelvin before parsing.
Absolute T0 and Text require positive temperature. No new temperature-interval editor is
offered. Compound arithmetic, parameters and mixed quantities must produce the required
dimension, so a dimensionless symbol or 1+2 cannot stand for a temperature. CAD retains
its geometry-unit and degree rules. The P2 tutorial retains D5. Display selections are
session choices. Applied quantities retain their units across revisions.

## Material source and license manifest

[Coverage inventory](evidence/owner/coverage.json) records source hashes, keys and provenance.
Only existing Studio built-ins in studio/core/materials.py and optical_library.py are projected.
The original distribution and per-card notes govern them. This change grants no new data
rights. There are 27 named property cards, 26 with k, rho and Cp and one without that set
(Vacuum). 25 include a sigma key, including zero values. Eight cards link optical provenance
or range information. No spectra were imported. Nine synthetic water presets were excluded.
Independent substance and grade counts remain unknown because overlapping names and datasets
such as PMMA/acrylic and silica glass/fused silica have no canonical deduplication here.
The unchanged stationary-solid/1 set contains 12 reviewed heat presets, 11 with the electrical
property for coupled use. Concrete needs an explicit valid conductivity for that route.
Missing ranges, orientation or uncertainty are unspecified. Property presence alone never
admits a fluid or a new solid. No private or commercial data were exported.

| Candidate | Rights and scientific disposition |
|---|---|
| [FreeCAD cards](https://github.com/FreeCAD/Supplemental-Materials) | Require source and redistribution review of each selected card or collection. No import. |
| [Elmer](https://github.com/ElmerCSC/elmerfem/blob/devel/license_texts/ElmerLicensePolicy.md) | Software licensing cannot certify unrelated property tables. No database imported. |
| [RefractiveIndex.INFO](https://github.com/polyanskiy/refractiveindex.info-database) | CC0 database candidate for optical records. Needs pinned records, ranges and references. Provides no thermal admission. |
| [NIST](https://www.nist.gov/copyrights-disclaimers) | Verify dataset-specific rights and exceptions first. No bulk redistribution. |
| [CoolProp](https://coolprop.org/fluid_properties/index.html) | Future fluid model integration requires separate formulation, state-range, dependency and data review. No integration here. |

## Evidence and failures

At the pinned code commit, schema regeneration check, generated TypeScript byte comparison,
capability ledger, [frontend tests](evidence/owner/owner-npm.txt) and [build](evidence/owner/latestbuild.txt)
passed. The [targeted run](evidence/owner/owner-targeted.txt) used
`pytest -q experiments/p3b2 experiments/p2/test_contracts.py experiments/p3a/test_shortcut.py -k 'not test_native'`.
27 passed. The negative square-root test raised a numerical warning and the invalid value
was rejected. The excluded real solve is covered separately by the failed attempts below.
[Browser startup](evidence/owner/owner-browser.txt) failed creating the loopback socket
before Playwright interaction. Do not weaken sandbox, owner authentication, SSH or CSP.

A clean git archive of the code pin ran check_inputs.py. Heat generated
[three native meshes](evidence/owner/heat-inputs.json) with 228, 1014 and 6676 quadratic
tetrahedra at 10, 5 and 2.5 mm. The audit recorded assignments, solver decks and increasing
resolution. It did not compute heat flow. At [all six widths](evidence/owner/coupled-inputs.json)
from 50 through 100 mm in 10 mm steps the Busbar audit compared ordered CAD signatures,
all nodes, complete bulk and boundary connectivity and normalized native solver input with
the tutorial reference. Both projects reopened with current and historical mesh identities.
A previous run at 4dbc540 had identical assignment records and deck digests for every case.
This is service-level input evidence. It uses shared native meshing and solver writers.

The unchanged full qualify.py routes each failed on the first solve. [Heat](evidence/owner/heat-failure.txt)
and [Busbar](evidence/owner/coupled-failure.txt) recorded Elmer return code 1, socket errno 1
and PMIx startup failure. No convergence, temperature statistics, energy balance, solved
archives or historical solved-result acceptance can be inferred. Channel and rod fixtures
also stopped during MPI initialization. The [particle fixture](evidence/owner/tracks.json)
completed separately. Run the full commands in the walkthrough on an authorized host.

[Detailed failing test names](evidence/owner/checks.json) keep intermediate runs separate.
The broader 09c0cc7 regression run passed 112 and failed four including three solve paths
and a socket-dependent owner test. Earlier scientific and legacy controls passed 48,
failed 28 and skipped one. The host/local/jobs suite passed 19, failed ten and reported
two errors. Socket creation failed in host tests and job tests encountered missing results
or early exit. These failures remain unresolved. No green security qualification is claimed.

The original monitor fault subset passed 4/5, 3/5 and 4/5. Failures observed no injected
fault before the solver exited. A separate controlled test replaced only the test runner
with real sleeping child processes inheriting attempt descriptors. Both RuntimeError and
SystemExit stopped the owned process. An additional holder kept status unknown until release,
then reconciliation reported interrupted. No success or duplicate attempt was admitted.
Four controlled cases passed on each of three repetitions alongside three manager tests.
This demonstrates a possible lease lifetime mechanism. It does not identify the original
cause. A surviving holder could delay reconciliation and activation. Capture process lifetimes,
lease holders and durable job events in a live reproduction before changing supervisor rules.

[Local CLI output](evidence/owner/owner-manager.txt) covers a blank, fork, tutorial and reopen
at the pin. [Activation output](evidence/owner/update.txt) used 4aad40d → 4dbc540 → 4aad40d with
a local Git stage, cached dependency preparation and rebuilt web assets. The project ID and
revision survived both transitions. Network installation was skipped. The host key failure
test simulates OpenSSH refusal. No external SSH connection was established.

The P2 benchmark ran 100 revisions per sample with SQLite FULL. [Before](evidence/owner/before.json)
at bba8a74 had commit p50/p95 221.83/685.67 ms. [After](evidence/owner/after.json) at 09c0cc7
had 204.04/412.97 ms. SQLite commit p95 was 661.63 and 389.20 ms respectively. Host load
differed and the samples cannot demonstrate a causal speedup. The 300 ms target remains unmet.

Independent scientific, UX, security and owner acceptance remain required. No merge, checkpoint,
release, production update or P3C work is authorized by this evidence.
