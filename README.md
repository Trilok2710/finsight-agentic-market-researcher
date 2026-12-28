# Finsight

An educational stock research assistant. It combines market data, company fundamentals, and news into a cited research brief. It is not investment advice.

## Development

Requires Python 3.11+.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` to try the API. The first version uses deterministic demo data so the workflow works without provider credentials. Next steps are real data adapters, retrieval, and a React client.
