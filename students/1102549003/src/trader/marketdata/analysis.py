"""Closed-bar price, volume, support and resistance indicators."""
from __future__ import annotations

from collections import defaultdict, deque
from statistics import median


def _kst_day_slot(timestamp):
    return divmod(int(timestamp) + 9 * 3600, 86400)


def _rsi_series(bars):
    # Wilder RSI seeds average gains/losses with the first 14 price changes.
    values = [None] * len(bars)
    gain = loss = 0.0
    for i in range(1, len(bars)):
        change = bars[i]["close"] - bars[i - 1]["close"]
        up, down = max(0, change), max(0, -change)
        if i <= 14:
            gain += up / 14
            loss += down / 14
        else:
            gain = (gain * 13 + up) / 14
            loss = (loss * 13 + down) / 14
        if i >= 14:
            values[i] = round(100 * gain / (gain + loss), 3) if gain + loss else 50.0
    return values


def _relative_volumes(bars):
    # Five-minute bar ends have a unique local clock slot per session.
    previous = defaultdict(lambda: deque(maxlen=20))
    ratios = []
    for bar in bars:
        _, slot = _kst_day_slot(bar["time"])
        baseline = median(previous[slot]) if previous[slot] else 0
        ratios.append(round(bar["volume"] / baseline, 4) if baseline else None)
        previous[slot].append(bar["volume"])
    return ratios


def _levels(bars, i):
    """Nearest eligible confirmed pivot in the prior 30 bars, then prior range."""
    start = max(0, i - 30)
    if i <= start:
        return None, None
    prior = bars[start:i]
    close = bars[i]["close"]
    supports, resistances = [], []
    # Require both bars to the right of the pivot to have already closed.
    for j in range(start + 2, i - 1):
        low, high = bars[j]["low"], bars[j]["high"]
        neighbors = (bars[j-2], bars[j-1], bars[j+1], bars[j+2])
        if low <= close and all(low <= other["low"] for other in neighbors):
            supports.append(low)
        if high >= close and all(high >= other["high"] for other in neighbors):
            resistances.append(high)
    lows = [bar["low"] for bar in prior if bar["low"] <= close]
    highs = [bar["high"] for bar in prior if bar["high"] >= close]
    support = max(supports) if supports else min(lows, default=None)
    resistance = min(resistances) if resistances else max(highs, default=None)
    return support, resistance


def indicators(bars):
    rsi = _rsi_series(bars)
    rv = _relative_volumes(bars)
    support, resistance = _levels(bars, len(bars) - 1)
    return dict(rsi=rsi[-1] if rsi else None, rvol=rv[-1] if rv else None,
                support=support, resistance=resistance, rsi_series=rsi)
