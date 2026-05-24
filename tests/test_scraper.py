"""
Testes unitários para o projeto Books Scraper.

Usa pytest com mocks para evitar dependências externas
(rede, banco de dados, API LLM) durante os testes.
"""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from src.scraping import Book, BooksScraper, RATING_MAP
from src.exporters import save_json, save_csv, CSV_FIELDS
from src.llm_parser import _parse_llm_response, enrich_book_with_llm


# ── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_book() -> Book:
    """Retorna um livro de exemplo para testes."""
    return Book(
        title="A Light in the Attic",
        price=51.77,
        rating=3,
        availability="In stock (22 available)",
        description="A classic collection of poetry and drawings.",
        upc="a897fe39b1053632",
        category="Poetry",
        image_url="https://i.ytimg.com/vi/4tRYy6MCO1I/sddefault.jpg?v=69f487cb",
        detail_url="https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
        num_reviews=0,
    )


@pytest.fixture
def sample_books_dicts(sample_book) -> list:
    """Retorna lista de dicts de livros."""
    return [sample_book.to_dict()]


@pytest.fixture
def catalogue_html() -> str:
    """HTML simplificado de uma página de catálogo."""
    return """
    <html>
    <body>
    <article class="product_pod">
        <div class="image_container">
            <img class="thumbnail" src="media/cache/img.jpg" />
        </div>
        <p class="star-rating Three"></p>
        <h3><a href="a-light-in-the-attic_1000/index.html"
               title="A Light in the Attic">A Light ...</a></h3>
        <div class="product_price">
            <p class="price_color">£51.77</p>
            <p class="instock availability">
                <i class="icon-ok"></i>
                In stock
            </p>
        </div>
    </article>
    <article class="product_pod">
        <div class="image_container">
            <img class="thumbnail" src="media/cache/img2.jpg" />
        </div>
        <p class="star-rating One"></p>
        <h3><a href="tipping-the-velvet_999/index.html"
               title="Tipping the Velvet">Tipping ...</a></h3>
        <div class="product_price">
            <p class="price_color">£53.74</p>
            <p class="instock availability">
                <i class="icon-ok"></i>
                In stock
            </p>
        </div>
    </article>
    </body>
    </html>
    """


@pytest.fixture
def detail_html() -> str:
    """HTML simplificado de uma página de detalhe."""
    return """
    <html>
    <body>
    <ul class="breadcrumb">
        <li><a href="/">Home</a></li>
        <li><a href="/catalogue/category/books_1">Books</a></li>
        <li><a href="/catalogue/category/books/poetry_23">Poetry</a></li>
        <li class="active">A Light in the Attic</li>
    </ul>
    <div id="product_description"></div>
    <p>A classic collection of poetry and drawings by Shel Silverstein.</p>
    <table class="table table-striped">
        <tr><th>UPC</th><td>a897fe39b1053632</td></tr>
        <tr><th>Product Type</th><td>Books</td></tr>
        <tr><th>Price (excl. tax)</th><td>£51.77</td></tr>
        <tr><th>Number of reviews</th><td>0</td></tr>
    </table>
    </body>
    </html>
    """


# ── Testes do modelo Book ──────────────────────────────────────────────────

class TestBookModel:
    """Testes para o dataclass Book."""

    def test_book_creation(self, sample_book):
        assert sample_book.title == "A Light in the Attic"
        assert sample_book.price == 51.77
        assert sample_book.rating == 3

    def test_book_to_dict(self, sample_book):
        d = sample_book.to_dict()
        assert isinstance(d, dict)
        assert d["title"] == "A Light in the Attic"
        assert d["price"] == 51.77
        assert d["upc"] == "a897fe39b1053632"

    def test_book_default_llm_fields(self, sample_book):
        assert sample_book.llm_genre is None
        assert sample_book.llm_themes == []
        assert sample_book.llm_summary is None


# ── Testes do scraper ──────────────────────────────────────────────────────

class TestBooksScraper:
    """Testes para o BooksScraper."""

    def test_parse_price_valid(self):
        assert BooksScraper._parse_price("£51.77") == 51.77
        assert BooksScraper._parse_price("Â£23.99") == 23.99
        assert BooksScraper._parse_price("£0.00") == 0.0

    def test_parse_price_invalid(self):
        assert BooksScraper._parse_price("invalid") == 0.0
        assert BooksScraper._parse_price("") == 0.0

    def test_parse_rating(self):
        from bs4 import BeautifulSoup

        html = '<article><p class="star-rating Three"></p></article>'
        soup = BeautifulSoup(html, "html.parser")
        article = soup.find("article")
        assert BooksScraper._parse_rating(article) == 3

    def test_parse_rating_missing(self):
        from bs4 import BeautifulSoup

        html = "<article></article>"
        soup = BeautifulSoup(html, "html.parser")
        article = soup.find("article")
        assert BooksScraper._parse_rating(article) == 0

    def test_parse_catalogue_page(self, catalogue_html):
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(catalogue_html, "html.parser")
        scraper = BooksScraper(max_pages=1)
        items = scraper._parse_catalogue_page(soup)

        assert len(items) == 2
        assert items[0]["title"] == "A Light in the Attic"
        assert items[0]["price"] == 51.77
        assert items[0]["rating"] == 3
        assert items[1]["title"] == "Tipping the Velvet"
        assert items[1]["price"] == 53.74
        assert items[1]["rating"] == 1

    def test_fetch_book_detail_with_mock(self, detail_html):
        from bs4 import BeautifulSoup

        scraper = BooksScraper(max_pages=1)

        with patch.object(scraper, "_get") as mock_get:
            mock_get.return_value = BeautifulSoup(detail_html, "html.parser")
            detail = scraper._fetch_book_detail("http://example.com/book")

        assert detail["upc"] == "a897fe39b1053632"
        assert "poetry" in detail["description"].lower() or "classic" in detail["description"].lower()
        assert detail["category"] == "Poetry"
        assert detail["num_reviews"] == 0

    def test_rating_map_completeness(self):
        """Verifica que todos os ratings de 1 a 5 estão mapeados."""
        assert set(RATING_MAP.values()) == {1, 2, 3, 4, 5}


