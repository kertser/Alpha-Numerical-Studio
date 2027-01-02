"""Run with clean, trusted main and extended worktrees as arguments, from ANS root."""
import importlib
import json
from pathlib import Path
import subprocess
import sys

import yaml

PINS = {"main": "b1a444ca0a797b21d276fa50515b3ac4e54469e1",
        "extended": "963fb456f38d85e53b08bd2c4f2f3a42716a1bfe",
        "baseline": "9e9d962a1d45bda49323ce97054bae7f9430a561"}


def extract(package):
    sys.path.insert(0, str(Path.cwd()))
    core = package + ".core."
    model = importlib.import_module(core + "model")
    rows = {}
    register = model.register

    def capture(node):
        frame = sys._getframe(1)
        while frame.f_code.co_name in ("feature", "interface"):
            frame = frame.f_back
        path = Path(frame.f_code.co_filename).relative_to(Path.cwd())
        rows["node:" + node.kind] = dict(source=f"{path}:{frame.f_lineno}",
            selection=node.selection, properties=[[p.key, p.unit] for p in node.props])
        return register(node)

    model.register = capture
    importlib.import_module(core + "builder")
    physics = importlib.import_module(core + "physics")
    assert len(rows) == len(model.REGISTRY)
    for key, feature in physics.FEATURES.items():
        fn = feature.fn
        rows["feature:" + key] = dict(level=feature.level, section=feature.section,
            source=(f"{Path(fn.__code__.co_filename).relative_to(Path.cwd())}:{fn.__code__.co_firstlineno}"
                    if fn else rows["node:" + feature.kind]["source"]))
    for key, interface in physics.PHYSICS.items():
        rows["node:physics." + key].update(dimensions=interface.dims, studies=interface.studies,
                                           variables=interface.depvars)
    return rows


def record_ux_amendment(rows):
    rows["file:tools/dev_manager.py"].update(
        state="Partially qualified", ui="Projects, Connections, Solvers, Updates and Settings",
        implementation=["tools/dev_manager.py", "tools/dev_host.py"],
        interaction="experiments/p3b2/workflow/manager_smoke.py and experiments/p3d/ux-review",
        limitation="Linux project lifecycle replay. Windows runtime review, thumbnails and offline project inventory remain open.")
    rows["node:material"].update(
        ui="Materials > Assign material > Browse material library",
        interaction="web/qualify-materials.mjs and web/qualify-reassign.mjs PROJECT OUT split",
        limitation="Hierarchical catalogue with optical and cryogenic reference fits, comparison, CSV and project snapshot assignment. Material requirements remain bounded by the implemented solver formulations.")
    rows["node:material"]["implementation"].extend(["web/src/MaterialLibrary.tsx", "tools/import_nist_cryogenic.py"])
    rows["file:app/ui/optical_library_manager.py"].update(
        state="Partially qualified", ui="Ray Optics > Optical medium > Browse material library",
        implementation=["web/src/MaterialLibrary.tsx", "web/src/OpticalSamples.tsx", "studio/engineering/optical.py"],
        scientific="experiments/p3d/test_optical.py",
        interaction="web/qualify-optics.mjs PROJECT glass",
        limitation="Built-in refractive index fits can be applied. Imported optical records remain reference-only. Bulk absorption is supplied separately in the Ray Tracing study.")
    for name in ("physics.ht", "physics.spf", "physics.solid"):
        row = rows["node:"+name]
        row["ui"] = "Physics > Add Physics…"
        row["implementation"].append("web/src/PhysicsPicker.tsx")
        row["interaction"] = ((row["interaction"] or "")+"; web/qualify-physics-picker.mjs").lstrip("; ")
    for name, feature in (("solid.fixed", "Fixed Constraint"), ("solid.bload", "Boundary Load"),
                          ("spf.inlet", "Inlet"), ("spf.outlet", "Outlet"),
                          ("ht.temperature", "Temperature"), ("ht.heatflux", "Heat Flux")):
        row = rows["node:"+name]
        row["ui"] = "Physics > Boundary Conditions or Loads and Sources > "+feature
        row["implementation"].append("web/src/physicsSymbols.ts")
        row["interaction"] = ((row["interaction"] or "")+"; experiments/p3d/ux-review").lstrip("; ")
        row["limitation"] += " Saved 3D boundary symbols. Normal arrows are restricted to exterior planar faces. Draft and time-varying symbols remain open."


def record_completion_work(rows):
    rows["register:M3"].update(
        state="Partially qualified", ui="Mesh > Show mesh > Elements / Quality",
        implementation=["web/projections.py", "web/scene.py", "web/src/PlotControls.tsx"],
        scientific="tests/test_mesh_quality_inspector.py",
        interaction="experiments/p3d/completion-review/mesh.png",
        limitation="Native Gmsh minSICN, count/share and log histogram, extrema and percentiles, range isolation and tetrahedral sections. OpenFOAM spatial isolation and synchronized before/after comparison are open.")
    rows["register:L3"].update(
        state="Partially qualified", ui="Results > Plot quantity > Shape",
        implementation=["studio/engineering/fields.py", "web/scene.py", "web/src/PlotControls.tsx"],
        scientific="experiments/p3d/test_nodal.py on the archived stationary 3D bar",
        interaction="experiments/p3d/completion-review/deformation.png",
        limitation="Verified reference, 1x, manual and automatic display deformation with independent nodal color on a stationary 3D bar. Surface only. Modal and harmonic code paths require separate qualification.")
    row = rows["register:L9"]
    row["ui"] += " and Results > Cell calculations"
    row["implementation"] += ["studio/engineering/cell_results.py", "web/src/CellEvaluation.tsx"]
    row["scientific"] += " and experiments/p3d/test_foam.py::test_foam_channel"
    row["interaction"] += " and experiments/p3d/design-review/cell-statistics.png"
    row["limitation"] += (" OpenFOAM native cells at final saved time support grouped dimension-checked scalar "
                          "expressions, measure-weighted statistics, extremum locations, dynamic and total pressure, "
                          "and turbulent dynamic viscosity. Named regions, field derivatives, native cell rendering "
                          "and multi-case reports are open.")
    row = rows["node:physics.spf"]
    row["implementation"] += ["studio/engineering/foam.py", "web/src/FlowBackend.tsx", "web/src/PhysicsPicker.tsx"]
    row["scientific"] += " and experiments/p3d/test_foam.py::test_physics_rans_survives_study_settings_and_reopen"
    row["interaction"] += " and web/qualify-authoring.mjs PROJECT sst"
    row["limitation"] += (" Foundation RANS is authored in Physics with legacy Study migration on edit. "
                          "Explicit stationary coupling dependencies participate in interface lifecycle. "
                          "Implicit pairs and duplicate interface instances remain open.")
    rows["register:H3"].update(
        state="Partially qualified", ui="Manager > Updates",
        implementation=["tools/review_updates.py", "tools/development.py", "tools/dev_manager.py"],
        scientific="tests/test_review_updates.py",
        interaction="Isolated signed package replay with test transport",
        limitation="Verified download counts, staged Linux service transfer, service-only update when Manager matches, idle activation and pair rollback. Transfer counts describe bytes read locally by SSH, while remote success requires verification and health checks. Physical Windows/SSH acceptance is open.")


def record_detached_graphics(rows):
    implementation = ["web/src/GraphicsWindow.tsx", "web/src/Viewport.tsx", "web/src/CadStudio.tsx", "web/host.py"]
    for key in ("register:D1", "register:L1", "register:L5", "node:results.datasets"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), "web/src/scene.test.mjs and web/src/resultView.test.mjs")))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-detached-graphics-result.png")))
        row["limitation"] = (row.get("limitation") or "") + (
            " Graphics can open in a same-origin browser window while the current canvas and worker remain mounted. "
            "Shell replay verifies two sealed frequency frames, camera interaction, explicit return, window close "
            "and popup refusal in software Chromium. Hardware, Windows and multiple monitors need separate acceptance.")


def record_workbench_backlog(rows):
    rows["register:L1"].update(
        state="Partially qualified", ui="Results > Source > Dataset and Fields & probes",
        implementation=["web/src/Science.tsx", "web/src/Dataset.tsx", "web/src/Dock.tsx", "web/src/Viewport.tsx"],
        interaction="experiments/p3d/design-review/workbench-after.png",
        limitation="Archived result sets, revision and frame identification, field selection by name, unit, component "
                   "or available association, with exact native metadata. Named dataset objects and full association "
                   "coverage remain open.")
    rows["register:L3"]["ui"] = "Results > Plot quantity > Plot options > Shape"
    rows["register:L10"].update(
        state="Partially qualified", ui="Results > Locate extrema > Engineering Analysis",
        implementation=["studio/engineering/analyses.py", "studio/engineering/fields.py",
                        "web/src/AnalysisWorkbench.tsx", "web/src/ScientificChart.tsx", "web/src/analysisReport.ts"],
        scientific="experiments/p3d/test_transport_time.py and experiments/p3d/test_harmonic.py",
        interaction="experiments/p3d/design-review/point-history.png and experiments/p3d/design-review/frequency-response.png and experiments/p3d/design-review/frequency-phase.png and experiments/p3d/design-review/pressure-phasor.png",
        limitation="Saved line profiles use distance. A fixed coordinate can use archived time or frequency. Time and frequency plots "
                   "link the numerical table, cursor and original graphics frame. Missing samples are gaps. Complete time "
                   "histories include trapezoidal integration over saved times. Acoustic and structural frequency histories support component-first complex interpolation, phase, RMS and polar phasor views. Parameter-response and global plots remain open.")
    for key in ("node:ht.solid", "feature:ht.solid"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_conductivity.py"
        row["limitation"] += " Temperature-table conductivity and heat capacity qualified on a stationary wall and transient uniformly heated solid."
    rows["node:material"]["limitation"] += " Constants can be compared on shared property rows with both sources retained."
    for key in ("node:spf.inlet", "feature:spf.inlet"):
        row = rows[key]
        row["implementation"] += ["web/src/InletTurbulence.tsx", "studio/core/backends/openfoam/case.py"]
        row["scientific"] += " and tests/test_openfoam_complete.py::test_ras_distinguishes_wetted_edges_and_inlet_overrides"
        row["limitation"] += (" Foundation RANS supports inherited or inlet-specific hydraulic lengths, viscosity ratios "
                              "and prescribed k–ε or k–ω. Viscosity-ratio initialization uses the molecular viscosity "
                              "and the inlet speed. Connected coplanar patches assigned to one inlet share the wetted hydraulic "
                              "opening. Axisymmetric RANS and external-flow benchmarks remain open.")
    rows["register:L8"].update(
        state="Partially qualified", ui="Results > Coordinate probe or line profile > Engineering Analysis",
        implementation=["studio/engineering/fields.py", "studio/engineering/analyses.py",
                        "web/src/SpatialProbe.tsx", "web/src/AnalysisWorkbench.tsx", "web/src/ScientificChart.tsx"],
        scientific="experiments/p3b2/test_science.py::test_native and the two archived load cases of the stationary 3D bar",
        interaction="experiments/p3d/design-review/results-analysis.png",
        limitation="Named coordinate probes and straight profiles use native interpolation with compatible-solution comparison. "
                   "Complete time histories and sampled line profiles include integral, mean, RMS and standard deviation. Profile differences require complete shared coverage for these totals. Viewport-click probes, face and integration-point sources remain open.")
    rows["register:L9"]["implementation"] += ["studio/engineering/analyses.py", "web/src/analysisReport.ts"]
    rows["register:L9"]["limitation"] += " Native cell queries can be named, reopened and reported with archive provenance."
    for step in ("time", "freq", "eigen"):
        row = rows["node:study."+step]
        row["implementation"] += ["studio/engineering/science.py", "web/src/OutputSchedule.tsx"]
        row["limitation"] += " Study shows the committed schedule and a submitted run retains its schedule."
    rows["register:M3"]["limitation"] += (" Corner edge ratio adds range, median, P95 and undefined count. "
        "OpenFOAM archives add cell measure range, native edge ratio distributions, worst cell location and "
        "global checkMesh diagnostics. Native archived connectivity also supports internal-face angle and skewness "
        "distributions, with adjacent cell IDs and a worst-face location. Planar measures omit extrusion thickness. "
        "Boundary skewness and owner alignment exclude empty extrusion caps. Spatial isolation remains open.")
    rows["file:tools/dev_manager.py"].update(
        ui="Projects, Jobs, Tutorials, Connections, Solvers, Updates and Settings",
        implementation=["tools/dev_manager.py", "tools/dev_host.py", "studio/engineering/jobs.py",
                        "studio/engineering/job_supervisor.py", "studio/engineering/project_preview.py"],
        scientific="experiments/p3d/test_job_supervision.py",
        interaction="experiments/p3b2/workflow/manager_smoke.py and experiments/p3d/design-review/manager-project-gallery.png "
                    "and experiments/p3d/design-review/tutorial-species-decay.png and experiments/p3d/design-review/manager-trash-batch-outcomes.png",
        limitation="Jobs across saved workstation profiles. Durable stop and verified force termination of Linux processes, "
                   "including descendants in a separate session. Mixed terminal histories are purge-eligible with valid "
                   "integrity and leases. Batch actions retain each confirmed outcome, host refusal or unconfirmed reply through refresh. "
                   "Early legacy attempts without a verified supervisor cannot be force-terminated. "
                   "Retry checks the original attempt, released lease, current revision and resolved execution settings. "
                   "Table and Gallery share the catalogue, filter and selection. The persisted offline catalogue shows last known status and native CAD thumbnails. "
                   "Offline gallery separates verification from editable engineering lessons with preset views for the heat sink, bracket, silencer, copper link, shielded bushing, distributor, folded LED guide and interdigitated cell. "
                   "Physical Windows/SSH and MPI acceptance remain open.")



def record_native_mpi_recovery(rows):
    scientific = "experiments/p3d/test_job_supervision.py::test_terminate_stalled_foundation_mpi_and_retry"
    for key in ("file:tools/dev_manager.py", "file:tools/dev_host.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "tools/dev_host.py", "studio/engineering/jobs.py", "studio/engineering/job_supervisor.py"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), scientific)))
        earlier = (row.get("limitation") or "").replace("Physical Windows/SSH and MPI acceptance remain open.",
                                                       "Physical Windows/SSH acceptance remains open.")
        row["limitation"] = earlier + (
            " The real local Foundation 13 MPI replay stops and force-terminates the verified two-rank tree "
            "through Manager after project closure. A separate mesh completes, and Retry seals three frames "
            "from the original revision in a new two-rank run. The test induces an owned native stall.")



def record_archived_reports(rows):
    for key, paths, tests, image in (
        ("register:M3", ["studio/engineering/cell_results.py", "web/src/CellEvaluation.tsx"],
         "tests/test_openfoam_complete.py", "openfoam-boundary-faces"),
        ("register:L8", ["web/src/analysisReport.ts"], "experiments/p3d/test_transport_time.py", "time-statistics"),
        ("file:tools/dev_manager.py", ["tools/tutorial_models.py", "web/src/tutorialAnalysis.ts", "tools/review_updates.py"],
         "experiments/p3d/test_engineering_tutorials.py and tests/test_review_updates.py", "engineering-gallery"),
        ("node:optics.detector", ["web/src/ArchivedReport.tsx"], "web/src/opticalGrid.test.mjs", "detector-spectrum"),
    ):
        row = rows[key]
        row["implementation"] += paths
        row["scientific"] += " and " + tests
        row["interaction"] += " and experiments/p3d/design-review/" + image + ".png"
    rows["register:L8"]["interaction"] += " and experiments/p3d/design-review/line-statistics.png"
    for key in ("node:results.particles", "node:particle.outlet", "node:results.dose"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/dose.py", "web/src/ParticleDose.tsx", "web/src/particleDistribution.ts"]
        row["scientific"] += " and experiments/p3d/test_particle_dose.py and web/src/particleDistribution.test.mjs"
        row["interaction"] += " and experiments/p3d/design-review/outlet-history.png"
    rows["node:results.dose"]["ui"] += " and Results > Particle radiant exposure"
    for name in ("register:O7", "register:O6"):
        source = rows["node:results.dose" if name == "register:O7" else "node:results.particles"]
        rows[name].update({field: source[field] for field in
            ("state", "ui", "implementation", "scientific", "interaction", "limitation")})
    for key in ("node:dset.optical", "node:raytrace.plot", "node:raytrace.report", "node:results.optical", "register:O4"):
        rows[key].update(state="Partially qualified", ui="Results > Optical report",
            implementation=["studio/core/optics.py", "studio/engineering/optical.py", "web/src/ArchivedReport.tsx",
                            "web/src/OpticalVolume.tsx", "web/src/opticalGrid.ts"],
            scientific="experiments/p3d/test_optical.py and web/src/opticalGrid.test.mjs",
            interaction="experiments/p3d/design-review/optical-section.png and experiments/p3d/design-review/detector-spectrum.png and experiments/p3d/design-review/led-profile.png and experiments/p3d/design-review/optical-power.png",
            limitation="Independent voxel averages, orthogonal sections, coordinate profiles, absorbed power by slab, spectral detector ratios and CSV. Ray paths, arbitrary planes and surface maps remain open.")
    for key in ("file:app/core/photochemistry.py", "register:O8"):
        rows[key].update(state="Partially qualified", ui="Optical report > Analyze photochemistry",
            implementation=["studio/core/photochemistry.py", "studio/engineering/optical.py",
                            "studio/engineering/analyses.py", "web/src/PhotochemicalForm.tsx"],
            scientific="experiments/p3d/test_optical.py::test_two_lines and tests/test_photochemistry.py",
            interaction="experiments/p3d/design-review/photochemistry.png",
            limitation="Fixed-field amounts over the full measurement grid with explicit quantum yield and species absorption share. Surface and general spectral response workflows remain open.")



def record_integration(rows):
    common = dict(state="Partially qualified", ui="Results > Locate extrema > Integral and mean",
                  implementation=["studio/engineering/analyses.py", "studio/engineering/fields.py",
                                  "studio/core/results.py", "web/src/IntegralForm.tsx"],
                  scientific="experiments/p3d/test_electrical.py::test_coaxial",
                  interaction="experiments/p3d/design-review/boundary-integral.png",
                  limitation="Integrate an archived nodal quantity on selected mesh domains or boundaries, including optional axisymmetric revolution. Arbitrary expression lists and side-specific interface integration remain open.")
    for key in ("node:eval.avg", "node:eval.volint", "node:eval.surfint"):
        rows[key].update(common)
    row = rows["register:L9"]
    row["implementation"].extend(path for path in common["implementation"] if path not in row["implementation"])
    row["scientific"] += " and " + common["scientific"]
    row["interaction"] += " and " + common["interaction"]
    row["limitation"] += " " + common["limitation"]


def record_playback(rows):
    for key in ("register:L12", "node:export.anim"):
        rows[key].update(
            state="Partially qualified", ui="Results > Saved frames > Export animation",
            implementation=["web/src/FramePlayer.tsx", "web/src/seriesPlayback.ts", "web/src/Viewport.tsx",
                            "web/src/render.worker.ts", "web/src/animationPng.ts", "web/src/figureExport.ts"],
            scientific="web/src/seriesPlayback.test.mjs and web/src/animationPng.test.mjs",
            interaction=("experiments/p3d/design-review/time-playback.png and frequency-playback.png, "
                         "animation-clip-options.png, transient-engineering-scale.png and transient-engineering-figure.png"),
            limitation="APNG uses the graphics view size with a saved frame range, stride and uniform or simulation-proportional timing. "
                       "The player uses one engineering time unit and scalar unit per sequence. Metadata retains the SI source, "
                       "display scale, exact frame checksums and dwell times. Arbitrary dimensions, automatic deformation scaling "
                       "and video codecs remain open.")


def record_conforming_electrical(rows):
    for key in ("register:P4", "node:es.ccm", "feature:es.ccm", "node:ec.cc", "feature:ec.cc"):
        rows[key].update(
            state="Partially qualified", ui="Physics > Electrostatics or Electric Currents > Materials > Stationary",
            implementation=["studio/engineering/science.py", "studio/engineering/formulations.py",
                            "studio/engineering/native.py", "web/src/Science.tsx"],
            scientific="experiments/p3d/test_electrical.py",
            interaction="experiments/p3d/design-review/layered-capacitance.png and experiments/p3d/design-review/layered-conduction.png",
            limitation="Connected conforming layers with scalar isotropic permittivity or conductivity from assigned materials. "
                       "No contact impedance or separate equation-level material overrides. Infinity is single-domain. "
                       "Circuit and magnetic features require their own qualification.")


def record_optical_surfaces(rows):
    keys = ("node:dset.optical", "node:raytrace.plot", "node:raytrace.report", "node:results.optical", "register:O4")
    for key in keys:
        row = rows[key]
        row["implementation"] += ["web/scene.py", "web/src/OpticalSurface.tsx", "web/src/scene.ts", "web/src/Viewport.tsx"]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_offset_light_guide"
        row["interaction"] += " and experiments/p3d/design-review/led-ray.png and experiments/p3d/design-review/led-absorption.png"
        row["limitation"] = ("Orthogonal voxel sections, coordinate profiles and absorbed power, spectral detector ratios, "
                             "exterior triangle maps and sample histories from the first active band. "
                             "Arbitrary planes, interior flux maps and ray sequence ranking remain open.")
    for key in ("file:app/ui/optical_line_profile.py", "file:app/ui/optical_volume.py", "file:app/ui/ray_optics.py"):
        source = rows["register:O4"]
        rows[key].update({field: source[field] for field in
                          ("state", "ui", "implementation", "scientific", "interaction", "limitation")})


def record_polar_profiles(rows):
    for key in ("node:pgpolar", "node:plot.polar"):
        rows[key].update(
            state="Partially qualified", ui="Results > Engineering Analysis > Circle or arc",
            implementation=["studio/engineering/analyses.py", "studio/engineering/fields.py",
                            "web/src/AnalysisWorkbench.tsx", "web/src/PolarResponse.tsx", "web/src/phasorPlot.ts"],
            scientific="experiments/p3d/test_electrical.py::test_layered_electrical and web/src/phasorPlot.test.mjs",
            interaction="experiments/p3d/design-review/circular-profile.png and experiments/p3d/design-review/arc-gap.png",
            limitation="Cartesian circular profiles support angular and arc length graphs. Polar radius represents one "
                       "nonnegative sampled field. No free expressions, arbitrary local planes or radiation patterns.")
    source = rows["node:plot.polar"]
    row = rows["register:L10"]
    row["implementation"].extend(path for path in source["implementation"] if path not in row["implementation"])
    for field in ("interaction", "scientific"):
        row[field] += " and " + source[field]
    row["limitation"] += " " + source["limitation"]


def record_comb_cell(rows):
    for key in ("node:cd.es", "feature:cd.es"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_interdigitated_cell"
        row["interaction"] += " and experiments/p3d/design-review/cell-profile.png"
        row["limitation"] += " Planar currents are per metre of depth. The total current input assumes one metre."
    rows["file:tools/dev_manager.py"]["interaction"] += " and experiments/p3d/design-review/cell-gallery.png"


def record_exterior_pressure(rows):
    for prefix in ("node:", "feature:"):
        for name in ("acpr.efc", "acpr.swr"):
            row = rows[prefix + name]
            row["implementation"] += ["studio/engineering/fields.py", "studio/engineering/analyses.py", "web/src/PolarResponse.tsx"]
            row["interaction"] += " and experiments/p3d/design-review/acoustic-pattern.png"
            row["limitation"] = row["limitation"].replace("Directivity pending.",
                "Finite-distance magnitude patterns, without a far-field extrapolation or a directivity index.")


def record_directivity(rows):
    for name, action, image in (("directivity", "Directivity map", "directivity-map"),
                                ("radiation", "Plot exterior pattern", "acoustic-pattern")):
        rows["node:plot." + name].update(
            state="Partially qualified", ui="Results > Exterior Field Calculation > " + action,
            implementation=["studio/engineering/fields.py", "studio/core/acoustics.py",
                            "web/src/Dataset.tsx", "web/src/DirectivityMap.tsx", "web/src/PolarResponse.tsx"],
            scientific="experiments/p3d/test_sphere.py", interaction=f"experiments/p3d/design-review/{image}.png",
            limitation="Finite-distance pressure on a circular arc outside a closed spherical 3D radiation surface. No far-field extrapolation, arbitrary expressions or solid-angle directivity index.")
    row = rows["node:physics.acpr"]
    row["limitation"] = row["limitation"].replace("Directivity pending.", "Finite-radius angular spectra on a closed spherical boundary.")


def record_surface_probe(rows):
    rows["node:probe.point"].update(
        state="Partially qualified", ui="Results > Probe surface > Open point analysis",
        implementation=["web/src/Viewport.tsx", "web/src/selection.ts", "web/src/render.worker.ts",
                        "web/src/AnalysisWorkbench.tsx", "studio/engineering/fields.py"],
        scientific="experiments/p3d/test_nodal.py", interaction="experiments/p3d/design-review/probe-line.png",
        limitation="Archived evaluated nodal quantities in Cartesian metres. Display estimates are linear. Arbitrary point expressions and monitoring during a solve remain open.")


def record_extrema(rows):
    for key, end in (("node:eval.min", "minimum"), ("node:eval.max", "maximum")):
        rows[key].update(state="Partially qualified", ui="Results > Fields and probes > Show " + end,
                         implementation=["studio/engineering/fields.py", "web/src/Dataset.tsx", "web/src/Viewport.tsx",
                                         "web/src/render.worker.ts"],
                         scientific="experiments/p3d/test_nodal.py",
                         interaction=f"experiments/p3d/design-review/focus-{end}.png",
                         limitation="First extremal node of a native or derived nodal quantity. Projected on the original frame. Arbitrary expression lists and subdomain selections remain open.")



def record_grouped_nodal_integrals(rows):
    for key in ("node:eval.avg", "node:eval.volint", "node:eval.surfint", "node:results.derived", "register:L9"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/analyses.py", "studio/engineering/fields.py",
            "web/src/AnalysisWorkbench.tsx", "web/src/IntegralForm.tsx", "web/src/analysisReport.ts"]))
        row["scientific"] = " and ".join(filter(None, (row["scientific"],
            "experiments/p3d/test_transport_time.py::test_transport[tds]")))
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-nodal-expressions-group.png")))
        row["limitation"] = row["limitation"].replace("Arbitrary expression lists and side-specific interface integration remain open.",
                                                      "Side-specific interface integration remains open.")
        row["limitation"] += (" Two to eight dimensional expressions share one nodal selection and one saved frame. "
                              "Each row retains input and evaluated-array checksums. A copy can use another frame or "
                              "a comparable solution at the same coordinate on the study axis. Explicit entity "
                              "lists require the same mesh. Grouped reductions across a frame history remain open.")


def record_grouped_nodal_histories(rows):
    for key in ("node:eval.avg", "node:eval.volint", "node:eval.surfint", "node:results.derived", "register:L9"):
        row = rows[key]
        row["interaction"] += (" and experiments/p3d/design-review/p3d-expression-history-time.png and "
                               "experiments/p3d/design-review/p3d-expression-history-freq.png")
        row["limitation"] = row["limitation"].replace(
            "Grouped reductions across a frame history remain open.",
            "Grouped histories use the same selection and mesh over saved time or frequency frames. "
            "The chart selects one expression and its units. Export retains both reductions and every formula's input "
            "and evaluated-array checksums for each frame. Moving meshes and outward vector flux are outside this route.")


def record_nodal_distribution(rows):
    for key in ("node:eval.avg", "register:L9"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "web/src/NodeDistribution.tsx", "studio/engineering/spatial_distribution.py"]
        row["scientific"] += " and experiments/p3d/test_node_distribution.py"
        row["interaction"] += (" and experiments/p3d/design-review/nodal-histogram.png and experiments/p3d/design-review/spatial-distribution.png "
                               "and experiments/p3d/design-review/revolved-distribution.png")
        row["limitation"] += (" Distribution supports equal node weights or geometric measures on selected fixed Cartesian and meridional domains. "
                              "Spatial statistics are exact for the linear interpolant on the displayed triangles or tetrahedra, "
                              "with piecewise-linear approximation on quadratic elements. Meridional moments, percentiles "
                              "and threshold volumes use the full revolution with 2πr weighting.")


def record_bend(rows):
    for key in ("node:results.particles", "node:particle.wall", "node:particle.outlet", "register:O6",
                "node:physics.spf", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "tools/tutorial_models.py", "studio/engineering/fields.py", "web/src/ParticleResults.tsx"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_offset_bend"
        row["interaction"] += " and experiments/p3d/design-review/bend-wall.png"
        row["limitation"] += " The offset duct compares nine midplane samples with passive trajectories at the same injection points."


def record_cold_plate(rows):
    row = rows["node:mp.nitf"]
    row["implementation"] = [*row["implementation"], "studio/engineering/fields.py",
                             "web/src/IntegralForm.tsx", "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]
    row["scientific"] += (" and experiments/p3d/test_engineering_tutorials.py::test_cold_plate"
                          " and experiments/p3d/test_port_temperature.py")
    row["interaction"] += " and experiments/p3d/design-review/cold-plate-port.png"
    row["limitation"] = ("Stationary 3D flow in one fluid domain including forced cooling around heated fins. "
                         "Optional Boussinesq with −Z gravity. No conjugate heat transfer. "
                         "Mixed temperatures use constant fluid properties and triangular faces on an outer supporting plane.")


def record_result_figure(rows):
    path = "experiments/p3d/design-review/scientific-figure.png"
    row = rows["node:results"]
    row["implementation"].append("web/src/figureExport.ts")
    row["interaction"] += " and " + path
    rows["node:results.export"].update(
        state="Partially qualified", ui="Results > Graphics options > Export figure PNG",
        scientific="Chromium comparison of raw and annotated PNGs from the same archived dynamic-pressure cut",
        interaction=path, implementation=["web/src/Viewport.tsx", "web/src/figureExport.ts"],
        limitation="Annotated PNG exports use the rendered scalar range, units, view geometry and sealed source identity. "
                   "The figure path exports the current view. Other legacy graphic export types remain open.")


def record_project_report(rows):
    rows["node:export.report"].update(
        state="Partially qualified", ui="Results > Engineering Analysis > Saved analyses > Project reports",
        scientific="experiments/p3d/test_reports.py",
        interaction="experiments/p3d/design-review/project-report.png",
        implementation=["studio/engineering/reports.py", "studio/engineering/service.py",
                        "web/src/ProjectReports.tsx", "web/src/analysisReport.ts"],
        limitation="Project reports retain ordered snapshots of up to twelve saved analyses. "
                   "HTML includes evaluated archive data, method, units and original source identity. "
                   "Report version history and embedded figures remain open.")


def record_free_surface_tank(rows):
    for key in ("node:physics.spf", "node:study.time", "node:results", "node:spf.outlet",
                "file:app/core/backends/openfoam/runner.py"):
        row = rows[key]
        row["implementation"] += ["studio/core/backends/openfoam/vof.py", "web/src/FreeSurfaceResults.tsx"]
        row["scientific"] += (" and experiments/p3d/test_foam.py::test_foundation_free_surface_tank "
                              "and experiments/p3d/test_foam.py::test_foundation_atmospheric_tank")
        row["interaction"] += (" and experiments/p3d/design-review/free-surface-study.png and free-surface-results.png "
                               "and tank-vent.png")
        row["limitation"] += (" Foundation 14 runs two immiscible phases in a fixed planar rectangular tank with "
                              "impermeable walls. Native phase fractions give liquid volume per unit depth and centroid histories. "
                              "An optional static-pressure opening on the top edge archives liquid and gas inflow and outflow "
                              "at retained outputs. Further open boundary conditions, overflow qualification, moving meshes, "
                              "turbulence, 3D and parallel phase transport remain open.")
    row = rows["register:L9"]
    row["scientific"] += " and experiments/p3d/test_foam.py::test_foundation_free_surface_tank"
    row["interaction"] += " and experiments/p3d/design-review/free-surface-native-cells.png"
    row["limitation"] += (" Foundation 14 planar two-phase archives add the original liquid fraction and mixture density "
                          "for cell maps, area distributions, integrals and local dynamic pressure. Time-weighted statistics "
                          "can map the fraction over a window of retained native cell outputs.")
    row["interaction"] += " and experiments/p3d/design-review/tank-depth.png"
    row["limitation"] += (" The equivalent-depth profile integrates complete native columns over vertical strips "
                          "with distance, liquid area and original fraction checksums in the CSV.")


def record_tank_release_lesson(rows):
    row = rows["file:tools/dev_manager.py"]
    row["implementation"] = list(dict.fromkeys([*row["implementation"], "tools/tutorial_models.py"]))
    row["scientific"] += " and experiments/p3d/test_foam.py::test_foundation_free_surface_tank"
    row["interaction"] += " and experiments/p3d/design-review/tank-release-gallery.png and tank-release-tutorial.png"
    row["limitation"] += (" The editable water-release lesson checks the liquid area and centroid through 150 ms. "
                          "A full-width fill uses the same mesh to check hydrostatic pressure. "
                          "The Manager thumbnail comes from the exact native cell archive.")


def record_harmonic_sections(rows):
    for key in ("node:study.freq", "node:solid.damp", "feature:solid.damp", "register:L10"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(
            [*row["implementation"], "studio/engineering/harmonic.py", "studio/engineering/strain.py"]))
        row["scientific"] += (" and experiments/p3d/test_harmonic.py::test_harmonic_section "
                              "and experiments/p3d/test_harmonic.py::test_harmonic_section_constitutive_recovery")
        row["interaction"] += " and experiments/p3d/design-review/section-harmonic.png"
        row["limitation"] += (" Fixed plane-stress, plane-strain and axisymmetric sections support native harmonic "
                              "solution and Rayleigh damping. Displacement, velocity and acceleration are available as "
                              "complex fields. Single-domain isotropic elastic stress includes the section constitutive relation "
                              "and the hoop strain in axisymmetry. The recovered stress excludes the viscous contribution.")


def record_section_modes(rows):
    for key in ("node:study.eigen", "node:physics.solid"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/fields.py",
                                                   "web/src/PlotControls.tsx"]))
        row["scientific"] += " and experiments/p3d/test_modal.py::test_section_modes"
        row["interaction"] += " and experiments/p3d/design-review/section-modes.png"
        row["limitation"] += (" Fixed planar and axisymmetric sections support unloaded modes. The latter are uniform "
                              "around the axis. Saved modal and harmonic vectors in both geometries support in-plane deformation, "
                              "with the original field values and arbitrary mode normalization retained.")


def record_planar_stability(rows):
    row = rows["node:study.eigen"]
    row["scientific"] += " and experiments/p3d/test_modal.py::test_planar_prestress_and_buckling"
    row["interaction"] += " and experiments/p3d/design-review/planar-buckling.png"
    row["limitation"] += (" Planar Cartesian small-strain sections support prestressed eigenfrequencies and linear "
                          "buckling under boundary loads. The compressed plane-stress cantilever reuses its mesh "
                          "and reports either hertz or the dimensionless load factor in the original mode archive.")


def record_prescribed_motion(rows):
    for key in ("node:solid.disp", "feature:solid.disp", "node:study.time"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_dynamics.py::test_section_prescribed_motion"
        row["interaction"] += " and experiments/p3d/design-review/prescribed-motion.png"
        row["limitation"] += (" Native Bossak studies accept independent time tables for prescribed displacement components. "
                              "The planar and axisymmetric axial-drive checks compare imposed boundary motion and the "
                              "delayed interior wave. Results retains each submitted table in SI.")


def record_structural_body_force(rows):
    for key in ("node:solid.bodyload", "feature:solid.bodyload", "node:study.time"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_dynamics.py::test_section_body_force_table"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/body-force-schedule.png")
        row["limitation"] += (" Native time-dependent elasticity accepts domain body-force density tables. "
                              "An axisymmetric rod recovers the analytical free-end acceleration response. "
                              "Results retains the original SI table and domain scope.")


def record_spatial_free_surface(rows):
    for key in ("node:physics.spf", "node:study.time", "node:results", "node:spf.outlet",
                "file:app/core/backends/openfoam/runner.py", "register:L9"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_foam.py::test_foundation_spatial_free_surface_tank"
        row["interaction"] += " and experiments/p3d/design-review/spatial-vof-cut.png and spatial-vof-cells.png"
        row["limitation"] = row["limitation"].replace("turbulence, 3D and parallel phase transport",
                                                       "turbulence and parallel phase transport")
        row["limitation"] += (" Foundation 14 also solves and archives a three-dimensional rectangular tank on "
                              "native hexahedra. Results retains liquid volume, three centroid coordinates and "
                              "volumetric phase rates at the optional atmospheric opening. The exact native cell "
                              "section and the interpolated nodal section each retain the original source.")


def record_parallel_free_surface(rows):
    for key in ("node:physics.spf", "node:study.time", "node:results", "node:spf.outlet",
                "file:app/core/backends/openfoam/runner.py", "register:L9"):
        row = rows[key]
        row["interaction"] += (" and experiments/p3d/design-review/spatial-vof-mpi-study.png "
                               "and spatial-vof-mpi-vent.png")
        row["limitation"] = row["limitation"].replace(
            "turbulence and parallel phase transport remain open.", "and turbulence remain open.")
        row["limitation"] += (" Study configures the MPI process count for Foundation 14 tanks. "
                              "Two processes were qualified in a vented spatial collapse. The reconstructed "
                              "native cell and patch face histories agree with the archived results and SI exports.")


def record_spherical_liquid_drop(rows):
    for key in ("node:physics.spf", "node:study.time", "node:results", "register:L9",
                "file:app/core/backends/openfoam/runner.py"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_foam.py::test_foundation_spherical_capillary_drop"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-spherical-drop-study.png "
                               "and p3d-spherical-drop-results.png and p3d-spherical-drop-cut.png")
        row["limitation"] += (" A spherical initial liquid region can be placed inside a fixed spatial tank. "
                              "The sealed native history gives the signed phase pressure difference, peak cell speed, "
                              "and the Laplace reference for a zero-gravity closed tank. The 32-cubed control keeps "
                              "liquid volume within 4e-9 relative and retains 16 to 18% pressure bias and parasitic "
                              "currents. Accurate static capillary equilibrium and wetting are still open.")


def record_hexahedral_volume(rows):
    row = rows["node:plot.volume"]
    row["scientific"] += " and experiments/p3d/test_plots.py::test_hexahedral_volume_samples_nodal_values_and_masks_the_gap"
    row["interaction"] += (" and experiments/p3d/design-review/spatial-vof-volume-compact.png "
                           "and spatial-vof-volume-figure.png")
    row["limitation"] = row["limitation"].replace("fixed tetrahedral solution", "fixed tetrahedral or linear hexahedral solution")
    row["limitation"] += (" OpenFOAM block mesh volumes use the same linear subcells as the nodal cuts. "
                          "Volume settings and PNG exports retain the archived dataset and output time.")


def record_conforming_openfoam_domains(rows):
    for key in ("node:physics.spf", "node:study.time", "node:results.derived",
                "file:app/core/backends/openfoam/runner.py", "register:L9", "register:M3"):
        row = rows[key]
        row["implementation"] += ["studio/core/backends/openfoam/tetra.py", "web/src/DomainFlow.tsx"]
        row["scientific"] += " and experiments/p3d/test_foam.py::test_foundation_conforming_spatial_flow_domains"
        row["interaction"] += (" and experiments/p3d/design-review/conforming-flow-domains.png "
                               "and conforming-flow-transient.png")
        row["limitation"] += (" Conforming 3D single-phase flow preserves the Gmsh domains as cell zones with "
                              "shared native internal faces. Stationary Foundation 14 and transient Foundation 13 "
                              "runs on two MPI processes preserve signed domain-pair flow and archive the final exact "
                              "face flux values. This route uses one fluid law. Nonconforming coupling, baffles and "
                              "multiple fluids remain open.")


def record_species_conversion(rows):
    for key in ("node:physics.tds", "node:tds.reac", "feature:tds.reac", "node:study.time",
                "node:results.derived"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/native.py", "web/src/SpeciesConversion.tsx"]
        row["scientific"] += (" and experiments/p3d/test_species.py::test_first_order_conversion_of_two_dissolved_species "
                              "and test_stationary_spatial_species_conversion")
        row["interaction"] += (" and experiments/p3d/design-review/species-conversion-input.png "
                               "and species-conversion-result.png")
        row["limitation"] += (" A single first-order reaction converts c into c2 at equal molar rates in a fixed planar "
                              "or spatial domain. The native Galerkin sink and SUPG source use the same rate and the "
                              "precursor field at the current step. Results supplies the integrated amounts, "
                              "conversion rate and both field checksums. Moving domains, flow coupling and nonlinear "
                              "reaction networks remain open.")


def record_tracer_conversion_lesson(rows):
    row = rows["file:tools/dev_manager.py"]
    row["scientific"] += " and experiments/p3d/test_species.py::test_stationary_spatial_species_conversion"
    row["interaction"] += (" and experiments/p3d/design-review/tracer-conversion-gallery.png "
                           "and tracer-conversion-tutorial.png")
    row["limitation"] += (" The editable diffusion-cell lesson compares two first-order conversion rates on one native mesh. "
                          "Its gallery image and the two centreline profiles come from the verified fields.")


def record_vented_source_cavity_lesson(rows):
    row = rows["file:tools/dev_manager.py"]
    row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_vented_source_cavity"
    row["interaction"] += (" and experiments/p3d/design-review/vented-source-cavity-gallery.png "
                           "and vented-source-cavity-probes.png and vented-source-cavity-balance.png")
    row["limitation"] += (" The editable acoustic chamber compares volume injection, damping and vent loading across "
                          "five frequencies. The guide links the original pressure probes and per-depth power balance.")


def record_waisted_elastomer_lesson(rows):
    row = rows["file:tools/dev_manager.py"]
    row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_waisted_elastomer_bushing"
    row["interaction"] += (" and experiments/p3d/design-review/p3d-elastomer-bushing-gallery.png "
                           "and p3d-elastomer-bushing-profile.png and p3d-elastomer-bushing-reaction.png")
    row["limitation"] += (" The editable axisymmetric bushing compares two compressive tractions and full-revolution "
                          "support reactions on the same mesh. Its native results include the load increments and "
                          "the signed radial displacement along the waist.")


def record_domain_flow_history(rows):
    for key in ("node:results.derived", "node:study.time", "register:L9"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/foam_flow.py", "web/src/AnalysisWorkbench.tsx"]
        row["interaction"] += " and experiments/p3d/design-review/domain-flow-history.png"
        row["limitation"] += (" Engineering Analysis saves net or directional native flow across a selected pair of "
                              "conforming domains over the retained output times. CSV carries the original face flux "
                              "and history checksums. The visual cursor reopens the selected archived field frame.")


def record_pde_domain_coefficients(rows):
    for key in ("node:physics.pde", "node:pde.cfeq", "feature:pde.cfeq", "node:study.time"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/science.py", "studio/core/physics.py", "web/src/Science.tsx"]
        row["scientific"] += " and experiments/p3d/test_pde.py::test_coefficient_domains_keep_value_and_normal_flux_continuous"
        row["interaction"] += " and experiments/p3d/design-review/pde-domains-input.png and pde-domains-profile.png"
        row["limitation"] += (" Conforming planar, meridional and spatial ModelPDE regions can override the default "
                              "diffusion, reaction, source, time derivative and convection coefficients on named or explicit domains. "
                              "The scalar and diffusive flux are continuous in the manufactured layered controls. "
                              "Meridional transient coefficients use the full radial weight. Coupled PDE systems and "
                              "nonconforming interfaces remain open.")


def record_pde_diffusive_flux(rows):
    for key in ("node:physics.pde", "node:pde.cfeq", "feature:pde.cfeq", "node:results.derived"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/native.py", "studio/engineering/thermal.py", "web/src/PdeDiffusion.tsx"]
        row["scientific"] += " and experiments/p3d/test_pde.py::test_coefficient_domains_keep_value_and_normal_flux_continuous"
        row["interaction"] += " and experiments/p3d/design-review/pde-diffusive-flux.png"
        row["limitation"] += (" Stationary simplex scalar fields include one-sided diffusive rates weighted by the "
                              "domain coefficient. Results retains the original field checksum and integrates "
                              "planar sections per unit depth and meridians over the full revolution.")


def record_acoustic_monopoles(rows):
    scientific = "experiments/p3d/test_acoustics.py::test_monopole_sources_preserve_closed_cavity_phasor"
    interaction = ("experiments/p3d/design-review/monopole-cavity-input.png and "
                   "experiments/p3d/design-review/monopole-cavity-result.png")
    scope = ("Frequency-domain monopole sources prescribe the signed peak volume injection per fluid volume "
             "with the exp(+iωt) convention. Elmer uses the corresponding real and imaginary pressure forcing "
             "in each domain. Results archives active and reactive source work from each original pressure phasor. "
             "The spatial damped cavity and the lossless layered meridian match closed-cavity analytical pressure and power.")
    implementation = ["studio/core/physics.py", "studio/engineering/science.py",
                      "studio/engineering/acoustic_power.py", "web/src/Science.tsx"]
    for key in ("node:acpr.src", "feature:acpr.src"):
        rows.setdefault(key, {}).update(state="Partially qualified", ui="Physics > Monopole Domain Source",
                                        implementation=implementation, scientific=scientific, interaction=interaction,
                                        limitation=scope)
    for key in ("node:physics.acpr", "node:results.derived", "register:P7"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], *implementation]))
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + interaction
        row["limitation"] += " " + scope


def record_acoustic_source_spectra(rows):
    for key in ("node:acpr.src", "feature:acpr.src", "node:results.derived", "register:P7"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "web/src/AnalysisWorkbench.tsx"]))
        row["interaction"] += " and experiments/p3d/design-review/source-work-spectrum.png"
        row["limitation"] += (" Engineering Analysis saves active or reactive source work for a selected domain or all "
                              "sources. Each frequency retains the pressure field checksum and links to its archived output.")


def record_revolved_species_conversion(rows):
    for key in ("node:physics.tds", "node:tds.reac", "feature:tds.reac", "node:study.time", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_species.py::test_revolved_species_conversion"
        row["interaction"] += " and experiments/p3d/design-review/revolved-species-conversion-result.png"
        row["limitation"] += (" A fixed annular section supports stationary and BDF2 conversion with prescribed "
                              "velocity. Results conserves and displays full-revolution molar amounts and rates.")


def record_computed_species_conversion(rows):
    for key in ("node:physics.tds", "node:tds.reac", "feature:tds.reac", "node:physics.spf", "node:study.time"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_species.py::test_computed_flow_carries_converting_species"
        row["interaction"] += (" and experiments/p3d/design-review/computed-conversion-input.png "
                               "and computed-conversion-history.png")
        row["limitation"] = row["limitation"].replace(
            "Moving domains, flow coupling and nonlinear reaction networks remain open.",
            "Moving domains and nonlinear reaction networks remain open.")
        row["limitation"] += (" A fixed Elmer laminar or Stokes flow advects the precursor and product. "
                              "Stationary plug profiles qualify planar, meridional and spatial cases. "
                              "The annular BDF2 profiles use the original mesh and integrate full-revolution amounts.")


def record_transient_pde_diffusion(rows):
    for key in ("node:physics.pde", "node:pde.cfeq", "feature:pde.cfeq", "node:study.time", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_pde.py::test_transient_diffusive_flux_matches_axial_diffusion"
        row["interaction"] += " and experiments/p3d/design-review/transient-pde-flux.png"
        row["limitation"] += (" Time-dependent scalar simplex results archive outward diffusive rates at each retained field. "
                              "The stationary mesh-side map is reused over the fixed-mesh sequence. CSV carries the physical "
                              "time and scalar field checksum.")


def record_pde_diffusion_history(rows):
    for key in ("node:physics.pde", "node:study.time", "node:results.derived", "register:L9"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/pde_results.py", "web/src/AnalysisWorkbench.tsx"]
        row["interaction"] += " and experiments/p3d/design-review/pde-diffusion-history.png"
        row["limitation"] += (" Engineering Analysis saves the signed boundary-side or domain-net diffusive rate at "
                              "each archived time. The interval integral, per-frame scalar identity and physical units "
                              "are retained in CSV and linked to the original field.")


def record_pde_time_tables(rows):
    for key in ("node:pde.cfeq", "node:pde.dir", "feature:pde.dir", "node:pde.flux", "feature:pde.flux",
                "node:study.time"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_pde.py::test_scalar_pde_time_tables_in_annulus"
        row["interaction"] += " and experiments/p3d/design-review/scheduled-pde-input.png and scheduled-pde-result.png"
        row["limitation"] += (" Volume source, prescribed scalar, inward flux and Robin transfer admit independent "
                              "time tables covering the study. The native annulus verifies source and boundary budgets "
                              "and retains the submitted tables with their SI units and checksums.")


def record_finite_solid_sections(rows):
    for key in ("node:physics.solid", "node:solid.lemm", "feature:solid.lemm", "node:study.stationary"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_stretch.py::test_finite_extension_of_constrained_section"
        row["interaction"] += (" and experiments/p3d/design-review/finite-plane-stress-input.png "
                               "and finite-axisymmetric-input.png and finite-axisymmetric-result.png")
        row["limitation"] += (" Standalone stationary Saint Venant–Kirchhoff solids support plane strain, plane stress and "
                              "axisymmetry. The native extension controls retain the chosen finite kinematics and "
                              "Green–Lagrange strain on the original geometry.")


def record_finite_support_reactions(rows):
    for key in ("node:physics.solid", "node:solid.fixed", "node:solid.disp", "node:results.derived"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/traction.py", "web/src/Science.tsx"]
        row["scientific"] += (" and experiments/p3d/test_stretch.py::test_stretch and "
                              "experiments/p3d/test_stretch.py::test_finite_extension_of_constrained_section")
        row["interaction"] += (" and experiments/p3d/design-review/planar-support-reactions.png "
                               "and revolved-support-reactions.png")
        row["limitation"] += (" Native fixed and prescribed-displacement reactions cover stationary planar, "
                              "axisymmetric and spatial sections, including finite deformation. Planar forces and moments "
                              "are per depth. The revolved result reports axial force. Finite moments use deformed positions.")


def record_compressible_neo_hookean(rows):
    for key in ("node:physics.solid", "node:solid.lemm", "feature:solid.lemm", "node:study.stationary",
                "node:solid.bload", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_stretch.py::test_compressible_neo_hookean_affine_extension"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-neo-hookean-input.png "
                               "and p3d-neo-hookean-results.png and p3d-neo-hookean-stress.png")
        row["limitation"] += (" Standalone stationary finite elasticity admits the compressible neo-Hookean law "
                              "in 3D, plane strain and axisymmetry. The archived law accompanies the Cauchy "
                              "stress and native support reactions. A specified total force is applied over "
                              "the reference area. Mixed incompressibility, plane stress for this law and "
                              "the inelastic constitutive models remain open.")


def record_finite_load_continuation(rows):
    for key in ("node:physics.solid", "node:study.stationary", "node:solid.bload", "node:solid.disp",
                "node:results.derived"):
        row = rows[key]
        row["implementation"] += ["studio/core/study_runner.py", "web/src/SolverPanel.tsx"]
        row["scientific"] += " and experiments/p3d/test_stretch.py::test_compressible_neo_hookean_affine_extension"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-load-continuation-study.png "
                               "and p3d-load-continuation-results.png")
        row["limitation"] += (" Finite stationary standalone solids can increase mechanical loads and prescribed "
                              "motion in equal increments. Each step uses the previous converged native restart "
                              "on the same mesh. Results retains the full-load field and convergence history. "
                              "Adaptive increments and path-dependent material histories remain open.")


def record_finite_volume_ratio(rows):
    for key in ("node:physics.solid", "node:study.stationary", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/strain.py", "studio/engineering/fields.py", "web/src/Dataset.tsx"]))
        row["scientific"] += " and experiments/p3d/test_stretch.py"
        row["interaction"] += " and experiments/p3d/design-review/p3d-finite-volume-ratio.png"
        row["limitation"] += (" Archived stationary finite 3D, plane-strain and axisymmetric simplex solids expose "
                              "the recovered local volume ratio from physical displacement. Full thickness "
                              "kinematics for plane stress and multi-domain volume ratios remain open.")


def record_paired_electrical_contact(rows):
    for key in ("node:pair.identity", "node:geom.finalize", "node:physics.ec", "node:results.derived"):
        row = rows[key]
        row["implementation"] += ["studio/core/sif.py", "studio/engineering/electric.py", "web/src/Science.tsx"]
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_paired_electrical_contact_resistance"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-electrical-contact-editor.png "
                               "and p3d-electrical-contact-results.png")
        row["limitation"] += (" Stationary Electric Currents accepts complete rectangular faces and matching section "
                              "edges with constant areal contact resistance. Paired meshes retain independent "
                              "potentials and signed current with planar or full-revolution units. Interface power "
                              "and thermal coupling remain open.")
    row = rows["node:ec.ncd"]
    row["scientific"] += " and experiments/p3d/test_electrical.py::test_revolved_current_density_source"
    row["limitation"] = row["limitation"].replace("single planar domain", "planar slab or axisymmetric annulus")


def record_electrical_contact_power(rows):
    for key in ("node:pair.identity", "node:physics.ec", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_paired_electrical_contact_resistance"
        row["interaction"] += " and experiments/p3d/design-review/p3d-electrical-contact-power.png"
        row["limitation"] = row["limitation"].replace("Interface power and thermal coupling remain open.",
            "Results integrates local contact Joule loss from both archived meshes. Coupling that loss into heat transfer remains open.")


def record_axial_current_normalization(rows):
    for key in ("node:physics.ec", "node:pair.identity", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/current_scaling.py", "studio/core/study_runner.py", "studio/core/sif.py"]))
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_paired_electrical_contact_resistance[2Daxi]"
        row["interaction"] += " and experiments/p3d/design-review/p3d-portable-revolved-current.png"
        row["limitation"] += (" A native annular probe identifies per-radian versus full-revolution electric "
                              "current assembly before the paired-resistance solve. Both runtime conventions pass "
                              "the same full-revolution reference on the original mesh. Earlier archives use their "
                              "original solver input and native fields.")


def record_paired_joule_heating(rows):
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/science.py", "studio/engineering/native.py",
            "studio/engineering/thermal.py", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_joule_heating_through_paired_thermal_contact"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-paired-joule-editor.png, "
                               "p3d-paired-joule-bulk-results.png, p3d-paired-joule-contact-results.png, "
                               "p3d-paired-joule-startup-heat.png and p3d-paired-joule-startup-joint.png")
        row["limitation"] += (" Stationary and transient Joule heating work through matching contact sides with "
                              "continuous electric potential, independent meshes and optional areal thermal resistance. "
                              "Results integrates native Joule power by domain and reports heat transmitted at the "
                              "contact for each saved time. Coupling dissipation at a resistive electrical joint "
                              "into the heat equation remains open.")


def record_resistive_contact_joule_heat(rows):
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/contact_joule.py", "studio/core/study_runner.py", "studio/core/sif.py",
            "studio/engineering/native.py", "studio/engineering/science.py", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_joule_heating_through_paired_thermal_contact"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-resistive-joule-uniform.png and "
                               "experiments/p3d/design-review/p3d-resistive-joule-graded.png")
        row["limitation"] = row["limitation"].replace(
            "Coupling that loss into heat transfer remains open.",
            "Stationary planar Joule heating can deposit the loss into both solids.")
        row["limitation"] = row["limitation"].replace(
            "Coupling dissipation at a resistive electrical joint into the heat equation remains open.",
            "Positive electrical resistance is also supported in stationary serial planar contact heating.")
        row["limitation"] += (" Planar coordinate-dependent prescribed potential is evaluated by Elmer. "
                              "The staged electrical solve recovers the local squared voltage jump and the "
                              "heat equation receives equal shares on the independently meshed contact sides. "
                              "Conductivity is temperature-independent. Transient, revolved and spatial contact "
                              "heat deposition remain open.")


def record_revolved_contact_joule_heat(rows):
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_radial_resistive_contact_joule_heating"
        row["interaction"] += " and experiments/p3d/design-review/p3d-revolved-resistive-joule.png"
        row["limitation"] = row["limitation"].replace(
            "Transient, revolved and spatial contact heat deposition remain open.",
            "Transient and spatial contact heat deposition remain open.")
        row["limitation"] += (" Meridional contact heat uses the checked electrical angular normalization and "
                              "integrates the native voltage jump with the full revolution on both radial and axial "
                              "joints. Results gives contact power and the total exterior reaction in watts.")


def record_contact_heat_partition(rows):
    for key in ("node:pair.identity", "node:mp.jh", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/nodes.py", "studio/engineering/modeling.py", "web/src/CadStudio.tsx"]))
        row["interaction"] += (" and experiments/p3d/design-review/p3d-contact-partition-editor.png and "
                               "experiments/p3d/design-review/p3d-contact-partition-results.png")
        row["limitation"] = row["limitation"].replace(
            "heat equation receives equal shares on the independently meshed contact sides.",
            "heat equation receives prescribed shares on the independently meshed contact sides.")
        row["limitation"] += (" The source-side heat fraction defaults to one half and can be set from zero "
                              "to one. Results reports both applied heat rates and archives the selected fraction.")


def record_transient_contact_joule_heat(rows):
    for key in ("node:pair.identity", "node:mp.jh", "node:study.time", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_joule_heating_through_paired_thermal_contact[2D]"
        row["interaction"] += " and experiments/p3d/design-review/p3d-transient-resistive-joule.png"
        row["limitation"] = row["limitation"].replace(
            "Transient and spatial contact heat deposition remain open.",
            "Spatial contact heat deposition and scheduled electrical drives with resistive contacts remain open.")
        row["limitation"] += (" Transient section heating supports a fixed electrical drive and an archived "
                              "stationary temperature on the same mesh. Every retained output verifies the "
                              "potential and exports the original time and heat split.")


def record_spatial_contact_joule_heat(rows):
    for key in ("node:pair.identity", "node:mp.jh", "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/contact_joule.py", "studio/core/sif.py", "studio/core/study_runner.py",
            "studio/engineering/native.py", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_joule_heating_through_paired_thermal_contact[3D]"
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-spatial-joule-heat-0.png and "
            "experiments/p3d/design-review/p3d-spatial-joule-heat-1.png")))
        row["limitation"] = row["limitation"].replace(
            "Spatial contact heat deposition and scheduled electrical drives with resistive contacts remain open.",
            "More general spatial heat distributions and scheduled electrical drives with resistive contacts remain open.")
        row["limitation"] += (" Stationary spatial contact heat uses a complete planar rectangle and quadratic "
                              "native triangles on both sides. The squared jump is integrated on their exact common "
                              "refinement. A bounded quadratic voltage fit supplies the heat distribution and is "
                              "rescaled on each side to conserve power. Results records coverage, fit error and "
                              "the exterior heat balance in watts.")



def record_scheduled_resistive_contact(rows):
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:func.interp", "node:ec.pot", "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/contact_joule.py", "studio/core/sif.py", "studio/core/study_runner.py",
            "studio/engineering/native.py", "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(dict.fromkeys(filter(None, (
            *(row["scientific"] or "").split(" and "),
            "experiments/p3d/test_handoff.py::test_joule_heating_through_paired_thermal_contact[2D]"))))
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-scheduled-resistive-joule.png")))
        for phrase in ("More general spatial heat distributions and scheduled electrical drives with resistive contacts remain open.",
                       "Spatial contact heat deposition and scheduled electrical drives with resistive contacts remain open."):
            row["limitation"] = row["limitation"].replace(phrase, "")
        row["limitation"] += (" A common prescribed voltage table and spatially uniform contact heat are supported "
                              "for linear electrical conduction in transient sections. The native thermal source "
                              "follows the square of the drive. Each output verifies the native potential against "
                              "the archived reference, and the planar control closes the discrete thermal energy balance. "
                              "Scheduled current, independent biases, nonuniform scheduled contact loading and timed "
                              "spatial deposition remain open.")


def record_current_driven_contact_heat(rows):
    scientific = "experiments/p3d/test_handoff.py::test_current_driven_transient_contact_joule_heating"
    interaction = ("experiments/p3d/design-review/p3d-current-heat-authoring.png and "
                   "experiments/p3d/design-review/p3d-current-heat-results-1.png")
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:ec.ncd", "feature:ec.ncd", "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/core/contact_joule.py", "studio/core/sif.py", "studio/engineering/native.py", "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        limitation = (row.get("limitation") or "").replace("Scheduled current, independent biases,",
                                                          "Independent biases,")
        row["limitation"] = (limitation + " One shared uniform normal-current-density table drives a linear "
                             "planar or spatial resistive contact. Native potential reversal, quadratic losses "
                             "and the discrete transient heat balance are checked at every saved output.").strip()


def record_two_terminal_contact_heat(rows):
    scientific = "experiments/p3d/test_handoff.py::test_two_terminal_transient_contact_joule_heating"
    interaction = ("experiments/p3d/design-review/p3d-two-terminal-common-voltage.png and "
                   "experiments/p3d/design-review/p3d-two-terminal-reverse-voltage.png")
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:func.interp", "node:ec.pot", "feature:ec.pot", "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/core/contact_joule.py", "studio/core/sif.py", "studio/engineering/native.py",
            "studio/engineering/science.py", "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        limitation = (row.get("limitation") or "").replace(
            "Scheduled current, independent biases, and nonuniform scheduled contact loading on section edges remain open.",
            "Nonuniform scheduled contact loading on section edges remains open.").replace(
            "Independent biases, and nonuniform scheduled contact loading on section edges remain open.",
            "Nonuniform scheduled contact loading on section edges remains open.")
        row["limitation"] = (limitation + " Two independently scheduled uniform potentials drive planar or spatial "
                             "resistive contacts with temperature-independent conductivity. The control verifies "
                             "signed reversal, zero heat at a nonzero common potential and the thermal energy balance. "
                             "Additional independently shaped electrodes and mixed voltage and current drives remain open.").strip()


def record_contact_transient_energy(rows):
    control = "experiments/p3d/test_handoff.py::test_contact_heat_rate_requires_native_bdf_history"
    interaction = "experiments/p3d/design-review/p3d-contact-heat-balance.png"
    for key in ("node:physics.ht", "node:mp.jh", "node:study.time", "node:results.datasets",
                "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/native.py", "studio/engineering/thermal.py", "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(dict.fromkeys(filter(None, (
            *(row.get("scientific") or "").split(" and "),
            "experiments/p3d/test_handoff.py::test_two_terminal_transient_contact_joule_heating", control))))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = ((row.get("limitation") or "") + " Transient resistive-contact Results integrates "
                             "sensible heat relative to the first archived temperature with constant capacity. "
                             "The planar and spatial BDF2 controls verify the signed Joule sources, original "
                             "temperature hashes and the Dirichlet reaction balance. A rate requires "
                             "every native step and enough earlier saved temperatures. Flux and radiation "
                             "boundaries and dynamic heat sources lack a complete balance.").strip()


def record_contact_external_heat_balance(rows):
    scientific = ("experiments/p3d/test_handoff.py::test_two_terminal_transient_contact_joule_heating[2D-external-heat] and "
                  "experiments/p3d/test_handoff.py::test_two_terminal_transient_contact_joule_heating[3D-external-heat]")
    interaction = "experiments/p3d/design-review/p3d-contact-external-heat.png"
    for key in ("node:physics.ht", "node:ht.heatflux", "node:ht.source", "node:mp.jh", "node:study.time",
                "node:results.datasets", "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/native.py", "studio/engineering/thermal.py", "studio/engineering/quadrature.py",
            "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = (row.get("limitation") or "").replace(
            "Flux and radiation boundaries and dynamic heat sources lack a complete balance.", "")
        row["limitation"] += (" The planar and spatial transient contact energy balance includes scheduled "
                              "prescribed flux, convection and a volumetric source. Independent quadrature "
                              "checks signed surface power and the shared-node correction to the native "
                              "temperature reaction. Radiation remains open for this balance.")


def record_transient_spatial_contact_heat(rows):
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:func.interp", "node:ec.pot", "node:results.derived", "register:P2"):
        row = rows[key]
        row["scientific"] = " and ".join(dict.fromkeys(filter(None, (
            *(row["scientific"] or "").split(" and "),
            "experiments/p3d/test_handoff.py::test_joule_heating_through_paired_thermal_contact[3D]"))))
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-spatial-scheduled-resistive-joule.png")))
        row["limitation"] = row["limitation"].replace(
            "nonuniform scheduled contact loading and timed spatial deposition remain open.",
            "and nonuniform scheduled contact loading remain open.")
        row["limitation"] += (" Serial transient 3D also supports fixed spatial contact heat and a common voltage "
                              "table on matching Cartesian faces. The uniform-drive control verifies the native "
                              "potential and the discrete thermal energy balance in watts at each saved time.")



def record_contact_ambient_radiation(rows):
    scientific = ("experiments/p3d/test_handoff.py::test_two_terminal_transient_contact_joule_heating"
                  "[2D-radiative-capacity] and experiments/p3d/test_handoff.py::"
                  "test_two_terminal_transient_contact_joule_heating[3D-radiative]")
    modules = ["studio/core/sif.py", "studio/engineering/quadrature.py", "studio/engineering/thermal.py",
               "studio/engineering/native.py", "web/src/Science.tsx"]
    for key in ("node:ht.radiation", "feature:ht.radiation", "node:physics.ht", "node:pair.identity",
                "node:mp.jh", "node:study.time", "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + modules))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-contact-radiation-0.png",
            "experiments/p3d/design-review/p3d-contact-radiation-1.png")))
        row["limitation"] = (row.get("limitation") or "") + (
            " Ambient radiation contributes signed outward heat in the transient planar and 3D resistive "
            "contact balance. The recovery uses Elmer's Newton boundary assembly and native quadrature, "
            "corrects the shared prescribed-temperature degrees of freedom and keeps exact evidence in CSV. "
            "The planar control includes tabulated heat capacity. Surface-to-surface exchange remains open.")



