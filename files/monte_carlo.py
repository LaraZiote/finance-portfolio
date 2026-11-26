"""
Monte Carlo valuation of Ahold Delhaize (AD.AS)
Lara Ziote, November 2026

Reads the recalculated Excel model (Ahold_Delhaize_DCF.xlsx), rebuilds the base-case
FY2027-FY2031 segment DCF in Python, checks that it reproduces the Excel base value,
then draws 10,000 sets of assumptions and values the company under each one.

Usage:  python monte_carlo.py Ahold_Delhaize_DCF.xlsx results.json chart.png
"""
import sys, json
import numpy as np
from openpyxl import load_workbook

xlsx, out_json, out_png = sys.argv[1], sys.argv[2], sys.argv[3]
wb = load_workbook(xlsx, data_only=True)

def nm(name):
    """Value of a defined name in the workbook."""
    dest = list(wb.defined_names[name].destinations)[0]
    return wb[dest[0]][dest[1].replace("$", "")].value

inp = wb["Inputs"]
def scen(label, col="C"):
    """Base-case (column C) scenario driver from the Inputs sheet, found by its label."""
    for r in range(1, inp.max_row + 1):
        if inp[f"A{r}"].value == label:
            return inp[f"{col}{r}"].value
    raise KeyError(label)

w = wb["WACC"]
rf, beta_l, w_e, w_d, kd_at = w["B4"].value, w["B11"].value, w["B16"].value, w["B17"].value, w["B14"].value
erp_dam, erp_fm, erp_base = w["B6"].value, w["B7"].value, w["B8"].value

# Starting point: FY2026E from the FY2026E sheet
d = wb["DCF"]
def find_row(label, start):
    for r in range(start, start + 30):
        if d[f"A{r}"].value == label:
            return r
base_start = [r for r in range(1, d.max_row) if d[f"A{r}"].value == "Base case"][0]
us_usd_26 = d[f"C{find_row('U.S. net sales ($m)', base_start)}"].value
eu_26 = d[f"C{find_row('Europe net sales', base_start)}"].value
nwc_26 = d[f"C{find_row('Trade working capital', base_start)}"].value

base = dict(
    us27=scen("U.S. growth in $ FY2027"), us28=scen("U.S. growth in $ FY2028-29"), us30=scen("U.S. growth in $ FY2030-31"),
    eu27=scen("Europe growth FY2027"), eu28=scen("Europe growth FY2028-29"), eu30=scen("Europe growth FY2030-31"),
    usm=scen("U.S. underlying margin"), eum=scen("Europe underlying margin"),
    gs=scen("Global support cost, % of sales"), lx=scen("Lease cash cost above right-of-use depreciation, % of sales"),
    rx=scen("Restructuring and other items, % of sales"), da=scen("D&A excl. right-of-use, % of sales"),
    capex=scen("Gross capex, % of sales"), nwc=scen("Trade working capital, % of sales"),
    tg=scen("Terminal growth"), fx=nm("FXfc"), erp=erp_base, tax=nm("Tax"),
)
bridge = nm("Stub") - nm("NetFinDebt") - nm("Pensions") + nm("JV")
shares = nm("Shares")

def value(p, us_shock=0.0, eu_shock=0.0):
    """Per-share value for one set of assumptions (vectorised over numpy arrays)."""
    wacc = w_e * (rf + beta_l * p["erp"]) + w_d * kd_at
    us_g = [p["us27"], p["us28"], p["us28"], p["us30"], p["us30"]]
    eu_g = [p["eu27"], p["eu28"], p["eu28"], p["eu30"], p["eu30"]]
    us_usd, eu, nwc_prev = us_usd_26, eu_26, nwc_26
    pv = 0.0
    for t in range(5):
        us_usd = us_usd * (1 + us_g[t] + us_shock)
        eu = eu * (1 + eu_g[t] + eu_shock)
        us_eur = us_usd * p["fx"]
        rev = us_eur + eu
        uoi = us_eur * p["usm"] + eu * p["eum"] + rev * p["gs"]
        ebit = uoi - rev * p["lx"] - rev * p["rx"]
        nwc = rev * p["nwc"]
        fcff = ebit * (1 - p["tax"]) + rev * p["da"] - rev * p["capex"] - (nwc - nwc_prev)
        nwc_prev = nwc
        pv = pv + fcff / (1 + wacc) ** (t + 0.5)
    tv = fcff * (1 + p["tg"]) / (wacc - p["tg"]) / (1 + wacc) ** 5
    return (pv + tv + bridge) / shares

base_check = float(value(base))
excel_base = nm("BaseValue")
assert abs(base_check - excel_base) < 0.01, (base_check, excel_base)

