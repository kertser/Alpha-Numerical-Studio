# P1 performance and capability matrix

**Decision.** Keep C++ VTK in Wasm. Prioritize WebGL2 on qualified hosts, with WebGPU behind a separate per-feature gate. No browser or shell is qualified by this experiment. Preserve native inspection as the supported path during migration. A real field, a correct pick and a usable frame budget are three independent tests.

### Owner review qualification boundary

This matrix covers rendering experiments. The [workflow register](PARITY.md) covers the complete engineering environment. A graphics pass also requires the [actual desktop comparison](evidence/plot-comparison.json). Its midplane agreed on the measured quantities. The quadratic isosurface differed by 144 cells and 62.7 µm at one bound. With desktop tessellation the native control matched the desktop counts, bounds and extrema. Wasm was tested on the direct path only. L6 stays open pending that preprocessing on the target path, pointwise samples and a known curved solution.

For V1, S1 and L5–L8, time pointer-to-visible-camera response, hit-to-highlight and slider-to-preview separately from computation through the final exact frame. Measure p50/p95 at native and scaled resolutions, while resizing panels, with two linked views and during a background solve. Log dropped or stale results, memory per view, wrong targets and frame restoration. Proposed slider targets are feedback within 100 ms p95, accurate final values, zero stale adoption and one undo step per committed edit. No such interactive slider or multi-view timing was measured in P1.

## Measurement conditions

Linux Mint 22.3 x86-64, kernel 7.0.0-44, Xeon E5620 2.40 GHz, four online cores, about 23 GiB RAM, GeForce GT 730 (NV106, nouveau, Mesa 25.2.8). Single machine, ordinary running desktop, no performance isolation. [Environment and references](evidence/baseline.json). 1440 × 940 window with 850 × 676 backing store at DPR 1, no multisampling. [Scene 0](evidence/manifest.json) is a 50 mm conductor, 37,268 nodes, 20,889 quadratic tetrahedra, 40,104 display triangles. World coordinates in metres, point temperatures in kelvin. Other widths rise to 78,792 display triangles.

* [Browser trial](trial.mjs) uses sandboxed Chromium 161.0.8219.4 on X11, Playwright 1.66.1. Exact flags in JSON. Fresh profile then reload at the same URL. Navigation through ready and two animation frames is a proxy for a useful viewport. Single observations, including startup and cold disk/cache variability. Reload does not guarantee all assets were cached.
* [Shell probe](shell.py) polls the same page and records the first ready observation, including poll delay. [Python reference](native.py) uses VTK 9.7.2, same surface, camera, resolution and CPU picker. Native uses an unlit actor and Render plus WaitForCompletion in an offscreen X window. The web path also draws outlines, updates axes and waits for animation frames. Native is a reference, not a direct Qt performance comparison.
* Frame intervals cover 40 one-degree camera steps, halfway forward then back. Pick timings cover 30 repeated vtkCellPicker calls at the three projected contact centres, alternating in a fixed view. Nearest-rank percentiles. Highlight and presentation latency are excluded from pick time. CSS pointer events were also exercised separately. These are small samples on one view. GPU timers, compositor completion, VRAM and interaction latency under solve load were not instrumented.

| Trace and actual path | Cold / reload (s) | Frame p50 / p95 (ms) | Pick p50 / p95 (ms) | Outcome |
|---|---:|---:|---:|---|
| [Native NV106](evidence/physical.json) | — | 16.7 / 22.9 | 11.6 / 12.5 | Correct contacts |
| [Native llvmpipe](evidence/native.json) | — | 19.3 / 33.5 | 11.6 / 12.5 | Correct contacts |
| [Chromium default](evidence/default.json) | 17.04 to failure | — | — | Lost context. [Degraded view](evidence/default.png) |
| [Chromium requested GL hardware](evidence/hw.json) | 17.38 to failure | — | — | Shader diagnostic and WebGL context loss. Driver string empty after loss |
| [Chromium requested GPU hardware](evidence/hwgpu.json) | 5.21 to failure | — | — | No adapter. Six-row table accessible |
| [Chromium GL SwiftShader](evidence/gl.json) | 4.64 / 3.67 | 174.9 / 400.3 | 15.4 / 34.5 | [WebGL2 image](evidence/gl.png), 41 checks |
| [Chromium GPU SwiftShader](evidence/gpu.json) | 4.18 / 3.44 | 289.6 / 683.5 | 23.9 / 53.2 | [WebGPU image](evidence/gpu.png), 39 checks, fallback adapter |
| [Qt WebEngine NV106](evidence/qt.json) | 3.36 / — | 56.2 / 90.0 | 13.9 / 34.8 | [WebGL2 image](evidence/qt.png), hardware, timed picks and orbit only |
| [WebKitGTK 2.52.6](evidence/webkit.json) | 1.41 to failure | — | — | [Workspace only](evidence/webkit.png), WebAssembly.Suspending undefined |