def record_tabulated_contact_capacity(rows):
    scientific = ("experiments/p3d/test_handoff.py::test_two_terminal_transient_contact_joule_heating"
                  "[2D-tabulated-capacity, 3D-tabulated-capacity]")
    implementation = ["studio/engineering/thermal.py", "studio/engineering/quadrature.py",
                      "studio/engineering/native.py", "web/src/Science.tsx"]
    for key in ("node:pair.identity", "node:physics.ht", "node:func.interp", "node:mp.jh",
                "node:study.time", "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-contact-capacity-0.png",
            "experiments/p3d/design-review/p3d-contact-capacity-1.png")))
        row["limitation"] = (row.get("limitation") or "") + (
            " Planar and fixed 3D contact heat balance separates BDF mass storage from nodal enthalpy "
            "for temperature-dependent specific heat and constant density. The 3D recovery matches the Elmer "
            "Tet10 heat mass rule. The history must contain all required BDF samples. "
            "Radiation and latent heat are outside this qualification.")



def record_graded_transient_contact_heat(rows):
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:func.interp", "node:ec.pot", "node:results.derived", "register:P2"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/p3d-graded-scheduled-resistive-joule.png"
        row["limitation"] = row["limitation"].replace(
            "and nonuniform scheduled contact loading remain open.",
            "and nonuniform scheduled contact loading on section edges remain open.")
        row["limitation"] += (" On 3D faces each prescribed potential may multiply the common voltage table by "
                              "a time-independent dimensionless shape. A manufactured two-coordinate voltage "
                              "distribution verifies the time-dependent contact power and discrete thermal balance. "
                              "Results gives the fit error at the reference drive.")

def record_graded_planar_contact_drive(rows):
    scientific = "experiments/p3d/test_handoff.py::test_graded_planar_transient_contact_heat"
    interaction = "experiments/p3d/design-review/p3d-graded-planar-result.png"
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:func.interp", "node:ec.pot", "node:results.derived", "register:P2"):
        row = rows[key]
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = row["limitation"].replace(
            "and nonuniform scheduled contact loading on section edges remain open.",
            "and more general nonuniform scheduled contact loading remain open.")
        row["limitation"] += (" A planar scheduled voltage may vary along matching Cartesian edges. Native "
                              "jump fitting and conservative flux transfer pass the manufactured bilinear "
                              "potential with sign reversal and zero drive. Results retains the fit error "
                              "and original spatial multiplier.")


def record_independent_contact_drive(rows):
    scientific = "experiments/p3d/test_handoff.py::test_independent_transient_contact_voltages"
    interaction = ("experiments/p3d/design-review/p3d-independent-contact-result.png and "
                   "experiments/p3d/design-review/p3d-independent-spatial-contact-result.png")
    implementation = ["studio/core/contact_joule.py", "studio/core/sif.py", "studio/core/study_runner.py",
                      "studio/engineering/science.py", "studio/engineering/native.py", "web/src/Science.tsx"]
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:func.interp", "node:ec.pot", "feature:ec.pot", "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = (row.get("limitation") or "") + (
            " Two independent voltage tables can drive distinct spatial shapes on planar edges and Cartesian 3D faces. "
            "Native electric trace products conserve interface power for every combination. Laplace controls verify "
            "each potential and transient heat balance. Results exports both programs, fit error and sealed evidence. "
            "General face geometries, mixed electrical conditions and temperature feedback remain open.")

def record_mixed_contact_drive(rows):
    implementation = ("studio/core/contact_joule.py", "studio/core/sif.py", "studio/core/study_runner.py",
                      "studio/engineering/science.py", "studio/engineering/native.py", "web/src/Science.tsx",
                      "tools/tutorial_models.py")
    scientific = ("experiments/p3d/test_handoff.py::test_mixed_current_and_voltage_contact_programs and "
                  "experiments/p3d/test_engineering_tutorials.py::test_graded_contact_pad_tutorial")
    interaction = ("experiments/p3d/design-review/p3d-mixed-contact-2d.png and "
                   "experiments/p3d/design-review/p3d-mixed-contact-3d.png")
    for key in ("node:pair.identity", "node:physics.ec", "node:physics.ht", "node:mp.jh", "node:study.time",
                "node:func.interp", "node:ec.pot", "feature:ec.pot", "node:ec.ncd", "feature:ec.ncd",
                "node:results.derived", "register:P2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*(row.get("implementation") or []), *implementation]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = (row.get("limitation") or "").replace(
            "General face geometries, mixed electrical conditions and temperature feedback remain open.",
            "General face geometries and temperature feedback remain open.") + (
            " A shaped voltage and a uniform inward current-density table can independently drive a linear "
            "planar or Cartesian spatial contact. The Laplace controls separate constant and cosine contributions, "
            "check local applied jumps and close the transient thermal balance. The graded electrode lesson "
            "reuses its mesh after replacing the return potential. Other multi-terminal drives remain open.")


def record_contact_power_history(rows):
    for key in ("node:pair.identity", "node:mp.jh", "node:results.derived", "node:results.export",
                "node:study.time", "register:P2", "register:L4", "register:L9"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/native.py", "web/src/Science.tsx", "web/src/ScientificChart.tsx"]))
        scientific = "experiments/p3d/test_handoff.py::test_mixed_current_and_voltage_contact_programs"
        if scientific not in (row.get("scientific") or ""):
            row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-contact-power-history.png")))
        row["limitation"] = (row.get("limitation") or "") + (
            " Transient resistive-contact results plot original frame powers, select their linked output, "
            "and export all measured pairs with sampled inputs and original field hashes. Native electrical contact "
            "means are frame-specific. Older archives with first-output means retain those summaries at that output.")


def record_scheduled_joule_drive(rows):
    for key in ("node:physics.ec", "node:mp.jh", "node:study.time", "node:func.interp",
                "node:ec.pot", "feature:ec.pot", "node:ec.ncd", "feature:ec.ncd", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/science.py", "studio/engineering/native.py", "web/src/Science.tsx"]))
        row["scientific"] = (row["scientific"] or "") + " and experiments/p3d/test_joule_time.py::test_scheduled_joule_drive"
        row["interaction"] = (row["interaction"] or "") + (" and experiments/p3d/design-review/p3d-joule-drive-editor.png, "
                                    "p3d-joule-drive-schedule.png and p3d-joule-drive-power.png")
        row["limitation"] = row["limitation"].replace("No capacitive current or drive waveform.", "No capacitive current.")
        row["limitation"] += (" Signed voltage or inward current density can follow a time table during "
                              "quasistatic Joule heating. Results retains the submitted table and frame-local "
                              "power on native simplex meshes. Planar voltage and revolved current are qualified.")


def record_native_joule_source(rows):
    for key in ("node:physics.ec", "node:mp.jh", "node:results.derived", "node:results.datasets"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/fields.py", "web/src/Dataset.tsx", "web/src/AnalysisWorkbench.tsx"]))
        row["scientific"] += " and experiments/p3d/test_joule_time.py::test_scheduled_joule_drive"
        row["interaction"] += " and experiments/p3d/design-review/p3d-joule-energy-history.png"
        row["limitation"] += (" Archives with integrated bulk Joule power expose the original heat-source field "
                              "and domain power histories. Energy uses linear interpolation over the retained times. "
                              "The exported history retains the native field checksum at every sample.")


def record_maxwell_relaxation(rows):
    scientific = "experiments/p3d/test_dynamics.py::test_maxwell_relaxation_reactions"
    interaction = ("experiments/p3d/design-review/p3d-maxwell-material.png and "
                   "experiments/p3d/design-review/p3d-maxwell-reaction.png")
    implementation = ["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py",
                      "studio/engineering/native.py", "studio/engineering/traction.py", "web/src/Science.tsx"]
    limit = ("Small-strain Maxwell relaxation uses the native first-order material update with positive viscosity. "
             "A single solid in plane strain, full revolution or 3D retains displacement and support reactions at "
             "every saved time. The native nodal stress projection lacks the relaxation state. "
             "Spatial viscoelastic stresses, plane stress and coupled or multi-domain models remain open.")
    for key in ("node:solid.maxwell", "feature:solid.maxwell"):
        rows.setdefault(key, {}).update(state="Partially qualified", ui="Physics > Maxwell Viscoelasticity",
                                        implementation=implementation, scientific=scientific, interaction=interaction,
                                        limitation=limit)
    for key in ("node:physics.solid", "node:study.time", "node:solid.disp", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + implementation))
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + interaction
        row["limitation"] += " " + limit


def record_support_reaction_history(rows):
    for key in ("node:solid.fixed", "node:solid.disp", "node:results.derived", "node:results.datasets"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/traction.py", "studio/engineering/analyses.py", "web/src/AnalysisWorkbench.tsx"]))
        row["scientific"] += " and experiments/p3d/test_dynamics.py::test_maxwell_relaxation_reactions"
        row["interaction"] += " and experiments/p3d/design-review/p3d-maxwell-history.png"
        row["limitation"] += (" Saved histories read one selected native support force component across retained "
                              "outputs. CSV contains each force checksum and signed impulse over the saved interval. "
                              "Moment histories remain open.")


def record_temperature_dependent_modulus(rows):
    scientific = "experiments/p3d/test_expansion.py::test_tabulated_youngs_modulus_in_thermoelasticity"
    interaction = ("experiments/p3d/design-review/p3d-thermoelastic-modulus-transient.png and "
                   "experiments/p3d/design-review/p3d-thermoelastic-modulus-gradient.png")
    for key in ("node:material", "node:physics.solid", "node:physics.ht", "node:mp.te",
                "node:func.interp", "node:study.time", "node:results.derived", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/core/sif.py", "studio/engineering/science.py", "studio/engineering/native.py",
            "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] += (" Young’s modulus can use a positive temperature table in linear 3D "
                              "thermoelastic studies. Native controls verify transient and stationary "
                              "restrained stress and a spatially varying axial compliance. Reduced-dimensional "
                              "and inelastic temperature-dependent elasticity remain open.")


def record_thermal_maxwell_relaxation(rows):
    for key in ("node:solid.maxwell", "feature:solid.maxwell", "node:mp.te", "node:physics.ht",
                "node:physics.solid", "node:study.time", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_expansion.py::test_thermoviscoelastic_maxwell"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-thermal-maxwell-study.png and "
                               "experiments/p3d/design-review/p3d-thermal-maxwell-results.png")
        row["limitation"] = row["limitation"].replace(
            "Spatial viscoelastic stresses, plane stress and coupled or multi-domain models remain open.",
            "Spatial viscoelastic stresses and multi-domain models remain open.")
        row["limitation"] += (" One-way thermal expansion passes the updated temperature to the Maxwell material "
                              "with first-order time stepping. Analytic plane-stress, plane-strain and 3D restraints "
                              "qualify the archived temperature, displacement and reactions.")


def record_domain_side_resultants(rows):
    for key in ("node:physics.solid", "node:results.derived", "node:results.datasets"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/traction.py", "studio/engineering/fields.py", "web/src/IntegralForm.tsx"]))
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_linear_elasticity_on_imported_step_domains"
        row["interaction"] += " and experiments/p3d/design-review/p3d-interface-stress-results.png"
        row["limitation"] += (" A stationary small-strain 3D model can integrate the stress resultant on either "
                              "side of a conforming shared CAD face. The explicit domain anchors the normal and "
                              "remains in the saved analysis and CSV. Arbitrary interior cutting planes remain open.")


def record_revolved_eddy_currents(rows):
    for key in ("node:physics.mf", "node:mf.pot", "feature:mf.pot", "node:mf.pmc", "feature:mf.pmc",
                "node:study.freq", "node:results.datasets", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/science.py", "studio/engineering/fields.py", "web/src/Dataset.tsx",
            "web/src/analysisReport.ts"]))
        row["scientific"] = " and ".join(filter(None, (row["scientific"],
            "experiments/p3d/test_magnetic.py::test_axisymmetric_eddy_loss")))
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-revolved-eddy-physics.png",
            "experiments/p3d/design-review/p3d-revolved-eddy-power.png")))
        row["limitation"] = row["limitation"].replace(
            "Axisymmetry restricted to stationary external azimuthal current density and default magnetic insulation.",
            "Axisymmetric circuit excitation remains open.")
        row["limitation"] += (" Axisymmetric frequency-domain fields use prescribed real azimuthal potential off "
                              "the axis. Homogeneous conductor diffusion, complex B/H/J and full-revolution "
                              "cycle-averaged power were checked at 1 and 4 kHz.")


