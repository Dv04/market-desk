"""Technical indicators and rule helpers in plain pandas/numpy (no pandas-ta or TA-Lib).

Every function takes Series aligned on one bar index and returns Series on the same index, so a rule can be
evaluated on every bar (backtests) or read on the last bar (live scan).
"""
import numpy as np
import pandas as pd


# ---- moving averages ------------------------------------------------------
def sma(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def ema(s: pd.Series, n: int) -> pd.Series:
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def wma(s: pd.Series, n: int) -> pd.Series:
    weights = np.arange(1, n + 1, dtype=float)
    return s.rolling(n, min_periods=n).apply(lambda x: float(np.dot(x, weights) / weights.sum()), raw=True)


def tema(s: pd.Series, n: int) -> pd.Series:
    e1 = ema(s, n)
    e2 = ema(e1, n)
    return 3 * e1 - 3 * e2 + ema(e2, n)


def rma(s: pd.Series, n: int) -> pd.Series:
    """Wilder smoothing."""
    return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


# ---- oscillators ----------------------------------------------------------
def rsi(c: pd.Series, n: int = 14) -> pd.Series:
    delta = c.diff()
    gain = rma(delta.clip(lower=0), n)
    loss = rma(-delta.clip(upper=0), n)
    rs = gain / loss.replace(0, np.nan)
    out = 100 - 100 / (1 + rs)
    return out.where(loss != 0, 100.0).where(gain.notna())


def macd(c: pd.Series, fast=12, slow=26, signal=9):
    line = ema(c, fast) - ema(c, slow)
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return line, sig, line - sig


def true_range(h, l, c):
    prev = c.shift(1)
    return pd.concat([h - l, (h - prev).abs(), (l - prev).abs()], axis=1).max(axis=1)


def atr(h, l, c, n: int = 14) -> pd.Series:
    return rma(true_range(h, l, c), n)


def stoch(h, l, c, k=14, d=3, smooth=3):
    low, high = l.rolling(k).min(), h.rolling(k).max()
    raw = 100 * (c - low) / (high - low).replace(0, np.nan)
    kline = raw.rolling(smooth).mean() if smooth > 1 else raw
    return kline, kline.rolling(d).mean()


def ao(h, l):
    mid = (h + l) / 2
    return sma(mid, 5) - sma(mid, 34)


def cci(h, l, c, n: int = 20):
    tp = (h + l + c) / 3
    mean_dev = tp.rolling(n).apply(lambda x: np.mean(np.abs(x - x.mean())), raw=True)
    return (tp - sma(tp, n)) / (0.015 * mean_dev.replace(0, np.nan))


def mfi(h, l, c, v, n: int = 14):
    tp = (h + l + c) / 3
    flow = tp * v
    up = flow.where(tp > tp.shift(1), 0.0).rolling(n).sum()
    down = flow.where(tp < tp.shift(1), 0.0).rolling(n).sum()
    return 100 - 100 / (1 + up / down.replace(0, np.nan))


def aroon(h, l, n: int = 25):
    up = h.rolling(n + 1).apply(lambda x: 100 * np.argmax(x) / n, raw=True)
    down = l.rolling(n + 1).apply(lambda x: 100 * np.argmin(x) / n, raw=True)
    return up, down, up - down


def uo(h, l, c, a=7, b=14, d=28):
    prev = c.shift(1)
    low = pd.concat([l, prev], axis=1).min(axis=1)
    high = pd.concat([h, prev], axis=1).max(axis=1)
    bp, tr = c - low, (high - low).replace(0, np.nan)
    avg = lambda n: bp.rolling(n).sum() / tr.rolling(n).sum()
    return 100 * (4 * avg(a) + 2 * avg(b) + avg(d)) / 7


def willr(h, l, c, n: int = 14):
    high, low = h.rolling(n).max(), l.rolling(n).min()
    return -100 * (high - c) / (high - low).replace(0, np.nan)


def cmf(h, l, c, v, n: int = 20):
    mfm = ((c - l) - (h - c)) / (h - l).replace(0, np.nan)
    return (mfm * v).rolling(n).sum() / v.rolling(n).sum().replace(0, np.nan)


def obv(c, v):
    return (np.sign(c.diff()).fillna(0) * v).cumsum()


# ---- trend / channels -----------------------------------------------------
def adx(h, l, c, n: int = 14):
    up, down = h.diff(), -l.diff()
    plus = up.where((up > down) & (up > 0), 0.0)
    minus = down.where((down > up) & (down > 0), 0.0)
    tr = rma(true_range(h, l, c), n)
    pdi = 100 * rma(plus, n) / tr
    mdi = 100 * rma(minus, n) / tr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return rma(dx, n), pdi, mdi


def bbands(c, n=20, k=2.0):
    mid = sma(c, n)
    sd = c.rolling(n).std(ddof=0)
    upper, lower = mid + k * sd, mid - k * sd
    return upper, mid, lower, (upper - lower) / mid


def keltner(h, l, c, n=20, mult=2.0, atr_n=10):
    mid = ema(c, n)
    width = mult * atr(h, l, c, atr_n)
    return mid + width, mid - width


def supertrend(h, l, c, n=10, mult=3.0):
    """Returns (line, direction) with direction +1 (price above line) or -1."""
    a = atr(h, l, c, n).to_numpy()
    hl2 = ((h + l) / 2).to_numpy()
    close = c.to_numpy()
    size = len(close)
    line, direction = np.full(size, np.nan), np.zeros(size)
    upper_final = lower_final = np.nan
    for i in range(size):
        if np.isnan(a[i]):
            continue
        upper, lower = hl2[i] + mult * a[i], hl2[i] - mult * a[i]
        if np.isnan(upper_final):
            upper_final, lower_final, direction[i] = upper, lower, 1
        else:
            upper_final = upper if upper < upper_final or close[i - 1] > upper_final else upper_final
            lower_final = lower if lower > lower_final or close[i - 1] < lower_final else lower_final
            prev = direction[i - 1] or 1
            if prev == 1 and close[i] < lower_final:
                direction[i] = -1
            elif prev == -1 and close[i] > upper_final:
                direction[i] = 1
            else:
                direction[i] = prev
        line[i] = lower_final if direction[i] == 1 else upper_final
    return pd.Series(line, c.index), pd.Series(direction, c.index).replace(0, np.nan)


def psar(h, l, step=0.02, maximum=0.2):
    """Returns (sar, direction) with direction +1 when SAR is below price."""
    high, low = h.to_numpy(), l.to_numpy()
    size = len(high)
    sar, direction = np.full(size, np.nan), np.full(size, np.nan)
    if size < 3:
        return pd.Series(sar, h.index), pd.Series(direction, h.index)
    up, af = True, step
    ep, value = high[0], low[0]
    for i in range(1, size):
        value = value + af * (ep - value)
        if up:
            value = min(value, low[i - 1], low[i - 2] if i > 1 else low[i - 1])
            if low[i] < value:
                up, value, ep, af = False, ep, low[i], step
            elif high[i] > ep:
                ep, af = high[i], min(af + step, maximum)
        else:
            value = max(value, high[i - 1], high[i - 2] if i > 1 else high[i - 1])
            if high[i] > value:
                up, value, ep, af = True, ep, high[i], step
            elif low[i] < ep:
                ep, af = low[i], min(af + step, maximum)
        sar[i], direction[i] = value, 1 if up else -1
    return pd.Series(sar, h.index), pd.Series(direction, h.index)


def ichimoku(h, l, c, a=9, b=26, d=52):
    tk = (h.rolling(a).max() + l.rolling(a).min()) / 2
    kj = (h.rolling(b).max() + l.rolling(b).min()) / 2
    spa_now = (tk + kj) / 2  # the cloud value being projected 26 bars ahead
    spb_now = (h.rolling(d).max() + l.rolling(d).min()) / 2
    return tk, kj, spa_now.shift(b), spb_now.shift(b), spa_now, spb_now


def heikin_ashi(o, h, l, c):
    ha_c = (o + h + l + c) / 4
    ha_o = np.empty(len(c))
    oo, cc = o.to_numpy(), ha_c.to_numpy()
    for i in range(len(c)):
        ha_o[i] = (oo[0] + c.iloc[0]) / 2 if i == 0 else (ha_o[i - 1] + cc[i - 1]) / 2
    ha_o = pd.Series(ha_o, c.index)
    return ha_o, pd.concat([h, ha_o, ha_c], axis=1).max(axis=1), pd.concat([l, ha_o, ha_c], axis=1).min(axis=1), ha_c


def vwap(h, l, c, v):
    """Session VWAP, reset every calendar day (intraday bars only)."""
    tp = (h + l + c) / 3
    day = c.index.date
    pv = (tp * v).groupby(day).cumsum()
    vol = v.groupby(day).cumsum().replace(0, np.nan)
    return pv / vol


# ---- rule primitives ------------------------------------------------------
def hhv(s, n):
    """Highest of the previous n bars, excluding the current bar."""
    return s.rolling(n, min_periods=n).max().shift(1)


def llv(s, n):
    return s.rolling(n, min_periods=n).min().shift(1)


def xab(a, b):
    b1 = b.shift(1) if isinstance(b, pd.Series) else b
    return (a > b) & (a.shift(1) <= b1)


def xbl(a, b):
    b1 = b.shift(1) if isinstance(b, pd.Series) else b
    return (a < b) & (a.shift(1) >= b1)


def within(cond: pd.Series, k: int) -> pd.Series:
    """True if cond was true on any of the last k bars (including this one)."""
    return cond.fillna(False).astype(float).rolling(k, min_periods=1).max().astype(bool)


def rising(s, k=1):
    return s > s.shift(k)


def falling(s, k=1):
    return s < s.shift(k)


def streak(cond: pd.Series, k: int) -> pd.Series:
    """cond true on each of the last k bars."""
    return cond.fillna(False).astype(float).rolling(k, min_periods=k).sum() == k


def between(s, lo, hi):
    return (s >= lo) & (s <= hi)


def fractals(h, l, side=2):
    """Swing pivots, confirmed `side` bars later. Returns for each bar the last two confirmed swing high / low prices
    and bar positions: dict of Series sh1, sh2 (latest, previous), shi1, shi2, sl1, sl2, sli1, sli2."""
    high, low = h.to_numpy(), l.to_numpy()
    size = len(high)
    out = {k: np.full(size, np.nan) for k in ("sh1", "sh2", "shi1", "shi2", "sl1", "sl2", "sli1", "sli2")}
    sh, sl = [], []
    for i in range(size):
        p = i - side  # pivot candidate confirmed at bar i
        if p >= side:
            window_h = high[p - side:p + side + 1]
            window_l = low[p - side:p + side + 1]
            if high[p] == window_h.max() and (window_h == high[p]).sum() == 1:
                sh.append((p, high[p]))
            if low[p] == window_l.min() and (window_l == low[p]).sum() == 1:
                sl.append((p, low[p]))
        if sh:
            out["shi1"][i], out["sh1"][i] = sh[-1]
        if len(sh) > 1:
            out["shi2"][i], out["sh2"][i] = sh[-2]
        if sl:
            out["sli1"][i], out["sl1"][i] = sl[-1]
        if len(sl) > 1:
            out["sli2"][i], out["sl2"][i] = sl[-2]
    return {k: pd.Series(v, h.index) for k, v in out.items()}


def divergence(price_low: pd.Series, osc: pd.Series, piv: dict, bullish=True, max_gap=30, fresh=3) -> pd.Series:
    """Bullish: the latest swing low is lower than the previous one while the oscillator at it is higher.
    Fires for `fresh` bars after the latest pivot is confirmed."""
    key, idx1, idx2 = ("sl", "sli1", "sli2") if bullish else ("sh", "shi1", "shi2")
    i1, i2 = piv[idx1], piv[idx2]
    p1, p2 = piv[key + "1"], piv[key + "2"]
    arr = osc.to_numpy()
    o1 = pd.Series([arr[int(x)] if x == x else np.nan for x in i1], osc.index)
    o2 = pd.Series([arr[int(x)] if x == x else np.nan for x in i2], osc.index)
    pos = pd.Series(np.arange(len(osc)), osc.index)
    near = ((i1 - i2) <= max_gap) & ((pos - i1) <= fresh + 2)
    return near & ((p1 < p2) & (o1 > o2) if bullish else (p1 > p2) & (o1 < o2))


def zones(o, h, l, c, v, a, kind: str, lookahead=60) -> pd.DataFrame:
    """Supply/demand zones. kind is RBR, DBR, DBD or RBD. Returns per-bar signal (first return to a fresh zone),
    plus the zone's top and bottom on the signal bar."""
    oo, hh, ll, cc, aa = (x.to_numpy() for x in (o, h, l, c, a))
    va = v.rolling(20).mean().shift(1).to_numpy()
    vv = v.to_numpy()
    size = len(cc)
    body, rng = np.abs(cc - oo), hh - ll
    big = (body >= 0.6 * rng) & (rng >= 1.2 * aa)
    small = body < 0.5 * np.where(rng == 0, np.nan, rng)
    leg_in_up, leg_out_up = kind[0] == "R", kind[2] == "R"
    sig, top, bot = np.zeros(size, bool), np.full(size, np.nan), np.full(size, np.nan)
    for j in range(7, size):
        if not (big[j] and (cc[j] > oo[j]) == leg_out_up and va[j] == va[j] and vv[j] >= 1.5 * va[j]):
            continue
        for base in range(1, 6):
            s = j - base
            k = s - 1
            if k < 0 or not all(small[s:j]):
                continue
            if hh[s:j].max() - ll[s:j].min() > aa[j]:
                continue
            if not (big[k] and (cc[k] > oo[k]) == leg_in_up):
                continue
            if leg_out_up:  # demand: proximal = highest body top of base, distal = lowest low
                prox, dist = np.maximum(oo[s:j], cc[s:j]).max(), ll[s:j].min()
            else:  # supply: proximal = lowest body bottom, distal = highest high
                prox, dist = np.minimum(oo[s:j], cc[s:j]).min(), hh[s:j].max()
            for m in range(j + 1, min(size, j + 1 + lookahead)):
                touched = ll[m] <= prox if leg_out_up else hh[m] >= prox
                if touched:
                    held = cc[m] > dist if leg_out_up else cc[m] < dist
                    if held:
                        sig[m] = True
                        top[m], bot[m] = (prox, dist) if leg_out_up else (dist, prox)
                    break  # only the first touch counts (fresh zone)
            break
    idx = c.index
    return pd.DataFrame({"signal": sig, "top": top, "bottom": bot}, index=idx)


# ---- candles ---------------------------------------------------------------
def candles(o, h, l, c, a) -> dict:
    body = (c - o).abs()
    rng = (h - l).replace(0, np.nan)
    uw = h - pd.concat([o, c], axis=1).max(axis=1)
    lw = pd.concat([o, c], axis=1).min(axis=1) - l
    o1, c1, h1, l1 = o.shift(1), c.shift(1), h.shift(1), l.shift(1)
    o2, c2 = o.shift(2), c.shift(2)
    body1, body2 = body.shift(1), body.shift(2)
    green, red = c > o, c < o
    after_decline = c.shift(1) < c.shift(5)
    after_advance = c.shift(1) > c.shift(5)
    cl = (c - l) / rng
    out = {
        "BULL_ENGULF": (c1 < o1) & green & (o <= c1) & (c >= o1),
        "HAMMER": (lw >= 2 * body) & (uw <= 0.3 * body.clip(lower=1e-9)) & after_decline,
        "PIERCING": (c1 < o1) & (o < l1) & (c > (o1 + c1) / 2) & (c < o1),
        "MORNING_STAR": (c2 < o2) & (body2 > 0.6 * (h.shift(2) - l.shift(2))) & (body1 < 0.3 * body2) & green
                        & (c > (o2 + c2) / 2),
        "BULL_HARAMI": (c1 < o1) & green & (o > c1) & (c < o1),
        "TWEEZER_BOTTOM": ((l - l1).abs() <= 0.1 * a) & (c1 < o1) & green,
        "BULL_PINBAR": (lw >= 2 * body) & (lw >= 0.6 * rng) & (cl >= 0.6),
        "BEAR_ENGULF": (c1 > o1) & red & (o >= c1) & (c <= o1),
        "SHOOTING_STAR": (uw >= 2 * body) & (lw <= 0.3 * body.clip(lower=1e-9)) & after_advance,
        "DARK_CLOUD": (c1 > o1) & (o > h1) & (c < (o1 + c1) / 2) & (c > o1),
        "EVENING_STAR": (c2 > o2) & (body2 > 0.6 * (h.shift(2) - l.shift(2))) & (body1 < 0.3 * body2) & red
                        & (c < (o2 + c2) / 2),
        "BEAR_HARAMI": (c1 > o1) & red & (o < c1) & (c > o1),
        "HANGING_MAN": (lw >= 2 * body) & (uw <= 0.3 * body.clip(lower=1e-9)) & after_advance,
        "BEAR_PINBAR": (uw >= 2 * body) & (uw >= 0.6 * rng) & (cl <= 0.4),
    }
    return {k: v.fillna(False) for k, v in out.items()}


BULL_CANDLES = ("BULL_ENGULF", "HAMMER", "PIERCING", "MORNING_STAR", "BULL_HARAMI", "TWEEZER_BOTTOM", "BULL_PINBAR")
BEAR_CANDLES = ("BEAR_ENGULF", "SHOOTING_STAR", "DARK_CLOUD", "EVENING_STAR", "BEAR_HARAMI", "HANGING_MAN",
                "BEAR_PINBAR")
