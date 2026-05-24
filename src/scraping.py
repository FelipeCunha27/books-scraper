"""
Módulo de scraping — coleta dados de livros do books.toscrape.com.

Duas estratégias:
  1. requests + BeautifulSoup (leve e rápido)
  2. Playwright (para páginas com conteúdo dinâmico / JavaScript)

O scraper percorre o catálogo paginado e, para cada livro, visita a
página de detalhe para obter descrição completa e informações extras.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field, asdict
from typing import List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from src.config import (
    BASE_URL,
    MAX_PAGES,
    REQUEST_DELAY,
    HEADLESS,
    BROWSER_TIMEOUT,
)

logger = logging.getLogger(__name__)

# ── Mapeamento de rating ────────────────────────────────────────────────────
RATING_MAP = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
}


# ── Modelo de dados ─────────────────────────────────────────────────────────
@dataclass
class Book:
    """Representa um livro extraído do site."""

    title: str
    price: float
    rating: int
    availability: str
    description: str = ""
    upc: str = ""
    category: str = ""
    image_url: str = ""
    detail_url: str = ""
    num_reviews: int = 0
    # Campos preenchidos pelo LLM (opcionais)
    llm_genre: Optional[str] = None
    llm_themes: List[str] = field(default_factory=list)
    llm_summary: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


# ── Scraper baseado em requests ─────────────────────────────────────────────
class BooksScraper:
    """Coleta livros usando requests + BeautifulSoup."""

    def __init__(
        self,
        base_url: str = BASE_URL,
        max_pages: int = MAX_PAGES,
        delay: float = REQUEST_DELAY,
    ):
        self.base_url = base_url.rstrip("/")
        self.max_pages = max_pages
        self.delay = delay
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 "
                    "BooksScraperBot/1.0"
                ),
                "Accept-Language": "en-US,en;q=0.9",
            }
        )

    # ── Métodos auxiliares ──────────────────────────────────────────────
    def _get(self, url: str) -> BeautifulSoup:
        """Faz GET e retorna o soup."""
        resp = self.session.get(url, timeout=15)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "html.parser")

    @staticmethod
    def _parse_price(text: str) -> float:
        """Extrai valor numérico do preço (ex: '£51.77' → 51.77)."""
        cleaned = text.strip().replace("£", "").replace("Â", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return 0.0

    @staticmethod
    def _parse_rating(article) -> int:
        """Extrai rating numérico do elemento <p class='star-rating ...'>."""
        star_tag = article.select_one("p.star-rating")
        if star_tag:
            classes = [c.lower() for c in star_tag.get("class", [])]
            for word, value in RATING_MAP.items():
                if word in classes:
                    return value
        return 0

    # ── Página de catálogo ──────────────────────────────────────────────
    def _parse_catalogue_page(self, soup: BeautifulSoup) -> List[dict]:
        """Extrai dados básicos de cada livro na página de catálogo."""
        books_data = []
        articles = soup.select("article.product_pod")
        for art in articles:
            title_tag = art.select_one("h3 a")
            price_tag = art.select_one("p.price_color")
            avail_tag = art.select_one("p.instock.availability")
            img_tag = art.select_one("img.thumbnail")

            title = title_tag["title"] if title_tag else "N/A"
            detail_url = (
                urljoin(self.base_url + "/catalogue/", title_tag["href"])
                if title_tag
                else ""
            )
            price = self._parse_price(price_tag.text) if price_tag else 0.0
            rating = self._parse_rating(art)
            availability = (
                avail_tag.text.strip() if avail_tag else "Unknown"
            )
            image_url = (
                urljoin(self.base_url, img_tag["src"]) if img_tag else ""
            )

            books_data.append(
                {
                    "title": title,
                    "price": price,
                    "rating": rating,
                    "availability": availability,
                    "image_url": image_url,
                    "detail_url": detail_url,
                }
            )
        return books_data

    # ── Página de detalhe ───────────────────────────────────────────────
    def _fetch_book_detail(self, detail_url: str) -> dict:
        """Visita página de detalhe e extrai descrição, UPC e categoria."""
        extra: dict = {
            "description": "",
            "upc": "",
            "category": "",
            "num_reviews": 0,
        }
        try:
            soup = self._get(detail_url)

            # Descrição
            desc_tag = soup.select_one("#product_description ~ p")
            if desc_tag:
                extra["description"] = desc_tag.text.strip()

            # Tabela de informações do produto
            rows = soup.select("table.table-striped tr")
            for row in rows:
                header = row.select_one("th")
                value = row.select_one("td")
                if header and value:
                    h = header.text.strip().lower()
                    v = value.text.strip()
                    if h == "upc":
                        extra["upc"] = v
                    elif h == "number of reviews":
                        extra["num_reviews"] = int(v) if v.isdigit() else 0

            # Categoria (breadcrumb)
            breadcrumbs = soup.select("ul.breadcrumb li")
            if len(breadcrumbs) >= 3:
                extra["category"] = breadcrumbs[2].text.strip()

        except Exception as exc:
            logger.warning("Erro ao buscar detalhe %s: %s", detail_url, exc)

        return extra

    # ── Método principal ────────────────────────────────────────────────
    def scrape(self) -> List[Book]:
        """Executa o scraping completo e retorna lista de Books."""
        all_books: List[Book] = []
        page = 1

        while page <= self.max_pages:
            if page == 1:
                url = f"{self.base_url}/catalogue/page-{page}.html"
            else:
                url = f"{self.base_url}/catalogue/page-{page}.html"

            logger.info("Scraping página %d: %s", page, url)

            try:
                soup = self._get(url)
            except requests.HTTPError as exc:
                logger.error("Falha ao acessar %s: %s", url, exc)
                break

            items = self._parse_catalogue_page(soup)
            if not items:
                logger.info("Sem mais livros na página %d. Encerrando.", page)
                break

            for item in items:
                # Busca detalhes
                detail = self._fetch_book_detail(item["detail_url"])
                book = Book(
                    title=item["title"],
                    price=item["price"],
                    rating=item["rating"],
                    availability=item["availability"],
                    image_url=item["image_url"],
                    detail_url=item["detail_url"],
                    description=detail["description"],
                    upc=detail["upc"],
                    category=detail["category"],
                    num_reviews=detail["num_reviews"],
                )
                all_books.append(book)

            logger.info(
                "Página %d: %d livros coletados (total: %d)",
                page,
                len(items),
                len(all_books),
            )

            page += 1
            time.sleep(self.delay)

        logger.info("Scraping finalizado. Total: %d livros.", len(all_books))
        return all_books


# ── Scraper com Playwright (para páginas dinâmicas) ─────────────────────────
class PlaywrightBooksScraper:
    """
    Coleta livros usando Playwright para lidar com conteúdo dinâmico (JS).

    Usado como fallback ou quando o site requer renderização JavaScript.
    """

    def __init__(
        self,
        base_url: str = BASE_URL,
        max_pages: int = MAX_PAGES,
        headless: bool = HEADLESS,
        timeout: int = BROWSER_TIMEOUT,
    ):
        self.base_url = base_url.rstrip("/")
        self.max_pages = max_pages
        self.headless = headless
        self.timeout = timeout

    def scrape(self) -> List[Book]:
        """Executa scraping via Playwright e retorna lista de Books."""
        from playwright.sync_api import sync_playwright  # import lazy

        all_books: List[Book] = []

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=self.headless)
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
            )
            page = context.new_page()
            page.set_default_timeout(self.timeout)

            for pg in range(1, self.max_pages + 1):
                url = f"{self.base_url}/catalogue/page-{pg}.html"
                logger.info("[Playwright] Página %d: %s", pg, url)

                try:
                    page.goto(url, wait_until="networkidle")
                except Exception as exc:
                    logger.error("Playwright falhou em %s: %s", url, exc)
                    break

                # Aguarda artigos
                page.wait_for_selector(
                    "article.product_pod", timeout=10000
                )
                html = page.content()
                soup = BeautifulSoup(html, "html.parser")

                articles = soup.select("article.product_pod")
                if not articles:
                    break

                for art in articles:
                    title_tag = art.select_one("h3 a")
                    price_tag = art.select_one("p.price_color")
                    avail_tag = art.select_one("p.instock.availability")

                    title = title_tag["title"] if title_tag else "N/A"
                    detail_href = title_tag["href"] if title_tag else ""
                    detail_url = urljoin(
                        self.base_url + "/catalogue/", detail_href
                    )
                    price = BooksScraper._parse_price(
                        price_tag.text if price_tag else "0"
                    )
                    rating = BooksScraper._parse_rating(art)
                    availability = (
                        avail_tag.text.strip() if avail_tag else "Unknown"
                    )

                    # Detalhe via Playwright
                    description = ""
                    upc = ""
                    category = ""
                    num_reviews = 0
                    try:
                        page.goto(detail_url, wait_until="networkidle")
                        detail_html = page.content()
                        dsoup = BeautifulSoup(detail_html, "html.parser")

                        desc_tag = dsoup.select_one(
                            "#product_description ~ p"
                        )
                        if desc_tag:
                            description = desc_tag.text.strip()

                        rows = dsoup.select("table.table-striped tr")
                        for row in rows:
                            h = row.select_one("th")
                            v = row.select_one("td")
                            if h and v:
                                ht = h.text.strip().lower()
                                vt = v.text.strip()
                                if ht == "upc":
                                    upc = vt
                                elif ht == "number of reviews":
                                    num_reviews = (
                                        int(vt) if vt.isdigit() else 0
                                    )

                        bcs = dsoup.select("ul.breadcrumb li")
                        if len(bcs) >= 3:
                            category = bcs[2].text.strip()
                    except Exception as exc:
                        logger.warning(
                            "Detalhe Playwright falhou %s: %s",
                            detail_url,
                            exc,
                        )

                    book = Book(
                        title=title,
                        price=price,
                        rating=rating,
                        availability=availability,
                        description=description,
                        upc=upc,
                        category=category,
                        detail_url=detail_url,
                        num_reviews=num_reviews,
                    )
                    all_books.append(book)

                logger.info(
                    "[Playwright] Página %d: total acumulado = %d",
                    pg,
                    len(all_books),
                )

            browser.close()

        logger.info(
            "[Playwright] Scraping finalizado. Total: %d livros.",
            len(all_books),
        )
        return all_books