def record_induction_heating(rows):
    scientific = "experiments/p3d/test_magnetic.py::test_induction_heat_balance"
    interaction = ("experiments/p3d/design-review/p3d-induction-physics.png and "
                   "experiments/p3d/design-review/p3d-induction-balance.png and "
                   "experiments/p3d/design-review/p3d-induction-temperature.png")
    implementation = ["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py",
                      "studio/engineering/native.py", "web/src/Science.tsx"]
    limitation = ("One conducting section with fixed conductivity in 2D or axisymmetry. Each frequency supplies "
                  "cycle-averaged native loss to stationary heat conduction. Prescribed temperatures and thermal "
                  "insulation support a signed energy balance. Transient heating and temperature feedback remain open.")
    for key in ("node:mp.ih", "feature:mp.ih"):
        rows.setdefault(key, {}).update(state="Partially qualified", ui="Physics > Induction Heating",
                                        implementation=implementation, scientific=scientific,
                                        interaction=interaction, limitation=limitation)
    for key in ("node:physics.ht", "node:physics.mf", "node:study.freq", "node:results.datasets",
                "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + implementation))
        row["scientific"] += " and " + scientific
        row["interaction"] = " and ".join(filter(None, (row["interaction"], interaction)))
        row["limitation"] += " " + limitation


def record_induction_sleeve_lesson(rows):
    for key in ("file:tools/dev_manager.py", "node:physics.mf", "node:physics.ht", "node:mp.ih",
                "node:study.freq", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_induction_sleeve"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-induction-sleeve-gallery.png and "
                               "experiments/p3d/design-review/p3d-induction-sleeve-power.png")
        row["limitation"] += (" The editable flanged sleeve lesson compares penetration, full-revolution power "
                              "and temperature on a single mesh at two drive amplitudes. The applied outer "
                              "potential and thermal clamps represent idealized conditions.")


def record_induction_temperature_feedback(rows):
    for key in ("node:mp.ih", "feature:mp.ih", "node:physics.mf", "node:physics.ht", "node:study.freq",
                "node:results.derived", "node:material"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/sif.py", "studio/engineering/science.py", "studio/engineering/native.py",
            "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_magnetic.py::test_temperature_dependent_induction"
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-feedback-balance.png")))
        row["limitation"] = row["limitation"].replace(
            "One conducting section with fixed conductivity in 2D or axisymmetry.",
            "One conducting section in 2D or axisymmetry.").replace(
            "Transient heating and temperature feedback remain open.", "Transient induction heating remains open.")
        row["limitation"] += (" The full-revolution cylinder qualifies positive tabulated conductivity σ(T), "
                              "segregated frequency-point convergence and the original power balance. "
                              "The temperature stays inside the submitted table. The planar feedback path "
                              "and thermal runaway limits are not independently qualified.")


def record_j2_plasticity(rows):
    scientific = "experiments/p3d/test_dynamics.py::test_j2_plastic_load_and_unload"
    interaction = ("experiments/p3d/design-review/p3d-j2-plastic-input.png and "
                   "experiments/p3d/design-review/p3d-j2-plastic-cells.png and "
                   "experiments/p3d/design-review/p3d-j2-plastic-field.png")
    implementation = ["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py",
                      "studio/engineering/plasticity.py", "studio/engineering/fields.py", "web/src/Science.tsx"]
    limitation = ("Native small-strain J2 with isotropic hardening or perfect plasticity on one solid in 3D "
                  "or plane strain. Bossak retains the plastic state during unloading. The element summary "
                  "exports the original cell extrema and checksum. Nodal plots average incident elements. "
                  "Axisymmetry, plane stress, finite-strain plasticity and hardening coupled to temperature remain open.")
    for key in ("node:solid.plastic", "feature:solid.plastic"):
        rows.setdefault(key, {}).update(state="Partially qualified", ui="Physics > J2 Plasticity",
                                        implementation=implementation, scientific=scientific,
                                        interaction=interaction, limitation=limitation)
    for key in ("node:physics.solid", "node:study.time", "node:results.datasets", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + implementation))
        row["scientific"] += " and " + scientific
        row["interaction"] = " and ".join(filter(None, (row["interaction"], interaction)))
        row["limitation"] += " " + limitation


def record_revolved_j2_plasticity(rows):
    for key in ("node:solid.plastic", "feature:solid.plastic", "node:physics.solid", "node:study.time",
                "node:results.datasets", "node:results.derived"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/p3d-revolved-j2-field.png"
        row["limitation"] = row["limitation"].replace(
            "Axisymmetry, plane stress, finite-strain plasticity and hardening coupled to temperature remain open.",
            "Plane stress, finite-strain plasticity and hardening coupled to temperature remain open.")
        row["limitation"] += (" Axisymmetric J2 retains the full-revolution axial reaction, native equivalent "
                              "plastic strain and the UMAT von Mises invariant. The tested Elmer tensor export "
                              "exchanges axial and hoop labels, so its components are excluded in this route.")


def record_j2_solver_capability(rows):
    for key in ("node:solid.plastic", "feature:solid.plastic", "node:study.time"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/elmer.py", "studio/engineering/native.py"]))
        row["limitation"] += (" Preflight and Compute require an Elmer installation with the native J2 "
                              "plastic routine in UMATLib. The bundled portable 26.2.1 omits that routine. "
                              "Its Workbench can read the original archives.")


def record_plastic_tensile_coupon(rows):
    for key in ("file:tools/dev_manager.py", "node:physics.solid", "node:solid.plastic", "feature:solid.plastic",
                "node:study.time", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_plastic_tensile_coupon"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-plastic-tensile-coupon-gallery.png and "
                               "experiments/p3d/design-review/p3d-plastic-coupon-profile.png")
        row["limitation"] += (" The round-coupon lesson distinguishes persistent plastic strain from "
                              "elastic unloading using the same grip geometry and mesh at two drive amplitudes. "
                              "The grip positions remain prescribed throughout the test.")


def record_rigid_stop(rows):
    scientific = "experiments/p3d/test_rigid_stop.py::test_rigid_stop"
    interaction = ("experiments/p3d/design-review/p3d-rigid-stop-physics.png and "
                   "experiments/p3d/design-review/p3d-rigid-stop-engaged.png")
    implementation = ["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py",
                      "studio/engineering/rigid_stop.py", "studio/engineering/native.py", "web/src/Science.tsx"]
    limitation = ("A stationary small-strain solid has one plane rigid stop on a Cartesian end face. "
                  "Axisymmetry supports axial ends. The native limiter leaves tangential motion free. "
                  "Results verifies clearance, compressive resultant and mean pressure over the selected face. "
                  "Local pressure maps and friction remain open for rigid stops.")
    for key in ("node:solid.stop", "feature:solid.stop"):
        rows.setdefault(key, {}).update(state="Partially qualified", ui="Physics > Rigid Stop",
                                        implementation=implementation, scientific=scientific,
                                        interaction=interaction, limitation=limitation)
    for key in ("node:physics.solid", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + implementation))
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + interaction
        row["limitation"] += " " + limitation


def record_structural_contact(rows):
    implementation = [
        "studio/core/sif.py", "studio/engineering/modeling.py", "studio/engineering/science.py",
        "studio/engineering/structural_contact.py", "studio/engineering/native.py",
        "web/src/CadStudio.tsx", "web/src/Science.tsx",
    ]
    for key in ("node:pair.identity", "node:physics.solid", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + implementation))
        row["scientific"] += " and experiments/p3d/test_structural_contact.py::test_planar_frictionless_contact"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-mortar-engaged.png and "
                               "experiments/p3d/design-review/p3d-mortar-open.png")
        row["limitation"] = row["limitation"].replace(
            "Contact between two deformable bodies, local pressure maps and friction remain open.",
            "Local pressure maps and friction remain open for rigid stops.")
        row["limitation"] += (" A stationary planar assembly supports one initially matching straight edge pair "
                              "between two independently restrained linear elastic solids. Native mortar contact "
                              "retains the gap, normal load and active set. Results integrates compressive force "
                              "per section depth and links to the original native arrays. Spatial interfaces, "
                              "friction, large sliding and opening from an initial gap remain open.")


def record_spatial_structural_contact(rows):
    for key in ("node:pair.identity", "node:physics.solid", "node:results.derived", "register:G8"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/meshing.py", "studio/core/sif.py", "studio/engineering/science.py",
            "studio/engineering/structural_contact.py", "web/src/MechanicalContact.tsx", "web/src/ContactFaceMap.tsx",
        ]))
        row["scientific"] += " and experiments/p3d/test_structural_contact.py::test_spatial_frictionless_contact"
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-spatial-mortar-engaged.png and "
            "experiments/p3d/design-review/p3d-spatial-mortar-open.png")))
        row["limitation"] = row["limitation"].replace("Spatial interfaces, friction, large sliding", "Friction, large sliding")
        row["limitation"] += (" Stationary small-strain spatial contact supports an initially coincident rectangular "
                              "pair between two independently restrained Cartesian blocks. Native linear bricks use "
                              "plane mortar projection in a serial Elmer study. The original face map exports native "
                              "gap, pressure, area weights and active set with the total force in newtons.")


def record_spatial_initial_contact_clearance(rows):
    for key in ("node:pair.identity", "node:physics.solid", "node:results.derived", "register:G8"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/geometry.py", "studio/engineering/modeling.py", "studio/engineering/native.py",
            "web/src/CadStudio.tsx", "web/src/MechanicalContact.tsx"]))
        row["scientific"] += " and experiments/p3d/test_structural_contact.py::test_spatial_initial_clearance"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-initial-gap-editor.png and "
                               "experiments/p3d/design-review/p3d-initial-gap-open.png and "
                               "experiments/p3d/design-review/p3d-initial-gap-engaged.png")
        row["limitation"] = row["limitation"].replace("and opening from an initial gap remain open.",
                                                      "and planar initial clearance remain open.")
        row["limitation"] += (" A Form Assembly clearance search may select one fully facing pair on two 3D "
                              "Cartesian blocks with a geometric gap. Serial linear mechanics verifies open and "
                              "engaged states on the same bricks. Results reports the initial clearance from the "
                              "verified reference mesh and the final native gap and pressure. Gapped pairs are "
                              "limited to this mechanical formulation.")



def record_steady_sliding_contact(rows):
    for key in ("node:pair.identity", "node:physics.solid", "node:results.derived", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/sif.py", "studio/engineering/modeling.py", "studio/engineering/structural_contact.py",
            "web/src/MechanicalContact.tsx", "web/src/ContactFaceMap.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row["scientific"],
            "experiments/p3d/test_structural_contact.py::test_steady_sliding_contact")))
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-sliding-contact-edge.png and "
            "experiments/p3d/design-review/p3d-sliding-contact-face.png")))
        row["limitation"] += (" Serial stationary mortar contact on matching Cartesian edges or complete rectangular "
                              "faces accepts a kinetic friction coefficient and a prescribed tangent direction. "
                              "The native shear magnitudes reverse the supported tangential reaction with the drive "
                              "and vanish at separation. General sliding geometry remains open.")


def record_sticking_contact(rows):
    scientific = "experiments/p3d/test_structural_contact.py::test_sticking_contact_under_axial_and_shear_load"
    interaction = "experiments/p3d/design-review/p3d-sticking-contact-face.png"
    for key in ("node:pair.identity", "node:physics.solid", "node:results.derived", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/core/sif.py", "studio/engineering/structural_contact.py",
            "web/src/MechanicalContact.tsx", "web/src/ContactFaceMap.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] += (" Stick while engaged constrains tangential motion at coincident matching nodes "
                              "on a fixed Cartesian mortar interface. The planar and spatial stationary controls "
                              "verify normal and tangential equilibrium, the original stick flags, displacement "
                              "continuity and release of shear when contact opens. Moving or nonmatching "
                              "sticking interfaces remain open.")


def record_automatic_coulomb_contact(rows):
    scientific = "experiments/p3d/test_structural_contact.py::test_automatic_coulomb_contact"
    interaction = "experiments/p3d/design-review/p3d-automatic-coulomb-result.png"
    for key in ("node:pair.identity", "node:physics.solid", "node:results.derived", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/core/contact_coulomb.py", "studio/core/study_runner.py",
            "studio/engineering/structural_contact.py", "web/src/MechanicalContact.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = row["limitation"].replace(
            "Automatic stick–slip transitions and general sliding geometry remain open.", "General sliding geometry remains open.").replace(
            "Automatic Coulomb transitions and moving or nonmatching sticking interfaces remain open.",
            "Moving or nonmatching sticking interfaces remain open.")
        row["limitation"] += (" Planar and spatial automatic stationary Coulomb contact tests the sticking trial against the local "
                              "friction limit, derives a single sliding direction from a free-motion solve and "
                              "qualifies native traction and relative motion. The archive retains both native trial "
                              "files for a sliding result. Mixed sticking and sliding zones, separate static and "
                              "kinetic coefficients, reattachment and contact history remain open.")


def record_tangential_contact_clearance(rows):
    scientific = "experiments/p3d/test_structural_contact.py::test_spatial_contact_closes_initial_clearance_in_shear"
    interaction = "experiments/p3d/design-review/p3d-clearance-contact-result.png"
    for key in ("node:pair.identity", "node:physics.solid", "node:results.derived", "register:P3"):
        row = rows[key]
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] += (" Positive initial clearance is qualified for sticking and whole-interface "
                              "automatic Coulomb contact on matching Cartesian spatial faces. The same "
                              "mesh verifies opening, shear continuity in stick and Coulomb sliding while closed.")


def record_contact_edge_profile(rows):
    for key in ("node:pair.identity", "node:physics.solid", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/contracts.py", "studio/engineering/service.py", "web/src/MechanicalContact.tsx"]))
        row["interaction"] += (" and experiments/p3d/design-review/p3d-mortar-profile-engaged.png and "
                               "experiments/p3d/design-review/p3d-mortar-profile-open.png")
        row["limitation"] += (" A profile plots the exact native source-edge nodes in reference coordinates. "
                              "CSV retains pressure, gap, nodal weights, active set and array digests. "
                              "An existing qualified archive supplies both profiles without another solve.")


def record_seating_shoe(rows):
    for key in ("file:tools/dev_manager.py", "node:pair.identity", "node:physics.solid", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + ["tools/tutorial_models.py"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_seating_shoe"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-seating-shoe-gallery.png and "
                               "experiments/p3d/design-review/p3d-seating-shoe-pressure.png")
        row["limitation"] += (" The editable shoe lesson compares a nonuniform pressure profile with both "
                              "restraint reactions. Reversing the prescribed travel opens the edge on the same mesh. "
                              "The section has uniform depth. Contact-edge pressure extrema depend on the mesh.")


def record_pulsed_annular_heater(rows):
    for key in ("file:tools/dev_manager.py", "node:physics.ec", "node:mp.jh", "node:study.time", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_pulsed_annular_heater"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-pulsed-annular-heater-gallery.png, "
                               "p3d-pulsed-annular-heater-field.png and p3d-pulsed-annular-heater-history.png")
        row["limitation"] += (" The editable axisymmetric pulsed heater lesson checks the spatial heat source, "
                              "archived energy and the quadratic response to drive amplitude. The ceramic "
                              "properties and thermal clamps are illustrative.")



def record_resistive_joint_lesson(rows):
    for key in ("file:tools/dev_manager.py", "node:pair.identity", "node:physics.ec", "node:mp.jh",
                "node:study.time", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + ["tools/tutorial_models.py"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_pulsed_resistive_joint"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-resistive-joint-lesson-gallery.png, "
                               "p3d-resistive-joint-lesson-guide.png and p3d-resistive-joint-lesson-results.png")
        row["limitation"] += (" The editable 3D contact lesson compares separate bulk and contact dissipation, "
                              "the source heat fraction and the remaining heat after a voltage pulse. "
                              "The constant pad and return-block properties and isothermal clamps are illustrative.")


def record_graded_contact_pad_lesson(rows):
    scientific = "experiments/p3d/test_engineering_tutorials.py::test_graded_contact_pad_tutorial"
    for key in ("file:tools/dev_manager.py", "node:pair.identity", "node:physics.ec", "node:mp.jh",
                "node:study.time", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + ["tools/tutorial_models.py"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-graded-contact-pad-gallery.png",
            "experiments/p3d/design-review/p3d-graded-contact-pad-guide.png",
            "experiments/p3d/design-review/p3d-graded-contact-pad-lesson-result.png")))
        row["limitation"] = (row.get("limitation") or "") + (
            " The editable graded electrode lesson compares two spatial modulation amplitudes on a shared mesh "
            "while both table values are equal. The planar pads and isothermal clamps are illustrative.")



def record_contact_heat_balance_lesson(rows):
    for key in ("file:tools/dev_manager.py", "node:mp.jh", "node:study.time", "node:results.derived"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/p3d-pulsed-resistive-joint-guide.png"
        row["limitation"] += (" The contact pulse lesson exports the signed BDF2 balance after switch-off. "
                              "The 3 V and 1.5 V archives verify the storage and outward heat terms on the same mesh.")


def record_native_wall_results(rows):
    modules = ["studio/core/backends/openfoam/walls.py", "studio/engineering/foam.py",
               "web/src/WallDiagnostics.tsx"]
    for key in ("node:results.derived", "node:spf.wall", "feature:spf.wall",
                "file:app/core/backends/openfoam/runner.py", "file:app/core/backends/openfoam/dicts.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + modules))
        row["scientific"] += (" and experiments/p3d/test_foam.py::test_foam_channel, ::test_rans, "
                              "::test_transient_foundation_channel and ::test_foundation_imported_step_duct")
        row["interaction"] += " and experiments/p3d/design-review/native-wall-yplus.png"
        row["limitation"] += (" Native Foundation 13 and 14 post-processing reads converged saved flow fields. "
                              "No-slip wall traction and RANS y+ retain the native face association. "
                              "Stationary planar channels, MPI transient wall fields and 3D laminar duct evidence. "
                              "Wall maps, time histories and replay for earlier archives remain open.")


def record_wall_face_maps(rows):
    row = rows["node:results.derived"]
    row["implementation"] += ["studio/engineering/wall_results.py", "web/src/WallAnalysis.tsx"]
    row["interaction"] += (" and experiments/p3d/design-review/wall-profile.png"
                           " and experiments/p3d/design-review/wall-traction-map.png")
    for key in ("node:results.derived", "node:spf.wall", "feature:spf.wall",
                "file:app/core/backends/openfoam/runner.py", "file:app/core/backends/openfoam/dicts.py"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/native-wall-history.png"
        row["limitation"] = row["limitation"].replace(
            "Wall maps, time histories and replay for earlier archives remain open.",
            "Saved wall analyses show planar face samples or 3D triangle maps of the chosen output. "
            "An interactive map supports up to 24,000 faces on a selected wall. "
            "Weighted histories use per-frame native wall faces and source digests across up to one million face samples. "
            "Earlier archives retain the final output.")


def record_native_association_catalogue(rows):
    for key in ("node:results", "node:results.datasets", "node:results.derived", "node:dset.solution", "node:spf.wall"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "web/src/Dataset.tsx", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_foam.py::test_transient_foundation_channel"
        row["interaction"] += " and experiments/p3d/design-review/native-catalogue-cells.png and native-catalogue-faces.png"
        row["limitation"] += (" One Results catalogue searches nodes, native flow cells and native wall faces. "
                              "It opens the corresponding analysis on the selected archived frame and exposes unavailable outputs.")


def record_reusable_cell_analysis(rows):
    for key in ("node:results", "node:results.datasets", "node:results.derived", "node:export.report"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/analyses.py", "studio/engineering/cell_results.py", "studio/engineering/service.py",
            "web/src/AnalysisWorkbench.tsx", "web/src/analysisReport.ts", "web/src/ProjectReports.tsx"]))
        row["scientific"] += " and archived OpenFOAM 14 cell arrays from runs d84c7149eaee477a9f61ad0091d1f57d and 6ecfba75514d4e939d10eb5579f02dcb"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-cell-analysis-targets.png and "
                               "experiments/p3d/design-review/p3d-cell-analysis-copy.png and "
                               "experiments/p3d/design-review/p3d-cell-analysis-comparison.png")
        row["limitation"] += (" Saved snapshot cell calculations can copy their expressions and presentation to "
                              "another retained output of the same CFD component and study. Native fields are "
                              "evaluated separately with their own cells and physical measures. A source cell number "
                              "does not carry over. Both independent analysis versions and exact source hashes enter "
                              "the same project report. Reuse of time windows and other associations remains open.")


def record_wall_analysis_reuse(rows):
    scientific = "experiments/p3d/test_foam.py::test_foundation_conforming_spatial_flow_domains"
    interaction = ("experiments/p3d/design-review/p3d-wall-reuse-stationary-result.png and "
                   "experiments/p3d/design-review/p3d-wall-reuse-history-result.png")
    for key in ("node:results.derived", "node:results.datasets", "node:spf.wall", "feature:spf.wall",
                "node:export.report", "register:L4"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/analyses.py", "studio/engineering/wall_results.py", "web/src/AnalysisWorkbench.tsx"]))
        evidence = row.get("scientific") or ""
        row["scientific"] = evidence if scientific in evidence else " and ".join(filter(None, (evidence, scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] += (" Saved native wall analyses can be copied to a different mesh or output with "
                              "the same CAD topology, component and Study. The target wall and quantity "
                              "must be available. Result histories and reports retain the target face "
                              "digests. Cross-geometry wall matching remains open.")


def record_wall_friction(rows):
    for key in ("node:results.derived", "node:spf.wall", "feature:spf.wall"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/wall_results.py", "web/src/WallAnalysis.tsx"]))
        row["interaction"] += " and experiments/p3d/design-review/wall-friction.png"
        row["scientific"] += " and experiments/p3d/test_foam.py::test_rans"
        row["limitation"] += (" Face-resolved friction velocity uses the archived fluid density. "
                              "Skin-friction magnitude uses an explicit reference speed. The saved query and exports "
                              "retain the speed and source, and averages use the native face measures.")


def record_sand_grain_wall(rows):
    implementation = ["studio/core/physics.py", "studio/core/backends/openfoam/case.py",
                      "studio/core/backends/openfoam/runner.py", "studio/engineering/foam.py", "web/src/Science.tsx"]
    for key in ("node:physics.spf", "node:spf.wall", "feature:spf.wall"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + implementation))
        row["scientific"] += " and experiments/p3d/test_foam.py::test_foundation_rough_wall"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-sand-grain-wall-results.png and "
                               "experiments/p3d/design-review/p3d-sand-grain-wall-friction.png")
        row["limitation"] += (" OpenFOAM RANS accepts constant equivalent sand-grain height and roughness "
                              "coefficient per no-slip wall. The stationary planar k-epsilon control on "
                              "Foundation 13 and 14 verifies native wall viscosity and the momentum balance. "
                              "Spatial and transient rough-wall benchmarks and other closures remain open.")


def record_spalart_allmaras(rows):
    scientific = ("experiments/p3d/test_foam.py::test_foundation_spalart_allmaras_channel and "
                  "experiments/p3d/test_foam.py::test_foundation_spalart_allmaras_startup")
    interaction = ("experiments/p3d/design-review/p3d-spalart-allmaras-inlet.png and "
                   "experiments/p3d/design-review/p3d-spalart-allmaras-cells.png")
    modules = ["studio/core/backends/openfoam/case.py", "studio/core/backends/openfoam/dialect.py",
               "studio/engineering/foam.py", "studio/engineering/cell_results.py", "web/src/FlowBackend.tsx",
               "web/src/InletTurbulence.tsx", "web/src/Science.tsx"]
    for key in ("node:physics.spf", "node:spf.inlet", "feature:spf.inlet", "node:spf.wall",
                "node:results.datasets", "node:results.derived", "register:P6", "register:L9"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + modules))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = ((row.get("limitation") or "") + " Native Foundation 14 Spalart–Allmaras uses "
                             "modified viscosity at inlets and resolves smooth no-slip walls. A planar "
                             "stationary channel verifies momentum balance, the viscous sublayer and the relation "
                             "between two archived viscosity fields. A planar startup verifies the preceding-step "
                             "damping factor, flux closure and the source of each viscosity array. Spatial and external-flow "
                             "qualification remain open. Sand-grain wall functions require a two-equation closure.").strip()


def record_spatial_spalart_startup(rows):
    scientific = "experiments/p3d/test_foam.py::test_foundation_spalart_allmaras_startup[3D]"
    for key in ("node:physics.spf", "node:spf.wall", "feature:spf.wall", "node:results.datasets",
                "node:results.derived", "register:P6", "register:L9", "register:M3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/foam.py", "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-sa-spatial-submitted-grid.png",
            "experiments/p3d/design-review/p3d-sa-spatial-startup-cells.png")))
        earlier = (row.get("limitation") or "").replace(
            "Spatial and external-flow qualification remain open.",
            "Fully developed spatial and external-flow qualification remain open.")
        row["limitation"] = earlier + (
            " The smooth 3D Foundation 14 startup uses four no-slip walls and graded blockMesh. "
            "Three original cell and wall outputs verify viscosity damping and flux closure. "
            "Results keeps the submitted counts and ratios after the current grid is edited.")



def record_pin_insert_lesson(rows):
    for key in ("node:physics.spf", "node:spf.wall", "register:M3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_pin_insert"
        row["interaction"] += " and experiments/p3d/design-review/pin-insert-gallery.png"
        row["limitation"] += (" The staggered-pin insert lesson uses an editable tapered flow volume "
                              "and a Foundation 14 laminar hydraulic study on two meshes. "
                              "It opens native cell sections and an archived wall-friction analysis.")


def record_illustrated_reports(rows):
    row = rows["node:export.report"]
    row["implementation"] += ["web/src/analysisFigures.tsx", "web/src/AnalysisWorkbench.tsx"]
    row["interaction"] += " and experiments/p3d/design-review/illustrated-report.png"
    row["limitation"] = ("Project reports retain up to twelve saved analyses and re-evaluate their original archive sources. "
                         "HTML includes rendered analysis charts and maps, physical labels, numerical tables and provenance. "
                         "Log scales persist in line and point-history queries. Arbitrary viewport figures and report history remain open.")


def record_offline_analysis_attachments(rows):
    scientific = ("experiments/p3d/test_reports.py::test_project_report_retains_saved_queries and archived "
                  "native cell analyses d84c7149eaee477a9f61ad0091d1f57d and 6ecfba75514d4e939d10eb5579f02dcb")
    for key in ("node:export.report", "register:L4", "register:L9"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "web/src/analysisReport.ts", "web/src/ProjectReports.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-report-with-data-dialog.png",
            "experiments/p3d/design-review/p3d-report-with-data-offline.png")))
        row["limitation"] = (row.get("limitation") or "") + (
            " Standalone HTML can offer exact analysis CSV and JSON exports from its saved source and query "
            "after the server closes. The offline replay checked both original cell archives and meshes. "
            "General file attachments and full solver archives remain open.")



def record_spatial_report_figures(rows):
    row = rows["node:export.report"]
    row["implementation"].extend(["studio/engineering/plots.py", "web/src/ReportPlotFigure.tsx"])
    row["interaction"] += " and experiments/p3d/design-review/report-with-spatial-views.png"
    row["scientific"] += " and experiments/p3d/test_reports.py::test_project_report_retains_saved_queries"
    row["limitation"] = row["limitation"].replace(
        "Arbitrary viewport figures and report history remain open.",
        "Named scalar plot versions render their archived fields, camera, legends and spatial representation in the same report "
        "as numerical analyses. Other viewport types and report-version history remain open.")


def record_conforming_optical_media(rows):
    modules = ["studio/core/ray_optics.py", "studio/engineering/optical.py", "studio/engineering/science.py",
               "web/src/ArchivedReport.tsx", "web/src/OpticalStudy.tsx", "tools/tutorial_models.py"]
    scientific = ("experiments/p3d/test_optical.py::test_conforming_optical_media and "
                  "experiments/p3d/test_engineering_tutorials.py::test_led_condenser")
    interaction = ("experiments/p3d/design-review/led-condenser-results.png and "
                   "experiments/p3d/design-review/led-condenser-gallery.png and "
                   "experiments/p3d/design-review/led-condenser-medium.png")
    limitation = ("Conforming connected 3D domains with one optical background and disjoint material overrides. "
                  "Native unpolarized Fresnel transport across shared faces. Overrides use scalar attenuation, "
                  "scattering and catalogue or personal refractive-index data. Background spectral attenuation "
                  "remains a study setting. Interior source and detector assignment and arbitrary spectral override loss remain open.")
    for key in ("node:optics.medium", "feature:optics.medium", "node:physics.optics"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + modules))
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + interaction
        row["limitation"] = row["limitation"].replace("One homogeneous 3D medium. ", "")
        row["limitation"] = row["limitation"].replace(
            "Personal optical assignment covers positive real n in a single homogeneous medium. Absorption remains a study input. ",
            "Personal optical assignment covers positive real refractive indices. ")
        row["limitation"] = row["limitation"].replace("Built-in dispersion snapshots, personal optical import pending.", "Built-in and personal dispersion snapshots.")
        row["limitation"] = row["limitation"].replace(" No ray overlay yet.", "") + " " + limitation
    rows["file:app/core/ray_optics.py"].update(
        state="Partially qualified", ui="Ray Optics > Optical Medium > Selected domains and Results > Domain optical properties",
        implementation=modules, scientific=scientific, interaction=interaction, limitation=limitation)


def record_scoped_media_losses(rows):
    for key in ("node:optics.medium", "feature:optics.medium", "node:physics.optics", "file:app/core/ray_optics.py"):
        row = rows[key]
        row["implementation"].append("web/src/MediumLossField.tsx")
        row["interaction"] += " and experiments/p3d/design-review/domain-loss-spectrum.png"
        row["limitation"] = row["limitation"].replace(
            "Native unpolarized Fresnel transport across shared faces. Overrides use scalar attenuation, "
            "scattering and catalogue or personal refractive-index data. Background spectral attenuation "
            "remains a study setting. Interior source and detector assignment and arbitrary spectral override loss remain open.",
            "Native unpolarized Fresnel transport across shared faces. Domain overrides use scalar attenuation "
            "or a tabulated absorption or extinction spectrum with coverage checks and provenance. The archive "
            "retains the exact per-band coefficients. Interior source and detector assignment and spectral scattering remain open.")


def record_domain_absorption(rows):
    for key in ("node:results.optical", "node:raytrace.report", "register:O4"):
        row = rows[key]
        row["implementation"].append("web/src/DomainAbsorption.tsx")
        row["interaction"] += " and experiments/p3d/design-review/domain-absorption.png"
        row["scientific"] += " and experiments/p3d/test_optical.py::test_domain_absorption_preserves_covariance_and_native_balance"
        row["limitation"] += (" Optical domains expose absorbed power, power density, the emitted fraction and "
                              "standard errors by sealed archive and wavelength. Absorption at surfaces is reported separately.")


