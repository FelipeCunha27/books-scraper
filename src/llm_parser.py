"""
Módulo de parsing com LLM — usa Abacus.AI para extrair informações
estruturadas das descrições dos livros.

Funcionalidades:
  - Identifica gênero literário provável
  - Extrai temas principais
  - Gera resumo conciso em português

O módulo é tolerante a falhas: se a API estiver indisponível ou a
chave não estiver configurada, retorna os dados originais sem alteração.
"""

from __future__ import annotations

import json
import logging
from typing import Dict, List, Optional

from src.config import ABACUS_API_KEY, ABACUS_DEPLOYMENT_ID, LLM_ENABLED

logger = logging.getLogger(__name__)

# ── Prompt template ─────────────────────────────────────────────────────────
EXTRACTION_PROMPT = """Você é um especialista em literatura. Analise a descrição
do livro abaixo e extraia informações estruturadas.

Título: {title}
Categoria informada: {category}
Descrição original: {description}

Retorne APENAS um JSON válido (sem markdown, sem explicação) com:
{{
  "genre": "gênero literário principal (ex: Ficção Científica, Romance, etc.)",
  "themes": ["tema1", "tema2", "tema3"],
  "summary": "Resumo conciso em português (máx. 2 frases)"
}}

Se a descrição for vaga ou insuficiente, faça sua melhor estimativa com base
no título e categoria."""


def _call_abacus_llm(prompt: str) -> Optional[str]:
    """
    Faz chamada à API do Abacus.AI e retorna a resposta como string.

    Retorna None em caso de erro.
    """
    if not LLM_ENABLED:
        logger.debug("LLM desabilitado (chave ou deployment não configurados).")
        return None

    try:
        import abacusai  # noqa: E402

        client = abacusai.ApiClient(api_key=ABACUS_API_KEY)

        # Resolve deployment token
        deployment = client.describe_deployment(ABACUS_DEPLOYMENT_ID)
        tokens = client.list_deployment_tokens(deployment.project_id)
        if tokens:
            deployment_token = tokens[0].deployment_token
        else:
            deployment_token = client.create_deployment_token(
                deployment.project_id
            ).deployment_token

        response = client.get_chat_response(
            deployment_token=deployment_token,
            deployment_id=ABACUS_DEPLOYMENT_ID,
            messages=[{"role": "user", "content": prompt}],
        )

        # Extrai texto da resposta
        if hasattr(response, "messages") and response.messages:
            return response.messages[-1].get("text", "")
        return None

    except Exception as exc:
        logger.warning("Erro na chamada LLM Abacus.AI: %s", exc)
        return None


def _parse_llm_response(raw: str) -> Dict:
    """Tenta parsear a resposta JSON do LLM."""
    try:
        # Remove possíveis delimitadores markdown
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            lines = [ln for ln in lines if not ln.strip().startswith("```")]
            cleaned = "\n".join(lines)
        return json.loads(cleaned)
    except (json.JSONDecodeError, AttributeError):
        logger.warning("Resposta do LLM não é JSON válido: %s", raw[:200])
        return {}


def enrich_book_with_llm(book: dict) -> dict:
    """
    Enriquece um dicionário de livro com dados extraídos pelo LLM.

    Modifica o dict in-place e também o retorna.
    """
    description = book.get("description", "")
    title = book.get("title", "")
    category = book.get("category", "")

    if not description or len(description) < 20:
        logger.debug("Descrição curta demais para LLM: '%s'", title)
        return book

    prompt = EXTRACTION_PROMPT.format(
        title=title,
        category=category,
        description=description,
    )

    raw_response = _call_abacus_llm(prompt)
    if not raw_response:
        return book

    parsed = _parse_llm_response(raw_response)
    if parsed:
        book["llm_genre"] = parsed.get("genre")
        book["llm_themes"] = parsed.get("themes", [])
        book["llm_summary"] = parsed.get("summary")
        logger.info("LLM enriqueceu livro: '%s'", title)

    return book


def enrich_books_batch(books: List[dict]) -> List[dict]:
    """
    Enriquece uma lista de livros com dados do LLM.

    Processa sequencialmente para respeitar rate limits da API.
    """
    if not LLM_ENABLED:
        logger.info(
            "LLM desabilitado. Pulando enriquecimento de %d livros.",
            len(books),
        )
        return books

    enriched = 0
    for book in books:
        enrich_book_with_llm(book)
        if book.get("llm_genre"):
            enriched += 1

    logger.info(
        "Enriquecimento LLM concluído: %d/%d livros processados.",
        enriched,
        len(books),
    )
    return books
