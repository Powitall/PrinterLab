# Security and safe use

PrinterLab 0.1 is a read-only local telemetry prototype. It is not an emergency stop, thermal protection, safety controller or substitute for supervising a printer.

- Bind the dashboard only to loopback; never expose it or the printer's SSH/API ports directly to the internet.
- Use only a printer you own or are authorized to access, with an already established and verified SSH host key.
- Passwords are entered in the local terminal and retained only in process memory if needed.
- Treat collected telemetry and local print history as private.
- A printer's reported coordinates are not independent physical measurements.

If you discover a suspected vulnerability, avoid publishing credentials or exploit details. Contact the repository owner privately if a private contact or GitHub private vulnerability reporting is enabled. Use a minimal, offline reproduction where possible.
