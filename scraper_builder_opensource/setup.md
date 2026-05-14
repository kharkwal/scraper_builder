# Web Scraper Builder - Setup Guide

Complete guide to set up and run the project on a fresh environment.

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Python | >= 3.11 | Backend API and agents |
| Node.js | >= 18 | Frontend server + Puppeteer |
| Redis | 7+ | Celery task queue |
| Docker (optional) | 20+ | Run everything in containers |
| Chromium / Chrome | Latest | Browser automation via Puppeteer |

## Project Structure

```
web-scraper-builder/
├── backend/          # FastAPI + AI agents (Python)
│   ├── agents/       # Multi-agent pipeline
│   ├── api/routes/   # REST endpoints
│   ├── config/       # Settings and paths
│   ├── llm/          # Anthropic Claude integration
│   ├── tasks/        # Celery async tasks
│   ├── templates/    # Code generation templates
│   ├── utils/        # Shared utilities
│   ├── main.py       # FastAPI app entry point
│   └── cli.py        # CLI entry point
├── frontend/         # Express + Puppeteer (Node.js)
│   ├── public/       # HTML, CSS, JS (single-page app)
│   ├── server.js     # Express server
│   └── config.js     # Frontend config
├── tests/            # Pytest test suite
├── projects/         # Generated project data (runtime)
└── output/           # Generated scripts (runtime)
```

---

## Option A: Run with Docker (Recommended)

### 1. Clone and configure

```bash
git clone <repo-url> web-scraper-builder
cd web-scraper-builder
cp .env.example .env
```

### 2. Set your Anthropic API key

Edit `.env` and set `ANTHROPIC_API_KEY`:

```
ANTHROPIC_API_KEY=sk-ant-...your-key-here...
```

### 3. Build and start

```bash
docker compose up --build
```

This starts 4 services:
- **backend** on `http://localhost:8000` (FastAPI)
- **frontend** on `http://localhost:3000` (Express + Puppeteer)
- **redis** on `localhost:6379` (task queue)
- **worker** (Celery worker for async script generation)

### 4. Open the app

Go to `http://localhost:3000` in your browser.

### Stop everything

```bash
docker compose down
```

---

## Option B: Run Locally (without Docker)

### 1. Clone and configure

```bash
git clone <repo-url> web-scraper-builder
cd web-scraper-builder
cp .env.example .env
```

Edit `.env` and set `ANTHROPIC_API_KEY`.

### 2. Install Redis

```bash
# macOS
brew install redis && brew services start redis

# Ubuntu/Debian
sudo apt-get install redis-server
sudo systemctl start redis

# Verify
redis-cli ping   # should print PONG
```

### 3. Set up the backend (Python)

```bash
python3.11 -m venv .venv
source .venv/bin/activate      # Linux/macOS
# .venv\Scripts\activate       # Windows

pip install -e .               # install project + dependencies
pip install -e ".[dev]"        # include dev tools (pytest, ruff, mypy)
```

### 4. Set up the frontend (Node.js)

```bash
cd frontend
npm install
cd ..
```

### 5. Start all services

Open 3 terminal windows:

**Terminal 1 - Backend API:**
```bash
source .venv/bin/activate
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 - Celery Worker:**
```bash
source .venv/bin/activate
celery -A backend.tasks.celery_app worker --loglevel=info
```

**Terminal 3 - Frontend:**
```bash
cd frontend
npm start
```

### 6. Open the app

Go to `http://localhost:3000` in your browser.

---

## CLI Usage

The project also includes a command-line interface:

```bash
# Full pipeline: analyze + generate + test
wsb generate --url https://example.com --project my_project

# Analysis only
wsb analyze --project my_project --domain example.com

# Script generation only
wsb script --project my_project --domain example.com

# Test and fix only
wsb test --project my_project --domain example.com

# Skip automated testing
wsb generate --url https://example.com --project my_project --skip-testing
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health` | Health check |
| `POST` | `/api/capture/start` | Start browser recording session |
| `POST` | `/api/capture/stop` | Stop recording, save actions + network logs |
| `GET` | `/api/capture/status` | Check recording session status |
| `POST` | `/api/generate` | Queue scraper generation task |
| `GET` | `/api/generate/progress/{task_id}` | Poll generation progress |
| `POST` | `/api/test` | Run generated script tests |
| `GET` | `/api/projects` | List all projects |
| `GET` | `/api/projects/{name}` | Get project details |

---

## Environment Variables

All variables are configured in the `.env` file:

| Variable | Default | Description |
|----------|---------|-------------|
| `ANTHROPIC_API_KEY` | *(required)* | Your Anthropic API key |
| `WSB_MODEL` | `claude-sonnet-4-20250514` | Claude model to use |
| `WSB_MAX_TOKENS` | `4096` | Max tokens per LLM call |
| `WSB_TEMPERATURE` | `0.0` | LLM temperature |
| `WSB_HOST` | `0.0.0.0` | Backend bind host |
| `WSB_PORT` | `8000` | Backend port |
| `WSB_FRONTEND_PORT` | `3000` | Frontend port |
| `WSB_PROJECTS_DIR` | `./projects` | Where project data is stored |
| `WSB_OUTPUT_DIR` | `./output` | Where generated scripts are saved |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |
| `LOG_LEVEL` | `INFO` | Logging level |
| `LOG_FORMAT` | `json` | Log output format |
| `MAX_FIX_ATTEMPTS` | `6` | Max auto-fix iterations |
| `SUBPROCESS_TIMEOUT` | `120` | Script execution timeout (seconds) |

---

## How It Works

1. **Record** - Open the app at `localhost:3000`, enter a URL, and interact with the target site. The frontend records your clicks, inputs, and captures network traffic via Puppeteer.

2. **Generate** - Click generate. The backend runs a 10-stage AI pipeline:
    - Analyze network logs for data sources (APIs, HTML pages)
    - Discover extractable fields from the page content
    - Validate selectors and data sources
    - Build a parser configuration
    - Generate a requirements summary
    - Generate a Python scraper script using Claude
    - Run static validation on the generated code
    - Generate a safety-limited test script
    - Test the scraper and auto-fix errors (up to 6 attempts)
    - Save all outputs to the project directory

3. **Output** - The generated scraper script is saved to `projects/<name>/scraper.py` and can be run standalone with `python scraper.py`.

---

## Running Tests

```bash
source .venv/bin/activate
pytest                           # run all tests
pytest tests/unit/               # unit tests only
pytest tests/integration/        # integration tests only
pytest --cov=backend             # with coverage report
```

---

## Troubleshooting

**Puppeteer fails to launch browser:**
- Install Chromium: `sudo apt-get install chromium-browser` (Linux) or `brew install chromium` (macOS)
- Or set `PUPPETEER_EXECUTABLE_PATH=/path/to/chromium`

**Redis connection refused:**
- Ensure Redis is running: `redis-cli ping`
- Check `REDIS_URL` in `.env`

**Celery worker not picking up tasks:**
- Verify Redis is running
- Check worker logs for errors
- Ensure `.env` is loaded (worker needs `ANTHROPIC_API_KEY`)

**Backend import errors:**
- Ensure you installed with `pip install -e .` from the project root
- Verify Python >= 3.11: `python --version`
