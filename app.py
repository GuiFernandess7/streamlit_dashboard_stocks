import streamlit as st
import pandas as pd
import plotly.express as px

from repository import PortfolioRepository
from sqlite_repository import SQLiteRepository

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
        peso = st.number_input("Peso Alvo (%)", min_value=0.0, max_value=100.0, step=0.5)
        valor = st.number_input("Valor Alocado (R$)", min_value=0.0, step=100.0)
        submitted = st.form_submit_button("Adicionar")

    if submitted and ticker:
        clean_ticker = ticker.upper().strip()
        repo.add_asset(clean_ticker, peso, valor)
        st.session_state.df = repo.load()
        nova_soma = st.session_state.df["Peso Alvo (%)"].sum()
        if nova_soma != 100:
            st.sidebar.warning(
                f"⚠️ Soma dos pesos está em **{nova_soma:.2f}%**. "
                f"Ajuste para que totalize **100%**."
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


# ── Função de cálculo ──────────────────────────────────────────────────────
def recalcular(df: pd.DataFrame) -> pd.DataFrame:
    total = df["Valor Alocado (R$)"].sum()
    if total == 0:
        df["Peso Atual (%)"] = 0.0
    else:
        df["Peso Atual (%)"] = (df["Valor Alocado (R$)"] / total) * 100

    df["Diferença (%)"] = df["Peso Atual (%)"] - df["Peso Alvo (%)"]

    df["Status"] = df["Diferença (%)"].apply(
        lambda d: "🟢 OK" if -1 <= d <= 1 else ("🔴 ACIMA" if d > 1 else "🟡 DEFASADO")
    )

    idx_comprar = df["Diferença (%)"].idxmin()
    df["Prioridade"] = "⏳ AGUARDAR"
    df.loc[idx_comprar, "Prioridade"] = "🔵 COMPRAR"

    aporte = (df["Peso Alvo (%)"] / 100 * total) - df["Valor Alocado (R$)"]
    df["Aporte Sugerido (R$)"] = aporte.clip(lower=0)

    return df


# ── Cálculo sobre os dados atuais ──────────────────────────────────────────
df = recalcular(st.session_state.df.copy())

# ── Métricas de topo ───────────────────────────────────────────────────────
st.title("📊 Rebalanceamento de Carteira")

patrimonio = df["Valor Alocado (R$)"].sum()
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
    "Peso Alvo (%)": st.column_config.NumberColumn(
        "Peso Alvo (%)", format="%.2f", min_value=0.0, max_value=100.0
    ),
    "Valor Alocado (R$)": st.column_config.NumberColumn(
        "Valor Alocado (R$)", format="R$ %.2f", min_value=0.0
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

edited = st.data_editor(
    df,
    column_config=column_config,
    use_container_width=True,
    hide_index=True,
    num_rows="fixed",
    key="editor",
)

# Persiste edições do usuário (apenas colunas editáveis)
houve_edicao = not edited[["Peso Alvo (%)", "Valor Alocado (R$)"]].equals(
    st.session_state.df[["Peso Alvo (%)", "Valor Alocado (R$)"]]
)
if houve_edicao:
    st.session_state.df["Peso Alvo (%)"] = edited["Peso Alvo (%)"].values
    st.session_state.df["Valor Alocado (R$)"] = edited["Valor Alocado (R$)"].values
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
        values="Valor Alocado (R$)",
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
