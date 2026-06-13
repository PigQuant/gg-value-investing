---
name: gg-hk-value-investing
description: "Analyze Hong Kong listed stocks from the GG value-investing strategy using yfinance data. Use this skill when the user gives one or more HK stock tickers and wants automated business/value analysis, dividend payout estimation, through-return calculation, disposable cash profit analysis, or a Markdown/JSON investment report."
---

# GG Hong Kong Value Investing

## Scope

Use this skill for Hong Kong listed equities only. Normalize user input such as `1`, `0001`, or `0700.HK` to yfinance symbols like `0001.HK` and `0700.HK`.

The current automated focus is:

- Estimate minimum dividend payout ratio from historical yfinance data.
- Calculate pessimistic net income, through-return rate, and 4% target buy price.
- Build a yfinance field packet that preserves original field names for AI cash-flow classification.
- Calculate operating and total disposable cash profit from the selected original cash-flow fields.
- After quantitative metrics are complete, separately evaluate the company's business model using five qualitative indicators.

## Required Runtime

When running Python scripts for this project, use a Python environment with `yfinance` installed. A dedicated Conda environment is recommended, but the environment name and installation path are user-specific.

```bash
python <script> <args>
```

## Workflow

1. **Fetch raw data**

   Run `scripts/fetch_yfinance_hk.py` for one or more HK tickers. This saves yfinance original data as JSON/CSV and does not rename statement fields.

2. **Estimate dividend payout**

   Run `scripts/calculate_dividend_payout.py`. Save results with `--output <file>`; this script does not accept `--data-dir` or `--output-dir`.

   Example:

   ```bash
   python scripts/calculate_dividend_payout.py 2669.HK --output output/validation/2669_HK_dividend_payout.json
   ```

   It calculates several historical payout methods:

   - `cashflow_total`: `abs(Cash Dividends Paid) / Net Income`
   - `eps`: annual dividends per share divided by EPS
   - `shares_total`: annual dividends per share times average shares divided by net income

   Default recommendation: use the recent complete-year 25th percentile of `cashflow_total` when available; otherwise fall back to `eps`, then `shares_total`.

3. **Build and complete field classification**

   Run `scripts/build_field_packet.py` and save the packet JSON with `--output <file>`; this script does not accept `--data-dir` or `--output-dir`.

   Example:

   ```bash
   python scripts/build_field_packet.py 2669.HK --output output/validation/2669_HK_field_packet.json
   ```

   Then the agent must inspect the packet JSON itself, classify the original yfinance fields, and write a field-selection JSON before moving to the next step. This step is required for every full analysis unless the user explicitly asks to skip disposable-cash field classification.

   - `operating_cash_inflow`
   - `maintenance_or_growth_capex`
   - `one_off_cash_inflow`
   - `necessary_cash_outflow`
   - `cash_reserve`
   - `ignore`

   Preserve original yfinance field names exactly in the output. Use only field names present in the packet, and avoid double counting parent and child rows in the same calculation. See `references/hk_yfinance_field_guide.md` when classification is ambiguous.

   Save the classification as JSON using this shape:

   ```json
   {
     "operating_cash_inflow": [],
     "maintenance_or_growth_capex": [],
     "one_off_cash_inflow": [],
     "necessary_cash_outflow": [],
     "cash_reserve": [],
     "ignore": [],
     "notes": []
   }
   ```

   Recommended paths:

   - Field packet: `output/validation/<symbol>_field_packet.json`
   - Field selection: `output/validation/<symbol>_field_selection.json`

   Do not proceed to value metrics until the field-selection JSON exists and contains the model's classification. The resulting JSON is the `--field-selection` input for the next step.

4. **Calculate value metrics**

   Run `scripts/calculate_value_metrics.py` and pass the field-selection JSON from step 3 with `--field-selection`. Use the script's default field heuristic only when the user explicitly skipped field classification, or when classification cannot be completed after inspecting the packet; in that case, state the reason in the final report.

