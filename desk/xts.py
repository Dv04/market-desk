"""Marwadi XTS market-data client (Symphony's XTS API). Quotes only: it never places or touches an order.

Contract used, from Symphony's own OpenAPI file (symphonyfintech.com/marketdata/doc/data.json) and its Python SDK
(github.com/symphonyfintech/xts-pythonclient-api-sdk, Connect.py), both read on 9 Dec 2026:
  POST {root}/apimarketdata/auth/login          {appKey, secretKey, source} -> result.token
  POST {root}/apimarketdata/instruments/master  {exchangeSegmentList: ["NSECM"]} -> result: pipe and line separated text
  POST {root}/apimarketdata/instruments/quotes  {instruments: [{exchangeSegment, exchangeInstrumentID}], xtsMessageCode: 1501,
                                                 publishFormat: "JSON"} -> result.listQuotes: JSON strings with Touchline
  every call after login sends the token in the `Authorization` header; an expired token answers 400 "Invalid Token".
Segments: NSECM 1, NSEFO 2, NSECD 3, BSECM 11, BSEFO 12, MCXFO 51.

The keys come from Windows Credential Manager (setup_keys.py, "Add Marwadi API keys.cmd") or, for tests and other
machines, the MARKET_DESK_XTS_APP_KEY / _SECRET_KEY / _BASE_URL environment variables. With no keys every function
here does nothing, so Yahoo stays the only price source until Marwadi enables the API.

Not checked against Marwadi's own server (the keys come from them): the root address, how fast it answers, and the
futures rows of the master file (the OpenAPI file's header and example for futures rows disagree, so those are matched
by their content, not their position)."""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from . import core, sources

SEGMENTS = {"NSECM": 1, "NSEFO": 2, "NSECD": 3, "BSECM": 11, "BSEFO": 12, "MCXFO": 51}
TOUCHLINE = 1501
BATCH = 50          # instruments per quotes call; the API's own limit is not published, 50 is its subscription cap
SOURCE = "WEBAPI"   # the SDK's documented value for `source`
FIELDS = ("app_key", "secret_key", "base_url")
LOCAL = re.compile(r"http://(127\.0\.0\.1|localhost)(:\d+)?$")

_lock = threading.Lock()
_token: dict = {"value": None, "at": 0.0}


class XtsError(OSError):
    pass


def credentials() -> dict | None:
    """The three saved values, or None while any is missing or the address is not https (local test servers excepted)."""
    found = {name: os.environ.get("MARKET_DESK_XTS_" + name.upper()) for name in FIELDS}
    if not all(found.values()):
        try:
            import secrets_store  # Windows Credential Manager; importing it fails elsewhere
            found = {name: secrets_store.load(name) for name in FIELDS}
        except Exception:
            return None
    if not all(found.values()):
        return None
    base = found["base_url"].strip().rstrip("/")
    if base.lower().endswith("/apimarketdata"):
        base = base[: -len("/apimarketdata")]
    if not (base.lower().startswith("https://") or LOCAL.fullmatch(base)):
        return None
    return {**found, "base_url": base}


def configured() -> bool:
    return credentials() is not None


