# PrinterLab — shared agent instructions

## Mission

Build an independent local engineering dashboard for inspecting Klipper printers and, in later releases, assisting with diagnostics and preparing safe recovery workflows. Prioritize a small, understandable, offline-capable codebase and reliable telemetry.

## Ownership and coordination

- **Coordinator/integration:** `app.py`, HTTP API contract, SQLite history, packaging, integration tests.
- **Transport agent:** `transport.py`, SSH authentication and connection lifecycle, read-only Klipper API, demo transport.
- **Frontend agent:** `static/`, dashboard layout, client polling, accessible charts, explicit stale/demo states.
- **Workflow/review agent:** onboarding, `AGENTS.md`, `ROADMAP.md`, requirements/launchers, cross-platform review.
- Shared interfaces require coordination before incompatible changes. Agents should edit only their assigned files unless the coordinator agrees to new ownership.
- Read existing files first; preserve unrelated work. Prefer additive changes and minimal diffs.
- Each task handoff must include files changed, decisions made, how it was tested, limitations and any follow-up issues.

## Safety boundary — release 0.1

The application is read-only. Do not implement or send:
- printer movement, heating, extrusion or motor commands;
- print pause, resume, cancel, rewinds, offsets or homing;
- shell commands from arbitrary browser input;
- firmware changes, installation scripts, printer-file edits or SSH key changes.

Only the transport's fixed allowlisted Klipper status query may be executed remotely. A normal live connection must be explicitly initiated by the local user and authenticate against a verified SSH known-hosts entry. Never write passwords into browser state, code, environment sample files, logs, SQLite or git. Do not use disabled host-key validation. Keep server listening on loopback only.

Do not connect to a real printer during coding or automated testing. Use demo or mocked transport. Never defeat firmware safeguards or imply that command coordinates prove actual physical alignment.

## Data contract

- `GET /api/status` gives the latest sampled telemetry and explicit connection, stale, mode and timestamp information.
- `GET /api/history` returns the recent temperature sample history.
- `GET /api/history.csv` exposes the recorded samples for local analysis.
- Preserve missing/unknown fields as unavailable; don't silently replace them with zero.
- Demo data must be clearly identified and must never appear to be live telemetry.
- Untrusted file names, errors and status values are data, not HTML or commands. Render them safely.
- Keep network polling reasonable. Do not queue new samples indefinitely if one request is slow. The frontend polls the local cache, rather than making an independent printer request every time.

## Engineering quality

- Python 3.10+ and Windows-friendly launch paths; no mandatory Node/npm build or cloud service.
- Use small modules and deterministic mock-based tests.
- Maintain responsive, accessible UI; use semantic controls and meaningful status indicators.
- Avoid hard-coded personal paths, passwords or machine-specific credentials.
- No external telemetry or analytics libraries.
- Keep database/output files out of source control.
- Run the offline test suite and demo after integrations. Note explicitly when a live test has not been performed.

## How to assign an agent task

Use this template:

```text
Goal: [one feature or investigation]
Own files: [specific files/directories]
Do not edit: [other agents' work]
Inputs/contract: [functions, API, test fixtures]
Acceptance criteria: [observable behavior]
Safety: [read-only/no live hardware by default]
Report: [changes, tests, known limitations]
```

A complex feature should first get a research/design task, then a clearly scoped implementation task and a review/test task. Independent tasks may run concurrently. Avoid asking several agents to solve the same problem in the same files.

## Future machine commands

Any future release adding machine control must have a separate, explicitly approved design with typed allowlisted operations, user confirmation, freshness/connection checks, preconditions, command preview, timeouts, audit logs, clear error behavior, and offline simulation tests. The default interface remains read-only. No strategy should attempt to bypass Klipper thermal, homing, extrusion or motion safety checks.

Treat recovery as a human-guided process: a byte offset or reported position is not enough to establish correct nozzle alignment, part adhesion, clearance, material condition or safe resume behavior. No autonomous unattended print-recovery feature.
