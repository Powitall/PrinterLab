# PrinterLab — engineering roadmap

The motivating problem: an already-running PETG print stopped extruding after a filament tangle. Recovering the part required inspecting the original G-code, checking live temperature and homing status, finding an exact layer/byte position, and physically measuring offsets. The purpose of PrinterLab is to make the *diagnostic and planning work* easier without pretending the application can safely infer all physical conditions.

## Release 0.1 — local read-only foundation

- [ ] Demo dashboard runs without a printer or network service.
- [ ] Existing secure SSH access can retrieve the expected Klipper telemetry.
- [ ] Show mode, connection, sampling age, and stale/disconnected states.
- [ ] Show nozzle, bed, coordinates, offsets, extrusion availability, homing status, and file progress when present.
- [ ] Keep local temperature history and offer CSV export.
- [ ] Clearly display missing or synthetic data; never invent live values.
- [ ] Verify offline tests and launch path.
- [ ] User validates live mode on their idle printer separately.

The coordinating agent may check items verified by the integrated test run. A real live connection cannot be validated by offline tests.

## Release 0.2 — telemetry and analysis

Candidate work:

1. Collect and visualize longer temperature/target histories with clear units and retention limits.
2. Surface printer logs and errors through an explicitly read-only, scoped transport.
3. Add a G-code analyzer for a local file the user chooses.
4. Parse extrusion mode, layer markers, byte offsets and checksums from known file formats; handle malformed or unsupported files explicitly.
5. Show a recovery worksheet that asks a human to confirm layer height, actual surface, alignment and clearance.
6. Add a comparison view for printer-reported physical/logical coordinates and intended path coordinates.
7. Display data provenance (live API field, derived value, or user measurement).

## Release 0.3 — recovery workshop (design and simulation first)

Do not add live commands until a separate reviewed safety design is approved.

Design workflow:
- Upload the original file locally; calculate its checksum.
- Select last good layer and verify assumptions against the physical part.
- Prepare an explicit, inspectable recovery procedure, without executing it.
- Identify requires-human-check items: model adhesion, nozzle clearance, actual alignment, residual filament, homed status, extrusion temperature, active file match and other printer-specific conditions.
- Simulate each stage with a fake printer transport and ensure stale/missing state disables action.
- Review recovery procedure with the user rather than automatically changing printer state.

Future controlled execution must be separated from planning, gated by human confirmation, constrained to allowlisted commands and backed by test cases covering abort, stale status and unexpected errors. A live recovery cannot be guaranteed to succeed safely merely because telemetry or G-code checks pass.

## Release 0.4 — manufacturing metrics

- Per-job history and duration statistics.
- Filament/material cost and energy estimates with clearly stated inputs and assumptions.
- Exportable records and diagnostics.
- Configurable retention and cleanup.
- Support more Klipper printers after validating their transport and capability differences.

## Release 0.5 — research track: failure detection

- Collect and label examples from consenting printer owners.
- Analyze camera frames on the local computer.
- Detect candidate adhesion, spaghetti, extrusion and shift issues; quantify false positives and false negatives.
- Display alerts rather than automatically commanding the printer.
- Test on offline recordings first.

## Agent execution boards

Use independent work packages:

| Work package | Owner | Deliverable | Definition of done |
|---|---|---|---|
| API/data contract | Coordinator | Stable schema & storage | Offline integration checks pass |
| Read-only transport | Backend | SSH/JSON client | Host-key verified, timeout handling tested |
| Dashboard | Frontend | Browser UI | Demo, missing data, stale source tested |
| Docs/setup | Workflow | Windows onboarding | Commands and launch paths reviewed |
| QA | Independent reviewer | Report regression risks | Tests run and failures reported |

For a research task, split exploration from implementation. Suggested sequence: (1) investigate relevant API docs and constraints; (2) agree on a short design and acceptance tests; (3) assign implementation; (4) independent review; (5) coordinator integrates; (6) human validates real-hardware behavior.

Each milestone can be started as a separate task with the files, interfaces, acceptance tests and safety limits documented in `AGENTS.md`. This helps avoid repeatedly sending the entire project context to agents, wasting AI usage, or accidentally changing unrelated code.
