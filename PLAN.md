# Market Desk: final plan

A market research system that runs entirely on this laptop. It collects free data all day, has Claude think about it a few
times a day, shows everything on a local dashboard (http://127.0.0.1:8790) and reviews itself every night.
It never places, changes or cancels an order.

## 1. Data (free, collected by plain Python, no Claude usage)

| What | Source | How often | Delay measured 8 Dec 2026 |
|---|---|---|---|
| NSE stocks, Nifty, Bank Nifty, USD/INR | Yahoo (`yfinance`) live stream, plus a request every minute as backup | live | about 2-4 s |
| ASM Technologies (BSE price), Sensex | Yahoo | 1 min | about 15 min |
| Gold, silver (global spot) | gold-api.com | 1 min | seconds |
| Brent, DXY, US 10Y | Yahoo | 1 min | about 10-15 min |
| Filings, results, board meetings, corporate actions, insider trades | NSE RSS feeds | 3 min | |
| Daily prices for every NSE stock | NSE price file (bhavcopy) | each evening | |
| News | Zerodha Pulse, Livemint, ET Markets, Moneycontrol RSS | 5 min | |
| Economic calendar | ForexFactory weekly feed | 3 h | |
| Your holdings | CSV import, or the read-only Marwadi tab script | when you like | |

Marwadi XTS market-data API (built 9 Dec 2026, `desk/xts.py`, off until the keys are saved): a newer Marwadi quote replaces Yahoo's, and the Volume page shows order-book buy and sell quantity. MCX futures are an optional `xts_mcx` list. See the README for the setup and what is unchecked.

## 2. Claude runs (India time)

| Job | When | Model | Only if |
|---|---|---|---|
| Morning brief (+ week ahead on Mondays) | 08:45 weekdays | Sonnet | |
| Market hour check | 10:15 to 14:15 weekdays, hourly | Sonnet, light | something changed |
| Close + watchlist | 16:00 weekdays | Opus | |
| Gold & silver | 00:04, 06:04, 12:04, 18:04 | Sonnet, light | prices moved or there is news |
| Nightly review | 21:30 daily | Opus | |

Python hands each run a short pack of what is new. Claude can only search and read the web; it cannot run commands or
touch files. It returns structured data that Python checks before saving. A run missed while the laptop was off is
caught up only if it is still useful.

**Usage guard.** Each run reports your 5-hour and 7-day usage. Hourly and gold checks stop at 70% (5-hour) or 75%
(7-day); everything stops at 90%. At most 12 runs a day.

## 3. Dashboard pages

Home, Strategy, Stocks, Company files, Findings, Trade plans, Live watch, Predictions, Lessons, Gems,
Results & filings, Data, Runs, Changes.

## 4. Predictions and trade plans

A prediction is "X closes above/below a price on a date, with this confidence, because...". Python scores it against
the real closing price; Claude never marks its own work. Trade plans arrive as **ideas**. You decide whether to
activate one; active plans raise an alert when entry, stop or target is crossed.

## 5. Nightly self-improvement (how the system works, not what the market will do)

Python builds a scorecard (failed or skipped runs, stale feeds, prediction and plan results, important filings no run
mentioned). The review run turns it into lessons, strategy notes (applied at once) and at most 2 proposed changes to a
job's instructions. For now changes wait on the **Changes** page for your approval. The safety rules file
(`prompts/rules.md`) can never be changed by the review. A change is switched off automatically if its job fails twice
in a row afterwards.

## 6. Starting by itself

One Windows task starts the service when you log in and at 08:15 (waking the laptop from sleep or hibernate), and
restarts it within 5 minutes if it stops. A second starts DHI Orbit at login. A fully shut-down laptop cannot wake
itself: use **Hibernate** at night, or just switch it on in the morning.

## 7. Safety

- Local only: the dashboard listens on 127.0.0.1.
- No orders, no broker passwords.
- News and filings are treated as untrusted text. Holding quantities and prices are never sent to Claude.
- The database is backed up daily (7 copies kept).

## News and alerts (added 8 Dec 2026)

| Source | Checked every | Gives |
|---|---|---|
| NSE filing feeds | 3 min | company announcements, results, board meetings, insider trades |
| Market news feeds | 5 min | general market headlines |
| Google News, one search per company | 15 min | headlines naming a watched company (last 7 days) |
| NSE bulk and block deal files | 30 min | who bought or sold a watched stock |

Alerts are rule-based and use no Claude usage: important headlines on watched stocks; big stories carried by two
publishers (at most 6 a day); large moves in Nifty, Bank Nifty, gold, silver, rupee or crude; high-impact US or Indian
data due within 15 minutes. Windows pop-ups stop after 8 alerts in 10 minutes; all stay listed on the dashboard.
The hourly and close runs read these and explain what matters.
