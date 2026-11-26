"""
Monte Carlo valuation of Ahold Delhaize (AD.AS)
Lara Ziote, November 2026

What it does:
  1. Reads the inputs from the Excel model (the saved values, not the formulas).
  2. Rebuilds the base-case DCF in Python and stops if it does not match Excel.
  3. Draws 10,000 sets of assumptions and values the company for each one.
  4. Saves the results (results.json) and a histogram (chart.png).

How to run (in a terminal, in the folder with both files):
  pip install numpy openpyxl matplotlib
  python monte_carlo.py Ahold_Delhaize_DCF.xlsx results.json chart.png

Open the workbook in Excel and save it once before running, so the values are stored.
"""
import sys
import json
import numpy as np
from openpyxl import load_workbook

# ---------------------------------------------------------------------------
# 1. Read the model
# ---------------------------------------------------------------------------
xlsx_file, results_file, chart_file = sys.argv[1], sys.argv[2], sys.argv[3]
wb = load_workbook(xlsx_file, data_only=True)  # data_only=True: read values, not formulas


def named_value(name):
    """Value of a named cell, e.g. named_value("Shares") -> 865.17."""
    sheet, cell = list(wb.defined_names[name].destinations)[0]
    return wb[sheet][cell.replace("$", "")].value


inputs = wb["Inputs"]


def driver(label, column="C"):
    """A scenario driver from the Inputs sheet, found by its label. Column C = base case."""
    for row in range(1, inputs.max_row + 1):
        if inputs[f"A{row}"].value == label:
            return inputs[f"{column}{row}"].value
    raise KeyError(label)


# Cost of capital pieces from the WACC sheet
wacc_sheet = wb["WACC"]
rf = wacc_sheet["B4"].value              # risk-free rate
beta_l = wacc_sheet["B11"].value         # levered beta
w_e = wacc_sheet["B16"].value            # weight of equity
w_d = wacc_sheet["B17"].value            # weight of debt
kd_after_tax = wacc_sheet["B14"].value   # after-tax cost of debt
erp_low = wacc_sheet["B6"].value         # risk premium range, low end
erp_high = wacc_sheet["B7"].value        # risk premium range, high end
erp_mid = wacc_sheet["B8"].value         # midpoint, used in the base case

# Starting point: the FY2026E column of the base-case block on the DCF sheet
dcf = wb["DCF"]
base_block = [r for r in range(1, dcf.max_row) if dcf[f"A{r}"].value == "Base case"][0]


def fy2026(label):
    for row in range(base_block, base_block + 30):
        if dcf[f"A{row}"].value == label:
            return dcf[f"C{row}"].value


us_usd_2026 = fy2026("U.S. net sales ($m)")
europe_2026 = fy2026("Europe net sales")
nwc_2026 = fy2026("Trade working capital")

# Base-case assumptions, all read from the Inputs sheet
base = dict(
    us27=driver("U.S. growth in $ FY2027"),
    us28=driver("U.S. growth in $ FY2028-29"),
    us30=driver("U.S. growth in $ FY2030-31"),
    eu27=driver("Europe growth FY2027"),
    eu28=driver("Europe growth FY2028-29"),
    eu30=driver("Europe growth FY2030-31"),
    usm=driver("U.S. underlying margin"),
    eum=driver("Europe underlying margin"),
    gs=driver("Global support cost, % of sales"),
    lx=driver("Lease cash cost above right-of-use depreciation, % of sales"),
    rx=driver("Restructuring and other items, % of sales"),
    da=driver("D&A excl. right-of-use, % of sales"),
    capex=driver("Gross capex, % of sales"),
    nwc=driver("Trade working capital, % of sales"),
    tg=driver("Terminal growth"),
    fx=named_value("FXfc"),
    erp=erp_mid,
    tax=named_value("Tax"),
)

# From enterprise value to equity: + Q4 2026 cash - net debt - pensions + joint ventures
bridge = named_value("Stub") - named_value("NetFinDebt") - named_value("Pensions") + named_value("JV")
shares = named_value("Shares")


