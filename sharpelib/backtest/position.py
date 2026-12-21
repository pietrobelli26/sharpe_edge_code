"""Open position of one asset and the record of the current trade."""
import numpy as np

COST_NAMES = ["commission", "spread", "slippage", "holding"]


class Trade:
    """From flat to flat or reversal."""

    def __init__(self, direction, price, time, bar, stop):
        self.direction = direction
        self.entry_time, self.entry_bar, self.entry_price = time, bar, price
        self.stop_at_entry = stop
        self.max_qty = 0.0
        self.price_pnl = 0.0                       # spread and slippage included
        self.exited_units, self.exited_value = 0.0, 0.0
        self.highest = self.lowest = price
        self.costs = dict.fromkeys(COST_NAMES, 0.0)

    def add(self, units, price, held_units):
        total_units = held_units + units
        self.entry_price = (self.entry_price * held_units + price * units) / total_units
        self.max_qty = max(self.max_qty, total_units)

    def reduce(self, units, price, multiplier):
        self.price_pnl += self.direction * (price - self.entry_price) * units * multiplier
        self.exited_units += units
        self.exited_value += price * units

    def track_range(self, high, low):
        self.highest, self.lowest = max(self.highest, high), min(self.lowest, low)

    def record(self, symbol, exit_time, exit_bar, exit_reason, multiplier):
        net_pnl = self.price_pnl - self.costs["commission"] - self.costs["holding"]
        up, down = self.highest - self.entry_price, self.entry_price - self.lowest
        favourable, adverse = (up, down) if self.direction > 0 else (down, up)
        risk = np.nan
        if self.stop_at_entry is not None:
            risk = abs(self.entry_price - self.stop_at_entry) * self.max_qty * multiplier
        return {
            "symbol": symbol, "direction": self.direction,
            "entry_time": self.entry_time, "exit_time": exit_time,
            "entry_price": self.entry_price, "exit_price": self.exited_value / self.exited_units,
            "qty": self.max_qty,
            "gross_pnl": net_pnl + sum(self.costs.values()), **self.costs, "net_pnl": net_pnl,
            "r_multiple": net_pnl / risk if risk > 0 else np.nan,
            "mae": max(adverse, 0.0), "mfe": max(favourable, 0.0),
            "bars": exit_bar - self.entry_bar, "exit_reason": exit_reason,
        }


TRADE_COLUMNS = ["symbol", "direction", "entry_time", "exit_time", "entry_price", "exit_price", "qty",
                 "gross_pnl", *COST_NAMES, "net_pnl", "r_multiple", "mae", "mfe", "bars", "exit_reason"]


class Position:
    def __init__(self, symbol, instrument):
        self.symbol, self.instrument = symbol, instrument
        self.qty = 0.0
        self.stop = self.take_profit = self.max_bars = None
        self.trade = None

    @property
    def side(self):
        return int(np.sign(self.qty))

    def fill(self, target, mid_price, half_spread, slippage, time, bar, reason):
        """Trade to `target`. Returns cash flow, costs and the closed trade, if any."""
        delta = target - self.qty
        if delta == 0:
            return 0.0, {}, None
        units, trade_side = abs(delta), np.sign(delta)
        price = mid_price + trade_side * (half_spread + slippage)       # buy above mid, sell below
        multiplier = self.instrument.multiplier
        costs = {"commission": self.instrument.commission(price, units),
                 "spread": half_spread * units * multiplier,
                 "slippage": slippage * units * multiplier}

        # reversal = exit + entry
        closing_units = min(units, abs(self.qty)) if trade_side == -self.side else 0.0
        opening_units = units - closing_units
        record = None

        if closing_units:
            self.trade.reduce(closing_units, price, multiplier)
            self._charge_trade(costs, closing_units / units)
            if closing_units == abs(self.qty):
                record = self.trade.record(self.symbol, time, bar, reason, multiplier)
                self.trade = None

        if opening_units:
            held_units = abs(self.qty) if self.trade else 0.0
            if self.trade is None:
                self.trade = Trade(int(trade_side), price, time, bar, self.stop)
            self.trade.add(opening_units, price, held_units)
            self._charge_trade(costs, opening_units / units)

        self.qty = target
        cash_flow = -delta * price * multiplier - costs["commission"]
        return cash_flow, costs, record

    def record_open_trade(self, price, time, bar):
        """Log the trade left open at the end. Nothing is traded."""
        multiplier = self.instrument.multiplier
        self.trade.reduce(abs(self.qty), price, multiplier)
        return self.trade.record(self.symbol, time, bar, "end_of_data", multiplier)

    def _charge_trade(self, costs, share):
        for name, amount in costs.items():
            self.trade.costs[name] += amount * share