def record_interface_detectors(rows):
    for key in ("node:optics.detector", "node:physics.optics", "register:O4", "file:app/core/ray_optics.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + ["studio/core/optics.py", "web/src/ArchivedReport.tsx"]))
        row["scientific"] += " and experiments/p3d/test_optical.py::test_conforming_optical_media and test_engineering_tutorials.py::test_led_condenser"
        row["interaction"] += " and experiments/p3d/design-review/lens-entrance-spectrum.png"
        row["limitation"] = row["limitation"].replace("Interior source and detector assignment and spectral scattering remain open.",
                                                     "Interior source assignment and spectral scattering remain open.")
        row["limitation"] += (" Conforming interior faces accept forward, backward and signed net transmission relative "
                              "to a declared crossing axis. Surface dose and coating-analysis shortcuts use exterior faces. "
                              "Sensor calibration uses one-way detector measurements.")


def record_interface_emitters(rows):
    for key in ("node:optics.surfsrc", "feature:optics.surfsrc", "node:physics.optics", "register:O4", "file:app/core/ray_optics.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + ["studio/engineering/science.py", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_optical.py::test_interface_surface_source_chooses_adjacent_medium"
        row["interaction"] += " and experiments/p3d/design-review/interface-source.png"
        row["limitation"] = row["limitation"].replace("Interior source assignment and spectral scattering remain open.",
                                                     "Spectral scattering and arbitrary per-source spectra remain open.")
        row["limitation"] += (" A surface emitter can launch into a selected adjacent optical domain. "
                              "Geometry changes that invalidate the emitting side require reassignment.")


def record_independent_source_spectra(rows):
    for key in ("node:optics.surfsrc", "node:optics.regsrc", "node:physics.optics",
                "node:raytrace.report", "register:O4"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/optical_spectrum.py", "web/src/EmitterSpectrum.tsx"]))
        row["scientific"] += " and experiments/p3d/test_optical.py::test_independent_source_spectra"
        row["interaction"] += " and experiments/p3d/design-review/optical-source-spectrum.png"
        row["limitation"] = row["limitation"].replace(
            "Spectral scattering and arbitrary per-source spectra remain open.",
            "Spectral scattering remains open.")
        row["limitation"] += (" Surface and region emitters can specify discrete lines or an independently tabulated "
                              "density with provenance. Finite study bands integrate the density. "
                              "Discrete studies require each nonzero source line. "
                              "Archived results retain per-source emitted powers and the chosen normalization.")


def record_fluid_scope_results(rows):
    for key in ("node:mp.nitf", "node:physics.spf", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_flow_gradients.py::test_fluid_recovery_ignores_solid_elements_at_shared_nodes"
        row["interaction"] += " and experiments/p3d/design-review/conjugate-streamlines.png"
        row["limitation"] += (" Recover gradients and mechanical pressure only on the selected fluid body. "
                              "Scoped comparisons require the same authored fluid geometry and membership.")


def record_conjugate_plate(rows):
    for key in ("node:mp.nitf", "node:physics.ht", "node:ht.solid", "node:physics.spf", "node:results.derived"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace(" No conjugate heat transfer.", "")
        row["limitation"] += (" Stationary and transient 3D conjugate heat transfer uses one laminar or Stokes fluid domain "
                              "and adjoining solids on a conforming mesh, including imported STEP. Temperature is continuous "
                              "at shared faces. Separate fluid circuits and contact resistance remain open.")
        row["scientific"] += (" and experiments/p3d/test_convection.py::test_conjugate_heat_transfer"
                              " and experiments/p3d/test_engineering_tutorials.py::test_conjugate_plate")
        row["interaction"] += (" and experiments/p3d/design-review/conjugate-fluid-cut.png, "
                               "conjugate-temperature.png, conjugate-gallery.png and step-conjugate-fluid.png")


def record_step_conjugate_geometry(rows):
    for key in ("register:G7", "node:geom.import", "node:mesh.ftet"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_convection.py::test_conjugate_heat_transfer (STEP)"
        row["interaction"] += " and experiments/p3d/design-review/step-conjugate-fluid.png"
        row["limitation"] += (" Conforming STEP solids and one laminar or Stokes fluid volume use the isolated Tet10 "
                              "mesh for stationary and transient Elmer conjugate heat transfer.")


def record_thermoviscous_flow(rows):
    for key in ("node:mp.nitf", "node:physics.spf", "node:spf.fp", "node:physics.ht",
                "node:results.derived"):
        row = rows[key]
        row["scientific"] += (" and experiments/p3d/test_convection.py::test_thermoviscous_channel"
                              " and experiments/p3d/test_engineering_tutorials.py::test_oil_heater")
        row["interaction"] += " and experiments/p3d/design-review/thermoviscous-viscosity.png and oil-viscosity.png"
        row["limitation"] += (" Elmer laminar and Stokes nonisothermal flow accepts positive viscosity tables in absolute temperature. "
                              "The solved fluid interval is checked against the table. The archive exposes nodal viscosity in "
                              "single-domain flow. The slit benchmark checks 3D Stokes flow and the oil preheater compares "
                              "axisymmetric results against the constant-viscosity baseline.")


def record_field_focus(rows):
    for key in ("node:results", "node:results.datasets", "node:dset.solution"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/result-field-focus.png"
        row["implementation"].append("web/src/fieldCatalogue.ts")


def record_cyclone(rows):
    for key in ("node:pgpolar", "node:plot.polar", "register:L10", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_flow.py::test_planar_poiseuille"
        row["interaction"] += " and experiments/p3d/design-review/cyclone-circulation.png"
        row["limitation"] += (" Native Cartesian circular velocity profiles integrate the tangential component "
                              "as circulation over a full turn. Missing samples omit the integral.")
    for key in ("node:physics.spf", "node:results.particles", "node:particle.wall",
                "register:O6", "file:tools/dev_manager.py"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_cyclone"
        row["interaction"] += " and experiments/p3d/design-review/cyclone-gallery.png"
        row["limitation"] += (" The low-Re cyclone compares circulation and signed planar port flux on two meshes. "
                              "Particle outcomes apply only to the authored line releases and first wall contact.")


def record_single_physics(rows):
    for key in ("node:physics.ht", "node:physics.ec", "node:mp.jh", "node:study.time", "node:study.stationary"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/study-scope.png"
        row["scientific"] += " and experiments/p3d/test_joule_time.py, test_history.py"
        row["limitation"] += (" A compatible interface in a pair can run independently in Elmer. "
                              "Dependent transport and temperature-dependent electrical laws require their driver.")


def record_domain_monitor(rows):
    for key in ("node:study.time", "node:results.datasets"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/output-profiles.png, foil-monitor.png, annular-volume-monitor.png"
        row["scientific"] += " and experiments/p3d/test_domain_monitor.py, test_transient.py"
        row["limitation"] += (" Whole-domain scalar monitoring at each solver step for supported fixed-mesh "
                              "planar and 3D serial Elmer studies. Meridional Elmer heat studies on triangles record the "
                              "full-revolution volume mean at each solver step and verify it against archive quadrature "
                              "at the retained fields. Frame presets preserve time integration.")
        row["implementation"].extend(["studio/engineering/domain_monitor.py", "web/src/DomainMonitor.tsx"])
        row["interaction"] += (" and experiments/p3d/design-review/boundary-heat-setup.png, boundary-heat-analysis.png, "
                               "annular-heat-monitor-study.png, annular-heat-monitor-analysis.png")
        row["limitation"] += (" Up to four disjoint prescribed-temperature groups retain native signed heat reactions "
                              "at every fixed planar, meridional or 3D heat solver step. Meridional archives integrate "
                              "over a full revolution and exclude symmetry-axis edges. Archived rate and energy reopen "
                              "without adding field frames.")
        row["implementation"].append("web/src/BoundaryHeatMonitor.tsx")


def record_flow_species(rows):
    for key in ("node:physics.tds", "node:tds.tp", "node:physics.spf", "node:study.time"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/solute-section.png, mixer-transfer.png"
        row["scientific"] += " and experiments/p3d/test_transient_species.py"
        row["limitation"] += (" Time-dependent computed velocity for one species uses 3D Elmer on a fixed mesh. "
                              "Total molar flux requires recorded diffusion and computed convection.")
        for path in ("studio/engineering/ion_flux.py", "web/src/flowLines.ts"):
            if path not in row["implementation"]:
                row["implementation"].append(path)


def record_study_change(rows):
    for key in ("node:study.time", "node:study.stationary"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/switch-study.png"
        row["scientific"] += " and experiments/p3d/test_study_change.py"
        row["limitation"] += (" Change between stationary and transient steps within compatible Elmer "
                              "formulations with no active sweep. Restore controls for the same interfaces.")


def record_transient_flow_heat(rows):
    for key in ("node:physics.ht", "node:physics.spf", "node:mp.nitf", "node:study.time"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/transient-convection.png, transient-velocity.png"
        row["scientific"] += " and experiments/p3d/test_transient_convection.py"
        row["limitation"] += (" Transient nonisothermal flow uses 3D Elmer with laminar or Stokes velocity. "
                              "Time derivatives use adjacent saved outputs on a fixed mesh. Streamlines show "
                              "instantaneous direction, not trajectories.")
        for item in ("studio/engineering/thermal.py", "web/src/flowLines.ts"):
            if item not in row["implementation"]:
                row["implementation"].append(item)


def record_transient_section_heat(rows):
    for key in ("node:physics.ht", "node:physics.spf", "node:mp.nitf", "node:study.time"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace(
            "Transient nonisothermal flow uses 3D Elmer with laminar or Stokes velocity.",
            "Transient forced convection uses planar, axisymmetric or 3D Elmer with laminar or Stokes velocity "
            "in one fluid domain. Boussinesq buoyancy and fluid-solid conjugate heat use the 3D routes.")
        row["interaction"] += " and experiments/p3d/design-review/transient-planar-heat-convection.png"


def record_preheater_startup(rows):
    for key in ("node:physics.ht", "node:physics.spf", "node:mp.nitf", "node:study.time", "file:tools/dev_manager.py"):
        row = rows[key]
        row["limitation"] += (" The ribbed oil preheater lesson reuses the refined axisymmetric mesh for six "
                              "startup frames with temperature-dependent viscosity and two archived probe histories.")
        row["interaction"] += " and experiments/p3d/design-review/oil-preheater-startup.png"


def record_probe_histories(rows):
    for key in ("node:probe.point", "node:results.datasets"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/foil-probes.png, foil-delta.png"
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py (foil heater and silencer)"
        row["limitation"] += (" Compare up to four fixed positions on one nodal quantity over saved times "
                              "or frequencies. Signed differences from A apply only to time histories.")
        row["implementation"].extend(["web/src/ScientificChart.tsx", "web/src/analysisReport.ts"])


def record_transient_joule(rows):
    for key in ("node:study.time", "node:physics.ht", "node:physics.ec", "node:mp.jh", "node:material"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/foil-time.png, foil-power.png"
        row["scientific"] += " and experiments/p3d/test_joule_time.py, test_engineering_tutorials.py::test_foil_heater"
        row["limitation"] = row["limitation"].replace("in the stationary electric currents", "in the electric currents")
        row["limitation"] += (" DC Joule heating also supports transient temperature in planar, axisymmetric "
                              "and 3D models. Frame-local gradients require a single domain of eligible simplices. "
                              "No capacitive current or drive waveform.")
        for path in ("studio/engineering/fields.py", "web/src/ProfileLocator.tsx", "tools/tutorial_models.py"):
            if path not in row["implementation"]:
                row["implementation"].append(path)


def record_directional_conductivity(rows):
    for key in ("node:material", "node:physics.ht", "node:ht.solid", "feature:ht.solid", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/materials.py", "studio/core/physics.py", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_convection.py::test_directional_heat_conductivity"
        row["interaction"] += " and experiments/p3d/design-review/directional-thermal-material.png"
        row["limitation"] += (" Cartesian solid conduction supports diagonal heat conductivity aligned with the component axes. "
                              "The native heat-flux output uses the same tensor. Arbitrary rotation and thermal contact remain open.")


def record_rotated_conductivity(rows):
    for key in ("node:material", "node:physics.ht", "node:ht.solid", "feature:ht.solid", "node:results.derived"):
        row = rows[key]
        row["implementation"] += ["web/src/HeatOrientation.tsx"]
        row["scientific"] += " and experiments/p3d/test_convection.py::test_rotated_orthotropic_heat_flux"
        row["interaction"] += " and experiments/p3d/design-review/rotated-conductivity.png"
        row["limitation"] = row["limitation"].replace(
            "Cartesian solid conduction supports diagonal heat conductivity aligned with the component axes. "
            "The native heat-flux output uses the same tensor. Arbitrary rotation and thermal contact remain open.",
            "Cartesian solids use positive constant principal conductivities and a constant orientation per material assignment. "
            "Planar solids rotate about Z. Spatial solids rotate about fixed X, Y and Z axes in that order. "
            "Native temperature and flux use the same rotated tensor. Thermal contact and varying material frames remain open.")


def record_laminated_spreader(rows):
    for key in ("node:material", "node:physics.ht", "node:results.derived", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_laminated_spreader"
        row["interaction"] += " and experiments/p3d/design-review/laminated-spreader-gallery.png"
        row["limitation"] += " The laminated spreader lesson compares two material orientations on the same mesh."


def record_heat_advection(rows):
    for key in ("node:physics.ht", "node:mp.nitf"):
        row = rows[key]
        row["implementation"].append("studio/engineering/thermal.py")
        row["interaction"] += " and experiments/p3d/design-review/parcel-heating.png"
        row["scientific"] += " and experiments/p3d/test_convection.py, test_engineering_tutorials.py::test_oil_heater"
        row["limitation"] += (" Stationary single-domain Elmer gradient. Material rate needs computed flow. "
                              "Volumetric advection needs constant density and heat capacity.")


def record_lesson_filters(rows):
    row = rows["file:tools/dev_manager.py"]
    row["interaction"] += " and experiments/p3d/design-review/lesson-filter.png, lesson-filter-compact.png"
    row["scientific"] += " and tests/test_manager_review_pair.py::test_lesson_filters_and_benchmark_links"
    row["limitation"] += (" Filters group the installed lessons. Linked verification examples check a "
                          "constituent mechanism only.")


def record_outlet_curves(rows):
    for key in ("node:results.dose", "node:particle.outlet", "register:O7"):
        row = rows[key]
        row["implementation"].append("web/src/OutletCurve.tsx")
        row["interaction"] += " and experiments/p3d/design-review/outlet-threshold.png"
        row["scientific"] += " and web/src/particleDistribution.test.mjs"
        row["limitation"] += (" Weighted outlet CDF and strict thresholds use selected outlet weight. "
                              "Partial exposure bounds describe missing coverage only.")


def record_mesh_comparison(rows):
    row = rows["register:M3"]
    row["implementation"].append("web/src/useMeshReference.ts")
    row["interaction"] += " and experiments/p3d/design-review/mesh-reference.png"
    row["limitation"] = row["limitation"].replace("OpenFOAM spatial isolation and synchronized before/after comparison are open.",
        "OpenFOAM spatial isolation remains open. Mesh references compare distributions on matching geometry, "
        "element family and order, coordinate frame and physical section. No cell correspondence assumed.")


def record_mesh_metrics(rows):
    row = rows["register:M3"]
    row["implementation"].append("web/src/meshQuality.ts")
    row["interaction"] += " and experiments/p3d/design-review/quality-section.png"
    row["scientific"] += " and web/src/scene.test.mjs"
    row["limitation"] += (" Corner scaled Jacobian and edge ratio for Tri3/6, Quad9, Tet10, normalized simplex "
                          "aspect and planar angular skew. Section statistics count intersected parents. "
                          "These geometric scores exclude midside nodes and do not replace archived minSICN.")


def record_editor_return(rows):
    rows["node:study"].update(state="Partially qualified", ui="Study > Preflight and Study > Configure solver",
                              scientific="experiments/p3d/test_study_change.py and experiments/p3d/test_thermal_schedule.py",
                              implementation=["studio/engineering/science.py"],
                              limitation="Native Study settings and readiness checks use the selected step. General multi-study sequencing remains open.")
    for key, screenshot, scope in (
        ("node:study.solvers", "return-study.png", "Back restores the owning Study when leaving solver settings."),
        ("node:study", "return-preflight.png", "Cancel returns to the exact step and source diagnostic after Fix."),
        ("register:M3", "return-mesh.png", "Cancel from a cell's local-size editor restores the same mesh and isolated histogram range."),
        ("node:results", "return-result.png", "Back to plot restores the archived frame, camera and cut after inspecting an input."),
    ):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "web/src/CadStudio.tsx", "web/src/Science.tsx"]))
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + "experiments/p3d/design-review/" + screenshot
        row["limitation"] += " " + scope


def record_saved_plot_views(rows):
    evidence = "experiments/p3d/design-review/saved-plot-views.png"
    implementations = ["studio/engineering/plots.py", "web/src/ProjectPlot.tsx", "web/src/SavedPlotList.tsx"]
    interface = "Results tree > Saved plots"
    for key in ("node:plot.surface", "node:plot.slice", "register:L4"):
        rows[key].update(state="Partially qualified", ui=interface, implementation=implementations.copy(),
                         scientific="experiments/p3d/test_plots.py and archived finned plate r51–r52",
                         interaction=evidence,
                         limitation="Independent named nodal scalar views retain the exact source, camera and scale. "
                                    "Multi-layer plot groups, arbitrary line and volume rendering, and editable annotations remain open.")
    for key in ("node:plot.isosurface", "register:L3", "register:L5", "register:L6"):
        rows[key]["interaction"] += " and " + evidence
        rows[key]["limitation"] += " Supported views can be opened from the project list with their saved camera."
    for key in ("node:plot.surface", "node:plot.slice"):
        row = rows[key]
        row["ui"] += " and Fields & probes > Field difference"
        row["implementation"].extend(["studio/engineering/analyses.py", "web/scene.py"])
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_laminated_spreader"
        row["interaction"] += " and experiments/p3d/design-review/laminated-spreader-difference.png"
        row["limitation"] += " Signed nodal differences require the exact shared Cartesian mesh and physical basis."
    sections = dict(state="Partially qualified", ui="Results > Cut plane > Add parallel section > Independent normal",
                    scientific=("experiments/p3d/test_plots.py and "
                                "experiments/p3d/test_sweep.py::test_parameter_sweep_pins_cases_and_rechecks_assignments"),
                    interaction=("experiments/p3d/design-review/parallel-thermal-sections.png, "
                                 "independent-thermal-sections.png, independent-thermal-sections-compact.png"),
                    implementation=["web/projections.py", "web/scene.py", "web/src/PlotControls.tsx", "studio/engineering/plots.py"],
                    limitation="Up to three independently oriented scalar planes on a fixed tetrahedral solution, "
                               "with one scale, separate area means, checksummed CSV and a saved view. "
                               "Native cell data, moving meshes and per-plane vector overlays remain open.")
    rows["node:plot.multislice"].update(sections)
    row = rows["register:L5"]
    row["implementation"].append("web/projections.py")
    row["interaction"] += " and " + sections["interaction"]
    row["scientific"] += " and " + sections["scientific"]
    row["limitation"] = sections["limitation"] + " Single-plane and native node extrema workflows are also available."
    rows["node:plot.volume"].update(
        state="Partially qualified", ui="Results > Plot quantity > Volume",
        scientific=("experiments/p3d/test_sweep.py::test_parameter_sweep_pins_cases_and_rechecks_assignments and "
                    "experiments/p3d/test_plots.py::test_volume_uses_only_the_archived_fluid_domain"),
        interaction=("experiments/p3d/design-review/offset-duct-volume.png and offset-duct-volume-crop.png, "
                     "offset-duct-volume-crop-figure.png and fluid-pressure-volume.png, fluid-pressure-volume-figure.png"),
        implementation=["web/volume.py", "web/scene.py", "web/src/render.worker.ts", "studio/engineering/plots.py",
                        "studio/engineering/fields.py"],
        limitation="Masked scalar volume on a fixed tetrahedral solution, with 32–64 samples on the longest axis. "
                   "Conjugate flow fields use the sealed fluid region and its own bounds and scalar range. "
                   "Named views preserve camera, scale, opacity, lower threshold and Cartesian crop bounds. "
                   "Native cell and moving-mesh volumes remain open.")


def record_spatial_block_grading(rows):
    scientific = "experiments/p3d/test_foam.py::test_foundation_spatial_graded_block_duct"
    implementation = ["studio/engineering/contracts.py", "studio/engineering/foam.py",
                      "studio/core/backends/openfoam/blocks.py", "studio/engineering/science.py", "web/src/FlowBackend.tsx"]
    for key in ("node:mesh.distribution", "node:study.stationary", "node:physics.spf", "register:M2",
                "register:M3", "register:P6"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-graded-square-duct-study.png",
            "experiments/p3d/design-review/p3d-graded-square-duct-cells.png")))
        row["limitation"] = (row.get("limitation") or "") + (
            " A single axis-aligned 3D block accepts native cell counts and independent symmetric Y and Z grading. "
            "The two-rank Foundation 14 square duct checks the physical cell distribution, native mesh quality "
            "and laminar pressure-flow relation. Multiblock grading and three-dimensional turbulent qualification remain open.")



def record_mesh_rebuild_reference(rows):
    row = rows["register:M3"]
    row["implementation"].extend(["web/src/meshQuality.ts", "web/src/CadStudio.tsx"])
    row["interaction"] += " and experiments/p3d/design-review/mesh-rebuild-comparison.png"
    row["limitation"] += (" A Gmsh mesh can be pinned through local sizing and rebuilding. The comparison "
                          "restores its camera, metric and physical section and checks the sealed reference.")


def record_native_face_inspector(rows):
    row = rows["register:M3"]
    row["implementation"].extend(["studio/engineering/cell_results.py", "web/src/MeshFaceInspector.tsx"])
    row["interaction"] += " and experiments/p3d/design-review/native-face-inspector.png"
    row["scientific"] += " and experiments/p3d/test_foam.py::test_foundation_imported_step_duct"
    row["limitation"] = row["limitation"].replace("OpenFOAM spatial isolation remains open.",
        "OpenFOAM shows the worst internal or exterior face and its adjacent cells on supported native archives. "
        "Spatial isolation by metric range and the local sizing round trip remain open.")


def record_native_face_ranges(rows):
    row = rows["register:M3"]
    row["implementation"].append("web/src/MeshFaceRange.tsx")
    row["scientific"] += " and experiments/p3d/test_foam.py::test_foam_channel"
    row["interaction"] += " and experiments/p3d/design-review/native-face-range.png"
    row["limitation"] = row["limitation"].replace(
        "Spatial isolation by metric range and the local sizing round trip remain open.",
        "The archived native angle and skewness filters include both bounds and allow each matching face "
        "to be inspected on its original mesh. Layout and range settings are local to the inspector. "
        "The OpenFOAM local sizing round trip remains open.")


def record_native_wall_refinement(rows):
    row = rows["register:M3"]
    row["implementation"] += ["studio/core/meshing.py", "web/src/WallDiagnostics.tsx"]
    row["scientific"] += " and tests/test_phase2_meshing_and_kpis.py::test_physics_controlled_mesh_respects_workbench_local_size"
    row["interaction"] += " and experiments/p3d/design-review/native-wall-sizing.png"
    row["limitation"] = row["limitation"].replace(
        "The OpenFOAM local sizing round trip remains open.",
        "Native 3D wall diagnostics can open Local size on a compatible current component and topology. "
        "Automatic global sizing honors scoped sizes. A native pre-solve mesh check and automatic before/after reference remain open.")


def record_native_face_comparison(rows):
    row = rows["register:M3"]
    row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_pin_insert"
    row["interaction"] += " and experiments/p3d/design-review/native-face-comparison.png"
    row["limitation"] = row["limitation"].replace(
        "A native pre-solve mesh check and automatic before/after reference remain open.",
        "The project retains one compatible native reference and its last applied physical range. "
        "CSV includes both exact face populations. A native pre-solve mesh check and automatic opening remain open.")


def record_stationary_beam(rows):
    scientific = ("experiments/p3d/test_beam.py::test_cantilever and "
                  "experiments/p3d/test_beam.py::test_oblique_axial_force_and_torque")
    interaction = ("experiments/p3d/design-review/p3d-beam-endpoints.png and "
                   "experiments/p3d/design-review/p3d-beam-shape.png")
    implementation = ["studio/core/geometry.py", "studio/core/meshing.py", "studio/core/physics.py",
                      "studio/engineering/beam.py", "studio/engineering/science.py", "studio/engineering/fields.py",
                      "studio/engineering/native.py", "web/scene.py", "web/src/Science.tsx"]
    limitation = (
        "Stationary small-displacement Timoshenko beam on one straight line embedded in global XYZ. "
        "Constant isotropic section, linear mesh, one clamp and optional force and moment at the free tip. "
        "Results retains native global displacement, rotation and clamp reactions with a force and moment balance. "
        "Multiple members, distributed loads, general restraints, beam dynamics and shells remain open.")
    for kind, title in (
        ("geom.line", "Geometry > Line Segment"),
        ("physics.beam", "Physics > Beam"),
        ("beam.section", "Beam > Elastic Beam Section"),
        ("beam.fixed", "Beam > Fixed End"),
        ("beam.tip", "Beam > Point Force and Moment"),
    ):
        entry = dict(state="Verified bounded", ui=title, implementation=implementation.copy(),
                     scientific=scientific, interaction=interaction, limitation=limitation)
        rows.setdefault("node:"+kind, {}).update(entry)
        if kind.startswith("beam."):
            rows.setdefault("feature:"+kind, {}).update(entry)
    for key in ("register:G2", "node:results.derived", "node:plot.deform"):
        entry = rows[key]
        entry["scientific"] += " and " + scientific
        entry["interaction"] = " and ".join(filter(None, (entry["interaction"], interaction)))
        entry["limitation"] += " Includes the bounded stationary straight-beam route."


def record_beam_line_load(rows):
    scientific = "experiments/p3d/test_beam.py::test_uniform_line_load_on_cantilever"
    interaction = ("experiments/p3d/design-review/p3d-distributed-beam-authoring.png and "
                   "experiments/p3d/design-review/p3d-distributed-beam-results.png")
    implementation = ["studio/core/physics.py", "studio/engineering/beam.py", "studio/engineering/science.py",
                      "studio/engineering/formulations.py", "web/src/Science.tsx"]
    limitation = ("One uniform force per reference length on a single stationary linear beam in global XYZ. "
                  "May be used with the existing tip force and moment. Native clamp reactions are checked against "
                  "the distributed resultant and its moment arm. Varying or timed line loads, distributed couples "
                  "and multiple members remain open.")
    for prefix in ("node:", "feature:"):
        rows[prefix+"beam.line_load"] = dict(state="Verified bounded", ui="Beam > Distributed Line Load",
                                            implementation=implementation, scientific=scientific,
                                            interaction=interaction, limitation=limitation)
    for key in ("node:physics.beam", "node:beam.section", "node:beam.fixed", "node:beam.tip",
                "feature:beam.section", "feature:beam.fixed", "feature:beam.tip", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and " + scientific
        row["interaction"] = " and ".join(filter(None, (row["interaction"], interaction)))
        row["limitation"] = row["limitation"].replace("Multiple members, distributed loads, general restraints,",
                                                      "Multiple members, varying line loads, general restraints,")
        row["limitation"] += " " + limitation


def record_beam_modes(rows):
    for key in ("node:physics.beam", "node:study.eigen", "node:results.datasets", "node:plot.deform", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row.get("implementation", []) + [
            "studio/core/physics.py", "studio/core/sif.py", "studio/engineering/fields.py",
            "studio/engineering/native.py", "web/scene.py", "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row["scientific"],
            "experiments/p3d/test_beam.py::test_unloaded_beam_modes")))
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-beam-flexural-mode.png and "
            "experiments/p3d/design-review/p3d-beam-torsional-mode.png")))
        if key == "register:P3":
            row.update(state="Partially qualified", ui="Beam Eigenfrequency and Results")
        row["limitation"] = row.get("limitation", "").replace("beam dynamics and shells remain open.",
                                                      "forced and transient beam dynamics remain open.")
        row["limitation"] += (" Unloaded cantilever eigenfrequencies use consistent native Timoshenko mass. "
                              "Results retains Cartesian displacement and rotation for every mode, with arbitrary "
                              "amplitudes. Pure twist uses the rotation field when the centerline motion is negligible. "
                              "Prestress, buckling and more general restraints remain open for the beam route.")



def record_harmonic_beam(rows):
    for key in ("node:physics.beam", "node:beam.tip", "node:study.freq", "node:results.datasets",
                "node:results.derived", "node:plot.deform", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/physics.py", "studio/engineering/fields.py", "studio/engineering/native.py",
            "web/scene.py", "web/src/scene.ts", "web/src/AnalysisWorkbench.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row["scientific"],
            "experiments/p3d/test_beam.py::test_harmonic_beam")))
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-harmonic-beam-shape.png and "
            "experiments/p3d/design-review/p3d-harmonic-beam-torsion-response.png")))
        row["limitation"] = row["limitation"].replace("forced and transient beam dynamics remain open.",
                                                      "transient beam dynamics remain open.")
        row["limitation"] += (" A serial undamped straight cantilever supports forced frequency response. "
                              "Archived translations and rotations retain the native real and imaginary parts. "
                              "The control checks axial and torsional waves and the signed bending transition "
                              "across the first in-plane resonance. Finite amplitude near resonance requires "
                              "a damping law or another qualified model.")


def record_transient_beam(rows):
    for key in ("node:physics.beam", "node:beam.tip", "node:beam.line_load", "node:study.time",
                "node:func.interp", "node:results.datasets", "node:results.derived", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py",
            "studio/engineering/native.py", "studio/engineering/fields.py", "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row["scientific"],
            "experiments/p3d/test_beam.py::test_transient_beam_wave")))
        row["interaction"] = " and ".join(filter(None, (row["interaction"],
            "experiments/p3d/design-review/p3d-beam-wave-input.png and "
            "experiments/p3d/design-review/p3d-beam-wave-history.png")))
        row["limitation"] = row["limitation"].replace("transient beam dynamics remain open.", "")
        row["limitation"] += (" Serial Bossak dynamics starts from rest on the original straight beam mesh. "
                              "Time tables can drive global point forces, point moments and uniform distributed forces. "
                              "The control checks all nodes against axial and torsional wave solutions and Results "
                              "retains the submitted tables and native displacement and rotation.")

def record_beam_section_resultants(rows):
    for key in ("node:physics.beam", "node:beam.section", "feature:beam.section", "node:results.derived",
                "node:results.datasets", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/beam.py", "studio/engineering/fields.py", "web/src/fieldCatalogue.ts", "web/src/scene.ts"]))
        row["scientific"] += (" and experiments/p3d/test_beam.py::test_cantilever and archived controls "
                              "for the loaded line and oblique axial and torsional beam")
        row["interaction"] += (" and experiments/p3d/design-review/p3d-beam-resultant-shape.png and "
                               "experiments/p3d/design-review/p3d-beam-resultant-profile.png")
        row["limitation"] += (" Six statically determinate section resultants are recovered at archived nodes "
                              "from the stationary beam's distal loads. Their root values balance the original "
                              "native clamp reactions. Profiles interpolate the original line samples and can "
                              "color the independently deformed centerline. Distributed couples, multiple "
                              "members, sectional stresses and dynamic section loads remain open.")


def record_piecewise_beam(rows):
    implementation = ["studio/core/physics.py", "studio/engineering/beam.py", "studio/engineering/native.py",
                      "studio/engineering/science.py", "web/src/Science.tsx"]
    scientific = "experiments/p3d/test_beam.py::test_two_section_beam_axial_extension_and_torsion"
    interaction = ("experiments/p3d/design-review/p3d-two-section-beam-sections.png and "
                   "experiments/p3d/design-review/p3d-two-section-beam-profile.png")
    limitation = ("A straight conforming beam can use piecewise constant section properties and materials along "
                  "connected collinear segments with shared axes. The two-segment stationary control verifies "
                  "native displacement, rotation, clamp reactions and equilibrium across the common node. "
                  "Frames, general joints and dynamic segment loads remain open.")
    for prefix in ("node:", "feature:"):
        rows.setdefault(prefix+"beam.segment_section", {}).update(
            state="Verified bounded", ui="Beam > Beam Segment Section", implementation=implementation,
            scientific=scientific, interaction=interaction, limitation=limitation)
    for key in ("node:geom.line", "node:physics.beam", "node:beam.section", "feature:beam.section",
                "node:results.datasets", "node:results.derived", "register:P3", "register:G2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = (row.get("limitation") or "") + " " + limitation


def record_beam_segment_loads(rows):
    scientific = "experiments/p3d/test_beam.py::test_segment_line_loads_on_a_cantilever"
    interaction = ("experiments/p3d/design-review/p3d-segment-beam-loads.png and "
                   "experiments/p3d/design-review/p3d-segment-beam-shear.png")
    for key in ("node:beam.line_load", "feature:beam.line_load", "node:beam.segment_section",
                "feature:beam.segment_section", "node:physics.beam", "node:beam.section", "feature:beam.section",
                "node:beam.fixed", "feature:beam.fixed", "node:beam.tip", "feature:beam.tip", "node:geom.line",
                "node:results.datasets", "node:results.derived", "register:P3", "register:G2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/beam.py", "studio/engineering/science.py", "web/src/Science.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        limitation = (row.get("limitation") or "").replace("Distributed load uses the entire beam. ", "").replace(
            "Varying or timed line loads, distributed couples and multiple members remain open.",
            "Distributed couples and multiple members remain open.")
        row["limitation"] = (limitation + " Stationary line loads apply independently to disjoint spans. "
                             "The three-segment control includes an unloaded middle span and verifies "
                             "native clamp reactions, displacements and archived force and moment fields. "
                             "Dynamic segment loads and continuous spatial variation remain open.").strip()


def record_dynamic_beam_segment_loads(rows):
    scientific = "experiments/p3d/test_beam.py::test_dynamic_line_loads_on_separate_beam_segments"
    interaction = ("experiments/p3d/design-review/p3d-dynamic-segment-schedules.png and "
                   "experiments/p3d/design-review/p3d-dynamic-segment-profile.png")
    for key in ("node:beam.line_load", "feature:beam.line_load", "node:physics.beam",
                "node:study.freq", "node:study.time", "node:results.derived", "register:P3"):
        row = rows[key]
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = (row.get("limitation") or "").replace(
            "Dynamic segment loads and continuous spatial variation remain open.", "Continuous spatial variation remains open.")
        row["limitation"] += (" Separate straight beam segments carry their own harmonic and transient axial "
                              "force density in the native qualification. Archived time tables retain domain "
                              "assignments. Dynamic section resultants and general frames remain open.")


def record_offset_sensor_arm(rows):
    for key in ("file:tools/dev_manager.py", "node:geom.line", "node:physics.beam", "node:beam.tip", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + ["tools/tutorial_models.py"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_offset_sensor_arm"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-offset-sensor-arm-gallery.png and "
                               "experiments/p3d/design-review/p3d-offset-sensor-arm-guide.png")
        row["limitation"] += (" The editable sensor arm compares centered and eccentric loads on the same "
                              "line mesh. The load is reduced to an equivalent force and couple at the tip.")


def record_sensor_rail_lesson(rows):
    for key in ("file:tools/dev_manager.py", "node:beam.line_load", "feature:beam.line_load",
                "node:results.datasets", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_loaded_sensor_rail"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-loaded-sensor-rail-gallery.png and "
                               "experiments/p3d/design-review/p3d-loaded-sensor-rail-lesson-shear.png")
        row["limitation"] += (" The editable sensor rail lesson varies one line-load component on the same mesh. "
                              "Its 61-point guided shear profiles retain the original solution and field identities.")


def record_cylindrical_shell(rows):
    assessment = dict(
        state="Verified bounded",
        implementation=["studio/core/geometry.py", "studio/core/meshing.py", "studio/core/physics.py",
                        "studio/core/sif.py", "studio/engineering/science.py", "studio/engineering/fields.py",
                        "studio/engineering/native.py", "web/scene.py"],
        scientific="experiments/p3d/test_shell.py::test_pressurized_quarter_cylinder",
        interaction="experiments/p3d/design-review/p3d-shell-radial-shape.png",
        limitation=("Stationary isotropic Reissner–Naghdi shell on one quarter-cylinder with constant thickness, "
                    "uniform surface pressure and three specified symmetry planes. Native mapped quadrilaterals "
                    "retain XYZ coordinates. Field Results includes radial displacement and change in director. "
                    "General curved CAD, arbitrary supports, laminates, recovered layer stresses and shell dynamics remain open."),
    )
    for kind, title in (
        ("geom.shellCylinder", "Geometry > Quarter Cylinder Surface"),
        ("physics.shell", "Physics > Shell"),
        ("shell.section", "Shell > Elastic Shell Section"),
        ("shell.symmetry", "Shell > Shell Symmetry"),
        ("shell.pressure", "Shell > Normal Pressure"),
    ):
        rows.setdefault("node:"+kind, {}).update(assessment, ui=title)
        if kind.startswith("shell."):
            rows.setdefault("feature:"+kind, {}).update(assessment, ui=title)
    for key in ("register:G2", "node:results.derived", "node:plot.deform"):
        row = rows[key]
        row["scientific"] += " and " + assessment["scientific"]
        row["interaction"] += " and " + assessment["interaction"]
        row["limitation"] += " Includes the bounded stationary quarter-cylinder shell route."


def record_rectangular_shell(rows):
    scientific = "experiments/p3d/test_shell.py::test_clamped_rectangular_shell"
    interaction = "experiments/p3d/design-review/p3d-flat-shell-bending.png"
    implementation = rows["node:physics.shell"]["implementation"]
    limitation = ("Stationary small-deflection bending of one isotropic rectangular mid-surface in XY "
                  "with constant thickness, uniform normal pressure and clamped boundary curves.")
    for prefix in ("node:", "feature:"):
        rows.setdefault(prefix+"shell.clamped", {}).update(
            state="Verified bounded", ui="Shell > Clamped Shell Edge", implementation=implementation,
            scientific=scientific, interaction=interaction, limitation=limitation)
    for key in ("node:geom.rectangle", "node:physics.shell", "node:shell.section", "feature:shell.section",
                "node:shell.pressure", "feature:shell.pressure", "register:G2", "node:results.datasets",
                "node:results.derived", "node:plot.deform"):
        row = rows[key]
        row["scientific"] = ((row.get("scientific") or "") + " " + scientific).strip()
        row["interaction"] = ((row.get("interaction") or "") + " " + interaction).strip()
        row["limitation"] = ((row.get("limitation") or "") + " " + limitation).strip()


def record_rectangular_shell_modes(rows):
    scientific = "experiments/p3d/test_shell.py::test_unloaded_rectangular_shell_modes"
    interaction = "experiments/p3d/design-review/p3d-shell-flexural-mode.png"
    limitation = ("Unloaded modes of a homogeneous isotropic XY rectangular shell with a clamped edge. "
                  "Native displacement and director arrays are retained in arbitrary units. "
                  "Prestressed modes, buckling and curves in the modal route remain open.")
    for key in ("node:physics.shell", "node:study.eigen", "node:results.datasets", "node:plot.deform", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row.get("implementation", []) + [
            "studio/core/sif.py", "studio/engineering/fields.py", "studio/engineering/native.py",
            "web/scene.py", "web/src/Science.tsx"]))
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + interaction
        row["limitation"] += " " + limitation


def record_harmonic_shell_pressure(rows):
    for key in ("node:physics.shell", "node:shell.pressure", "feature:shell.pressure", "node:study.freq",
                "node:results.datasets", "node:plot.deform", "register:P3"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_shell.py::test_harmonic_rectangular_shell_pressure"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-harmonic-shell-shape.png and "
                               "experiments/p3d/design-review/p3d-harmonic-shell-director-response.png")
        row["limitation"] += (" Undamped off-resonance response of a clamped isotropic rectangular shell "
                              "to spatially uniform normal pressure. Each frequency requires a native relative "
                              "linear residual below tolerance. Complex displacement and director change "
                              "remain on the native mesh with phase view and signed point response.")


def record_transient_shell_pressure(rows):
    for key in ("node:physics.shell", "node:shell.pressure", "feature:shell.pressure", "node:study.time",
                "node:results.datasets", "node:plot.deform", "register:P3"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_shell.py::test_transient_rectangular_shell_ramp"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-shell-ramp-input.png and "
                               "experiments/p3d/design-review/p3d-shell-ramp-history.png")
        row["limitation"] += (" Native Bossak time stepping from rest for a clamped homogeneous rectangular shell. "
                              "Uniform normal pressure accepts a constant or an authored time table and retains "
                              "its submitted schedule alongside the displacement and director history.")


def record_vibrating_cover_lesson(rows):
    scientific = "experiments/p3d/test_engineering_tutorials.py::test_vibrating_cover"
    interaction = "experiments/p3d/design-review/p3d-cover-gallery.png and experiments/p3d/design-review/p3d-cover-results.png"
    for key in ("file:tools/dev_manager.py", "node:physics.shell", "node:study.eigen", "node:study.freq",
                "node:results.datasets", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + interaction
        row["limitation"] += (" The editable cover lesson compares an unloaded mode with the signed off-resonance "
                              "response and varies shell thickness on the same mapped mesh.")


def record_cylindrical_shell_dynamics(rows):
    scientific = "experiments/p3d/test_shell.py::test_quarter_cylinder_breathing"
    interaction = ("experiments/p3d/design-review/p3d-curved-shell-breathing-mode.png and "
                   "experiments/p3d/design-review/p3d-curved-shell-breathing-ramp.png")
    for key in ("node:geom.shellCylinder", "node:physics.shell", "node:shell.section", "feature:shell.section",
                "node:shell.symmetry", "feature:shell.symmetry", "node:shell.pressure", "feature:shell.pressure",
                "node:study.eigen", "node:study.freq", "node:study.time", "node:results.datasets", "node:plot.deform",
                "register:P3"):
        row = rows[key]
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + interaction
        row["limitation"] = row["limitation"].replace(" and shell dynamics remain open", " remain open")
        row["limitation"] = row["limitation"].replace("and curves in the modal route", "and general curved CAD")
        row["limitation"] += (" Unloaded breathing modes and linear forced vibration on a quarter-cylinder "
                              "with three plane symmetries. Modal, harmonic and transient radial controls "
                              "use zero Poisson ratio to isolate the membrane response.")


def record_rectangular_shell_edge_and_stress(rows):
    scientific = "experiments/p3d/test_shell.py::test_clamped_rectangular_shell"
    interaction = ("experiments/p3d/design-review/p3d-shell-layer-stress.png and "
                   "experiments/p3d/design-review/p3d-shell-layer-profile.png")
    implementation = ["studio/core/physics.py", "studio/engineering/science.py", "studio/engineering/shell.py",
                      "studio/engineering/gradients.py", "studio/engineering/fields.py", "web/src/fieldCatalogue.ts"]
    limitation = ("Stationary homogeneous rectangular shells support force per unit edge length in global XYZ. "
                  "Jacobian-weighted archived displacement and director gradients recover membrane force, "
                  "moment per width and in-plane stress at the two faces of the shell. "
                  "The layer calculation assumes one isotropic material and linear kinematics.")
    for prefix in ("node:", "feature:"):
        rows.setdefault(prefix+"shell.edge_load", {}).update(
            state="Verified bounded", ui="Shell > Shell Edge Load", implementation=implementation,
            scientific=scientific, interaction=interaction, limitation=limitation)
    for key in ("node:physics.shell", "node:shell.section", "feature:shell.section", "node:results.datasets",
                "node:results.derived", "node:plot.deform", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + implementation))
        row["scientific"] = " and ".join(dict.fromkeys(row["scientific"].split(" and ") + [scientific]))
        row["interaction"] += " and " + interaction
        row["limitation"] += " " + limitation


def record_polygon_shell(rows):
    scientific = "experiments/p3d/test_shell.py::test_polygon_shell_membrane"
    interaction = ("experiments/p3d/design-review/p3d-polygon-shell-shape.png and "
                   "experiments/p3d/design-review/p3d-polygon-shell-profile.png")
    implementation = ["studio/core/geometry.py", "studio/core/meshing.py", "studio/engineering/native.py",
                      "studio/engineering/shell.py", "web/scene.py"]
    for key in ("node:geom.polygon", "node:physics.shell", "node:shell.edge_load", "feature:shell.edge_load",
                "node:results.datasets", "node:results.derived", "register:P3", "register:G2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        limitation = (" A filled planar shell polygon supports a native linear triangular mesh and stationary "
                      "global edge loads. A stepped outline verifies uniform membrane tension, zero bending, "
                      "the selected triangular area and both recovered face stresses.")
        row["limitation"] = (row.get("limitation") or "") + limitation


def record_simple_shell_supports(rows):
    implementation = ["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py", "web/src/Science.tsx"]
    scientific = "experiments/p3d/test_shell.py::test_simply_supported_shell_bending_and_first_mode"
    interaction = ("experiments/p3d/design-review/p3d-simply-supported-editor.png and "
                   "experiments/p3d/design-review/p3d-simply-supported-mode.png")
    limitation = ("Cartesian edges of a homogeneous flat shell admit hard simple support with optional in-plane "
                  "normal restraint. The numerical control covers stationary bending and the first unloaded mode "
                  "on four edges of a square with in-plane restraint on two orthogonal edges.")
    for prefix in ("node:", "feature:"):
        rows.setdefault(prefix+"shell.simple", {}).update(
            state="Verified bounded", ui="Shell > Simply Supported Shell Edge", implementation=implementation,
            scientific=scientific, interaction=interaction, limitation=limitation)
    for key in ("node:physics.shell", "node:study.eigen", "node:results.datasets", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = (row.get("limitation") or "") + " " + limitation


def record_local_shell_sections(rows):
    scientific = "experiments/p3d/test_shell.py::test_segmented_shell_with_distinct_thickness"
    interaction = ("experiments/p3d/design-review/p3d-segmented-shell-sections.png and "
                   "experiments/p3d/design-review/p3d-segmented-shell-profile.png")
    implementation = ["studio/core/geometry.py", "studio/core/meshing.py", "studio/core/physics.py",
                      "studio/engineering/native.py", "studio/engineering/science.py", "web/src/Science.tsx"]
    limitation = (" A stationary flat shell can use connected planar domains with disjoint local thicknesses. "
                  "The native membrane control verifies continuous displacement and section compliance. "
                  "Layered and dynamic local sections remain open.")
    for key in ("node:shell.local_section", "feature:shell.local_section"):
        rows[key] = dict(state="Verified bounded", ui="Shell > Local Shell Section", implementation=implementation,
                         scientific=scientific, interaction=interaction, limitation=limitation.strip())
    for key in ("node:physics.shell", "node:geom.union", "node:shell.section", "node:results.derived", "register:P3", "register:G2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = (row.get("limitation") or "") + limitation


def record_shell_region_resultants(rows):
    scientific = "experiments/p3d/test_shell.py::test_segmented_shell_with_distinct_thickness"
    interaction = "experiments/p3d/design-review/p3d-shell-regional-resultants.png"
    implementation = ["studio/engineering/shell.py", "studio/engineering/native.py", "web/src/Science.tsx"]
    for key in ("node:shell.local_section", "feature:shell.local_section", "node:physics.shell",
                "node:results.derived", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        if scientific not in (row.get("scientific") or ""):
            row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        earlier = (row.get("limitation") or "").replace(
            "Layered sections, dynamic local sections and per-region resultants remain open.",
            "Layered and dynamic local sections remain open.")
        row["limitation"] = earlier + (
            " Stationary flat triangular shell regions have independently area-weighted signed membrane forces, "
            "bending moments and face stresses with source-pinned CSV. The controls use stepped thickness "
            "under axial and transverse edge loads. This aggregate does not resolve interfacial stresses.")



def record_local_shell_modes(rows):
    scientific = "experiments/p3d/test_shell.py::test_segmented_shell_with_distinct_thickness"
    interaction = "experiments/p3d/design-review/p3d-shell-segment-mode.png"
    implementation = ["studio/engineering/science.py", "studio/core/physics.py", "studio/engineering/native.py"]
    for key in ("node:shell.local_section", "feature:shell.local_section", "node:physics.shell",
                "node:study.eigen", "node:results.datasets", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        if scientific not in (row.get("scientific") or ""):
            row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        earlier = (row.get("limitation") or "").replace(
            "Layered and dynamic local sections remain open.", "Layered sections and forced response remain open.")
        row["limitation"] = earlier + (
            " The same conforming flat shell mesh admits unloaded linear modes with local isotropic thickness. "
            "The stepped strip control checks its first axial frequency and normalized mode shape against "
            "the displacement and axial force matching conditions. Uses one solver process.")



def record_forced_spatial_shell_sections(rows):
    scientific = "experiments/p3d/test_shell.py::test_forced_dynamic_response_of_segmented_shell"
    modules = ["studio/core/physics.py", "studio/engineering/science.py", "studio/engineering/native.py", "web/src/Science.tsx"]
    for key in ("node:physics.shell", "node:shell.local_section", "feature:shell.local_section", "node:shell.edge_load",
                "feature:shell.edge_load", "node:study.freq", "node:study.time", "node:results.derived", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + modules))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-forced-segmented-shell-spectrum.png",
            "experiments/p3d/design-review/p3d-forced-segmented-shell-ramp.png")))
        earlier = (row.get("limitation") or "").replace(
            "Layered sections and forced response remain open.", "Layered sections remain open.")
        row["limitation"] = earlier + (
            " Flat shells with local thickness support native harmonic and transient forcing. "
            "The axial edge-load control checks harmonic sign reversal and a ramp propagating through "
            "the thickness step on the same mesh. Dynamic section resultants and prestress remain open.")



def record_dynamic_shell_resultants(rows):
    controls = tuple("experiments/p3d/test_shell.py::" + name for name in (
        "test_harmonic_rectangular_shell_pressure", "test_transient_rectangular_shell_ramp",
        "test_forced_dynamic_response_of_segmented_shell"))
    screenshots = ("experiments/p3d/design-review/p3d-dynamic-shell-sections-frequency.png",
                   "experiments/p3d/design-review/p3d-dynamic-shell-sections-time.png")
    implementation = ("studio/engineering/shell.py", "studio/engineering/native.py", "web/src/Science.tsx")
    for key in ("node:physics.shell", "node:shell.local_section", "feature:shell.local_section",
                "node:study.freq", "node:study.time", "node:results.derived", "register:P3"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*(row.get("implementation") or []), *implementation]))
        for channel, files in (("scientific", controls), ("interaction", screenshots)):
            previous = (row.get(channel) or "").split(" and ")
            row[channel] = " and ".join(dict.fromkeys(filter(None, (*previous, *files))))
        row["limitation"] = (row.get("limitation") or "").replace(
            "Dynamic section resultants and prestress remain open.", "Prestress remains open.") + (
            " Flat linear shells expose area-averaged membrane forces, bending moments and face stresses at "
            "each archived time or frequency. Independent strip solutions verify bending and stepped axial response. "
            "The CSV retains selected frames or the complete history with both harmonic components and source digests. "
            "Local interface stress, curved sections, layers and prestress remain outside this recovery.")


def record_shell_cutout(rows):
    scientific = "experiments/p3d/test_shell.py::test_shell_membrane_around_a_circular_cutout"
    interaction = ("experiments/p3d/design-review/p3d-shell-cutout-stress.png and "
                   "experiments/p3d/design-review/p3d-shell-cutout-profile.png")
    implementation = ["studio/core/geometry.py", "studio/core/meshing.py", "studio/engineering/native.py",
                      "studio/engineering/modeling.py", "studio/engineering/science.py"]
    for key in ("node:geom.circle", "node:geom.difference", "node:physics.shell", "node:results.derived",
                "register:P3", "register:G2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + implementation))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] = (row.get("limitation") or "") + (
            " A planar CAD Difference with a circular opening uses native triangular shell elements. "
            "The stationary tension control recovers the stress concentration under refinement. "
            "A profile through the opening reports missing values inside the void. The shell analysis uses "
            "one connected face and one homogeneous section.")


def record_plate_bending(rows):
    for key in ("node:physics.plate", "node:plate.lemm", "node:plate.load"):
        row = rows[key]
        row["implementation"].append("studio/engineering/plate.py")
        row["interaction"] += " and experiments/p3d/design-review/plate-moment.png"
        row["scientific"] += " and experiments/p3d/test_plate.py::test_square, test_bending"
        row["limitation"] += (" Bending recovery needs one stationary homogeneous isotropic Smitc domain. "
                              "No transverse shear, laminates or qualification of corner stresses.")


def record_pressure_head(rows):
    row = rows["node:physics.spf"]
    row["interaction"] += " and experiments/p3d/design-review/dynamic-pressure.png"
    row["scientific"] += " and experiments/p3d/test_meridian.py, test_flow_gradients.py, test_engineering_tutorials.py::test_metering_sleeve"
    row["limitation"] += (" Stationary nodal dynamic and total pressure use one constant-density Elmer domain. "
                          "OpenFOAM retains cell pressure expressions. No elevation or compressibility corrections.")


def record_comparison_fields(rows):
    for key in ("node:dset.cutline", "node:plot.linegraph"):
        row = rows[key]
        row["implementation"].append("web/src/ProfileLocator.tsx")
        row["interaction"] += " and experiments/p3d/design-review/strain-comparison.png"
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_pressure_adapter"
        row["limitation"] += (" Recovered stationary field comparisons require matching layouts, units and "
                              "coordinate systems. The viewport shows individual solutions A and B.")


def record_stress_loads(rows):
    row = rows["node:physics.solid"]
    row["implementation"].extend(["studio/engineering/traction.py", "studio/engineering/quadrature.py",
                                  "web/src/IntegralForm.tsx"])
    row["interaction"] += " and experiments/p3d/design-review/bracket-resultant.png"
    row["scientific"] += " and experiments/p3d/test_traction.py, test_features.py::test_bar_controls"
    row["limitation"] += (" Exterior stress resultants estimate loads on one stationary small-strain simplex "
                          "domain. Constraint reactions require independent verification.")
    row["implementation"].extend(["studio/engineering/fields.py", "web/src/Dataset.tsx"])
    row["interaction"] += " and experiments/p3d/design-review/extremum-principal-axis.png"
    row["scientific"] += " and experiments/p3d/test_strain.py::test_principal_stress_axes_follow_the_tensor_and_resolve_repeated_values"
    row["limitation"] += " Cartesian 3D principal stress extrema expose axes where the selected eigenvalue is separated."


def record_total_strain(rows):
    for key in ("node:physics.solid", "node:mp.te"):
        row = rows[key]
        row["implementation"].extend(["studio/engineering/strain.py", "studio/engineering/gradients.py"])
        row["interaction"] += " and experiments/p3d/design-review/hoop-strain.png"
        row["scientific"] += " and experiments/p3d/test_strain.py, test_cylinder.py and test_stretch.py"
        row["limitation"] += (" Recovered infinitesimal and Green–Lagrange total strain on a single stationary "
                              "simplex domain. Planar results cover only the in-plane block. Thermal expansion "
                              "is included. No decomposition into elastic and inelastic parts.")


def record_conductivity_feedback(rows):
    for key in ("node:physics.ec", "node:mp.jh", "node:material"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/link-table.png"
        row["scientific"] += " and experiments/p3d/test_conductivity.py::test_conductivity_feedback"
        row["limitation"] = row["limitation"].replace("Stationary constant properties,", "Stationary,")
        row["limitation"] += (" Electrical conductivity can follow a positive piecewise linear function of "
                              "temperature in the stationary electric currents and Joule heating pair.")
    for key in ("node:func.interp", "node:func.analytic"):
        rows[key].update(state="Partially qualified",
                         ui="Definitions > Functions > Evaluate saved function",
                         implementation=["studio/engineering/definitions.py", "web/src/Science.tsx",
                                         "web/src/ScientificChart.tsx"],
                         interaction=("experiments/p3d/design-review/link-table.png" if key.endswith("interp")
                                      else "web/qualify-science.mjs"),
                         scientific="experiments/p3b2/test_solver_controls.py::test_constant_functions",
                         limitation="One scalar argument with global parameters. No recursive expressions.")
    interp = rows["node:func.interp"]
    interp["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_link_conductivity_lesson"
    interp["limitation"] += " Up to 64 strictly ordered knots. No extrapolation."


def record_electric_recovery(rows):
    for key in ("node:physics.ec", "node:physics.es", "node:mp.jh"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "studio/engineering/electric.py",
                                 "studio/engineering/gradients.py", "web/src/fieldCatalogue.ts"]
        row["interaction"] += " and experiments/p3d/design-review/electrical-energy.png"
        row["scientific"] += " and experiments/p3d/test_electric_recovery.py"
        row["limitation"] += (" Stationary single-domain potential gradient recovery on up to 150000 linear or "
                              "quadratic simplices. Energy, displacement, current and loss require the archived "
                              "homogeneous scalar material. No cross-interface smoothing.")


def record_sleeve_cell(rows):
    heating = rows["node:mp.ech"]
    heating["implementation"].extend(["tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"])
    heating["scientific"] += ", experiments/p3d/test_engineering_tutorials.py::test_sleeve_cell"
    heating["interaction"] += " and experiments/p3d/design-review/sleeve-cell.png"


def record_ion_throat(rows):
    for key in ("node:physics.cd", "node:physics.tds", "node:tds.tp"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "studio/engineering/ion_flux.py",
                                 "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]
        row["interaction"] += " and experiments/p3d/design-review/ion-throat.png"
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_ion_throat"
        row["limitation"] += " Signed nodal diffusion, drift and total flux from sealed stationary one-way solutions. No conservative face rate inferred."


def record_parametric_profile(rows):
    rows["node:dset.paramcurve"].update(
        state="Partially qualified", ui="Results > Engineering Analysis > Location > Parametric curve",
        implementation=["studio/engineering/fields.py", "studio/engineering/analyses.py",
                        "web/src/AnalysisWorkbench.tsx", "web/src/analysisReport.ts"],
        scientific="experiments/p3d/test_polyline.py", interaction="experiments/p3d/design-review/helix.png",
        limitation="Dimensionless s and bounded real offsets from a fixed origin. Up to 256 points, distances along chords. No arbitrary model parameters.")


def record_polyline(rows):
    for key in ("node:dset.cutline", "node:plot.linegraph", "register:L8"):
        row = rows[key]
        row["ui"] += " > Location > Polyline"
        row["scientific"] += " and experiments/p3d/test_polyline.py"
        row["interaction"] += " and experiments/p3d/design-review/polyline.png"
        row["limitation"] += " Up to 32 intermediate vertices. All vertices sampled. Unsampled gaps require finer spacing."


def record_profile_coverage(rows):
    for key in ("node:dset.cutline", "node:plot.linegraph", "node:results.derived", "node:export.report", "register:L8"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/fields.py",
            "studio/engineering/analyses.py", "web/src/SpatialProbe.tsx", "web/src/analysisReport.ts"]))
        row["scientific"] += (" and experiments/p3d/test_polyline.py::test_profile_coverage_only_connects_valid_samples"
                              " and replay of archived shell runs b3f6322a90d14056ab126e56b578875a and fc63e39ba8734a268cacc886935c90ba")
        row["interaction"] += " and experiments/p3d/design-review/p3d-shell-path-coverage.png"
        row["limitation"] += (" A partial profile reports its sampled length, fraction and distance ranges. "
                              "Comparisons evaluate coverage for each original mesh and the shared difference. "
                              "Coverage follows intervals with values at both sample endpoints. Narrow gaps require finer spacing.")


def record_profile_overlay(rows):
    for key in ("node:dset.cutline", "node:plot.linegraph", "register:L8", "node:results"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([
            *row["implementation"], "studio/engineering/analyses.py", "studio/engineering/temporal_field.py",
            "web/src/AnalysisWorkbench.tsx", "web/src/analysisReport.ts",
        ]))
        row["scientific"] += " and archive replay of experiments/p3d/test_thermal_schedule.py::test_transient_radiative_ambient_and_emissivity"
        row["interaction"] += " and experiments/p3d/design-review/time-profiles-chart.png, time-profiles-compact.png"
        row["limitation"] += (" A profile can overlay two to four saved times of the same nodal quantity on one fixed Cartesian mesh. "
                              "Original element interpolation preserves gaps outside the field and exact per-frame checksums. "
                              "Moving, revolved and scoped domains are outside the overlay path.")


def record_revolved_electrode_stack(rows):
    for key, row in rows.items():
        if key == "node:physics.cd" or key.partition(":")[2] in ("cd.electrode", "cd.ies", "cd.epot", "cd.egnd", "cd.encd"):
            row["scientific"] += " and experiments/p3d/test_stack.py::test_revolved_electrode_stack"
            row["interaction"] = " and ".join(filter(None, [row["interaction"],
                "experiments/p3d/design-review/revolved-solid-electrode.png"]))
            row["limitation"] += (" Stationary concentric electrode and electrolyte with radius-weighted current "
                                  "conservation and internal kinetics. Linear and Butler–Volmer interfaces, "
                                  "potential and normal-current feed have revolved numerical controls.")


def record_section_electrode_currents(rows):
    for key in ("node:physics.cd", "node:cd.electrode", "node:cd.ies", "feature:cd.ies", "node:results"):
        row = rows[key]
        row["scientific"] += " and current-vector interface integrals in experiments/p3d/test_stack.py"
        row["interaction"] += " and experiments/p3d/design-review/revolved-electrode-current-flux.png"
        row["limitation"] += (" Archived current-density vectors are scoped to the named phase. Planar and "
                              "meridional boundary integrals use the normal of that phase and the physical measure.")


def record_revolved_stack_heating(rows):
    for key in ("node:physics.cd", "node:cd.ies", "feature:cd.ies", "node:physics.ht", "node:mp.ech", "node:results"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_stack.py::test_revolved_electrode_stack[heated]"
        row["interaction"] = " and ".join(filter(None, [row["interaction"],
            "experiments/p3d/design-review/revolved-stack-heating.png"]))
        row["limitation"] += (" A stationary concentric stack includes Joule heat in both phases and interface "
                              "activation heat. Native terminal heat reactions and volume heating use the full revolution.")


def record_meridional_time_profiles(rows):
    for key in ("node:dset.cutline", "node:plot.linegraph", "register:L8", "node:results"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace("on one fixed Cartesian mesh", "on one fixed Cartesian or meridional mesh")
        row["limitation"] = row["limitation"].replace("Moving, revolved and scoped domains", "Moving and scoped domains")
        row["scientific"] += " and experiments/p3d/test_transient_convection.py::verify_meridional_overlay"
        row["interaction"] += " and experiments/p3d/design-review/meridional-time-profiles.png"


def record_plot_annotations(rows):
    screenshot = "experiments/p3d/design-review/extremum-saved.png and extremum-export.png"
    scope = (" One named minimum or maximum on the native nodal surface is bound to its exact field and frame. "
             "PNG and report export include the marker and value. Free spatial annotations and annotations on derived geometry remain open.")
    rows["node:plot.annotation"].update(
        state="Partially qualified", ui="Results > Locate extrema > Plot options > Include extremum annotation",
        scientific="experiments/p3d/test_plots.py::test_saved_extremum_annotation_resolves_exact_mesh_and_first_tied_node",
        interaction=screenshot,
        implementation=["studio/engineering/plots.py", "web/src/ProjectPlot.tsx", "web/src/figureExport.ts"],
        limitation=scope.strip(),
    )
    for key in ("node:results", "node:plot.surface", "register:L4"):
        row = rows[key]
        row["interaction"] += " and " + screenshot
        row["limitation"] += scope


def record_meridian_heat(rows):
    row = rows["node:mp.nitf"]
    row["implementation"] = [*row["implementation"], "studio/engineering/meridian.py"]
    row["interaction"] += " and experiments/p3d/design-review/thermal-ports.png and experiments/p3d/design-review/cartridge-film.png"
    row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_oil_heater"
    row["limitation"] += " Forced convection on planar and axisymmetric linear triangles. Volume-flow weighting assumes constant density and heat capacity for mixing."


def record_meridian_transport(rows):
    for key in ("node:tds.tp", "node:physics.tds", "node:physics.spf"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "studio/engineering/meridian.py"]
        row["scientific"] += " and experiments/p3d/test_meridian_transport.py"
        row["interaction"] = (row["interaction"] or "") + " and experiments/p3d/design-review/transport-ports.png"
        row["limitation"] += " Stationary one-way transport with laminar or Stokes velocity in planar and axisymmetric sections. Boundary rates exclude diffusion."


def record_cylindrical_elasticity(rows):
    for key in ["node:physics.solid", *[prefix+"solid."+kind for prefix in ("node:", "feature:")
                                      for kind in ("disp", "bload", "roller", "symmetry")]]:
        row = rows[key]
        row["ui"] += " and 2D axisymmetric > Solid Mechanics > Results > Stress"
        row["implementation"] = [*row["implementation"], "studio/engineering/fields.py", "web/src/Dataset.tsx"]
        row["scientific"] += " and experiments/p3d/test_cylinder.py"
        if row["interaction"]:
            row["interaction"] += " and experiments/p3d/design-review/adapter-hoop.png"
        row["limitation"] = row["limitation"].replace("3D bar only.", "3D bar.")
        row["limitation"] += " Stationary axisymmetric small strain, isotropic single domain, no torsion."
    plot = rows["register:L3"]
    plot["ui"] += " and Results > Stress > Quantity > Plot field > Plot options > Shape"
    plot["implementation"] = [*plot["implementation"], "web/src/render.worker.ts"]
    plot["scientific"] += " and experiments/p3d/test_cylinder.py"
    plot["interaction"] += " and experiments/p3d/design-review/adapter-deformed.png"
    plot["limitation"] += " Planar and meridional displacement on quadratic triangles. Mirroring and deformation are separate views."
    for field in ("state", "ui", "scientific", "interaction", "implementation", "limitation"):
        rows["node:plot.deform"][field] = plot[field]
    rows["node:plot.deform"]["limitation"] += " Arbitrary displacement expressions are open."


def record_meridian_derivatives(rows):
    for key in ("register:L7", "node:physics.spf"):
        row = rows[key]
        row["ui"] += " and Results > Azimuthal vorticity > Velocity overlay"
        row["scientific"] += " and experiments/p3d/test_meridian.py::verify_pipe"
        row["interaction"] += " and experiments/p3d/design-review/sleeve-curl.png"
        row["limitation"] += (" No-swirl meridional triangles include cylindrical hoop strain. "
                              "Streamlines on the original half-section only.")


def record_meridian_flow(rows):
    # The open-boundary feature and node use the same authored transaction.
    for field in ("state", "ui", "scientific", "interaction", "implementation", "limitation"):
        rows["feature:spf.open"][field] = rows["node:spf.open"][field]
    keys = ["node:physics.spf"] + [
        prefix+"spf."+feature for prefix in ("node:", "feature:")
        for feature in ("fp", "init", "wall", "inlet", "outlet", "symmetry")
    ]
    for key in keys:
        row = rows[key]
        row["ui"] += " and Axisymmetric flow > Results > Boundary flow and pressure"
        row["implementation"] = [*row["implementation"], "studio/engineering/meridian.py", "web/src/FlowBackend.tsx"]
        row["scientific"] += " and experiments/p3d/test_meridian.py"
        row["interaction"] += " and experiments/p3d/design-review/pipe-balance.png"
        row["limitation"] = row["limitation"].replace(" Axisymmetric pending.", "")
        row["limitation"] += (" Axisymmetric stationary Elmer laminar or Stokes, single fluid without swirl. "
                              "Pressure-driven Stokes pipe with symmetry axis. No axisymmetric RANS or transient flow.")


def record_transient_section_ports(rows):
    for key in ("node:physics.spf", "node:spf.inlet", "node:spf.outlet", "node:physics.ht",
                "node:physics.tds", "node:results"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"],
            "studio/engineering/meridian.py", "studio/engineering/fields.py", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_transient_convection.py::verify_section_ports"
        row["interaction"] += (" and experiments/p3d/design-review/transient-section-ports.png"
                               " and experiments/p3d/design-review/archived-elmer-port-history.png")
        row["limitation"] += (" Fixed linear planar or meridional Elmer frames report signed flow, mean pressure "
                              "and the mixed temperature or a single species from their original fields. "
                              "Existing archives recover the verified balance without a new solve. "
                              "A saved port history preserves the boundary, quantity and original time frames.")


def record_cell_sections(rows):
    for key, image in (("register:L9", "cell-vorticity"), ("register:M3", "cell-quality")):
        row = rows[key]
        row["ui"] += " and OpenFOAM > Cell calculations > Map in Analysis"
        row["implementation"] = [*row["implementation"], "studio/engineering/flow_gradients.py", "web/src/CellMap.tsx"]
        row["scientific"] += " and experiments/p3d/test_flow_gradients.py and experiments/p3d/test_foam.py"
        row["interaction"] += f" and experiments/p3d/design-review/{image}.png"
        row["limitation"] = row["limitation"].replace(
            "Named regions, field derivatives, native cell rendering and multi-case reports are open.",
            "Named regions, general field derivatives and multi-case reports are open.")
        row["limitation"] += (" Native planar and Cartesian tetrahedral cell sections including extrema and edge ratios. "
                              "Velocity derivatives require full-rank shared-face stencils. Single-cell location only. "
                              "Face and threshold isolation remain open.")
    row = rows["register:L9"]
    row["ui"] += " and Cell calculations > Distribution in Analysis"
    row["implementation"].append("web/src/CellDistribution.tsx")
    row["scientific"] += " and experiments/p3d/test_cell_distribution.py"
    row["interaction"] += " and experiments/p3d/design-review/native-cell-distribution.png, native-cell-distribution-compact.png"
    row["limitation"] += (" The native cell distribution weighs the final archived expression by planar area or cell volume. "
                          "Threshold shares include exact equality without nodal reconstruction.")


def record_transient_cells(rows):
    row = rows["register:L9"]
    row["ui"] += " or Results > Output time > Cell calculations"
    row["implementation"] += ["studio/engineering/foam.py", "web/src/CellEvaluation.tsx", "web/src/AnalysisWorkbench.tsx"]
    row["scientific"] += " and experiments/p3d/test_foam.py::test_transient_foundation_channel"
    row["interaction"] += " and experiments/p3d/design-review/native-cell-time-frame.png"
    row["limitation"] = row["limitation"].replace("weighs the final archived expression", "weighs the selected archived expression")
    row["limitation"] += (" Native transient frames share one fixed mesh and a 64 MiB uncompressed field budget. "
                          "Foundation 13 serial and 14 MPI qualified on a planar laminar channel. "
                          "Older archives retain their original final cell queries. Temporal window reductions of native cells remain open.")


def record_cell_time_statistics(rows):
    row = rows["register:L9"]
    row["ui"] += " > Cell time statistics"
    row["implementation"] += ["studio/engineering/temporal_field.py", "web/src/CellMap.tsx"]
    row["scientific"] += " and experiments/p3d/test_foam.py::verify_cell_windows"
    row["interaction"] += " and experiments/p3d/design-review/native-cell-time-statistics.png"
    row["limitation"] = row["limitation"].replace(" Temporal window reductions of native cells remain open.", "")
    row["limitation"] += (" Fixed-mesh cellwise mean and RMS deviation of pressure, speed or a velocity component, "
                          "with linear time interpolation, native sections, distributions and archived checksums. "
                          "General expressions over windows and moving-cell statistics remain open.")


def record_cell_window_reuse(rows):
    scientific = "experiments/p3d/test_foam.py::verify_cell_windows"
    interaction = "experiments/p3d/design-review/p3d-cell-window-reuse-result.png"
    for key in ("node:results.derived", "node:results.datasets", "register:L9"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/analyses.py", "web/src/AnalysisWorkbench.tsx"]))
        evidence = row.get("scientific") or ""
        row["scientific"] = evidence if scientific in evidence else " and ".join(filter(None, (evidence, scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] += (" A saved cellwise time reduction can carry its physical interval to "
                              "a compatible archive with different saved indices. Only available native "
                              "endpoint and intermediate fields are offered. The weighted quantities "
                              "and export refer to the target's own mesh and time fields.")


def record_boundary_layers(rows):
    row = rows["node:mesh.bl"]
    row.update(
        state="Partially qualified", ui="Mesh > Boundary Layers > Show mesh",
        implementation=["studio/core/meshing.py", "studio/engineering/native.py",
                        "studio/engineering/science.py", "web/projections.py", "web/scene.py"],
        scientific=("tests/test_boundary_layers.py and tests/test_mesh_quality_inspector.py. "
                    "Sealed Gmsh and Elmer reaction–diffusion replay documented in STATE.md."),
        interaction="experiments/p3d/design-review/boundary-layer-editor.png, boundary-layer-quality.png",
        limitation=("One exterior-edge feature on a single planar or axisymmetric domain with free Gmsh meshing. "
                    "Automatic and manual first-layer thickness. Linear and quadratic mixed meshes. "
                    "The native Elmer solve was qualified for planar species transport. "
                    "3D, mapped and multidomain layers, OpenFOAM layers and broader physics qualification remain open."))
    inspector = rows["register:M3"]
    inspector["interaction"] += " and experiments/p3d/design-review/boundary-layer-quality.png"
    inspector["limitation"] += (" Native mixed planar triangles and quadrilaterals preserve one quality sample per cell "
                                "and show the true element edges. Triangle aspect ratio is unavailable on mixed meshes.")


def record_cad_authoring(rows):
    evidence = {
        "G1": ("Build geometry", "experiments/p3b1/test_cad.py::test_independent",
               "Build through an operation or finalize the geometry. Earlier verified CAD packets remain available after a failed build."),
        "G2": ("Create feature > Primitives & curves", "experiments/p3b1/test_cad.py::test_plane_selection",
               "Verified parametric rectangles, cylinders and blocks, with polygons used by editable engineering lessons. Full primitive-by-primitive numerical coverage remains open."),
        "G3": ("Create feature > Planes & profiles", "experiments/p3b1/test_cad.py::test_reference",
               "Verified work planes parallel to selected native faces, planar profiles and their extrusions. Broader revolution qualification remains open."),
        "G4": ("Geometry > Boolean operations > Partition", "experiments/p3b1/test_cad.py::test_partition_preserves_domains_and_trims_cutting_tools and ::test_independent",
               "Verified Boolean difference and native partition of planar regions with curves or solids with work-plane faces. Shared interfaces, original measure and explicit assignment review are checked. Broader Boolean and imported cutter qualification remains open."),
        "G5": ("Create feature > Transform", "experiments/p3b1/test_cad.py::test_independent and ::test_reference",
               "Verified move and copy in native construction, with identity and dependency guards. Broader array, reflection and transform qualification remains open."),
        "G6": ("Create feature > Finish", "experiments/p3b1/test_cad.py::test_edge_guard and ::test_reference",
               "Verified 3D fillet and chamfer, stale edge rejection and planar fillets in the work-plane reference. Broader corner coverage remains open."),
        "G7": ("Create feature > Import", "experiments/p3b2/test_cad_transfer.py::test_exchange_formats",
               "STEP, IGES and BREP use bounded file exchange. Real imported STEP ducts have been reused in Foundation 13 and 14. General imported assembly repair remains open."),
    }
    for key, (ui, scientific, limitation) in evidence.items():
        rows["register:"+key].update(state="Partially qualified", ui=ui, scientific=scientific,
                                     implementation=["studio/core/geometry.py", "studio/engineering/cad_worker.py",
                                                     "studio/engineering/modeling.py", "web/src/CadStudio.tsx"],
                                     limitation=limitation)
    rows["register:G4"]["interaction"] = "experiments/p3d/design-review/partition-editor.png, partition-interface.png"
    rows["node:geom.partition"] = {key: rows["register:G4"][key] for key in
                                  ("state", "ui", "implementation", "scientific", "interaction", "limitation")}


def record_step_conduction(rows):
    source = ("experiments/p3d/test_convection.py::test_stationary_conduction_on_reviewed_step and "
              "::test_step_domains_keep_a_shared_thermal_interface")
    screenshots = ("experiments/p3d/design-review/step-conduction-import.png, step-conduction-result.png, "
                   "step-conduction-profile.png and step-interface-result.png, step-interface-profile.png")
    implementation = ["studio/engineering/cad.py", "studio/engineering/cad_worker.py", "studio/engineering/native.py"]
    scope = ("Connected imported STEP solids with isolated Gmsh Tet10 meshing and stationary or time-dependent Elmer heat conduction. "
             "Verified curved bore, shared material interface, physical inputs and pinned mesh reuse across study types. "
             "Imported contact assemblies and coupled Elmer physics remain open.")
    for key, ui in (("node:geom.import", "Geometry > Import"), ("node:mesh.ftet", "Mesh > Generate mesh")):
        rows[key].update(state="Partially qualified", ui=ui, scientific=source, interaction=screenshots,
                         implementation=implementation.copy(), limitation=scope)
    for key in ("register:G7", "node:physics.ht"):
        row = rows[key]
        row["scientific"] += " and " + source
        row["implementation"] = list(dict.fromkeys([*row["implementation"], *implementation]))
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + screenshots
        row["limitation"] += " " + scope


def record_step_elasticity(rows):
    for key in ("register:G7", "node:geom.import", "node:mesh.ftet", "node:physics.solid", "node:solid.bload"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/cad.py", "studio/engineering/native.py"]))
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_linear_elasticity_on_imported_step_domains"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/step-elasticity-shape.png, step-elasticity-figure.png")
        row["limitation"] += (" Stationary small-strain isotropic elasticity reuses the isolated STEP Tet10 mesh. "
                              "Verified two bonded solids, a total force on the native end face and archived displacement.")


def record_step_dynamics(rows):
    for key in ("register:G7", "node:geom.import", "node:mesh.ftet", "node:physics.solid", "node:solid.bload",
                "node:study.eigen", "node:study.freq", "node:study.time"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/science.py",
                                                    "studio/engineering/native.py", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_dynamic_elasticity_reuses_one_imported_step_mesh"
        row["interaction"] += (" and experiments/p3d/design-review/step-dynamics-study.png, step-dynamics-mode.png, "
                               "step-dynamics-time.png and bonded-step-dynamics.png")
        row["limitation"] += (" Conforming imported STEP solids in Elmer small-strain time-dependent, unloaded modal and "
                              "harmonic studies on one reviewed Tet10 mesh. Study switching preserves authored settings "
                              "and archived runs. The two-material reference checks modal frequencies, complex response "
                              "and the transient interface reflection. Imported prestress, buckling and finite deformation remain open.")


def record_step_electrical(rows):
    for key in ("register:G7", "node:geom.import", "node:mesh.ftet", "node:physics.ec", "node:physics.es"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/science.py",
                                                    "studio/engineering/native.py"]))
        row["scientific"] += " and experiments/p3d/test_electrical.py::test_layered_electrical (3D-STEP)"
        row["interaction"] += " and experiments/p3d/design-review/step-electrical-profile.png"
        row["limitation"] += (" Stationary Elmer electrostatics and DC conduction on connected conforming STEP solids. "
                              "Two-layer voltage, capacitance and piecewise normal current passed analytical checks. "
                              "Stationary Joule heating on one STEP solid passed the quadratic temperature benchmark. "
                              "Transient and multibody Joule heating on imported geometry remain open.")
    row = rows["node:mp.jh"]
    row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/science.py",
                                                "studio/engineering/native.py"]))
    row["scientific"] += " and experiments/p3d/test_electrical.py::test_joule_profile (3D-STEP)"
    row["limitation"] += (" One imported STEP solid with stationary electric currents and heat conduction on the same mesh. "
                          "Transient and multibody imported coupling remain open.")


def record_archived_thermal_workflows(rows):
    joule = rows["node:mp.jh"]
    joule["scientific"] += " and experiments/p3d/test_joule_time.py::test_joule_time (3D-STEP)"
    joule["limitation"] = joule["limitation"].replace(
        "Transient and multibody imported coupling remain open.",
        "Transient Joule heating on one STEP solid uses temperature-dependent conductivity and "
        "reuses the stationary-study mesh. Multibody imported Joule heating remains open.")
    for key in ("register:G7", "node:geom.import", "node:mesh.ftet", "node:physics.ec", "node:physics.es"):
        rows[key]["limitation"] = rows[key]["limitation"].replace(
            "Transient and multibody Joule heating on imported geometry remain open.",
            "Stationary and transient Joule heating use one imported STEP solid. Multibody Joule heating remains open.")
    expansion = rows["node:mp.te"]
    expansion["scientific"] += " and experiments/p3d/test_expansion.py::test_expansion (STEP)"
    expansion["implementation"] = list(dict.fromkeys([*expansion["implementation"], "studio/engineering/science.py"]))
    expansion["limitation"] += (" Stationary small-strain expansion on one imported STEP solid. "
                                "Elastic and thermal calculations share the isolated tetrahedral mesh.")
    for key in ("node:ht.init", "node:study.time"):
        row = rows[key]
        row["state"] = "Partially qualified"
        row["ui"] = "Study > Time stepping > Initial temperature"
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"),
            "experiments/p3d/test_transient.py::test_transient_heat_starts_from_archived_temperature",
            "experiments/p3d/test_engineering_tutorials.py::test_laminated_spreader")))
        row["interaction"] = "experiments/p3d/design-review/restart-study.png and experiments/p3d/design-review/restart-cooldown.png"
        row["implementation"] = list(dict.fromkeys([*row.get("implementation", []), "studio/engineering/temperature_restart.py",
                                                     "studio/core/study_runner.py", "web/src/Science.tsx"]))
        row["limitation"] = (row.get("limitation", "") + " Restart from a sealed converged stationary nodal temperature "
                             "on the identical mesh in standalone transient Elmer heat conduction. "
                             "The new study starts at zero time and records the original field digest.").strip()


def record_electrical_balance(rows):
    for kind, title, screenshot in (("ec", "Current balance", "step-current-balance.png"),
                                     ("es", "Electric charge balance", "step-charge-balance.png")):
        row = rows["node:physics."+kind]
        row["ui"] += " and Results > " + title
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/electric.py",
                                                    "studio/engineering/fields.py", "web/src/Science.tsx"]))
        row["interaction"] += " and experiments/p3d/design-review/" + screenshot
        row["scientific"] += " and signed boundary sides and domain integrals in test_layered_electrical (3D, 3D-STEP)"
        row["limitation"] += (" Results recovers per-material gradients from the sealed stationary potential in "
                              "conforming 3D tetrahedra with constant scalar electrical properties. Domain-side "
                              "fluxes, integrated power or energy and exact source identifiers export to CSV.")


def record_section_electrical_balance(rows):
    for key, screenshot in (("node:physics.ec", "planar-current-balance.png"),
                            ("node:physics.es", "revolved-charge-balance.png")):
        row = rows[key]
        row["scientific"] += " and test_layered_electrical (2D, 2Daxi)"
        row["interaction"] += " and experiments/p3d/design-review/" + screenshot
        row["limitation"] += (" Planar and meridional balances use the owning triangle's gradient on each side. "
                              "Planar values are per depth. Axisymmetric rates and energies include the full revolution.")


def record_layered_joule(rows):
    evidence = "experiments/p3d/test_electrical.py::test_multibody_step_joule"
    for key in ("register:G7", "node:geom.import", "node:mesh.ftet", "node:physics.ec",
                "node:physics.es", "node:mp.jh"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace(
            "Stationary and transient Joule heating use one imported STEP solid. Multibody Joule heating remains open.",
            "Stationary and transient Joule heating support conforming connected STEP solids.")
        if key == "node:mp.jh":
            row["limitation"] = row["limitation"].replace(" Multibody imported Joule heating remains open.", "")
            row["limitation"] += (" On two conforming STEP solids, stationary power integrates separately per material "
                                  "and the temperature-clamp reactions give the removed heat. The transient reuses "
                                  "the same mesh and evaluates a separate conductivity curve in each material.")
        row["scientific"] += " and " + evidence
    row = rows["node:mp.jh"]
    row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/core/physics.py",
                                                "studio/engineering/electric.py", "tools/tutorial_models.py"]))
    row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_ceramic_heater"
    row["interaction"] += " and experiments/p3d/design-review/ceramic-heater-balance.png"


