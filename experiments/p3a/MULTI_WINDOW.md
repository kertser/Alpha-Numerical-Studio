# Multi-monitor implementation plan

[Decision 8](DECISIONS.md#8-mandatory-multi-window-workspace) is a final product requirement. This plan extends the accepted [P1 workspace direction](../p1/DECISIONS.md) and the [P3A parity register](PARITY.md). P3A closes with docking and in-window floating only. No detached window or multi-monitor implementation is authorized here.

| Stage | Dependencies and scope | Exit evidence |
|---|---|---|
| P3A checkpoint | Preserve the single client, authoritative P2 service, stable panel identity, return slots and independent layout history | Existing single-window tests and physical owner review |
| Design review before implementation | Obtain owner approval of dependencies and implementation plan. Evaluate browser and thin-host mechanisms for authenticated creation, user activation, focus and placement permissions, fallback, licensing, accessibility and graphics cost | Select a mechanism after demonstrating that it can satisfy the trust boundary, fault recovery and resource budget. Keep the choice open at P3A |
| Dedicated increment before or within P3C | Require panel instance IDs, secure window admission, revision-aware event and receipt handling, draft retention, renderer lifecycle and versioned layout migration. Implement all three states and named multi-monitor arrangements | Qualify the matrix below on real mixed-scale monitors, locally and over SSH. Record any host limitations and keep the capability open until demonstrated |
| Consumer qualification | As P3C views, plots and tables, optional collaboration and P5 document editing become available, use the same window and provenance contracts | Exercise each actual surface on another monitor. A placeholder cannot satisfy the corresponding workflow gate |

## Required acceptance matrix

1. Keep Model Builder and Properties on one display. Move a full-size viewport to another. Cycle dock, float, detach and return by pointer and keyboard. Verify previous positions, layout undo/redo, selection, focused draft and a continuing solve. Repeat with AI unavailable.
2. Compare independent viewports showing different fields, revisions and simulation results. Link and unlink compatible selections and cameras explicitly. Verify each view's pinned provenance, displayed units, current versus historical labels and stale-topology rejection. Show independent scientific tables and plots alongside them.
3. Save and reopen named arrangements. Disconnect a monitor during an edit, change its origin, resolution and scaling, then reconnect. Confirm reachable controls, accurate picking, stable presentation, recovery of all edits and no job duplication. Test denied window or placement permissions and corrupted layouts.
4. Exercise context recreation, device loss, repeated detach and close, and a long session under representative GPU and model loads. Verify restored scenes, cameras and selections, unchanged numerical evidence and bounded resource use. Measure performance separately from fidelity.
5. Reject foreign, expired, revoked and replayed window grants. Interrupt SSH during a pending operation, reconnect through the authorized owner and reconcile receipts. Verify one project owner and no duplicate command, unauthorized computation or disclosure.
6. Edit an independent research report alongside the simulation with evidence-linked figures. Move optional assistant and agent work to another monitor. Verify separate document history, explicit context sharing, intact drafts and full manual operation after hiding collaboration.
