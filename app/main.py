from datetime import datetime, timezone
import json
import os
from urllib.request import urlopen
from urllib.request import Request
from xml.etree import ElementTree
from urllib.parse import quote_plus

import yfinance as yf
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

app = FastAPI(title="Finsight", version="0.1.0", description="Educational stock research briefs with explicit source notes.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


class ResearchRequest(BaseModel):
    ticker: str = Field(min_length=1, max_length=12, examples=["MSFT"])
    question: str = Field(default="Summarize the company and key risks.", min_length=5, max_length=500)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/research")
def research(request: ResearchRequest):
    ticker = request.ticker.strip().upper()
    if not ticker.isalnum():
        raise HTTPException(status_code=422, detail="Ticker must contain only letters and numbers.")
    try:
        stock = yf.Ticker(ticker)
        hist = stock.history(period="3mo", interval="1d", auto_adjust=True, timeout=12)
        info = stock.info or {}
        if hist.empty:
            raise ValueError("No price history returned")
        prices = hist["Close"].dropna()
        last = float(prices.iloc[-1])
        previous = float(prices.iloc[-2]) if len(prices) > 1 else last
        sma20 = float(prices.tail(20).mean())
        sma50 = float(prices.tail(50).mean())
        momentum = round((last / float(prices.iloc[-21]) - 1) * 100, 2) if len(prices) > 21 else None
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Market data unavailable for {ticker}: {exc}")

    query = quote_plus(f"{ticker} stock")
    try:
        with urlopen(f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en", timeout=12) as response:
            root = ElementTree.fromstring(response.read())
        articles = [{"title": item.findtext("title", ""), "url": item.findtext("link", ""),
                     "published": item.findtext("pubDate", ""),
                     "source": (item.find("source").text if item.find("source") is not None else "Google News")}
                    for item in root.findall("./channel/item")[:8]]
    except Exception as exc:
        articles = [{"error": f"News feed unavailable: {exc}"}]
    result = {
        "ticker": ticker,
        "question": request.question,
        "as_of_utc": datetime.now(timezone.utc).isoformat(),
        "summary": f"{ticker} last traded at {last:.2f}; this brief combines recent price signals, available company profile fields, and news headlines.",
        "sections": [
            {"title": "Technical indicators", "findings": [f"Latest close: {last:.2f}", f"Daily move: {last - previous:.2f}", f"20-day SMA: {sma20:.2f}", f"50-day SMA: {sma50:.2f}", f"21-session price change: {momentum}%" if momentum is not None else "Insufficient history for 21-session change"], "source": "Yahoo Finance via yfinance", "price_date": str(prices.index[-1])},
            {"title": "Fundamentals", "findings": {"company": info.get("longName"), "sector": info.get("sector"), "industry": info.get("industry"), "market_cap": info.get("marketCap"), "trailing_pe": info.get("trailingPE"), "revenue": info.get("totalRevenue"), "currency": info.get("currency")}, "source": "Yahoo Finance via yfinance"},
            {"title": "News", "findings": articles, "source": "Google News RSS"},
        ],
        "risks": ["Market data may be delayed, incomplete, or unavailable. Verify figures with primary sources.", "News headlines are not a validated sentiment score.", "For educational research only; not investment advice."],
    }
    api_key = os.getenv("OPENAI_API_KEY")
    if api_key:
        evidence = json.dumps(result["sections"], ensure_ascii=False)
        body = json.dumps({"model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"), "input": [
            {"role": "system", "content": "You are a cautious market research assistant. Use only the supplied evidence. State uncertainty, cite source names in prose, and do not give buy/sell advice."},
            {"role": "user", "content": f"Question: {request.question}\nTicker: {ticker}\nEvidence: {evidence}"}
        ]}).encode()
        req = Request("https://api.openai.com/v1/responses", data=body, headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=30) as response:
                ai = json.loads(response.read())
            result["ai_summary"] = "\n".join(x.get("text", "") for item in ai.get("output", []) for x in item.get("content", []) if x.get("type") == "output_text")
            result["ai_model"] = ai.get("model")
        except Exception as exc:
            result["ai_error"] = f"AI summary unavailable: {exc}"
    else:
        result["ai_summary"] = None
        result["ai_note"] = "Set OPENAI_API_KEY to enable an evidence-grounded AI summary."
    return result
