import os

import requests
import streamlit as st
import pandas as pd
from dotenv import load_dotenv

from repository import PortfolioRepository
from sqlite_repository import SQLiteRepository
from price_service import fetch_prices

load_dotenv()

st.set_page_config(page_title="Sugestões por IA", layout="wide")
st.title("🤖 Sugestões por IA")

# ── Repositório ─────────────────────────────────────────────────────────────
if "repo" not in st.session_state:
    st.session_state.repo: PortfolioRepository = SQLiteRepository()

repo: PortfolioRepository = st.session_state.repo

if "df" not in st.session_state:
    st.session_state.df = repo.load()

# ── Busca cotações atuais ──────────────────────────────────────────────────
tickers_tuple = tuple(st.session_state.df["Ticker"].tolist())
prices = fetch_prices(tickers_tuple) if tickers_tuple else {}

if "preco_override" in st.session_state:
    prices = {**prices, **st.session_state.preco_override}


# ── Função de cálculo (espelho da principal) ────────────────────────────────
def recalcular(df: pd.DataFrame, prices: dict[str, float]) -> pd.DataFrame:
    df["Valor Unit. (R$)"] = df["Ticker"].map(prices).fillna(0.0)
    df["Valor Atual (R$)"] = df["Quantidade"] * df["Valor Unit. (R$)"]

    total = df["Valor Atual (R$)"].sum()
    if total == 0:
        df["Peso Atual (%)"] = 0.0
    else:
        df["Peso Atual (%)"] = (df["Valor Atual (R$)"] / total) * 100

    df["Diferença (%)"] = df["Peso Atual (%)"] - df["Peso Alvo (%)"]

    df["Status"] = df["Diferença (%)"].apply(
        lambda d: "🟢 OK" if -1 <= d <= 1 else ("🔴 ACIMA" if d > 1 else "🟡 DEFASADO")
    )

    idx_comprar = df["Diferença (%)"].idxmin()
    df["Prioridade"] = "⏳ AGUARDAR"
    df.loc[idx_comprar, "Prioridade"] = "🔵 COMPRAR"

    aporte = (df["Peso Alvo (%)"] / 100 * total) - df["Valor Atual (R$)"]
    df["Aporte Sugerido (R$)"] = aporte.clip(lower=0)

    return df


df = recalcular(st.session_state.df.copy(), prices)
patrimonio = df["Valor Atual (R$)"].sum()

# ── Geração de sugestões ───────────────────────────────────────────────────
if st.button("Gerar Sugestões", type="primary"):
    api_key = os.getenv("LLM_API_KEY", "")
    if not api_key:
        st.error("❌ Chave de API não encontrada. Configure LLM_API_KEY no arquivo .env.")
    elif df.empty:
        st.warning("⚠️ Adicione ativos à carteira antes de gerar sugestões.")
    else:
        df_defasado = df[df["Status"] == "🟡 DEFASADO"]
        resumo_carteira = "\n".join(
            f"- {row['Ticker']}: Quantidade {int(row['Quantidade'])}, "
            f"Valor Alocado R$ {row['Valor Alocado (R$)']:.2f}, "
            f"Peso Atual {row['Peso Atual (%)']:.2f}%, "
            f"Peso Alvo {row['Peso Alvo (%)']:.2f}%, "
            f"Valor Atual R$ {row['Valor Atual (R$)']:.2f}"
            for _, row in df_defasado.iterrows()
        )
        prompt = (
            "Como analista CNPI especialista em B3 e BDRs, realize uma consultoria estratégica da carteira abaixo. "
            "Cruze os dados com fundamentos atuais de Valuation (P/L), Dividend Yield e "
            "perspectivas macroeconômicas para ano atual, focando especialmente no ciclo de juros e no momentum do setor "
            "Identifique entre os ativos listados, qual apresenta a melhor relação risco-retorno para o próximo aporte imediato"
            "justificando tecnicamente, de forma enxuta, a escolha com base em fundamentos de mercado. "
            "Use os pesos apenas como contexto, não como critério principal de decisão\n\n"
            f"Carteira atual (patrimônio total: R$ {patrimonio:,.2f}):\n{resumo_carteira}"
        )

        with st.spinner("Analisando sua carteira..."):
            try:
                resp = requests.post(
                    "https://api.siliconflow.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "deepseek-ai/DeepSeek-V3",
                        "messages": [{"role": "user", "content": prompt}],
                    },
                    timeout=120,
                )
                resp.raise_for_status()
                resposta = resp.json()["choices"][0]["message"]["content"]
                st.markdown(resposta)
            except requests.exceptions.Timeout:
                st.error("❌ A requisição excedeu o tempo limite. Tente novamente.")
            except requests.exceptions.RequestException as e:
                st.error(f"❌ Erro ao chamar a API: {e}")
            except (KeyError, IndexError):
                st.error("❌ Resposta inesperada da API. Tente novamente.")
