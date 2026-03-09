# TEC Concursos Recommender

Scrapes your progress from [tecconcursos.com.br](https://www.tecconcursos.com.br), recommends study-optimized **cadernos de questoes**, and creates them on the platform via browser automation.

Built for **Camara dos Deputados — Analista Legislativo (Registro e Redacao)** preparation.

## Features

- **Progress scraping**: Extracts per-subject performance stats from your TEC dashboard
- **Weakness scoring**: Deterministic algorithm scores subjects by error rate, edital weight, practice gap, and difficulty gap
- **LLM recommendations**: Claude CLI generates intelligent caderno parameters based on your progress
- **Caderno creation**: Playwright automates the caderno creation form on TEC
- **REST API**: FastAPI endpoints for integration with your homeserver
- **Scheduled scraping**: APScheduler runs progress scrapes every 6 hours

## Quick Start

### 1. Configure

```bash
cp .env.example .env
# Edit .env with your TEC credentials
```

### 2. Run with Docker

```bash
docker-compose up -d
```

### 3. Run locally

```bash
pip install -e ".[dev]"
playwright install chromium
python run.py
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/health` | Health check + last scrape time |
| POST | `/api/v1/scrape` | Trigger progress scrape |
| GET | `/api/v1/progress` | Latest progress per subject |
| GET | `/api/v1/progress/summary` | Dashboard summary |
| GET | `/api/v1/recommend` | Generate recommendation |
| POST | `/api/v1/recommend/{id}/accept` | Accept and create caderno |
| GET | `/api/v1/cadernos` | List cadernos |
| POST | `/api/v1/cadernos` | Create caderno manually |

## First-Time Setup

Before the scraper works, you need to discover the actual CSS selectors for TEC's pages:

```bash
playwright codegen https://www.tecconcursos.com.br
```

Log in, navigate through dashboard/statistics/caderno creation, and update `src/tec_recommender/scraper/selectors.py` with the real selectors.

## Tests

```bash
pytest tests/ -v
```