def record_radiation_enclosure(rows):
    source = ("experiments/p3d/test_convection.py::test_closed_radiation_enclosure and "
              "experiments/p3d/test_convection.py::test_transient_radiation_enclosure")
    views = ("experiments/p3d/design-review/closed-radiation-enclosure.png and vacuum-capsule-gallery.png "
             "and transient-radiation-enclosure.png")
    scope = ("Stationary and transient 3D diffuse-gray exchange in one closed enclosure uses Elmer HeatSolveVec "
             "on a linear tetrahedral mesh. The native mesh check verifies closed radiating shells. Results archives "
             "surface means and native prescribed-temperature reactions at each saved output. Open, transmitting "
             "and participating-media formulations remain open.")
    implementation = ["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/thermal.py",
                      "studio/engineering/native.py", "web/src/Science.tsx", "tools/tutorial_models.py"]
    for key in ("node:ht.enclosure", "feature:ht.enclosure"):
        rows.setdefault(key, {}).update(state="Partially qualified", ui="Physics > Surface-to-Surface Radiation",
                                        implementation=implementation, scientific=source, interaction=views, limitation=scope)
    for key in ("node:physics.ht", "node:results.derived", "register:O6"):
        rows[key]["scientific"] += " and " + source
        rows[key]["interaction"] += " and " + views
        rows[key]["limitation"] += " " + scope


def record_conductive_balance(rows):
    for key in ("node:physics.ht", "node:ht.solid", "node:geom.import", "node:results.derived"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"],
            "studio/engineering/thermal.py", "studio/engineering/quadrature.py", "web/src/Science.tsx"]))
        row["scientific"] += (" and experiments/p3d/test_convection.py::test_step_domains_keep_a_shared_thermal_interface"
                              " and ::test_quadratic_tetrahedron_face_gradients and ::test_rotated_orthotropic_heat_flux"
                              " and experiments/p3d/test_conductivity.py::test_stationary_wall_uses_conductivity_interpolated_at_temperature")
        row["interaction"] += (" and experiments/p3d/design-review/step-conductive-balance.png"
                               " and experiments/p3d/design-review/temperature-law-heat-balance.png")
        row["limitation"] += (" Stationary 3D conduction reports interior and exterior heat rates with one-sided tetrahedral "
                              "gradients, physical surface measures and the sealed scalar, tensor or temperature-dependent conductivity.")