**Against the proposed targets.** Local pick kernels beat 150 ms p95 on successful paths. The small web scene already misses the proposed 33 ms p95 frame budget for medium data. Neither browser reload reached two seconds. Failure rates for a fleet cannot be inferred. Do not rank the two hardware APIs from software runs or infer an underlying driver bug from context loss. Even one failed startup must lead to a usable manual path. Check runtime/driver combinations and a real draw before enabling controls.

## What took time

| Cold observation (ms) | Runtime loader | Fetch and digest one scene | Copy and build | Initial display call | First section | First contour |
|---|---:|---:|---:|---:|---:|---:|
| Python VTK | — | — | — | — | 22.3 | 9.0 |
| Chromium GL software | 1,466.2 | 39.2 | 87.7 | 375.7 | 160.2 | 62.2 |
| Chromium GPU software | 1,579.9 | 43.3 | 89.5 | 246.5 | 184.7 | 59.7 |
| Qt GL hardware | 2,111.5 | 39.8 | 111.1 | 258.9 | — | — |

Loader time includes compressed fetch and instantiation up to the binding's load promise. Display includes scene setup, camera and render submission. CPU and GPU work may overlap. Other startup work, including adapter discovery, is outside those numbers. Filters are first uses on a reloaded page. The WebGPU binding switched to async execution and warned of an extra copy for the canvas format. Measure preferred format, shader setup and upload separately before tuning draw calls.

### Memory and reuse

[View adapter](view.js) keeps two raw buffers keyed by digest and releases per-scene Wasm handles on replacement. It still copies arrays into VTK. Twenty switches between 50 and 60 mm had 19 cache hits. Median cached switch time was 278.0 ms GL and 446.8 ms GPU, of which median copy/build was 26.6 and 29.1 ms respectively. The warm cache eliminates fetch work but leaves rendering costs. Test mapper reuse, retaining topology across true field-only changes, worker-side filters and a cheaper orbit mode before generalizing this design.

| Software path | Empty | First scene | Swap 1 | Swap 10 | Swap 20 | Before disposal | After disposal | Page closed |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GL, MiB | 835 | 1,429 | 1,582 | 1,597 | 1,404 | 1,665 | 1,665 | 1,015 |
| GPU, MiB | 824 | 1,431 | 1,421 | 1,439 | 1,449 | 1,428 | 1,428 | 945 |

Sum of sampled Linux RSS for browser processes reported by CDP. It includes shared pages multiple times and excludes the lab server. No forced collection. Later points follow additional cases, navigation and review. GL also recreated the context. Wasm linear memory grew from 19.25 MiB GL or 16 MiB GPU to 23.125 MiB at the first swap and stayed there through swap 20. Session disposal and invalidation of the runtime module were observed. The UMD runtime did not expose the advertised disposed getter. The GPU process RSS grew about 27 MiB over the GPU swaps. Neither API immediately returned all process memory. A fresh DPR 2 page still picked contact 43. **No leak-free claim.** Measure repeated lifecycle slopes after idle/collection, browser-process proportional memory and driver allocations. Proposed gate for this case is no retained scene handles, no monotone post-idle growth and less than 10% drift from a warmed baseline over five batches of 20 swaps on each supported configuration.

## Transport, fidelity and failure

[Preparation](prepare.py) · [Binary layout and references](evidence/manifest.json) · [Network experiment](conditions.mjs) · [Raw link, CSP and corruption results](evidence/conditions.json)

| Same seven arrays | Typed bytes | Compact JSON bytes | Typed gzip 6 | JSON gzip 6 |
|---|---:|---:|---:|---:|
| 50 mm | 2,764,556 | 4,864,281 | 1,502,654 | 1,701,601 |
| Six cases summed | 25,123,648 | 44,642,523 | 14,116,657 | 15,965,919 |

Geometry and T are little-endian Float64. Connectivity, domain and face labels, patch lines and surface triangles are Int32. The browser builds VTK offsets. The 23,496-byte compact manifest includes a small colour table, solver metadata, model/mesh/result hashes, native references and all six summary rows. The checked-in copy is pretty-printed. Binary wins by about 44% raw but only 12% compressed across these samples. No JSON parsing speed claim. The server sends uncompressed scene bytes and preloads all six into RAM. This is acceptable only for the bounded fixture. Split schemas by reuse, compress large chunks and keep sparse reads possible. Transfer a visible surface first for inspection and request volume data on demand for filters.