# ── Testes de exportação ───────────────────────────────────────────────────

class TestExporters:
    """Testes para save_json e save_csv."""

    def test_save_json(self, sample_books_dicts):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test_books.json"
            result = save_json(sample_books_dicts, path)

            assert result.exists()
            with open(result, "r", encoding="utf-8") as f:
                data = json.load(f)
            assert len(data) == 1
            assert data[0]["title"] == "A Light in the Attic"

    def test_save_csv(self, sample_books_dicts):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test_books.csv"
            result = save_csv(sample_books_dicts, path)

            assert result.exists()
            with open(result, "r", encoding="utf-8") as f:
                import csv
                reader = csv.DictReader(f)
                rows = list(reader)
            assert len(rows) == 1
            assert rows[0]["title"] == "A Light in the Attic"
            assert float(rows[0]["price"]) == 51.77

    def test_save_json_empty_list(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "empty.json"
            save_json([], path)
            with open(path, "r") as f:
                data = json.load(f)
            assert data == []

    def test_csv_fields_match_book(self, sample_book):
        """Garante que os campos CSV correspondem aos campos do Book."""
        book_keys = set(sample_book.to_dict().keys())
        csv_keys = set(CSV_FIELDS)
        # Todos os campos CSV devem existir no Book
        assert csv_keys.issubset(book_keys)


# ── Testes do LLM parser ──────────────────────────────────────────────────

class TestLLMParser:
    """Testes para o módulo de parsing com LLM."""

    def test_parse_llm_response_valid_json(self):
        raw = '{"genre": "Poesia", "themes": ["infância", "imaginação"], "summary": "Coletânea clássica."}'
        result = _parse_llm_response(raw)
        assert result["genre"] == "Poesia"
        assert len(result["themes"]) == 2

    def test_parse_llm_response_with_markdown(self):
        raw = '```json\n{"genre": "Romance", "themes": ["amor"], "summary": "Um romance."}\n```'
        result = _parse_llm_response(raw)
        assert result["genre"] == "Romance"

    def test_parse_llm_response_invalid(self):
        result = _parse_llm_response("isso não é json")
        assert result == {}

    def test_parse_llm_response_empty(self):
        result = _parse_llm_response("")
        assert result == {}

    @patch("src.llm_parser._call_abacus_llm")
    def test_enrich_book_with_llm(self, mock_llm):
        mock_llm.return_value = json.dumps({
            "genre": "Poesia",
            "themes": ["infância", "imaginação"],
            "summary": "Coletânea clássica de poesia.",
        })

        book = {
            "title": "A Light in the Attic",
            "category": "Poetry",
            "description": "A classic collection of poetry and drawings by Shel Silverstein.",
        }

        result = enrich_book_with_llm(book)
        assert result["llm_genre"] == "Poesia"
        assert "infância" in result["llm_themes"]
        assert result["llm_summary"] is not None

    @patch("src.llm_parser._call_abacus_llm")
    def test_enrich_book_llm_failure(self, mock_llm):
        mock_llm.return_value = None

        book = {
            "title": "Test Book",
            "category": "Fiction",
            "description": "A test description that is long enough.",
        }

        result = enrich_book_with_llm(book)
        # Deve retornar sem campos LLM preenchidos
        assert result.get("llm_genre") is None

    def test_enrich_book_short_description(self):
        """Não deve chamar LLM se descrição for curta."""
        book = {
            "title": "Short",
            "category": "Test",
            "description": "Short.",
        }
        result = enrich_book_with_llm(book)
        assert result.get("llm_genre") is None


# ── Testes de integração leve ──────────────────────────────────────────────

class TestIntegration:
    """Testes de integração leve (sem rede real)."""

    @patch("src.scraping.BooksScraper._get")
    @patch("src.scraping.BooksScraper._fetch_book_detail")
    def test_scrape_pipeline(self, mock_detail, mock_get, catalogue_html):
        from bs4 import BeautifulSoup

        # Mock da página de catálogo (primeira chamada OK, segunda sem items)
        mock_get.side_effect = [
            BeautifulSoup(catalogue_html, "html.parser"),
            BeautifulSoup("<html><body></body></html>", "html.parser"),
        ]

        mock_detail.return_value = {
            "description": "Test description.",
            "upc": "abc123",
            "category": "Poetry",
            "num_reviews": 0,
        }

        scraper = BooksScraper(max_pages=2, delay=0)
        books = scraper.scrape()

        assert len(books) == 2
        assert books[0].title == "A Light in the Attic"
        assert books[0].upc == "abc123"
