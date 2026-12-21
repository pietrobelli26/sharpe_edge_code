"""Contract specifications and trading costs of one asset."""
from dataclasses import dataclass

import numpy as np


@dataclass
class Instrument:
    """Spread and slippage: price units and/or fraction of price. A "spread" column overrides the spread."""
    multiplier: float = 1.0             # value of one price point
    lot_step: float = 0.0               # quantities are rounded down
    min_lot: float = 0.0
    commission_pct: float = 0.0         # fraction of notional
    commission_per_unit: float = 0.0    # per contract or lot
    spread: float = 0.0
    spread_pct: float = 0.0
    slippage: float = 0.0               # market orders only
    slippage_pct: float = 0.0
    holding_long: float = 0.0           # annual rate, positive = paid
    holding_short: float = 0.0

    def round_quantity(self, qty):
        size = abs(qty)
        if self.lot_step:
            steps = np.floor(size / self.lot_step + 1e-9)       # 0.3 / 0.1 = 2.999...
            size = round(steps * self.lot_step, 10)
        return 0.0 if size < self.min_lot else float(np.sign(qty) * size)

    def commission(self, price, units):
        notional = price * units * self.multiplier
        return self.commission_pct * notional + self.commission_per_unit * units

    def half_spread(self, price, quoted_spread=None):
        spread = quoted_spread if quoted_spread is not None else self.spread + self.spread_pct * price
        return spread / 2

    def slippage_at(self, price):
        return self.slippage + self.slippage_pct * price

    def holding_cost(self, qty, price, days):
        rate = self.holding_long if qty > 0 else self.holding_short
        return abs(qty) * price * self.multiplier * rate * days / 365