| Chromium network emulation, GL software | First (s) | Ordinary reload (s) | Runtime already in Cache API (s) |
|---|---:|---:|---:|
| 20 Mbps, latency setting 100 ms | 11.16 | 10.52 | 4.72 |
| 100 Mbps, latency setting 40 ms | 5.60 | 5.61 | 3.78 |

Each is one localhost CDP throttling observation. Resource timing showed the loader JS cached but the archive transferred again on ordinary reload. The experiment explicitly primed a disposable browser cache and intercepted only the runtime request on the third navigation. Priming cost is excluded. The application does not install a cache or a service worker. A signed, version-matched offline runtime is worthwhile. It alone cannot meet startup targets. Measure lazy initialization, a smaller module build and progressive results before adding remote rendering.

### Numerical checks

* Face 7 and 14 map to ground and 43 to the 20 mV terminal. The tutorial locates contacts independently from geometry. Ordering comes from Studio's Solution after native mapping. Project the geometry centres, pick on actual triangles and map each cell via its parent label. Three pointer checks and 30 CPU picks per successful browser path matched, plus 43 at DPR 2. This does not test shared edges, all camera poses or curved inverse maps. Selection in the lab is read-only.
* At y = −0.025 m the section has 3,308 points and 5,787 cells, T from 322.435309 to 330.449422 K. At 326.440247 K the contour has 717 points and 1,336 cells. Both Wasm paths matched native counts, six bounds and both temperature extrema to absolute differences below 1e−9 in m and K on the first case. Same VTK algorithm family, different builds. Neither pointwise interpolation nor physical accuracy follows from this comparison.
* A coarse face using only corner nodes would reduce 40,104 triangles to 10,026. [Mid-edge comparison](evidence/physical.json) found maximum positional displacement 0.1750 mm, p95 temperature difference 0.0181 K and maximum 0.9352 K against retained nodal values. Keep four triangles per quadratic face and their labels for this display. Even this approximation cannot replace exact support. Float32 rounding of T alone was at most 0.00001526 K here. No authorization to downcast evaluation, large-offset coordinates or small differences.
* The legend uses a full-range cube-root transform with Viridis, 256 palette colours and 16,384 scalar bins to reduce low-end banding. Colour interpolation, antialiasing and active selection affect pixels. Never recover a numerical reading from colour. The single-colour contour needs a spatial reference or outline before use for shape judgment.
* Wrong units, wrong association and a declared scene above 32 MiB were refused. Flipping a byte prevented adoption and left the old run and six report rows available. The current UI groups loader failures under graphics unavailable. Separate integrity, memory and renderer remedies in production. The guard is per buffer. Set a device-specific total budget for raw, expanded, CPU, GPU and temporary copies before streaming real data. If an exact representation cannot fit, label any reduced view and disable unmapped picks, or offer a native subset. A preview must never feed evidence as a full-resolution computation.

## Feature coverage and remaining qualification