def record_section_heat_balance(rows):
    for key in ("node:physics.ht", "node:ht.solid", "node:results"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_convection.py::test_conductive_heat_across_section_materials"
        row["interaction"] += (" and experiments/p3d/design-review/planar-conductive-balance.png"
                               " and experiments/p3d/design-review/revolved-conductive-balance.png")
        row["limitation"] += (" Planar and meridional Fourier balances integrate the owning triangle on each side. "
                              "The planar tensor and radial scalar controls verify the signed boundary rates.")

def record_step_thermoelastic_reactions(rows):
    evidence = "experiments/p3d/test_expansion.py::test_step_series_expansion"
    for key in ("register:G7", "node:geom.import", "node:physics.solid", "node:solid.fixed",
                "node:solid.disp", "node:mp.te"):
        row = rows[key]
        row["scientific"] += " and " + evidence
        row["interaction"] += " and experiments/p3d/design-review/step-support-reactions.png"
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/science.py",
                                                    "studio/engineering/traction.py", "web/src/Science.tsx"]))
    expansion = rows["node:mp.te"]
    expansion["limitation"] = expansion["limitation"].replace(
        "One domain in 3D, plane stress, plane strain or axisymmetry.",
        "Connected domains in stationary 3D and one domain in plane stress, plane strain or axisymmetry.").replace(
        "Stationary small-strain expansion on one imported STEP solid.",
        "Stationary small-strain expansion on conforming connected STEP solids.")
    for key in ("node:physics.solid", "node:solid.fixed", "node:solid.disp"):
        row = rows[key]
        row["ui"] += " and Results > Support reactions"
        row["limitation"] = row["limitation"].replace(" Constraint reactions require independent verification.", "")
        row["limitation"] += (" Stationary 3D small-strain runs archive native reactions for fixed and prescribed "
                              "Cartesian displacements. The CSV binds the nodal-load checksum to the source.")


