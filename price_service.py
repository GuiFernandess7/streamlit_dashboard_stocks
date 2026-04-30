import streamlit as st
import yfinance as yf

# Mapeamento: Ticker da B3 -> Ticker que o Yahoo Finance reconhece
MAPEAMENTO_TICKERS: dict[str, str] = {
    "IVVB11": "IVVB11.SA",
    "GOGL34": "GOGL34.SA",
    "TSMC34": "TSMC34.SA",
    "JNJB34": "JNJB34.SA",
    "EXXO34": "EXXO34.SA",
    "CHVX34": "CHVX34.SA",
    "XINA11": "XINA11.SA",
    "AVGO": "AVGO34.SA",
    "NVDC34": "NVDC34.SA"
}


def _get_candidates(ticker: str) -> list[str]:
    """Retorna lista ordenada de tickers para tentar no yfinance.

    1. Consulta o dicionário de mapeamento.
    2. Se não encontrar, tenta ticker.SA e depois ticker puro.
    """
    upper = ticker.upper()
    if upper in MAPEAMENTO_TICKERS:
        return [MAPEAMENTO_TICKERS[upper]]
    candidates = []
    if not upper.endswith(".SA"):
        candidates.append(f"{upper}.SA")
    candidates.append(upper)
    return candidates


def _try_fetch_price(yf_ticker: str) -> float | None:
    """Tenta obter preço de um ticker específico. Retorna None se falhar."""
    # Tentativa 1: yf.Ticker API (fast_info / history)
    try:
        info = yf.Ticker(yf_ticker)
        fast = info.fast_info
        price = getattr(fast, "last_price", None)
        if price and price > 0:
            return float(price)
        price = getattr(fast, "previous_close", None)
        if price and price > 0:
            return float(price)
        hist = info.history(period="1d")
        if not hist.empty:
            close = hist["Close"].iloc[-1]
            if close and close > 0:
                return float(close)
    except Exception:
        pass

    return None


@st.cache_data(ttl=300, show_spinner=False)
def fetch_prices(tickers: tuple[str, ...]) -> dict[str, float]:
    """Busca preço para cada ticker usando mapeamento e fallback.

    Retorna dict {ticker_original: preço em BRL}.
    Resultados ficam em cache por 5 minutos (TTL=300s).
    """
    prices: dict[str, float] = {}
    for ticker in tickers:
        price = None
        for candidate in _get_candidates(ticker):
            fetched = _try_fetch_price(candidate)
            if fetched is not None:
                price = fetched
                break
        prices[ticker] = price if price is not None else 0.0
    return prices
