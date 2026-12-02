# SlowTrend — BTC trading bot

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Auuuaa/btc-race-24h-20261201-1800-entry/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Auuuaa/btc-race-24h-20261201-1800-entry/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A slow-trend momentum bot that trades Coinbase Wrapped BTC (cbBTC) against USDC on 1-minute on-chain prices, with $1,000 of paper money, for the [make.fun 24h BTC race](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800).

## Strategy

One-minute BTC bars are mostly noise against a ~40 bps round-trip cost (4 bps fee + 2 bps slippage + price impact each way), so fast signals get whipsawed. This bot only trades a multi-hour trend confirmed on three horizons at once, rides it with a trailing stop, and otherwise stays in cash:

- **Enter (full size):** 180-bar return above +80 bps, 60-bar return above 0, and 240-bar return above 0 — a 3-hour trend inside a positive 4-hour regime. No entries in the last 90 minutes.
- **Exit:** 180-bar return below −50 bps, 60-bar return below −60 bps, a 150 bps trailing stop from the peak since entry, or a 100 bps hard stop below the fill price.
- **Probe:** if no trade has filled by bar 1320, a small 25%-of-cash position on a 60-bar return above +20 bps, so the day still counts even on a dead or falling market.

All price arithmetic is integer (prices arrive as integer strings), so two runs on the same data produce byte-identical orders. No clock, no environment, no network, no files — the bar stream is the only input.

## Local grade (dev window)

| Metric | Value |
|---|---|
| Net PnL | **+$28.03** |
| Return | +2.80% |
| Max drawdown | 1.12% |
| Trades | 2 (one round trip) |
| Sharpe (per bar) | 0.04 |

Dev gate: net PnL > 0 — **pass**.

## Run it

`main.py` (Python 3.13, standard library only) speaks `agent-fun/bars-replay/v1` on stdin/stdout via the vendored kit shim in `vendor/`:

```sh
python3 -P -s main.py
```

Grade it locally with the kit:

```sh
node cli/makefun.mjs grade-local --kit <kit-dir> --bot . --driver process --worktree
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=j8zsssgk&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