def record_transient_thermoelasticity(rows):
    for key in ("node:mp.te", "node:physics.ht", "node:physics.solid", "node:study.time", "node:geom.import",
                "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_expansion.py::test_time_dependent_thermoelastic_stack"
        row["interaction"] += " and experiments/p3d/design-review/transient-step-thermoelastic.png"
        row["limitation"] += (" Time-dependent small-strain 3D thermoelasticity solves heat first, then advances Bossak "
                              "structural dynamics. Conforming STEP and fixed supports are supported. The archive retains "
                              "temperature, stress and displacement at each saved time.")
        if key != "node:geom.import":
            row["scientific"] += " and experiments/p3d/test_expansion.py::test_transient_thermoelastic_section"
            row["interaction"] += (" and experiments/p3d/design-review/thermal-stress-plane-strain.png"
                                   " and experiments/p3d/design-review/thermal-stress-axisymmetric.png")
            row["limitation"] += (" The same heat-first time stepping supports plane stress, plane strain and axisymmetry "
                                  "on single-domain sections. Frame changes retain the selected physical stress component.")


def record_support_moments(rows):
    for key in ("node:physics.solid", "node:solid.fixed", "node:solid.disp", "node:results.derived"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_handoff.py::test_linear_elasticity_on_imported_step_domains"
        row["interaction"] += " and experiments/p3d/design-review/step-support-moments.png"
        row["limitation"] += (" Stationary 3D Cartesian support moments use native nodal reactions in undeformed coordinates, "
                              "with an editable origin. Existing eligible archives use the original constraint assignments.")


def record_interpolated_temperature(rows):
    for key in ("node:ht.init", "node:study.time"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace(
            "on the identical mesh in standalone transient Elmer heat conduction. The new study starts at zero time and "
            "records the original field digest.",
            "in transient Elmer heat conduction and Joule heating. The new study starts at zero time. Exact-copy restart uses "
            "the original mesh. Cross-mesh restart uses nodal interpolation on identical conforming CAD and requires "
            "complete target coverage, with both mesh identities and the mapped field digest in Results.")
        row["interaction"] += (" and experiments/p3d/design-review/remeshed-start-study.png and remeshed-start-results.png "
                               "and joule-preheat-results.png")
        row["scientific"] += " and experiments/p3d/test_joule_time.py::test_joule_time (3D-STEP archived preheat)"
    rows["node:mp.jh"]["limitation"] += " A transient study can use a sealed stationary temperature and recompute the potential."
    rows["node:mp.jh"]["interaction"] += " and experiments/p3d/design-review/joule-preheat-results.png"


def record_composed_selections(rows):
    evidence = dict(
        state="Partially qualified", ui="Geometry > Combine Selections > Physics > Assignment source",
        implementation=["studio/core/geometry.py", "studio/engineering/modeling.py", "studio/engineering/science.py",
                        "web/src/CadStudio.tsx", "web/src/Science.tsx"],
        scientific=("experiments/p3b1/test_cad.py::test_composed_geometry_selections_recompute_after_parameter_change "
                    "and experiments/p3b2/test_science.py::test_geometry_selection_changes_require_assignment_review_without_remeshing"),
        interaction="experiments/p3d/design-review/composed-selection-editor.png, composed-selection-review.png",
        limitation=("Union, intersection, difference and complement of earlier geometry selections at one level "
                    "within a component. A changed membership requests review before reuse in Physics. "
                    "Compatible meshes survive edits to the composition. Sphere and cylinder selectors and "
                    "direct assignment of a composed set to a saved Results query remain open."))
    for key in ("node:geom.unionsel", "node:geom.diffsel", "node:geom.compsel", "node:geom.setsel", "register:S2"):
        rows.setdefault(key, {}).update(evidence)


def record_radial_selections(rows):
    scientific = ("experiments/p3b1/test_cad.py::test_radial_geometry_selections_use_native_centroids_and_box_extents "
                  "and experiments/p3b2/test_science.py::test_planar_ball_selection_keeps_compatible_mesh_and_reviewed_temperature")
    rendered = "experiments/p3d/design-review/radial-selection-editor.png, radial-selection-members.png"
    limits = ("Native centroid inclusion and explicitly labelled bounding-box containment or overlap. "
              "A ball uses a disk in planar geometry. Cylinders support the principal axes and an optional inner radius. "
              "General oblique cylinders and exact curved-solid intersections remain open.")
    for key in ("node:geom.ballsel", "node:geom.cylsel"):
        rows[key].update(state="Partially qualified", ui="Geometry > Import & selection > Ball or Cylinder Selection",
                         implementation=["studio/core/geometry.py", "studio/engineering/modeling.py", "web/src/CadCommands.tsx"],
                         scientific=scientific, interaction=rendered, limitation=limits)
    rows["node:geom.boxsel"].update(
        state="Partially qualified", ui="Geometry > Box Selection",
        implementation=["studio/core/geometry.py", "studio/engineering/modeling.py", "web/src/CadCommands.tsx"],
        scientific="experiments/p3b1/test_cad.py::test_composed_geometry_selections_recompute_after_parameter_change",
        interaction="experiments/p3d/design-review/composed-selection-review.png",
        limitation="Axis-aligned bounds with optional unbounded coordinates and box containment or overlap.")
    for key in ("node:geom.unionsel", "node:geom.diffsel", "node:geom.compsel", "node:geom.setsel", "register:S2"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace("Sphere and cylinder selectors and direct assignment", "Direct assignment")
    row = rows["register:S2"]
    row["ui"] += " or Ball and Cylinder Selection"
    row["scientific"] += " and " + scientific
    row["interaction"] += " and " + rendered
    row["limitation"] += " " + limits


def record_archived_selection_analysis(rows):
    scientific = "experiments/p3b2/test_science.py::test_planar_ball_selection_keeps_compatible_mesh_and_reviewed_temperature"
    rendered = "experiments/p3d/design-review/archived-named-integration.png"
    limit = ("Integral and mean can bind an archived named domain or boundary set to an exact solution revision, "
             "with original members and checksummed exports. Prepared single-component runs only. "
             "Named sets for sweep cases, particles and native face or cell analyses remain open.")
    for key in ("register:S2", "register:L9"):
        row = rows[key]
        row["ui"] += " and Results > Integral and mean > Archived named set"
        row["implementation"] += ["studio/engineering/analyses.py", "web/src/IntegralForm.tsx"]
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + rendered
        row["limitation"] = row["limitation"].replace(" Direct assignment of a composed set to a saved Results query remain open.", "")
        row["limitation"] += " " + limit
    for key in ("node:geom.unionsel", "node:geom.diffsel", "node:geom.compsel", "node:geom.setsel"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace(" Direct assignment of a composed set to a saved Results query remain open.",
                                                        " Prepared archived sets are available to Integral and mean.")


def record_velocity_gradients(rows):
    for key in ("register:L7", "node:physics.spf"):
        row = rows[key]
        row["ui"] += " and Results > Vorticity, shear rate, divergence or Q criterion"
        row["implementation"] = [*row["implementation"], "studio/engineering/flow_gradients.py", "web/src/resultView.ts"]
        row["scientific"] += " and experiments/p3d/test_flow_gradients.py"
        row["interaction"] += " and experiments/p3d/design-review/bend-Q.png"
        row["limitation"] += " Nodal velocity gradients on stationary single-region Cartesian Elmer simplices up to 150000 elements."


def record_section_flow(rows):
    for node, image in (("arrow", "mixer-arrows"), ("streamline", "mixer-section")):
        row = rows["node:plot."+node]
        row["ui"] += " and Results > Cut plane > In-plane velocity"
        row["implementation"] = [*row["implementation"], "web/projections.py", "web/src/PlotControls.tsx"]
        row["interaction"] += f" and experiments/p3d/design-review/{image}.png"
        row["scientific"] += " and experiments/p3b2/test_projection.py"
        row["limitation"] = "Stationary planar or projected velocity on an arbitrary 3D cut. Linearized triangles. No spatial, transient or cell-field streamlines."
    rows["register:L7"].update(
        state="Partially qualified", ui="Results > Velocity or Exterior Field Calculation",
        implementation=["web/src/flowLines.ts", "web/src/FlowControls.tsx", "web/src/PolarResponse.tsx"],
        scientific="web/src/flowLines.test.mjs and experiments/p3d/test_sphere.py",
        interaction="experiments/p3d/design-review/mixer-section.png and experiments/p3d/design-review/scattered-pattern.png",
        limitation="Stationary velocity in a plane. Acoustic pressure at finite distance. General spatial vectors remain open.")


def record_spatial_streamlines(rows):
    row = rows["node:plot.streamline"]
    row["ui"] += " and Results > Fields & probes > Velocity > Spatial streamlines"
    row["implementation"] += ["studio/engineering/streamlines.py", "studio/core/particles.py",
                              "web/src/AnalysisWorkbench.tsx", "web/src/analysisReport.ts"]
    row["scientific"] += (" and tests/test_particles.py::test_signed_arc_length_separates_snapshot_speed_from_distance"
                          " and experiments/p3d/test_engineering_tutorials.py::verify_bend")
    row["interaction"] += (" and experiments/p3d/design-review/spatial-duct-streamlines.png"
                           " and experiments/p3d/design-review/spatial-streamline-analysis.png")
    row["limitation"] = ("In-plane paths use the projected field on linearized triangles. Spatial curves integrate the "
                         "direction of one sealed stationary or transient snapshot on fixed Cartesian tetrahedra in one "
                         "fluid domain. Includes OpenFOAM nodal reconstruction. One point or up to eight line seeds, "
                         "with both directions, length caps and boundary stops. Native cell-centred, moving and scoped "
                         "multiregion paths and tube rendering remain open.")


def record_scattering_sphere(rows):
    for prefix in ("node:", "feature:"):
        for name in ("acpr.swr", "acpr.efc"):
            row = rows[prefix+name]
            row["implementation"] = [*row["implementation"], "studio/engineering/scattering.py"]
            row["interaction"] += " and experiments/p3d/design-review/scattered-pattern.png"
            row["limitation"] += " Cartesian plane-wave incidence requires one homogeneous domain and a closed outer sphere."
    rows["register:P7"].update(
        state="Partially qualified", ui="Physics > Pressure Acoustics and Results > Pressure fields",
        implementation=["studio/engineering/science.py", "studio/core/physics.py", "studio/engineering/native.py",
                        "studio/engineering/scattering.py", "web/src/Science.tsx", "web/src/Dataset.tsx"],
        scientific="experiments/p3d/test_acoustics.py and experiments/p3d/test_sphere.py",
        interaction="web/qualify-acoustics.mjs and experiments/p3d/design-review/scattered-level.png",
        limitation="Planar and 3D frequency-domain pressure. Spherical radiation, exterior receivers and plane-wave scattering require 3D. No transient acoustics.")


def record_grid_exposure(rows):
    for key in ("node:results.dose", "register:O7"):
        row = rows[key]
        row["ui"] += " and Results > Optical report > Grid quantity"
        row["implementation"] = [*row["implementation"], "web/src/ExposureDistribution.tsx", "web/src/OpticalVolume.tsx"]
        row["scientific"] += " and experiments/p3d/test_optical.py::test_two_lines and web/src/opticalGrid.test.mjs"
        row["interaction"] += " and experiments/p3d/design-review/grid-exposure.png"
        row["limitation"] = row["limitation"].replace("General historical static dose editing remains open.",
            "Archived static exposure maps use full measurement voxels, including voids. Tetrahedra and face editing remain open.")


def record_trough(rows):
    for key in ("node:optics.detector", "register:O8"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "tools/tutorial_models.py"]
        row["interaction"] += " and experiments/p3d/design-review/solar-coating.png"
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_solar_trough"


def record_translation(rows):
    row = rows["register:S3"]
    row["implementation"] = [*row["implementation"], "web/src/CadStudio.tsx"]
    row["interaction"] += " and experiments/p3d/design-review/review-translated.png"
    row["limitation"] += " Exterior group translation is a preview only. Ambiguous groups have no suggestion."


def record_film_amount(rows):
    for key in ("file:app/core/photochemistry.py", "register:O8"):
        row = rows[key]
        row["ui"] += " and Surface & rays > Surface photochemistry"
        row["implementation"] = [*row["implementation"], "web/src/ChemicalSurface.tsx", "web/src/FacePicker.tsx"]
        row["scientific"] += " and experiments/p3d/test_optical.py::test_static_exposure"
        row["interaction"] += " and experiments/p3d/design-review/film-amount.png and experiments/p3d/design-review/film-error.png"
        row["limitation"] = ("Fixed-field prediction on a uniform grid or up to 128 selected exterior boundaries. "
                             "Map and triangle CSV up to 24000 faces. No depletion, feedback or general spectral response library.")


def record_optical_search(rows):
    for key in ("node:study.opticopt", "register:O3"):
        rows[key].update(
            state="Partially qualified",
            ui="Study > Configure solver > Optical optimization and Results > Optical report",
            implementation=["studio/core/bounded_search.py", "studio/core/ray_optics.py",
                            "studio/engineering/optical_search.py", "web/src/OpticalDesign.tsx"],
            scientific="experiments/p3d/test_engineering_tutorials.py::test_guide_design and "
                       "experiments/p3d/test_optical.py::test_detector_simplex_limit",
            interaction="experiments/p3d/design-review/optical-search.png and experiments/p3d/design-review/optical-trials.png",
            limitation="Fixed native geometry. Up to four direct global parameters for reflectance, source power or cone "
                       "half-angle. No geometry optimization, imported CAD or arbitrary objectives.")


def record_calibration(rows):
    for key in ("node:optics.detector", "register:O4"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "web/src/DetectorForm.tsx", "web/src/analysisReport.ts"]
        row["scientific"] += " and experiments/p3d/test_optical.py::test_detector_band_covariance"
        row["interaction"] += " and experiments/p3d/design-review/detector-calibration.png"
    rows["node:optics.detector"].update(
        ui="Ray Optics > Detector and Results > Detector spectrum > Apply calibration",
        limitation="Stored crossing groups on resolved 3D traces. Linear transmission, responsivity or external quantum "
                   "efficiency at line wavelengths or accepted band centres. No sensor saturation or calibration uncertainty.")


def record_oblique_emitter(rows):
    row = rows["node:optics.regsrc"]
    row["implementation"] = [*row["implementation"], "web/src/emitter.ts", "web/src/RegionGeometry.tsx",
                             "web/src/Viewport.tsx"]
    row["scientific"] += " and experiments/p3d/test_optical.py::test_oblique_region and web/src/emitter.test.mjs"
    row["interaction"] += " and experiments/p3d/design-review/oblique-emitter.png"
    row["limitation"] = ("Isotropic interior point and collimated line, parallelogram and volume sources. "
                         "Through-geometry preview uses saved SI values or numeric drafts. Containment is not certified by the overlay.")


def record_result_navigator(rows):
    for key in ("node:results", "node:results.datasets", "node:results.derived", "node:dset.solution"):
        rows[key].update(state="Partially qualified", ui="Results > Add result",
                         implementation=["web/src/ResultNavigator.tsx", "web/src/AnalysisWorkbench.tsx",
                                         "web/src/Dataset.tsx", "studio/engineering/fields.py"],
                         scientific="experiments/p3d/test_nodal.py and experiments/p3d/test_engineering_tutorials.py::test_gas_mixer",
                         interaction="experiments/p3d/design-review/result-navigator.png",
                         limitation="Completed archives, active frame nodal fields, profiles, probes, integrals and saved analyses. "
                                    "No arbitrary expression tree or independent derived dataset hierarchy.")


def record_temporal_field(rows):
    for key in ("node:results.datasets", "node:results.derived", "node:dset.solution"):
        row = rows[key]
        row["implementation"].append("studio/engineering/temporal_field.py")
        row["scientific"] += " and experiments/p3d/test_temporal_field.py"
        row["interaction"] += (" and experiments/p3d/design-review/temporal-field-map.png, temporal-field-analysis.png, "
                               "temporal-meridian-map.png, temporal-meridian-analysis.png")
        row["limitation"] += (" Time-weighted nodal means and RMS fluctuations use a contiguous saved interval "
                              "of one Cartesian or meridional field on the same undeformed mesh.")


def record_gas_mixer(rows):
    for key in ("node:tds.tp", "node:tds.outflow", "node:spf.inlet"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_gas_mixer"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + "experiments/p3d/design-review/gas-mixer-cut.png"
        row["limitation"] += " Y-junction with two pressure feeds and one passive tracer under stationary laminar flow."


def record_archived_faces(rows):
    for key in ("node:eval.avg", "node:eval.surfint", "register:L9"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "web/src/FacePicker.tsx", "web/src/faceMap.ts"]
        row["scientific"] += " and experiments/p3d/test_boundary_map.py and web/src/faceMap.test.mjs"
        row["interaction"] += " and experiments/p3d/design-review/archived-faces.png"
        row["limitation"] += " Graphic face picking for triangular meshes within the preview budget only."


def record_boundary_transport(rows):
    row = rows["node:tds.tp"]
    row["implementation"] = [*row["implementation"], "web/src/transport.ts", "web/src/IntegralForm.tsx"]
    row["scientific"] += " and experiments/p3d/test_port_temperature.py and web/src/transport.test.mjs"
    row["interaction"] += " and experiments/p3d/design-review/advective-flow.png"
    row["limitation"] += (" Advective molar flow uses matching archived velocity on a single supporting plane "
                          "of a fixed 3D mesh with straight-sided triangular faces. Excludes diffusion and migration.")


def record_particle_recovery(rows):
    for name in ("node:results.particles", "register:O6"):
        row = rows[name]
        row["implementation"] = [*row["implementation"], "web/src/recovery.ts", "web/src/RecoveryChart.tsx"]
        row["scientific"] += " and web/src/recovery.test.mjs"
        row["interaction"] += " and experiments/p3d/design-review/particle-recovery.png"
        row["limitation"] += " Empirical outlet recovery and arrival quantiles from observed releases only."


def record_flexure(rows):
    row = rows["node:mp.te"]
    row["implementation"] = [*row["implementation"], "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]
    row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_thermal_flexure"
    row["interaction"] += " and experiments/p3d/design-review/thermal-flexure.png"
    row["limitation"] += " Differential thermal flexure verified by nose drift, excluding peak corner stress."


def record_isosurfaces(rows):
    for key in ("node:plot.isosurface", "register:L6"):
        rows[key].update(
            state="Partially qualified", ui="Results > Isosurface",
            implementation=["web/projections.py", "web/scene.py", "web/src/PlotControls.tsx",
                            "web/src/ProjectPlot.tsx", "studio/engineering/plots.py"],
            scientific="experiments/p3b2/test_projection.py and experiments/p3d/test_engineering_tutorials.py::test_cold_plate "
                       "and experiments/p3d/test_plots.py::test_isosurfaces_keep_levels_areas_and_mesh_associations",
            interaction="experiments/p3d/design-review/cold-plate-isotherm.png and experiments/p3d/design-review/cold-plate-isotherms.png",
            limitation="Up to three interior levels of a single archived nodal scalar on fixed tetrahedra. "
                       "Linear tet4 or eight subcells per tet10. Area refers to the displayed triangles.")


def record_bulk_loss(rows):
    for key in ("node:optics.medium", "register:O2"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "web/src/OpticalStudy.tsx"]
        row["scientific"] += " and experiments/p3d/test_optical.py::test_independent_spectral_loss"
        row["interaction"] += " and web/qualify-optics.mjs PROJECT loss"
        row["limitation"] += " Independent spectral absorption or extinction applies to bulk loss only."


def record_volume_phase(rows):
    for key in ("node:optics.medium", "register:O2"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "web/src/volumePhase.ts", "web/src/VolumePhaseField.tsx"]
        row["scientific"] += " and experiments/p3d/test_optical.py::test_volume_phase and tests/test_optics.py"
        row["interaction"] += " and experiments/p3d/design-review/phase-density.png"
        row["limitation"] += " Volume phase function and scattering coefficient are common to all bands."


def record_personal_indices(rows):
    for key in ("node:optics.medium", "node:materials", "register:O1", "register:O2"):
        row = rows[key]
        row["state"] = "Partially qualified"
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/personal.py", "studio/engineering/optical.py",
            "web/src/materials.ts", "web/src/MaterialLibrary.tsx", "web/src/Science.tsx"]))
        row["ui"] = row["ui"] or "Ray Optics > Optical Medium > Material Library"
        row["scientific"] = ((row["scientific"] + " and ") if row["scientific"] else "") + (
            "experiments/p3d/test_optical.py::test_personal_dispersion and web/src/materials.test.mjs")
        row["interaction"] = ((row["interaction"] + " and ") if row["interaction"] else "") + (
            "web/qualify-optics.mjs PROJECT table and experiments/p3d/design-review/project-dispersion.png")
        row["limitation"] = (row.get("limitation") or "").replace(
            ", personal optical import pending", " and personal n tables").replace(" No ray overlay yet.", "")
        row["limitation"] = (row["limitation"] + (
            " Personal optical assignment covers positive real n in a single homogeneous medium."
            " Absorption remains a study input. Legacy multi-property imports remain reference data.")).strip()


def record_personal_medium_spectra(rows):
    for key in ("node:optics.medium", "node:materials", "register:O1", "register:O2"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([
            *row["implementation"], "studio/engineering/contracts.py", "web/src/MediumLossField.tsx",
        ]))
        row["scientific"] += " and experiments/p3d/test_optical.py::test_personal_medium_keeps_spectral_coefficients_and_provenance"
        row["interaction"] += " and experiments/p3d/design-review/library-spectra-card.png, library-spectra-archive.png"
        row["limitation"] = row["limitation"].replace(
            " Personal optical assignment covers positive real n in a single homogeneous medium. Absorption remains a study input.",
            " Personal dispersion and independent scattering tables can be assigned to optical media. "
            "Personal absorption or imaginary index tables apply to selected optical domains. "
            "The background absorption spectrum belongs to the Study. Assignment preserves the independent sources and samples.")


def record_particle_motion(rows):
    for key in ("node:results.particles", "node:particle.outlet", "node:particle.wall", "register:O6"):
        row = rows[key]
        row["implementation"] = [*row["implementation"], "web/src/ParticleMotion.tsx", "web/src/particleView.ts"]
        row["limitation"] = row["limitation"].replace(
            "No rebound, gravity,", "User-specified constant effective acceleration. No rebound, automatic buoyancy,")
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::verify_bend"
        row["interaction"] += " and experiments/p3d/design-review/particle-motion.png"


def record_particle_wall_rebound(rows):
    for key in ("node:results.particles", "node:results.derived", "node:particle.wall", "register:O6"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/core/particles.py", "studio/engineering/fields.py", "studio/engineering/contracts.py",
            "web/src/ParticleMotion.tsx", "web/src/ParticleResults.tsx"]))
        row["scientific"] += " and tests/test_particles.py::test_inertial_specular_wall_rebound and archived OpenFOAM 13 run 8d4f1bf677694464b819ec8c2719fa10"
        row["interaction"] += (" and experiments/p3d/design-review/p3d-particle-rebound-editor.png and "
                               "experiments/p3d/design-review/p3d-particle-rebound-results.png")
        row["limitation"] = row["limitation"].replace("No rebound, automatic buoyancy,", "Automatic buoyancy,")
        row["limitation"] += (" Optional restitution on identified flat wall facets reflects only the normal "
                              "component in one-way inertial tracking. The exact wall position, event time and "
                              "incident and outgoing velocities are preserved with the archive and exported. "
                              "Ambiguous edge and curved-facet impacts stop with a diagnostic. Wall-specific laws, "
                              "moving walls, and particle interactions remain open.")


def record_particle_stokes_settling(rows):
    scientific = "experiments/p3d/test_particle_dose.py::test_stokes_settling_on_archived_foundation_flow"
    interaction = "experiments/p3d/design-review/p3d-stokes-settling-result.png"
    for key in ("node:results.particles", "node:results.derived", "node:export.report",
                "node:particle.outlet", "node:particle.wall", "register:O6"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "studio/engineering/analyses.py", "studio/engineering/fields.py", "studio/engineering/contracts.py",
            "web/src/Dataset.tsx", "web/src/ParticleMotion.tsx", "web/src/ParticleResults.tsx"]))
        row["scientific"] = " and ".join(filter(None, (row.get("scientific"), scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        limitation = (row.get("limitation") or "").replace("Automatic buoyancy, ", "")
        row["limitation"] = (limitation + " Spherical Stokes drag and buoyancy use the sealed density and molecular "
                             "viscosity of a 3D single-phase OpenFOAM archive. The stationary control verifies "
                             "settling, relaxation, source identities and the sampled relative Reynolds number. "
                             "The point-particle approximation uses one-way forcing and omits added mass.").strip()


def record_particle_schiller_naumann(rows):
    interaction = "experiments/p3d/design-review/p3d-schiller-naumann-result.png"
    for key in ("node:results.particles", "node:results.derived", "node:export.report",
                "node:particle.outlet", "node:particle.wall", "register:O6"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + ["studio/core/particles.py"]))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"), interaction)))
        row["limitation"] += (" Schiller–Naumann drag uses the local slip Reynolds number, with analytic "
                              "controls for settling at finite Reynolds number and quadratic deceleration "
                              "above 1000 on the same archived carrier. Added mass, turbulence dispersion "
                              "and finite-size particle collision remain open.")


def record_settling_duct_lesson(rows):
    scientific = "experiments/p3d/test_particle_dose.py::test_stokes_settling_on_archived_foundation_flow"
    for key in ("file:tools/dev_manager.py", "node:physics.spf", "node:results.particles", "register:O6"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys((row.get("implementation") or []) + [
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        evidence = row.get("scientific") or ""
        row["scientific"] = evidence if scientific in evidence else " and ".join(filter(None, (evidence, scientific)))
        row["interaction"] = " and ".join(filter(None, (row.get("interaction"),
            "experiments/p3d/design-review/p3d-settling-duct-gallery.png",
            "experiments/p3d/design-review/p3d-settling-duct-lesson-result.png")))
        row["limitation"] += (" The editable sampling duct lesson replays Stokes and Schiller–Naumann droplet "
                              "settling on the same Foundation velocity archive and includes an exercise "
                              "with smaller particles at low slip Reynolds number.")


def record_particle_replay(rows):
    for key in ("node:results.particles", "node:results.derived", "node:particle.outlet", "node:particle.wall", "register:O6"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys(row["implementation"] + [
            "studio/engineering/analyses.py", "web/src/AnalysisWorkbench.tsx"]))
        row["interaction"] += " and experiments/p3d/design-review/archived-particle-release.png"
        row["limitation"] += (" Fixed 3D flow archives support saved independent point, line, box and inlet releases "
                              "with original velocity frame provenance. The trajectory analysis supports up to 64 particles.")


def record_linear_drag(rows):
    for key in ("node:results.particles", "node:particle.outlet", "node:particle.wall", "register:O6"):
        row = rows[key]
        row["state"] = "Partially qualified"
        row["ui"] = "Study > Particle > Motion and Results > Particle velocity"
        row["implementation"] = list(dict.fromkeys(row.get("implementation", []) + [
            "studio/core/particles.py", "studio/engineering/fields.py", "studio/engineering/science.py",
            "web/src/Dataset.tsx", "web/src/ParticleResults.tsx"]))
        row["scientific"] = ((row["scientific"] + " and ") if row["scientific"] else "") + (
            "tests/test_particles.py and experiments/p3d/test_release.py::test_inertial_column")
        row["interaction"] = ((row["interaction"] + " and ") if row["interaction"] else "") + (
            "experiments/p3d/design-review/inertia-wall.png and experiments/p3d/design-review/inertia-setup.png")
        row["limitation"] = (row.get("limitation", "") + (
            " One-way linear relaxation with initial slip in fixed 3D flow. First wall contact stops tracking. "
            "No rebound, gravity, particle interactions or separate wall assignments.")).strip()


def record_entity_map(rows):
    for key in ("node:eval.avg", "node:eval.volint", "node:eval.surfint", "register:L9"):
        row = rows[key]
        row["interaction"] += " and experiments/p3d/design-review/edge-map.png"
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::verify_silencer_history"
        row["limitation"] += " Entity bounds for up to 1024 regions. Direct edge selection for up to 4096 linear or quadratic planar mesh edges."


def record_acoustic_vectors(rows):
    for key in ("node:physics.acpr", "node:acpr.soft", "node:acpr.pwr"):
        row = rows[key]
        row["implementation"] += ["web/src/AnalysisWorkbench.tsx", "web/src/Dataset.tsx"]
        row["interaction"] = ((row["interaction"] + " and ") if row["interaction"] else "") + (
            "experiments/p3d/design-review/acoustic-vector.png and experiments/p3d/design-review/acoustic-intensity.png")
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::verify_silencer_history"
        row["limitation"] += " Particle velocity and complex intensity use recovered nodal gradients in one Cartesian fluid of constant density."


def record_axisymmetric_acoustics(rows):
    for key in ("node:physics.acpr", "node:acpr.pressure", "node:acpr.hard", "node:acpr.imp", "register:P7"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_acoustics.py::test_axisymmetric_pressure_and_revolved_complex_power"
        row["interaction"] = " and ".join(filter(None, [row["interaction"],
            "experiments/p3d/design-review/axisymmetric-acoustic-power.png"]))
        row["limitation"] = row["limitation"].replace("one Cartesian fluid", "one homogeneous fluid")
        row["limitation"] += (" Axisymmetric pressure without azimuthal variation supports prescribed pressure, "
                              "regularity at the axis and complex impedance on physical boundaries. "
                              "Recovered velocity and outward power use the original meridian and full revolution. "
                              "Axisymmetric exterior radiation and azimuthal modes remain open.")



def record_layered_acoustics(rows):
    for key in ("node:physics.acpr", "node:acpr.pam", "node:acpr.imp", "register:P7"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"],
            "studio/engineering/acoustic_power.py", "studio/core/sif.py", "web/src/Science.tsx"]))
        row["scientific"] += " and experiments/p3d/test_acoustics.py::test_layered_duct"
        row["interaction"] = " and ".join(filter(None, [row["interaction"],
            "experiments/p3d/design-review/layered-acoustic-power.png"]))
        row["limitation"] += (" Conforming planar and imported 3D fluid domains support distinct densities and speeds. "
                              "The 3D active and reactive power table uses one-sided pressure gradients on the original mesh.")
        row["scientific"] += " and experiments/p3d/test_acoustics.py::test_damped_duct"
        row["interaction"] += " and experiments/p3d/design-review/damped-acoustic-power.png"
        row["interaction"] += " and experiments/p3d/design-review/planar-acoustic-power.png"
        row["limitation"] += (" Optional material sound damping contributes to the native Helmholtz equation. "
                              "The archived power report includes volume absorption and its active balance residual. "
                              "Planar balances use the owning triangles and report power per metre of out-of-plane thickness.")


def record_acoustic_power_spectra(rows):
    for key in ("node:physics.acpr", "node:acpr.pam", "node:acpr.imp", "register:P7"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"],
            "studio/engineering/analyses.py", "web/src/AnalysisWorkbench.tsx", "web/src/analysisReport.ts"]))
        row["interaction"] += " and experiments/p3d/design-review/acoustic-interface-spectrum.png"
        row["limitation"] += (" Saved active and reactive spectra keep the selected boundary side. "
                              "Absorbed power spectra use the archived material losses. CSV keeps each pressure checksum.")


def record_revolved_acoustic_balance(rows):
    for key in ("node:physics.acpr", "node:acpr.pam", "node:acpr.imp", "register:P7"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace(
            "Conforming planar and imported 3D fluid domains", "Conforming planar, axisymmetric and imported 3D fluid domains")
        row["limitation"] += (" Axisymmetric transmission and volume absorption integrate the original meridian "
                              "over a full revolution. The symmetry axis contributes zero boundary area.")
        row["interaction"] += " and experiments/p3d/design-review/revolved-acoustic-interface.png"


def record_lined_silencer(rows):
    for key in ("node:physics.acpr", "register:P7", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row.get("implementation", []),
            "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += " and web/src/tutorialAnalysis.test.mjs (archived lesson bindings)"
        row["interaction"] += (" and experiments/p3d/design-review/lined-silencer-gallery.png, "
                               "lined-silencer-gallery-compact.png, lined-silencer-power.png")
        row["limitation"] += (" The tapered lined silencer uses editable axisymmetric CAD, a five-frequency "
                              "zero-flow Helmholtz model and a same-mesh near-rigid control. "
                              "Native active power and mesh refinement checks are documented in STATE.md.")


def record_sensor_carrier(rows):
    for key in ("node:physics.ht", "node:func.interp", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] = (row["scientific"] or "") + " and experiments/p3d/test_engineering_tutorials.py::test_sensor_carrier"
        row["interaction"] += (" and experiments/p3d/design-review/sensor-carrier-gallery.png, "
                               "sensor-carrier-probes.png, sensor-carrier-monitor.png")
        row["limitation"] += (" The editable carrier lesson uses one solid with a prescribed thermal cycle and a constant "
                              "ambient film. The archived comparison covers three fixed probes and native signed jaw heat. "
                              "Sensor contact resistance and temperature-dependent material properties are outside that lesson.")


def record_gel_cassette(rows):
    for key in ("node:physics.tds", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] = (row["scientific"] or "") + " and experiments/p3d/test_engineering_tutorials.py::test_gel_cassette"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/gel-cassette-gallery.png, gel-cassette-field.png, gel-cassette-profiles.png")
        row["limitation"] += (" The hydrogel cassette lesson resolves two independent transients with "
                              "separate prescribed inputs in one fixed-depth planar gel cavity. The given diffusivities "
                              "are illustrative. The model assumes zero velocity and no coupled chemistry.")


def record_pulse_latch(rows):
    for key in ("node:physics.solid", "node:solid.bload", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]))
        row["scientific"] += (" and experiments/p3d/test_engineering_tutorials.py::test_pulse_latch "
                              "and experiments/p3d/test_engineering_tutorials.py::test_sleeve_pulse")
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/pulse-latch-gallery.png, pulse-latch-field.png, pulse-latch-probes.png, "
            "sleeve-pulse-gallery.png, sleeve-pulse-tutorial.png")
        row["limitation"] += (" The editable cantilever latch has two fixed mounting bores and a signed actuator force history. "
                              "Three archived probes expose motion at the tab, ligament and mounting pad. The lesson uses "
                              "linear elasticity and illustrative damping with fixed constraints. The axisymmetric sleeve "
                              "lesson compares a prescribed traction pulse at two probes, with an independent incident-wave "
                              "reference and two amplitudes on the same mesh.")


def record_interval_rates(rows):
    for key in ("node:results.dose", "register:O7"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/dose.py", "web/src/particleDistribution.ts"]
        row["interaction"] += " and experiments/p3d/design-review/rate.png"
        row["limitation"] += " History fluence rates are averages over fully covered recorded intervals."


def record_optical_frames(rows):
    for key in ("node:results.dose", "register:O7"):
        row = rows[key]
        row["scientific"] += " and tests/test_optical_dose.py::test_archived_fields_vary_in_space_and_keep_paired_batch_uncertainty"
        row["interaction"] += " and experiments/p3d/design-review/archived-optical-exposure.png"
        row["ui"] += " > Interpolate archived optical states"
        row["limitation"] += (" Two to four sealed fields may vary spatially and spectrally on one fixed optical mesh "
                              "with identical band and batch definitions. Linear in flow time with a constant final state. "
                              "The optical standard error excludes interpolation and trajectory errors.")


def record_chemical_volume(rows):
    for key in ("file:app/core/photochemistry.py", "register:O8"):
        row = rows[key]
        row["implementation"] += ["web/src/OpticalVolume.tsx", "web/src/opticalGrid.ts"]
        row["scientific"] += " and experiments/p3d/test_optical.py::test_volume_errors_preserve_spatial_covariance"
        row["interaction"] += " and experiments/p3d/design-review/chemical-volume.png"


def record_ray_profile(rows):
    for key in ("node:dset.optical", "node:raytrace.plot", "node:raytrace.report", "node:results.optical", "register:O4"):
        row = rows[key]
        row["implementation"] += ["web/src/opticalGrid.ts", "web/src/ScientificChart.tsx"]
        row["scientific"] += " and web/src/opticalGrid.test.mjs"
        row["interaction"] += " and experiments/p3d/design-review/ray-bend.png"
        row["limitation"] += " Rays report geometric length, local direction and packet power. A turn does not identify a specific optical interaction."


def record_magnetic_vectors(rows):
    for key in ("node:physics.mf", "node:mf.coil", "node:mf.al", "node:physics.cir"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/fields.py", "web/src/seriesPlayback.ts"]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::check_magnetic_interface"
        row["interaction"] += " and experiments/p3d/design-review/em-interface.png"
        row["limitation"] += " Planar harmonic B, H and J require native real and imaginary arrays. Element data are available at point probes only."


def record_yoke(rows):
    for key in ("node:physics.mf", "node:mf.coil", "node:physics.cir", "node:cir.resistor", "node:cir.vsource", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] += ["tools/tutorial_models.py", "studio/engineering/analyses.py"]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_gapped_core"
        row["interaction"] += " and experiments/p3d/design-review/yoke-phase.png"
        row["limitation"] += " Gapped yoke uses a linear nonconducting core and a 1 m active length."


def record_circuit_series(rows):
    for key, row in rows.items():
        if key.split(":", 1)[-1] in ("physics.cir", "cir.vsource", "cir.resistor") and key.startswith(("node:", "feature:")):
            row["implementation"] += ["web/src/circuitSeries.ts", "web/src/CircuitResponse.tsx"]
            row["scientific"] += " and web/src/circuitSeries.test.mjs"
            row["interaction"] += " and experiments/p3d/design-review/circuit-ac.png"


def record_drive_shaft(rows):
    for key in ("node:physics.pde", "node:pde.cfeq", "node:pde.dir", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] += ["tools/tutorial_models.py", "web/src/tutorialAnalysis.ts"]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_drive_shaft"
        row["interaction"] += " and experiments/p3d/design-review/drive-polar.png"
        row["limitation"] += " Prandtl lesson for a simply connected solid shaft in uniform twist."


def record_overlay_history(rows):
    for node in ("arrow", "streamline", "contour"):
        row = rows["node:plot." + node]
        row["implementation"] += ["studio/engineering/plots.py", "web/src/ProjectPlot.tsx"]
        row["interaction"] += " and experiments/p3d/design-review/overlay-restore.png"


def record_panel(rows):
    for key in ("node:physics.plate", "node:plate.lemm", "node:plate.load", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/fields.py", "web/src/Viewport.tsx"]
        row["interaction"] += " and experiments/p3d/design-review/vent-shape.png"
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_vent_panel"
        row["limitation"] += " Vented panel qualified for static deflection. Mode amplitudes use arbitrary normalization."


def record_flow_cell(rows):
    for key in ("node:results.dose", "node:particle.outlet", "file:tools/dev_manager.py"):
        row = rows[key]
        row["implementation"] += ["web/src/ExposurePairs.tsx", "studio/core/backends/openfoam/convert.py", "web/src/ParticleDose.tsx"]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_flow_cell"
        row["interaction"] += " and experiments/p3d/design-review/pairs-compact.png, reactor-bank-editor.png, reactor-bank-reopen.png"
        row["limitation"] += (" The UV flow cell reuses Foundation 14 trajectories with the stationary upper and lower window fields "
                              "and their timed transition. Scatter plots require complete recovered tracks.")


def record_power_history(rows):
    for key in ("node:results.dose", "register:O7"):
        row = rows[key]
        row["implementation"] += ["studio/core/optical_fields.py", "web/src/OpticalPower.tsx"]
        row["interaction"] += " and experiments/p3d/design-review/exposure-clock.png"
        row["ui"] += " > Source power"
        row["limitation"] += " Time modulation assumes a common scalar factor and fixed spatial and spectral shape."


def record_flow_overlays(rows):
    for node, image in (("arrow", "velocity-arrows"), ("streamline", "streamlines")):
        rows["node:plot."+node].update(
            state="Partially qualified", ui="Results > Velocity",
            implementation=["web/scene.py", "web/src/flowLines.ts", "web/src/render.worker.ts", "web/src/FlowControls.tsx"],
            scientific="web/src/flowLines.test.mjs and experiments/p3d/test_engineering_tutorials.py::verify_velocity",
            interaction=f"experiments/p3d/design-review/{image}.png",
            limitation="Native stationary Cartesian planar velocity with pressure or velocity plots. "
                       "Linearized triangles, bounded steps and seeding. No transient, 3D or cell-field streamlines.")


def record_contours(rows):
    rows["node:plot.contour"].update(
        state="Partially qualified", ui="Results > Contours",
        implementation=["web/src/isolines.ts", "web/src/render.worker.ts", "web/src/PlotControls.tsx",
                        "studio/engineering/plots.py", "web/src/ProjectPlot.tsx"],
        scientific="web/src/isolines.test.mjs and experiments/p3d/test_plots.py",
        interaction=("experiments/p3d/design-review/explicit-contours-planar.png and "
                     "experiments/p3d/design-review/explicit-contours-cut.png"),
        limitation="Up to 19 distinct explicit levels in source units on displayed planar and cut triangles. "
                   "Named views restore the values. Linear tessellation and bounded overlay only. "
                   "High-order reconstruction and contour integration remain open.")


def record_mirrored_meridian(rows):
    rows["node:dset.mirror"].update(
        state="Partially qualified", ui="Results > Mirror about axis",
        implementation=["web/scene.py", "web/src/PlotControls.tsx", "web/src/Viewport.tsx"],
        scientific="experiments/p3d/test_engineering_tutorials.py::test_pot_magnet",
        interaction="experiments/p3d/design-review/mirrored-magnet.png",
        limitation="Display of selected stationary native scalar fields on an axisymmetric meridian only. "
                   "No new dataset, integration region, vector transform or arbitrary mirror plane.")


def record_comparison_profiles(rows):
    for key in ("node:dset.cutline", "node:plot.linegraph"):
        rows[key].update(
            state="Partially qualified", ui="Results > Engineering Analysis > Compare with",
            implementation=["studio/engineering/fields.py", "studio/engineering/analyses.py",
                            "web/src/AnalysisWorkbench.tsx", "web/src/analysisReport.ts"],
            scientific="experiments/p3d/test_sweep.py and experiments/p3d/test_transport_time.py::test_absolute_profile_statistics_resolve_zero_crossings",
            interaction="experiments/p3d/design-review/sweep-profile.png",
            limitation="Pairwise comparison at matching physical coordinates in compatible native fields. "
                       "Statistics use the sampled linear interpolant. Missing points suppress curve totals. "
                       "No independent verification of unresolved extrema or arbitrary curve expressions.")


def record_initial_conditions(rows):
    for kind in ("es.zc", "es.init", "ec.ins", "ec.init", "acpr.init"):
        family, feature = kind.split(".")
        acoustic = family == "acpr"
        image = family + ("-initial" if feature == "init" else "-natural")
        for prefix in ("node:", "feature:"):
            rows[prefix+kind].update(
                state="Partially qualified", ui="Physics > "+dict(es="Electrostatics", ec="Electric Currents",
                    acpr="Pressure Acoustics")[family]+" > "+("Initial Values" if feature == "init" else "Boundary conditions"),
                implementation=["studio/engineering/science.py", "studio/core/physics.py", "web/src/CadCommands.tsx", "web/src/Science.tsx"],
                scientific="experiments/p3d/test_acoustics.py::test_duct" if acoustic else "experiments/p3d/test_electrical.py::test_prescribed_source",
                interaction="experiments/p3d/design-review/"+image+".png",
                limitation="Frequency-domain acoustics has no transient initial pressure. The default describes this constraint."
                    if acoustic else "Stationary planar controls with a uniform solver starting potential. "
                    "Ground and imposed boundary conditions override the natural electrical boundary.")


def record_cup_magnet(rows):
    for key in ("node:physics.mf", "node:mf.ecd", "feature:mf.ecd"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_pot_magnet"
        row["interaction"] += " and experiments/p3d/design-review/magnet-profile.png"
    manager = rows["file:tools/dev_manager.py"]
    manager["interaction"] += " and experiments/p3d/design-review/magnet-gallery.png"
    manager["limitation"] = manager["limitation"].replace("and interdigitated cell.", "interdigitated cell and cup electromagnet.")


def record_sweep_response(rows):
    for key in ("node:study.sweep", "node:plot.globalgraph"):
        rows[key].update(
            state="Partially qualified", ui="Study > Parametric sweep and Results > Parametric response",
            implementation=["studio/engineering/sweeps.py", "web/src/SweepPanel.tsx", "web/src/SweepResponse.tsx",
                            "web/src/sweepData.ts"],
            scientific="experiments/p3d/test_sweep.py and experiments/p3d/test_engineering_tutorials.py::test_link_bias_response and web/src/sweepData.test.mjs",
            interaction="experiments/p3d/design-review/bias-response.png and experiments/p3d/design-review/sweep-attempts.png and experiments/p3d/design-review/transient-heat-sweep.png and experiments/p3d/design-review/transient-species-sweep.png and experiments/p3d/design-review/structural-sweep.png and experiments/p3d/design-review/harmonic-sweep.png",
            limitation="Latest attempt per case at one revision. Stationary Elmer exposes converged extrema, temperature "
                       "averages, energy and capacitance. Transient Elmer heat, fixed-mesh single-species transport and "
                       "3D linear solid dynamics compare original frames at common physical times with the submitted "
                       "schedule for each case. Structural responses include native displacement and stress extrema. "
                       "3D linear elastic frequency studies compare component amplitudes and cycle peak vector norms "
                       "at shared native frequencies. "
                       "Arbitrary expressions, adaptive sampling and "
                       "transient multiphysics sweeps remain open.")


def record_acoustic_sweep(rows):
    for key in ("node:study.sweep", "node:plot.globalgraph", "node:physics.acpr", "register:P7"):
        row = rows[key]
        row["scientific"] += (" and experiments/p3d/test_sweep.py::test_acoustic_sweep_compares_pressure_amplitude_and_rms"
                              " and experiments/p3d/test_engineering_tutorials.py::test_silencer_chamber_sweep")
        row["interaction"] += " and experiments/p3d/design-review/silencer-sweep.png"
        row["limitation"] += (" Planar and spatial pressure acoustics compare nodal peak and RMS pressure at shared archived "
                              "frequencies. The expansion chamber lesson repairs assignments on the 40 mm case and verifies "
                              "outlet amplitude against a plane-wave transfer model.")


def record_sweep_probe(rows):
    for key in ("node:study.sweep", "node:plot.globalgraph", "node:physics.acpr", "register:P7"):
        row = rows[key]
        row["implementation"] += ["studio/engineering/sweep_probe.py", "web/src/SweepProbe.tsx"]
        row["interaction"] += " and experiments/p3d/design-review/sweep-point-response.png"
        row["limitation"] += (" One physical probe is evaluated on each available fixed Cartesian case mesh. "
                              "Uses native nodal scalar fields, Cartesian vectors and acoustic phasors across "
                              "shared archived outputs. Exports preserve gaps outside the once-selected location.")


def record_sweep_repair_ux(rows):
    row = rows["node:study.sweep"]
    row["implementation"] += ["web/src/SweepRepair.tsx", "web/src/sweep-repair.css"]
    row["interaction"] += (" and experiments/p3d/design-review/sweep-repair-editor.png"
                           " and experiments/p3d/design-review/sweep-repair-conflict.png")
    row["limitation"] += (" Case assignment repair supports explicit conflict review on the same verified case geometry. "
                          "New geometry requires a fresh selection review.")


def record_thermal_contact(rows):
    scientific = ("tests/test_assembly_pairs.py and experiments/p3d/test_engineering_tutorials.py::test_clamped_thermal_joint "
                  "and experiments/p3d/test_handoff.py::test_three_layer_thermal_contacts "
                  "and experiments/p3d/test_handoff.py::test_revolved_thermal_contact_resistance")
    interaction = ("experiments/p3d/design-review/thermal-contact-editor.png and experiments/p3d/design-review/thermal-contact-results.png "
                   "and experiments/p3d/design-review/multiple-thermal-contacts.png and transient-thermal-contacts.png "
                   "and annular-thermal-contact.png")
    limits = (" Stationary and transient solid heat transfer across pairs of complete Cartesian rectangular faces or straight section edges. "
              "Independent Elmer mortar meshes, constant areal resistance and signed heat rate. The transient reuses "
              "an archived temperature on the same mesh and exports the contact data for each retained time. "
              "Meridional contacts integrate both temperatures over the full revolved area. "
              "Partial overlap, curved CAD edges and coupling to other physics remain open.")
    for key in ("node:pair.identity", "register:G8", "register:P2"):
        rows[key].update(state="Partially qualified", ui="Geometry > Form Assembly and Definitions > Identity Boundary Pair",
                         scientific=scientific, interaction=interaction, limitation=limits.strip(),
                         implementation=["studio/core/sif.py", "studio/engineering/science.py", "studio/engineering/native.py",
                                         "studio/engineering/modeling.py",
                                         "web/src/CadStudio.tsx", "web/src/Science.tsx"])
    for key in ("node:geom.finalize", "node:physics.ht", "file:tools/dev_manager.py"):
        row = rows[key]
        row["scientific"] += " and " + scientific
        row["interaction"] += " and " + interaction
        row["limitation"] = row["limitation"].replace(" No contact.", "").replace(
            "Thermal contact and varying material frames remain open.", "Varying material frames remain open.") + limits


def record_thermal_schedules(rows):
    keys = ("ht.source", "ht.heatflux", "ht.temperature")
    for key in ("node:physics.ht", "node:func.interp", *(prefix + kind for prefix in ("node:", "feature:") for kind in keys)):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/native.py", "web/src/Science.tsx"]))
        row["scientific"] = (row["scientific"] or "") + " and experiments/p3d/test_thermal_schedule.py"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/heat-schedule-editor.png, heat-schedule-results.png")
        row["limitation"] += (" Native 3D transient piecewise-linear tables for prescribed temperature, inward heat flux "
                              "and volumetric source. Tables cover the entire study. Sealed table graphs and CSV. "
                              "Analytic time inputs and additional "
                              "geometry-specific qualification remain open.")


def record_thermal_film(rows):
    for key in ("node:physics.ht", "node:func.interp", "node:ht.heatflux", "feature:ht.heatflux"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_thermal_schedule.py::test_transient_film_coefficient_and_external_temperature"
        row["interaction"] += " and experiments/p3d/design-review/thermal-film-editor.png, thermal-film-results.png"
        row["limitation"] += (" Piecewise-linear schedules for positive film coefficient and external absolute "
                              "temperature. Qualified against one-dimensional transient conduction in planar, "
                              "axisymmetric and 3D solids.")


def record_thermal_radiation(rows):
    for key in ("node:physics.ht", "node:func.interp", "node:ht.radiation", "feature:ht.radiation"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([
            *row["implementation"], "studio/engineering/science.py", "studio/engineering/native.py", "web/src/Science.tsx",
        ]))
        row["scientific"] += " and experiments/p3d/test_thermal_schedule.py::test_transient_radiative_ambient_and_emissivity"
        row["interaction"] += " and experiments/p3d/design-review/thermal-radiation-editor.png, thermal-radiation-results.png"
        row["limitation"] += (" Idealized surface-to-ambient radiation in fixed planar, axisymmetric and 3D solids, "
                              "including native transient emissivity and ambient temperature tables. "
                              "Radiative exchange between surfaces and participating media remain open.")


def record_species_schedules(rows):
    kinds = ("tds.conc", "tds.flux", "tds.reac")
    keys = ("node:physics.tds", "node:func.interp", *(prefix + kind for prefix in ("node:", "feature:") for kind in kinds))
    for key in keys:
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/native.py", "web/src/Science.tsx"]))
        row["scientific"] += (" and experiments/p3d/test_transient_species.py::test_species_time_tables_control_molar_balance_and_prescribed_concentration "
                              "and ::test_axisymmetric_concentration_schedule and ::test_axisymmetric_molar_time_tables_preserve_revolved_balance")
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/species-schedule-editor.png, species-schedule-report.png")
        row["limitation"] += (" Physical time tables for prescribed concentration, inward molar flux and volumetric source "
                              "in planar, 3D and axisymmetric fixed-mesh Elmer. Axisymmetric natural loads use radial weighting. "
                              "Includes archived SI tables and their digests. Moving domains and electrochemical feedback remain open.")


def record_independent_species(rows):
    keys = ("node:physics.tds", *(prefix + kind for prefix in ("node:", "feature:")
                                  for kind in ("tds.tp", "tds.conc", "tds.flux")))
    for key in keys:
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([
            *row["implementation"], "studio/engineering/science.py", "studio/engineering/native.py",
            "web/src/Science.tsx", "web/src/fieldCatalogue.ts",
        ]))
        row["scientific"] += " and experiments/p3d/test_species.py::test_independent_dissolved_species"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/independent-species-input.png, independent-species-result.png")
        row["limitation"] += (
            " Two independent species with separate diffusivities, concentration and inward flux conditions "
            "in one planar or 3D Elmer domain. Both concentration fields are archived."
            " Computed flow for multiple species, migration and coupled reaction laws remain open."
        )
    for key in (*keys, "node:tds.init", "node:tds.reac", "feature:tds.init", "feature:tds.reac"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_transient_species.py::test_two_species_transient_molar_balances"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/independent-species-time.png")
        row["limitation"] += (
            " Independent transient diffusion uses separate initial concentrations, prescribed concentration, "
            "inward flux and volumetric sources with a zero first-order rate constant. "
            "Time tables and fields carry the species identity."
        )


def record_independent_species_convection(rows):
    for key in ("node:physics.tds", "node:tds.tp", "feature:tds.tp", "node:study.time"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_species.py::test_independent_species_with_prescribed_transport_velocity"
        row["interaction"] += " and experiments/p3d/design-review/countercurrent-input.png, countercurrent-result.png"
        row["limitation"] = row["limitation"].replace(
            " Multispecies convection, migration and coupled reaction laws remain open.",
            " Computed flow for multiple species, migration and coupled reaction laws remain open.")
        row["limitation"] += (" The two planar or 3D species accept independently prescribed constant transport velocities "
                              "in stationary and transient Elmer SUPG. Both native concentration histories retain their separate field identities.")


def record_two_species_computed_flow(rows):
    for key in ("node:physics.tds", "node:tds.tp", "feature:tds.tp", "node:physics.spf", "node:study.time"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_species.py::test_two_species_advected_by_computed_flow"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/common-flow-input.png, common-flow-result.png")
        row["limitation"] = row["limitation"].replace(
            "Computed flow for multiple species, migration and coupled reaction laws remain open.",
            "Multispecies migration and coupled reaction laws remain open.")
        row["limitation"] += (" Two neutral species use a shared computed Elmer velocity in one 3D domain. "
                              "Stationary and BDF2 laminar plug flow checked against independent profiles. "
                              "Turbulent, OpenFOAM and planar multispecies flow remain open.")


def record_planar_shared_species_flow(rows):
    for key in ("node:physics.tds", "node:tds.tp", "feature:tds.tp", "node:physics.spf", "node:study.time"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace(
            "Turbulent, OpenFOAM and planar multispecies flow remain open.",
            "Stationary planar Elmer flow also advects two independently prescribed species on linear triangles. "
            "Transient planar, turbulent and OpenFOAM multispecies flow remain open.")
        row["interaction"] += " and experiments/p3d/design-review/planar-shared-species-flow.png"


def record_planar_transient_species_flow(rows):
    for key in ("node:physics.tds", "node:tds.tp", "feature:tds.tp", "node:physics.spf", "node:study.time"):
        row = rows[key]
        row["limitation"] = row["limitation"].replace(
            "Stationary planar Elmer flow also advects two independently prescribed species on linear triangles. "
            "Transient planar, turbulent and OpenFOAM multispecies flow remain open.",
            "Stationary and BDF2 planar Elmer flow advect the species on linear triangles. "
            "Axisymmetric, turbulent and OpenFOAM multispecies flow remain open.")
        row["interaction"] += " and experiments/p3d/design-review/planar-transient-species.png"


def record_structural_load_tables(rows):
    for key in ("node:physics.solid", "node:solid.bload", "feature:solid.bload", "node:study.time", "node:func.interp"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([*row["implementation"], "studio/engineering/native.py", "web/src/Science.tsx"]))
        row["scientific"] += (" and experiments/p3d/test_dynamics.py::test_transient_structural_force_table "
                              "and experiments/p3d/test_dynamics.py::test_section_longitudinal_stress_wave")
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/structural-load-table.png, structural-load-archive.png, section-wave-history.png")
        row["limitation"] += (" Independent time tables for Cartesian surface traction, total force and normal pressure "
                              "on a linear 3D elastic solid. Planar and meridional linear dynamics support in-plane "
                              "traction and normal pressure with fixed supports and radial regularity on the symmetry axis. "
                              "Sealed SI inputs and checksummed CSV. "
                              "Prescribed support motion and changing meshes remain open.")


def record_species_comparison(rows):
    for key in ("node:physics.tds", "register:L8"):
        row = rows[key]
        row["implementation"] = list(dict.fromkeys([
            *row["implementation"], "studio/engineering/analyses.py", "web/src/AnalysisWorkbench.tsx",
        ]))
        row["scientific"] = (row["scientific"] or "") + " and experiments/p3d/test_species.py::test_independent_dissolved_species"
        row["interaction"] = (row["interaction"] + " and " if row["interaction"] else "") + (
            "experiments/p3d/design-review/species-difference-compact.png")
        row["limitation"] += (" Concentration references require the same authored species identity in both archives. "
                              "The second species supports signed nodal differences on an identical Cartesian mesh.")


def record_cartesian_grids(rows):
    for key in ("register:L2", "node:dset.grid2d", "node:dset.grid3d"):
        rows[key].update(
            state="Partially qualified",
            ui="Results > Fields & probes > Cartesian grid",
            implementation=["studio/engineering/cartesian_grid.py", "studio/engineering/analyses.py",
                            "web/src/CartesianGrid.tsx", "web/src/analysisReport.ts"],
            scientific="experiments/p3d/test_species.py::test_independent_dissolved_species",
            interaction="experiments/p3d/design-review/cartesian-grid-plane.png, cartesian-grid-volume.png",
            limitation="Regular orthogonal grids in fixed Cartesian finite-element solutions. "
                       "Native nodal interpolation and explicit missing samples. Grid queries and the current "
                       "saved slice are recoverable. CSV, JSON and HTML retain mesh, quantity and sample provenance. "
                       "Reusable datasets for arbitrary plot groups, moving meshes and native cell quantities remain open.",
        )


def record_revolved_cell(rows):
    for key in ("node:physics.cd", "node:cd.es", "node:cd.pot", "node:cd.elyte",
                "feature:cd.es", "feature:cd.pot", "feature:cd.elyte"):
        row = rows[key]
        row["scientific"] += " and experiments/p3d/test_electrodes.py::test_revolved_annulus"
        row["interaction"] += " and experiments/p3d/design-review/annular-electrode.png"
        row["limitation"] = row["limitation"].replace("Stationary planar or 3D", "Stationary planar, axisymmetric or 3D")
        row["limitation"] += (" Axisymmetric qualification covers a fixed annular electrode with primary or "
                              "Butler–Volmer kinetics and full-revolution total or mean-density control.")
    row = rows["register:L10"]
    row["implementation"] += ["web/src/Dataset.tsx", "web/src/profileLocation.ts"]
    row["interaction"] += " and experiments/p3d/design-review/annular-profile.png"


def inventory(main, extended, baseline):
    ledger = dict(pins=PINS, historical={}, rows={})
    for branch, root in zip(PINS, (main, extended, baseline)):
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=root, text=True).strip()
        package = "studio" if branch == "baseline" else "elmerstudio"
        if git("rev-parse", "HEAD") != PINS[branch] or git("status", "--porcelain"):
            raise ValueError(f"Expected clean {branch} at {PINS[branch]}")
        if branch != "baseline":
            ledger["historical"][branch] = yaml.safe_load((Path(root)/"docs/capabilities.yml").read_text())
        entries = json.loads(subprocess.check_output(
            [sys.executable, str(Path(__file__).resolve()), "--extract", package], cwd=root))
        for path in git("ls-files", package+"/core", package+"/ui", "examples", "tests", "tools").splitlines():
            if path.endswith((".py", ".cpp")) or path.startswith("examples/"):
                entries["file:"+path.replace(package+"/", "app/", 1)] = dict(source=path)
        for key, entry in entries.items():
            ledger["rows"].setdefault(key, {})[branch] = entry
    for key, row in json.loads(Path("experiments/p1/evidence/parity.json").read_text())["rows"].items():
        ledger["rows"]["register:"+key] = {"r0": row}
    for row in ledger["rows"].values():
        row.update(state="Migration pending", ui=None, scientific=None, interaction=None)
    for key, ui in {
        "node:geom.finalize": "Geometry > Build all",
        "node:material": "Materials > Assign material > Browse material library",
        "node:physics.solid": "Physics > Solid Mechanics",
        "node:solid.lemm": "Solid Mechanics > Linear Elastic Material",
        "node:solid.init": "Solid Mechanics > Initial Values",
        "node:solid.free": "Solid Mechanics > Free > Select effective faces",
        "node:solid.fixed": "Physics > Fixed Constraint",
        "node:solid.bload": "Physics > Boundary Load",
    }.items():
        ledger["rows"][key].update(
            state="Partially qualified", ui=ui,
            implementation=["studio/engineering/science.py", "web/src/Science.tsx", "web/src/CadStudio.tsx"],
            interaction="web/qualify-authoring.mjs",
            scientific="experiments/p3c/test_routes.py::test_stationary[solid]",
            limitation="Stationary 3D bar. See experiments/p3d/STATE.md.")
    for key, action in (("L5", "Plot quantity > Cut plane"), ("L9", "Locate extrema")):
        ledger["rows"]["register:"+key].update(
            state="Partially qualified", ui="Results > Native fields > "+action,
            implementation=["studio/engineering/fields.py", "web/scene.py", "web/src/Dataset.tsx",
                            "web/src/PlotControls.tsx", "web/src/ProjectPlot.tsx", "studio/engineering/plots.py"],
            interaction="web/qualify-routes.mjs",
            scientific="experiments/p3d/test_nodal.py",
            limitation="Stationary 3D bar and flow. Native node extrema and single linearized plane only.")
    ledger["rows"]["register:D4"].update(
        state="Partially qualified", ui="Edit > Undo / Redo and Ctrl Z / Ctrl Shift Z",
        implementation=["studio/engineering/modeling.py", "studio/engineering/contracts.py", "web/src/CadStudio.tsx"],
        interaction="web/qualify-authoring.mjs PROJECT diffusion-layer",
        scientific="experiments/p3d/test_history.py and experiments/p3d/test_motion.py::test_diffusion_layer",
        limitation="Multi-edit CAD and science history persists across reopening. New edits clear redo. Original undo API retains its single compensation semantics. Does not cover all D4 actions.")
    ledger["rows"]["register:S3"].update(
        state="Partially qualified", ui="Build all > Review assignments > Pick > Apply input",
        implementation=["studio/engineering/science.py", "studio/engineering/modeling.py", "web/src/Science.tsx"],
        interaction="web/qualify-reassign.mjs (beam, mixed and split)",
        scientific="experiments/p3d/reassign.py, experiments/p3d/mixed.py and experiments/p3d/test_handoff.py",
        limitation="Single 3D component. Exact intact connected solids may renumber. Mixed sets and box partition previews require explicit confirmation. Changed or ambiguous solids require review.")
    for name, title, control in [
        ("solid.bload", "Boundary Load", "bar_controls"),
        ("solid.disp", "Prescribed Displacement", "bar_controls"),
        ("solid.roller", "Roller", "bar_controls"),
        ("solid.symmetry", "Symmetry", "bar_controls"),
        ("solid.gravity", "Gravity", "body_forces"),
        ("solid.bodyload", "Body Load", "body_forces"),
        ("ht.source", "Heat Source", "source_and_flux"),
        ("ht.symmetry", "Symmetry", "source_and_flux"),
        ("ht.heatflux", "Heat Flux", "source_and_flux"),
    ]:
        ledger["rows"]["node:"+name].update(
            state="Partially qualified", ui="Physics > "+title,
            implementation=["studio/core/physics.py", "studio/engineering/science.py", "web/src/Science.tsx"],
            scientific="experiments/p3d/test_features.py::test_"+control,
            interaction="web/qualify-authoring.mjs" if name == "solid.bload" else None,
            limitation="Stationary 3D bar only. See STATE.md for combinations and GUI coverage.")
    for name, title, test, gui, limit in [
        ("solid.rotframe", "Rotating Frame", "test_planar.py::test_rotating_annulus", "rotation",
         "Stationary plane stress. Centrifugal load about a Z-parallel axis. No gyroscopic dynamics."),
        ("solid.spring", "Spring Foundation", "test_features.py::test_spring_foundation", "spring",
         "Stationary 3D elastic bar with positive scalar stiffness per area."),
    ]:
        for prefix in ("node:", "feature:"):
            ledger["rows"][prefix+name].update(
                state="Partially qualified", ui="Solid Mechanics > "+title,
                implementation=["studio/core/physics.py", "studio/engineering/science.py", "web/src/Science.tsx"],
                scientific="experiments/p3d/"+test, interaction="web/qualify-authoring.mjs PROJECT "+gui,
                limitation=limit)
    ledger["rows"]["node:component"].update(
        state="Partially qualified", ui="New model > Axisymmetric component",
        implementation=["studio/engineering/modeling.py", "studio/engineering/science.py", "web/src/CadStudio.tsx"],
        scientific="experiments/p3b1/test_model.py and experiments/p3d/test_electrical.py",
        interaction="web/qualify-authoring.mjs PROJECT coaxial",
        limitation="Single scientific component. Planar EC and ES. Axisymmetric scalar PDE, species transport, conduction, electrostatics, electric currents and magnetic fields with external current density.")
    for pid, names in {"es": ("physics.es", "es.ground", "es.terminal"),
                       "ec": ("physics.ec", "ec.ground", "ec.pot")}.items():
        for name in names:
            ledger["rows"]["node:"+name].update(
                state="Partially qualified", ui="Physics > "+("Electrostatics" if pid == "es" else "Electric Currents"),
                implementation=["studio/core/physics.py", "studio/engineering/science.py", "studio/engineering/native.py",
                                "web/src/Science.tsx"],
                scientific="experiments/p3d/test_electrical.py",
                interaction="web/qualify-authoring.mjs PROJECT "+pid+" or "+("coaxial or plane-es" if pid == "es" else "annular-current or radial-joule"),
                limitation="Stationary planar (capacitance per depth), 3D parallel plates and axisymmetric annulus. Single domain. ES has one unit terminal with ground or a 3D spherical infinity boundary.")
    for kind, profile in (("es.infinity", "isolated-sphere"), ("es.pot", "fixed-voltage"),
                          ("es.scd", "surface-charge"), ("es.scharge", "space-charge"), ("ec.ncd", "inward-current")):
        ledger["rows"]["node:"+kind].update(
            state="Partially qualified", ui="Physics > "+("Electric Currents" if kind == "ec.ncd" else "Electrostatics"),
            implementation=["studio/core/physics.py", "studio/engineering/science.py", "studio/engineering/native.py",
                            "web/src/Science.tsx"],
            scientific="experiments/p3d/test_electrical.py::"+("test_isolated_sphere" if kind == "es.infinity" else "test_prescribed_source"),
            interaction="web/qualify-authoring.mjs PROJECT "+profile,
            limitation=("Single 3D spherical outer surface centered on the origin. Monopole field only verified."
                        if kind == "es.infinity" else "Stationary single planar domain, constant excitation and grounded return."))
    ledger["rows"]["node:mp.jh"].update(
        state="Partially qualified", ui="Physics > Joule heating",
        implementation=["studio/core/physics.py", "studio/engineering/science.py",
                        "studio/engineering/native.py", "web/src/Science.tsx"],
        scientific="experiments/p3d/test_electrical.py::test_joule_profile",
        interaction="web/qualify-authoring.mjs PROJECT radial-joule",
        limitation="Stationary constant properties, single domain. Planar, axisymmetric and 3D.")
    for name in ("physics.spf", "spf.gravity", "spf.vf", "spf.wall", "spf.symmetry", "spf.inlet", "spf.outlet", "spf.open"):
        ledger["rows"]["node:"+name].update(
            state="Partially qualified", ui="Physics > Laminar Flow",
            implementation=["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py",
                            "web/src/Science.tsx"], scientific="experiments/p3d/test_flow.py",
            interaction="web/qualify-authoring.mjs PROJECT open-flow" if name in ("spf.open", "spf.symmetry") else "web/qualify-authoring.mjs PROJECT spf" if name in ("physics.spf","spf.gravity","spf.outlet") else None,
            limitation="Stationary Elmer 3D Stokes column and axis-aligned plug flow. See STATE.md.")
    ledger["rows"]["node:study.time"].update(
        state="Partially qualified", ui="Study > Create time-dependent study",
        implementation=["studio/engineering/science.py", "studio/engineering/native.py",
                        "studio/engineering/fields.py", "web/src/Science.tsx"],
        interaction="web/qualify-authoring.mjs PROJECT ht",
        scientific="experiments/p3d/test_transient.py",
        limitation="3D heat conduction only. Uniform time grid, 64 outputs and 512 internal steps at most.")
    ledger["rows"]["node:study.eigen"].update(
        state="Partially qualified", ui="Study > Create eigenfrequency study",
        implementation=["studio/core/sif.py", "studio/engineering/science.py", "studio/engineering/native.py",
                        "studio/engineering/fields.py", "web/src/Science.tsx"],
        interaction="web/qualify-authoring.mjs PROJECT eigen or buckling",
        scientific="experiments/p3d/test_modal.py",
        limitation="3D isotropic, fixed support, 1–12 modes. Prestress and buckling with boundary loads. Zero mode shapes rejected.")
    for kind in ("physics.solid", "solid.lemm"):
        ledger["rows"]["node:"+kind].update(
            scientific="experiments/p3d/test_stretch.py and experiments/p3c/test_routes.py::test_stationary[solid]",
            interaction="web/qualify-authoring.mjs PROJECT stretch or solid",
            limitation="Single-domain 3D nonlinear bar. Stationary Saint Venant–Kirchhoff stretch, no load continuation. Modal controls in node:study.eigen.")
    for key in ("node:study.freq", "node:solid.damp", "feature:solid.damp"):
        ledger["rows"][key].update(
            state="Partially qualified",
            ui="Study > Create frequency-domain study" if key.endswith("freq") else "Physics > Rayleigh damping",
            implementation=["studio/core/physics.py", "studio/engineering/science.py", "studio/engineering/native.py",
                            "studio/engineering/fields.py", "web/src/Science.tsx"],
            scientific="experiments/p3d/test_harmonic.py",
            interaction="web/qualify-authoring.mjs PROJECT freq",
            limitation="Single-domain 3D fixed solid. Real boundary load amplitudes, 1–32 frequencies, no harmonic stress.")
    ledger["rows"]["node:study.time"].update(
        interaction="web/qualify-authoring.mjs PROJECT ht or dynamics",
        scientific="experiments/p3d/test_transient.py and experiments/p3d/test_dynamics.py",
        limitation="3D conduction BDF or fixed solid Bossak. Uniform grid, 64 outputs. 512 BDF or 600 solid steps. Native displacement and stress.")
    for key, row in ledger["rows"].items():
        name = key.partition(":")[2]
        if name not in ("physics.tds", "tds.tp", "tds.tp.eq", "tds.init", "tds.nf", "tds.conc", "tds.reac",
                        "tds.reac.mat", "tds.flux", "tds.sym", "tds.outflow") or not key.startswith(("feature:", "node:")):
            continue
        row.update(state="Partially qualified", ui="Physics > Transport of Diluted Species",
                   implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                   "studio/engineering/fields.py", "web/src/Science.tsx"],
                   scientific="experiments/p3d/test_species.py",
                   interaction="web/qualify-authoring.mjs PROJECT tds, transport, plane-species or radial-species" if name in (
                       "physics.tds", "tds.tp", "tds.tp.eq", "tds.conc", "tds.reac", "tds.reac.mat") else None,
                   limitation="Single species in 3D, planar and axisymmetric components. Radial diffusion, inward flux and mass transfer checked with both schemes. Stationary migration with paired concentration and potential boundaries in 3D, planar and axisymmetric models. Prescribed or stationary computed velocity. One-way plug flow verified with SUPG and Galerkin. Electrode reaction flux tested separately.")
    for key in ("node:study.time", "node:physics.spf", "node:physics.tds", "node:tds.init"):
        row = ledger["rows"][key]
        row.update(scientific=row["scientific"]+" and experiments/p3d/test_transport_time.py",
                   limitation=row["limitation"]+" Also planar, radial and 3D transient species decay and 3D laminar plug-flow controls.")
        if key != "node:physics.spf":
            row["interaction"] = (row["interaction"] or "web/qualify-authoring.mjs PROJECT")+" or decay"
    for key in ("node:results.particles", "node:particle.outlet"):
        ledger["rows"][key].update(state="Partially qualified",
            ui="Study > Passive particle > All assigned inlets",
            implementation=["studio/core/particles.py", "studio/engineering/fields.py",
                            "web/src/Dataset.tsx", "web/src/ParticleResults.tsx"],
            interaction="web/qualify-authoring.mjs PROJECT pulse",
            scientific="experiments/p3d/test_release.py and experiments/p3d/test_transport_time.py",
            limitation="Fixed 3D CFD. Point or up to 64 inlet parcels, assigned outlets. Archived matching STEP flow and ray studies support spectral exposure, outlet distributions and history. Independent particle wall selection remains open.")
    for key in ("node:spf.inlet", "node:spf.outlet"):
        ledger["rows"][key].update(interaction="web/qualify-authoring.mjs PROJECT pulse",
            scientific="experiments/p3d/test_flow.py and experiments/p3d/test_release.py")
    ledger["rows"]["node:mp.te"].update(
        state="Partially qualified", ui="Physics > Thermal Expansion",
        implementation=["studio/core/physics.py", "studio/engineering/science.py",
                        "studio/engineering/native.py", "web/src/Science.tsx"],
        interaction="web/qualify-authoring.mjs PROJECT expansion",
        scientific="experiments/p3d/test_expansion.py",
        limitation="One domain in 3D, plane stress, plane strain or axisymmetry. Stationary small-strain isotropic elasticity with constant expansion coefficient. Studio recovers constrained thermal stress in plane strain.")
    ledger["rows"]["node:mp.nitf"].update(
        state="Partially qualified", ui="Physics > Nonisothermal Flow",
        implementation=["studio/core/physics.py", "studio/engineering/science.py",
                        "studio/engineering/native.py", "web/src/Science.tsx"],
        interaction="web/qualify-authoring.mjs PROJECT convection or buoyancy",
        scientific="experiments/p3d/test_convection.py",
        limitation="Stationary 3D plug flow, one fluid domain. Optional Boussinesq with −Z gravity. No conjugate heat transfer.")
    for key, row in ledger["rows"].items():
        if key == "node:physics.pde" or key.startswith(("node:pde.", "feature:pde.")):
            row.update(state="Partially qualified", ui="Physics > Coefficient Form PDE",
                       implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                       "studio/engineering/fields.py", "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_pde.py",
                       interaction=None if key.endswith((".init", ".src")) else "web/qualify-authoring.mjs PROJECT pde, plane-pde, radial-pde",
                       limitation="Single dimensionless scalar, constant coefficients, one domain in 3D, 2D or axisymmetry. Stationary Robin and transient reaction controls. Axisymmetric ModelPDE uses explicit radial weights. No nonlinear expressions.")
    for key, row in ledger["rows"].items():
        source_controls = {"cd.source", "cd.init", "cd.sym", "cd.ncd"}
        name = key.split(":", 1)[-1]
        if name in {"physics.cd", "cd.elyte", "cd.elyte.eq", "cd.es", "cd.ins", "cd.pot", *source_controls}:
            row.update(state="Partially qualified", ui="Physics > Secondary Current Distribution",
                       implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                       "studio/engineering/native.py", "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_electrodes.py",
                       interaction=None if name in source_controls else "web/qualify-authoring.mjs PROJECT cd, current, average, film, competing or polarization",
                       limitation="Stationary planar or 3D electrolyte, potential or one electrode under total or average current density control. Includes a user law i(eta) and project polarization tables with constant extrapolation. Standalone potential-controlled primary, linear and Butler–Volmer electrodes with resistive films. Competing side reactions use the parent selection.")
    ledger["rows"]["node:dg.ddom"].update(
        state="Partially qualified", ui="Physics > Electrode Surface > Deforming electrode and Study > Time stepping",
        implementation=["studio/core/deforming.py", "studio/core/mesh_motion.py", "studio/engineering/science.py",
                        "studio/engineering/fields.py", "studio/engineering/native.py", "web/src/Science.tsx"],
        scientific="experiments/p3d/test_motion.py", interaction="web/qualify-authoring.mjs PROJECT motion or galvanostatic",
        limitation="Single planar electrolyte. Primary potential, constant average Butler–Volmer current density and two-level primary current pulse. Heun or Euler, switch at a saved time. Moving frame coordinates retained. No remeshing.")
    for name in ("geom.paramcurve", "geom.polygon", "geom.tosolid"):
        ledger["rows"]["node:"+name].update(
            state="Partially qualified", ui="Geometry > Parametric Curve, Polygon and Convert to Solid",
            implementation=["studio/core/geometry.py", "studio/engineering/modeling.py", "web/src/CadStudio.tsx"],
            scientific="experiments/p3d/test_motion.py::test_wavy_species and experiments/p3b1/test_palette.py::test_profile_conversion",
            interaction="web/qualify-authoring.mjs PROJECT levelling",
            limitation="Single planar profile from a sinusoidal spline and open polygon. No general work plane or intersecting curves qualification.")
    for name in ("dg.pnmv", "cpl.average"):
        ledger["rows"]["node:"+name].update(
            state="Partially qualified", ui="Planar time-dependent species > Physics > Prescribed Normal Mesh Velocity",
            implementation=["studio/core/deforming.py", "studio/core/nodes.py", "studio/engineering/science.py",
                            "studio/engineering/native.py", "web/src/Science.tsx"],
            scientific="experiments/p3d/test_motion.py::test_diffusion_layer and test_wavy_species",
            interaction="web/qualify-authoring.mjs PROJECT diffusion-layer or levelling",
            limitation="Quasi-static planar species. Verified flat and sinusoidal diffusion layers. Average is bound to one dissolution selection for opposite-edge speed only. General operator authoring and remeshing remain open.")
    ledger["rows"]["node:dg.ddom"]["limitation"] += " Also quasi-static planar species with prescribed normal mesh velocity."
    for name in ("study.time", "physics.cd", "cd.es", "cd.sym", "cd.pot"):
        row = ledger["rows"]["node:"+name]
        row.update(scientific=row["scientific"]+" and experiments/p3d/test_motion.py",
                   interaction=(row["interaction"]+" or " if row["interaction"] else "")+"web/qualify-authoring.mjs PROJECT motion",
                   limitation=row["limitation"]+" Also planar time-dependent primary electrode motion without remeshing.")
    for key, row in ledger["rows"].items():
        name = key.split(":", 1)[-1]
        if name in {"cd.electrode", "cd.ies", "cd.epot", "cd.egnd", "cd.encd", "tests/test_solid_electrode.py"}:
            row.update(state="Partially qualified", ui="2D > Current Distribution > Electrode and Internal Electrode Surface",
                       implementation=["studio/core/physics.py", "studio/core/sif.py", "studio/core/results.py",
                                       "studio/engineering/science.py", "studio/engineering/native.py",
                                       "studio/engineering/fields.py", "web/scene.py", "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_stack.py and tests/test_solid_electrode.py",
                       interaction=None if name in {"cd.egnd", "cd.encd"} else "web/qualify-authoring.mjs PROJECT stack",
                       limitation="Stationary planar pair of domains with a shared interface and constant conductivities. Linear, Butler–Volmer and resistive film BV series controls. Ground and current density have API controls only. Side-fed strip verified through the API. See mp.ech for electrolyte heating only.")
            if name in {"cd.electrode", "cd.epot", "cd.ies"}:
                row["ui"] = "Physics > Current Distribution > Electrode and Internal Electrode Surface"
                row["scientific"] += " and experiments/p3d/test_stack.py::test_spatial_step_electrode"
                row["interaction"] += " and experiments/p3d/design-review/spatial-step-electrode.png"
                row["limitation"] += (" The 3D conforming STEP pair is qualified with Butler–Volmer kinetics and a voltage terminal. "
                                      "Archived phase potentials, current densities and one-sided interface rates retain their original domains.")
    ledger["rows"]["node:physics.cd"]["limitation"] += " See cd.ies for the stationary planar and 3D two-domain stack."
    ledger["rows"]["node:cd.er"].update(
        state="Partially qualified", ui="Physics > Electrode Reaction",
        implementation=["studio/core/physics.py", "studio/core/electrochem.py", "studio/engineering/science.py",
                        "studio/engineering/native.py", "web/src/Science.tsx"],
        scientific="experiments/p3d/test_electrodes.py", interaction="web/qualify-authoring.mjs PROJECT competing",
        limitation="Shares a kinetic parent selection. BV with a non-dissolving anodic Tafel reaction verified. No species feedback, moving boundary or dissolving side reaction editor.")
    ledger["rows"]["node:mp.ech"].update(
        state="Partially qualified", ui="Physics > Electrochemical Heating",
        implementation=["studio/core/physics.py", "studio/core/sif.py", "studio/core/results.py",
                        "studio/engineering/science.py", "studio/engineering/fields.py", "web/src/Dataset.tsx"],
        scientific="experiments/p3d/test_ech.py", interaction="web/qualify-authoring.mjs PROJECT ech",
        limitation="Stationary single electrolyte with constant conductivity and potential control. Planar and revolved Butler–Volmer cells with optional activation heat. Radial conduction verified for concentric electrodes. No competing volumetric source. Temperature-dependent feedback remains open.")
    ledger["rows"]["node:materials"].update(
        state="Partially qualified", ui="Materials > Material Library",
        implementation=["web/src/MaterialLibrary.tsx", "web/src/OpticalSamples.tsx", "web/src/optical.ts"],
        interaction="web/qualify-materials.mjs", scientific="web/src/materials.test.mjs",
        limitation="Reference spectra display original samples only. Formula-only records are not graphed. Optical constants are not solid material inputs.")
    for key, row in ledger["rows"].items():
        name = key.split(":", 1)[-1]
        if name in {"physics.acpr", "acpr.pressure", "acpr.soft", "acpr.nacc", "acpr.pwr", "acpr.imp", "acpr.hard", "acpr.pam"}:
            row.update(state="Partially qualified", ui="Physics > Pressure Acoustics, Frequency Domain",
                       implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                       "studio/engineering/fields.py", "studio/engineering/native.py",
                                       "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_acoustics.py",
                       interaction=None if name in {"acpr.imp", "acpr.nacc", "acpr.pwr"} else "web/qualify-authoring.mjs PROJECT acpr",
                       limitation="3D homogeneous duct with two frequencies. Exterior pressure tested separately. Directivity pending.")
        if name in {"acpr.nacc", "acpr.swr", "acpr.efc"}:
            row.update(state="Partially qualified", ui="Physics > Pressure Acoustics > boundary features",
                       implementation=["studio/core/acoustics.py", "studio/engineering/science.py",
                                       "studio/engineering/native.py", "web/src/Science.tsx", "web/src/Dataset.tsx"],
                       scientific="experiments/p3d/test_sphere.py",
                       interaction="web/qualify-acoustics.mjs",
                       limitation="3D homogeneous pulsating sphere at 500 Hz. Closed concentric outer surface, exterior points only. Directivity pending.")
        if name in {"physics.tds", "tds.tp", "tds.conc", "physics.cd", "cd.pot", "cd.elyte"}:
            row.update(scientific=row["scientific"]+" and experiments/p3d/test_ions.py",
                       interaction=(row["interaction"] or "")+" or web/qualify-authoring.mjs PROJECT ions",
                       limitation=row["limitation"]+" Nernst–Planck with prescribed potentials, paired concentration faces and one species. Migration excludes concentration feedback.")
        if name == "tds.esc":
            row.update(state="Partially qualified", ui="Physics > Transport of Diluted Species > Electrode Surface Coupling",
                       implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                       "studio/engineering/native.py", "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_faraday.py",
                       interaction="web/qualify-authoring.mjs PROJECT faraday or concentration",
                       limitation="Stationary 3D single diffusion domain, matching potential-controlled electrode. Linear kinetics tested with and without linearized Nernst feedback. Also concentration-dependent Butler–Volmer with a cathodic concentration ratio and Faraday feedback. No migration or separate bulk domain.")
        if name in {"physics.cd", "cd.es", "physics.tds", "tds.tp", "tds.conc"}:
            row.update(scientific=row["scientific"]+" and experiments/p3d/test_faraday.py",
                       interaction=row["interaction"]+" or web/qualify-authoring.mjs PROJECT faraday or concentration")
        if name in {"physics.acpr", "acpr.pam", "acpr.pressure", "acpr.soft", "acpr.hard"}:
            row.update(interaction=row["interaction"]+" or duct2d",
                       limitation=row["limitation"]+" Also planar quadratic duct with sound-soft termination.")
        if name in {"physics.solid", "solid.lemm", "solid.disp", "solid.bload"}:
            row.update(state="Partially qualified", ui=row.get("ui") or "Physics > Solid Mechanics > "+name,
                       implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                       "studio/engineering/fields.py", "web/src/Science.tsx"],
                       scientific=((row.get("scientific") or "")+" experiments/p3d/test_planar.py").strip(),
                       interaction=((row.get("interaction") or "")+" web/qualify-authoring.mjs PROJECT plane-stress or plane-strain").strip(),
                       limitation=((row.get("limitation") or "").replace("3D bar only", "3D bar")+
                                   " Planar stationary patch with prescribed components and edge traction. "
                                   "Planar Bossak dynamics uses fixed supports and boundary loads.").strip())
        if name == "results.dose":
            row.update(state="Partially qualified", ui="Study > Ray Tracing > Static optical dose",
                       implementation=["studio/core/dose.py", "studio/engineering/optical.py", "web/src/OpticalStudy.tsx"],
                       scientific="experiments/p3d/test_optical.py::test_static_exposure",
                       interaction="web/qualify-optics.mjs PROJECT dose",
                       limitation="Static cell or grid volume and detector faces during trace. SI batch archives. Saved matching STEP flow and ray solutions support spectral trajectory dose and residence distributions. General historical static dose editing remains open.")
        if name == "optics.raysrc":
            row.update(state="Partially qualified", ui="Physics > Ray Optics > Ray File Source",
                       implementation=["studio/core/optics.py", "studio/core/ray_optics.py",
                                       "studio/engineering/optical.py", "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_optical.py::test_ray_file",
                       interaction="web/qualify-optics.mjs PROJECT rays",
                       limitation="UTF-8 ray tables up to 128 KiB, physical powers only. External launch with unit ambient index. NPZ import pending.")
        if name == "optics.regsrc":
            row.update(state="Partially qualified", ui="Physics > Ray Optics > Region Source",
                       implementation=["studio/core/ray_optics.py", "studio/engineering/science.py",
                                       "studio/engineering/optical.py", "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_optical.py",
                       interaction="web/qualify-optics.mjs PROJECT region",
                       limitation="Isotropic interior point and collimated volume source. Oblique line and plane cases pending.")
        if name in {"physics.optics", "optics.medium", "optics.surfsrc", "optics.detector", "optics.finish", "study.raytrace"}:
            row.update(state="Partially qualified", ui="Physics > Ray Optics, Study > Ray Tracing",
                       implementation=["studio/core/optics.py", "studio/core/ray_optics.py",
                                       "studio/engineering/optical.py", "studio/engineering/worker.py",
                                       "web/src/OpticalStudy.tsx", "web/src/Coating.tsx"],
                       scientific="experiments/p3d/test_optical.py",
                       interaction=("web/qualify-optics.mjs PROJECT glass" if name == "optics.medium" else "web/qualify-optics.mjs PROJECT film" if name in {"optics.finish", "optics.detector"} else "web/qualify-optics.mjs PROJECT bands"),
                       limitation="One homogeneous 3D medium. Built-in dispersion snapshots, personal optical import pending. Normal and cone sources, exitance, discrete lines, automatic bands with shared density or line weights and full or interval power, incident, entered and escaped power, constant-index coatings and ABg scattering, diffuse and mirror finishes, absorber, absolute partition and independent fluence grid. Archived orthogonal scoring grid slices and detector spectra. No ray overlay yet.")
        if name in {"physics.cir", "cir.vsource", "cir.isource", "cir.resistor"}:
            row.update(state="Partially qualified", ui="Physics > Magnetic Fields > Add Electrical Circuit",
                       implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                       "studio/engineering/native.py", "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_circuit.py",
                       interaction=None if name == "cir.isource" else "web/qualify-authoring.mjs PROJECT circuit, circuit-ac, circuit-rl or massive",
                       limitation="Planar series loop with one stranded coil. DC voltage and current. AC and transient voltage drive. Zero phase. Massive copper conductor with DC voltage.")
        if name in {"physics.mf", "mf.al", "mf.ecd", "mf.coil", "mf.mi", "mf.init", "mf.pot", "mf.pmc"}:
            row.update(state="Partially qualified", ui="Physics > Magnetic Fields",
                       implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                       "studio/engineering/native.py", "studio/engineering/fields.py",
                                       "web/src/Science.tsx"],
                       scientific="experiments/p3d/test_magnetic.py",
                       interaction=None if name == "mf.pmc" else "web/qualify-authoring.mjs PROJECT " + (
                           "skin" if name == "mf.pot" else "mf" if name == "mf.coil" else "winding" if name == "mf.ecd" else "mf or winding"),
                       limitation="Planar wire, stranded coil and uniform strip. Harmonic skin depth with potential excitation at 50 and 500 Hz. Stranded DC, AC, transient and massive DC in experiments/p3d/test_circuit.py. Axisymmetry restricted to stationary external azimuthal current density and default magnetic insulation.")
        if name == "physics.plate" or name.startswith("plate."):
            row.update(state="Partially qualified", ui="Physics > Plate",
                       implementation=["studio/core/physics.py", "studio/engineering/science.py",
                                       "studio/engineering/native.py", "studio/engineering/fields.py",
                                       "web/src/Science.tsx", "web/scene.py"],
                       scientific="experiments/p3d/test_plate.py",
                       interaction=None if name in {"plate.disp", "plate.free"} else
                                   "web/qualify-authoring.mjs PROJECT plate or plate-modes",
                       limitation="Single 2D domain. Linear triangles. Static clamped or simply supported square, prescribed cantilever tip and unloaded bending modes. Mapped quad authoring pending.")
    for key in ("file:app/core/electrochem.py", "file:tests/test_phase2_meshing_and_kpis.py"):
        ledger["rows"][key].update(
            state="Partially qualified", ui="Current Distribution > Electrode Surface > Deforming average current > Results",
            implementation=["studio/core/electrochem.py", "studio/engineering/native.py", "web/src/Science.tsx"],
            scientific="experiments/p3d/test_motion.py::test_electropolishing and tests/test_phase2_meshing_and_kpis.py",
            interaction="web/qualify-authoring.mjs PROJECT polishing",
            limitation="Single planar electrolyte and graph-like electrode. Detrended line profile and current crowding. No ISO certification.")
    for key in ("node:cd.es", "feature:cd.es", "node:dg.ddom", "node:physics.cd"):
        ledger["rows"][key]["scientific"] += ", experiments/p3d/test_motion.py::test_electropolishing"
    for name in ("study.stationary", "study.solvers", "study.solver"):
        ledger["rows"]["node:"+name].update(
            state="Partially qualified", ui="Study > Configure solver > Stationary coupling or individual physics",
            implementation=["studio/engineering/contracts.py", "studio/engineering/science.py",
                            "studio/core/sif.py", "web/src/SolverPanel.tsx", "web/src/Science.tsx"],
            scientific="experiments/p3d/test_stack.py, experiments/p3d/test_ech.py, experiments/p3d/test_history.py",
            interaction="web/qualify-authoring.mjs PROJECT heated-stack",
            limitation="Outer iteration, tolerance and relaxation on stationary Elmer coupling and internal electrodes. Separate nonlinear tolerance and iteration limits per physics. No arbitrary solver keywords, prior solution selection or general solver sequence editing.")
    heating = ledger["rows"]["node:mp.ech"]
    heating["scientific"] += ", experiments/p3d/test_stack.py::test_stack_heating"
    heating["interaction"] += " or heated-stack"
    heating["scientific"] += " and experiments/p3d/test_stack.py::test_spatial_step_electrode"
    heating["interaction"] += " and experiments/p3d/design-review/spatial-heated-stack.png"
    heating["scientific"] += " and experiments/p3d/test_engineering_tutorials.py::test_cooled_coupon"
    heating["interaction"] += " and experiments/p3d/design-review/cooled-coupon-profile.png"
    heating["limitation"] += (" The planar electrolyte-only option remains available. The full stationary Cartesian stack "
                              "adds both phase Joule losses and interface activation heat. The 3D STEP benchmark closes the "
                              "generated heat against the prescribed-temperature reactions. Linear or Butler–Volmer kinetics without films.")
    heating["implementation"].extend(["studio/engineering/native.py", "web/scene.py", "web/src/Science.tsx"])
    ledger["rows"]["node:mesh.mapped"].update(
        state="Partially qualified", ui="Mesh > Mapped and Mesh > Distribution",
        implementation=["studio/core/meshing.py", "studio/engineering/science.py", "studio/engineering/native.py",
                        "web/scene.py", "web/projections.py", "web/src/Science.tsx"],
        scientific="experiments/p3d/test_motion.py::test_wavy_species, experiments/p3d/test_distribution.py and experiments/p3d/test_electrical.py",
        interaction="web/qualify-authoring.mjs PROJECT mapped-layer",
        limitation="Single four-sided domain with matched counts. Quadratic quad9, planar species, moving current distribution, EC/ES and heat. Axisymmetric electrical controls. No mixed or multiple domains.")
    ledger["rows"]["node:mesh.ftri"].update(state="Partially qualified",
        ui="2D component > Mesh > Global size",
        implementation=["studio/core/meshing.py", "studio/engineering/native.py", "web/scene.py", "web/projections.py"],
        interaction="web/qualify-authoring.mjs PROJECT duct2d", scientific="experiments/p3d/test_acoustics.py",
        limitation="Free quadratic triangles and linear plate and planar flow triangles, Gmsh minSICN. See mesh.mapped for structured quads. Mixed meshes pending.")
    for kind in ("physics.ht", "ht.solid", "ht.init", "ht.insulation", "ht.source"):
        ledger["rows"]["node:"+kind].update(state="Partially qualified",
            ui="Physics > Heat Transfer",
            implementation=["studio/core/physics.py", "studio/engineering/science.py",
                            "studio/engineering/native.py", "web/src/Science.tsx"],
            scientific="experiments/p3d/test_transient.py",
            interaction="web/qualify-authoring.mjs PROJECT ht",
            limitation="3D, planar and axisymmetric insulated solids with uniform initial temperature and volumetric heating.")
        ledger["rows"]["node:"+kind]["interaction"] += ", plane-heat, radial-heat"
    for kind in ("ht.temperature", "ht.radiation"):
        radiation = kind == "ht.radiation"
        ledger["rows"]["node:"+kind].update(
            state="Partially qualified", ui="Heat Transfer > Boundary conditions",
            implementation=["studio/core/physics.py", "studio/core/sif.py",
                            "studio/engineering/science.py", "web/src/Science.tsx"],
            scientific=("experiments/p3d/test_features.py::test_radiative_balance" if radiation else
                        "experiments/p3d/test_transient.py::test_section_conduction and experiments/p3d/test_features.py"),
            interaction="web/qualify-authoring.mjs PROJECT "+("radiation" if radiation else "convection"),
            limitation=("3D constant idealized surface emissivity. Stationary heat flux balance only." if radiation else
                        "Constant temperatures on a plane wall, annulus or 3D end faces."))
    for key in ("node:ht.fluid", "feature:ht.fluid", "feature:ht.fluid.eq"):
        ledger["rows"][key].update(
            state="Partially qualified", ui="Heat Transfer > Domain equations > Fluid · prescribed velocity",
            implementation=["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py",
                            "web/src/CadCommands.tsx", "web/src/Science.tsx"],
            scientific="experiments/p3d/test_transient.py::test_prescribed_velocity and experiments/p3d/test_convection.py",
            interaction="web/qualify-authoring.mjs PROJECT advected-heat",
            limitation="Uniform prescribed velocity in stationary planar and 3D thermal channels. Computed flow uses mp.nitf separately.")
    for name in ("physics.spf", "spf.fp", "spf.init", "spf.wall", "spf.inlet", "spf.outlet"):
        row = ledger["rows"]["node:"+name]
        row.update(state="Partially qualified", ui="Physics > Single-Phase Flow > Flow formulation",
                   implementation=["studio/core/physics.py", "studio/core/sif.py", "studio/engineering/science.py",
                                   "studio/engineering/native.py", "studio/engineering/fields.py", "web/src/Science.tsx"],
                   scientific=((row.get("scientific") or "")+" experiments/p3d/test_flow.py").strip(),
                   interaction=((row.get("interaction") or "")+" web/qualify-authoring.mjs PROJECT k-epsilon").strip(),
                   limitation=((row.get("limitation") or "")+" Stationary planar Elmer Poiseuille and k-epsilon channel only. OpenFOAM laminar and RANS evidence under file:app/core/backends/openfoam/runner.py. Axisymmetric pending.").strip())
    ledger["rows"]["node:mesh.distribution"].update(
        state="Partially qualified", ui="Mesh > Distribution or Study > OpenFOAM > Specify cell counts",
        implementation=["studio/engineering/foam.py", "studio/core/backends/openfoam/blocks.py", "web/src/FlowBackend.tsx"],
        scientific="experiments/p3d/test_foam.py and experiments/p3d/test_distribution.py",
        interaction="web/qualify-authoring.mjs PROJECT sst or graded-plates",
        limitation="OpenFOAM single rectangular block, uniform X and uniform or symmetric graded Y. Gmsh 2D and 3D edges with geometric progression and reversal. No arithmetic progression.")
    ledger["rows"]["node:mesh.distribution"]["implementation"].extend([
        "studio/engineering/science.py", "studio/core/meshing.py", "web/src/Science.tsx"])
    for module in ("blocks", "case", "convert", "dicts", "install", "polymesh", "runner", "dialect"):
        path = f"core/backends/openfoam/{module}.py"
        ledger["rows"]["file:app/"+path].update(
            state="Partially qualified", ui="Stationary planar flow > Study > Use OpenFOAM",
            implementation=["studio/"+path, "studio/engineering/foam.py", "studio/engineering/worker.py",
                            "web/src/FlowBackend.tsx", "web/src/Science.tsx", "web/src/Dataset.tsx"],
            scientific="experiments/p3d/test_foam.py", interaction="web/qualify-authoring.mjs PROJECT openfoam, sst, foam-ke",
            limitation="Foundation 13 and 14 on Linux. Planar RANS and single-domain tetrahedral laminar flow on imported STEP with native checkMesh, archived cells and reconstructed nodal display. Three-dimensional RANS requires Foundation 14.")
    for name in ("geom.finalize", "material", "physics.solid", "solid.lemm", "solid.fixed", "solid.bload"):
        row = ledger["rows"]["node:"+name]
        row["interaction"] += " and web/qualify-reassign.mjs PROJECT OUT split"
        row["scientific"] += " experiments/p3d/reassign.py and experiments/p3d/test_handoff.py::test_two_material_bar"
        row["limitation"] = row["limitation"] + (
            " Connected two-domain bars tested in stationary 3D linear elasticity only. No contact.")
    record_ux_amendment(ledger["rows"])
    # Same legacy identifier, separate implementation and node records.
    # Keep their original source references, and share only bounded evidence.
    for name in ("ht.solid", "ht.init", "ht.insulation", "ht.source", "ht.temperature", "ht.radiation", "ht.heatflux", "ht.symmetry",
                 "solid.init", "solid.free", "solid.fixed", "solid.roller", "solid.symmetry",
                 "es.infinity", "es.pot", "es.scd", "es.scharge", "ec.ncd",
                 "solid.bodyload", "solid.gravity", "es.terminal", "es.ground", "ec.ground", "ec.pot",
                 "spf.init", "spf.fp", "spf.wall", "spf.inlet", "spf.outlet", "spf.symmetry", "spf.vf", "spf.gravity"):
        node = ledger["rows"]["node:"+name]
        ledger["rows"]["feature:"+name].update({field: node[field] for field in
            ("state", "ui", "implementation", "scientific", "interaction", "limitation")})
    record_completion_work(ledger["rows"])
    record_workbench_backlog(ledger["rows"])
    record_detached_graphics(ledger["rows"])
    record_archived_reports(ledger["rows"])
    record_native_mpi_recovery(ledger["rows"])
    record_integration(ledger["rows"])
    record_playback(ledger["rows"])
    record_conforming_electrical(ledger["rows"])
    record_optical_surfaces(ledger["rows"])
    record_polar_profiles(ledger["rows"])
    record_comb_cell(ledger["rows"])
    record_revolved_cell(ledger["rows"])
    record_sweep_response(ledger["rows"])
    record_cup_magnet(ledger["rows"])
    record_initial_conditions(ledger["rows"])
    record_power_history(ledger["rows"])
    record_flow_overlays(ledger["rows"])
    record_contours(ledger["rows"])
    record_mirrored_meridian(ledger["rows"])
    record_comparison_profiles(ledger["rows"])
    record_flow_cell(ledger["rows"])
    record_exterior_pressure(ledger["rows"])
    record_panel(ledger["rows"])
    record_overlay_history(ledger["rows"])
    record_drive_shaft(ledger["rows"])
    record_circuit_series(ledger["rows"])
    record_yoke(ledger["rows"])
    record_magnetic_vectors(ledger["rows"])
    record_ray_profile(ledger["rows"])
    record_chemical_volume(ledger["rows"])
    record_interval_rates(ledger["rows"])
    record_acoustic_vectors(ledger["rows"])
    record_entity_map(ledger["rows"])
    record_linear_drag(ledger["rows"])
    record_bend(ledger["rows"])
    record_grouped_nodal_integrals(ledger["rows"])
    record_grouped_nodal_histories(ledger["rows"])
    record_nodal_distribution(ledger["rows"])
    record_extrema(ledger["rows"])
    record_surface_probe(ledger["rows"])
    record_directivity(ledger["rows"])
    record_particle_motion(ledger["rows"])
    record_particle_replay(ledger["rows"])
    record_particle_wall_rebound(ledger["rows"])
    record_particle_stokes_settling(ledger["rows"])
    record_particle_schiller_naumann(ledger["rows"])
    record_settling_duct_lesson(ledger["rows"])
    record_personal_indices(ledger["rows"])
    record_volume_phase(ledger["rows"])
    record_cold_plate(ledger["rows"])
    record_bulk_loss(ledger["rows"])
    record_isosurfaces(ledger["rows"])
    record_flexure(ledger["rows"])
    record_particle_recovery(ledger["rows"])
    record_boundary_transport(ledger["rows"])
    record_archived_faces(ledger["rows"])
    record_gas_mixer(ledger["rows"])
    record_result_navigator(ledger["rows"])
    record_oblique_emitter(ledger["rows"])
    record_calibration(ledger["rows"])
    record_optical_search(ledger["rows"])
    record_film_amount(ledger["rows"])
    record_translation(ledger["rows"])
    record_trough(ledger["rows"])
    record_grid_exposure(ledger["rows"])
    record_scattering_sphere(ledger["rows"])
    record_section_flow(ledger["rows"])
    record_spatial_streamlines(ledger["rows"])
    record_velocity_gradients(ledger["rows"])
    record_cell_sections(ledger["rows"])
    record_transient_cells(ledger["rows"])
    record_cell_time_statistics(ledger["rows"])
    record_cell_window_reuse(ledger["rows"])
    record_archived_selection_analysis(ledger["rows"])
    record_boundary_layers(ledger["rows"])
    record_cad_authoring(ledger["rows"])
    record_step_conduction(ledger["rows"])
    record_step_elasticity(ledger["rows"])
    record_step_dynamics(ledger["rows"])
    record_step_electrical(ledger["rows"])
    record_composed_selections(ledger["rows"])
    record_radial_selections(ledger["rows"])
    record_meridian_flow(ledger["rows"])
    record_transient_section_ports(ledger["rows"])
    record_meridian_derivatives(ledger["rows"])
    record_cylindrical_elasticity(ledger["rows"])
    record_meridian_transport(ledger["rows"])
    record_meridian_heat(ledger["rows"])
    record_polyline(ledger["rows"])
    record_parametric_profile(ledger["rows"])
    record_ion_throat(ledger["rows"])
    record_sleeve_cell(ledger["rows"])
    record_electric_recovery(ledger["rows"])
    record_conductivity_feedback(ledger["rows"])
    record_total_strain(ledger["rows"])
    record_stress_loads(ledger["rows"])
    record_comparison_fields(ledger["rows"])
    record_pressure_head(ledger["rows"])
    record_plate_bending(ledger["rows"])
    record_mesh_metrics(ledger["rows"])
    record_mesh_comparison(ledger["rows"])
    record_native_face_inspector(ledger["rows"])
    record_native_face_ranges(ledger["rows"])
    record_native_wall_refinement(ledger["rows"])
    record_native_face_comparison(ledger["rows"])
    record_mesh_rebuild_reference(ledger["rows"])
    record_spatial_block_grading(ledger["rows"])
    record_outlet_curves(ledger["rows"])
    record_lesson_filters(ledger["rows"])
    record_heat_advection(ledger["rows"])
    record_directional_conductivity(ledger["rows"])
    record_rotated_conductivity(ledger["rows"])
    record_laminated_spreader(ledger["rows"])
    record_transient_joule(ledger["rows"])
    record_probe_histories(ledger["rows"])
    record_temporal_field(ledger["rows"])
    record_transient_flow_heat(ledger["rows"])
    record_transient_section_heat(ledger["rows"])
    record_preheater_startup(ledger["rows"])
    record_study_change(ledger["rows"])
    record_flow_species(ledger["rows"])
    record_domain_monitor(ledger["rows"])
    record_single_physics(ledger["rows"])
    record_cyclone(ledger["rows"])
    record_field_focus(ledger["rows"])
    record_conjugate_plate(ledger["rows"])
    record_fluid_scope_results(ledger["rows"])
    record_result_figure(ledger["rows"])
    record_project_report(ledger["rows"])
    record_native_wall_results(ledger["rows"])
    record_free_surface_tank(ledger["rows"])
    record_wall_face_maps(ledger["rows"])
    record_wall_analysis_reuse(ledger["rows"])
    record_wall_friction(ledger["rows"])
    record_sand_grain_wall(ledger["rows"])
    record_spalart_allmaras(ledger["rows"])
    record_spatial_spalart_startup(ledger["rows"])
    record_native_association_catalogue(ledger["rows"])
    record_reusable_cell_analysis(ledger["rows"])
    record_pin_insert_lesson(ledger["rows"])
    record_illustrated_reports(ledger["rows"])
    record_conforming_optical_media(ledger["rows"])
    record_saved_plot_views(ledger["rows"])
    record_scoped_media_losses(ledger["rows"])
    record_domain_absorption(ledger["rows"])
    record_interface_detectors(ledger["rows"])
    record_interface_emitters(ledger["rows"])
    record_independent_source_spectra(ledger["rows"])
    record_spatial_report_figures(ledger["rows"])
    record_offline_analysis_attachments(ledger["rows"])
    record_acoustic_sweep(ledger["rows"])
    record_sweep_probe(ledger["rows"])
    record_axisymmetric_acoustics(ledger["rows"])
    record_layered_acoustics(ledger["rows"])
    record_acoustic_power_spectra(ledger["rows"])
    record_revolved_acoustic_balance(ledger["rows"])
    record_lined_silencer(ledger["rows"])
    record_sensor_carrier(ledger["rows"])
    record_gel_cassette(ledger["rows"])
    record_pulse_latch(ledger["rows"])
    record_sweep_repair_ux(ledger["rows"])
    record_optical_frames(ledger["rows"])
    record_thermal_contact(ledger["rows"])
    record_thermal_schedules(ledger["rows"])
    record_thermal_film(ledger["rows"])
    record_thermal_radiation(ledger["rows"])
    record_species_schedules(ledger["rows"])
    record_independent_species(ledger["rows"])
    record_species_comparison(ledger["rows"])
    record_cartesian_grids(ledger["rows"])
    record_editor_return(ledger["rows"])
    record_profile_overlay(ledger["rows"])
    record_meridional_time_profiles(ledger["rows"])
    record_revolved_electrode_stack(ledger["rows"])
    record_revolved_stack_heating(ledger["rows"])
    record_section_electrode_currents(ledger["rows"])
    record_personal_medium_spectra(ledger["rows"])
    record_plot_annotations(ledger["rows"])
    record_independent_species_convection(ledger["rows"])
    record_two_species_computed_flow(ledger["rows"])
    record_planar_shared_species_flow(ledger["rows"])
    record_planar_transient_species_flow(ledger["rows"])
    record_structural_load_tables(ledger["rows"])
    record_archived_thermal_workflows(ledger["rows"])
    record_electrical_balance(ledger["rows"])
    record_section_electrical_balance(ledger["rows"])
    record_layered_joule(ledger["rows"])
    record_step_thermoelastic_reactions(ledger["rows"])
    record_conductive_balance(ledger["rows"])
    record_section_heat_balance(ledger["rows"])
    record_radiation_enclosure(ledger["rows"])
    record_transient_thermoelasticity(ledger["rows"])
    record_temperature_dependent_modulus(ledger["rows"])
    record_support_moments(ledger["rows"])
    record_interpolated_temperature(ledger["rows"])
    record_step_conjugate_geometry(ledger["rows"])
    record_thermoviscous_flow(ledger["rows"])
    record_tank_release_lesson(ledger["rows"])
    record_harmonic_sections(ledger["rows"])
    record_section_modes(ledger["rows"])
    record_planar_stability(ledger["rows"])
    record_prescribed_motion(ledger["rows"])
    record_structural_body_force(ledger["rows"])
    record_spatial_free_surface(ledger["rows"])
    record_parallel_free_surface(ledger["rows"])
    record_spherical_liquid_drop(ledger["rows"])
    record_hexahedral_volume(ledger["rows"])
    record_conforming_openfoam_domains(ledger["rows"])
    record_species_conversion(ledger["rows"])
    record_tracer_conversion_lesson(ledger["rows"])
    record_domain_flow_history(ledger["rows"])
    record_pde_domain_coefficients(ledger["rows"])
    record_pde_diffusive_flux(ledger["rows"])
    record_acoustic_monopoles(ledger["rows"])
    record_vented_source_cavity_lesson(ledger["rows"])
    record_waisted_elastomer_lesson(ledger["rows"])
    record_acoustic_source_spectra(ledger["rows"])
    record_revolved_species_conversion(ledger["rows"])
    record_computed_species_conversion(ledger["rows"])
    record_transient_pde_diffusion(ledger["rows"])
    record_pde_diffusion_history(ledger["rows"])
    record_pde_time_tables(ledger["rows"])
    record_finite_solid_sections(ledger["rows"])
    record_finite_support_reactions(ledger["rows"])
    record_compressible_neo_hookean(ledger["rows"])
    record_finite_load_continuation(ledger["rows"])
    record_paired_electrical_contact(ledger["rows"])
    record_electrical_contact_power(ledger["rows"])
    record_axial_current_normalization(ledger["rows"])
    record_paired_joule_heating(ledger["rows"])
    record_resistive_contact_joule_heat(ledger["rows"])
    record_revolved_contact_joule_heat(ledger["rows"])
    record_contact_heat_partition(ledger["rows"])
    record_transient_contact_joule_heat(ledger["rows"])
    record_spatial_contact_joule_heat(ledger["rows"])
    record_scheduled_resistive_contact(ledger["rows"])
    record_transient_spatial_contact_heat(ledger["rows"])
    record_current_driven_contact_heat(ledger["rows"])
    record_two_terminal_contact_heat(ledger["rows"])
    record_contact_transient_energy(ledger["rows"])
    record_contact_external_heat_balance(ledger["rows"])
    record_contact_ambient_radiation(ledger["rows"])
    record_graded_transient_contact_heat(ledger["rows"])
    record_tabulated_contact_capacity(ledger["rows"])
    record_graded_planar_contact_drive(ledger["rows"])
    record_independent_contact_drive(ledger["rows"])
    record_mixed_contact_drive(ledger["rows"])
    record_contact_power_history(ledger["rows"])
    record_finite_volume_ratio(ledger["rows"])
    record_scheduled_joule_drive(ledger["rows"])
    record_native_joule_source(ledger["rows"])
    record_pulsed_annular_heater(ledger["rows"])
    record_resistive_joint_lesson(ledger["rows"])
    record_graded_contact_pad_lesson(ledger["rows"])
    record_contact_heat_balance_lesson(ledger["rows"])
    record_maxwell_relaxation(ledger["rows"])
    record_support_reaction_history(ledger["rows"])
    record_thermal_maxwell_relaxation(ledger["rows"])
    record_domain_side_resultants(ledger["rows"])
    record_revolved_eddy_currents(ledger["rows"])
    record_induction_heating(ledger["rows"])
    record_induction_sleeve_lesson(ledger["rows"])
    record_induction_temperature_feedback(ledger["rows"])
    record_j2_plasticity(ledger["rows"])
    record_revolved_j2_plasticity(ledger["rows"])
    record_j2_solver_capability(ledger["rows"])
    record_plastic_tensile_coupon(ledger["rows"])
    record_rigid_stop(ledger["rows"])
    record_structural_contact(ledger["rows"])
    record_spatial_structural_contact(ledger["rows"])
    record_spatial_initial_contact_clearance(ledger["rows"])
    record_steady_sliding_contact(ledger["rows"])
    record_sticking_contact(ledger["rows"])
    record_automatic_coulomb_contact(ledger["rows"])
    record_tangential_contact_clearance(ledger["rows"])
    record_contact_edge_profile(ledger["rows"])
    record_seating_shoe(ledger["rows"])
    record_stationary_beam(ledger["rows"])
    record_beam_line_load(ledger["rows"])
    record_beam_modes(ledger["rows"])
    record_harmonic_beam(ledger["rows"])
    record_transient_beam(ledger["rows"])
    record_beam_section_resultants(ledger["rows"])
    record_piecewise_beam(ledger["rows"])
    record_beam_segment_loads(ledger["rows"])
    record_dynamic_beam_segment_loads(ledger["rows"])
    record_offset_sensor_arm(ledger["rows"])
    record_sensor_rail_lesson(ledger["rows"])
    record_cylindrical_shell(ledger["rows"])
    record_rectangular_shell(ledger["rows"])
    record_rectangular_shell_modes(ledger["rows"])
    record_harmonic_shell_pressure(ledger["rows"])
    record_transient_shell_pressure(ledger["rows"])
    record_vibrating_cover_lesson(ledger["rows"])
    record_cylindrical_shell_dynamics(ledger["rows"])
    record_rectangular_shell_edge_and_stress(ledger["rows"])
    record_polygon_shell(ledger["rows"])
    record_local_shell_sections(ledger["rows"])
    record_shell_region_resultants(ledger["rows"])
    record_local_shell_modes(ledger["rows"])
    record_forced_spatial_shell_sections(ledger["rows"])
    record_dynamic_shell_resultants(ledger["rows"])
    record_simple_shell_supports(ledger["rows"])
    record_shell_cutout(ledger["rows"])
    record_profile_coverage(ledger["rows"])
    return ledger


if __name__ == "__main__":
    if sys.argv[1] == "--extract":
        print(json.dumps(extract(sys.argv[2])))
    else:
        data = inventory(*sys.argv[1:])
        path = Path(__file__).with_name("ledger.json")
        path.write_text(json.dumps(data, indent=1, ensure_ascii=False)+"\n")