def _post(creds: dict, path: str, body: dict, token: str | None = None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json", "User-Agent": sources.AGENT}
    if token:
        headers["Authorization"] = token
    request = urllib.request.Request(creds["base_url"] + "/apimarketdata" + path, data=json.dumps(body).encode(),
                                     headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, json.loads(response.read(30_000_000))
    except urllib.error.HTTPError as error:
        try:
            return error.code, json.loads(error.read(1_000_000))
        except ValueError:
            raise XtsError(f"XTS answered {error.code} with a body that is not JSON") from None


def login(creds: dict) -> str:
    status, out = _post(creds, "/auth/login", {"appKey": creds["app_key"], "secretKey": creds["secret_key"],
                                               "source": SOURCE})
    token = (out.get("result") or {}).get("token") if status == 200 else None
    if not token:
        raise XtsError(f"XTS login refused: {out.get('description', status)}")
    with _lock:
        _token.update(value=token, at=time.time())
    return token


def call(creds: dict, path: str, body: dict) -> dict:
    """One authenticated call. Logs in first if needed and once more if the token has expired."""
    for attempt in (1, 2):
        token = _token["value"] or login(creds)
        status, out = _post(creds, path, body, token)
        if status == 400 and out.get("description") == "Invalid Token" and attempt == 1:
            with _lock:
                _token["value"] = None
            continue
        if status != 200 or out.get("type") == "error":
            raise XtsError(f"XTS {path}: {out.get('description', status)}")
        return out
    raise XtsError(f"XTS {path}: token refused twice")


# ---------------------------------------------------------------------------
# instrument ids
# ---------------------------------------------------------------------------
def parse_master(text: str, segment: str) -> dict[str, int]:
    """NSECM / BSECM rows: Segment|ID|InstrumentType|Name|Description|Series|... -> {symbol: id}, the EQ series first."""
    found: dict[str, tuple[int, int]] = {}
    for line in text.splitlines():
        cells = line.split("|")
        if len(cells) < 6 or cells[0] != segment or not cells[1].isdigit():
            continue
        name, series = cells[3].strip().upper(), cells[5].strip().upper()
        rank = 0 if series == "EQ" else 1
        if name and (name not in found or rank < found[name][1]):
            found[name] = (int(cells[1]), rank)
    return {name: ident for name, (ident, _) in found.items()}


def parse_futures(text: str, segment: str, today: str) -> dict[str, int]:
    """Nearest unexpired future per underlying. Rows are matched by content: an ISO expiry date, a series that
    starts with FUT, and the underlying's name in one of the first cells."""
    best: dict[str, tuple[str, int]] = {}
    for line in text.splitlines():
        cells = line.split("|")
        if len(cells) < 8 or cells[0] != segment or not cells[1].isdigit():
            continue
        series = next((c for c in cells[2:7] if c.upper().startswith("FUT")), None)
        expiry = next((c[:10] for c in cells if re.fullmatch(r"\d{4}-\d{2}-\d{2}T.*", c)), None)
        if not series or not expiry or expiry < today:
            continue
        for name in {c.strip().upper() for c in cells[2:5] if c.strip() and not c.upper().startswith("FUT")}:
            if name not in best or expiry < best[name][0]:
                best[name] = (expiry, int(cells[1]))
    return {name: ident for name, (_, ident) in best.items()}


def master(creds: dict, now: float | None = None) -> dict:
    """{"day", "nse": {symbol: id}, "mcx": {underlying: id}} from the daily master file, cached for the day."""
    today = core.now_ist(now).strftime("%Y-%m-%d")
    cached = core.kv_get("xts_master")
    wants_mcx = bool(core.config().get("xts_mcx"))
    if cached and cached.get("day") == today and (cached.get("mcx_loaded") or not wants_mcx):
        return cached
    segments = ["NSECM"] + (["MCXFO"] if wants_mcx else [])
    out = call(creds, "/instruments/master", {"exchangeSegmentList": segments})
    text = out.get("result") or ""
    if not isinstance(text, str) or "|" not in text:
        raise XtsError("XTS master file came back empty")
    fresh = {"day": today, "nse": parse_master(text, "NSECM"), "mcx": parse_futures(text, "MCXFO", today),
             "mcx_loaded": wants_mcx}
    core.kv_set("xts_master", fresh)
    return fresh


# ---------------------------------------------------------------------------
# quotes
# ---------------------------------------------------------------------------
def wanted(ids: dict) -> dict[tuple[int, int], str]:
    """{(segment, instrument id): our symbol} for the watchlist stocks the master knows, plus configured MCX futures."""
    out = {}
    for stock in core.watch_symbols():
        code = (stock.get("nse") or "").upper()
        if code in ids["nse"]:
            out[(SEGMENTS["NSECM"], ids["nse"][code])] = stock["symbol"]
    for symbol, underlying in (core.config().get("xts_mcx") or {}).items():
        if underlying.upper() in ids["mcx"]:
            out[(SEGMENTS["MCXFO"], ids["mcx"][underlying.upper()])] = symbol
    return out


def _num(value) -> float | None:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def parse_quote(item) -> dict | None:
    """One listQuotes entry (a JSON string, or already an object) -> flat figures, or None without a last price."""
    try:
        data = json.loads(item) if isinstance(item, str) else item
        line = data["Touchline"]
        ltp = _num(line["LastTradedPrice"])
        key = (int(data["ExchangeSegment"]), int(data["ExchangeInstrumentID"]))
    except (ValueError, KeyError, TypeError):
        return None
    if not ltp or ltp <= 0:
        return None
    bid, ask = line.get("BidInfo") or {}, line.get("AskInfo") or {}
    return {"key": key, "ltp": ltp, "change_pct": _num(line.get("PercentChange")), "bid": _num(bid.get("Price")),
            "bid_qty": _num(bid.get("Size")), "ask": _num(ask.get("Price")), "ask_qty": _num(ask.get("Size")),
            "buy_qty": _num(line.get("TotalBuyQuantity")), "sell_qty": _num(line.get("TotalSellQuantity")),
            "volume": _num(line.get("TotalTradedQuantity")), "open": _num(line.get("Open")),
            "high": _num(line.get("High")), "low": _num(line.get("Low")), "close": _num(line.get("Close"))}


def active(now: float | None = None) -> bool:
    """Quotes are worth fetching from 08:55 to 15:45 on a trading day (the cash session is 09:15 to 15:30)."""
    clock = core.now_ist(now)
    return core.trading_day(clock) and (8, 55) <= (clock.hour, clock.minute) <= (15, 45)


def prices(now: float | None = None, force: bool = False) -> int:
    """The collector: last price, day change and touchline of every mapped symbol, saved as quotes from Marwadi XTS.
    A quote saved here wins over Yahoo's when it is newer (save_quote keeps the latest). Returns how many were saved."""
    creds = credentials()
    if not creds or not (force or active(now)):
        return 0
    stamp = time.time() if now is None else now
    ids = master(creds, stamp)
    targets = wanted(ids)
    names = list(targets)
    saved = 0
    for start in range(0, len(names), BATCH):
        batch = names[start:start + BATCH]
        out = call(creds, "/instruments/quotes", {
            "instruments": [{"exchangeSegment": seg, "exchangeInstrumentID": ident} for seg, ident in batch],
            "xtsMessageCode": TOUCHLINE, "publishFormat": "JSON"})
        listed = (out.get("result") or {}).get("listQuotes") or []
        for item in listed if isinstance(listed, list) else [listed]:
            quote = parse_quote(item)
            if not quote or quote["key"] not in targets:
                continue
            symbol = targets[quote["key"]]
            sources.save_quote(symbol, quote["ltp"], None if quote["change_pct"] is None else round(quote["change_pct"], 2),
                               stamp, "Marwadi XTS")
            core.run("INSERT OR REPLACE INTO touchline (symbol, ts, ltp, bid, bid_qty, ask, ask_qty, buy_qty, sell_qty, "
                     "volume, open, high, low, close) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", symbol, stamp, quote["ltp"],
                     quote["bid"], quote["bid_qty"], quote["ask"], quote["ask_qty"], quote["buy_qty"], quote["sell_qty"],
                     quote["volume"], quote["open"], quote["high"], quote["low"], quote["close"])
            saved += 1
    if names and not saved:
        raise XtsError("XTS returned no usable quotes")
    return saved


def check() -> list[str]:
    """What `desk.py xts-check` prints: each step of the first live run, so a wrong address or key shows plainly."""
    creds = credentials()
    if not creds:
        return ["No keys saved (or the address is not https). Run 'Add Marwadi API keys.cmd' first."]
    lines = []
    try:
        login(creds)
        lines.append("login ok")
        ids = master(creds)
        lines.append(f"master ok: {len(ids['nse'])} NSE cash instruments, {len(ids['mcx'])} MCX futures")
        targets = wanted(ids)
        lines.append(f"{len(targets)} of {len(core.watch_symbols())} watchlist stocks found in the master")
        lines.append(f"quotes ok: {prices(force=True)} saved")
        for row in core.rows("SELECT * FROM touchline ORDER BY symbol LIMIT 3"):
            lines.append(f"  {row['symbol']} last {row['ltp']} buy qty {row['buy_qty']} sell qty {row['sell_qty']}")
    except Exception as error:
        lines.append(f"FAILED: {type(error).__name__}: {error}")
    return lines
