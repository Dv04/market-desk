# Plan: sectors, themes and top movers (not built yet)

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
