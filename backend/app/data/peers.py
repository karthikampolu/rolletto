"""Curated peer sets for markets where Yahoo's industry endpoint is US-centric.

Yahoo's ``Industry.top_companies`` returns mostly US listings, which makes a poor comps set for an
Indian company. For NSE/BSE listings we therefore use hand-picked large-cap peers per industry.
Users can always add or remove peers in the UI.
"""

from __future__ import annotations

from app.schemas.company import CompanyProfile

INDIA_PEERS: dict[str, tuple[str, ...]] = {
    "information technology services": ("TCS.NS", "INFY.NS", "HCLTECH.NS", "WIPRO.NS", "TECHM.NS"),
    "oil & gas refining & marketing": ("RELIANCE.NS", "IOC.NS", "BPCL.NS", "HINDPETRO.NS"),
    "oil & gas integrated": ("RELIANCE.NS", "ONGC.NS", "IOC.NS", "BPCL.NS"),
    "household & personal products": ("HINDUNILVR.NS", "DABUR.NS", "GODREJCP.NS", "MARICO.NS", "COLPAL.NS"),
    "packaged foods": ("NESTLEIND.NS", "BRITANNIA.NS", "TATACONSUM.NS", "HINDUNILVR.NS"),
    "auto manufacturers": ("MARUTI.NS", "TATAMOTORS.NS", "M&M.NS", "BAJAJ-AUTO.NS", "EICHERMOT.NS", "HEROMOTOCO.NS"),
    "drug manufacturers - specialty & generic": ("SUNPHARMA.NS", "DRREDDY.NS", "CIPLA.NS", "DIVISLAB.NS", "LUPIN.NS"),
    "telecom services": ("BHARTIARTL.NS", "IDEA.NS", "TATACOMM.NS"),
    "steel": ("TATASTEEL.NS", "JSWSTEEL.NS", "SAIL.NS", "JINDALSTEL.NS"),
    "building materials": ("ULTRACEMCO.NS", "SHREECEM.NS", "AMBUJACEM.NS", "ACC.NS", "DALBHARAT.NS"),
    "specialty chemicals": ("PIDILITIND.NS", "SRF.NS", "AARTIIND.NS", "DEEPAKNTR.NS"),
    "tobacco": ("ITC.NS", "GODFRYPHLP.NS", "VSTIND.NS"),
    "utilities - independent power producers": ("NTPC.NS", "TATAPOWER.NS", "ADANIPOWER.NS", "JSWENERGY.NS"),
    "utilities - regulated electric": ("POWERGRID.NS", "NTPC.NS", "TATAPOWER.NS"),
    "engineering & construction": ("LT.NS", "IRB.NS", "NCC.NS", "KEC.NS"),
    "luxury goods": ("TITAN.NS", "KALYANKJIL.NS", "SENCO.NS"),
    "specialty retail": ("TRENT.NS", "DMART.NS", "TITAN.NS"),
    "paint": ("ASIANPAINT.NS", "BERGEPAINT.NS", "KANSAINER.NS"),
}


def curated_peers(profile: CompanyProfile) -> list[str]:
    """Return curated peers for Indian listings, or an empty list to defer to the provider."""
    if not profile.ticker.endswith((".NS", ".BO")) or not profile.industry:
        return []
    return list(INDIA_PEERS.get(profile.industry.lower(), ()))


# Backup for listings outside India when Yahoo's industry/sector leaders service is unavailable (it is
# often refused to shared cloud servers). Industry lists are tried first, then large caps from the sector;
# the service then keeps the candidates closest in market capitalisation.
US_INDUSTRY_PEERS: dict[str, tuple[str, ...]] = {
    "beverages - non-alcoholic": ("KO", "PEP", "KDP", "MNST", "CELH"),
    "consumer electronics": ("AAPL", "SONY", "DELL", "HPQ"),
    "software - infrastructure": ("MSFT", "ORCL", "PANW", "CRWD", "ADBE"),
    "software - application": ("CRM", "INTU", "NOW", "SAP", "ADBE"),
    "semiconductors": ("NVDA", "AVGO", "AMD", "QCOM", "TXN", "INTC", "MU"),
    "internet content & information": ("GOOGL", "META", "BIDU", "PINS"),
    "internet retail": ("AMZN", "BABA", "PDD", "EBAY", "MELI"),
    "auto manufacturers": ("TSLA", "TM", "GM", "F", "STLA"),
    "household & personal products": ("PG", "CL", "KMB", "EL", "CHD"),
    "packaged foods": ("MDLZ", "GIS", "KHC", "HSY", "K"),
    "tobacco": ("PM", "MO", "BTI"),
    "discount stores": ("WMT", "COST", "TGT", "DG", "DLTR"),
    "restaurants": ("MCD", "SBUX", "CMG", "YUM", "DRI"),
    "drug manufacturers - general": ("LLY", "JNJ", "MRK", "ABBV", "PFE", "BMY"),
    "oil & gas integrated": ("XOM", "CVX", "SHEL", "BP", "TTE"),
    "aerospace & defense": ("RTX", "LMT", "BA", "GD", "NOC"),
    "telecom services": ("TMUS", "VZ", "T", "CMCSA"),
}

US_SECTOR_PEERS: dict[str, tuple[str, ...]] = {
    "technology": ("AAPL", "MSFT", "NVDA", "AVGO", "ORCL", "CSCO", "ADBE", "CRM", "AMD", "INTC"),
    "communication services": ("GOOGL", "META", "NFLX", "DIS", "TMUS", "VZ", "T", "CMCSA"),
    "consumer cyclical": ("AMZN", "TSLA", "HD", "MCD", "NKE", "LOW", "SBUX", "BKNG"),
    "consumer defensive": ("WMT", "PG", "COST", "KO", "PEP", "PM", "MDLZ", "CL", "MO"),
    "healthcare": ("LLY", "JNJ", "UNH", "MRK", "ABBV", "PFE", "TMO", "ABT"),
    "industrials": ("GE", "CAT", "HON", "UNP", "RTX", "DE", "LMT", "UPS"),
    "energy": ("XOM", "CVX", "COP", "EOG", "SLB", "PSX", "MPC", "OXY"),
    "utilities": ("NEE", "DUK", "SO", "D", "AEP", "EXC", "SRE"),
    "basic materials": ("LIN", "SHW", "APD", "ECL", "NEM", "FCX", "DOW", "NUE"),
    "real estate": ("PLD", "AMT", "EQIX", "SPG", "O", "PSA"),
    "financial services": ("JPM", "BAC", "WFC", "GS", "MS", "V", "MA", "AXP"),
}


def backup_peers(profile: CompanyProfile) -> list[str]:
    """Curated large-cap peers by industry, then sector, used when Yahoo's leaders service returns nothing."""
    industry = US_INDUSTRY_PEERS.get((profile.industry or "").lower(), ())
    sector = US_SECTOR_PEERS.get((profile.sector or "").lower(), ())
    return [t for t in dict.fromkeys((*industry, *sector)) if t != profile.ticker]
