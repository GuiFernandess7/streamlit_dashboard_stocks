import streamlit as st
import pandas as pd
import plotly.express as px

from repository import PortfolioRepository
from sqlite_repository import SQLiteRepository
from price_service import fetch_prices

st.set_page_config(page_title="Rebalanceamento de Carteira", layout="wide")

st.markdown(
    """
    <style>
    [data-testid="stDataFrameResizable"] th {
        background-color: #0D1B2A !important;
        color: white !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Repositório (injeção de dependência) ────────────────────────────────────
# Troque SQLiteRepository() por qualquer implementação de PortfolioRepository
if "repo" not in st.session_state:
    st.session_state.repo: PortfolioRepository = SQLiteRepository()

repo: PortfolioRepository = st.session_state.repo

# ── Carrega dados do banco ──────────────────────────────────────────────────
if "df" not in st.session_state:
    st.session_state.df = repo.load()

# ── Sidebar – Formulário de adição de ativos ───────────────────────────────
with st.sidebar:
    st.header("Adicionar Ativo")
    with st.form("add_asset", clear_on_submit=True):
        ticker = st.text_input("Ticker")
        quantidade = st.number_input("Quantidade", min_value=0.0, step=1.0, value=0.0, format="%.0f")
        peso = st.number_input("Peso Alvo (%)", min_value=0.0, max_value=100.0, step=0.5)
        submitted = st.form_submit_button("Adicionar")

    if submitted and ticker:
        clean_ticker = ticker.upper().strip()
        prices = fetch_prices((clean_ticker,))
        preco = prices.get(clean_ticker, 0.0)
        valor_alocado = quantidade * preco
        repo.add_asset(clean_ticker, peso, valor_alocado, int(quantidade))
        st.session_state.df = repo.load()
        nova_soma = st.session_state.df["Peso Alvo (%)"].sum()
        if nova_soma != 100:
            st.sidebar.warning(
                f"⚠️ Soma dos pesos está em **{nova_soma:.2f}%**. "
                f"Ajuste para que totalize **100%**."
            )
        if preco == 0:
            st.sidebar.error(
                "❌ Não foi possível obter a cotação. "
                "Verifique se o ticker está correto na B3 (ex: AVGO34, TSMC34)."
            )
        st.rerun()

    st.divider()
    st.header("Remover Ativo")
    tickers_disponiveis = st.session_state.df["Ticker"].tolist()
    if tickers_disponiveis:
        ticker_remover = st.selectbox("Selecione o Ticker", tickers_disponiveis)
        if st.button("Remover", type="primary"):
            repo.delete_asset(ticker_remover)
            st.session_state.df = repo.load()
            st.rerun()


# ── Busca cotações atuais (cache TTL=5min) ─────────────────────────────────
tickers_tuple = tuple(st.session_state.df["Ticker"].tolist())
prices = fetch_prices(tickers_tuple) if tickers_tuple else {}

# Aplica override manual (quando o usuário edita o Preço Atual na tabela)
if "preco_override" in st.session_state:
    prices = {**prices, **st.session_state.preco_override}

# Alerta para tickers sem cotação
tickers_sem_preco = [t for t, p in prices.items() if p == 0.0]
if tickers_sem_preco:
    st.warning(
        f"⚠️ Cotação indisponível para: **{', '.join(tickers_sem_preco)}**. "
        f"Verifique se os tickers estão corretos na B3 ou edite o preço manualmente na tabela."
    )


# ── Função de cálculo ──────────────────────────────────────────────────────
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


# ── Cálculo sobre os dados atuais ──────────────────────────────────────────
df = recalcular(st.session_state.df.copy(), prices)

# ── Métricas de topo ───────────────────────────────────────────────────────
st.title("📊 Rebalanceamento de Carteira")

patrimonio = df["Valor Atual (R$)"].sum()
ativo_da_vez = df.loc[df["Prioridade"] == "🔵 COMPRAR", "Ticker"].values[0]

soma_pesos = df["Peso Alvo (%)"].sum()

col_m1, col_m2, col_m3 = st.columns(3)
col_m1.metric("Patrimônio Total", f"R$ {patrimonio:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
col_m2.metric("Ativo da Vez (Comprar)", ativo_da_vez)
col_m3.metric(
    "Soma dos Pesos",
    f"{soma_pesos:.2f}%",
    delta=f"{soma_pesos - 100:.2f}%" if soma_pesos != 100 else None,
    delta_color="inverse" if soma_pesos != 100 else "off",
)

if soma_pesos != 100:
    st.warning(
        f"⚠️ A soma dos pesos está em **{soma_pesos:.2f}%**. "
        f"Ajuste os valores para que totalizem **100%**. "
    )

st.divider()

# ── Editor de dados ────────────────────────────────────────────────────────
st.subheader("Carteira")

column_config = {
    "Ticker": st.column_config.TextColumn("Ticker", disabled=True),
    "Quantidade": st.column_config.NumberColumn(
        "Quantidade", format="%.0f", min_value=0, step=1,
    ),
    "Peso Alvo (%)": st.column_config.NumberColumn(
        "Peso Alvo (%)", format="%.2f", min_value=0.0, max_value=100.0
    ),
    "Valor Alocado (R$)": st.column_config.NumberColumn(
        "Valor Alocado (R$)", format="R$ %.2f", min_value=0.0,
    ),
    "Valor Unit. (R$)": st.column_config.NumberColumn(
        "Valor Unit. (R$)", format="R$ %.2f", min_value=0.0,
    ),
    "Valor Atual (R$)": st.column_config.NumberColumn(
        "Valor Atual (R$)", format="R$ %.2f", disabled=True,
    ),
    "Peso Atual (%)": st.column_config.NumberColumn(
        "Peso Atual (%)", format="%.2f", disabled=True
    ),
    "Diferença (%)": st.column_config.NumberColumn(
        "Diferença (%)", format="%.2f", disabled=True
    ),
    "Status": st.column_config.TextColumn("Status", disabled=True),
    "Prioridade": st.column_config.TextColumn("Prioridade", disabled=True),
    "Aporte Sugerido (R$)": st.column_config.NumberColumn(
        "Aporte Sugerido (R$)", format="R$ %.2f", disabled=True
    ),
}

column_order = [
    "Ticker", "Quantidade", "Peso Alvo (%)", "Valor Unit. (R$)",
    "Valor Alocado (R$)", "Valor Atual (R$)", "Peso Atual (%)",
    "Diferença (%)", "Status", "Prioridade", "Aporte Sugerido (R$)",
]

edited = st.data_editor(
    df,
    column_config=column_config,
    column_order=column_order,
    use_container_width=True,
    hide_index=True,
    num_rows="fixed",
    key="editor",
)

# Persiste edições do usuário (apenas colunas editáveis)
cols_editaveis = ["Peso Alvo (%)", "Quantidade", "Valor Unit. (R$)", "Valor Alocado (R$)"]
houve_edicao = not edited[cols_editaveis].equals(df[cols_editaveis])
if houve_edicao:
    st.session_state.df["Peso Alvo (%)"] = edited["Peso Alvo (%)"].values
    st.session_state.df["Quantidade"] = edited["Quantidade"].astype(int).values
    st.session_state.df["Valor Alocado (R$)"] = edited["Valor Alocado (R$)"].values
    # Se o usuário editou o preço manualmente, sobrescreve no cache
    preco_editado = edited["Valor Unit. (R$)"].values
    preco_original = df["Valor Unit. (R$)"].values
    if not all(a == b for a, b in zip(preco_editado, preco_original)):
        st.session_state.preco_override = dict(
            zip(st.session_state.df["Ticker"].values, preco_editado)
        )
    repo.save(st.session_state.df)
    st.rerun()

st.divider()

# ── Gráficos ───────────────────────────────────────────────────────────────
col_g1, col_g2 = st.columns(2)

with col_g1:
    st.subheader("Composição Real da Carteira")
    fig_donut = px.pie(
        df,
        names="Ticker",
        values="Valor Atual (R$)",
        hole=0.45,
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig_donut.update_traces(textinfo="percent+label")
    fig_donut.update_layout(margin=dict(t=30, b=30, l=20, r=20))
    st.plotly_chart(fig_donut, use_container_width=True)

with col_g2:
    st.subheader("Peso Alvo vs. Peso Atual")
    df_bar = df[["Ticker", "Peso Alvo (%)", "Peso Atual (%)"]].melt(
        id_vars="Ticker", var_name="Tipo", value_name="Peso (%)"
    )
    fig_bar = px.bar(
        df_bar,
        x="Ticker",
        y="Peso (%)",
        color="Tipo",
        barmode="group",
        color_discrete_map={
            "Peso Alvo (%)": "#1f77b4",
            "Peso Atual (%)": "#ff7f0e",
        },
    )
    fig_bar.update_layout(margin=dict(t=30, b=30, l=20, r=20))
    st.plotly_chart(fig_bar, use_container_width=True)
