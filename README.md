# Market Desk

Dashboard: **http://127.0.0.1:8790/** (this PC only). The design is in `PLAN.md`.

## Everyday use
- It starts by itself. Use **Hibernate** at night so it can wake at 08:15; keep the charger in.
- **Trade plans** arrive as ideas. Press *Activate* to get alerts at their levels.
- **Changes** holds the nightly review's proposals. Approve or reject them.
- **News** shows headlines for your stocks and the market. Alerts pop up by themselves.
- Stocks page: add a stock, or paste a holdings CSV.

## Commands (PowerShell, in this folder)
    .venv\Scripts\python.exe desk.py status
    .venv\Scripts\python.exe desk.py run close
    .venv\Scripts\python.exe -m unittest discover -s tests
    .\autostart.ps1            # set up automatic start
    .\autostart.ps1 -Remove    # undo it

## Settings (`config.json`)
- `claude.enabled`: false stops all Claude runs; data collection carries on.
- `holidays`: NSE holidays as "YYYY-MM-DD" (the runs also detect them).
- `ntfy_topic`: for phone alerts, install the ntfy app, pick a long random topic name, subscribe to it and put it here.
- `auto_apply_changes`: true lets the nightly review's changes apply without approval.

## Optional: read holdings from your Marwadi tab
1. `.venv\Scripts\python.exe desk.py browser-script` writes `data\marwadi-capture.user.js`.
2. Install the Tampermonkey extension, create a new script and paste that file's contents.
3. Open your Marwadi portfolio. The Data page shows what was read.

It only reads. It has not been tested against Marwadi's pages yet.

## If something looks wrong
The Runs page shows each run and feed. The log is `data\desk.log`. Backups are in `data\backups`.
