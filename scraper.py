#!/usr/bin/env python3
"""
Books Scraper — ponto de entrada principal.

Orquestra o pipeline completo:
  1. Coleta dados do books.toscrape.com
  2. Enriquece descrições via LLM (Abacus.AI)
  3. Salva em JSON, CSV e PostgreSQL

Uso:
  python scraper.py [--pages N] [--engine requests|playwright] [--no-db] [--no-llm]
"""

from __future__ import annotations

import argparse
import logging
import sys

from src.config import MAX_PAGES, LLM_ENABLED
from src.scraping import BooksScraper, PlaywrightBooksScraper
from src.llm_parser import enrich_books_batch
from src.exporters import save_json, save_csv
from src.database import init_db, insert_books

# ── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("books-scraper")


def parse_args() -> argparse.Namespace:
    """Parseia argumentos de linha de comando."""
    parser = argparse.ArgumentParser(
        description="Web scraper para books.toscrape.com"
    )
    parser.add_argument(
        "--pages",
        type=int,
        default=MAX_PAGES,
        help=f"Número máximo de páginas para scraping (padrão: {MAX_PAGES})",
    )
    parser.add_argument(
        "--engine",
        choices=["requests", "playwright"],
        default="requests",
        help="Engine de scraping: requests (leve) ou playwright (browser)",
    )
    parser.add_argument(
        "--no-db",
        action="store_true",
        help="Pula salvamento no PostgreSQL",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Pula enriquecimento via LLM",
    )
    return parser.parse_args()


def main() -> int:
    """Pipeline principal do scraper."""
    args = parse_args()

    logger.info("=" * 60)
    logger.info("Books Scraper — Iniciando pipeline")
    logger.info("Engine: %s | Páginas: %d", args.engine, args.pages)
    logger.info("=" * 60)

    # ── 1. Scraping ─────────────────────────────────────────────────────
    logger.info("Etapa 1/4: Coletando dados do site...")
    if args.engine == "playwright":
        scraper = PlaywrightBooksScraper(max_pages=args.pages)
    else:
        scraper = BooksScraper(max_pages=args.pages)

    books_objs = scraper.scrape()

    if not books_objs:
        logger.error("Nenhum livro coletado. Encerrando.")
        return 1

    # Converte para lista de dicts
    books = [b.to_dict() for b in books_objs]
    logger.info("Total de livros coletados: %d", len(books))

    # ── 2. Enriquecimento LLM ──────────────────────────────────────────
    if not args.no_llm and LLM_ENABLED:
        logger.info("Etapa 2/4: Enriquecendo dados via LLM (Abacus.AI)...")
        books = enrich_books_batch(books)
    else:
        reason = "desabilitado por flag" if args.no_llm else "não configurado"
        logger.info("Etapa 2/4: LLM %s. Pulando enriquecimento.", reason)

    # ── 3. Exportação (JSON + CSV) ─────────────────────────────────────
    logger.info("Etapa 3/4: Exportando dados...")
    json_path = save_json(books)
    csv_path = save_csv(books)
    logger.info("  → JSON: %s", json_path)
    logger.info("  → CSV:  %s", csv_path)

    # ── 4. Banco de dados ──────────────────────────────────────────────
    if not args.no_db:
        logger.info("Etapa 4/4: Salvando no PostgreSQL...")
        try:
            init_db()
            count = insert_books(books)
            logger.info("  → %d registros inseridos/atualizados.", count)
        except Exception as exc:
            logger.error("Falha ao salvar no banco: %s", exc)
            logger.info("Dados JSON/CSV foram salvos com sucesso.")
    else:
        logger.info("Etapa 4/4: Banco de dados desabilitado por flag.")

    # ── Resumo ─────────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("Pipeline concluído com sucesso!")
    logger.info("  Livros coletados:  %d", len(books))
    logger.info("  Saída JSON:        %s", json_path)
    logger.info("  Saída CSV:         %s", csv_path)
    logger.info("=" * 60)

    return 0


if __name__ == "__main__":
    sys.exit(main())
