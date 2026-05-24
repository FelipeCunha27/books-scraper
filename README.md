# 📚 Books Scraper

Web scraper profissional para coleta de dados de livros do [books.toscrape.com](https://books.toscrape.com), com exportação para JSON, CSV e PostgreSQL, enriquecimento via LLM e pipeline CI/CD completo.

---

## 📑 Índice

- [Visão Geral](#visão-geral)
- [Arquitetura do Projeto](#arquitetura-do-projeto)
- [Como Rodar Localmente](#como-rodar-localmente)
- [Estrutura dos Dados Extraídos](#estrutura-dos-dados-extraídos)
- [Pipeline CI/CD](#pipeline-cicd)
- [Decisões Técnicas e Justificativas](#decisões-técnicas-e-justificativas)
- [Melhorias Futuras](#melhorias-futuras)

---

## Visão Geral

O projeto coleta informações detalhadas de livros (título, preço, rating, disponibilidade, descrição, categoria, UPC) e opcionalmente enriquece os dados usando um LLM (Abacus.AI) para extrair gênero literário, temas e resumos em português.

### Funcionalidades

- ✅ Scraping com `requests + BeautifulSoup` (leve e rápido)
- ✅ Scraping com `Playwright` (para páginas com JavaScript dinâmico)
- ✅ Exportação para **JSON**, **CSV** e **PostgreSQL**
- ✅ Enriquecimento via **LLM** (Abacus.AI) — gênero, temas e resumo
- ✅ **Dockerfile** com multi-stage build, usuário não-root
- ✅ **docker-compose** com PostgreSQL incluso
- ✅ **Pipeline GitLab CI/CD** com lint, test, build e deploy
- ✅ Testes unitários com **pytest** e cobertura

---

## Arquitetura do Projeto

```
books-scraper/
├── scraper.py                 # Ponto de entrada principal
├── src/
│   ├── __init__.py
│   ├── config.py              # Configurações centralizadas
│   ├── scraping.py            # Módulo de coleta (requests + Playwright)
│   ├── database.py            # Persistência PostgreSQL
│   ├── llm_parser.py          # Enriquecimento via LLM (Abacus.AI)
│   └── exporters.py           # Exportação JSON e CSV
├── tests/
│   ├── __init__.py
│   └── test_scraper.py        # Testes unitários
├── migrations/
│   └── 001_create_tables.sql  # Schema SQL para PostgreSQL
├── data/                      # Diretório de saída (gerado automaticamente)
├── Dockerfile                 # Build multi-stage otimizado
├── docker-compose.yml         # Scraper + PostgreSQL
├── .gitlab-ci.yml             # Pipeline CI/CD
├── requirements.txt           # Dependências Python
├── .env.example               # Template de variáveis de ambiente
├── .flake8                    # Configuração do linter
└── .gitignore
```

---

## Como Rodar Localmente

### Pré-requisitos

- Python 3.11+
- PostgreSQL 14+ (opcional, para persistência em banco)
- Docker e Docker Compose (opcional)

### Sem Docker

```bash
# 1. Clone o repositório
git clone https://gitlab.com/seu-usuario/books-scraper.git
cd books-scraper

# 2. Crie e ative o ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/macOS
# venv\Scripts\activate   # Windows

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Configure variáveis de ambiente
cp .env.example .env
# Edite o .env conforme necessário

# 5. Execute o scraper (sem banco de dados)
python scraper.py --pages 3 --no-db

# 6. Execute com banco de dados (requer PostgreSQL rodando)
python scraper.py --pages 3

# 7. Execute com Playwright (requer instalação do browser)
playwright install chromium
python scraper.py --pages 3 --engine playwright --no-db
```

### Com Docker Compose

```bash
# 1. Clone e entre no diretório
git clone https://gitlab.com/seu-usuario/books-scraper.git
cd books-scraper

# 2. Configure variáveis (opcional)
cp .env.example .env

# 3. Suba o PostgreSQL e o scraper
docker-compose up --build

# 4. Para rodar apenas o banco
docker-compose up -d db

# 5. Para parar tudo
docker-compose down -v
```

### Argumentos do CLI

| Argumento | Descrição | Padrão |
|-----------|-----------|--------|
| `--pages N` | Número máximo de páginas a coletar | 5 |
| `--engine` | Engine: `requests` ou `playwright` | `requests` |
| `--no-db` | Pula salvamento no PostgreSQL | `false` |
| `--no-llm` | Pula enriquecimento via LLM | `false` |

---

## Estrutura dos Dados Extraídos

### Schema JSON

Cada livro é representado por um objeto JSON com a seguinte estrutura:

```json
{
  "title": "A Light in the Attic",
  "price": 51.77,
  "rating": 3,
  "availability": "In stock (22 available)",
  "description": "It's hard to imagine a world without A Light in the Attic...",
  "upc": "a897fe39b1053632",
  "category": "Poetry",
  "image_url": "https://books.toscrape.com/media/cache/fe/72/fe72f0532301ec28892ae79a629a293c.jpg",
  "detail_url": "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
  "num_reviews": 0,
  "llm_genre": "Poesia",
  "llm_themes": ["infância", "imaginação", "humor"],
  "llm_summary": "Coletânea clássica de poemas e desenhos de Shel Silverstein, abordando temas da infância com humor e imaginação."
}
```

### Schema CSV

| Coluna | Tipo | Descrição |
|--------|------|-----------|
| `title` | string | Título do livro |
| `price` | float | Preço em libras (£) |
| `rating` | int (1-5) | Avaliação em estrelas |
| `availability` | string | Status de disponibilidade |
| `description` | string | Descrição completa do livro |
| `upc` | string | Universal Product Code (identificador único) |
| `category` | string | Categoria/gênero informado pelo site |
| `image_url` | string | URL da imagem de capa |
| `detail_url` | string | URL da página de detalhe |
| `num_reviews` | int | Número de avaliações |
| `llm_genre` | string | Gênero literário inferido pelo LLM |
| `llm_themes` | string | Temas principais (separados por `;`) |
| `llm_summary` | string | Resumo em português gerado pelo LLM |

### Schema PostgreSQL

A tabela `books` inclui todos os campos acima, com adição de:
- `id` (SERIAL PRIMARY KEY) — identificador auto-incremento
- `created_at` (TIMESTAMPTZ) — data de criação do registro
- `updated_at` (TIMESTAMPTZ) — data da última atualização (via trigger)
- `llm_themes` armazenado como **JSONB** para consultas eficientes
- Índices em `category`, `rating`, `price` e `upc`

---

## Pipeline CI/CD

O pipeline GitLab CI/CD é composto por 4 stages executados sequencialmente:

### Stage 1: Lint 🔍

**Objetivo:** Garantir qualidade e padronização do código.

- **Ferramenta:** flake8
- **Configuração:** `.flake8` na raiz do projeto
- **Comportamento:** Falha o pipeline se houver erros de estilo ou sintaxe
- **Execução:** Em qualquer branch e merge requests

```yaml
# Comando executado:
flake8 src/ scraper.py tests/ --count --show-source --statistics
```

### Stage 2: Test 🧪

**Objetivo:** Validar que o código funciona corretamente.

- **Ferramenta:** pytest com cobertura (pytest-cov)
- **Artefatos:** Relatório JUnit XML para integração com GitLab
- **Cobertura:** Exibida no merge request via regex de captura
- **Comportamento:** Falha o pipeline se qualquer teste falhar

```yaml
# Comando executado:
pytest tests/ -v --tb=short --junitxml=report.xml --cov=src --cov-report=term-missing
```

### Stage 3: Build 🐳

**Objetivo:** Construir e publicar a imagem Docker.

- **Imagem:** docker:24-dind (Docker-in-Docker)
- **Registry:** GitLab Container Registry (`$CI_REGISTRY_IMAGE`)
- **Tags:** `commit SHA` + `latest`
- **Cache:** Usa `--cache-from` para reutilizar layers anteriores
- **Execução:** Apenas na branch `main` e em tags

```yaml
# Variáveis CI automáticas usadas:
# $CI_REGISTRY          → registry.gitlab.com
# $CI_REGISTRY_USER     → gitlab-ci-token
# $CI_REGISTRY_PASSWORD → token automático
# $CI_REGISTRY_IMAGE    → registry.gitlab.com/usuario/books-scraper
```

### Stage 4: Deploy 🚀

**Objetivo:** Deploy para AWS ECS (simulado).

- **Condição:** Apenas na branch `main` (proteção contra deploys acidentais)
- **Modo:** Manual (`when: manual`) — requer aprovação no GitLab
- **Imagem:** `amazon/aws-cli:latest`
- **Status atual:** Simulação com `echo` — em produção, substitua pelos comandos reais do AWS CLI

**Comandos que seriam executados em produção:**
```bash
aws ecs update-service \
  --cluster books-scraper-cluster \
  --service books-scraper-service \
  --force-new-deployment
```

### Cache do Pipeline

O pipeline utiliza cache para acelerar execuções:

- **Dependências Python:** Cache baseado no hash do `requirements.txt`
  - Diretório: `.pip-cache/` e `venv/`
  - Invalidado automaticamente quando requirements.txt muda
- **Docker layers:** Usa `--cache-from` com a imagem `latest` do registry

---

## Decisões Técnicas e Justificativas

### Linguagem e Bibliotecas

| Tecnologia | Justificativa |
|-----------|---------------|
| **Python 3.11** | Versão estável com melhorias de performance; amplamente suportada |
| **requests + BeautifulSoup** | Combinação clássica, leve e eficiente para sites estáticos |
| **Playwright** | Suporte a JavaScript dinâmico, mais moderno que Selenium, API assíncrona |
| **psycopg2** | Driver PostgreSQL mais maduro e performático para Python |
| **python-dotenv** | Carregamento seguro de variáveis de ambiente sem hard-coding |
| **Abacus.AI SDK** | API LLM gerenciada, sem necessidade de infraestrutura própria |

### Arquitetura

- **Módulos separados**: Cada responsabilidade (scraping, banco, LLM, exportação) tem seu próprio módulo, facilitando manutenção e testes
- **Dataclass `Book`**: Modelo tipado com valores padrão, serializável para dict/JSON
- **Duas engines de scraping**: `requests` para velocidade, `Playwright` para sites com JS
- **LLM tolerante a falhas**: Se a API falhar ou não estiver configurada, o pipeline continua normalmente

### Docker

- **Multi-stage build**: Reduz tamanho da imagem final (~60% menor), separando build de runtime
- **python:3.11-slim**: Compromisso entre tamanho e compatibilidade (vs. Alpine que tem problemas com musl/glibc)
- **Usuário não-root**: Segurança — container não roda como root
- **Health check**: Permite orquestrador (ECS/K8s) monitorar saúde do container

### CI/CD

- **Cache por hash de arquivo**: Invalidação inteligente — só reinstala quando dependências mudam
- **Artefatos JUnit**: Integração nativa com GitLab para exibir resultados de teste em MRs
- **Deploy manual**: Proteção contra deploys acidentais; requer aprovação humana
- **Docker-in-Docker**: Permite build de imagem dentro do pipeline sem DinD socket sharing

---

## Melhorias Futuras

### 🛡️ Anti-Bot e Resiliência

- **Rotação de proxies**: Usar pool de proxies residenciais para evitar bloqueios por IP
- **Rotação de User-Agent**: Randomizar headers para simular diferentes navegadores
- **Retry com backoff exponencial**: Implementar retries inteligentes com `tenacity`
- **Rate limiting adaptativo**: Ajustar velocidade baseado em respostas do servidor (429, 503)
- **Captcha solving**: Integrar serviço de resolução de captchas (2Captcha, Anti-Captcha)

### 📊 Observabilidade

- **Structured logging**: Migrar para `structlog` com output JSON para ELK/Datadog
- **Métricas Prometheus**: Expor métricas de scraping (livros/min, erros, latência)
- **Tracing distribuído**: OpenTelemetry para rastrear pipeline completo
- **Alertas**: Notificações Slack/Email quando scraping falha ou taxa de erro sobe
- **Dashboard Grafana**: Visualizar métricas de coleta em tempo real

### 🤖 IA Avançada

- **Classificação automática**: Treinar modelo próprio de classificação de gênero
- **Análise de sentimento**: Avaliar tom das descrições dos livros
- **Recomendação**: Sistema de recomendação baseado em similaridade de descrições
- **RAG (Retrieval-Augmented Generation)**: Criar base de conhecimento pesquisável com Abacus.AI Document Retriever
- **Embeddings**: Vetorizar descrições para busca semântica

### 📈 Escalabilidade

- **Celery + Redis**: Distribuir scraping entre workers paralelos
- **Scrapy**: Migrar para framework dedicado de scraping com suporte a pipeline
- **Apache Airflow**: Orquestrar execuções agendadas com DAGs
- **Kubernetes (EKS)**: Deploy em cluster K8s com auto-scaling
- **AWS Lambda**: Executar scraping serverless para reduzir custos
- **Particionamento**: Particionar tabela PostgreSQL por data de coleta

### 🔧 DevOps

- **Terraform**: Infraestrutura como código para AWS (ECS, RDS, ECR)
- **SAST/DAST**: Análise de segurança estática e dinâmica no pipeline
- **Dependabot/Renovate**: Atualização automática de dependências
- **Feature flags**: Controlar funcionalidades sem redeploy
- **Blue/Green deployment**: Deploy com zero downtime

---

## 📄 Licença

Este projeto é disponibilizado sob a licença MIT. Veja o arquivo [LICENSE](LICENSE) para detalhes.