# ---------------------------------------------------------------------------
# 2. The DCF in a few lines (same steps as the DCF sheet)
# ---------------------------------------------------------------------------
def value(p, us_shock=0.0, eu_shock=0.0):
    """Value per share for one set of assumptions.
    Works for one case or, with numpy arrays, for 10,000 cases at once."""
    wacc = w_e * (rf + beta_l * p["erp"]) + w_d * kd_after_tax
    us_growth = [p["us27"], p["us28"], p["us28"], p["us30"], p["us30"]]
    eu_growth = [p["eu27"], p["eu28"], p["eu28"], p["eu30"], p["eu30"]]

    us_usd, europe, nwc_previous = us_usd_2026, europe_2026, nwc_2026
    pv_cash_flows = 0.0
    for year in range(5):  # FY2027 to FY2031
        us_usd = us_usd * (1 + us_growth[year] + us_shock)
        europe = europe * (1 + eu_growth[year] + eu_shock)
        us_eur = us_usd * p["fx"]
        sales = us_eur + europe

        operating_income = us_eur * p["usm"] + europe * p["eum"] + sales * p["gs"]
        ebit = operating_income - sales * p["lx"] - sales * p["rx"]  # after full lease cost
        nwc = sales * p["nwc"]
        fcff = (ebit * (1 - p["tax"]) + sales * p["da"] - sales * p["capex"]
                - (nwc - nwc_previous))
        nwc_previous = nwc

        pv_cash_flows = pv_cash_flows + fcff / (1 + wacc) ** (year + 0.5)  # mid-year discounting

    terminal_value = fcff * (1 + p["tg"]) / (wacc - p["tg"]) / (1 + wacc) ** 5
    return (pv_cash_flows + terminal_value + bridge) / shares


# Safety check: Python must give the same base case as Excel
base_python = float(value(base))
base_excel = named_value("BaseValue")
assert abs(base_python - base_excel) < 0.01, f"Python {base_python:.2f} vs Excel {base_excel:.2f}"

# ---------------------------------------------------------------------------
# 3. Simulation: 10,000 sets of assumptions
# ---------------------------------------------------------------------------
rng = np.random.default_rng(2026)  # fixed seed, so every run gives the same numbers
N = 10_000
p = dict(base)
p["usm"] = np.clip(rng.normal(base["usm"], 0.0025, N), 0.036, 0.052)
p["eum"] = np.clip(rng.normal(base["eum"], 0.0025, N), 0.031, 0.047)
us_shock = rng.normal(0, 0.01, N)
eu_shock = rng.normal(0, 0.01, N)
p["erp"] = rng.uniform(erp_low, erp_high, N)
p["tg"] = rng.triangular(0.010, 0.020, 0.025, N)
p["capex"] = rng.normal(base["capex"], 0.0015, N)
p["rx"] = rng.uniform(0.0005, 0.0025, N)
p["fx"] = rng.uniform(0.80, 0.92, N)
values = value(p, us_shock, eu_shock)

# ---------------------------------------------------------------------------
# 4. Results
# ---------------------------------------------------------------------------
price, target = named_value("Price"), named_value("Target")


def pct(q):
    return float(np.percentile(values, q))


# Which input moves the value most: correlation of each input with the value
inputs_drawn = {
    "Equity risk premium": p["erp"], "Terminal growth": p["tg"], "U.S. margin": p["usm"],
    "Europe margin": p["eum"], "U.S. growth shock": us_shock, "Europe growth shock": eu_shock,
    "Capex, % of sales": p["capex"], "€ per $": p["fx"], "Restructuring, % of sales": p["rx"],
}
drivers = sorted(((k, float(np.corrcoef(x, values)[0, 1])) for k, x in inputs_drawn.items()),
                 key=lambda kv: -abs(kv[1]))

