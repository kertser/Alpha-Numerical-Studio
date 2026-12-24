# Phase 3 · P3A owner acceptance

The owner accepts the unified engineering workbench subject to the focused PowerShell correction, updated records and all eight hosted checks passing on the final candidate. Acceptance takes effect when those conditions are met. [PR #19](https://github.com/kertser/Alpha-Numerical-Studio/pull/19) records the qualified commit and CI result. The annotated checkpoint **alpha-numerical-phase-3-p3a** identifies the accepted merge after tree comparison. This decision grants no release, deployment, production channel change or P3B authorization.

## Physical owner verification

The owner tested a physical Windows workstation connected over SSH to the Linux T5500. The owner approved the visual design and organization, configurable docking and floating, Model Builder, contextual properties, multiple-entity selection, scientific numeric presentation, smooth hardware rendering, remote operation and one-click startup.

The old desktop shortcut selected Windows PowerShell 5.1, where the workstation's policy disabled scripts. The owner changed the target to the installed PowerShell 7.6 pwsh.exe and confirmed successful, smooth desktop startup. [The installer](../../Install-StudioRemote.ps1) now prefers PowerShell 7. [Repair instructions](REMOTE.md#repair-an-existing-shortcut) preserve existing connection settings. Neither execution policy nor SSH authentication changes. The owner tested the corrected target manually. The hosted Windows regressions exercise installation and repair of the generated shortcut.

## Evidence boundaries

| Question | Evidence and scope |
|---|---|
| Usability | Owner approval on the physical workstation covers the workflows above |
| Measured performance | [Original owner benchmark](evidence/final/owner-quadro.json) recorded browser startup 6304.6 ms, worker frames p50/p95 4.4/11.2 ms and automated actions p50/p95 62.1/77.7 ms. These are the earlier measurements, with no new timing inferred from the final review |
| Hardware and driver | NVIDIA Quadro RTX 5000 with WebGL2 via ANGLE / Direct3D 11, passing pixel check and zero losses in the measured session. Coverage is limited to that observed configuration |
| Visualization fidelity | [Native replay](evidence/final/replay.json) checked identity, 43 boundaries and retained quadratic midside nodes. The display subdivision remains an approximation. [Selection checks](evidence/final/select2.json) cover the tested tutorial views |
| Numerical verification | [Execution record](evidence/final/workflow.json) shows a completed, converged 50 mm case passing unchanged P2 protocol 1. P3A preserves the accepted [P2 baseline](../p2/ACCEPTANCE.md) at ee38583edea5c1ccf0de46f20d9732e0a088e62f, full durability and scientific tolerances |
| Physical validation | Unknown. No experimental validation or quantified uncertainty follows from display precision, smoothness or numerical agreement |

## Gates carried forward

- Windows software rendering still requires a retest after the Wasm fetch failure. The [Linux transfer investigation](FINAL.md#rendering-and-transport) does not establish the Windows cause.
- Sustained interaction, larger models, long-session memory and GPU disposal, other GPUs and drivers, and the deferred P2 durable commit-latency target remain open.
- [Complete desktop and scientific workflow parity](PARITY.md), general platform support, packaging, deployment and cutover qualification remain open.
- [Multi-monitor operation](MULTI_WINDOW.md) is mandatory. The dedicated increment belongs before or within P3C under a separately approved dependency and implementation plan. P3A includes no detached-window implementation.

[Engineering evidence and screenshots](FINAL.md) · [Architecture](DECISIONS.md) · [Local startup](README.md#open-the-prepared-project) · [Remote startup](REMOTE.md)
