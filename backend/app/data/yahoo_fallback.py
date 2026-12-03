"""Rebuild a company profile when Yahoo's quote service refuses this server.

Yahoo's "quoteSummary" service (what yfinance's ``Ticker.info`` reads) needs a session token and is
often refused to shared cloud servers, while the chart, search and financial-statement services keep
working. These helpers assemble the same fields from those services, so valuations still run:

* name, price, currency, exchange, 52-week range  → chart metadata
* sector, industry                                → search
* shares, debt, cash, EBITDA, revenue, EPS        → financial statements
* beta                                            → computed by the provider for every company (see monthly_beta)
* dividend per share                              → trailing 12 months of dividends in the chart data
"""

from __future__ import annotations

import datetime as dt
import math
import re
from typing import Any

import pandas as pd

from app.schemas.company import FinancialYear

#: Listing suffix → (country used for market defaults, benchmark index for beta).
SUFFIX_MARKETS: dict[str, tuple[str, str]] = {
    ".NS": ("India", "^NSEI"),
    ".BO": ("India", "^BSESN"),
    ".L": ("United Kingdom", "^FTSE"),
    ".T": ("Japan", "^N225"),
    ".DE": ("Germany", "^GDAXI"),
    ".PA": ("France", "^FCHI"),
    ".AS": ("Netherlands", "^AEX"),
    ".SW": ("Switzerland", "^SSMI"),
    ".TO": ("Canada", "^GSPTSE"),
    ".AX": ("Australia", "^AXJO"),
    ".KS": ("South Korea", "^KS11"),
    ".TW": ("Taiwan", "^TWII"),
    ".HK": ("China", "^HSI"),
}
DEFAULT_MARKET = ("United States", "^GSPC")
MIN_BETA_MONTHS = 24


def market_for(ticker: str) -> tuple[str, str]:
    """Country and benchmark index implied by the ticker's exchange suffix (US if none)."""
    for suffix, market in SUFFIX_MARKETS.items():
        if ticker.upper().endswith(suffix):
            return market
    return DEFAULT_MARKET


def yahoo_key(label: str | None) -> str | None:
    """Yahoo's sector/industry key format, e.g. 'Beverages - Non-Alcoholic' → 'beverages-non-alcoholic'."""
    if not label:
        return None
    return re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-") or None


def clean_label(label: str | None) -> str | None:
    """Search returns dashes as '—'; the quote service uses ' - '. Normalise to the quote service's form."""
    if not label:
        return None
    return re.sub(r"\s*[—–]\s*", " - ", label).strip()


def monthly_beta(stock: pd.Series, index: pd.Series) -> float | None:
    """Regression beta of monthly returns: cov(stock, index) / var(index). None with < 24 months of overlap."""
    s = stock.dropna().resample("ME").last().pct_change()
    m = index.dropna().resample("ME").last().pct_change()
    joined = pd.concat([s, m], axis=1, join="inner").dropna()
    if len(joined) < MIN_BETA_MONTHS:
        return None
    var = joined.iloc[:, 1].var()
    if not var or not math.isfinite(var):
        return None
    beta = joined.iloc[:, 0].cov(joined.iloc[:, 1]) / var
    return float(beta) if math.isfinite(beta) else None


def trailing_dividends(dividends: pd.Series, now: dt.datetime | None = None) -> float | None:
    """Sum of dividends paid in the last 365 days (None if none were paid)."""
    if dividends is None or dividends.empty:
        return None
    end = pd.Timestamp(now or dt.datetime.now(dt.UTC))
    idx = dividends.index
    if idx.tz is None:
        end = end.tz_localize(None)
    else:
        end = end.tz_convert(idx.tz)
    total = float(dividends[(idx > end - pd.Timedelta(days=365)) & (idx <= end)].sum())
    return total if total > 0 else None


def build_info(
    ticker: str,
    meta: dict[str, Any],
    latest: FinancialYear,
    scale: float,
    search: dict[str, Any] | None,
    dividend_rate: float | None,
) -> dict[str, Any]:
    """Assemble an ``info``-shaped dict (same keys yfinance's quote service returns) from fallback sources.

    ``scale`` converts the quote's minor units to major units (0.01 for pence); per-share fields are
    stored in the quote's own units, as the quote service does, and money totals in major units.
    """
    price_raw = meta.get("regularMarketPrice") or meta.get("chartPreviousClose")
    shares = latest.shares_outstanding
    if not price_raw or not shares:
        raise ValueError("price or share count unavailable")
    price = float(price_raw) * scale
    market_cap = price * shares
    debt = latest.total_debt or 0.0
    cash = latest.cash or 0.0
    eps = latest.net_income / shares if latest.net_income is not None else None
    country, _ = market_for(ticker)
    # Prefer the plain fields: the "...Disp" variants replace every hyphen with a long dash.
    sector = clean_label((search or {}).get("sector") or (search or {}).get("sectorDisp"))
    industry = clean_label((search or {}).get("industry") or (search or {}).get("industryDisp"))
    return {
        "longName": meta.get("longName") or (search or {}).get("longname"),
        "shortName": meta.get("shortName") or (search or {}).get("shortname"),
        "currency": meta.get("currency"),
        "financialCurrency": None,  # assumed equal to the trading currency
        "currentPrice": price_raw,
        "previousClose": meta.get("chartPreviousClose"),
        "marketCap": market_cap,
        "sharesOutstanding": shares,
        "beta": None,  # the provider computes beta for every company, quote service or not
        "totalDebt": debt,
        "totalCash": cash,
        "enterpriseValue": market_cap + debt - cash,
        "ebitda": latest.ebitda,
        "totalRevenue": latest.revenue,
        "trailingEps": eps / scale if eps is not None else None,
        "trailingPE": price / eps if eps and eps > 0 else None,
        "fiftyTwoWeekLow": meta.get("fiftyTwoWeekLow"),
        "fiftyTwoWeekHigh": meta.get("fiftyTwoWeekHigh"),
        "dividendRate": dividend_rate,
        "sector": sector,
        "industry": industry,
        "sectorKey": yahoo_key(sector),
        "industryKey": yahoo_key(industry),
        "country": country,
        "fullExchangeName": meta.get("fullExchangeName") or meta.get("exchangeName"),
        "quoteType": meta.get("instrumentType") or "EQUITY",
        "_fallback_note": (
            "Yahoo's quote service was unavailable to this server, so the company profile was rebuilt from price "
            "history, search and the financial statements; statements are assumed to be in the trading currency."
        ),
    }
