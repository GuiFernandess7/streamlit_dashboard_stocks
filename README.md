# 📊 Rebalanceamento de Carteira de Investimentos

Dashboard interativo construído com **Streamlit** para acompanhar e rebalancear uma carteira de investimentos em renda variável (ações, ETFs e BDRs).

## Proposta

Facilitar a gestão de uma carteira de investimentos por meio de uma interface visual que calcula automaticamente os desvios entre a alocação atual e a alocação alvo de cada ativo, indicando qual ativo deve ser priorizado na próxima compra e quanto aportar para atingir o equilíbrio desejado.

## Features

### Métricas em Tempo Real
- **Patrimônio Total** — soma de todos os valores atuais da carteira.
- **Ativo da Vez** — indica qual ativo deve ser comprado prioritariamente (maior defasagem em relação ao peso alvo).
- **Soma dos Pesos** — monitora se a soma dos pesos alvos totaliza 100%, com alerta visual quando divergente.

### Tabela Editável
- Edição direta de **Peso Alvo (%)** e **Valor Atual (R$)** via `st.data_editor`.
- Colunas calculadas protegidas contra edição: Peso Atual, Diferença, Status, Prioridade e Aporte Sugerido.
- Indicadores visuais com emojis: 🟢 OK · 🔴 ACIMA · 🟡 DEFASADO · 🔵 COMPRAR · ⏳ AGUARDAR.

### Cálculos Automáticos
- **Peso Atual (%)**: proporção do valor do ativo sobre o total investido.
- **Diferença (%)**: desvio entre peso atual e peso alvo.
- **Status**: OK (±1%), ACIMA (>1%) ou DEFASADO (<-1%).
- **Prioridade de Compra**: o ativo com maior defasagem recebe o status COMPRAR.
- **Aporte Sugerido (R$)**: valor necessário para o ativo atingir o peso alvo.

### Gestão de Ativos (Sidebar)
- **Adicionar Ativo** — formulário com Ticker, Peso Alvo e Valor Atual.
- **Remover Ativo** — seleção por dropdown e exclusão com um clique.
- Validação com alerta quando a soma dos pesos diverge de 100%.

### Gráficos Interativos (Plotly)
- **Gráfico de Rosca (Donut)** — composição real da carteira por valor.
- **Gráfico de Barras Agrupado** — comparativo entre Peso Alvo e Peso Atual por ativo.

### Persistência com SQLite
- Dados persistidos em banco SQLite local (`portfolio.db`).
- Seed automático com 8 ativos pré-configurados na primeira execução.
- Criação automática da tabela caso não exista (`CREATE TABLE IF NOT EXISTS`).

### Arquitetura Extensível
- Padrão de **injeção de dependência** via classe abstrata `PortfolioRepository`.
- Implementação atual: `SQLiteRepository`.
- Para trocar de banco (PostgreSQL, JSON, etc.), basta criar uma nova classe que implemente a interface.

## Como Executar

```bash
# Instalar dependências
uv sync

# Rodar a aplicação
uv run streamlit run app.py
```

## Tecnologias

- **Python 3.12+**
- **Streamlit** — interface web interativa
- **Pandas** — manipulação de dados
- **Plotly** — gráficos interativos
- **SQLite** — persistência local
- **uv** — gerenciamento de pacotes e ambiente virtual
