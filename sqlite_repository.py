import sqlite3
from pathlib import Path

import pandas as pd

from repository import PortfolioRepository

SEED_DATA = [
    ("IVVB11", 38.0, 5863.0),
    ("GOOGL34", 14.0, 2850.0),
    ("TSMC34", 14.0, 1308.0),
    ("JNJB34", 10.0, 838.0),
    ("EXXO34", 8.0, 696.0),
    ("CHVX34", 5.0, 497.0),
    ("XINA11", 6.0, 481.0),
    ("AVGO", 5.0, 728.0),
]


class SQLiteRepository(PortfolioRepository):
    def __init__(self, db_path: str = "portfolio.db") -> None:
        self._db_path = Path(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._db_path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS assets (
                    ticker TEXT PRIMARY KEY,
                    peso_alvo REAL NOT NULL,
                    valor_alocado_total REAL NOT NULL
                )
                """
            )
            # Migração: renomeia coluna antiga se existir
            columns = [
                row[1]
                for row in conn.execute("PRAGMA table_info(assets)").fetchall()
            ]
            if "valor_atual" in columns:
                conn.execute(
                    "ALTER TABLE assets RENAME COLUMN valor_atual TO valor_alocado_total"
                )
                conn.commit()

            count = conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0]
            if count == 0:
                conn.executemany(
                    "INSERT INTO assets (ticker, peso_alvo, valor_alocado_total) VALUES (?, ?, ?)",
                    SEED_DATA,
                )
                conn.commit()

    def load(self) -> pd.DataFrame:
        with self._connect() as conn:
            df = pd.read_sql_query("SELECT * FROM assets", conn)
        df.columns = ["Ticker", "Peso Alvo (%)", "Valor Alocado (R$)"]
        return df

    def save(self, df: pd.DataFrame) -> None:
        with self._connect() as conn:
            for _, row in df.iterrows():
                conn.execute(
                    """
                    UPDATE assets SET peso_alvo = ?, valor_alocado_total = ?
                    WHERE ticker = ?
                    """,
                    (row["Peso Alvo (%)"], row["Valor Alocado (R$)"], row["Ticker"]),
                )
            conn.commit()

    def add_asset(self, ticker: str, peso: float, valor: float) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO assets (ticker, peso_alvo, valor_alocado_total) VALUES (?, ?, ?)",
                (ticker, peso, valor),
            )
            conn.commit()

    def delete_asset(self, ticker: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM assets WHERE ticker = ?", (ticker,))
            conn.commit()
