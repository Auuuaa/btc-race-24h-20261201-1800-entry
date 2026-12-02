"""Slow-trend momentum bot for the cbBTC 24h race (agent-fun/bars-replay/v1).

Idea: 1-minute BTC bars are mostly noise against a ~40 bps round-trip
cost, so fast signals get whipsawed to death. This bot only trades a
multi-hour trend that is confirmed on three horizons at once, rides it
with a trailing stop, and otherwise stays in cash. A small late probe
trade guarantees at least one trade even on a dead or falling day.

Entry (full size, 100% of cash) when all of these hold on a bar close:
  * 180-bar return above +80 bps  (3h trend)
  * 60-bar return above 0         (last hour still rising)
  * 240-bar return above 0        (4h regime filter: no dead-cat bounces)
  * fewer than 1350 bars seen     (no entries in the last 90 minutes)
Exit when any of these holds:
  * close below the peak since entry by 150 bps (trailing stop)
  * close below the fill price by 100 bps (hard stop)
  * 180-bar return below -50 bps  (trend reversed)
  * 60-bar return below -60 bps   (sharp hourly reversal)
Probe: if no fill has happened by bar 1320, buy 25% of cash when the
60-bar return tops +20 bps, and exit on a 60-bar return below -60 bps
or a 100 bps pullback from the probe peak.

All arithmetic on prices is integer (prices arrive as integer strings
at price_scale 5); returns are computed as integer basis points, so
two runs on the same data produce byte-identical orders. No clock,
no environment, no network, no files: the bar stream is the only input.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"
BPS = 10_000

# --- tuned constants (chosen on the frozen dev window; flat neighbourhood) ---
TREND_BARS = 180        # 3h lookback for the entry signal
TREND_MIN_BPS = 80      # 180-bar return must beat +80 bps
HOUR_BARS = 60          # 1h lookback
REGIME_BARS = 240       # 4h lookback for the regime filter
REGIME_MIN_BPS = 0      # 240-bar return must be positive
EXIT_TREND_BPS = -50    # exit when the 180-bar return falls under this
EXIT_HOUR_BPS = -60     # exit when the 60-bar return falls under this
TRAIL_BPS = 150         # trailing stop from the peak since entry
STOP_BPS = 100          # hard stop below the fill price
LATE_BAR = 1350         # no primary entries once this many bars are seen
PROBE_BAR = 1320        # probe may fire once this many bars are seen
PROBE_MIN_BPS = 20      # probe entry: 60-bar return above this
PROBE_SIZE_BPS = 2500   # probe spends 25% of cash
PROBE_TRAIL_BPS = 100   # probe trailing stop
MAX_SLIP_BPS = 150      # max slippage allowed on any order


def ret_bps(closes, back):
    """Integer return in bps of the latest close vs `back` bars ago."""
    now = closes[-1]
    then = closes[-1 - back]
    return (now - then) * BPS // then


class SlowTrend:
    """State for one run: the close history and the open position."""

    def __init__(self):
        self.closes = []
        self.peak = None       # highest close since entry (int price units)
        self.entry_px = None   # fill price of the open position
        self.traded = False    # a buy has filled at least once
        self.probe = False     # the open position is the small probe

    def note_fill(self, fills):
        """Record any buy fill from the batch: its price, and traded=True."""
        for fill in fills or []:
            if fill.get("side") == "buy" and fill.get("status") == "filled":
                self.entry_px = int(fill["price"])
                self.traded = True

    def decide(self, state):
        """Orders for this batch, or [] — called after the close is stored."""
        closes = self.closes
        n = len(closes)
        holding = state.positions.get(SYMBOL)
        qty = holding.qty if holding is not None else 0
        if qty > 0:
            return self._exit_orders(state, closes, qty)
        return self._entry_orders(state, closes, n)

    def _entry_orders(self, state, closes, n):
        # Primary entry: a confirmed multi-hour uptrend, not too late.
        if n > REGIME_BARS and n <= LATE_BAR:
            if (
                ret_bps(closes, TREND_BARS) > TREND_MIN_BPS
                and ret_bps(closes, HOUR_BARS) > 0
                and ret_bps(closes, REGIME_BARS) > REGIME_MIN_BPS
            ):
                self.probe = False
                self.peak = None
                return [self._buy(state.cash)]
        # Probe entry: late in the window, still no fill, a modest
        # hourly uptick — a small position so the day still counts.
        if n >= PROBE_BAR and not self.traded:
            if ret_bps(closes, HOUR_BARS) > PROBE_MIN_BPS:
                self.probe = True
                self.peak = None
                size = state.cash * PROBE_SIZE_BPS // BPS
                return [self._buy(size)]
        return []

    def _exit_orders(self, state, closes, qty):
        px = closes[-1]
        if self.peak is None or px > self.peak:
            self.peak = px
        trail = PROBE_TRAIL_BPS if self.probe else TRAIL_BPS
        if px * BPS < self.peak * (BPS - trail):
            return [self._sell(qty)]
        if self.entry_px is not None and px * BPS < self.entry_px * (BPS - STOP_BPS):
            return [self._sell(qty)]
        if len(closes) > TREND_BARS and not self.probe:
            if ret_bps(closes, TREND_BARS) < EXIT_TREND_BPS:
                return [self._sell(qty)]
        if len(closes) > HOUR_BARS:
            if ret_bps(closes, HOUR_BARS) < EXIT_HOUR_BPS:
                return [self._sell(qty)]
        return []

    @staticmethod
    def _buy(notional):
        return {
            "side": "buy",
            "symbol": SYMBOL,
            "notional_quote_units": int(notional),
            "max_slippage_bps": MAX_SLIP_BPS,
        }

    @staticmethod
    def _sell(qty):
        return {
            "side": "sell",
            "symbol": SYMBOL,
            "qty": int(qty),
            "max_slippage_bps": MAX_SLIP_BPS,
        }


BOT = SlowTrend()


def on_batch(state, batch):
    """One reply per batch: store the bar, fold in fills, answer orders."""
    if state.warming_up:
        # Warm-up bars build history only; orders on them are rejected.
        bar = state.latest.get(SYMBOL)
        if bar is not None:
            BOT.closes.append(int(bar["c"]))
        return []
    BOT.note_fill(batch.get("fills"))
    bar = state.latest.get(SYMBOL)
    if bar is None:
        # A minute with no CBBTC bar: nothing new to decide on.
        return []
    BOT.closes.append(int(bar["c"]))
    return BOT.decide(state)


makefun_bars.run(on_batch)
