#!/usr/bin/env python3
"""Replicate, correct and stress-test the regressions without SAS.

    python code/replicate.py

What it does:
  1. Rebuilds the model variables exactly as the SAS programs did and
     reproduces the two regressions in the SAS listing
     (results/stablecoin_results-new.pdf): the baseline with VIX in levels
     (N = 74) and the "preferred" one with VIX in changes.
  2. Shows why the second one had N = 73. The SAS program built the change
     in VIX with lag() *after* dropping the first two months, so the first
     month left in the sample, March 2020, had no lagged VIX and fell out.
  3. Re-estimates that regression with March 2020 kept (N = 74).
  4. Runs 24 specifications: stablecoin series x scarcity threshold x
     volatility control x whether March 2020 is in the sample.

Standard errors are Newey-West with a Bartlett kernel and 2 lags and no
small-sample correction, with t-statistics referred to t(N - k). That is
what PROC AUTOREG ... / covest=neweywest produced for this sample: all 14
standard errors in the listing are matched to the printed digit.

Outputs, in results/:
  published_tables.csv   the two regressions in the SAS listing, reproduced
  corrected_table.csv    VIX in changes with March 2020 kept
  two_by_two.csv         beta3 by volatility control and by sample
  spec_curve.csv         beta3 across the 24 specifications
  hac_lags.csv           t-statistic of beta3 for 0 to 6 Newey-West lags
  extra_checks.csv       joint tests, the fed-funds-lead check, diagnostics
  spec_curve.png         the 24 estimates with 95% intervals
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

REPO = Path(__file__).resolve().parent.parent
PANEL_PATH = REPO / "data" / "Stablecoin_data_2020_2026.csv"
TOTAL_CAP_PATH = REPO / "data" / "raw" / "defillama.json"
RESULTS = REPO / "results"

HAC_LAGS = 2
MARCH_2020 = pd.Timestamp("2020-03-01")
POST_UST_START = pd.Timestamp("2022-06-01")
BASE_TERMS = ["LagDSC", "SCAR", "DSC_x_SCAR", "DFF"]


# ---------------------------------------------------------------- data
def load_panel(path=PANEL_PATH):
    panel = pd.read_csv(path, parse_dates=["date"]).sort_values("date").reset_index(drop=True)
    panel["mcap_total_bn"] = panel["date"].map(total_cap_series())
    return panel


def total_cap_series(path=TOTAL_CAP_PATH):
    """End-of-month total USD-pegged stablecoin supply, USD billions (DeFiLlama).

    The committed panel uses USDT + USDC only; this is the wider series the
    first version of the report used, kept as an alternative specification.
    """
    with open(path) as f:
        raw = json.load(f)
    rows = []
    for row in raw:
        value = row.get("totalCirculatingUSD", {})
        mcap = float(value.get("peggedUSD", 0)) if isinstance(value, dict) else float(value or 0)
        rows.append((datetime.fromtimestamp(int(row["date"]), timezone.utc).date(), mcap))
    daily = pd.DataFrame(rows, columns=["date", "mcap"])
    daily["date"] = pd.to_datetime(daily["date"])
    eom = daily.set_index("date").sort_index()["mcap"].resample("ME").last()
    eom.index = eom.index.to_period("M").to_timestamp()
    return eom / 1e9


def sas_rank_groups(values, groups):
    """PROC RANK GROUPS=g: floor(rank * g / (n + 1)), ties given their mean rank."""
    ranks = values.rank(method="average")
    return np.floor(ranks * groups / (len(values) + 1))


def build(panel, series="mcap_bn", groups=4):
    """The estimation sample, built the way the SAS programs build it.

    Two versions of the change in VIX are kept:
      DVIX        built on the full panel, before any month is dropped
      DVIX_asrun  built after the first two months are dropped, as the SAS
                  programs did; it is missing in March 2020
    """
    x = panel.copy()
    x["LagDSC"] = 100 * (x[series].shift(1) - x[series].shift(2)) / x[series].shift(2)
    x["DY3M"] = 100 * x["TB3MS"].diff()
    x["DFF"] = 100 * x["FEDFUNDS"].diff()
    x["POST_UST"] = (x["date"] >= POST_UST_START).astype(float)
    x["SCAR"] = (sas_rank_groups(x["bill_share"], groups) == 0).astype(float)
    x["DSC_x_SCAR"] = x["LagDSC"] * x["SCAR"]
    x["DVIX"] = x["VIXCLS"].diff()
    x["DFF_lead"] = x["DFF"].shift(-1)
    sample = x.dropna(subset=["DY3M", "LagDSC", "DFF", "VIXCLS"]).reset_index(drop=True)
    sample["DVIX_asrun"] = sample["VIXCLS"].diff()
    return sample


# ---------------------------------------------------------------- estimation
class Fit:
    def __init__(self, frame, y, terms, lags=HAC_LAGS):
        frame = frame.dropna(subset=[y] + terms)
        self.terms = ["Intercept"] + terms
        self.dates = frame["date"].reset_index(drop=True)
        X = np.column_stack([np.ones(len(frame))] + [frame[t].to_numpy(dtype=float) for t in terms])
        Y = frame[y].to_numpy(dtype=float)
        self.n, self.k = X.shape
        self.df = self.n - self.k
        xtx_inv = np.linalg.inv(X.T @ X)
        self.beta = xtx_inv @ X.T @ Y
        self.resid = Y - X @ self.beta
        tss = (Y - Y.mean()) @ (Y - Y.mean())
        self.r2 = 1 - self.resid @ self.resid / tss
        self.adj_r2 = 1 - (1 - self.r2) * (self.n - 1) / self.df
        # classical covariance, used for the joint F-tests as PROC REG does
        self.cov_ols = xtx_inv * (self.resid @ self.resid / self.df)
        # Newey-West: Bartlett weights 1 - j/(L+1), no small-sample correction
        xu = X * self.resid[:, None]
        s = xu.T @ xu
        for j in range(1, lags + 1):
            gamma = xu[j:].T @ xu[:-j]
            s += (1 - j / (lags + 1)) * (gamma + gamma.T)
        self.cov_hac = xtx_inv @ s @ xtx_inv
        self.se = np.sqrt(np.diag(self.cov_hac))
        self.t = self.beta / self.se
        self.p = 2 * stats.t.sf(np.abs(self.t), self.df)

    def term(self, name):
        i = self.terms.index(name)
        return {"estimate": self.beta[i], "hac_se": self.se[i], "t": self.t[i], "p": self.p[i]}

    def table(self):
        return pd.DataFrame({"term": self.terms, "estimate": self.beta, "hac_se": self.se,
                             "t": self.t, "p": self.p})

    def f_test(self, restrictions):
        """Classical F-test of R beta = 0; `restrictions` is a list of {term: weight}."""
        R = np.zeros((len(restrictions), self.k))
        for row, weights in enumerate(restrictions):
            for name, w in weights.items():
                R[row, self.terms.index(name)] = w
        rb = R @ self.beta
        f = float(rb @ np.linalg.inv(R @ self.cov_ols @ R.T) @ rb / len(restrictions))
        return {"F": f, "df1": len(restrictions), "df2": self.df,
                "p": float(stats.f.sf(f, len(restrictions), self.df))}


def model_terms(vol):
    """Regressors for a given volatility control: 'VIXCLS', 'DVIX' or 'DVIX_asrun'."""
    return BASE_TERMS + [vol, "POST_UST"]


def without_march_2020(sample):
    return sample[sample["date"] != MARCH_2020]


# ---------------------------------------------------------------- tables
def published_tables(sample):
    """The two regressions in the SAS listing."""
    out = []
    for label, vol in (("baseline: VIX in levels", "VIXCLS"),
                       ("as run: VIX in changes, March 2020 dropped by the lag", "DVIX_asrun")):
        fit = Fit(sample, "DY3M", model_terms(vol))
        table = fit.table()
        table.insert(0, "model", label)
        table["N"], table["R2"], table["adj_R2"] = fit.n, fit.r2, fit.adj_r2
        out.append(table)
    return pd.concat(out, ignore_index=True)


def corrected_table(sample):
    fit = Fit(sample, "DY3M", model_terms("DVIX"))
    table = fit.table()
    table.insert(0, "model", "corrected: VIX in changes, March 2020 kept")
    table["N"], table["R2"], table["adj_R2"] = fit.n, fit.r2, fit.adj_r2
    return table


def two_by_two(sample):
    rows = []
    for vol, vol_label in (("VIXCLS", "VIX level"), ("DVIX", "VIX change")):
        for dropped in (False, True):
            frame = without_march_2020(sample) if dropped else sample
            fit = Fit(frame, "DY3M", model_terms(vol))
            rows.append({"volatility": vol_label,
                         "march_2020": "dropped" if dropped else "kept",
                         "N": fit.n, **{f"beta3_{k}": v for k, v in fit.term("DSC_x_SCAR").items()},
                         "beta1_estimate": fit.term("LagDSC")["estimate"], "beta1_t": fit.term("LagDSC")["t"],
                         "scar_estimate": fit.term("SCAR")["estimate"], "scar_t": fit.term("SCAR")["t"]})
    return pd.DataFrame(rows)


SERIES = (("mcap_bn", "USDT + USDC"), ("mcap_total_bn", "all stablecoins"))
THRESHOLDS = ((4, "bottom quartile"), (3, "bottom third"), (5, "bottom fifth"))
VOLS = (("VIXCLS", "VIX level"), ("DVIX", "VIX change"))


def spec_curve(panel):
    rows = []
    for series, series_label in SERIES:
        for groups, threshold_label in THRESHOLDS:
            sample = build(panel, series, groups)
            for vol, vol_label in VOLS:
                for dropped in (False, True):
                    frame = without_march_2020(sample) if dropped else sample
                    fit = Fit(frame, "DY3M", model_terms(vol))
                    b3 = fit.term("DSC_x_SCAR")
                    half = stats.t.ppf(0.975, fit.df) * b3["hac_se"]
                    rows.append({
                        "series": series_label, "scarcity": threshold_label,
                        "volatility": vol_label, "march_2020": "dropped" if dropped else "kept",
                        "N": fit.n, "scarcity_months": int(frame["SCAR"].sum()),
                        "beta3": b3["estimate"], "hac_se": b3["hac_se"], "t": b3["t"], "p": b3["p"],
                        "ci95_lo": b3["estimate"] - half, "ci95_hi": b3["estimate"] + half,
                        "published": (series == "mcap_bn" and groups == 4 and vol == "DVIX" and dropped),
                        "corrected": (series == "mcap_bn" and groups == 4 and vol == "DVIX" and not dropped),
                    })
    return pd.DataFrame(rows)


def hac_lags_table(sample):
    rows = []
    for label, frame in (("as published (March 2020 dropped)", without_march_2020(sample)),
                         ("corrected (March 2020 kept)", sample)):
        for lags in range(0, 7):
            fit = Fit(frame, "DY3M", model_terms("DVIX"), lags=lags)
            rows.append({"model": label, "lags": lags, **fit.term("DSC_x_SCAR")})
    return pd.DataFrame(rows)


def extra_checks(sample):
    rows = []

    def add(check, value, note=""):
        rows.append({"check": check, "value": value, "note": note})

    base = Fit(sample, "DY3M", model_terms("VIXCLS"))
    corr = Fit(sample, "DY3M", model_terms("DVIX"))
    for label, fit in (("baseline", base), ("corrected", corr)):
        both = fit.f_test([{"LagDSC": 1}, {"DSC_x_SCAR": 1}])
        total = fit.f_test([{"LagDSC": 1, "DSC_x_SCAR": 1}])
        add(f"{label}: F, beta1 = beta3 = 0", both["F"], f"F({both['df1']},{both['df2']}), p = {both['p']:.3f}")
        add(f"{label}: F, beta1 + beta3 = 0", total["F"], f"F({total['df1']},{total['df2']}), p = {total['p']:.3f}")

    dy = sample["DY3M"]
    share = float(((dy - dy.mean()) ** 2)[sample["date"] == MARCH_2020].iloc[0] / ((dy - dy.mean()) ** 2).sum())
    add("March 2020: change in the 3-month yield, bp", float(dy[sample["date"] == MARCH_2020].iloc[0]))
    add("March 2020: share of the dependent variable's total sum of squares", share)
    add("March 2020: scarcity dummy", float(sample.loc[sample["date"] == MARCH_2020, "SCAR"].iloc[0]))

    scar = sample[sample["SCAR"] == 1]
    add("scarcity months in the sample", float(len(scar)), ", ".join(scar["date"].dt.strftime("%Y-%m")))
    add("lagged stablecoin growth: sd, all months, pp", float(sample["LagDSC"].std()))
    add("lagged stablecoin growth: sd, scarcity months, pp", float(scar["LagDSC"].std()),
        f"range {scar['LagDSC'].min():.1f} to {scar['LagDSC'].max():.1f}")

    # Next month's fed-funds change as a crude proxy for the expected policy path.
    for dropped in (False, True):
        frame = without_march_2020(sample) if dropped else sample
        fit = Fit(frame, "DY3M", model_terms("DVIX") + ["DFF_lead"])
        b3 = fit.term("DSC_x_SCAR")
        add(f"with next month's fed-funds change added, March 2020 {'dropped' if dropped else 'kept'}: beta3",
            b3["estimate"], f"t = {b3['t']:.2f}, p = {b3['p']:.3f}, N = {fit.n}")

    # Residual moments as PROC UNIVARIATE prints them (bias-corrected; kurtosis is EXCESS kurtosis).
    add("baseline residuals: standard deviation, bp", float(base.resid.std(ddof=1)))
    add("baseline residuals: skewness", float(stats.skew(base.resid, bias=False)))
    add("baseline residuals: excess kurtosis", float(stats.kurtosis(base.resid, bias=False)),
        "a normal distribution has 0")
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- figure
def plot_spec_curve(curve, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    c = curve.sort_values("beta3").reset_index(drop=True)
    x = np.arange(len(c))
    kept = c["march_2020"] == "kept"
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(11, 7.5), sharex=True,
                                      gridspec_kw={"height_ratios": [3, 2], "hspace": 0.05})

    for mask, color, label in ((kept, "#1b6ca8", "March 2020 kept"),
                               (~kept, "#c0392b", "March 2020 dropped")):
        top.errorbar(x[mask], c.loc[mask, "beta3"],
                     yerr=[c.loc[mask, "beta3"] - c.loc[mask, "ci95_lo"],
                           c.loc[mask, "ci95_hi"] - c.loc[mask, "beta3"]],
                     fmt="o", color=color, ecolor=color, elinewidth=1.2, capsize=2.5,
                     markersize=6, label=label)
    for flag, text in (("published", "published\nheadline"), ("corrected", "same model,\nMarch 2020 kept")):
        row = c[c[flag]].iloc[0]
        top.annotate(text, xy=(row.name, row["beta3"]), xytext=(row.name + 0.6, row["ci95_lo"] - 1.3),
                     fontsize=9, ha="left", va="top",
                     arrowprops={"arrowstyle": "-", "color": "0.3", "linewidth": 0.8})
    top.axhline(0, color="0.4", linewidth=0.9)
    top.set_ylabel(r"$\hat\beta_3$: extra bp per pp of stablecoin growth" "\nin scarcity months, with 95% interval")
    top.set_title("The interaction coefficient across 24 specifications")
    top.legend(loc="lower right", frameon=True)
    top.grid(axis="y", alpha=0.3)

    rows = [("series", "USDT + USDC"), ("series", "all stablecoins"),
            ("scarcity", "bottom quartile"), ("scarcity", "bottom third"), ("scarcity", "bottom fifth"),
            ("volatility", "VIX level"), ("volatility", "VIX change"),
            ("march_2020", "kept"), ("march_2020", "dropped")]
    labels = ["USDT + USDC", "all stablecoins", "scarcity: bottom quartile", "scarcity: bottom third",
              "scarcity: bottom fifth", "VIX in levels", "VIX in changes",
              "March 2020 kept", "March 2020 dropped"]
    for y, (column, value) in enumerate(rows):
        on = c[column] == value
        bottom.scatter(x[on], np.full(on.sum(), y), s=28,
                       color=np.where(kept[on], "#1b6ca8", "#c0392b"))
        bottom.scatter(x[~on], np.full((~on).sum(), y), s=8, color="0.85")
    bottom.set_yticks(range(len(rows)))
    bottom.set_yticklabels(labels, fontsize=9)
    bottom.invert_yaxis()
    bottom.set_xticks([])
    bottom.set_xlabel("specifications, sorted by the estimate")
    for spine in ("top", "right", "bottom"):
        bottom.spines[spine].set_visible(False)
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


# ---------------------------------------------------------------- run
def run_all(panel=None):
    panel = load_panel() if panel is None else panel
    sample = build(panel)
    return {
        "published_tables": published_tables(sample),
        "corrected_table": corrected_table(sample),
        "two_by_two": two_by_two(sample),
        "spec_curve": spec_curve(panel),
        "hac_lags": hac_lags_table(sample),
        "extra_checks": extra_checks(sample),
    }


def main():
    pd.set_option("display.width", 200)
    panel = load_panel()
    sample = build(panel)
    dropped = sample.loc[sample["DVIX_asrun"].isna(), "date"].dt.strftime("%Y-%m").tolist()
    print(f"Sample: {len(sample)} months, {sample['date'].iloc[0]:%Y-%m} to {sample['date'].iloc[-1]:%Y-%m}; "
          f"{int(sample['SCAR'].sum())} scarcity months, {int(sample['POST_UST'].sum())} months from June 2022.")
    print(f"Months without a lagged VIX when the change is built after the filter: {dropped}")

    tables = run_all(panel)
    RESULTS.mkdir(exist_ok=True)
    for name, table in tables.items():
        table.to_csv(RESULTS / f"{name}.csv", index=False)

    for model, table in tables["published_tables"].groupby("model", sort=False):
        print(f"\n{model}  (N = {int(table['N'].iloc[0])}, R2 = {table['R2'].iloc[0]:.3f}, "
              f"adj. R2 = {table['adj_R2'].iloc[0]:.3f})")
        print(table[["term", "estimate", "hac_se", "t", "p"]].round(3).to_string(index=False))
    table = tables["corrected_table"]
    print(f"\n{table['model'].iloc[0]}  (N = {int(table['N'].iloc[0])}, R2 = {table['R2'].iloc[0]:.3f}, "
          f"adj. R2 = {table['adj_R2'].iloc[0]:.3f})")
    print(table[["term", "estimate", "hac_se", "t", "p"]].round(3).to_string(index=False))

    print("\nbeta3 by volatility control and sample:")
    print(tables["two_by_two"][["volatility", "march_2020", "N", "beta3_estimate", "beta3_hac_se",
                                "beta3_t", "beta3_p"]].round(3).to_string(index=False))

    curve = tables["spec_curve"]
    kept = curve[curve["march_2020"] == "kept"]
    out = curve[curve["march_2020"] == "dropped"]
    print(f"\n24 specifications: beta3 from {curve['beta3'].min():.2f} to {curve['beta3'].max():.2f}; "
          f"negative in {(curve['beta3'] < 0).sum()}.")
    print(f"  March 2020 kept:    p < 0.10 in {(kept['p'] < 0.10).sum()} of {len(kept)}, "
          f"p < 0.05 in {(kept['p'] < 0.05).sum()}")
    print(f"  March 2020 dropped: p < 0.10 in {(out['p'] < 0.10).sum()} of {len(out)}, "
          f"p < 0.05 in {(out['p'] < 0.05).sum()}")

    plot_spec_curve(curve, RESULTS / "spec_curve.png")
    print(f"\nWrote {len(tables)} tables and spec_curve.png to {RESULTS.relative_to(REPO)}/")


if __name__ == "__main__":
    main()
