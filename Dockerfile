# ==============================================================================
# Dockerfile — Books Scraper
# Multi-stage build para imagem otimizada e segura
# ==============================================================================

# ------------------------------------------------------------------------------
# Stage 1: Builder — instala dependências em ambiente completo
# Usamos python:3.11-slim como base por ter as libs C necessárias para
# compilar psycopg2 e lxml, mantendo tamanho menor que a imagem full.
# ------------------------------------------------------------------------------
FROM python:3.11-slim AS builder

# Evita prompts interativos e define locale
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Instala dependências de build necessárias para compilar pacotes C
# (libpq-dev para psycopg2, libxml2-dev/libxslt-dev para lxml)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        gcc \
        libpq-dev \
        libxml2-dev \
        libxslt-dev && \
    rm -rf /var/lib/apt/lists/*

# Cria diretório de trabalho
WORKDIR /build

# Copia apenas requirements primeiro para aproveitar cache de layers
COPY requirements.txt .

# Instala dependências Python em diretório isolado (/install)
# para copiar apenas o necessário no stage final
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ------------------------------------------------------------------------------
# Stage 2: Runtime — imagem final leve e segura
# Copia apenas o código e as dependências já compiladas.
# ------------------------------------------------------------------------------
FROM python:3.11-slim AS runtime

# Metadados da imagem
LABEL maintainer="Books Scraper Team" \
      description="Web scraper para books.toscrape.com com exportação JSON/CSV/PostgreSQL" \
      version="1.0.0"

# Variáveis de ambiente para Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

# Instala apenas bibliotecas de runtime (sem compiladores)
# libpq5 é necessária em runtime para psycopg2
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libpq5 \
        libxml2 \
        libxslt1.1 && \
    rm -rf /var/lib/apt/lists/*

# ── Segurança: cria usuário não-root ──────────────────────────────────────
# Executar como root é uma vulnerabilidade; criamos um usuário dedicado
RUN groupadd --gid 1000 scraper && \
    useradd --uid 1000 --gid scraper --shell /bin/bash --create-home scraper

# Diretório da aplicação
WORKDIR /app

# Copia dependências Python do stage builder
COPY --from=builder /install /usr/local

# Copia código-fonte da aplicação
COPY src/ ./src/
COPY scraper.py ./
COPY migrations/ ./migrations/

# Cria diretório de dados com permissões adequadas
RUN mkdir -p /app/data && chown -R scraper:scraper /app

# ── Troca para usuário não-root ───────────────────────────────────────────
USER scraper

# ── Porta exposta ─────────────────────────────────────────────────────────
# Expõe porta 8080 para possível API de health check ou interface web futura
EXPOSE 8080

# ── Health check ──────────────────────────────────────────────────────────
# Verifica se o Python está funcional dentro do container
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import src.config; print('OK')" || exit 1

# ── Comando padrão ────────────────────────────────────────────────────────
# Roda o scraper com engine requests e sem banco (banco via docker-compose)
ENTRYPOINT ["python", "scraper.py"]
CMD ["--pages", "3", "--no-db"]
