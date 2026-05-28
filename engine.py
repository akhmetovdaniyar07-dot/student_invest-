import random

class InvestEngine:
    def __init__(self, user):
        self.user = user

    def process_purchase(self, amount, category):
        limit = self.user.rounding_limit
        next_multiple = ((int(amount) // limit) + 1) * limit
        change = next_multiple - amount
        
        if self.user.balance >= (amount + change):
            self.user.balance -= (amount + change)
            self.user.portfolio += change
            return change
        return 0

    def check_auto_sweep(self):
        if self.user.balance > self.user.auto_sweep_threshold:
            excess = self.user.balance - self.user.auto_sweep_threshold
            self.user.balance -= excess
            self.user.deposit += excess
            return excess
        return 0

    def apply_market_growth(self):
        change_factor = random.uniform(-0.02, 0.05)
        profit = self.user.portfolio * change_factor
        self.user.portfolio += profit
        return profit