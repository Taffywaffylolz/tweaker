# PyImGui PC Tweaker

A full Python desktop PC tweaker with a PyImGui interface focused on **latency, FPS, and responsiveness**.  
It provides profile-based tweaks, dry-run previews, script export, and one-click restore defaults.

## Features

- Three optimization profiles:
  - **Balanced Boost**
  - **Low Latency**
  - **FPS Focused**
- Safe-by-default workflow with **Dry Run** mode.
- Reversible commands (restore defaults button).
- Snapshot panel (platform, CPU, admin status, etc.).
- Export selected profile to `.cmd` script.
- Execution log with success/failure details.

## Important Safety Notes

- This app is intended for **Windows** tweaks.
- Run as **Administrator** for full functionality.
- Always create a restore point before applying any system tweaks.
- Test one profile at a time and benchmark your own workload.

## Install

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```bash
python app.py
```

## What it tweaks

Depending on profile:

- Windows power plan (balanced/high performance)
- Game Mode registry policy
- Hardware-Accelerated GPU Scheduling (HAGS)
- Telemetry policy level
- TCP auto-tuning level
- Temporary file cleanup

## Disclaimer

This project is educational and utility-focused. There is no universal “best tweak” for every game/PC. Use responsibly.
