"""Fallback profile used when Yahoo's quote service refuses the server."""

import datetime as dt

import numpy as np
import pandas as pd
import pytest

from app.data.yahoo_fallback import build_info, clean_label, market_for, monthly_beta, trailing_dividends, yahoo_key
from tests.fixtures.acme import acme_financials


def test_market_for_suffixes():
    assert market_for("RELIANCE.NS") == ("India", "^NSEI")
    assert market_for("500325.BO") == ("India", "^BSESN")
    assert market_for("VOD.L") == ("United Kingdom", "^FTSE")
    assert market_for("KO") == ("United States", "^GSPC")


def test_labels_and_keys_match_quote_service_format():
    assert clean_label("Beverages—Non-Alcoholic") == "Beverages - Non-Alcoholic"
    assert clean_label("Banks—Regional") == "Banks - Regional"
    assert yahoo_key("Beverages - Non-Alcoholic") == "beverages-non-alcoholic"
    assert yahoo_key("Oil & Gas Refining & Marketing") == "oil-gas-refining-marketing"
    assert yahoo_key(None) is None


def test_monthly_beta_recovers_known_slope():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2021-01-31", periods=61, freq="ME")
    market_ret = rng.normal(0.01, 0.04, 60)
    stock_ret = 1.5 * market_ret + rng.normal(0, 0.005, 60)
    market = pd.Series(100 * np.cumprod(np.r_[1, 1 + market_ret]), index=idx)
    stock = pd.Series(50 * np.cumprod(np.r_[1, 1 + stock_ret]), index=idx)
    assert monthly_beta(stock, market) == pytest.approx(1.5, abs=0.05)


def test_monthly_beta_needs_two_years():
    idx = pd.date_range("2024-01-31", periods=12, freq="ME")
    s = pd.Series(np.linspace(10, 12, 12), index=idx)
    assert monthly_beta(s, s) is None


def test_trailing_dividends_last_365_days():
    now = dt.datetime(2026, 12, 1, tzinfo=dt.UTC)
    idx = pd.DatetimeIndex(["2025-06-01", "2026-03-01", "2026-09-01"], tz="UTC")
    divs = pd.Series([0.5, 0.52, 0.52], index=idx)
    assert trailing_dividends(divs, now) == pytest.approx(1.04)
    assert trailing_dividends(pd.Series(dtype=float), now) is None


def test_build_info_matches_quote_service_shape():
    latest = acme_financials().years[-1]  # 100 shares, debt 300, cash 100, EBITDA 200
    meta = {"regularMarketPrice": 12.0, "currency": "USD", "longName": "Acme Corp", "fullExchangeName": "NYSE",
            "fiftyTwoWeekLow": 9.5, "fiftyTwoWeekHigh": 14.0, "instrumentType": "EQUITY"}
    search = {"symbol": "ACME", "sector": "Industrials", "industry": "Specialty Industrial Machinery"}
    info = build_info("ACME", meta, latest, 1.0, search, 0.8)
    assert info["marketCap"] == pytest.approx(1200.0)
    assert info["enterpriseValue"] == pytest.approx(1400.0)
    assert info["trailingEps"] == pytest.approx(latest.net_income / 100)
    assert info["industryKey"] == "specialty-industrial-machinery"
    assert info["country"] == "United States"
    assert info["dividendRate"] == 0.8
    assert "_fallback_note" in info


def test_build_info_minor_units_and_missing_shares():
    latest = acme_financials().years[-1]
    info = build_info("ACME.L", {"regularMarketPrice": 1200.0, "currency": "GBp"}, latest, 0.01, None, None)
    assert info["marketCap"] == pytest.approx(12.0 * 100)  # price converted from pence to pounds
    assert info["trailingEps"] == pytest.approx(latest.net_income / 100 / 0.01)  # quoted in pence, like the quote service
    no_shares = latest.model_copy(update={"shares_outstanding": None})
    with pytest.raises(ValueError):
        build_info("ACME", {"regularMarketPrice": 12.0}, no_shares, 1.0, None, None)


def test_backup_peers_prefers_industry_then_sector():
    from app.data.peers import backup_peers
    from tests.fixtures.acme import acme_profile

    ko = acme_profile("KO", industry="Beverages - Non-Alcoholic", sector="Consumer Defensive")
    peers = backup_peers(ko)
    assert peers[:4] == ["PEP", "KDP", "MNST", "CELH"]
    assert "KO" not in peers and "WMT" in peers
    assert backup_peers(acme_profile("X", industry="Unknown", sector="Unknown")) == []
