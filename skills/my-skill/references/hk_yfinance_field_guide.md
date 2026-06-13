# HK yfinance Field Guide

Use this guide when classifying original yfinance fields for GG disposable cash calculations. Do not rename fields in the field-selection JSON; copy the original yfinance row names exactly.

## Common Cash-Flow Classifications

Usually operating cash inflow:

- `Operating Cash Flow`

Usually required capex or expansion cash outflow:

- `Capital Expenditure`
- `Purchase Of PPE`
- `Purchase Of Intangibles`
- `Purchase Of Business`

Usually one-off real cash inflow:

- `Sale Of Investment`
- `Sale Of Business`
- `Sale Of PPE`
- `Sale Of Intangibles`

Usually shareholder distribution or financing context, not operating cash profit:

- `Cash Dividends Paid`
- `Common Stock Dividend Paid`
- `Repurchase Of Capital Stock`
- `Repayment Of Debt`
- `Issuance Of Debt`

Potential necessary cash outflow, but check for double counting:

- `Interest Paid Cfo`
- `Taxes Refund Paid`
- `Net Other Financing Charges`

If `Interest Paid Cfo` is already included in `Operating Cash Flow`, do not subtract it again unless the analysis intentionally wants an extra conservative adjustment.

Usually cash reserve:

- `Cash Cash Equivalents And Short Term Investments`
- `Cash And Cash Equivalents`
- `Cash Financial`
- `Cash Equivalents`
- `End Cash Position`

Prefer balance-sheet cash fields for cash reserve. Use `End Cash Position` only when balance-sheet cash fields are unavailable.

## AI Field-Selection JSON

Return this shape:

```json
{
  "operating_cash_inflow": ["Operating Cash Flow"],
  "maintenance_or_growth_capex": ["Capital Expenditure"],
  "one_off_cash_inflow": ["Sale Of Investment", "Sale Of Business"],
  "necessary_cash_outflow": [],
  "cash_reserve": ["Cash Cash Equivalents And Short Term Investments"],
  "ignore": [],
  "notes": ["Short reason for any ambiguous field choice."]
}
```

## Classification Principles

- Preserve original field names.
- Avoid double counting parent and child fields in the same category. For example, do not use both `Capital Expenditure` and its component fields if they represent the same cash movement.
- Treat positive asset/investment sale rows as one-off cash inflows unless the company is an investment business and this is recurring core activity.
- Treat acquisition, PPE, and intangible purchases as required capex by default.
- Keep debt repayment separate from disposable operating cash profit unless the user explicitly wants free cash after debt service.
