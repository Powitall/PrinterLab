# Contributing to PrinterLab

This is an experimental, local-first printer diagnostics project. Start in demo mode and keep all development and CI tests offline. Read `AGENTS.md` for the module ownership and agent workflow; consult `ROADMAP.md` for suggested work.

1. Describe the proposed behavior and its acceptance criteria.
2. Keep changes small and isolated. Do not add hardware control to release 0.1.
3. Run `python -m unittest discover -s tests -v` and try demo mode.
4. Explain what you changed, what you tested, and any unverified assumptions.
5. For bug reports, include the app version, OS, printer model/firmware, expected vs. actual behavior, and sanitized reproduction steps.

Do not publish printer credentials, private IP addresses, SSH host keys, personal filenames or raw telemetry. Do not use a real printer in automated tests.

A distribution license is pending the owner's decision. Check the repository license before copying, redistributing, or contributing code.
