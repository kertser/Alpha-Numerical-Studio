# Alpha-Numerical Studio — Phase 1B engineering report

17 December 2026

## Independent baseline

Alpha-Numerical Studio 0.1.0-dev is established as a standalone Linux source application. The root commit was prepared from the reviewed ElmerStudio Extended tree at `534b1e0ee61f650ae27b825c79ca94d5ae5148b2`, tagged `elmerstudio-s1`. The scientific library checkpoint `00773a44c65447e2fc0e527aa9bbff0408987934` is its direct parent. The source export matched the verified private backup. The new repository uses its own `main` ref and contains no legacy Git objects. The original ElmerStudio checkout, tags, upstream draft pull request and private history backup remain separate.

The new project retains the applicable GPL-2.0-or-later declaration, license text and inherited notices. [NOTICE.md](NOTICE.md) maps the original source and documents scientific data provenance and distribution terms. The supplied artwork is used in the project and application identity. The initial tree includes source code, synthetic verification cases, documented literature references and local import tooling. The staged-content audit excluded TracePro and converted commercial data, private projects and engineering evidence, solver binaries, local environments and build outputs. Gitleaks found no credentials in the candidate source tree. The audit did not establish distribution rights for independently obtained private datasets.

## Identity and migration

- The product identifies as Alpha-Numerical Studio 0.1.0-dev. The Python distribution is `alpha-numerical-studio` with the normalized version `0.1.0.dev0`. The `elmerstudio` import and module entry points remain available for compatibility. Install into a separate virtual environment.
- Qt settings, native caches, solver data and project recovery default to distinct paths. Select a pre-existing solver via Preferences or the legacy environment options. The packaging recipe checks the selected solver archive against its exact pin and includes the project notice and artwork.
- The library migration command copies only recognized native libraries and checks SQLite integrity, including data in WAL files. It refuses an occupied destination. Private data stays on local storage. Project archive format, schema keys, solver interfaces, field identities and physical numerical definitions are preserved. See the [migration guide](docs/modules/ROOT/pages/alpha-migration.adoc).
- GitHub Actions is limited to source checks with read-only repository permissions. The inherited Pages and release workflows are reference files outside the active workflows directory. Future frozen releases require a per-artifact dependency, license and corresponding-source inventory, followed by packaged native tests on each qualified platform.

## Verification

- On the accepted source tree, the focused numerical and workflow selection passed 55 tests with one skip. The independent-tree run included the same tests and additional checks for settings paths, library migration, source help links, solver discovery and recovery. The expanded run passed 80 tests with three skips. Qt/PyVista emitted offscreen OpenGL teardown diagnostics after the test summary. The X11 desktop smoke completed successfully.
- The deterministic native transport and dose report matched the accepted baseline byte for byte. Absorbed power was 0.8262260565495545 W against an analytical reference of 0.8262260565495549 W. Accumulated mean absorbed energy density was 2.4786781696486644 J/m³. An actual Elmer-to-trajectory-to-optical-exposure test and stationary and transient particle cases were included.
- The Linux Qt application started in an X11 session, loaded the busbar example, found system Elmer, built geometry and mesh, converged and rendered a plot. A wheel was built, installed into a separate environment and exercised outside the source directory. The native optical library was prepared using the retained source build path.
- The three backed-up legacy projects opened with current solutions and no loader diagnostics. A disposable library migration restored 4,167 catalog records, 3,311 converted properties, five spectral response revisions and one survival calibration revision. Synthetic tests cover subsequent save/reopen, preserving exact run and case identities.
- Antora generated the local site and the reference generator was exercised. No Pages deployment, installer publication or Windows/macOS runtime qualification was performed.
- The inherited recovery test assumed its first close would succeed while startup geometry work was running. This failed in both the baseline and candidate. The test now waits for cancellation and asserts that an accepted close clears the checkpoint. The application's close-and-cancel behavior remains unchanged.

## GitHub and next step

The intended remote is `kertser/Alpha-Numerical-Studio` with private visibility. The GitHub connector identified the correct account but exposes no repository-creation action. Local GitHub SSH authentication succeeded. Repository creation requires a signed-in GitHub web session or an authenticated CLI/API credential with permission to create private repositories. Create an empty **private** repository, then push only `main`. See [GitHub CLI repository creation](https://cli.github.com/manual/gh_repo_create).

For selective upstream integration, review changes in a separate ElmerStudio clone and port small patches with exact upstream commit references and author credit. For subsequent development, stabilize the shared model, study and result contracts in the existing core, and expose versioned job, cancellation, progress and export APIs before adding a web frontend or remote execution service. Additional physics can use those contracts with its own scientific qualification. The initial transition changes identity, packaging boundaries and migration operations while retaining the solver architecture.
