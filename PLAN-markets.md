# Plan: sectors, themes and top movers (built 2026-12-09)

## Status
All four build steps are done: `index_files` and `universe` collectors, `desk/markets.py`, the Sectors and Movers pages,
and a sector and mover section in the close run. Tests: `tests/test_markets.py`, with real NSE files as fixtures.
What the real files showed, and what was done about it:
- **NSE does not adjust PREV_CLOSE for splits and bonuses.** JSWDULUX on 22 Oct 2026: PREV_CLOSE 2994.8, CLOSE 302.2.
  Real examples in the 12 Oct to 8 Dec files: JSWDULUX 1:10, TECHM and CONCORDBIO about 1:2, KMEW, INTERARCH and
  BANSALWIRE about 1:5. Chaining close / prev_close as planned would have shown them as falling 50% to 90%.
  So each daily factor below 0.7 is divided by the nearest standard split or bonus ratio (within 12%), a factor that
  matches none is left out of the periods that contain it ("unclear"), and the stock is tagged "adjusted". The return on
  the ex-date itself is approximate (up to about 10% off when the stock also moved), and a bonus of 1:4 or smaller
  cannot be told from a normal move. Exact adjustment needs a corporate actions history, which NSE's RSS does not give.
- Holidays: NSE serves the previous session's file again, and 8 Nov (Muhurat) is a Sunday. The price file's own DATE1 is
  used, so no extra sessions appear.
- "All NSE shares" is the NSE equity list (`EQUITY_L.csv`) minus the ETF list (`eq_etfseclist.csv`), above the floor in
  `config.json` `movers` (price 20, 1 crore traded). Industry is only known for the 751.
- Yahoo carries 11 of the sector indices (daily and 1m, checked 9 Dec 2026), so they get a Live column
  (`sector_live` in config.json). The others have no Yahoo ticker that returned data.
- The starter themes: every symbol exists in the Nifty Total Market list. Whether each company really fits its theme was
  not checked against filings.

## Original plan

## Data (free, checked 8 Dec 2026)
- NSE daily index file `ind_close_all_DDMMYYYY.csv`: 169 indices, incl. Auto, Bank, IT, Pharma, Energy, Defence, Digital.
- NSE Nifty Total Market list: 751 companies with an Industry column.
- NSE daily price file: every share, already being downloaded and stored.

## Page 1: Sectors
Periods: 1 day, 1 week (5 sessions), 2 weeks (10), 1 month (21). Each shown against Nifty 50.
1. Official NSE sector indices, ranked, with the change in rank since last week.
2. Industries across the 751 companies: middle (median) return, share of stocks rising, best and worst names.
3. Themes NSE has no index for, as editable lists in config.json. Starter lists, to be checked against filings:
   - Data centres: ANANTRAJ, NETWEB, E2E, TECHNOE, STLTECH
   - AI: NETWEB, E2E, PERSISTENT, TATAELXSI, AFFLE, HAPPSTMNDS
Live figures for the main sector indices during market hours, if Yahoo carries them (not checked).

## Page 2: Movers
- Top 20 gainers and losers for the same four periods.
- Default: the 751 companies. Switch: all NSE shares above a minimum daily turnover and price, without ETFs.
- Columns: price, change, turnover, delivery %, volume against normal, industry, "my stock" mark.
- End-of-day figures first. Intraday movers later, only if wanted.
- Splits and bonuses: build each period from daily changes, and test on a real split before trusting it.

## Claude usage
The tables are plain scripts and use none. The close run gets a short table (strongest and weakest sectors, biggest
movers) and adds a few lines on why. No new scheduled runs.

## Build order
1. Download the index files and company list; store about 3 months of index history.
2. Calculations and tests.
3. The two pages.
4. Short sector table added to the close run.
