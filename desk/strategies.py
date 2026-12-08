"""The 191 screener rules (184 distinct; 7 are duplicates) as boolean Series over every bar.

Rules follow strategies/strategies.toon. Names come from TopStockResearch menus; the conditions are standard
technical-analysis definitions written for this desk, not TopStockResearch's own (those are not public).
A rule returns True on each bar where it fires: the live scan reads the last closed bar, backtests read them all.
"""
import math

import numpy as np
import pandas as pd

from . import indicators as ta
from .indicators import between, falling, hhv, llv, rising, streak, within, xab, xbl

TF_MINUTES = {"1m": 1, "3m": 3, "5m": 5, "15m": 15, "60m": 60}


class K:
    """Bars of one symbol on one timeframe, with cached indicators and access to its other timeframes."""

    def __init__(self, bars: pd.DataFrame, tf: str, store: dict | None = None, fund: dict | None = None,
                 ranks: dict | None = None):
        self.bars, self.tf = bars, tf
        self.o, self.h, self.l, self.c, self.v = (bars[x].astype(float) for x in ("open", "high", "low", "close",
                                                                                     "volume"))
        self.idx = bars.index
        self.store = store if store is not None else {}
        self.store.setdefault(tf, self)
        self.fund = fund or {}
        self.ranks = ranks or {}
        self._cache: dict = {}

    def _m(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    @property
    def intraday(self) -> bool:
        return self.tf in TF_MINUTES

    def s(self, value) -> pd.Series:
        return pd.Series(value, self.idx)

    # ---- price shapes ---------------------------------------------------
    def p(self, s, n=1):
        return s.shift(n)

    @property
    def body(self):
        return self._m("body", lambda: (self.c - self.o).abs())

    @property
    def rng(self):
        return self._m("rng", lambda: self.h - self.l)

    @property
    def cl(self):
        return self._m("cl", lambda: (self.c - self.l) / self.rng.replace(0, np.nan))

    def ret(self, n=1):
        return self._m(("ret", n), lambda: self.c / self.c.shift(n) - 1)

    def green(self):
        return self.c > self.o

    def red(self):
        return self.c < self.o

    # ---- volume -----------------------------------------------------------
    def va(self, n=20):
        return self._m(("va", n), lambda: self.v.rolling(n, min_periods=n).mean().shift(1))

    def vr(self):
        """Volume ratio. Daily: vs the previous 20 days. Intraday: vs the same time slot on the previous 5 days."""
        def build():
            if not self.intraday:
                return self.v / self.va(20).replace(0, np.nan)
            slot = self.idx.strftime("%H:%M")
            usual = self.v.groupby(slot).transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
            return self.v / usual.replace(0, np.nan)
        return self._m("vr", build)

    # ---- indicators -------------------------------------------------------
    def ema(self, n, src=None):
        return self._m(("ema", n), lambda: ta.ema(self.c, n)) if src is None else ta.ema(src, n)

    def sma(self, n):
        return self._m(("sma", n), lambda: ta.sma(self.c, n))

    def wma(self, n):
        return self._m(("wma", n), lambda: ta.wma(self.c, n))

    def tema(self, n=20):
        return self._m(("tema", n), lambda: ta.tema(self.c, n))

    def rsi(self, n=14):
        return self._m(("rsi", n), lambda: ta.rsi(self.c, n))

    def macd(self):
        return self._m("macd", lambda: ta.macd(self.c))

    def atr(self, n=14):
        return self._m(("atr", n), lambda: ta.atr(self.h, self.l, self.c, n))

    def st(self):
        return self._m("st", lambda: ta.supertrend(self.h, self.l, self.c, 10, 3))

    def st_flip(self, up=True):
        d = self.st()[1]
        return (d == 1) & (d.shift(1) == -1) if up else (d == -1) & (d.shift(1) == 1)

    def bb(self):
        return self._m("bb", lambda: ta.bbands(self.c, 20, 2))

    def kc(self):
        return self._m("kc", lambda: ta.keltner(self.h, self.l, self.c, 20, 2, 10))

    def adx(self):
        return self._m("adx", lambda: ta.adx(self.h, self.l, self.c, 14))

    def psar(self):
        return self._m("psar", lambda: ta.psar(self.h, self.l))

    def psar_flip(self, up=True):
        d = self.psar()[1]
        return (d == 1) & (d.shift(1) == -1) if up else (d == -1) & (d.shift(1) == 1)

    def sto(self):
        return self._m("sto", lambda: ta.stoch(self.h, self.l, self.c, 14, 3, 3))

    def stof(self):
        return self._m("stof", lambda: ta.stoch(self.h, self.l, self.c, 5, 3, 1))

    def ao(self):
        return self._m("ao", lambda: ta.ao(self.h, self.l))

    def cci(self):
        return self._m("cci", lambda: ta.cci(self.h, self.l, self.c, 20))

    def mfi(self):
        return self._m("mfi", lambda: ta.mfi(self.h, self.l, self.c, self.v, 14))

    def aroon(self):
        return self._m("aroon", lambda: ta.aroon(self.h, self.l, 25))

    def uo(self):
        return self._m("uo", lambda: ta.uo(self.h, self.l, self.c))

    def wr(self):
        return self._m("wr", lambda: ta.willr(self.h, self.l, self.c, 14))

    def cmf(self):
        return self._m("cmf", lambda: ta.cmf(self.h, self.l, self.c, self.v, 20))

    def ichi(self):
        return self._m("ichi", lambda: ta.ichimoku(self.h, self.l, self.c))

    def ha(self):
        return self._m("ha", lambda: ta.heikin_ashi(self.o, self.h, self.l, self.c))

    def vwap(self):
        return self._m("vwap", lambda: ta.vwap(self.h, self.l, self.c, self.v))

    def piv(self):
        return self._m("piv", lambda: ta.fractals(self.h, self.l, 2))

    def cdl(self):
        return self._m("cdl", lambda: ta.candles(self.o, self.h, self.l, self.c, self.atr()))

    def any_bull(self):
        found = self.cdl()
        return pd.concat([found[n] for n in ta.BULL_CANDLES], axis=1).any(axis=1)

    def any_bear(self):
        found = self.cdl()
        return pd.concat([found[n] for n in ta.BEAR_CANDLES], axis=1).any(axis=1)

    def zone(self, kind):
        return self._m(("zone", kind), lambda: ta.zones(self.o, self.h, self.l, self.c, self.v, self.atr(), kind))

    # ---- sessions (intraday) ----------------------------------------------
    @property
    def day(self):
        return self._m("day", lambda: pd.Series(self.idx.date, self.idx))

    def clock(self):
        return self._m("clock", lambda: pd.Series(self.idx.hour * 60 + self.idx.minute, self.idx))

    def _daily(self):
        def build():
            frame = pd.DataFrame({"o": self.o, "h": self.h, "l": self.l, "c": self.c, "d": self.day})
            return frame.groupby("d").agg(o=("o", "first"), h=("h", "max"), l=("l", "min"), c=("c", "last"))
        return self._m("_daily", build)

    def prev_day(self, col):
        """Previous session's high/low/close mapped onto each intraday bar."""
        daily = self._daily()[col].shift(1)
        return self.day.map(daily)

    def day_open(self):
        return self.day.map(self._daily()["o"])

    def day_ret(self):
        return self.c / self.prev_day("c") - 1

    def gap(self):
        return self.day_open() / self.prev_day("c") - 1

    def opening_range(self, minutes=15):
        """High/low of 09:15 to 09:15+minutes, known only once that window has closed."""
        def build():
            start = 9 * 60 + 15
            inside = (self.clock() >= start) & (self.clock() < start + minutes)
            hi = self.h.where(inside).groupby(self.day).transform("max")
            lo = self.l.where(inside).groupby(self.day).transform("min")
            done = self.clock() + TF_MINUTES.get(self.tf, 1) > start + minutes
            return hi.where(done), lo.where(done)
        return self._m(("or", minutes), build)

    def first_bar(self):
        """The first bar of each session on this timeframe: (open, high, close, volume ratio vs earlier days)."""
        def build():
            g = pd.DataFrame({"o": self.o, "h": self.h, "c": self.c, "v": self.v}).groupby(self.day.values)
            first = g.first()
            usual = first["v"].shift(1).rolling(5, min_periods=2).mean()
            first["vr"] = first["v"] / usual.replace(0, np.nan)
            return first
        first = self._m("first", build)
        return {k: self.day.map(first[k]) for k in ("o", "h", "c", "vr")}

    # ---- other timeframes ---------------------------------------------------
    def other(self, tf: str) -> "K":
        if tf not in self.store:
            base = self.store.get("1m")
            if base is None:
                raise LookupError(f"no bars for {tf}")
            self.store[tf] = K(resample(base.bars, tf), tf, self.store, self.fund, self.ranks)
        return self.store[tf]

    def mtf(self, tf: str, series_fn) -> pd.Series:
        """A series from another timeframe placed on this one without look-ahead.
        Higher timeframe: value of the last COMPLETED bar. Lower timeframe: value at the end of this bar."""
        try:
            other = self.other(tf)
        except LookupError:
            return self.s(np.nan)
        series = series_fn(other)
        if isinstance(series, pd.Series) and series.dtype == bool:
            series = series.astype(float)
        mine, theirs = minutes(self.tf), minutes(tf)
        if theirs > mine:
            shifted = series.copy()
            shifted.index = shifted.index + pd.Timedelta(minutes=theirs)  # known when that bar closes
            out = shifted.reindex(self.idx.union(shifted.index)).ffill().reindex(self.idx)
        else:
            ends = series.copy()
            ends.index = ends.index + pd.Timedelta(minutes=theirs)
            mine_end = self.idx + pd.Timedelta(minutes=mine)
            out = pd.Series(ends.reindex(ends.index.union(mine_end)).ffill().reindex(mine_end).to_numpy(), self.idx)
        return out

    def weekly(self, fn) -> pd.Series:
        """Weekly series from daily bars, using only completed weeks."""
        def build():
            return pd.DataFrame({"open": self.o, "high": self.h, "low": self.l, "close": self.c, "volume": self.v}) \
                .resample("W-FRI").agg({"open": "first", "high": "max", "low": "min", "close": "last",
                                        "volume": "sum"}).dropna()
        week = K(self._m("weekbars", build), "W")
        series = fn(week).astype(float)
        series.index = series.index + pd.Timedelta(days=1)
        return series.reindex(self.idx.union(series.index)).ffill().reindex(self.idx)

    def intraday_last(self, tf: str, fn) -> pd.Series:
        """For daily bars: the latest value of an intraday series on each day (NaN where no intraday data)."""
        try:
            other = self.other(tf)
        except LookupError:
            return self.s(np.nan)
        series = fn(other)
        by_day = series.groupby(series.index.normalize()).last()
        return by_day.reindex(self.idx.normalize()).set_axis(self.idx)

    # ---- fundamentals and universe ranks --------------------------------------
    def f(self, key):
        value = self.fund.get(key)
        try:
            return float(value) if value is not None and not (isinstance(value, float) and math.isnan(value)) \
                else math.nan
        except (TypeError, ValueError):
            return math.nan

    def rank(self, name):
        found = self.ranks.get(name)
        return found.reindex(self.idx) if isinstance(found, pd.Series) else self.s(np.nan)


def minutes(tf: str) -> int:
    return TF_MINUTES.get(tf, 1440 if tf == "D" else 7200)


def resample(bars: pd.DataFrame, tf: str) -> pd.DataFrame:
    """1m bars -> tf bars aligned to 09:15. Bars are labelled by their start time."""
    rule = f"{TF_MINUTES[tf]}min"
    out = bars.resample(rule, origin="start_day", offset="15min" if TF_MINUTES[tf] in (3, 5, 15) else "15min",
                        label="left", closed="left").agg({"open": "first", "high": "max", "low": "min",
                                                          "close": "last", "volume": "sum"})
    return out.dropna(subset=["close"])


# ---------------------------------------------------------------------------
# rule helpers
# ---------------------------------------------------------------------------
def near_below(c, level, pct):
    return (c >= level * (1 - pct / 100)) & (c < level)


def near_above(c, level, pct):
    return (c <= level * (1 + pct / 100)) & (c > level)


def touches(k: K, level: pd.Series, high=True, n=20, tol=0.01) -> pd.Series:
    count = sum(((k.h.shift(j) >= level * (1 - tol)) if high else (k.l.shift(j) <= level * (1 + tol))).astype(int)
                for j in range(1, n + 1))
    return count


def retest(k: K, up=True) -> pd.Series:
    """Breakout 3-10 bars ago whose level has been retested and held (or the breakdown mirror)."""
    level_now = hhv(k.h, 20) if up else llv(k.l, 20)
    broke = (k.c > level_now) if up else (k.c < level_now)
    out = k.s(False)
    for j in range(3, 11):
        level = level_now.shift(j)
        happened = broke.shift(j, fill_value=False)
        if up:
            tested = k.l.rolling(j).min() <= level * 1.01
            cond = happened & tested & (k.c > level) & k.green()
        else:
            tested = k.h.rolling(j).max() >= level * 0.99
            cond = happened & tested & (k.c < level) & k.red()
        out = out | cond.fillna(False)
    return out


def fake_level(k: K, up=True, n=21) -> pd.Series:
    """Fake breakdown (up=True: low pierced the n-bar low within 3 bars, close back above) or fake breakout."""
    if up:
        lvl = llv(k.l, n)
        level = lvl.where(k.l < lvl).ffill(limit=2)
        return level.notna() & (k.c > level) & k.green()
    lvl = hhv(k.h, n)
    level = lvl.where(k.h > lvl).ffill(limit=2)
    return level.notna() & (k.c < level) & k.red()


def rsi_double_top(k: K) -> pd.Series:
    r = k.rsi(5).to_numpy()
    high = k.h.to_numpy()
    out = np.zeros(len(r), bool)
    peaks = []
    for i in range(2, len(r)):  # bar i confirms a peak on bar i-1, so the rule can fire on the last bar
        if r[i - 1] > 70 and r[i - 1] >= r[i - 2] and r[i - 1] > r[i]:
            peaks.append(i - 1)
        live = [p for p in peaks if i - 20 <= p < i]
        if len(live) >= 2 and r[i] < 70 <= r[i - 1]:
            a, b = live[-2], live[-1]
            if r[b] < r[a] and abs(high[b] / high[a] - 1) <= 0.01:
                out[i] = True
    return k.s(out) & (k.c < k.c.shift(1))


def mirror_ma(k: K, ma: pd.Series, kind: str) -> pd.Series:
    c, o, l, h = k.c, k.o, k.l, k.h
    if kind == "fake_bd":
        return (l < ma) & (c > ma) & (c > o) & streak((c > ma).shift(1), 3) & (ma > ma.shift(5))
    if kind == "bounce":
        return streak((c > ma).shift(1), 5) & (l <= ma * 1.005) & (c > ma) & (c > o) & (ma > ma.shift(5))
    if kind == "fake_bo":
        return (h > ma) & (c < ma) & (c < o) & streak((c < ma).shift(1), 3) & (ma < ma.shift(5))
    if kind == "reject":
        return streak((c < ma).shift(1), 5) & (h >= ma * 0.995) & (c < ma) & (c < o) & (ma < ma.shift(5))
    raise ValueError(kind)


def no_wick(lower: pd.Series, open_: pd.Series, tol=1e-6):
    return (lower - open_).abs() <= tol * open_.abs().clip(lower=1)


# ---------------------------------------------------------------------------
# rules
# ---------------------------------------------------------------------------
def r_btst(k: K) -> dict:
    c, o, h, l, v = k.c, k.o, k.h, k.l, k.v
    e20, e50, e200 = k.ema(20), k.ema(50), k.ema(200)
    m, s, hist = k.macd()
    adx, pdi, mdi = k.adx()
    stk, std = k.sto()
    rsi, vr, cl = k.rsi(), k.vr(), k.cl
    b05 = (c > e20) & (e20 > e50) & (e50 > e200) & (c > h.shift(1)) & (c > o) & (adx > 20) & (pdi > mdi) & (cl >= 0.7)
    s02 = (c < e20) & (e20 < e50) & (e50 < e200) & (c < l.shift(1)) & (c < o) & (adx > 20) & (mdi > pdi) & (cl <= 0.3)
    bbu, _, bbl, bbw = k.bb()
    w10, w20, w50 = k.wma(10), k.wma(20), k.wma(50)
    return {
        "B01": (c > hhv(h, 20)) & (c > e20) & (e20 > e50) & between(rsi, 55, 75) & (m > s) & (vr >= 1.5) & (cl >= 0.75),
        "B02": (w10 > w20) & (w20 > w50) & (c > w10) & (l > w20) & (c > c.shift(1)) & (cl >= 0.6) & (vr >= 1.0),
        "B03": (c > hhv(h, 10)) & (k.ret(1) >= 0.02) & (k.body >= 0.6 * k.rng) & (cl >= 0.8) & (vr >= 2.0),
        "B04": xab(c, bbu) & (bbw > bbw.shift(1)) & (vr >= 1.5) & (rsi < 80),
        "B05": b05,
        "B06": b05 & (vr >= 1.5) & (v > v.shift(1)),
        "B07": (m > s) & (m > 0) & (hist > hist.shift(1)) & (hist.shift(1) > hist.shift(2)) & (c > c.shift(1)) & (c > e20),
        "B08": xab(rsi, 60) & (k.intraday_last("60m", lambda x: x.rsi()) > 60)
               & (k.weekly(lambda w: w.rsi()) > 50) & (c > hhv(h, 5)),
        "B09": within(k.st_flip(True), 2) & (c > e20) & (vr >= 1.5),
        "B10": xab(stk, std) & between(stk, 20, 80) & (stk > stk.shift(1)) & (c > e20) & (c > c.shift(1)),
        "B11": (c > hhv(h, 20)) & (rsi > 60) & (rsi > rsi.shift(1)) & (vr >= 2.0),
        "S01": (c < llv(l, 20)) & (c < e20) & (e20 < e50) & between(rsi, 25, 45) & (m < s) & (vr >= 1.5) & (cl <= 0.25),
        "S02": s02,
        "S03": (c < llv(l, 10)) & (k.ret(1) <= -0.02) & (k.body >= 0.6 * k.rng) & (cl <= 0.2) & (vr >= 2.0),
        "S04": within(xbl(w10, w20), 2) & (c < w20) & (c < c.shift(1)) & (vr >= 1.0),
        "S05": xbl(c, bbl) & (bbw > bbw.shift(1)) & (vr >= 1.5) & (rsi > 20),
        "S06": (c < llv(l, 20)) & (vr >= 1.5) & (cl <= 0.25),
        "S07": (m < s) & (m < 0) & (hist < hist.shift(1)) & (hist.shift(1) < hist.shift(2)) & (c < c.shift(1)) & (c < e20),
        "S08": within(k.st_flip(False), 2) & (c < e20) & (vr >= 1.5),
        "S09": xbl(stk, std) & between(stk, 20, 80) & (stk < stk.shift(1)) & (c < e20) & (c < c.shift(1)),
        "S10": (k.ret(1) <= -0.02) & (c < e20) & (e20 < e50) & (rsi < 45) & (rsi < rsi.shift(1)) & (vr >= 1.2) & (cl <= 0.25),
    }


def r_price_action(k: K) -> dict:
    c, o, h, l = k.c, k.o, k.h, k.l
    e20, e50 = k.ema(20), k.ema(50)
    rsi, vr = k.rsi(), k.vr()
    piv = k.piv()
    h20, l20 = hhv(h, 20), llv(l, 20)
    rng20 = (h20 - l20) / l20
    low500 = l.rolling(500, min_periods=250).min()
    zone = {z: k.zone(z)["signal"] for z in ("RBR", "DBR", "DBD", "RBD")}
    return {
        "P01": (l <= llv(l, 250) * 1.03) & (k.any_bull() | ((c > o) & (c > h.shift(1))))
               & (within(xab(rsi, 30), 3) | ta.divergence(l, rsi, piv, True)) & (vr >= 1.2),
        "P02": (c.shift(1) < e20.shift(1)) & (e20.shift(1) < e50.shift(1)) & (c.shift(1) / c.shift(11) - 1 <= -0.05)
               & k.any_bull() & (vr >= 1.0),
        "P03": (h >= hhv(h, 250) * 0.97) & (k.any_bear() | ((c < o) & (c < l.shift(1))))
               & (within(xbl(rsi, 70), 3) | ta.divergence(h, rsi, piv, False)) & (vr >= 1.2),
        "P04": (c.shift(1) > e20.shift(1)) & (e20.shift(1) > e50.shift(1)) & (c.shift(1) / c.shift(11) - 1 >= 0.05)
               & k.any_bear() & (vr >= 1.0),
        "P05": (touches(k, h20, True) >= 2) & (c > h20 * 1.005) & (vr >= 1.5),
        "P06": (c > hhv(h, 63)) & (vr >= 1.5),
        "P07": (c > hhv(h, 5)) & (k.ret(1) >= 0.02) & (rsi > 60) & (c > e20) & (vr >= 1.5),
        "P08": (rng20 <= 0.10) & (c > h20) & (vr >= 2.0),
        "P09": (l.rolling(60).min() <= low500 * 1.0001) & (rng20 <= 0.15) & (c > h20) & (c > e50) & (vr >= 1.5),
        "P10": (touches(k, l20, False) >= 2) & (c < l20 * 0.995) & (vr >= 1.5),
        "P11": (c < llv(l, 63)) & (vr >= 1.5),
        "P12": (c < llv(l, 5)) & (k.ret(1) <= -0.02) & (rsi < 40) & (c < e20) & (vr >= 1.5),
        "P13": (rng20 <= 0.10) & (c < l20) & (vr >= 2.0),
        "P14": zone["RBR"], "P15": zone["DBR"], "P16": zone["DBD"], "P17": zone["RBD"],
        "P18": (piv["sh1"] > piv["sh2"]) & (piv["sl1"] > piv["sl2"]) & (c > e50) & xab(c, piv["sh1"]),
        "P19": (piv["sh1"] < piv["sh2"]) & (piv["sl1"] < piv["sl2"]) & (c < e50) & xbl(c, piv["sl1"]),
    }


def r_indicator(k: K) -> dict:
    c, o, h = k.c, k.o, k.h
    e20, e50, e200 = k.ema(20), k.ema(50), k.ema(200)
    rsi, vr = k.rsi(), k.vr()
    st_line = k.st()[0]
    m, s, _ = k.macd()
    adx, pdi, mdi = k.adx()
    stk, std = k.sto()
    tk, kj, spa, spb, spa_now, spb_now = k.ichi()
    aru, ard, osc = k.aroon()
    uo, wr, cmf = k.uo(), k.wr(), k.cmf()
    bbu = k.bb()[0]
    kcu = k.kc()[0]
    vol60 = k.ret(1).rolling(60).std()
    return {
        "T01": within(k.st_flip(True) | xab(c, st_line), 1) & (rsi > 55),
        "T02": xab(c, bbu) & (vr >= 1.2),
        "T03": k.psar_flip(True) & (c > e20) & (e20 > e50),
        "T04": (adx > 25) & (adx > adx.shift(1)) & (pdi > mdi) & within(xab(m, s), 3) & (m > 0),
        "T05": (c > pd.concat([spa, spb], axis=1).max(axis=1)) & (tk > kj) & (c > c.shift(26)) & (spa_now > spb_now)
               & (rsi > 55),
        "T06": xab(m, s) & (c > e50),
        "T07": within(xab(stk, std), 2) & (stk.rolling(3).min() < 30) & (c > k.sma(50)),
        "T08": xab(k.ao(), 0) & (c > e20),
        "T09": xab(k.cci(), 100) & (adx > 20) & (adx > adx.shift(1)),
        "T10": ta.divergence(k.l, k.mfi(), k.piv(), True) & (k.mfi() > k.mfi().shift(1)) & (c > o),
        "T11": within(xab(osc, 0), 3) & (aru > 70) & (ard < 30),
        "T12": xab(uo, 50) & (uo > uo.shift(1)) & (c > e20),
        "T13": xab(wr, -80) & (c > e50),
        "T14": xab(c, kcu) & (rsi > 60),
        "T15": (adx > 25) & (pdi > mdi) & (cmf > 0.1) & (c > e50),
        "T16": (c > e20) & (e20 > e50) & (e50 > e200) & (adx > 25) & (pdi > mdi),
        "T17": (c > k.sma(200)) & (k.ret(63) > 0.10) & (k.ret(250) > 0.20) & (k.rank("vol60") <= 0.5)
               & between(rsi, 50, 70) & vol60.notna(),
        "T18": k.s((k.f("pe") < 25) and (k.f("de") < 0.5) and (k.f("roe") > 15)) & (c > hhv(h, 20)) & (vr >= 1.5),
        "T19": (k.rank("ret63") >= 0.8) & (k.rank("ret126") >= 0.8) & (c > e20) & (e20 > e50) & (rsi > 60) & (adx > 25),
    }


def r_moving_average(k: K) -> dict:
    e = {n: k.ema(n) for n in (15, 20, 50, 100)}
    sm = {n: k.sma(n) for n in (20, 50, 100, 200)}
    c = k.c
    gap_up = (sm[50] - sm[20]) / c  # positive while SMA20 is below SMA50
    gap_dn = (sm[20] - sm[50]) / c
    out = {
        "M01": mirror_ma(k, e[15], "fake_bd"), "M02": mirror_ma(k, e[50], "fake_bd"),
        "M03": mirror_ma(k, sm[100], "fake_bd"), "M04": mirror_ma(k, sm[200], "fake_bd"),
        "M06": mirror_ma(k, e[20], "bounce"), "M07": mirror_ma(k, e[50], "bounce"),
        "M08": mirror_ma(k, sm[100], "bounce"), "M09": mirror_ma(k, sm[200], "bounce"),
        "M10": mirror_ma(k, e[15], "fake_bo"), "M11": mirror_ma(k, e[50], "fake_bo"),
        "M12": mirror_ma(k, e[100], "fake_bo"), "M13": mirror_ma(k, sm[200], "fake_bo"),
        "M14": mirror_ma(k, e[20], "reject"), "M15": mirror_ma(k, e[50], "reject"),
        "M16": mirror_ma(k, sm[100], "reject"), "M17": mirror_ma(k, sm[200], "reject"),
        "M18": (sm[20] < sm[50]) & streak(gap_up.diff() < 0, 5) & (gap_up < 0.01) & (c > sm[20]),
        "M19": (sm[20] > sm[50]) & streak(gap_dn.diff() < 0, 5) & (gap_dn < 0.01) & (c < sm[20]),
        "M20": (sm[20] > sm[50]) & streak(gap_dn.diff() > 0, 5) & (c > sm[20]),
        "M21": (sm[20] < sm[50]) & streak(gap_up.diff() > 0, 5) & (c < sm[20]),
    }
    out["M05"] = out["M02"] & k.cdl()["BULL_PINBAR"]
    return out


def r_scalp(k: K) -> dict:
    """3m bars (C02/C12 are evaluated on 5m and use the same functions)."""
    c, o, h, l = k.c, k.o, k.h, k.l
    e5, e9, e20, e21 = k.ema(5), k.ema(9), k.ema(20), k.ema(21)
    vw, vr, r7 = k.vwap(), k.vr(), k.rsi(7)
    hao, hah, hal, hac = k.ha()
    fk, fd = k.stof()
    cd = k.cdl()
    t15 = lambda fn: k.mtf("15m", fn) == 1
    t5 = lambda fn: k.mtf("5m", fn) == 1
    pull_dn = (c.shift(1) < c.shift(2)) & (c.shift(2) < c.shift(3))
    pull_up = (c.shift(1) > c.shift(2)) & (c.shift(2) > c.shift(3))
    pdh, pdl = k.prev_day("h"), k.prev_day("l")
    return {
        "C01": t15(lambda x: x.ema(20) > x.ema(50)) & (l <= e20) & (c > e20) & (c > o),
        "C02": xab(c, pdh) & (vr >= 1.5),
        "C03": (c > vw) & t5(lambda x: x.ema(9) > x.ema(21)) & t15(lambda x: x.ema(9) > x.ema(21)) & xab(c, e9),
        "C04": streak(c > o, 3) & streak(c > c.shift(1), 3) & (r7 > 60) & (c > vw) & (vr >= 1.5),
        "C05": (l < llv(l, 20)) & (c > llv(l, 20)) & (c > o),
        "C06": (hac > hao) & no_wick(hal, hao) & streak((hac < hao).shift(1), 2) & (c > e20),
        "C07": t15(lambda x: (x.c > x.ema(20)) & rising(x.ema(20))) & t5(lambda x: x.c > x.ema(20)) & pull_dn
               & (c > h.shift(1)),
        "C08": xab(e5, e20) & (c > vw),
        "C09": xab(fk, fd) & (fk.shift(1) < 30) & (e9 > e21),
        "C10": (r7.rolling(3).min() < 25) & (cd["BULL_ENGULF"] | cd["HAMMER"]) & (c > o),
        "C11": t15(lambda x: x.ema(20) < x.ema(50)) & (h >= e20) & (c < e20) & (c < o),
        "C12": xbl(c, pdl) & (vr >= 1.5),
        "C13": (c < vw) & t5(lambda x: x.ema(9) < x.ema(21)) & t15(lambda x: x.ema(9) < x.ema(21)) & xbl(c, e9),
        "C14": streak(c < o, 3) & streak(c < c.shift(1), 3) & (r7 < 40) & (c < vw) & (vr >= 1.5),
        "C15": (h > hhv(h, 20)) & (c < hhv(h, 20)) & (c < o),
        "C16": (hac < hao) & no_wick(hah, hao) & streak((hac > hao).shift(1), 2) & (c < e20),
        "C17": t15(lambda x: (x.c < x.ema(20)) & falling(x.ema(20))) & t5(lambda x: x.c < x.ema(20)) & pull_up
               & (c < l.shift(1)),
        "C18": xbl(e5, e20) & (c < vw),
        "C19": xbl(fk, fd) & (fk.shift(1) > 70) & (e9 < e21),
        "C20": (r7.rolling(3).max() > 75) & (cd["BEAR_ENGULF"] | cd["SHOOTING_STAR"]) & (c < o),
    }


def r_intraday(k: K) -> dict:
    """15m bars unless the strategy row says 5m (I05, I14, I19, I20)."""
    c, o, l, h = k.c, k.o, k.l, k.h
    e9, e20, e21, e50 = k.ema(9), k.ema(20), k.ema(21), k.ema(50)
    vw, vr, rsi = k.vwap(), k.vr(), k.rsi()
    hao, hah, hal, hac = k.ha()
    stk, std = k.sto()
    clock = k.clock()
    after930 = clock >= 9 * 60 + 30
    orh, orl = k.opening_range(15)
    dopen = k.day_open()
    low_so_far = l.groupby(k.day).cummin()
    high_so_far = h.groupby(k.day).cummax()
    below = ((c <= vw) & after930).astype(int).groupby(k.day).cumsum()
    above = ((c >= vw) & after930).astype(int).groupby(k.day).cumsum()
    r5 = k.mtf("5m", lambda x: x.rsi())
    r15 = k.mtf("15m", lambda x: x.rsi())
    r60 = k.mtf("60m", lambda x: x.rsi())
    first = k.first_bar()
    gap = k.gap()
    return {
        "I01": xab(c, vw) & (e20 > e50) & (c > o),
        "I02": (r5 > 60) & (r15 > 60) & (r60 > 55) & (c > vw),
        "I03": xab(e9, e21) & (c > vw),
        "I04": xab(hac, e20) & no_wick(hal, hao),
        "I05": (low_so_far >= dopen * 0.999) & (c > vw) & xab(c, orh) & after930,
        "I06": k.st_flip(True) & (rsi > 55),
        "I07": after930 & (below == 0) & (c > dopen) & (k.day_ret() >= 0.01) & (vr >= 1.5),
        "I08": xab(stk, std) & (stk.shift(1) < 20) & (c > e50),
        "I09": k.psar_flip(True) & (c > vw),
        "I10": xbl(c, vw) & (e20 < e50) & (c < o),
        "I11": (r5 < 40) & (r15 < 40) & (r60 < 45) & (c < vw),
        "I12": xbl(e9, e21) & (c < vw),
        "I13": xbl(hac, e20) & no_wick(hah, hao),
        "I14": (high_so_far <= dopen * 1.001) & (c < vw) & xbl(c, orl) & after930,
        "I15": k.st_flip(False) & (rsi < 45),
        "I16": after930 & (above == 0) & (c < dopen) & (k.day_ret() <= -0.01) & (vr >= 1.5),
        "I17": xbl(stk, std) & (stk.shift(1) > 80) & (c < e50),
        "I18": k.psar_flip(False) & (c < vw),
        "I19": (gap >= 0.015) & (first["c"] > first["o"]) & (first["vr"] >= 2) & xab(c, first["h"])
               & (clock <= 10 * 60 + 15),
        "I20": (gap <= -0.015) & (k.mtf("15m", lambda x: x.first_bar()["c"] > x.first_bar()["o"]) == 1)
               & xab(c, orh) & (clock <= 10 * 60 + 30),
    }


def r_breakout(k: K) -> dict:
    c, o, h, l = k.c, k.o, k.h, k.l
    e20, e50 = k.ema(20), k.ema(50)
    rsi, vr, cl = k.rsi(), k.vr(), k.cl
    m, s, _ = k.macd()
    adx, pdi, mdi = k.adx()
    st_line = k.st()[0]
    piv = k.piv()
    a = k.atr()
    h20, l20 = hhv(h, 20), llv(l, 20)
    nr7 = (k.rng == k.rng.rolling(7).min()).shift(1, fill_value=False)
    wr = k.wr()
    out = {
        "D02": near_below(c, h20, 2) & (a < a.shift(20)) & (c > e20),
        "D06": (c > hhv(h, 5)) & (c > e20) & (vr >= 1.2),
        "D07": (c > h20) & (c > e20) & (e20 > e50) & (m > s) & (m > 0),
        "D08": (c > hhv(h, 63)) & (adx > 20) & (adx > adx.shift(5)) & (pdi > mdi),
        "D09": nr7 & (c > h.shift(1)) & (vr >= 1.2),
        "D10": k.psar_flip(True) & (vr >= 1.5),
        "D11": xab(c, piv["sh1"]) & (vr >= 1.2),
        "D12": (c > h20) & (vr >= 2.0) & (cl >= 0.7),
        "D14": retest(k, True),
        "D15": fake_level(k, True, 21),
        "D17": near_above(c, l20, 2) & (a < a.shift(20)) & (c < e20),
        "D18": within(k.st_flip(False) | xbl(c, st_line), 1) & (rsi < 45),
        "D21": (c < llv(l, 5)) & (c < e20) & (vr >= 1.2),
        "D22": (c < l20) & (c < e20) & (e20 < e50) & (m < s) & (m < 0),
        "D23": (c < llv(l, 63)) & (adx > 20) & (adx > adx.shift(5)) & (mdi > pdi),
        "D24": nr7 & (c < l.shift(1)) & (vr >= 1.2),
        "D25": k.psar_flip(False) & (vr >= 1.5),
        "D26": xbl(c, piv["sl1"]) & (vr >= 1.2),
        "D27": (c < l20) & (vr >= 2.0) & (cl <= 0.3),
        "D29": retest(k, False),
        "D30": fake_level(k, False, 21),
        "D31": near_below(c, piv["sh1"], 3) & (c > e20) & (e20 > e50) & between(rsi, 55, 70) & (adx > 20),
        "D32": near_below(c, h20, 3) & (k.sma(50) > k.sma(50).shift(10)) & (piv["sl1"] > piv["sl2"]),
        "D33": near_below(c, h20, 3) & between(rsi, 55, 68) & (rsi > rsi.shift(1)),
        "D34": near_below(c, h20, 2) & (k.ret(1) >= 0.015),
        "D35": near_below(c, h20, 3) & within(xab(wr, -20), 2),
    }
    return out


def r_breakout_5m(k: K) -> dict:
    c, vw, vr = k.c, k.vwap(), k.vr()
    orh, orl = k.opening_range(15)
    after930 = k.clock() >= 9 * 60 + 30
    return {"D04": xab(c, orh) & after930 & (vr >= 1.5) & (c > vw),
            "D19": xbl(c, orl) & after930 & (vr >= 1.5) & (c < vw)}


def r_swing(k: K) -> dict:
    c, h, l = k.c, k.h, k.l
    e = {n: k.ema(n) for n in (9, 20, 21, 50, 100, 200)}
    rsi, vr = k.rsi(), k.vr()
    m, s, _ = k.macd()
    adx, pdi, mdi = k.adx()
    st_dir = k.st()[1]
    tema = k.tema(20)
    r5 = k.rsi(5)
    four = pd.concat([e[20], e[50], e[100], e[200]], axis=1)
    mx, mn = four.max(axis=1, skipna=False), four.min(axis=1, skipna=False)
    r1 = k.weekly(lambda w: 2 * (w.h + w.l + w.c) / 3 - w.l)
    s1 = k.weekly(lambda w: 2 * (w.h + w.l + w.c) / 3 - w.h)
    return {
        "W01": xab(m, s) & (vr >= 1.5),
        "W02": (c > e[20]) & (e[20] > e[50]) & (k.ret(21) > 0.05) & between(rsi, 55, 70) & (c > c.shift(5)),
        "W03": (e[9] > e[21]) & within(xab(rsi, 55), 2),
        "W04": (c > mx) & (c.shift(1) <= mx.shift(1)),
        "W05": (adx > 25) & (pdi > mdi) & (rsi > 60),
        "W06": (st_dir == 1) & within(xab(m, s), 3) & (m > 0),
        "W07": (c > hhv(h, 20)) & (m > s) & (vr >= 1.5),
        "W08": within(xab(c, tema), 2) & (rsi > 55) & (rsi > rsi.shift(1)) & (c > hhv(h, 10)),
        "W09": xab(r5, 30) & (c > k.sma(200)),
        "W10": xab(c, r1) & (rsi > 60),
        "W11": (c > e[20]) & (e[20] > e[50]) & (e[50] > e[200]) & between(rsi, 50, 70) & (adx > 20)
               & (c >= hhv(h, 250) * 0.95),
        "W12": (c > hhv(h, 250)) & (vr >= 1.5),
        "W13": xab(adx, 25) & (pdi > mdi) & (c > e[50]),
        "W14": xbl(m, s) & (vr >= 1.5),
        "W15": (c < e[20]) & (e[20] < e[50]) & (k.ret(21) < -0.05) & between(rsi, 30, 45) & (c < c.shift(5)),
        "W16": (e[9] < e[21]) & within(xbl(rsi, 45), 2),
        "W17": (c < mn) & (c.shift(1) >= mn.shift(1)),
        "W18": (adx > 25) & (mdi > pdi) & (rsi < 40),
        "W19": (st_dir == -1) & within(xbl(m, s), 3) & (m < 0),
        "W20": (c < llv(l, 20)) & (m < s) & (vr >= 1.5),
        "W21": within(xbl(c, tema), 2) & (rsi < 45) & (rsi < rsi.shift(1)) & (c < llv(l, 10)),
        "W22": rsi_double_top(k),
        "W23": xbl(c, s1) & (rsi < 40),
        "W24": (c < e[20]) & (e[20] < e[50]) & (e[50] < e[200]) & between(rsi, 30, 50) & (adx > 20)
               & (c <= llv(l, 250) * 1.05),
        "W25": (c < llv(l, 250)) & (vr >= 1.5),
        "W26": xab(adx, 25) & (mdi > pdi) & (c < e[50]),
    }


def r_positional(k: K) -> dict:
    c = k.c
    e50, e100, e200 = k.ema(50), k.ema(100), k.ema(200)
    adx, pdi, mdi = k.adx()
    f = k.f
    up_trend = (c > e50) & (e50 > e200)
    down_trend = (c < e50) & (e50 < e200)
    sma200 = k.sma(200)
    eps_up3 = f("eps_up3") == 1 if not math.isnan(f("eps_up3")) else f("eps_g3") > 0
    roce_3y = f("roce_avg3") > 15 if not math.isnan(f("roce_avg3")) else f("roce") > 15
    eps_down2 = f("eps_down2") == 1 if not math.isnan(f("eps_down2")) else (f("eps_g1") < 0 and f("eps_g3") < 0)
    pe_rich = f("pe") > 60 or (f("pe") > 2 * f("industry_pe"))
    return {
        "F01": k.s(f("roe") > 18 and f("roce") > 18 and f("de") < 0.3 and f("opm") > 15 and f("mcap_cr") > 1000)
               & (c > sma200),
        "F02": k.s(f("peg") < 1 and f("roe") > 15) & up_trend & (adx > 20),
        "F03": k.s(f("pe") > 40 and f("eps_g3") > 20 and f("sales_g3") > 15) & (c > e100),
        "F04": k.s(f("eps_g5") > 12 and eps_up3 and roce_3y) & (c > sma200),
        "F05": k.s(f("roe") > 15 and f("de") < 0.5) & up_trend,
        "F06": (c < sma200) & (k.sma(50) < sma200) & (sma200 < sma200.shift(20)) & (k.ret(250) < -0.20),
        "F07": within(xbl(c, e100), 5) & (adx > 25) & (mdi > pdi),
        "F08": k.s(pe_rich and f("eps_g1") < 0) & down_trend,
        "F09": k.s(eps_down2 and f("roce") < 10 and f("roce") < f("roce_prev") and f("de") > 1) & (c < sma200),
        "F10": k.s(f("roe") < 8 and f("de") > 1.5) & down_trend,
    }


# Which group computes which ids, and on which timeframe the group runs.
GROUPS = {
    "D": [r_btst, r_price_action, r_indicator, r_moving_average, r_breakout, r_swing, r_positional],
    "3m": [r_scalp],
    "5m": [r_scalp, r_intraday, r_breakout_5m],
    "15m": [r_intraday],
}

# Strategies whose rule needs fundamentals (False until a fundamentals CSV is imported).
NEEDS_FUND = {"T18", "F01", "F02", "F03", "F04", "F05", "F08", "F09", "F10"}


def evaluate(k: K, wanted: set[str]) -> dict[str, pd.Series]:
    """Run every rule group for k's timeframe and return boolean Series for the wanted ids."""
    out = {}
    for group in GROUPS.get(k.tf, []):
        found = group(k)
        for sid, series in found.items():
            if sid in wanted and sid not in out:
                if not isinstance(series, pd.Series):
                    series = k.s(bool(series))
                out[sid] = series.reindex(k.idx).fillna(False).astype(bool)
    return out
