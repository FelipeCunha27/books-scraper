"""
Módulo de exportação — salva dados em JSON e CSV.
"""

from __future__ import annotations

import csv
import json
import logging
from pathlib import Path
from typing import List

from src.config import OUTPUT_CSV, OUTPUT_JSON

logger = logging.getLogger(__name__)

# Campos para o CSV (ordem das colunas)
CSV_FIELDS = [
    "title",
    "price",
    "rating",
    "availability",
    "description",
    "upc",
    "category",
    "image_url",
    "detail_url",
    "num_reviews",
    "llm_genre",
    "llm_themes",
    "llm_summary",
]


def save_json(books: List[dict], path: Path = OUTPUT_JSON) -> Path:
    """Salva lista de livros em arquivo JSON com formatação legível."""
    path.parent.mkdir(parents=True, exist_ok=True)

    # Converte campos não serializáveis
    serializable = []
    for b in books:
        entry = dict(b)
        # Garante que llm_themes seja lista
        if isinstance(entry.get("llm_themes"), str):
            try:
                entry["llm_themes"] = json.loads(entry["llm_themes"])
            except json.JSONDecodeError:
                entry["llm_themes"] = []
        serializable.append(entry)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(serializable, f, ensure_ascii=False, indent=2)

    logger.info("JSON salvo em %s (%d livros).", path, len(books))
    return path


def save_csv(books: List[dict], path: Path = OUTPUT_CSV) -> Path:
    """Salva lista de livros em arquivo CSV."""
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=CSV_FIELDS, extrasaction="ignore"
        )
        writer.writeheader()
        for b in books:
            row = dict(b)
            # Converte lista de temas para string no CSV
            themes = row.get("llm_themes", [])
            if isinstance(themes, list):
                row["llm_themes"] = "; ".join(themes)
            writer.writerow(row)

    logger.info("CSV salvo em %s (%d livros).", path, len(books))
    return path
