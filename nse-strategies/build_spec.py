"""Builds strategies.toon: an implementation spec for 191 NSE screener strategies.

The strategy NAMES come from TopStockResearch menus. TSR does not publish its
scanner conditions (they sit behind a sign-up wall), so every rule below is a
standard technical-analysis definition written for this project. Expect close,
not identical, results to TSR.

Run:  python build_spec.py   ->  writes strategies.toon next to this file.
"""
from collections import Counter
from pathlib import Path
import re

# --------------------------------------------------------------------------
# TOON encoder (pipe-delimited tabular arrays, 2-space indent)
# --------------------------------------------------------------------------
NUM_RE = re.compile(r"^-?\d+(\.\d+)?([eE][+-]?\d+)?$")


def q(v, delim):
    """Encode one primitive value, quoting only when TOON requires it."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v)
    needs = (
        s == ""
        or s != s.strip()
        or s in ("true", "false", "null")
        or NUM_RE.match(s)
        or s.startswith("-")
        or any(c in s for c in ':"\\[]{}')
        or delim in s
        or any(ord(c) < 32 for c in s)
    )
    if not needs:
        return s
    s = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")
    return f'"{s}"'


def obj(name, d, out):
    out.append(f"{name}:")
    for k, v in d.items():
        out.append(f"  {k}: {q(v, ',')}")
    out.append("")


def table(name, fields, rows, out):
    for r in rows:
        assert len(r) == len(fields), (name, r)
    out.append(f"{name}[{len(rows)}|]{{{'|'.join(fields)}}}:")
    for r in rows:
        out.append("  " + "|".join(q(v, "|") for v in r))
    out.append("")


# --------------------------------------------------------------------------
# Spec content
# --------------------------------------------------------------------------
META = {
    "title": "NSE live strategy scanner - implementation spec",
    "version": "2.0",
    "created": "2026-12-08",
    "updated": "2026-12-08 - fitted to the Market Desk dashboard (C:/Users/RAJ/market-desk)",
    "host_project": "Market Desk: local Python service + SQLite + plain-JS dashboard at http://127.0.0.1:8790. The scanner is a module inside it, not a separate app.",
    "strategy_names_source": "TopStockResearch Expert Screener menus (10 categories, 191 strategies)",
    "rules_source": "Standard TA definitions written for this project; TSR conditions are paywalled and were not copied",
    "kind": "Rule-based screeners (deterministic if-then filters). Not machine learning. Pure Python - uses no Claude runs or usage.",
    "language": "Python 3.14 + pandas + numpy (both installed). No pandas-ta, TA-Lib or openpyxl - indicators are written in desk/indicators.py. Charts are inline SVG drawn by desk/web/app.js (no chart library, nothing loaded from the internet).",
    "evaluation": "Each scan cycle: read bars from SQLite -> compute indicators once per symbol and timeframe -> evaluate every enabled strategy -> write new rows to the signals table",
    "desk_rules_kept": "Never places, changes or cancels an order. Signals are ideas; a signal can be turned into a trade-plan idea that the user activates. Dashboard stays on 127.0.0.1. Nothing about holdings is sent anywhere.",
    "bar_rule": "Daily strategies use the forming daily bar during market hours (flag as provisional) and the closed bar after 15:30 IST",
    "india_short_note": "Overnight shorts (STBT, swing and positional bearish) are not allowed in NSE cash equity; take them via stock futures or options, F&O stocks only. Intraday and scalping shorts are fine in cash (MIS).",
    "disclaimer": "Signals are screens, not advice. Backtest every strategy with costs before trading it.",
}

NOTATION = [
    ("O H L C V", "Open High Low Close Volume of the current bar"),
    ("C1 H1 L1 V1", "Same values one bar ago; Cn = n bars ago"),
    ("MA1 / X5", "Any series one bar ago / five bars ago"),
    ("HHV(x,n)", "Highest x over the previous n bars, EXCLUDING the current bar"),
    ("LLV(x,n)", "Lowest x over the previous n bars, EXCLUDING the current bar"),
    ("xab(a,b)", "a crosses above b on this bar: a>b and a1<=b1"),
    ("xbl(a,b)", "a crosses below b on this bar: a<b and a1>=b1"),
    ("within k", "The cross happened on any of the last k bars"),
    ("VA20", "SMA(V,20) of previous 20 bars"),
    ("VR", "Volume ratio = V / VA20. Intraday: V / average V of the same time slot over 10 days"),
    ("CL", "Close location in bar = (C-L)/(H-L); 1 = closed at high, 0 = at low"),
    ("BODY", "abs(C-O); RANGE = H-L; UW = H-max(O,C); LW = min(O,C)-L"),
    ("RET(n)", "C/Cn - 1"),
    ("near(x,lvl,p)", "x within p percent below lvl: lvl*(1-p/100) <= x < lvl"),
    ("SWH / SWL", "Last confirmed swing high / low = 5-bar fractal (2 bars each side)"),
    ("PDH PDL PDC", "Previous day high low close"),
    ("ORH ORL", "Opening range high low = first 15 minutes (09:15-09:30)"),
    ("GAP", "Today O / PDC - 1"),
    ("UNIV_RANK(x)", "Percentile rank of x across the scan universe (watchlist, or all NSE stocks in the market-wide daily scan)"),
]

PARAMS = [
    ("vol_avg_n", 20, "Bars for average volume"),
    ("vol_mult", 1.5, "Default VR threshold for volume confirmation"),
    ("vol_mult_strong", 2.0, "VR threshold for power/strong breakouts"),
    ("atr_n", 14, "ATR period for stops"),
    ("rsi_n", 14, "Default RSI period"),
    ("st_period", 10, "Supertrend ATR period"),
    ("st_mult", 3, "Supertrend multiplier"),
    ("bb", "20,2", "Bollinger length, std"),
    ("kc", "20,2,10", "Keltner EMA length, ATR mult, ATR length"),
    ("macd", "12,26,9", "MACD fast, slow, signal"),
    ("stoch_slow", "14,3,3", "Slow stochastic K, D, smooth"),
    ("stoch_fast", "5,3", "Fast stochastic K, D"),
    ("psar", "0.02,0.2", "Parabolic SAR step, max"),
    ("adx_n", 14, "ADX/DMI period"),
    ("ichimoku", "9,26,52", "Tenkan, Kijun, Senkou B"),
    ("fractal_side", 2, "Bars each side for swing pivot"),
    ("ma_touch_tol_pct", 0.5, "Tolerance for touching a moving average"),
    ("near_level_pct", 3, "Default distance for potential-breakout watch lists"),
    ("min_price", 20, "Skip penny stocks below this price"),
    ("min_turnover_cr", 5, "Skip stocks with 20-day avg turnover below this (Rs crore); also drops thin InvITs from SCALP/INTRA"),
    ("scan_interval_s", 60, "Live scan cycle, matched to the desk prices collector (60 s)"),
    ("daily_history_days", 520, "Daily bars needed: 2-year-low (500) + warm-up. Desk keeps 40 today"),
    ("intraday_keep_days", 7, "1m bars kept in the bars table (Yahoo serves 1m for 7 days)"),
    ("signal_alert_push", "off", "Signals do not raise Windows notifications unless a strategy is starred"),
]

INDICATORS = [
    ("EMAn / SMAn / WMAn", "Exponential / simple / weighted moving average of C", "ta.ema ta.sma ta.wma", "EMA SMA WMA"),
    ("TEMA20", "Triple EMA, 20", "ta.tema", "TEMA"),
    ("RSIn", "Wilder RSI; RSI5 = fast RSI", "ta.rsi", "RSI"),
    ("MACD SIG HIST", "EMA12-EMA26, its EMA9, difference", "ta.macd", "MACD"),
    ("ST ST_DIR", "Supertrend(10,3) line and direction (+1 up, -1 down)", "ta.supertrend", "custom"),
    ("BBU BBM BBL BBW", "Bollinger(20,2) bands and width (BBU-BBL)/BBM", "ta.bbands", "BBANDS"),
    ("KCU KCL", "Keltner channel EMA20 +/- 2*ATR10", "ta.kc", "custom"),
    ("ADX PDI MDI", "Wilder ADX and +DI/-DI, 14", "ta.adx", "ADX PLUS_DI MINUS_DI"),
    ("PSAR", "Parabolic SAR; flip_up when SAR moves from above to below price", "ta.psar", "SAR"),
    ("STK STD", "Stochastic %K/%D (slow 14,3,3 or fast 5,3)", "ta.stoch", "STOCH STOCHF"),
    ("AO", "Awesome oscillator SMA5(median)-SMA34(median)", "ta.ao", "custom"),
    ("CCI20", "Commodity channel index 20", "ta.cci", "CCI"),
    ("MFI14", "Money flow index 14", "ta.mfi", "MFI"),
    ("AROONU AROOND AROONOSC", "Aroon 25 up/down/oscillator", "ta.aroon", "AROON AROONOSC"),
    ("UO", "Ultimate oscillator 7,14,28", "ta.uo", "ULTOSC"),
    ("WR14", "Williams %R 14 (range -100..0)", "ta.willr", "WILLR"),
    ("CMF20", "Chaikin money flow 20", "ta.cmf", "custom"),
    ("TK KJ SPA SPB", "Ichimoku tenkan, kijun, senkou A/B (cloud plotted 26 ahead)", "ta.ichimoku", "custom"),
    ("ATR14", "Average true range 14", "ta.atr", "ATR"),
    ("VWAP", "Session VWAP reset 09:15 daily (intraday only)", "ta.vwap", "custom"),
    ("HA_O HA_H HA_L HA_C", "Heikin Ashi candles", "ta.ha", "custom"),
    ("PP R1 S1", "Classic pivots from previous period H L C: PP=(H+L+C)/3, R1=2PP-L, S1=2PP-H", "custom", "custom"),
    ("SWH SWL", "Fractal swing high/low, confirmed 2 bars after the pivot", "custom", "custom"),
    ("OBV", "On-balance volume (volume panel)", "ta.obv", "OBV"),
]

CANDLES = [
    ("BULL_ENGULF", "bull", "C1<O1, C>O, O<=C1, C>=O1", "CDLENGULFING +100"),
    ("HAMMER", "bull", "LW>=2*BODY, UW<=0.3*BODY, after decline", "CDLHAMMER"),
    ("PIERCING", "bull", "C1<O1, O<L1, C>(O1+C1)/2, C<O1", "CDLPIERCING"),
    ("MORNING_STAR", "bull", "big red, small body gap down, big green closing above mid of bar 1", "CDLMORNINGSTAR"),
    ("BULL_HARAMI", "bull", "C1<O1, body inside prior body, C>O", "CDLHARAMI +100"),
    ("TWEEZER_BOTTOM", "bull", "abs(L-L1)<=0.1*ATR, C1<O1, C>O", "custom"),
    ("BULL_PINBAR", "bull", "LW>=2*BODY and LW>=0.6*RANGE, CL>=0.6", "custom"),
    ("BEAR_ENGULF", "bear", "C1>O1, C<O, O>=C1, C<=O1", "CDLENGULFING -100"),
    ("SHOOTING_STAR", "bear", "UW>=2*BODY, LW<=0.3*BODY, after advance", "CDLSHOOTINGSTAR"),
    ("DARK_CLOUD", "bear", "C1>O1, O>H1, C<(O1+C1)/2, C>O1", "CDLDARKCLOUDCOVER"),
    ("EVENING_STAR", "bear", "big green, small body gap up, big red closing below mid of bar 1", "CDLEVENINGSTAR"),
    ("BEAR_HARAMI", "bear", "C1>O1, body inside prior body, C<O", "CDLHARAMI -100"),
    ("HANGING_MAN", "bear", "hammer shape after advance", "CDLHANGINGMAN"),
    ("BEAR_PINBAR", "bear", "UW>=2*BODY and UW>=0.6*RANGE, CL<=0.4", "custom"),
]

VOLUME_METRICS = [
    ("V_LIVE", "Cumulative traded quantity today", "Sum of today's 1m bars in the bars table (Yahoo)"),
    ("VR", "V / VA20 (daily) or vs same 15-min slot over 5 days (intraday)", "computed from daily + bars"),
    ("TURNOVER", "Traded value today in Rs crore = sum(1m close*volume)", "computed from bars"),
    ("DELIV_PCT", "Delivery percent of traded quantity (end of day)", "daily.delivery_pct - desk already loads it from NSE sec_bhavdata_full"),
    ("DELIV_QTY DELIV_VR", "Delivery qty = volume*delivery_pct/100; DELIV_VR = vs 20-day average", "computed from daily"),
    ("VWAP_DAY", "Volume weighted average price today", "computed from bars"),
    ("OBV_TREND", "OBV above its 20 EMA = accumulation", "computed from daily"),
    ("VOL_SPIKE_FLAG", "VR>=2 and abs(RET(1))>=2 percent", "computed"),
    ("BUY_SELL_QTY", "Pending buy vs sell quantity in the order book", "NOT AVAILABLE on Yahoo - add when Marwadi XTS market data is enabled"),
]

DATA_FEEDS = [
    ("desk_prices", "Yahoo 1m bars for the watchlist, 5 days, every 60 s (desk/sources.py prices). Today it keeps only the last price", "Change it to also upsert every 1m bar into a new bars table; no second download", "2-4 s delay for NSE; BSE symbols (ASMTEC) about 15 min - intraday and scalping strategies disabled for them"),
    ("desk_stream", "Yahoo live ticks into quotes (desk/service.py stream_loop)", "Live price on dashboard; scanner reads bars, not ticks", "No change needed"),
    ("desk_bhavcopy", "NSE end-of-day OHLCV + delivery percent for EVERY NSE stock into daily (desk/sources.py bhavcopy, last 40 days)", "Daily strategies, delivery volume, market-wide scan", "Keep as the source of truth for NSE daily bars"),
    ("history_backfill (new)", "Yahoo 2-year daily bars for watchlist symbols, INSERT OR IGNORE into daily so bhavcopy rows win", "200 SMA, 52-week and 2-year levels", "New collector, every 24 h; one-off run on first start"),
    ("bhav_deep (optional)", "bhavcopy(days=260) one-off backfill", "Market-wide daily scan of all NSE stocks", "About 260 downloads (~100 MB, 3 min at 0.5 s each); daily table grows to about 650k rows"),
    ("marwadi_xts (later)", "Real-time ticks, depth, buy/sell qty", "Replaces Yahoo bars when Marwadi enables market data", "Desk PLAN already lists this; the scanner only reads the bars table so nothing else changes"),
    ("fundamentals (manual)", "ROE, ROCE, D/E, PE, PEG, EPS history, OPM, MCAP", "POS category and T18", "No source in the desk. Add a CSV import on the Data page (screener.in export), stored in a fundamentals table. POS and T18 stay disabled until imported"),
]

INTEGRATION_FILES = [
    ("desk/indicators.py", "new", "All INDICATORS rows as pure pandas/numpy functions on a bars DataFrame; candle and zone helpers"),
    ("desk/strategies.py", "new", "One function per strategy id returning (fired, entry, stop, target, note); dup_of ids map to the same function"),
    ("desk/scanner.py", "new", "Loads strategies/strategies.toon (small TOON table reader, stdlib only); builds 3m/5m/15m/60m/W bars by resampling; runs categories on their schedule; writes signals; volume_table()"),
    ("strategies/strategies.toon", "new", "This file, copied into the desk. Source of names, categories, timeframes, exits and on/off defaults"),
    ("desk/core.py", "edit", "Add bars, signals, strategy_state and fundamentals tables to SCHEMA"),
    ("desk/sources.py", "edit", "prices(): also save 1m bars; add history_backfill collector; register both in COLLECTORS; bars older than 7 days deleted in backup()"),
    ("desk/service.py", "edit", "Add a scan_loop thread next to watch_loop; runs during 09:15-15:35 on trading days plus one final daily scan after bhavcopy lands (after 18:00)"),
    ("desk/engine.py", "edit", "Starred strategies raise alerts via engine.alert(kind='signal'). worth_running('hourly') must ignore kind='signal' or Claude hourly runs fire on every signal"),
    ("desk/server.py", "edit", "page('scanner'), page('volume'), page('chart'); actions strategy_toggle, strategy_star, signal_to_plan; add signals to EXPORTS for CSV download"),
    ("desk/web/app.js", "edit", "Pages Scanner and Volume in PAGES; SVG breakout chart on the stock page; same el()/table() helpers, all text via textContent"),
    ("desk/analyst.py", "optional edit", "Close run pack gets a 5-line summary of today's signal counts per category - small token cost; leave out if usage is tight"),
    ("tests/test_desk.py", "edit", "unittest cases: indicator values against hand-computed series, each strategy fires on a synthetic series built for it, TOON loader returns 191 rows, signals deduplicate"),
]

DB_TABLES = [
    ("bars", "symbol TEXT, tf TEXT, ts REAL, open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY(symbol, tf, ts)", "Only 1m stored; higher timeframes resampled in memory"),
    ("signals", "id INTEGER PK, ts REAL, day TEXT, symbol TEXT, strategy TEXT, cat TEXT, side TEXT, tf TEXT, price REAL, stop REAL, target REAL, provisional INTEGER, note TEXT, key TEXT UNIQUE", "key = strategy:symbol:day (daily) or strategy:symbol:bar-ts (intraday) so a signal is stored once"),
    ("strategy_state", "id TEXT PK, enabled INTEGER, starred INTEGER, updated REAL", "User on/off and alert choice per strategy; defaults from the TOON file"),
    ("fundamentals", "symbol TEXT PK, roe REAL, roce REAL, de REAL, pe REAL, peg REAL, opm REAL, mcap_cr REAL, eps_json TEXT, roce_json TEXT, updated REAL", "Filled by CSV import"),
    ("daily (existing)", "unchanged", "Gains about 2 years of rows for watchlist symbols"),
    ("plans (existing)", "unchanged", "signal_to_plan inserts status='idea', base=current price, reason='<strategy id> <name>' - user activates as today"),
]

DASHBOARD_PAGES = [
    ("Scanner (new)", "Today's signals: filters for category, side, stock, provisional/final; each row links to the stock and has Make plan. Second tab lists all 191 strategies with on/off and star, plus the last-fired time"),
    ("Volume (new)", "Per-stock table of VOLUME_METRICS for the watchlist: volume today, VR, turnover, VWAP, delivery percent (yesterday), delivery vs 20-day, OBV trend, spike flag; sortable"),
    ("Stock page (existing, add)", "Breakout chart: SVG candles + volume bars, EMA20/50, 20-day and 63-day high/low lines, latest swing high/low, markers where signals fired; timeframe buttons D / 15m / 5m"),
    ("Live watch (existing, add)", "Last 20 signals under the price cards"),
    ("Data (existing, add)", "signals CSV export and fundamentals CSV import"),
]

WATCHLIST_FIT = [
    ("ASHAPURMIN AZAD CGCL AHCL ACI SPLPETRO JASH PTCIL WELENT", "All strategies", "Check F&O eligibility before using STBT or bearish swing signals"),
    ("ASMTEC (BSE, about 15 min late)", "Daily categories only", "SCALP and INTRA off; BTST uses the 15:00 bar with the delay noted"),
    ("IRBINVIT INDIGRID PGINVIT (InvITs)", "Daily trend, MA and positional-price rules only", "Low volatility yield units: breakout, scalping and momentum signals are mostly noise; fundamentals rules do not apply"),
    ("NSE (unlisted)", "None", "No price feed - skipped by the scanner"),
    ("Market-wide (optional)", "Daily categories on every NSE stock after 18:00", "Needs bhav_deep; complements the desk's Gems screen"),
]

COORDINATION = [
    ("Owner", "The other session is building Market Desk. Apply these edits after its current work is committed, or hand this file to that session"),
    ("Shared files", "core.py SCHEMA, sources.py COLLECTORS, service.py threads, server.py page(), app.js PAGES - small additive edits, no rewrites"),
    ("Claude usage", "Scanner uses no Claude runs. Only the optional analyst.py summary adds tokens"),
    ("Hourly trigger", "Do not let signals count as watchlist alerts for worth_running, or the 12-runs-a-day budget is used by signals"),
]

EXITS = [
    ("EX_BTST_L", "Buy 15:10-15:25 on signal day", "Signal-day low or entry - 1*ATR14, whichever is nearer", "+2 percent or 1.5R", "Exit next day by 10:30 if target not hit; exit at open if gap down below stop"),
    ("EX_BTST_S", "Short futures 15:10-15:25", "Signal-day high or entry + 1*ATR14", "-2 percent or 1.5R", "Cover next day by 10:30"),
    ("EX_INTRA_L", "On close of signal bar", "max(signal-bar low, entry - 1*ATR14 of tf)", "2R; trail under VWAP after 1R", "Square off 15:15"),
    ("EX_INTRA_S", "On close of signal bar", "min(signal-bar high, entry + 1*ATR14 of tf)", "2R; trail above VWAP after 1R", "Square off 15:15"),
    ("EX_SCALP_L", "Next bar open", "entry - 0.5*ATR14 of tf or signal-bar low", "1.5R", "Exit after 10 bars or at 15:15"),
    ("EX_SCALP_S", "Next bar open", "entry + 0.5*ATR14 of tf or signal-bar high", "1.5R", "Exit after 10 bars or at 15:15"),
    ("EX_BO_L", "Close above level (or next open)", "Breakout level - 0.5*ATR14 (back inside range = failed)", "Range height projected from level; trail 20 EMA", "Exit if no follow-through in 5 bars"),
    ("EX_BO_S", "Close below level (or next open)", "Breakdown level + 0.5*ATR14", "Range height projected down; trail 20 EMA", "Exit if no follow-through in 5 bars"),
    ("EX_MA_L", "Next open after signal", "Signal-bar low - 0.25*ATR14 (below the MA)", "Prior swing high or 2R", "Max 15 bars"),
    ("EX_MA_S", "Next open after signal", "Signal-bar high + 0.25*ATR14 (above the MA)", "Prior swing low or 2R", "Max 15 bars"),
    ("EX_ZONE_L", "Limit at zone proximal line", "Zone distal line - 0.25*ATR14", "Nearest supply zone or 3R", "Cancel if zone touched twice"),
    ("EX_ZONE_S", "Limit at zone proximal line", "Zone distal line + 0.25*ATR14", "Nearest demand zone or 3R", "Cancel if zone touched twice"),
    ("EX_SWING_L", "Next open after signal", "max(SWL, entry - 2*ATR14)", "2R then trail EMA20 close", "Max 20 trading days"),
    ("EX_SWING_S", "Next open after signal (futures)", "min(SWH, entry + 2*ATR14)", "2R then trail EMA20 close", "Max 20 trading days"),
    ("EX_POS_L", "Weekly close confirmation", "Weekly close below EMA50 (daily) or -15 percent", "None; hold while rules pass", "Review weekly; re-check fundamentals each quarter"),
    ("EX_POS_S", "Use as exclusion list; short only via futures", "Weekly close above EMA50", "None", "Review weekly"),
    ("WATCH", "No entry; add to watchlist", "n/a", "n/a", "Promote to the matching breakout strategy when it triggers"),
]

CATEGORIES = [
    ("BTST", "BTST (buy today sell tomorrow)", 11, "D (forming bar)", "15:00-15:25 every 60s", "EX_BTST_L"),
    ("STBT", "STBT (sell today buy tomorrow)", 10, "D (forming bar)", "15:00-15:25 every 60s", "EX_BTST_S"),
    ("PA", "Price action", 19, "D", "Every 5 min live, final at 15:35", "per row"),
    ("TI", "Technical indicator (bullish)", 19, "D", "Every 5 min live, final at 15:35", "EX_SWING_L"),
    ("MA", "Moving average", 21, "D", "Every 5 min live, final at 15:35", "EX_MA_L / EX_MA_S"),
    ("SCALP", "Scalping", 20, "3m entry, 15m trend", "Every bar close 09:20-15:10", "EX_SCALP_L / EX_SCALP_S"),
    ("INTRA", "Intraday", 20, "5m / 15m", "Every bar close 09:30-14:45", "EX_INTRA_L / EX_INTRA_S"),
    ("BOBD", "Breakout and breakdown", 35, "D (D04/D19 use 5m)", "Every 5 min live, final at 15:35", "EX_BO_L / EX_BO_S / WATCH"),
    ("SWING", "Swing", 26, "D", "Every 5 min live, final at 15:35", "EX_SWING_L / EX_SWING_S"),
    ("POS", "Positional (needs fundamentals)", 10, "D + fundamentals", "Once daily after close", "EX_POS_L / EX_POS_S"),
]

# id | cat | name | side | tf | entry rule | exit | needs | dup_of | signal
S = []


def add(cat, rows, exit_l=None, exit_s=None, tf="D", needs="ohlcv_d"):
    for r in rows:
        sid, name, side, entry, *extra = r
        opt = dict(e) if (e := (extra[0] if extra else None)) else {}
        ex = opt.get("exit") or (exit_l if side == "L" else exit_s)
        S.append((sid, cat, name, side, opt.get("tf", tf), entry, ex,
                  opt.get("needs", needs), opt.get("dup", "none"), opt.get("sig", "entry")))


# ---- BTST -----------------------------------------------------------------
add("BTST", [
    ("B01", "Multi-Indicator BTST Breakout", "L", "C>HHV(H,20) AND C>EMA20>EMA50 AND RSI14 55-75 AND MACD>SIG AND VR>=1.5 AND CL>=0.75"),
    ("B02", "WMA Trend Continuation", "L", "WMA10>WMA20>WMA50 AND C>WMA10 AND L>WMA20 AND C>C1 AND CL>=0.6 AND VR>=1.0"),
    ("B03", "BTST Power Breakout", "L", "C>HHV(H,10) AND RET(1)>=2% AND BODY>=0.6*RANGE AND CL>=0.8 AND VR>=2.0"),
    ("B04", "Bollinger Band Breakout - BTST", "L", "xab(C,BBU) AND BBW>BBW1 AND VR>=1.5 AND RSI14<80"),
    ("B05", "Bullish Continuation BTST", "L", "C>EMA20>EMA50>EMA200 AND C>H1 AND C>O AND ADX>20 AND PDI>MDI AND CL>=0.7"),
    ("B06", "Bullish Continuation with Volume Confirmation", "L", "B05 rules AND VR>=1.5 AND V>V1"),
    ("B07", "Momentum Stocks by MACD Scanner for BTST", "L", "MACD>SIG AND MACD>0 AND HIST>HIST1>HIST2 AND C>C1 AND C>EMA20"),
    ("B08", "Multi-Timeframe RSI Breakout", "L", "xab(RSI14,60) on D AND RSI14(60m)>60 AND RSI14(W)>50 AND C>HHV(H,5)", {"needs": "ohlcv_d+ohlcv_i"}),
    ("B09", "Supertrend breakout BTST strategy", "L", "ST_DIR flips to +1 within 2 AND C>EMA20 AND VR>=1.5"),
    ("B10", "Momentum Stocks by Stochastic Scanner for BTST", "L", "xab(STK,STD) slow AND 20<STK<80 AND STK>STK1 AND C>EMA20 AND C>C1"),
    ("B11", "Bullish Breakout with RSI & Volume Strength", "L", "C>HHV(H,20) AND RSI14>60 AND RSI14>RSI14_1 AND VR>=2.0"),
], exit_l="EX_BTST_L")

# ---- STBT -----------------------------------------------------------------
add("STBT", [
    ("S01", "Multi-Indicator STBT Breakdown", "S", "C<LLV(L,20) AND C<EMA20<EMA50 AND RSI14 25-45 AND MACD<SIG AND VR>=1.5 AND CL<=0.25"),
    ("S02", "Bearish Continuation STBT Strategy", "S", "C<EMA20<EMA50<EMA200 AND C<L1 AND C<O AND ADX>20 AND MDI>PDI AND CL<=0.3"),
    ("S03", "STBT Power Breakdown Strategy", "S", "C<LLV(L,10) AND RET(1)<=-2% AND BODY>=0.6*RANGE AND CL<=0.2 AND VR>=2.0"),
    ("S04", "WMA Trend Reversal STBT Strategy", "S", "xbl(WMA10,WMA20) within 2 AND C<WMA20 AND C<C1 AND VR>=1.0"),
    ("S05", "Bollinger Band Breakdown - STBT", "S", "xbl(C,BBL) AND BBW>BBW1 AND VR>=1.5 AND RSI14>20"),
    ("S06", "Bearish Breakdown with Volume Confirmation", "S", "C<LLV(L,20) AND VR>=1.5 AND CL<=0.25"),
    ("S07", "MACD Momentum Stocks Scanner for STBT", "S", "MACD<SIG AND MACD<0 AND HIST<HIST1<HIST2 AND C<C1 AND C<EMA20"),
    ("S08", "Supertrend Breakdown STBT Strategy", "S", "ST_DIR flips to -1 within 2 AND C<EMA20 AND VR>=1.5"),
    ("S09", "Momentum Stocks by Stochastic Strategy for STBT", "S", "xbl(STK,STD) slow AND 20<STK<80 AND STK<STK1 AND C<EMA20 AND C<C1"),
    ("S10", "STBT Bearish Momentum Strategy Scanner", "S", "RET(1)<=-2% AND C<EMA20<EMA50 AND RSI14<45 AND RSI14<RSI14_1 AND VR>=1.2 AND CL<=0.25"),
], exit_s="EX_BTST_S", needs="ohlcv_d+fno")

# ---- Price action ---------------------------------------------------------
add("PA", [
    ("P01", "Potential Reversal from One Year Low", "L", "L<=LLV(L,250)*1.03 AND (bull candle from CANDLES OR (C>O AND C>H1)) AND (xab(RSI14,30) within 3 OR bullish RSI divergence) AND VR>=1.2", {"exit": "EX_SWING_L"}),
    ("P02", "Bullish Reversal Candlestick Patterns at Downtrend", "L", "Downtrend: C1<EMA20<EMA50 AND RET(10)<=-5% ; today any bull candle from CANDLES AND VR>=1.0", {"exit": "EX_SWING_L"}),
    ("P03", "Potential Reversal from One Year High", "S", "H>=HHV(H,250)*0.97 AND (bear candle from CANDLES OR (C<O AND C<L1)) AND (xbl(RSI14,70) within 3 OR bearish RSI divergence) AND VR>=1.2", {"exit": "EX_SWING_S"}),
    ("P04", "Bearish Reversal Candlestick Patterns at Uptrend", "S", "Uptrend: C1>EMA20>EMA50 AND RET(10)>=5% ; today any bear candle from CANDLES AND VR>=1.0", {"exit": "EX_SWING_S"}),
    ("P05", "Short Term Resistance Breakout Strategy", "L", "R=HHV(H,20) touched >=2 times (H within 1% of R) in 20 bars AND C>R*1.005 AND VR>=1.5"),
    ("P06", "3 Months High Breakout Strategy", "L", "C>HHV(H,63) AND VR>=1.5"),
    ("P07", "Short-Term Momentum Breakout Strategy", "L", "C>HHV(H,5) AND RET(1)>=2% AND RSI14>60 AND C>EMA20 AND VR>=1.5"),
    ("P08", "Range Breakout with Volume Strategy", "L", "(HHV(H,20)-LLV(L,20))/LLV(L,20)<=10% AND C>HHV(H,20) AND VR>=2.0"),
    ("P09", "Breakout from Two Year Low Stocks Strategy", "L", "LLV(L,500) set within last 60 bars AND 20-bar range<=15% AND C>HHV(H,20) AND C>EMA50 AND VR>=1.5"),
    ("P10", "Short Term Support Breakdown Strategy", "S", "Sup=LLV(L,20) touched >=2 times (L within 1% of Sup) in 20 bars AND C<Sup*0.995 AND VR>=1.5"),
    ("P11", "3 Months Low Breakdown Strategy", "S", "C<LLV(L,63) AND VR>=1.5"),
    ("P12", "Short-Term Momentum Breakdown Strategy", "S", "C<LLV(L,5) AND RET(1)<=-2% AND RSI14<40 AND C<EMA20 AND VR>=1.5"),
    ("P13", "Range Breakdown with Volume Strategy", "S", "(HHV(H,20)-LLV(L,20))/LLV(L,20)<=10% AND C<LLV(L,20) AND VR>=2.0"),
    ("P14", "Rally Base Rally Strategy", "L", "Zone: leg-in up candle (BODY>=0.6*RANGE, RANGE>=1.2*ATR) + 1-5 base candles (BODY<0.5*RANGE, base range<=1*ATR) + leg-out up candle with VR>=1.5. Signal: first return within 60 bars with L<=zone top AND C>zone bottom", {"exit": "EX_ZONE_L"}),
    ("P15", "Drop Base Rally Strategy", "L", "Zone: leg-in DOWN candle + 1-5 base candles + leg-out UP candle (same size rules, VR>=1.5). Signal: first return with L<=zone top AND C>zone bottom", {"exit": "EX_ZONE_L"}),
    ("P16", "Drop Base Drop Strategy", "S", "Zone: leg-in down + base + leg-out down (VR>=1.5). Signal: first return with H>=zone bottom AND C<zone top", {"exit": "EX_ZONE_S"}),
    ("P17", "Rally Base Drop Strategy", "S", "Zone: leg-in UP + base + leg-out DOWN (VR>=1.5). Signal: first return with H>=zone bottom AND C<zone top", {"exit": "EX_ZONE_S"}),
    ("P18", "Higher High Higher Low Strategy", "L", "Last 2 SWH rising AND last 2 SWL rising AND C>EMA50 AND xab(C,latest SWH)", {"exit": "EX_SWING_L"}),
    ("P19", "Lower High Lower Low Strategy", "S", "Last 2 SWH falling AND last 2 SWL falling AND C<EMA50 AND xbl(C,latest SWL)", {"exit": "EX_SWING_S"}),
], exit_l="EX_BO_L", exit_s="EX_BO_S")

# ---- Technical indicator (bullish) ---------------------------------------
add("TI", [
    ("T01", "Supertrend Crossover with RSI Signal", "L", "xab(C,ST) within 1 (ST_DIR flip +1) AND RSI14>55"),
    ("T02", "Upper Bollinger Band Crossover Strategy", "L", "xab(C,BBU) AND VR>=1.2"),
    ("T03", "Parabolic SAR Strategy with EMA Signal", "L", "PSAR flip_up today AND C>EMA20 AND EMA20>EMA50"),
    ("T04", "ADX & MACD Trend Confirmation Strategy", "L", "ADX>25 AND ADX>ADX1 AND PDI>MDI AND xab(MACD,SIG) within 3 AND MACD>0"),
    ("T05", "Ichimoku Bullish Strategy with Technical Strength", "L", "C>max(SPA,SPB) AND TK>KJ AND C>C26 (chikou free) AND future SPA>SPB AND RSI14>55"),
    ("T06", "MACD Bullish Crossover Strategy", "L", "xab(MACD,SIG) AND C>EMA50"),
    ("T07", "Stochastic Slow Strategy with MA Signal", "L", "xab(STK,STD) slow within 2 AND min(STK over 3 bars)<30 AND C>SMA50"),
    ("T08", "Awesome Oscillator Bullish Crossover Strategy", "L", "xab(AO,0) AND C>EMA20"),
    ("T09", "CCI Indicator with ADX Strength Strategy", "L", "xab(CCI20,100) AND ADX>20 AND ADX>ADX1"),
    ("T10", "MFI Bullish Divergence Strategy", "L", "Price: latest SWL < previous SWL (within 30 bars) AND MFI14 at latest SWL > MFI14 at previous SWL AND MFI14>MFI14_1 AND C>O"),
    ("T11", "Aroon Oscillator Bullish Strategy", "L", "xab(AROONOSC,0) within 3 AND AROONU>70 AND AROOND<30"),
    ("T12", "Ultimate Oscillator Bullish Momentum Strategy", "L", "xab(UO,50) AND UO>UO1 AND C>EMA20"),
    ("T13", "Williams %R with EMA Confirmation Strategy", "L", "xab(WR14,-80) AND C>EMA50"),
    ("T14", "Keltner Upper Band Crossover with RSI Strategy", "L", "xab(C,KCU) AND RSI14>60"),
    ("T15", "Trending Stocks by ADX and CMF Strategy", "L", "ADX>25 AND PDI>MDI AND CMF20>0.1 AND C>EMA50"),
    ("T16", "Daily Bullish Trend Stocks with ADX Confirmation", "L", "C>EMA20>EMA50>EMA200 AND ADX>25 AND PDI>MDI"),
    ("T17", "Bullish Momentum & Stability Growth Stocks", "L", "C>SMA200 AND RET(63)>10% AND RET(250)>20% AND UNIV_RANK(stdev of daily returns 60)<=50 AND RSI14 50-70"),
    ("T18", "Stable Value Stocks Bullish Breakout Strategy", "L", "Fund: PE<25 AND D/E<0.5 AND ROE>15 ; Tech: C>HHV(H,20) AND VR>=1.5", {"needs": "ohlcv_d+fund"}),
    ("T19", "High-Strength Momentum Trading Strategy", "L", "UNIV_RANK(RET(63))>=80 AND UNIV_RANK(RET(126))>=80 AND C>EMA20>EMA50 AND RSI14>60 AND ADX>25"),
], exit_l="EX_SWING_L")

# ---- Moving average -------------------------------------------------------
def fake_bd(ma):
    return f"L<{ma} AND C>{ma} AND C>O AND C1>{ma}1 AND C2>{ma}2 AND C3>{ma}3 AND {ma}>{ma}5 (rising)"


def bounce(ma):
    return f"Last 5 closes >{ma} AND L<={ma}*1.005 AND C>{ma} AND C>O AND {ma}>{ma}5 (rising)"


def fake_bo(ma):
    return f"H>{ma} AND C<{ma} AND C<O AND C1<{ma}1 AND C2<{ma}2 AND C3<{ma}3 AND {ma}<{ma}5 (falling)"


def reject(ma):
    return f"Last 5 closes <{ma} AND H>={ma}*0.995 AND C<{ma} AND C<O AND {ma}<{ma}5 (falling)"


add("MA", [
    ("M01", "15 EMA Fake Breakdown Strategy", "L", fake_bd("EMA15")),
    ("M02", "50 EMA Fake Breakdown Strategy", "L", fake_bd("EMA50")),
    ("M03", "100 SMA Fake Breakdown Strategy", "L", fake_bd("SMA100")),
    ("M04", "200 SMA Fake Breakdown Strategy", "L", fake_bd("SMA200")),
    ("M05", "Bullish 50 EMA Pin Bar Fake break Strategy", "L", "M02 rules AND BULL_PINBAR"),
    ("M06", "20 EMA Support Bounce Strategy", "L", bounce("EMA20")),
    ("M07", "50 EMA Support Bounce Strategy", "L", bounce("EMA50")),
    ("M08", "100 SMA Support Bounce Strategy", "L", bounce("SMA100")),
    ("M09", "200 SMA Support Bounce Strategy", "L", bounce("SMA200")),
    ("M10", "15 EMA Fake Breakout Strategy", "S", fake_bo("EMA15")),
    ("M11", "50 EMA Fake Breakout Strategy", "S", fake_bo("EMA50")),
    ("M12", "100 EMA Fake Breakout Strategy", "S", fake_bo("EMA100")),
    ("M13", "200 SMA Fake Breakout Strategy", "S", fake_bo("SMA200")),
    ("M14", "20 EMA Resistance Rejection Strategy", "S", reject("EMA20")),
    ("M15", "50 EMA Resistance Rejection Strategy", "S", reject("EMA50")),
    ("M16", "100 SMA Resistance Rejection Strategy", "S", reject("SMA100")),
    ("M17", "200 SMA Resistance Rejection Strategy", "S", reject("SMA200")),
    ("M18", "20 and 50 SMA Bullish Convergence Strategy", "L", "SMA20<SMA50 AND gap=(SMA50-SMA20)/C shrinking 5 bars in a row AND gap<1% AND C>SMA20 (golden cross approaching)", {"sig": "watch"}),
    ("M19", "20 and 50 SMA Bearish Convergence Strategy", "S", "SMA20>SMA50 AND gap=(SMA20-SMA50)/C shrinking 5 bars in a row AND gap<1% AND C<SMA20 (death cross approaching)", {"sig": "watch"}),
    ("M20", "20 and 50 SMA Bullish Divergence Strategy", "L", "SMA20>SMA50 AND gap=(SMA20-SMA50)/C widening 5 bars in a row AND C>SMA20 (uptrend accelerating)"),
    ("M21", "20 and 50 SMA Bearish Divergence Strategy", "S", "SMA20<SMA50 AND gap=(SMA50-SMA20)/C widening 5 bars in a row AND C<SMA20 (downtrend accelerating)"),
], exit_l="EX_MA_L", exit_s="EX_MA_S")

# ---- Scalping (3m entry, 15m trend) --------------------------------------
add("SCALP", [
    ("C01", "EMA Pullback Scalping Strategy", "L", "15m: EMA20>EMA50 ; 3m: L<=EMA20 AND C>EMA20 AND C>O"),
    ("C02", "Previous Day's High Breakout Strategy", "L", "5m: xab(C,PDH) AND VR>=1.5", {"tf": "5m"}),
    ("C03", "VWAP & Multi-Timeframe EMA Scalping Strategy", "L", "C>VWAP AND EMA9>EMA21 on 5m and 15m AND 3m xab(C,EMA9)"),
    ("C04", "Bullish Momentum Scalping Strategy", "L", "3 green 3m bars with rising closes AND RSI7>60 AND C>VWAP AND VR>=1.5"),
    ("C05", "Fake Breakdown Scalping Strategy", "L", "L<LLV(L,20) AND C>LLV(L,20) AND C>O (stop-hunt below recent low reclaimed)"),
    ("C06", "Heikin Ashi based Bullish Scalping Strategy", "L", "HA_C>HA_O AND HA_L==HA_O (no lower wick) AND previous 2 HA bars red AND C>EMA20"),
    ("C07", "Multi Timeframe Bullish Continuation Strategy", "L", "15m: C>EMA20 AND EMA20 rising ; 5m: C>EMA20 ; 3m: pullback of >=2 bars then C>H1"),
    ("C08", "5 EMA Crossing Above 20 EMA Scalping Strategy", "L", "xab(EMA5,EMA20) AND C>VWAP"),
    ("C09", "Stochastic Fast with Bullish MA Crossover Strategy", "L", "Fast STOCH xab(STK,STD) with STK<30 AND EMA9>EMA21"),
    ("C10", "Bullish Reversal Scalping Strategy", "L", "min(RSI7 over 3 bars)<25 AND (BULL_ENGULF OR HAMMER) AND C>O"),
    ("C11", "EMA Resistance Rejection Scalping Strategy", "S", "15m: EMA20<EMA50 ; 3m: H>=EMA20 AND C<EMA20 AND C<O"),
    ("C12", "Previous Day's Low Breakdown Strategy", "S", "5m: xbl(C,PDL) AND VR>=1.5", {"tf": "5m"}),
    ("C13", "VWAP & Multi-Timeframe EMA Bearish Scalping Strategy", "S", "C<VWAP AND EMA9<EMA21 on 5m and 15m AND 3m xbl(C,EMA9)"),
    ("C14", "Bearish Momentum Scalping Strategy", "S", "3 red 3m bars with falling closes AND RSI7<40 AND C<VWAP AND VR>=1.5"),
    ("C15", "Fake Breakout Scalping Strategy", "S", "H>HHV(H,20) AND C<HHV(H,20) AND C<O (stop-hunt above recent high rejected)"),
    ("C16", "Heikin Ashi based Bearish Scalping Strategy", "S", "HA_C<HA_O AND HA_H==HA_O (no upper wick) AND previous 2 HA bars green AND C<EMA20"),
    ("C17", "Multi Timeframe Bearish Continuation Strategy", "S", "15m: C<EMA20 AND EMA20 falling ; 5m: C<EMA20 ; 3m: bounce of >=2 bars then C<L1"),
    ("C18", "5 EMA Crossing Below 20 EMA Scalping Strategy", "S", "xbl(EMA5,EMA20) AND C<VWAP"),
    ("C19", "Stochastic Fast with Bearish MA Crossover Strategy", "S", "Fast STOCH xbl(STK,STD) with STK>70 AND EMA9<EMA21"),
    ("C20", "Bearish Reversal Scalping Strategy", "S", "max(RSI7 over 3 bars)>75 AND (BEAR_ENGULF OR SHOOTING_STAR) AND C<O"),
], exit_l="EX_SCALP_L", exit_s="EX_SCALP_S", tf="3m", needs="ohlcv_i")

# ---- Intraday (15m unless noted) -----------------------------------------
add("INTRA", [
    ("I01", "VWAP Intraday Strategy with MA Confirmation", "L", "xab(C,VWAP) AND EMA20>EMA50 AND C>O"),
    ("I02", "RSI Multi Timeframe Intraday Strategy", "L", "RSI14 5m>60 AND RSI14 15m>60 AND RSI14 60m>55 AND C>VWAP"),
    ("I03", "9 & 21 EMA Crossover Intraday Strategy", "L", "xab(EMA9,EMA21) AND C>VWAP"),
    ("I04", "Heikin Ashi EMA Crossover Intraday Strategy", "L", "xab(HA_C,EMA20) AND HA_L==HA_O"),
    ("I05", "Open Equals Low Intraday Momentum Strategy", "L", "Day O==day L (tol 0.1%) at 09:30 AND C>VWAP ; trigger xab(C,ORH)", {"tf": "5m"}),
    ("I06", "Supertrend with RSI Confirmation Intraday Strategy", "L", "ST_DIR flips +1 AND RSI14>55"),
    ("I07", "VWAP Bullish Momentum Intraday Strategy", "L", "All closes since 09:30 >VWAP AND C>day O AND day RET>=1% AND VR>=1.5"),
    ("I08", "Stochastic Slow Bullish Intraday Strategy", "L", "xab(STK,STD) slow with STK<20 AND C>EMA50"),
    ("I09", "Parabolic SAR Bullish Crossover Intraday Strategy", "L", "PSAR flip_up AND C>VWAP"),
    ("I10", "VWAP Rejection with MA Confirmation Strategy", "S", "xbl(C,VWAP) AND EMA20<EMA50 AND C<O"),
    ("I11", "RSI Multi-Timeframe Bearish Momentum Strategy", "S", "RSI14 5m<40 AND RSI14 15m<40 AND RSI14 60m<45 AND C<VWAP"),
    ("I12", "9 & 21 EMA Bearish Crossover Strategy", "S", "xbl(EMA9,EMA21) AND C<VWAP"),
    ("I13", "Heikin Ashi EMA Breakdown Stocks Strategy", "S", "xbl(HA_C,EMA20) AND HA_H==HA_O"),
    ("I14", "Open Equals High Intraday Momentum Strategy", "S", "Day O==day H (tol 0.1%) at 09:30 AND C<VWAP ; trigger xbl(C,ORL)", {"tf": "5m"}),
    ("I15", "Supertrend with RSI Short Momentum Strategy", "S", "ST_DIR flips -1 AND RSI14<45"),
    ("I16", "VWAP Bearish Momentum Intraday Strategy", "S", "All closes since 09:30 <VWAP AND C<day O AND day RET<=-1% AND VR>=1.5"),
    ("I17", "Stochastic Slow Bearish Intraday Strategy", "S", "xbl(STK,STD) slow with STK>80 AND C<EMA50"),
    ("I18", "Parabolic SAR Bearish Crossover Intraday Strategy", "S", "PSAR flip_down AND C<VWAP"),
    ("I19", "Gap & Go Strategy", "L", "GAP>=1.5% AND first 5m bar green AND first-bar VR>=2 ; trigger xab(C,first 5m high) before 10:15", {"tf": "5m"}),
    ("I20", "Gap Down & Immediate Reversal", "L", "GAP<=-1.5% AND first 15m bar green AND trigger xab(C,ORH) before 10:30 ; stop at day low", {"tf": "5m"}),
], exit_l="EX_INTRA_L", exit_s="EX_INTRA_S", tf="15m", needs="ohlcv_i")

# ---- Breakout & breakdown -------------------------------------------------
add("BOBD", [
    ("D01", "Short Term Momentum Breakouts", "L", "Same as P07", {"dup": "P07"}),
    ("D02", "Daily Potential Breakout Stocks", "L", "near(C,HHV(H,20),2) AND ATR14<ATR14 20 bars ago AND C>EMA20", {"exit": "WATCH", "sig": "watch"}),
    ("D03", "Daily Supertrend Breakout with RSI Signal", "L", "Same as T01", {"dup": "T01"}),
    ("D04", "15 Minute Breakout Stocks", "L", "5m: xab(C,ORH) after 09:30 AND VR>=1.5 AND C>VWAP", {"tf": "5m", "needs": "ohlcv_i", "exit": "EX_INTRA_L"}),
    ("D05", "Range Breakout Stocks", "L", "Same as P08 without volume filter", {"dup": "P08"}),
    ("D06", "1 Week High Breakout", "L", "C>HHV(H,5) AND C>EMA20 AND VR>=1.2"),
    ("D07", "Daily Breakouts with Moving Average & MACD Signal", "L", "C>HHV(H,20) AND C>EMA20>EMA50 AND MACD>SIG AND MACD>0"),
    ("D08", "3 Months Range Breakout with ADX Indicator", "L", "C>HHV(H,63) AND ADX>20 AND ADX>ADX5 (trend starting) AND PDI>MDI"),
    ("D09", "High Low Range Breakout", "L", "Previous bar is NR7 (narrowest range of 7) AND C>H1 AND VR>=1.2"),
    ("D10", "Daily PSAR Breakout with Volume Confirmation", "L", "PSAR flip_up today AND VR>=1.5"),
    ("D11", "Swing High Breakout", "L", "xab(C,latest SWH) AND VR>=1.2"),
    ("D12", "Daily Breakout Stocks with Volume Confirmation", "L", "C>HHV(H,20) AND VR>=2.0 AND CL>=0.7"),
    ("D13", "Three Months Breakout Stocks", "L", "Same as P06", {"dup": "P06"}),
    ("D14", "Breakout & Taken Support Stocks", "L", "Level BL=HHV(H,20) broken 3-10 bars ago ; since then L<=BL*1.01 AND today C>BL AND C>O (retest held)"),
    ("D15", "One Month Fake Breakdown Stocks", "L", "L<LLV(L,21) within 3 AND now C>that LLV level AND C>O", {"exit": "EX_MA_L"}),
    ("D16", "Short Term Bearish Momentum Stocks", "S", "Same as P12", {"dup": "P12"}),
    ("D17", "Daily Potential Breakdown Stocks", "S", "C within 2% above LLV(L,20) AND ATR14<ATR14 20 bars ago AND C<EMA20", {"exit": "WATCH", "sig": "watch"}),
    ("D18", "Daily Supertrend Breakdown with RSI Signal", "S", "xbl(C,ST) within 1 (ST_DIR flip -1) AND RSI14<45"),
    ("D19", "15 Minute Breakdown Stocks", "S", "5m: xbl(C,ORL) after 09:30 AND VR>=1.5 AND C<VWAP", {"tf": "5m", "needs": "ohlcv_i", "exit": "EX_INTRA_S"}),
    ("D20", "Range Breakdown Stocks", "S", "Same as P13 without volume filter", {"dup": "P13"}),
    ("D21", "1 Week Low Breakdown", "S", "C<LLV(L,5) AND C<EMA20 AND VR>=1.2"),
    ("D22", "Daily Breakdowns with Moving Average & MACD Signal", "S", "C<LLV(L,20) AND C<EMA20<EMA50 AND MACD<SIG AND MACD<0"),
    ("D23", "3 Months Range Breakdown with ADX Indicator", "S", "C<LLV(L,63) AND ADX>20 AND ADX>ADX5 AND MDI>PDI"),
    ("D24", "High Low Range Breakdown", "S", "Previous bar is NR7 AND C<L1 AND VR>=1.2"),
    ("D25", "Daily PSAR Breakdown with Volume Confirmation", "S", "PSAR flip_down today AND VR>=1.5"),
    ("D26", "Swing Low Breakdown", "S", "xbl(C,latest SWL) AND VR>=1.2"),
    ("D27", "Daily Breakdown Stocks with Volume Confirmation", "S", "C<LLV(L,20) AND VR>=2.0 AND CL<=0.3"),
    ("D28", "Three Months Breakdown Stocks", "S", "Same as P11", {"dup": "P11"}),
    ("D29", "Breakdown & Taken Resistance Stocks", "S", "Level BL=LLV(L,20) broken 3-10 bars ago ; since then H>=BL*0.99 AND today C<BL AND C<O (retest failed)"),
    ("D30", "One Month Fake Breakout Stocks", "S", "H>HHV(H,21) within 3 AND now C<that HHV level AND C<O", {"exit": "EX_MA_S"}),
    ("D31", "Potential Swing High Breakout with Tech Strength", "L", "near(C,latest SWH,3) AND C>EMA20>EMA50 AND RSI14 55-70 AND ADX>20", {"exit": "WATCH", "sig": "watch"}),
    ("D32", "Potential Breakout Stocks in a Rising Price Trend", "L", "near(C,HHV(H,20),3) AND SMA50>SMA50 10 bars ago AND last 2 SWL rising", {"exit": "WATCH", "sig": "watch"}),
    ("D33", "Potential Breakout Strategy with RSI", "L", "near(C,HHV(H,20),3) AND RSI14 55-68 AND RSI14>RSI14_1", {"exit": "WATCH", "sig": "watch"}),
    ("D34", "Potential Breakout Stocks with Price Gain", "L", "near(C,HHV(H,20),2) AND RET(1)>=1.5%", {"exit": "WATCH", "sig": "watch"}),
    ("D35", "Potential Breakout Strategy with Williams %R", "L", "near(C,HHV(H,20),3) AND xab(WR14,-20) within 2", {"exit": "WATCH", "sig": "watch"}),
], exit_l="EX_BO_L", exit_s="EX_BO_S")

# ---- Swing ----------------------------------------------------------------
add("SWING", [
    ("W01", "MACD Bullish Crossover and Volume Strategy", "L", "xab(MACD,SIG) AND VR>=1.5"),
    ("W02", "Positive Momentum Stocks", "L", "C>EMA20>EMA50 AND RET(21)>5% AND RSI14 55-70 AND C>C5"),
    ("W03", "EMA & RSI Positive Momentum Strategy", "L", "EMA9>EMA21 AND xab(RSI14,55) within 2"),
    ("W04", "Multi-EMA Breakout Strategy", "L", "C>max(EMA20,EMA50,EMA100,EMA200) AND C1<=max of those 4 on previous bar"),
    ("W05", "ADX & RSI Momentum Strategy", "L", "ADX>25 AND PDI>MDI AND RSI14>60"),
    ("W06", "MACD & Supertrend Bullish Momentum Strategy", "L", "ST_DIR=+1 AND xab(MACD,SIG) within 3 AND MACD>0"),
    ("W07", "Bullish Breakout With MACD & Volume Confirmation", "L", "C>HHV(H,20) AND MACD>SIG AND VR>=1.5"),
    ("W08", "RSI & TEMA Momentum Breakout Strategy", "L", "xab(C,TEMA20) within 2 AND RSI14>55 AND RSI14>RSI14_1 AND C>HHV(H,10)"),
    ("W09", "RSI (Fast) 30 Crossover Bullish Reversal Strategy", "L", "xab(RSI5,30) AND C>SMA200 (dip in uptrend)"),
    ("W10", "Pivot & RSI Bullish Breakout Strategy", "L", "xab(C,weekly R1) AND RSI14>60"),
    ("W11", "Bullish Stocks for Swing Trading Strategy", "L", "C>EMA20>EMA50>EMA200 AND RSI14 50-70 AND ADX>20 AND C>=HHV(H,250)*0.95"),
    ("W12", "52-Week High Bullish Swing Strategy", "L", "C>HHV(H,250) AND VR>=1.5"),
    ("W13", "Bullish Stocks with ADX Trend Confirmation", "L", "xab(ADX,25) AND PDI>MDI AND C>EMA50"),
    ("W14", "MACD Bearish Crossover with Volume Confirmation", "S", "xbl(MACD,SIG) AND VR>=1.5"),
    ("W15", "Bearish Momentum Stocks", "S", "C<EMA20<EMA50 AND RET(21)<-5% AND RSI14 30-45 AND C<C5"),
    ("W16", "EMA & RSI Bearish Momentum Stocks", "S", "EMA9<EMA21 AND xbl(RSI14,45) within 2"),
    ("W17", "Multi-EMA Breakdown Stocks", "S", "C<min(EMA20,EMA50,EMA100,EMA200) AND C1>=min of those 4 on previous bar"),
    ("W18", "ADX & RSI Bearish Signal Stocks", "S", "ADX>25 AND MDI>PDI AND RSI14<40"),
    ("W19", "MACD & Supertrend Bearish Momentum Stocks", "S", "ST_DIR=-1 AND xbl(MACD,SIG) within 3 AND MACD<0"),
    ("W20", "MACD Breakdown Stocks with Volume", "S", "C<LLV(L,20) AND MACD<SIG AND VR>=1.5"),
    ("W21", "RSI & TEMA Momentum Breakdown Stocks", "S", "xbl(C,TEMA20) within 2 AND RSI14<45 AND RSI14<RSI14_1 AND C<LLV(L,10)"),
    ("W22", "RSI (Fast) Double Top Stocks", "S", "RSI5 made 2 peaks >70 within 20 bars, 2nd peak lower AND price 2nd high within 1% of 1st AND xbl(RSI5,70) AND C<C1"),
    ("W23", "Pivot Breakdown with RSI Signal", "S", "xbl(C,weekly S1) AND RSI14<40"),
    ("W24", "Bearish Stocks for Swing Trading Strategy", "S", "C<EMA20<EMA50<EMA200 AND RSI14 30-50 AND ADX>20 AND C<=LLV(L,250)*1.05"),
    ("W25", "52-Week Low Bearish Swing Strategy", "S", "C<LLV(L,250) AND VR>=1.5"),
    ("W26", "Bearish Stocks with ADX Trend Confirmation", "S", "xab(ADX,25) AND MDI>PDI AND C<EMA50"),
], exit_l="EX_SWING_L", exit_s="EX_SWING_S")

# ---- Positional (fundamentals) -------------------------------------------
add("POS", [
    ("F01", "High Profitability Low Debt Stocks", "L", "ROE>18 AND ROCE>18 AND D/E<0.3 AND OPM>15 AND MCAP>1000cr AND C>SMA200"),
    ("F02", "Strong Trend Stocks with Low PEG & High ROE", "L", "PEG<1 AND ROE>15 AND C>EMA50>EMA200 AND ADX>20"),
    ("F03", "High PE Growth Stocks Above 100 EMA", "L", "PE>40 AND EPS CAGR 3y>20 AND Sales CAGR 3y>15 AND C>EMA100"),
    ("F04", "Stable Stocks with High EPS & ROCE", "L", "EPS CAGR 5y>12 AND EPS up in each of last 3 years AND ROCE>15 for 3 years AND C>SMA200"),
    ("F05", "High ROE & Low Debt Stocks with EMA Confirmation", "L", "ROE>15 AND D/E<0.5 AND C>EMA50>EMA200"),
    ("F06", "Long-Term Downtrend Positional Strategy", "S", "C<SMA200 AND SMA50<SMA200 AND SMA200<SMA200 20 bars ago AND RET(250)<-20%"),
    ("F07", "EMA Breakdown & Trend Strength Positional Strategy", "S", "xbl(C,EMA100) within 5 AND ADX>25 AND MDI>PDI"),
    ("F08", "Bearish Valuation & Downtrend Strategy", "S", "(PE>60 OR PE>2*industry PE) AND EPS growth 1y<0 AND C<EMA50<EMA200"),
    ("F09", "High Risk Stocks with Falling EPS & ROCE Strategy", "S", "EPS down 2 years in a row AND ROCE<10 AND ROCE<last year AND D/E>1 AND C<SMA200"),
    ("F10", "Low ROE & High Debt Stocks with EMA Confirmation", "S", "ROE<8 AND D/E>1.5 AND C<EMA50<EMA200"),
], exit_l="EX_POS_L", exit_s="EX_POS_S", needs="ohlcv_d+fund")

BUILD_PLAN = [
    (1, "Data: bars + history", "core.py tables; sources.prices() saves 1m bars; history_backfill collector (2y daily). Check: desk.py collect prices/history_backfill fills bars and daily"),
    (2, "Indicators", "desk/indicators.py in pandas/numpy; unit tests against known values"),
    (3, "Helpers", "HHV LLV xab xbl within near CL VR RET swing pivots NR7 candles zones in indicators.py"),
    (4, "Strategies", "desk/strategies.py: 184 functions (7 dup_of reuse); TOON loader; synthetic-series test per strategy"),
    (5, "Scanner loop", "desk/scanner.py + scan_loop thread; category schedules; signals table with dedupe key; provisional flag until close"),
    (6, "Volume page", "volume_table() + page('volume') + Volume view in app.js"),
    (7, "Scanner page", "page('scanner') + view with filters, strategy on/off/star, Make plan -> plans idea"),
    (8, "Breakout chart", "page('chart') returns bars, MAs, levels, signal markers; SVG renderer in app.js on the stock page"),
    (9, "Export", "signals in server.EXPORTS (CSV, opens in Excel). xlsx only if openpyxl is added later"),
    (10, "Alerts", "Starred strategies -> engine.alert(kind='signal') -> existing Windows/ntfy notify; exclude from hourly trigger"),
    (11, "Backtester", "desk.py backtest <id|all>: replay on daily history and 7 days of 1m bars with costs (0.1 percent delivery, 0.03 percent intraday + slippage); results table on the Scanner page"),
    (12, "Optional", "bhav_deep market-wide scan; fundamentals CSV import to switch on POS and T18; analyst.py signal summary"),
]

# --------------------------------------------------------------------------
# Validate and write
# --------------------------------------------------------------------------
cnt = Counter(r[1] for r in S)
expected = {c[0]: c[2] for c in CATEGORIES}
assert cnt == expected, (cnt, expected)
assert len(S) == 191, len(S)
ids = [r[0] for r in S]
assert len(ids) == len(set(ids)), "duplicate ids"
exit_ids = {e[0] for e in EXITS}
for r in S:
    assert r[6] in exit_ids, r
    assert r[8] == "none" or r[8] in ids, r

out = ["# NSE live strategy scanner - implementation spec (TOON v3 format)",
       "# Strategy names: TopStockResearch. Rules: standard TA definitions, not TSR's paywalled conditions.",
       ""]
obj("meta", META, out)
table("notation", ["symbol", "meaning"], NOTATION, out)
table("params", ["key", "value", "note"], PARAMS, out)
def _impl(s):
    return " ".join(f"{t[3:]}()" if t.startswith("ta.") else t for t in s.split())


table("indicators", ["id", "definition", "desk_indicators_fn", "talib_reference"],
      [(a, b, _impl(c), d) for a, b, c, d in INDICATORS], out)
table("candles", ["id", "side", "rule", "talib"], CANDLES, out)
table("volume_metrics", ["id", "definition", "source"], VOLUME_METRICS, out)
table("data_feeds", ["id", "provides", "used_for", "notes"], DATA_FEEDS, out)
table("exits", ["id", "entry", "stop", "target", "time_exit"], EXITS, out)
table("categories", ["id", "name", "count", "timeframe", "scan_when", "exit"], CATEGORIES, out)
table("strategies", ["id", "cat", "name", "side", "tf", "entry", "exit", "needs", "dup_of", "signal"], S, out)
table("integration_files", ["file", "change", "what"], INTEGRATION_FILES, out)
table("db_tables", ["table", "columns", "note"], DB_TABLES, out)
table("dashboard_pages", ["page", "contents"], DASHBOARD_PAGES, out)
table("watchlist_fit", ["symbols", "strategies", "note"], WATCHLIST_FIT, out)
table("coordination", ["topic", "note"], COORDINATION, out)
table("build_plan", ["step", "module", "detail"], BUILD_PLAN, out)

path = Path(__file__).with_name("strategies.toon")
path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
dups = sum(1 for r in S if r[8] != "none")
watch = sum(1 for r in S if r[9] == "watch")
print(f"wrote {path} : {len(S)} strategies, {dups} duplicates, {len(S)-dups} distinct, {watch} watch-only")
print(dict(cnt))