results = dict(
    runs=N, mean=float(values.mean()),
    p5=pct(5), p10=pct(10), p15=pct(15), p25=pct(25), p50=pct(50),
    p75=pct(75), p85=pct(85), p90=pct(90), p95=pct(95),
    p_above_price=float((values > price).mean()),
    p_above_target=float((values > target).mean()),
    base_check=round(base_python, 4), chart=chart_file,
    dists=[("U.S. underlying margin", f"Normal, mean {base['usm']:.1%}, sd 0.25pp"),
           ("Europe underlying margin", f"Normal, mean {base['eum']:.1%}, sd 0.25pp"),
           ("U.S. and Europe growth", "Base path + one shock per run, Normal sd 1.0pp, each region"),
           ("Equity risk premium", f"Uniform, {erp_low:.2%} (Damodaran) to {erp_high:.2%} (Forvis Mazars)"),
           ("Terminal growth", "Triangular, 1.0% / 2.0% / 2.5%"),
           ("Gross capex, % of sales", f"Normal, mean {base['capex']:.1%}, sd 0.15pp"),
           ("Restructuring, % of sales", "Uniform, 0.05% to 0.25%"),
           ("€ per $", "Uniform, 0.80 to 0.92")],
    drivers=drivers,
)
with open(results_file, "w") as f:
    json.dump(results, f, indent=1)

print(f"Base case: Python €{base_python:.2f} = Excel €{base_excel:.2f}")
print(f"Median €{results['p50']:.2f}, 80% of runs between €{results['p10']:.2f} and €{results['p90']:.2f}")

# ---------------------------------------------------------------------------
# 5. Chart
# ---------------------------------------------------------------------------
import matplotlib
matplotlib.use("Agg")  # draw to a file, no window
import matplotlib.pyplot as plt
from matplotlib import font_manager

if any("Carlito" in f for f in font_manager.findSystemFonts()):
    for f in font_manager.findSystemFonts():
        if "Carlito" in f:
            font_manager.fontManager.addfont(f)
    plt.rcParams["font.family"] = "Carlito"
plt.rcParams["font.size"] = 11

INK, MUTED, GRID, NAVY, ORANGE = "#1b2430", "#5b6573", "#e3e6ea", "#1f3a5f", "#b5651d"
fig, ax = plt.subplots(figsize=(8, 4.6), dpi=200)
bins = np.arange(np.floor(values.min()), np.ceil(values.max()) + 1, 1.0)  # €1 wide bars
ax.hist(values, bins=bins, color=NAVY, alpha=0.85, edgecolor="white", linewidth=0.6)
ax.axvspan(results["p10"], results["p90"], color=NAVY, alpha=0.06, zorder=0)  # shaded 80% range
ax.axvline(price, color=ORANGE, linewidth=2)
ax.axvline(results["p50"], color=INK, linewidth=2, linestyle="--")

ymax = ax.get_ylim()[1] * 1.22
ax.set_ylim(0, ymax)
ax.text(price - 0.6, ymax * 0.985, f"Share price\n€{price:.2f}", color=ORANGE,
        ha="right", va="top", fontsize=10.5, fontweight="bold")
ax.text(results["p50"] + 0.6, ymax * 0.985, f"Median\n€{results['p50']:.2f}", color=INK,
        ha="left", va="top", fontsize=10.5, fontweight="bold")
ax.text(results["p90"], ymax * 0.55, f"  80% of runs:\n  €{results['p10']:.0f} to €{results['p90']:.0f}",
        color=MUTED, ha="left", fontsize=10)

ax.set_xlabel("Value per share (€)", color=MUTED)
ax.set_ylabel("Runs", color=MUTED)
for side in ["top", "right"]:
    ax.spines[side].set_visible(False)
for side in ["left", "bottom"]:
    ax.spines[side].set_color(GRID)
ax.tick_params(colors=MUTED)
ax.yaxis.grid(True, color=GRID)
ax.set_axisbelow(True)
ax.set_title(f"{N:,} simulated valuations of Ahold Delhaize (€ per share)",
             loc="left", color=INK, fontsize=12.5, fontweight="bold")
fig.tight_layout()
fig.savefig(chart_file, facecolor="white")
