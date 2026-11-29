# Finance portfolio: Lara Ziote

MSc Finance graduate (Tilburg University) with a background in accounting and internal audit. Open to entry-level roles in financial analysis, controlling, fund administration and audit, available now. This repository holds my portfolio website and the files behind it.

## Featured project: Ahold Delhaize (AD.AS) valuation, version 2

A segment-based discounted cash flow valuation of Ahold Delhaize, built from the company's own filings and published before its FY2026 results.

**The question:** what does a €35.86 share price assume? Even if my five-year forecast holds, the price works at my 7.4% WACC only if cash flow grows about 0.9% a year after 2031. At 2% long-run growth, the market is using a cost of capital of about 8.3%. Both come from solving the full DCF for the share price.

| | |
|---|---|
| Share price (25 Nov 2026) | €35.86 |
| Base-case value | €42.02 |
| Scenario range (bear to bull) | €33.75 to €49.26 |
| Weighted value (30/40/30) | €41.71 |
| Stress test: U.S. price war (not weighted) | €20.79 |
| Monte Carlo median (10,000 runs) | €40.94 |
| Monte Carlo 80% range | €33.80 to €49.05 |
| Base-case WACC | 7.44% |
| Implied growth after 2031 (reverse DCF) | 0.90% |
| Implied WACC at 2% growth (reverse DCF) | 8.30% |
| Analyst consensus target | €37.40 |

### FY2026 prediction (to be checked against the results in February 2027)

| Metric | Forecast |
|---|---|
| Net sales | €94.2bn |
| Underlying operating margin | 3.96% |
| U.S. / Europe margin | 4.29% / 3.74% |
| Underlying EPS | €2.70 |
| Free cash flow | about €2.1bn (guidance) |

### Files

- `files/Ahold_Delhaize_Equity_Research_Note.pdf`: 6-page research note
- `files/Ahold_Delhaize_DCF.xlsx`: 13-sheet model (Summary, Inputs, History, FY2026E, WACC, DCF, Sensitivity, Monte Carlo, Reverse DCF, Comps, Results check, Checks, Sources)
- `files/monte_carlo.py`: reads the model, reproduces the base case, then runs 10,000 simulations (`python monte_carlo.py Ahold_Delhaize_DCF.xlsx results.json chart.png`; needs numpy, openpyxl, matplotlib)
- `assets/`: charts used on the site and in the note

### Method

1. Five years of statements and segment data (FY2021-FY2025) from the tagged ESEF annual reports, plus the Q3 2026 interim report.
2. FY2026 predicted bottom-up: nine reported months plus Q4 per segment, adjusted for the 53rd week, the dollar rate and the October 2026 cyber incident. Checked against margin and EPS guidance and consensus net income.
3. FY2027-FY2031 forecast by segment (U.S. in dollars, Europe in euros) in bear, base and bull scenarios. IFRS 16 leases treated as operating costs, deducting the full lease cash cost above right-of-use depreciation, so cash flows are after rent and lease liabilities are left out of net debt.
4. WACC from the 10-year Bund (Trading Economics), an industry beta (Damodaran Online, January 2026) re-levered with leases counted as debt, a conservative choice since cash flows are already after rent, and an equity risk premium treated as a published range: Damodaran Online, January 2026 (4.36%) to Forvis Mazars, 30 June 2026 (5.90%). Base case at the midpoint, bear and bull at the ends.
5. Monte Carlo simulation, with bear and bull set near its 10th and 90th percentiles and weighted 30/40/30 (Swanson's rule); a U.S. price war stress test; a check that terminal growth is paid for by reinvestment; sensitivity tables; a reverse DCF that solves the full model for the share price; peers (MarketScreener consensus, a cross-check only); and 19 automated model checks.

### What changed from version 1

| Step | Value per share |
|---|---|
| Version 1 base case | €49.21 |
| Segment forecast with currency and a bottom-up FY2026 | +€0.28 |
| Full lease cash cost instead of lease interest only | -€1.54 |
| Risk premium: midpoint of a published range instead of one source | -€5.92 |
| Version 2 base case | €42.02 |

Every hard-coded number in the model is blue and points to one of 16 numbered sources on the Sources sheet. Market data as of 25 November 2026.

## Next

After the FY2026 results (expected mid-February 2027) I will fill in the Results check sheet, publish the comparison and update the valuation. The same model will then be used for other Dutch-listed companies.

---

Personal analysis for learning and portfolio purposes. Not investment advice.
