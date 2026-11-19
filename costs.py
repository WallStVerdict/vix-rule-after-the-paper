"""The S3 cost model: a cost in basis points on every buy and every sell, charged on the value traded.

One number per side covers half the bid-ask spread plus slippage (price moving against you while you fill).
SPY is one of the most liquid securities on earth, so 5 bps a side is a realistic retail number; 20 bps is a stress test.
No commission: US brokers charge none on ETFs. Cash earns the T-bill rate. No taxes, no borrow costs.
"""
SIDE_BPS = {
    "none": 0.0,
    "s3": 5.0,       # house default: 5 bps a side (10 bps a round trip)
    "harsh": 20.0,   # stress test
}
SWEEP_BPS = [0, 2, 5, 10, 15, 20, 30, 40]   # the breakeven chart


def describe(bps):
    return f"{bps:g} bps a side ({2 * bps:g} bps a round trip)"