The two software columns refer to the pinned standalone builds. “Shown” means observed in this lab only. [VTK WebGPU documentation](https://docs.vtk.org/en/latest/modules/vtk-modules/Rendering/WebGPU/README.html) is a starting point for tests, never a qualification record.

| Area | WebGL2 | WebGPU | Must still be demonstrated per hardware and host |
|---|---|---|---|
| Geometry | Shaded mesh-derived exterior, patch edges, axis, highlight | Same modes exercised | True CAD tessellation, topology labels, hidden candidate cycling, named sets, opacity, mixed components, 1D/2D/axisymmetry |
| Mesh | tet10 volume in memory, tri6 subdivision and edges | Same | Other element families, quality, domain styling, moving frames, controlled LOD |
| Results | T point scalar, section, isosurface, one legend | Same, extra copy warning | Cell fields, clip, vectors, streamlines, displacement, glyphs, revolution, multiple legends. Volume rendering needs separately checked resampling, masks, transfer functions and memory limits. No volume ray cast tested |
| Optics and particles | Untried | Untried | Rays, wavelength, time, trajectories, fluence, dose, spectra, uncertainty, zero/negative and log policy. Preserve current native paths |
| Semantics | Exact contact IDs tested, derived picks blocked | Same | Side, step, frame, undeformed coordinates, native probes and mapping on clipped/deformed surfaces |
| Export | Page captures, SVG plot, table, JSON draft | Same draft checks | Camera serialization, image capture, vector and document round-trip, typography, colour and clipping, frozen source manifest |
| Resilience | 20 swaps, resize, DPR 2, forced context loss, table access and explicit rebuild | 20 swaps, resize, DPR 2, device destruction on teardown | Unexpected GPU device loss and fallback, restoration of camera, repeated close/open and multiple tabs, low VRAM, reconnect, session revocation |

Next test integrated and discrete GPUs on supported Windows and Linux versions. Record adapter limits, shader failures and disjoint timer availability. Grow from this small fixture to 100k and 1M cells, 1M triangles and 1/100/1,000 actors, then transient series, trajectories and spectra. Test refusal before attempting 5M triangles or 10M cells. Require a documented device budget, truthful feature status, all known IDs correct, numerical reference checks, useful warm scene within two seconds and interaction budgets above before promotion. These sizes are stress proposals, not advertised capacity.

## Host and distribution decision

| Candidate | Evidence | Implication |
|---|---|---|
| Ordinary browser and loopback | Real Chromium on Linux, failures with default settings and requested hardware, successful software trials. No fresh Windows measurement | First development target for API, offline assets and diagnostics. No embedded engine to update, but browser/version drift, startup coordination, download and file handling remain. No requirement for a remote account |
| Qt WebEngine | PySide6 6.12.1, Chromium 140.0.7339.264, ephemeral profile, WebGL2 on NV106. No adapter for WebGPU. Identical web assets | Keep as a serious Linux candidate and measure on Windows. [Qt deployment](https://doc.qt.io/qt-6/qtwebengine-deploying.html) requires shipping helpers, resources and locales. R0 excludes it. Test sandbox, dependency size, DLL/GL interactions and rollback before choosing |
| System webviews / Tauri | Direct WebKitGTK 4.1 API probe on Linux only, software GL environment. This runtime attempts WebAssembly.Suspending before any successful 3D load | [Tauri uses different engines by OS](https://v2.tauri.app/reference/webview-versions/). Test a non-JSPI build separately and WebView2 provisioning offline. No Tauri binary or Windows result here. A smaller host does not offset an unusable required operation |
| Electron | Design comparison only. Chromium launch tests are not Electron tests | Reserve for a controlled-engine bakeoff if Qt or system webviews fail. Measure signed installer, patches, RSS, offline startup and GPU behavior. Enforce [sandboxing, isolation and minimal IPC](https://www.electronjs.org/docs/latest/tutorial/security). A pinned browser also needs security updates |

Do not compare installer sizes from unpacked browser caches. No installer delta was measured. Qualify launcher ownership, workspace file grants, download handling, cancellation after close, app/asset compatibility, solver manager leases, TUF stage/activation, recovery, uninstall and rollback on both platforms. Keep one asset build and no physics in the host.

### Runtime provenance and security blocker

* [Kitware bindings](https://github.com/Kitware/vtk-wasm) 3.0.6, UMD 31,057 bytes, npm package declares Apache-2.0. [Distribution snapshot](https://github.com/Kitware/vtk-wasm/tree/90f34fdcd7edc4802a94403fb7c9bb82e2774dd8) wasm32 tarball 13,699,511 bytes, Wasm 89,220,365 bytes and loader 267,326 bytes. Embedded strings identify 9.7.20261220 and 9.7.2-3661-g43196fb14d. [serve.py](serve.py) pins both input digests. Full upstream build flags, transitive notices, distribution compatibility, SBOM and repeatable builds remain open. No third-party binaries shipped.
* The public-data server allows fixed GETs at a random loopback route, rejects wrong Host, cross-origin and cross-site requests, and has no command or file API. Browser tests rejected bare and foreign origins and POST. No external page requests were seen on the primary trial pages. That does not establish process-wide network isolation. The private path is not authentication. Use only the public fixture.
* [Strict CSP test](evidence/conditions.json) allowed Wasm compilation but blocked arbitrary JS evaluation. The binding failed to construct vtkStandaloneSession. Inspection of the distributed loader found dynamic JavaScript generation in its Embind path. The working lab permits unsafe-eval and blob scripts. **Do not ship this exception.** Build a pinned variant without dynamic execution, investigate [Emscripten's DYNAMIC_EXECUTION option](https://emscripten.org/docs/tools_reference/settings_reference.html#dynamic-execution), test CSP without eval and constrain the module source. Treat failure as an adoption blocker. Verify cache integrity, worker isolation and access controls before loading private models. See [security ADR](DECISIONS.md#09--trust-boundaries).
