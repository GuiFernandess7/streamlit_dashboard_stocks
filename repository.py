from abc import ABC, abstractmethod
import pandas as pd


class PortfolioRepository(ABC):
    """Interface para persistência da carteira de investimentos."""

    @abstractmethod
    def load(self) -> pd.DataFrame:
        """Retorna DataFrame com colunas: Ticker, Peso Alvo (%), Valor Alocado (R$), Quantidade."""

    @abstractmethod
    def save(self, df: pd.DataFrame) -> None:
        """Persiste o DataFrame (colunas editáveis) no banco."""

    @abstractmethod
    def add_asset(self, ticker: str, peso: float, valor: float, quantidade: int) -> None:
        """Insere um novo ativo."""

    @abstractmethod
    def delete_asset(self, ticker: str) -> None:
        """Remove um ativo pelo ticker."""
