# PrinterLab

**A local-first engineering dashboard for Klipper 3D printers, built with Python, SSH, SQLite, and an AI-assisted multi-agent workflow.**

PrinterLab is an experimental tool for makers, students, robotics enthusiasts and anyone who wants to learn what their 3D printer is doing beneath the manufacturer's interface. It began with a real problem: a filament tangle caused a long PETG print to continue without extrusion. Diagnosing the issue required inspecting G-code, checking live temperatures and coordinates, and carefully reasoning about a possible recovery. The project is intended to make that diagnostic work easier and more accessible.

The creator's goal is to learn software engineering, physical AI, machine telemetry, and human-supervised automation through a practical hardware project. PrinterLab 0.1 is the foundation, not an automatic print-recovery system.

## What you can get from it

- View nozzle and bed temperatures, target values, extrusion readiness, speed and flow.
- Inspect machine and logical G-code coordinates, temporary offsets, homing status, file progress and printer-reported layers.
- Record temperature history locally in SQLite, plot it, and export CSV for your own experiments.
- Explore raw Klipper JSON telemetry and use the read-only transport as a starting point for your own engineering experiments.
- Try a simulated printer without connecting any hardware.
- Learn how an AI-assisted project can be divided into independently testable modules with a shared agent contract.

**Project status:** experimental v0.1. The offline Python suite passes 12 tests; JavaScript syntax and a simulated DOM/API check passed. The integrated browser visual rendering and live connection of this version were not validated in the development environment. The target platform is an SSH-enabled Creality K1C; compatibility with other Klipper hosts is not guaranteed.

## AI development attribution

This README was authored with ChatGPT at the project creator's request. The initial codebase was built with ChatGPT coordinating specialized development agents for SSH/Klipper transport, the dashboard, and documentation/testing. The project creator initiated the idea and directed its purpose based on hands-on experience with a 3D printer. AI assistance is disclosed transparently; the code still requires human review, testing and judgment, particularly where physical hardware is involved. No AI service, API key, or AI subscription is needed to run PrinterLab.

**Version 0.1 is intentionally read-only.** It does not send movement, extrusion, heater, restart, pause, recovery or offset commands, and it does not install firmware or packages on the printer.

## Quick start on Windows

1. Download and extract this project into a normal folder, for example `Documents\PrinterLab`.
2. Make sure Python 3.10 or later is installed. On Windows, `py -3 --version` or `python --version` should report a version.
3. Double-click `launch_demo.bat`. Open **http://127.0.0.1:8765** in your browser if it does not open automatically.
4. Explore the dashboard. Demo mode is synthetic and is not your real printer.
5. Press Ctrl+C in the terminal to stop the server. Your printer is unaffected.

The demo requires only Python's standard library. Live mode requires Paramiko.

### Optional: create an isolated Python environment

In Command Prompt, inside the extracted folder:

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `py` is unavailable, replace the first command with:

```bat
python -m venv .venv
```

Installing these dependencies modifies your **computer only**, not the printer. The two launch scripts prefer the project's virtual environment when it exists. If you choose not to use a virtual environment, you can install the dependencies using `py -3 -m pip install -r requirements.txt`.

### Connect to the printer

Wait until any active print has finished and the printer is stable before making a first live connection. You can experiment freely with demo mode in the meantime.

On the same Wi-Fi or Ethernet network as the printer:

1. Verify the printer's IP address on its own screen. Use your own printer’s address; the examples use the placeholder `PRINTER_IP`.
2. Connect once with your normal Windows SSH client and verify its host fingerprint using a trusted source; only accept the host key if you have verified it. This establishes the SSH known-hosts entry.

   ```bat
   ssh root@PRINTER_IP
   ```

   If root access is already enabled, exit the SSH session without modifying anything. Do **not** enable root access, change firmware, or turn off SSH host-key validation for this project.
3. Install the local dependencies as described above if needed.
4. Double-click `launch_live.bat`. Enter your own printer IP at the prompt.
5. The program prompts for the printer SSH password in the terminal. Password characters are hidden while typing. The password is not written to a settings file, logs, database, or browser.
6. Visit **http://127.0.0.1:8765**. Keep the terminal open while using the dashboard.

Alternatively, launch it directly:

```bat
.venv\Scripts\python.exe app.py --live --host PRINTER_IP
```

