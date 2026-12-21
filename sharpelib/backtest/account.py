"""Shared cash and one position per asset."""
import numpy as np

from .position import COST_NAMES


def _is_beyond_stop(side, price, stop):
    return stop is not None and side * (price - stop) <= 0


def _is_beyond_target(side, price, target):
    return target is not None and side * (price - target) >= 0


def _exit_level_passed(side, price, stop, take_profit):
    if _is_beyond_stop(side, price, stop):
        return "stop"
    if _is_beyond_target(side, price, take_profit):
        return "take_profit"
    return None


class Account:
    def __init__(self, positions, capital, max_leverage):
        self.positions = positions          # {symbol: Position}
        self.cash = float(capital)
        self.max_leverage = max_leverage
        self.trades = []
        self.start_bar()

    def equity(self, prices):
        return self.cash + sum(p.qty * prices[s] * p.instrument.multiplier
                               for s, p in self.positions.items() if p.qty)

    def start_bar(self):
        self.bar_costs = dict.fromkeys(COST_NAMES, 0.0)

    def fill(self, position, target, mid_price, bar, reason, market_order=True):
        """Only market orders pay slippage."""
        slippage = position.instrument.slippage_at(mid_price) if market_order else 0.0
        cash_flow, costs, record = position.fill(
            target, mid_price, bar.half_spread, slippage, bar.time, bar.number, reason)
        self.cash += cash_flow
        for name, amount in costs.items():
            self.bar_costs[name] += amount
        if record:
            self.trades.append(record)

    def charge_holding(self, position, previous_bar, bar):
        if not position.qty:
            return
        days = (bar.time - previous_bar.time).total_seconds() / 86400
        cost = position.instrument.holding_cost(position.qty, previous_bar.close, days)
        self.cash -= cost
        self.bar_costs["holding"] += cost
        position.trade.costs["holding"] += cost

    def exit_at_open(self, position, bar):
        """Gap or time exit. Returns the closed side."""
        if not position.qty:
            return None
        side = position.side
        exit_price = bar.open - side * bar.half_spread
        reason = _exit_level_passed(side, exit_price, position.stop, position.take_profit)
        expired = position.max_bars is not None and bar.number - position.trade.entry_bar >= position.max_bars
        if reason is None and expired:
            reason = "time"
        if reason is None:
            return None
        self.fill(position, 0.0, bar.open, bar, reason, market_order=reason != "take_profit")
        return side

    def target_of(self, position, order, bar, exited_side):
        """Quantity to trade to and why. None if the order is dropped."""
        if not np.isfinite(order.qty):
            raise ValueError(f"Order quantity is {order.qty} at {bar.time}")
        qty = position.instrument.round_quantity(order.qty)
        side = int(np.sign(qty))
        if side == exited_side:         # after a forced exit, only reversals
            return None
        if side:
            reason = _exit_level_passed(side, bar.open - side * bar.half_spread,
                                        order.stop, order.take_profit)
            if reason:                  # open already past an exit level
                return 0.0, reason if position.side == side else "signal"
        return qty, "signal"

    def cap_leverage(self, targets, prices, equity):
        """Scale down new exposure so that gross notional stays within max_leverage * equity."""
        if self.max_leverage is None:
            return targets
        kept, added = {}, {}
        for symbol, (qty, _) in targets.items():
            held = self.positions[symbol].qty
            kept[symbol] = min(abs(qty), abs(held)) if qty * held > 0 else 0.0
            added[symbol] = abs(qty) - kept[symbol]

        def notional(sizes):
            return sum(size * prices[s] * self.positions[s].instrument.multiplier
                       for s, size in sizes.items() if size)

        untouched = {s: abs(p.qty) for s, p in self.positions.items() if s not in targets}
        room = max(self.max_leverage * equity - notional(untouched) - notional(kept), 0.0)
        requested = notional(added)
        if requested <= room:
            return targets
        scale = room / requested
        return {s: (self.positions[s].instrument.round_quantity(np.sign(qty) * (kept[s] + added[s] * scale)),
                    reason)
                for s, (qty, reason) in targets.items()}

    def execute(self, position, order, target, reason, bar):
        if reason == "signal":
            position.stop, position.take_profit = order.stop, order.take_profit
            position.max_bars = order.max_bars
        self.fill(position, target, bar.open, bar, reason)

    def exit_intrabar(self, position, bar):
        """The stop wins over the target."""
        if not position.qty:
            return
        side = position.side
        shift = -side * bar.half_spread                  # mid -> closing price
        worst, best = (bar.low, bar.high) if side > 0 else (bar.high, bar.low)
        position.trade.track_range(bar.open + shift, bar.open + shift)

        if _is_beyond_stop(side, worst + shift, position.stop):
            self.fill(position, 0.0, position.stop - shift, bar, "stop")
        elif _is_beyond_target(side, best + shift, position.take_profit):
            self.fill(position, 0.0, position.take_profit - shift, bar, "take_profit", market_order=False)
        else:                                            # exit bar range excluded from MAE/MFE
            position.trade.track_range(bar.high + shift, bar.low + shift)
