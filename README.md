# stablecoin-treasury-bill-yields

![tests](https://github.com/Guannings/stablecoin-treasury-bill-yields/actions/workflows/ci.yml/badge.svg)

Does dollar-pegged stablecoin issuance push down short-term U.S. Treasury yields, and does the effect intensify when T-bills are scarce? A monthly-frequency OLS test on U.S. data from January 2020 to April 2026 (T = 76 months, N = 74 after two lags), regressing the monthly change in the 3-month T-bill yield on lagged stablecoin (USDT + USDC) market-cap growth, a bill-scarcity dummy, their interaction, and macro controls (change in the fed-funds rate, VIX, a post-UST-collapse dummy). **At this frequency there is no detectable effect.** The stablecoin coefficients have the predicted negative sign but are not distinguishable from zero: the state-dependent interaction is β₃ = −0.47 (Newey–West *t* = −0.43, *p* = 0.671) with volatility in changes and −0.23 (*t* = −0.18) with volatility in levels. An earlier version of this README reported β₃ = −2.37 (*p* = 0.063); that estimate came from a regression that had silently lost March 2020 (see [Corrections](#corrections-december-2026)). The only robust regressor is the change in the fed-funds rate. Built in SAS, with a Python replication that reproduces the SAS tables and is checked in CI.

<p align="center">
  <img src="results/spec_curve.png" alt="The interaction coefficient across 24 specifications, with 95% intervals; estimates with March 2020 dropped are more negative" width="860">
</p>

## Corrections (December 2026)

This repository was audited in December 2026. The headline result did not survive.

| What was wrong | What it did | Now |
|---|---|---|
| **The headline regression lost March 2020** | The SAS program built the change in VIX with `lag()` after the first two months had been dropped. The first month left in the sample, March 2020, therefore had no lagged VIX, and the "preferred" regression ran on 73 months instead of 74. That month is the COVID month: the 3-month yield fell 123 bp, it is a scarcity month, and it carries 40 % of the dependent variable's total variation. | ΔVIX is built on the full panel. With March 2020 kept, β₃ = −0.47 (*t* = −0.43) instead of −2.37 (*t* = −1.89). |
| **The explanation was the wrong way round** | The text said the interaction "emerges once volatility is entered as a monthly change". On a fixed sample the form of the volatility control hardly matters. What matters is whether March 2020 is in the sample. | See the [two-by-two table](#what-moves-the-interaction-the-sample-not-the-volatility-control). |
| **"Newey–West, 4 lags"** | Every reported standard error is a 2-lag Bartlett kernel, the default bandwidth `PROC AUTOREG` picks for this sample. | Stated as 2 lags; 0 to 6 lags are reported and make no difference. |
| **"Adj. R² = 0.774"** | That was R². The adjusted R² of that regression was 0.753. | Corrected. |
| **"Total stablecoin market cap"** | The panel is USDT + USDC. The total differs from it by up to $54 bn. | Described correctly; the total series is one of the alternative specifications. |
| **The rebuild commands failed** | The build scripts looked for the raw files in the working directory, and both wrote to the same output file. | They run from anywhere and write to different files. |

No data changed. `results/stablecoin_results-new.pdf` is the SAS listing from the original run and has not been regenerated; its Table 4 is the 73-month regression. `code/replicate.py` reproduces every coefficient and standard error in that listing and then adds the corrected regression.

`paper/Stablecoin-Issuance-and-US-Treasury-Bill-Yields.pdf` is the original write-up (May 2026). Its preferred-specification table and its conclusion rest on the 73-month regression. Where it differs from this README, the README is right.

## TL;DR

Interaction term β₃ (extra basis points per percentage point of lagged stablecoin growth in scarcity months):

| Specification | N | β₃ | HAC SE | t | p |
|---|---:|---:|---:|---:|---:|
| Baseline, VIX in levels | 74 | −0.228 | 1.283 | −0.18 | 0.860 |
| **VIX in changes, March 2020 kept (corrected)** | **74** | **−0.466** | **1.091** | **−0.43** | **0.671** |
| VIX in changes, March 2020 dropped (as first published) | 73 | −2.375 | 1.255 | −1.89 | 0.063 |

- **No detectable stablecoin effect.** In the corrected regression the average effect is β₁ = −0.147 (*t* = −1.57, *p* = 0.121) and the interaction is β₃ = −0.466 (*p* = 0.671). Jointly, "stablecoins have no effect" is not rejected: *F*(2,67) = 0.70, *p* = 0.502.
- **One month decides the headline.** Across 24 specifications β₃ is negative in 22. With March 2020 in the sample it is distinguishable from zero at the 10 % level in 1 of 12; with March 2020 dropped, in 7 of 12.
- **The fed-funds rate does the work.** Its coefficient is 0.92 in the baseline and 0.78 in the corrected regression (*t* = 6.7 and 11.0), not far from one-for-one pass-through.

## What the result means

With 74 monthly observations and a dependent variable whose standard deviation is 23 bp, the test has little power against the 2-to-3 bp daily-frequency effects reported in the literature. The data lean the way the front-end-demand mechanism predicts: the stablecoin coefficients are negative in almost every specification. They are also small and imprecise, and once March 2020 is in the sample there is no specification family in which the interaction is reliably different from zero.

So this repository does not show that the published daily-frequency pattern survives at monthly frequency. It shows that six years of monthly data cannot tell, and that the one estimate that looked like support depended on a single dropped observation.

## Quickstart

No SAS needed:

```bash
git clone https://github.com/Guannings/stablecoin-treasury-bill-yields.git
cd stablecoin-treasury-bill-yields
pip install -r requirements.txt
python code/replicate.py        # the SAS tables, the corrected table, the 24 specifications
python -m pytest tests          # 10 checks, no download
```

In SAS: edit the `%let LIBPATH = ...;` line at the top of `code/Stablecoin_Tbill_OLS.sas` so that it points at `data/`, then run the program. (The program sets `LIBPATH` itself, so setting it before a `%include` has no effect.) The SAS programs were corrected in December 2026 and have **not been re-run in SAS** since; a fresh run should give N = 74 in Table 4.

To rebuild the panel from the raw public sources:

```bash
python code/build_data2.py      # rewrites data/Stablecoin_data_2020_2026.csv from data/raw/
```

The rebuilt file is identical to the committed one, and a test checks that.

## What's in this repo

| Path | Purpose |
|---|---|
| `code/replicate.py` | Python replication. Reproduces the SAS listing, estimates the corrected regression, runs the 24 specifications, draws the figure. |
| `code/Stablecoin_Tbill_OLS.sas` | Primary SAS program. Import → variable construction → descriptives → OLS → Newey–West HAC → two robustness checks → residual diagnostics. |
| `code/Stablecoin_Tbill_OLS_min.sas` | The same analysis without the comments. This is the program that produced the committed listing. |
| `code/build_data2.py` | Builds the panel used in estimation (USDT + USDC) from the raw dumps. |
| `code/build_data.py` | Builds the earlier total-market-cap panel, to a separate file. Not used in estimation. |
| `data/Stablecoin_data_2020_2026.csv` | The merged monthly panel used in estimation. |
| `data/raw/` | Raw source dumps (see table below). |
| `results/*.csv`, `results/spec_curve.png` | Output of `code/replicate.py`. |
| `results/stablecoin_results-new.pdf` | SAS listing from the original run (May 2026). |
| `tests/` | Checks that the replication matches the listing, that only March 2020 was lost, and that the committed results and panel can be rebuilt. Run by CI. |
| `docs/MODEL.md` | The mathematical derivation: variables, marginal effects, HAC inference, identification. |
| `paper/Stablecoin-Issuance-and-US-Treasury-Bill-Yields.pdf` | The original write-up. Superseded by this README where they differ. |
| `references/Stablecoin_refs.ris` | Bibliography (RIS). The cited working papers themselves are copyrighted and are **not** redistributed here. |

`data/raw/` contents:

| File | Series | Source |
|---|---|---|
| `usdt.json`, `usdc.json` | Per-issuer market cap, daily. These two make up the panel's stablecoin series. | DeFiLlama API |
| `defillama.json` | Total stablecoin market cap, daily. Used only as an alternative specification. | DeFiLlama API |
| `tb3ms.csv` | 3-month T-bill rate, monthly | FRED (`TB3MS`) |
| `fedfunds.csv` | Effective fed-funds rate, monthly | FRED (`FEDFUNDS`) |
| `vixcls.csv` | CBOE VIX, daily | FRED (`VIXCLS`) |
| `mspd.json` | Marketable Treasury debt by category | U.S. Treasury Fiscal Data, MSPD Table 1 |

## Method

### Sample

Monthly U.S. data, 2020M1–2026M4. Two months are lost building the lagged-growth regressor, leaving **N = 74** observations, March 2020 to April 2026. Of these, 17 months fall in the bill-scarcity state and 47 fall after the Terra/UST collapse (June 2022 onward).

### Variables

Rate variables are in basis points; growth is in percent.

| Variable | Definition |
|---|---|
| `DY3M` | Monthly change in the 3-month T-bill yield, `100 × (TB3MS_t − TB3MS_{t-1})` |
| `LagDSC` | Lagged monthly % growth in USDT + USDC market cap, `100 × (mcap_{t-1} − mcap_{t-2}) / mcap_{t-2}` |
| `DFF` | Monthly change in the effective fed-funds rate, bp |
| `SCAR` | Bill-scarcity dummy = 1 if `bill_share` is in its bottom quartile |
| `DSC_x_SCAR` | Interaction, `LagDSC` × `SCAR` |
| `POST_UST` | 1 for months ≥ June 2022 (Terra/UST collapse) |
| `VIX`, `ΔVIX` | Monthly mean of the VIX, and its change from the previous month. The change is built on the full panel, before any month is dropped. |

### Model

The model is estimated by OLS:

```math
\Delta y_t^{3M} = \beta_0 + \beta_1\, \Delta SC_{t-1} + \beta_2\, SCAR_t + \beta_3\,(\Delta SC_{t-1} \times SCAR_t) + \beta_4\, \Delta FF_t + \beta_5\, V_t + \beta_6\, D_t^{\mathrm{UST}} + \varepsilon_t
```

where *V* is the volatility control, either the level of the VIX or its monthly change. Everything else in the model is a change, a growth rate or a 0/1 indicator, which is the argument for entering volatility as a change too.

> **Full mathematical derivation** — variable construction, the marginal-effect algebra behind H1/H2, the Newey–West HAC estimator, the joint F-tests, and the identification discussion — is in **[docs/MODEL.md](docs/MODEL.md)**.

The two hypotheses of interest are:

```math
H_1:\ \beta_1 < 0 \quad\text{(stablecoin inflows lower the average short-end yield)}
```

```math
H_2:\ \beta_3 < 0 \quad\text{(the effect is amplified when bills are scarce)}
```

and the total conditional effect during scarcity months is β₁ + β₃. Standard errors are Newey–West (Bartlett kernel, 2 lags) to handle serial correlation and heteroskedasticity in the monthly residuals, and t-statistics are referred to *t*(N − 7). The joint F-tests use the classical covariance matrix, as in the SAS output.

## Data sources

- **Stablecoin market cap:** DeFiLlama API — circulating USDT plus USDC, the two fiat-reserve-backed issuers, resampled to end-of-month and converted to USD billions.
- **Interest rates and volatility:** FRED — `TB3MS` (3-month secondary-market T-bill rate), `FEDFUNDS` (effective fed-funds rate), `VIXCLS` (CBOE VIX, monthly mean of daily closes).
- **Bill scarcity:** U.S. Treasury Fiscal Data API, Monthly Statement of the Public Debt (MSPD) Table 1 — marketable bills as a share of total marketable debt; the bottom quartile of this share defines the scarcity state.

## Results

### Baseline regression — VIX in levels, N = 74, R² = 0.770, adj. R² = 0.749

| Variable | Estimate | HAC SE | t | p |
|---|---:|---:|---:|---:|
| Intercept | 1.953 | 5.002 | 0.39 | 0.697 |
| LagDSC | −0.047 | 0.071 | −0.66 | 0.510 |
| SCAR | −1.655 | 7.364 | −0.22 | 0.823 |
| **LagDSC × SCAR** | **−0.228** | **1.283** | **−0.18** | **0.860** |
| DFF | 0.920 | 0.136 | 6.74 | <0.001 |
| VIX (level) | −0.005 | 0.230 | −0.02 | 0.983 |
| POST_UST | −1.471 | 2.514 | −0.59 | 0.560 |

Joint tests: no stablecoin effect, *F*(2,67) = 0.07, *p* = 0.929; total scarcity effect β₁ + β₃ = 0, *F*(1,67) = 0.06, *p* = 0.800. Signs are as predicted on both stablecoin terms; neither is individually or jointly significant.

### Corrected regression — VIX in changes, N = 74, R² = 0.815, adj. R² = 0.798

| Variable | Estimate | HAC SE | t | p |
|---|---:|---:|---:|---:|
| Intercept | 2.223 | 2.503 | 0.89 | 0.378 |
| LagDSC | −0.147 | 0.093 | −1.57 | 0.121 |
| SCAR | 3.876 | 4.385 | 0.88 | 0.380 |
| **LagDSC × SCAR** | **−0.466** | **1.091** | **−0.43** | **0.671** |
| DFF | 0.777 | 0.071 | 10.95 | <0.001 |
| ΔVIX | −0.968 | 0.397 | −2.44 | 0.017 |
| POST_UST | −2.498 | 2.538 | −0.98 | 0.328 |

Joint tests: no stablecoin effect, *F*(2,67) = 0.70, *p* = 0.502; total scarcity effect β₁ + β₃ = 0, *F*(1,67) = 0.51, *p* = 0.480. With all 74 months the change in VIX is itself significant (−0.97 bp per VIX point, *p* = 0.017), which it was not when March 2020 was missing.

### As first published — VIX in changes, N = 73, R² = 0.774, adj. R² = 0.753

The same regression without March 2020, as the SAS program ran it. Kept here because it is what the listing and the paper report.

| Variable | Estimate | HAC SE | t | p |
|---|---:|---:|---:|---:|
| Intercept | 2.042 | 2.091 | 0.98 | 0.332 |
| LagDSC | −0.076 | 0.060 | −1.26 | 0.214 |
| SCAR | 17.002 | 6.011 | 2.83 | 0.006 |
| **LagDSC × SCAR** | **−2.375** | **1.255** | **−1.89** | **0.063** |
| DFF | 0.437 | 0.103 | 4.23 | <0.001 |
| ΔVIX | −0.011 | 0.308 | −0.04 | 0.971 |
| POST_UST | −4.164 | 2.331 | −1.79 | 0.079 |

### What moves the interaction: the sample, not the volatility control

| β₃ (HAC t, p) | March 2020 kept, N = 74 | March 2020 dropped, N = 73 |
|---|---:|---:|
| VIX in levels | −0.23 (t = −0.18, p = 0.860) | −1.75 (t = −1.43, p = 0.156) |
| VIX in changes | **−0.47 (t = −0.43, p = 0.671)** | −2.37 (t = −1.89, p = 0.063) |

Reading down a column, changing the volatility control moves β₃ by 0.24 to 0.62. Reading across a row, dropping one month moves it by 1.52 to 1.91. The first version of this README compared the top-left cell with the bottom-right one and attributed the whole difference to the volatility control.

### Twenty-four specifications

Two stablecoin series, three definitions of scarcity, two volatility controls, with and without March 2020. The number in brackets after each scarcity definition is the count of scarcity months with March 2020 kept.

| Stablecoin series | Scarcity months | Volatility | March 2020 kept: β₃ (t, p) | March 2020 dropped: β₃ (t, p) |
|---|---|---|---:|---:|
| USDT + USDC | bottom quartile (17) | VIX level | −0.23 (−0.18, 0.860) | −1.75 (−1.43, 0.156) |
| USDT + USDC | bottom quartile (17) | VIX change | −0.47 (−0.43, 0.671) | −2.37 (−1.89, 0.063) |
| USDT + USDC | bottom third (23) | VIX level | 0.63 (0.72, 0.472) | −0.61 (−0.77, 0.444) |
| USDT + USDC | bottom third (23) | VIX change | 0.27 (0.33, 0.745) | −1.17 (−1.17, 0.246) |
| USDT + USDC | bottom fifth (13) | VIX level | −1.14 (−0.34, 0.736) | −0.89 (−0.32, 0.753) |
| USDT + USDC | bottom fifth (13) | VIX change | −0.65 (−0.22, 0.824) | −1.77 (−0.64, 0.522) |
| all stablecoins | bottom quartile (17) | VIX level | −0.47 (−1.08, 0.285) | −0.86 (−4.04, <0.001) |
| all stablecoins | bottom quartile (17) | VIX change | −0.41 (−1.13, 0.261) | −1.16 (−5.30, <0.001) |
| all stablecoins | bottom third (23) | VIX level | −0.10 (−0.20, 0.846) | −0.59 (−2.31, 0.024) |
| all stablecoins | bottom third (23) | VIX change | −0.10 (−0.23, 0.819) | −0.95 (−3.20, 0.002) |
| all stablecoins | bottom fifth (13) | VIX level | −1.06 (−2.10, 0.040) | −0.63 (−1.72, 0.090) |
| all stablecoins | bottom fifth (13) | VIX change | −0.69 (−1.63, 0.109) | −0.88 (−2.97, 0.004) |

β₃ is negative in 22 of the 24. With March 2020 kept it is below the 10 % level once in twelve (all stablecoins, bottom fifth, VIX in levels: −1.06, *p* = 0.040), which is about what chance alone would give. With March 2020 dropped it is below 10 % in 7 of twelve and below 5 % in 5. The most striking case is the total stablecoin series with the bottom-quartile dummy and VIX in changes: *t* = −5.30 without March 2020, *t* = −1.13 with it.

The number of Newey–West lags does not matter:

| Newey–West lags | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| t of β₃, March 2020 kept | −0.48 | −0.44 | −0.43 | −0.42 | −0.43 | −0.46 | −0.49 |
| t of β₃, March 2020 dropped | −2.14 | −1.93 | −1.89 | −1.93 | −1.98 | −2.10 | −2.25 |

## Caveats and known limitations

- **Monthly aggregation is low-powered.** The literature identifies the effect on daily data with instruments; collapsing to monthly OLS discards most of the variation. A non-rejection here is weak evidence, not evidence of no effect.
- **No causal identification.** Lagging the stablecoin regressor and adding macro controls mitigates but does not eliminate simultaneity; this is descriptive multiple regression, not an IV or event-study design.
- **The scarcity state is the hiking cycle.** The 17 scarcity months are March 2020, December 2021, and the fifteen months from March 2022 through May 2023, which is most of the 2022–2023 hiking cycle. The dummy cannot separate "bills are scarce" from "policy is tightening". Adding next month's fed-funds change, as a crude proxy for the expected policy path, moves β₃ to +1.11 (t = 1.82, p = 0.074) with March 2020 kept and to −0.16 (t = -0.20, p = 0.843) without it.
- **One observation carries 40 % of the variation.** Any result on this sample should be shown with and without March 2020.
- **Little stablecoin variation inside scarcity months.** Lagged growth has a standard deviation of 11.0 pp over the full sample and 3.4 pp in scarcity months. The earlier "50 bp per two-standard-deviation inflow" applied the full-sample figure to a slope estimated on the scarcity months.
- **Timing.** `TB3MS` is a monthly average and the market cap is an end-of-month value, so the yield change in month *t* overlaps the stablecoin flow of month *t* − 1 rather than following it.
- **An extreme growth month.** USDT + USDC grew 68.5 % in April 2020, by far the largest value in the sample.
- **Fat-tailed residuals.** The baseline residuals have excess kurtosis 3.52 (a normal distribution has 0). The HAC standard errors do not rely on normality, but 74 observations is a small sample for asymptotic inference.
- **Short, unusual sample.** 2020–2026 spans COVID, the fastest hiking cycle in decades, and the Terra/UST collapse.

## Future work

- A daily-frequency event study of large mints and burns, using the daily issuer series already in `data/raw/`.
- A market-based scarcity measure (the bill rate against the overnight reverse-repo rate, debt-ceiling windows) in place of the quartile dummy.
- End-of-month bill yields, so that the lag separates the two windows.
- Per-issuer decomposition (USDT vs USDC).

## References

Full bibliography in [`references/Stablecoin_refs.ris`](references/Stablecoin_refs.ris). Key sources:

- Ahmed, R., & Aldasoro, I. (2025). *Stablecoins and Safe Asset Prices.* BIS Working Paper No. 1270.
- Jacewitz, S. (2025). *Stablecoins Could Increase Treasury Demand, but Only by Reducing Demand for Other Assets.* Federal Reserve Bank of Kansas City.
- Ante, L., Saggu, A., & Fiedler, I. (2025). *The Stablecoin Discount.* arXiv:2505.12413.
- Vayanos, D., & Vila, J.-L. (2021). *A Preferred-Habitat Model of the Term Structure of Interest Rates.* NBER WP 15487.
- Greenwood, R., & Vayanos, D. (2014). *Bond Supply and Excess Bond Returns.* NBER WP 13806.

The cited working papers are copyrighted by their respective publishers and are **not** redistributed here.

## License

Code: MIT (see `LICENSE`). The paper PDF and figures are the author's academic work, © 2026 PARVAUX, all rights reserved.

---

## Notes

**Development.** The research question, specification, and interpretation are my own; AI assistance was used for coding and drafting. The December 2026 correction (the replication script, the sample fix and this rewrite) was carried out with Claude Code.

**Scope.** Produced as an undergraduate Econometrics report. For educational and research purposes only — not financial advice, and not a causal estimate. A non-rejection of the null is not evidence that the null is true, and the reported magnitudes are best read as rough conditional correlations from a short monthly sample. Raw data are redistributed as static dumps for reproducibility and may differ from providers' current values. Software provided "as is", without warranty of any kind.
