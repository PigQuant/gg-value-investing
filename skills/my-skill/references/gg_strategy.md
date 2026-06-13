# GG Strategy Definitions

This reference captures the formulas used by the skill. It is intentionally concise; use the user's full `龟龟投资策略.md` as the source of truth when the strategy changes.

## Through Return

Through return measures cash that is realistically handed to shareholders:

```text
through_return = minimum_payout_ratio * pessimistic_net_income / current_market_cap
```

Default entry threshold:

```text
through_return >= 4%
```

Target buy price at a 4% through-return rate:

```text
target_market_cap = minimum_payout_ratio * pessimistic_net_income / 0.04
target_buy_price = target_market_cap / shares_outstanding
```

## Minimum Payout Ratio

Preferred source: company-announced minimum payout ratio.

If unavailable, estimate from historical yfinance data only when the business-model score is at least 4. The default automated estimate is the recent complete-year 25th percentile of:

```text
abs(Cash Dividends Paid) / Net Income
```

Fallbacks:

```text
annual dividend per share / EPS
annual dividend per share * average shares / Net Income
```

Exclude the current incomplete calendar year unless explicitly requested.

## Pessimistic Net Income

Use recent annual net income and apply a 20% discount:

```text
if recent profit is declining:
  pessimistic_net_income = latest_net_income * 0.8
else:
  pessimistic_net_income = min(latest_net_income, recent_3y_average_net_income) * 0.8
```

## Disposable Cash Profit

Operating disposable cash profit:

```text
operating_disposable_cash_profit
= operating_cash_flow - required_capex - necessary_cash_outflows
```

Total disposable cash profit:

```text
total_disposable_cash_profit
= operating_cash_flow + one_off_cash_inflows - required_capex - necessary_cash_outflows
```

Readily disposable cash:

```text
readily_disposable_cash = total_disposable_cash_profit + cash_reserve
```

Keep operating and total disposable cash profit separate. One-off asset or investment sales can improve total cash availability but should not be treated as recurring operating earning power.
