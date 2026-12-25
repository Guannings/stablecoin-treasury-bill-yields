"""Checks on the replication: it must reproduce the SAS listing, show which
month the listing's second regression lost, and stay in step with the
committed result files. None of them needs SAS or a download."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import replicate as rp

REPO = Path(__file__).resolve().parent.parent
TERMS = ["Intercept", "LagDSC", "SCAR", "DSC_x_SCAR", "DFF", "VOL", "POST_UST"]

# As printed in the SAS listing (results/stablecoin_results-new.pdf), 3 decimals.
LISTING = {
    "VIXCLS": {      # Table 3: baseline, VIX in levels
        "N": 74,
        "estimate": [1.953, -0.047, -1.655, -0.228, 0.920, -0.005, -1.471],
        "hac_se":   [5.002,  0.071,  7.364,  1.283, 0.136,  0.230,  2.514],
    },
    "DVIX_asrun": {  # Table 4: VIX in changes, as the program ran it
        "N": 73,
        "estimate": [2.042, -0.076, 17.002, -2.375, 0.437, -0.011, -4.164],
        "hac_se":   [2.091,  0.060,  6.011,  1.255, 0.103,  0.308,  2.331],
    },
}


@pytest.fixture(scope="module")
def panel():
    return rp.load_panel()


@pytest.fixture(scope="module")
def sample(panel):
    return rp.build(panel)


@pytest.mark.parametrize("vol", ["VIXCLS", "DVIX_asrun"])
def test_the_sas_listing_is_reproduced(sample, vol):
    fit = rp.Fit(sample, "DY3M", rp.model_terms(vol))
    assert fit.n == LISTING[vol]["N"]
    # every coefficient and every Newey-West standard error, to the printed digit
    assert np.allclose(fit.beta, LISTING[vol]["estimate"], atol=5.1e-4)
    assert np.allclose(fit.se, LISTING[vol]["hac_se"], atol=5.1e-4)


def test_the_published_p_value(sample):
    b3 = rp.Fit(sample, "DY3M", rp.model_terms("DVIX_asrun")).term("DSC_x_SCAR")
    assert b3["t"] == pytest.approx(-1.89, abs=0.005)
    assert b3["p"] == pytest.approx(0.063, abs=0.0005)


def test_building_dvix_after_the_filter_loses_march_2020_and_nothing_else(sample):
    assert len(sample) == 74 and sample["date"].iloc[0] == rp.MARCH_2020
    missing = sample.loc[sample["DVIX_asrun"].isna(), "date"].tolist()
    assert missing == [rp.MARCH_2020]
    assert sample["DVIX"].notna().all()            # built on the full panel: nothing lost
    # from April 2020 on the two versions are the same series
    later = sample[sample["date"] > rp.MARCH_2020]
    assert np.allclose(later["DVIX"], later["DVIX_asrun"])


def test_keeping_march_2020_removes_the_headline(sample):
    kept = rp.Fit(sample, "DY3M", rp.model_terms("DVIX"))
    dropped = rp.Fit(rp.without_march_2020(sample), "DY3M", rp.model_terms("DVIX"))
    # dropping the month by hand gives exactly the published regression
    as_run = rp.Fit(sample, "DY3M", rp.model_terms("DVIX_asrun"))
    assert np.allclose(dropped.beta, as_run.beta) and np.allclose(dropped.se, as_run.se)
    assert kept.n == 74 and dropped.n == 73
    assert dropped.term("DSC_x_SCAR")["p"] < 0.10
    assert kept.term("DSC_x_SCAR")["p"] > 0.50
    assert abs(kept.term("DSC_x_SCAR")["estimate"]) < 0.25 * abs(dropped.term("DSC_x_SCAR")["estimate"])


def test_scarcity_dummy_follows_proc_rank(panel, sample):
    groups = rp.sas_rank_groups(panel["bill_share"], 4)
    assert len(panel) == 76 and int((groups == 0).sum()) == 19     # floor(rank * 4 / 77) == 0
    assert int(sample["SCAR"].sum()) == 17 and int(sample["POST_UST"].sum()) == 47
    assert sample.loc[sample["date"] == rp.MARCH_2020, "SCAR"].iloc[0] == 1.0


def test_newey_west_with_no_lags_is_the_white_estimator(sample):
    terms = rp.model_terms("VIXCLS")
    fit = rp.Fit(sample, "DY3M", terms, lags=0)
    X = np.column_stack([np.ones(len(sample))] + [sample[t].to_numpy() for t in terms])
    bread = np.linalg.inv(X.T @ X)
    white = bread @ (X.T * fit.resid**2) @ X @ bread
    assert np.allclose(fit.cov_hac, white)


def test_spec_curve(panel):
    curve = rp.spec_curve(panel)
    assert len(curve) == 24
    assert curve["published"].sum() == 1 and curve["corrected"].sum() == 1
    assert curve.loc[curve["published"], "beta3"].iloc[0] == pytest.approx(-2.375, abs=5.1e-4)
    kept = curve[curve["march_2020"] == "kept"]
    dropped = curve[curve["march_2020"] == "dropped"]
    assert (kept["N"] == 74).all() and (dropped["N"] == 73).all()
    # the finding the README states: with the month kept, the interaction is
    # distinguishable from zero in one specification of twelve
    assert int((kept["p"] < 0.10).sum()) == 1
    assert int((dropped["p"] < 0.10).sum()) == 7


def test_committed_results_match_a_fresh_run():
    for name, table in rp.run_all().items():
        on_disk = pd.read_csv(REPO / "results" / f"{name}.csv")
        table = table.reset_index(drop=True).copy()
        assert list(on_disk.columns) == list(table.columns), name
        for col in table.columns:
            if pd.api.types.is_bool_dtype(table[col]):
                assert (on_disk[col].astype(bool) == table[col]).all(), (name, col)
            elif pd.api.types.is_numeric_dtype(table[col]):
                assert np.allclose(on_disk[col], table[col], rtol=1e-8, atol=1e-10, equal_nan=True), (name, col)
            else:
                # via object: an all-blank column is read back as float NaN
                assert (on_disk[col].astype(object).fillna("").astype(str)
                        == table[col].astype(object).fillna("").astype(str)).all(), (name, col)


def test_the_panel_rebuilds_from_the_raw_files(tmp_path):
    out = tmp_path / "panel.csv"
    subprocess.run([sys.executable, str(REPO / "code" / "build_data2.py"), str(out)],
                   check=True, capture_output=True)
    rebuilt = pd.read_csv(out)
    committed = pd.read_csv(REPO / "data" / "Stablecoin_data_2020_2026.csv")
    assert list(rebuilt.columns) == list(committed.columns)
    assert (rebuilt["date"] == committed["date"]).all()
    assert np.allclose(rebuilt.drop(columns="date"), committed.drop(columns="date"), rtol=0, atol=1e-6)
