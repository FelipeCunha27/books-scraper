-- ===========================================================================
-- Migration 001: Criação da tabela principal de livros
-- Executada automaticamente pelo docker-entrypoint-initdb.d do PostgreSQL
-- ===========================================================================

-- Tabela principal para armazenar livros coletados
CREATE TABLE IF NOT EXISTS books (
    id            SERIAL PRIMARY KEY,
    title         TEXT          NOT NULL,
    price         NUMERIC(8,2)  NOT NULL DEFAULT 0,
    rating        SMALLINT      NOT NULL DEFAULT 0 CHECK (rating BETWEEN 0 AND 5),
    availability  TEXT          NOT NULL DEFAULT 'Unknown',
    description   TEXT          DEFAULT '',
    upc           VARCHAR(32)   UNIQUE,
    category      TEXT          DEFAULT '',
    image_url     TEXT          DEFAULT '',
    detail_url    TEXT          DEFAULT '',
    num_reviews   INTEGER       DEFAULT 0,

    -- Campos preenchidos pelo LLM (Abacus.AI)
    llm_genre     TEXT,
    llm_themes    JSONB         DEFAULT '[]'::jsonb,
    llm_summary   TEXT,

    -- Timestamps
    created_at    TIMESTAMPTZ   DEFAULT NOW(),
    updated_at    TIMESTAMPTZ   DEFAULT NOW()
);

-- Índices para consultas frequentes
CREATE INDEX IF NOT EXISTS idx_books_category  ON books (category);
CREATE INDEX IF NOT EXISTS idx_books_rating    ON books (rating);
CREATE INDEX IF NOT EXISTS idx_books_price     ON books (price);
CREATE INDEX IF NOT EXISTS idx_books_upc       ON books (upc);

-- Trigger para atualizar updated_at automaticamente
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_books_updated_at ON books;
CREATE TRIGGER trg_books_updated_at
    BEFORE UPDATE ON books
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Comentários na tabela para documentação
COMMENT ON TABLE books IS 'Livros coletados do books.toscrape.com';
COMMENT ON COLUMN books.upc IS 'Universal Product Code — identificador único do livro';
COMMENT ON COLUMN books.llm_genre IS 'Gênero literário inferido pelo LLM';
COMMENT ON COLUMN books.llm_themes IS 'Temas principais extraídos pelo LLM (array JSON)';
COMMENT ON COLUMN books.llm_summary IS 'Resumo em português gerado pelo LLM';
