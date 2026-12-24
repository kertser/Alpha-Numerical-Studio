# P3A final owner UX review

[Owner acceptance and outstanding gates](ACCEPTANCE.md) · [PR 19](https://github.com/kertser/Alpha-Numerical-Studio/pull/19) and its [hosted checks](https://github.com/kertser/Alpha-Numerical-Studio/pull/19/checks). This increment preserves the single client, accepted P2 commands, scientific protocol, full durability and project ownership. No release or production change.

[Local setup and menu entry](README.md#open-the-prepared-project) · [Windows shortcut and SSH operation](REMOTE.md#one-click-windows-startup) · [Parity register](PARITY.md)

## Review in the workbench

1. Use the **Move 3D View** menu to float. Drag the title text, grip or empty title area. Double-click the title, use the return icon or select **Return to previous dock**. With a title focused, Alt + arrows move the window. Use F6 to cycle panels. The original split slot stays in the layout, including tab order. Floats saved with the earlier build lack this information and still support explicit docking.
2. In **Panels**, use **Undo layout** (Ctrl+Alt+Z), **Redo layout** (Ctrl+Alt+Y) and **Reset** independently of model Undo. Reset affects the current arrangement and can itself be undone. History groups one drag per entry and keeps 30 entries in memory. Named layouts and the current arrangement persist across launches. A reload starts new layout history. Narrow windows retain the compact tab strip.
3. Open a solve in **Studies**. Check the session footer and revision labels. Select **Maximum** or **Volume mean** and expand **Raw evaluation**. Under **Panels → Scientific display** choose 3–12 significant digits, auto, scientific or engineering notation, and K, °C or °F. Find the controls with Ctrl+K and “precision”.
4. Inspect the [floating view with an incomplete voltage and boundary 43 selected](evidence/final/floating.png), [evaluation](evidence/final/evaluation.png), [display settings](evidence/final/precision.png) and [remote historical field](evidence/final/remote.png). All are screenshots from Linux test projects.

![SSH session with result r1 and current model r2](evidence/final/remote.png)

## Presentation and identity

[Presentation functions](../../web/src/numbers.ts) accept raw values plus a display preference. The default is up to six significant digits, omitting trailing zeros. Auto switches to powers of ten below 0.001 in magnitude or from one million. Engineering uses multiples of three. Absolute temperature scales come from the native unit registry via authenticated owner preferences. Conversion precedes formatting. Raw K, color mapping, plot coordinates, evaluation arithmetic, edits, CSV and sealed evidence stay independent of display precision. A revision preview falls back to raw numbers if a change would disappear when formatted. The reusable policy is available to future plot, document and assistant surfaces. This increment implements no authoring or agent runtime.

**330.44978353725674 K displays as 330.45 K.** This does not establish an uncertainty bound. Numerical verification, physical validation and reported uncertainty stay separate. [Browser checks](evidence/final/display.json) confirmed a live Celsius/engineering change, unchanged raw evaluation and preference recovery.

![Three alpha studies on two backgrounds](evidence/final/symbols.png)

A retains the open loop, folded sweep and yellow-to-violet field of the [owner source](../../web/public/identity/alpha-numerical-studio.jpeg). B has a softer terminal and C a split ink stroke. A kept the loop legible at 16 px with a consistent dark ground. The [shared vector](../../web/public/identity/studio.svg) supplies the header, favicon and Linux icon. Run **node web/icon.mjs** on a provisioned graphical Linux client to regenerate seven Windows ICO sizes from 16 to 256 px.

## Rendering and transport

The [owner's physical Windows session](evidence/final/owner-quadro.json) qualifies one observed Quadro RTX 5000, ANGLE / Direct3D 11, WebGL2 configuration with the T5500 server before these changes. The owner approved smoothness and visual quality. Browser startup was 6304.6 ms, worker p50/p95 4.4/11.2 ms, automated action p50/p95 62.1/77.7 ms, pixel check passed, zero context losses. This gives no large-model, GTX 1660 Ti, other-driver or general GPU guarantee.

**Windows SwiftShader remains unverified.** The owner observed a Wasm fetch failure. There is no Windows network trace establishing its cause. The pinned Wasm is 89,220,365 bytes. The old host applied a three-second socket deadline to its entire write. In a [slow-reader regression](test_host.py), pausing for 3.5 seconds truncated an 8 MiB response at 2,621,440 bytes on Linux before the fix. The test now reads and decompresses the full response. Only this fixed public asset gets a 45-second write budget. Gzip-capable Chromium receives 16,874,576 bytes. Original request deadlines, no-store, integrity checks, sandbox, strict CSP and origin checks remain. The renderer timeout allows the existing streaming attempt and one buffer fallback. [Interrupted first fetch](evidence/final/retry.json) recovered. [Two failed fetches](evidence/final/failure.json) left manual preview usable.

Two consecutive Linux SSH app launches on the same disposable project used explicit SwiftShader and a fresh browser profile. [First](evidence/final/linux-ssh-1.json) and [second](evidence/final/linux-ssh-2.json) recorded HTTP 200, gzip completion, passing pixel check, zero losses and 40 actions each. These were concurrent with qualification work on a software renderer. Use them for startup recovery only. For Windows repeat [the paired benchmarks](REMOTE.md#connection-and-benchmark-details) and inspect transfers separately from graphics initialization. The owner confirmed physical Windows desktop startup after selecting PowerShell 7.6. The software-rendering retest remains open. The Windows CI step checks shortcut generation, executable selection, arguments, user configuration, icon and repair without changing settings.

A separate fast-close investigation found that after native CAD initialization the process no longer ignored SIGPIPE. An abandoned HTTP response could terminate the owner. A subprocess test with the default signal disposition reproduced exit by signal 13. The Linux host uses MSG_NOSIGNAL on each HTTP send, including API responses. A browser closing mid-write now affects the connection only. This is separate from the Windows download investigation.

## Engineering evidence

- [Manual browser path](evidence/final/workflow.json) covered the 47-node tutorial, validation, durable revision and compensating undo, inspection mesh, Elmer cancellation, a second solve with layout change and reload, evaluation, model copy and process reopen. One mesh and two solve attempts were recorded. One commit round trip took about 1.17 s under load. The deferred P2 latency gate stays open.
- [Replay](evidence/final/replay.json) compared sealed evidence and native bytes. It retained 10,026 quadratic triangles, 40,104 display triangles, midside nodes and 43 boundary IDs and rejected stale topology and mismatched artifacts. The 50 mm run converged and passed protocol 1. Maximum difference across the four statistics from the P2 reference was below 4e-11 K. This comparison adds no tolerance. Physical validation is unknown and uncertainty is unquantified.
- [Graphics recovery](evidence/final/graphics.json) exercised one worker through 20 scene swaps, real context loss with numerical access, camera restoration and narrow-window edits. This run overlapped other tests.
- [Layout](evidence/final/layout.json) verified title drag, undo grouping, double-click and keyboard return, toolbar width, live canvas and worker identity, pose and draft. [DPR 2 selection](evidence/final/select2.json) verified CAD, mesh, temperature and perspective selection through view changes without model mutation.
- [Real OpenSSH loopback](evidence/final/historical.json) forced tunnel loss while solving, recovered one matching completed attempt and verified the SSH indicator and historical result labels after a later revision. No automatic job submission or cancellation. Launcher exit may lose provisional edits. Server logout policies still need site-specific checks.
- Local checks passed 12 Node tests, TypeScript and Vite, nine host/shortcut/CI-wiring checks and 86 selected P2, migration, units, provenance, GUI and busbar tests. Schema, P1 parity and capability ledger checks passed. These selected reruns do not replace full migration qualification. The build retains the earlier Lucide directive warnings.

### Reproduction

Use the [provisioned checkout](README.md) and activate its virtual environment. Use a fresh private directory. The SSH test requires the verified alias and real server paths from [the remote instructions](REMOTE.md). The display and selection tests change presentation settings in the disposable project.

~~~bash
export PYTHONPATH="$PWD" ALPHA_NUMERICAL_OFFLINE=1 QT_QPA_PLATFORM=offscreen OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
npm --prefix web test
npm --prefix web run build
python -m pytest -q experiments/p3a tests/test_ci_wiring.py
python -m pytest -q experiments/p2 tests/test_alpha_migration.py tests/test_quantity_units.py tests/test_units_dims.py tests/test_selection_provenance.py tests/test_gui_m2.py tests/qualification/test_busbar.py
python -m experiments.p2.schema --check
python experiments/p1/parity.py
python tools/capability_ledger.py --check
work=$(mktemp -d "$PWD/.cache/review-XXXXXXXX")
for profile in workflow layout retry failure; do
  node web/qualify.mjs "$work/$profile" "$work/evidence" "$profile" || exit 1
done
python -m experiments.p3a.check_run "$work/workflow" "$work/evidence/workflow.json"
node web/qualify.mjs "$work/workflow" "$work/evidence" display
node web/qualify.mjs "$work/workflow" "$work/evidence" select2
~~~
