"""
Configurações centralizadas do projeto.

Carrega variáveis de ambiente e define constantes usadas em todo o projeto.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Carrega .env do diretório raiz do projeto
load_dotenv()

# ── Diretórios ──────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

# ── Site alvo ───────────────────────────────────────────────────────────────
BASE_URL = os.getenv("BASE_URL", "https://books.toscrape.com")
MAX_PAGES = int(os.getenv("MAX_PAGES", "5"))
REQUEST_DELAY = float(os.getenv("REQUEST_DELAY", "1.0"))

# ── Banco de dados ──────────────────────────────────────────────────────────
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "books_scraper")
DB_USER = os.getenv("DB_USER", "scraper")
DB_PASSWORD = os.getenv("DB_PASSWORD", "scraper_pass")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}",
)

# ── Abacus.AI LLM ──────────────────────────────────────────────────────────
ABACUS_API_KEY = os.getenv("ABACUS_API_KEY", "")
ABACUS_DEPLOYMENT_ID = os.getenv("ABACUS_DEPLOYMENT_ID", "")
LLM_ENABLED = bool(ABACUS_API_KEY and ABACUS_DEPLOYMENT_ID)

# ── Saída ───────────────────────────────────────────────────────────────────
OUTPUT_JSON = DATA_DIR / "books.json"
OUTPUT_CSV = DATA_DIR / "books.csv"

# ── Playwright / Browser ───────────────────────────────────────────────────
HEADLESS = os.getenv("HEADLESS", "true").lower() == "true"
BROWSER_TIMEOUT = int(os.getenv("BROWSER_TIMEOUT", "30000"))  # ms
