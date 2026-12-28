# Finsight

An educational stock research assistant. It combines market data, company fundamentals, and news into a cited research brief. It is not investment advice.

## Run with Docker

```sh
cp .env.example .env
docker compose up --build
```

Open `http://localhost:5173`; the API docs are at `http://localhost:8000/docs`. Add an OpenAI API key to `.env` to enable evidence-grounded summaries. Without a key, live data collection still works.

## Development

Requires Python 3.11+.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` to try the API. Price history and company profile data use yfinance; news uses Google News RSS. The optional AI summary uses the OpenAI Responses API and only receives gathered evidence. The current agent is a single evidence-grounded synthesis step; it does not yet implement RAG or multi-step tool selection.