Or use `py -3 app.py --live --host PRINTER_IP` when you installed the dependencies in that Python environment.

With an SSH key that is **already authorized by the printer**, you may use:

```bat
.venv\Scripts\python.exe app.py --live --host PRINTER_IP --key-auth
```

Do not add or replace SSH keys on the printer until you deliberately choose to do so and the printer is idle. Password mode does not require making that change.

## How it works

```text
Your browser          Your Windows computer                 Printer
127.0.0.1:8765       Python local server                   Creality K1C
      |                         |                                 |
      +--- dashboard JSON ---->+--- existing SSH connection ---->+
                                |                     fixed, read-only
                                |                     Klipper API query
                                |
                                +--- local SQLite history
```

The Python server stays on your computer. It opens an authenticated SSH connection only in live mode, requests selected Klipper telemetry, and serves the dashboard locally. This uses the native Klipper status interface; no separate Moonraker/Fluidd installation is required for this first version.

The printer's normal print job remains independent of the dashboard. Closing PrinterLab stops telemetry collection only.

## Privacy and safety

- The web interface binds to loopback (`127.0.0.1`), not your LAN or the public internet.
- Never port-forward the dashboard, SSH, or printer APIs to the internet.
- Only use the live mode against a printer that you own or are authorized to access.
- SSH host-key verification is required. If the key changes unexpectedly, stop and investigate it rather than bypassing the check.
- Credentials are entered at the terminal and kept in process memory if needed for connection; they are not saved.
- The `data/` folder stores seven days of temperature telemetry by default, using separate `demo.sqlite3` and `live.sqlite3` databases. Do not share local data by accident.
- The dashboard is not an emergency stop, thermal protection, safety controller or substitute for supervising the printer.
- Demo values, coordinates and charts are simulations. Read-only telemetry can be incomplete or stale when the connection fails.

## Development

```bat
py -3 app.py --demo
py -3 -m unittest discover -s tests -v
```

Use the equivalent `.venv\Scripts\python.exe` if you created a virtual environment.

Suggested structure:

| Path | Responsibility |
|---|---|
| `app.py` | Local server, telemetry polling, storage and API |
| `transport.py` | Read-only SSH/Klipper communication and demo implementation |
| `static/` | Browser dashboard, charts and visualizations |
| `tests/` | Automated, offline tests |
| `data/` | Local history generated at runtime |
| `AGENTS.md` | Shared agent development contract |
| `ROADMAP.md` | Phased project backlog and acceptance checks |

No ChatGPT or other AI connection is needed while PrinterLab runs. Tokens are only consumed when you choose to use AI to develop or modify the application.

### Agent-assisted workflow

We assigned separate agents to the transport layer, frontend/dashboard and project onboarding, while the coordinating agent integrated their work, resolved interface issues and tested the combined app. They share the same workspace but have separate module ownership.

For your next feature:

1. Define a specific outcome and acceptance criteria in `ROADMAP.md`.
2. Assign one agent to the implementation and one to independent review or tests if useful.
3. Give them the affected files, interface contract and safety constraints.
4. Integrate changes only after the offline demo and tests pass.
5. Validate live against an idle printer only when you have chosen to do so.

See `AGENTS.md` for the common rules.

## Limitations

This initial release is scoped to an existing SSH-enabled Klipper printer at the known socket path `/tmp/klippy_uds`. Other Creality revisions or other printers may use different SSH access or socket paths. Unsupported or absent status fields should be shown as unavailable rather than fabricated. Klipper's reported G-code positions describe the controller's coordinate system, not an independent measurement of the actual nozzle position. PrinterLab cannot guarantee that an offset is physically correct or that a resumed print will adhere.

The demo and automated tests can be run without access to the printer. Live validation is a separate step on your own local network.


## Contributing and licensing

Suggestions, reproducible bug reports, and documentation feedback are welcome. Never include your printer credentials, host keys, private network details, or raw logs containing personal information in public reports. See `CONTRIBUTING.md` and `AGENTS.md` for the development workflow.

A distribution license has not yet been selected by the project owner. Public availability alone does not grant a general right to redistribute or modify this code; check the repository license before reuse.

PrinterLab is independent of Creality and the Klipper, Fluidd, and Mainsail projects. It is not a safety controller or an officially supported printer recovery tool.