# ---- Simulation
rng = np.random.default_rng(2026)
N = 10_000
p = dict(base)
p["usm"] = np.clip(rng.normal(base["usm"], 0.0025, N), 0.036, 0.052)
p["eum"] = np.clip(rng.normal(base["eum"], 0.0025, N), 0.031, 0.047)
us_shock = rng.normal(0, 0.01, N)
eu_shock = rng.normal(0, 0.01, N)
p["erp"] = rng.uniform(erp_dam, erp_fm, N)
p["tg"] = rng.triangular(0.010, 0.020, 0.025, N)
p["capex"] = rng.normal(base["capex"], 0.0015, N)
p["rx"] = rng.uniform(0.0005, 0.0025, N)
p["fx"] = rng.uniform(0.80, 0.92, N)
v = value(p, us_shock, eu_shock)

price, target = nm("Price"), nm("Target")
pct = lambda q: float(np.percentile(v, q))
drivers = {
    "Equity risk premium": p["erp"], "Terminal growth": p["tg"], "U.S. margin": p["usm"],
    "Europe margin": p["eum"], "U.S. growth shock": us_shock, "Europe growth shock": eu_shock,
    "Capex, % of sales": p["capex"], "€ per $": p["fx"], "Restructuring, % of sales": p["rx"],
}
corr = sorted(((k, float(np.corrcoef(x, v)[0, 1])) for k, x in drivers.items()), key=lambda kv: -abs(kv[1]))
res = dict(
    runs=N, mean=float(v.mean()), p5=pct(5), p10=pct(10), p15=pct(15), p25=pct(25), p50=pct(50), p75=pct(75), p85=pct(85), p90=pct(90), p95=pct(95),
    p_above_price=float((v > price).mean()), p_above_target=float((v > target).mean()),
    base_check=round(base_check, 4), chart=out_png,
    dists=[("U.S. underlying margin", f"Normal, mean {base['usm']:.1%}, sd 0.25pp"),
           ("Europe underlying margin", f"Normal, mean {base['eum']:.1%}, sd 0.25pp"),
           ("U.S. and Europe growth", "Base path + one shock per run, Normal sd 1.0pp, each region"),
           ("Equity risk premium", f"Uniform, {erp_dam:.2%} (Damodaran) to {erp_fm:.2%} (Forvis Mazars)"),
           ("Terminal growth", "Triangular, 1.0% / 2.0% / 2.5%"),
           ("Gross capex, % of sales", f"Normal, mean {base['capex']:.1%}, sd 0.15pp"),
           ("Restructuring, % of sales", "Uniform, 0.05% to 0.25%"),
           ("€ per $", "Uniform, 0.80 to 0.92")],
    drivers=corr,
)
json.dump(res, open(out_json, "w"), indent=1)

# ---- Chart
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
for f in font_manager.findSystemFonts():
    if "Carlito" in f: font_manager.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Carlito", "font.size": 11})
INK, MUTED, GRID, NAVY, ACC = "#1b2430", "#5b6573", "#e3e6ea", "#1f3a5f", "#b5651d"
fig, ax = plt.subplots(figsize=(8, 4.6), dpi=200)
bins = np.arange(np.floor(v.min()), np.ceil(v.max()) + 1, 1.0)
ax.hist(v, bins=bins, color=NAVY, alpha=0.85, edgecolor="white", linewidth=0.6)
ax.axvspan(res["p10"], res["p90"], color=NAVY, alpha=0.06, zorder=0)
for x, lab, col, ls in [(price, f"Share price €{price:.2f}", ACC, "-"), (res["p50"], f"Median €{res['p50']:.2f}", INK, "--")]:
    ax.axvline(x, color=col, linewidth=2, linestyle=ls)
ymax = ax.get_ylim()[1] * 1.22; ax.set_ylim(0, ymax)
ax.text(price - 0.6, ymax * 0.985, f"Share price\n€{price:.2f}", color=ACC, ha="right", va="top", fontsize=10.5, fontweight="bold")
ax.text(res["p50"] + 0.6, ymax * 0.985, f"Median\n€{res['p50']:.2f}", color=INK, ha="left", va="top", fontsize=10.5, fontweight="bold")
ax.text(res["p90"], ymax * 0.55, f"  80% of runs:\n  €{res['p10']:.0f} to €{res['p90']:.0f}", color=MUTED, ha="left", fontsize=10)
ax.set_xlabel("Value per share (€)", color=MUTED); ax.set_ylabel("Runs", color=MUTED)
for s in ["top", "right"]: ax.spines[s].set_visible(False)
for s in ["left", "bottom"]: ax.spines[s].set_color(GRID)
ax.tick_params(colors=MUTED); ax.yaxis.grid(True, color=GRID); ax.set_axisbelow(True)
ax.set_title(f"{N:,} simulated valuations of Ahold Delhaize (€ per share)",
             loc="left", color=INK, fontsize=12.5, fontweight="bold")
fig.tight_layout(); fig.savefig(out_png, facecolor="white"); print(json.dumps({k: res[k] for k in ["mean","p10","p50","p90","p_above_price","p_above_target","base_check"]}, indent=1)); print(corr)
