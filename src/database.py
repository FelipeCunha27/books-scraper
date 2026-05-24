"""
Módulo de banco de dados — persiste livros no PostgreSQL.

Usa psycopg2 para conexão direta e suporta criação automática das
tabelas caso ainda não existam (via schema embutido).
"""

from __future__ import annotations

import json
import logging
from contextlib import contextmanager
from typing import Generator, List

import psycopg2
from psycopg2.extras import execute_values

from src.config import DATABASE_URL

logger = logging.getLogger(__name__)

# ── SQL de criação da tabela ────────────────────────────────────────────────
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS books (
    id            SERIAL PRIMARY KEY,
    title         TEXT        NOT NULL,
    price         NUMERIC(8,2) NOT NULL DEFAULT 0,
    rating        SMALLINT    NOT NULL DEFAULT 0,
    availability  TEXT        NOT NULL DEFAULT 'Unknown',
    description   TEXT        DEFAULT '',
    upc           VARCHAR(32) UNIQUE,
    category      TEXT        DEFAULT '',
    image_url     TEXT        DEFAULT '',
    detail_url    TEXT        DEFAULT '',
    num_reviews   INTEGER     DEFAULT 0,
    llm_genre     TEXT,
    llm_themes    JSONB       DEFAULT '[]'::jsonb,
    llm_summary   TEXT,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_books_category ON books (category);
CREATE INDEX IF NOT EXISTS idx_books_rating   ON books (rating);
"""


# ── Gerenciador de conexão ──────────────────────────────────────────────────
@contextmanager
def get_connection(dsn: str = DATABASE_URL) -> Generator:
    """Context manager que abre e fecha a conexão PostgreSQL."""
    conn = psycopg2.connect(dsn)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ── Funções de banco ────────────────────────────────────────────────────────
def init_db(dsn: str = DATABASE_URL) -> None:
    """Cria as tabelas necessárias caso ainda não existam."""
    with get_connection(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_TABLE_SQL)
    logger.info("Banco de dados inicializado com sucesso.")


def insert_books(books: List[dict], dsn: str = DATABASE_URL) -> int:
    """
    Insere lista de livros no banco usando bulk insert.

    Usa ON CONFLICT (upc) DO UPDATE para upsert — atualiza registros
    existentes em vez de falhar por duplicata.

    Retorna o número de linhas afetadas.
    """
    if not books:
        return 0

    insert_sql = """
        INSERT INTO books (
            title, price, rating, availability, description,
            upc, category, image_url, detail_url, num_reviews,
            llm_genre, llm_themes, llm_summary
        )
        VALUES %s
        ON CONFLICT (upc) DO UPDATE SET
            title        = EXCLUDED.title,
            price        = EXCLUDED.price,
            rating       = EXCLUDED.rating,
            availability = EXCLUDED.availability,
            description  = EXCLUDED.description,
            category     = EXCLUDED.category,
            image_url    = EXCLUDED.image_url,
            detail_url   = EXCLUDED.detail_url,
            num_reviews  = EXCLUDED.num_reviews,
            llm_genre    = EXCLUDED.llm_genre,
            llm_themes   = EXCLUDED.llm_themes,
            llm_summary  = EXCLUDED.llm_summary,
            updated_at   = NOW()
    """

    values = []
    for b in books:
        values.append((
            b.get("title", ""),
            b.get("price", 0),
            b.get("rating", 0),
            b.get("availability", "Unknown"),
            b.get("description", ""),
            b.get("upc", ""),
            b.get("category", ""),
            b.get("image_url", ""),
            b.get("detail_url", ""),
            b.get("num_reviews", 0),
            b.get("llm_genre"),
            json.dumps(b.get("llm_themes", [])),
            b.get("llm_summary"),
        ))

    with get_connection(dsn) as conn:
        with conn.cursor() as cur:
            execute_values(cur, insert_sql, values)
            count = cur.rowcount

    logger.info("%d livros inseridos/atualizados no banco.", count)
    return count


def fetch_all_books(dsn: str = DATABASE_URL) -> List[dict]:
    """Retorna todos os livros do banco como lista de dicionários."""
    query = "SELECT * FROM books ORDER BY id"
    with get_connection(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(query)
            columns = [desc[0] for desc in cur.description]
            rows = cur.fetchall()

    return [dict(zip(columns, row)) for row in rows]


def count_books(dsn: str = DATABASE_URL) -> int:
    """Retorna o total de livros no banco."""
    with get_connection(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM books")
            return cur.fetchone()[0]