5. **Render report**

   Run `scripts/render_report.py` to convert the metrics JSON into a concise Markdown report.

6. **Evaluate business model separately**

   After the quantitative report is complete, evaluate the current company's business model independently from the calculations. Use reliable public web information when current company facts are needed; otherwise use known information only when it is stable and sufficient.

   Evaluate exactly these five indicators and give each one of `好`, `坏`, or `无法判断`:

   - `利润是否可支配`: whether ongoing profit requires heavy reinvestment before it can be used by shareholders.
   - `是否具备定价权/提价权`: whether the company has meaningful pricing power or can pass cost changes through.
   - `赚的真钱还是假钱`: whether earnings are mainly cash-backed rather than dependent on large receivables.
   - `垄断还是竞争`: whether the company benefits from monopoly, license, concession, network effect, or other durable protection versus intense competition.
   - `周期性强还是弱`: whether revenue, costs, and product prices are strongly exposed to economic or commodity cycles.

   Keep this as a qualitative section. Do not feed these results back into dividend payout estimation, through-return, target buy price, disposable cash profit, or any other quantitative metric.

   Append the completed `商业模式评价` section to the bottom of the just-generated Markdown value report, such as `value_report.md` or the report path produced by `scripts/render_report.py`. The appended section must contain the same five indicators, each result, and the brief reason that will be shown in the final answer.

## Final Response Rules

- After the Markdown report is generated, the separate business-model evaluation is complete, and the evaluation has been appended to the bottom of the generated value report, answer the user in Chinese using the updated report content, generated local artifacts, and the sources or known information used for the business-model section.
- Do not add outside company information to the quantitative report fields. Outside information may be used only for the separate business-model evaluation.
- Do not add investment advice, buy/sell/hold recommendations, valuation opinions beyond the report, or extra qualitative commentary.
- Keep the final answer concise. State the report file path and summarize the report's key fields: company, market cap, current price, minimum payout ratio, pessimistic net income, through-return rate, whether it passes the 4% threshold, 4% target buy price, disposable cash metrics, field-selection source, and review flags if any.
- Include the final `商业模式评价` section from the updated value report, containing the five indicators from step 6, each with `好`, `坏`, or `无法判断`, plus a brief reason.
- If the report contains `N/A`, missing data, `manual_review_required`, or review flags, mention those limitations plainly without expanding beyond the report.

## Decision Rules

- Do not count the current incomplete calendar year in dividend payout estimates unless the user explicitly asks.
- If the company has no announced minimum payout ratio, use the historical payout recommendation from the dividend payout step when available. If neither announced policy nor historical payout can support an estimate, mark this as `manual_review_required`.
- For through-return, use:

  ```text
  through_return = minimum_payout_ratio * pessimistic_net_income / market_cap
  ```

- For the 4% target buy price, use:

  ```text
  target_market_cap = minimum_payout_ratio * pessimistic_net_income / 0.04
  target_buy_price = target_market_cap / shares_outstanding
  ```

- For disposable cash profit, keep two values separate:

  ```text
  operating_disposable_cash_profit
  = operating_cash_flow - required_capex - necessary_cash_outflows
  ```

  ```text
  total_disposable_cash_profit
  = operating_cash_flow + one_off_cash_inflows - required_capex - necessary_cash_outflows
  ```

## Script Map

- `scripts/fetch_yfinance_hk.py`: fetch and cache original yfinance data.
- `scripts/build_field_packet.py`: create compact original-field JSON for AI classification.
- `scripts/calculate_dividend_payout.py`: estimate historical payout ratios.
- `scripts/calculate_value_metrics.py`: calculate through-return and disposable cash metrics.
- `scripts/render_report.py`: render metrics JSON to Markdown.

## References

- `references/gg_strategy.md`: strategy definitions and formulas.
- `references/hk_yfinance_field_guide.md`: common yfinance fields and classification guidance.
